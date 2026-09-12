"""CPU Bayesian optimization of an empirical paired objective, with JSON state.

The GP posterior drives exploration; it is not a confidence interval for official
performance. Fixed common training maps yield a deterministic empirical objective.
WhiteKernel captures surrogate residuals; alpha stabilizes the kernel matrix.
"""
import itertools
import warnings

import numpy as np
from scipy.special import ndtr
from scipy.stats import qmc

from .policy_factory import DEFAULTS, NAMES, SPACE, parameters


def vector(values):
    return np.array([(values[n] - SPACE["parameters"][n]["low"]) /
                     (SPACE["parameters"][n]["high"] - SPACE["parameters"][n]["low"]) for n in NAMES])


def decode(values):
    return parameters({n: round(float(SPACE["parameters"][n]["low"] + values[i] *
                                     (SPACE["parameters"][n]["high"] - SPACE["parameters"][n]["low"])), 8)
                       for i, n in enumerate(NAMES)})


def initial_design(seed, size):
    if size < 6:
        raise ValueError("At least six initial trials are required for axis sensitivity checks")
    values = [dict(DEFAULTS)]
    for name, bound in (("max_detour_m", "low"), ("min_saving_s", "low"),
                        ("min_saving_s", "high"), ("future_weight", "low"), ("future_weight", "high")):
        values.append({**DEFAULTS, name: SPACE["parameters"][name][bound]})
    pool = qmc.Sobol(d=3, scramble=True, seed=seed).random_base2(int(np.ceil(np.log2(max(2, size)))))
    for row in pool:
        if len(values) >= size:
            break
        candidate = decode(row)
        if candidate not in values:
            values.append(candidate)
    return values


def propose(trials, *, seed, initial=8):
    index = len(trials)
    if index < initial:
        return initial_design(seed, initial)[index], {"method": "initial_design", "index": index}
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel

    x = np.array([vector(t["parameters"]) for t in trials])
    y = np.array([t["objective"] for t in trials])
    pool = qmc.Sobol(d=3, scramble=True, seed=seed + 104729 * index).random_base2(11)
    pool = np.vstack((pool, np.array(list(itertools.product((0., .5, 1.), repeat=3)))))
    pool = pool[np.min(np.linalg.norm(pool[:, None] - x[None, :], axis=2), axis=1) > 1e-6]
    kernel = ConstantKernel(1., (.01, 100.)) * Matern(length_scale=np.ones(3) * .3,
                length_scale_bounds=(.03, 3.), nu=2.5) + WhiteKernel(1e-4, (1e-8, .1))
    gp = GaussianProcessRegressor(kernel=kernel, alpha=1e-6, normalize_y=True,
                                  n_restarts_optimizer=2, random_state=(seed + index) % 2**32)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        gp.fit(x, y)
    mean, std = gp.predict(pool, return_std=True)
    std = np.maximum(std, 1e-12)
    improvement = float(np.min(y)) - mean - .01 * max(float(np.std(y)), .01)
    z = improvement / std
    ei = improvement * ndtr(z) + std * np.exp(-.5 * z * z) / np.sqrt(2 * np.pi)
    chosen = int(np.argmax(ei))
    return decode(pool[chosen]), {"method": "gp_expected_improvement", "index": index,
            "kernel": str(gp.kernel_), "expected_improvement": float(ei[chosen]),
            "predicted_objective": float(mean[chosen]), "predicted_std": float(std[chosen]),
            "fit_warnings": [str(w.message) for w in caught],
            "random_seed": (seed + index) % 2**32, "pool_seed": seed + 104729 * index}
