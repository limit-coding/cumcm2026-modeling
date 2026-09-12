"""Paired summaries; selection and confirmation use separate complete scenes."""
import numpy as np


def paired(candidate, baseline, *, bootstrap_seed=90317, resamples=2000):
    if len(candidate) != len(baseline) or not candidate:
        raise ValueError("Nonempty, equal-size paired samples required")
    c = {r["case"]["id"]: r for r in candidate}
    b = {r["case"]["id"]: r for r in baseline}
    if len(c) != len(candidate) or len(b) != len(baseline) or c.keys() != b.keys():
        raise ValueError("Duplicate or unmatched scenario ids")
    keys = sorted(c)
    for key in keys:
        if c[key]["case"]["scenario_sha256"] != b[key]["case"]["scenario_sha256"]:
            raise ValueError("Same id does not imply same map")
    bad_c = [key for key in keys if not c[key]["valid"]]
    bad_b = [key for key in keys if not b[key]["valid"]]
    result = {"cases": len(keys), "candidate_failures": bad_c, "baseline_failures": bad_b,
              "all_valid": not bad_c and not bad_b}
    if not result["all_valid"]:
        # Do not make an efficiency claim after deleting failures.
        return result
    a = np.array([c[k]["seconds_per_target"] for k in keys])
    ref = np.array([b[k]["seconds_per_target"] for k in keys])
    counts = np.array([c[k]["case"]["count"] for k in keys])
    delta = a - ref
    groups = {int(n): np.flatnonzero(counts == n) for n in np.unique(counts)}
    rng = np.random.default_rng(bootstrap_seed)
    # Resample pairs within target-count strata, retaining each stratum's design weight.
    draws = np.column_stack([rng.choice(ix, (resamples, len(ix)), replace=True) for ix in groups.values()])
    gain_draws = (ref[draws].mean(axis=1) - a[draws].mean(axis=1)) / ref[draws].mean(axis=1) * 100
    low, high = np.quantile(gain_draws, [.025, .975])
    by_count = {str(n): {"cases": len(ix), "candidate_mean": float(a[ix].mean()),
                         "baseline_mean": float(ref[ix].mean()),
                         "regression_pct": float((a[ix].mean() / ref[ix].mean() - 1) * 100)}
                for n, ix in groups.items()}
    worst = int(np.argmax(a / ref - 1))
    result.update(candidate_mean=float(a.mean()), baseline_mean=float(ref.mean()),
                  mean_delta_s=float(delta.mean()), gain_pct=float((1 - a.mean() / ref.mean()) * 100),
                  gain_ci95_pct=[float(low), float(high)],
                  candidate_p95=float(np.quantile(a, .95)), baseline_p95=float(np.quantile(ref, .95)),
                  wins=int(np.sum(delta < -1e-8)), ties=int(np.sum(np.abs(delta) <= 1e-8)),
                  worst_case=keys[worst], worst_regression_pct=float((a[worst] / ref[worst] - 1) * 100),
                  by_count=by_count,
                  changed_traces=sum(c[k]["action_trace_sha256"] != b[k]["action_trace_sha256"] for k in keys),
                  interval="paired percentile bootstrap, stratified by target count; synthetic design only")
    return result


def objective(summary):
    if summary["baseline_failures"]:
        raise RuntimeError("Baseline failed; diagnose the study before optimizing")
    if summary["candidate_failures"]:
        return 1_000_000. + len(summary["candidate_failures"])
    return summary["mean_delta_s"]


def gates(summary, protocol):
    valid = summary["all_valid"]
    return {"all_valid": valid,
            "minimum_gain": valid and summary["gain_pct"] >= protocol["minimum_gain_pct"],
            "positive_interval": valid and summary["gain_ci95_pct"][0] > 0,
            "count_regression": valid and all(v["regression_pct"] <= protocol["max_count_regression_pct"]
                                               for v in summary["by_count"].values()),
            "worst_case": valid and summary["worst_regression_pct"] <= protocol["max_case_regression_pct"],
            "p95": valid and (protocol["p95_may_increase"] or summary["candidate_p95"] <= summary["baseline_p95"])}
