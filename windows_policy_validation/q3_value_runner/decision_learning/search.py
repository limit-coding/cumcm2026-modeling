"""Cross-entropy episodic policy search and matched-budget random controls.

Weights parameterize state-dependent decision rules, not a memorized action tape.
This is derivative-free policy search, not PPO or a neural value learner.
"""
import numpy as np
from .policy import SPACE, DEFAULTS
from .common import normalize_spec
from .evaluate import candidate_id


def active_names(mode):
    common = ["bundle_weight", "bundle_threshold", "detour"]
    if mode in ("sensing", "joint"):
        common += ["bundle_radius", "bundle_density"]
    if mode in ("local", "joint"):
        common += [n for n in SPACE if n.startswith("local_")]
    if mode in ("macro", "joint"):
        common += [n for n in SPACE if n.startswith("macro_")]
    return common


def vector(spec, names):
    return np.array([(spec["weights"][n] - SPACE[n][0]) / (SPACE[n][1] - SPACE[n][0]) for n in names])


def decode(v, names, mode, anchor=None):
    weights = dict(DEFAULTS if anchor is None else anchor["weights"])
    for x, n in zip(v, names):
        lo, hi, _ = SPACE[n]
        weights[n] = round(float(lo + np.clip(x, 0., 1.) * (hi - lo)), 8)
    return normalize_spec(dict(mode=mode, weights=weights))


def screen_design():
    specs = []
    def add(mode, **weights):
        specs.append(normalize_spec(dict(mode=mode, weights=weights)))
    add("identity")
    for weight in (0., .25, .75, 1., 1.25):
        add("identity", bundle_weight=weight)
    for slope in (-.5, .5):
        add("sensing", bundle_radius=slope)
        add("sensing", bundle_density=slope)
    add("sensing")
    for future in (.3, .5, .75, 1., 1.25, 1.5):
        for continuation in (0., .25, .5):
            add("local", local_future=future, local_continue=continuation)
    add("local", local_ready=15.)
    add("local", local_radius=-.5)
    add("local", local_radius=.5)
    for guard in (0., 20., 60.):
        for persist in (0., 20., 50.):
            add("macro", macro_guard=guard, macro_persist=persist)
    for bias in (-.5, .5):
        add("macro", macro_scan=bias, macro_guard=20.)
    for latency in (0., .5):
        add("macro", macro_latency=latency, macro_guard=20.)
    add("macro", macro_ready=40.)
    add("macro", macro_uncertainty=.75)
    add("joint")
    add("joint", local_future=.75, macro_guard=60.)
    add("joint", local_future=.75, local_continue=.25, macro_persist=30.)
    return list({candidate_id(s): s for s in specs}.values())


def initial_state(cohort, ranked_specs):
    candidates = [r for r in ranked_specs if r["spec"]["mode"] == cohort["mode"]]
    best = min(candidates, key=lambda r: r["fitness"])
    names = active_names(cohort["mode"])
    return dict(**cohort, names=names, mean=vector(best["spec"], names).tolist(),
                std=[.18] * len(names), incumbent=best["spec"])


def propose(state, generation, population):
    rng = np.random.default_rng(state["seed"] + generation * 100003)
    mean, std = np.asarray(state["mean"]), np.asarray(state["std"])
    vectors = [vector(state["incumbent"], state["names"]), mean]
    while len(vectors) < population:
        noise = rng.normal(size=len(mean)) * std
        vectors.extend([mean + noise, mean - noise])
    return [decode(v, state["names"], state["mode"], state["incumbent"]) for v in vectors[:population]]


def update(state, trials, elite_count):
    ranked = sorted(trials, key=lambda r: (r["fitness"], candidate_id(r["spec"])))
    unique = list({candidate_id(r["spec"]): r for r in ranked}.values())
    elite = unique[:min(elite_count, len(unique))]
    x = np.array([vector(r["spec"], state["names"]) for r in elite])
    mean = .4 * np.asarray(state["mean"]) + .6 * x.mean(axis=0)
    std = np.maximum(.035, .4 * np.asarray(state["std"]) + .6 * x.std(axis=0))
    return {**state, "mean": mean.tolist(), "std": std.tolist(), "incumbent": ranked[0]["spec"]}


def random_control(anchor, seed, size):
    names = active_names("joint")
    rng = np.random.default_rng(seed)
    center = vector(anchor, names)
    return [decode(center + .18 * rng.normal(size=len(names)), names, "joint", anchor) for _ in range(size)]


def fitness(candidate, baseline):
    c = {r["case"]["id"]: r for r in candidate}
    b = {r["case"]["id"]: r for r in baseline}
    if len(c) != len(candidate) or c.keys() != b.keys():
        raise ValueError("Unpaired training maps")
    if any(not r["valid"] for r in b.values()):
        raise RuntimeError("Baseline failed")
    if any(not r["valid"] for r in c.values()):
        return 1e6 + sum(not r["valid"] for r in c.values())
    if any(c[k]["case"]["scenario_sha256"] != b[k]["case"]["scenario_sha256"] for k in c):
        raise ValueError("Unpaired training scene contents")
    return float(np.mean([c[k]["seconds_per_target"] - b[k]["seconds_per_target"] for k in c]))
