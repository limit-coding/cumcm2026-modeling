"""Persist disjoint full scenarios before any training or model selection."""
import argparse
from pathlib import Path

from .common import digest, environment, now, read, revision, save, source_manifest, writer_lock
from .policy_factory import SPACE, check_baseline

PHASES = ("train", "development", "test", "stress")
LAYOUTS = ("uniform", "boundary", "clustered", "minimum_radius")
ERRORS = ("zero", "constant_positive", "constant_negative", "hashed", "smooth")


def make_splits(study, *, seed=2026091201, train_per_count=10, development_per_count=20,
                test_per_count=100, stress_per_count=20):
    check_baseline()
    from jammer_sim.scenario import generate
    study = Path(study)
    sizes = (train_per_count, development_per_count, test_per_count, stress_per_count)
    if type(seed) is not int or not 0 <= seed < 2**40:
        raise ValueError("Manifest seed must be an integer in [0, 2**40)")
    if any(type(n) is not int or not 1 <= n <= 10000 for n in sizes):
        raise ValueError("Split sizes must be integers in [1, 10000] per target count")
    with writer_lock(study):
        if (study / "splits.json").exists() or (study / "manifest.json").exists():
            raise FileExistsError("Preserve existing study; choose a new directory")
        splits = {phase: [] for phase in PHASES}
        for phase_index, (phase, size) in enumerate(zip(PHASES, sizes)):
            for count in range(10, 17):
                for index in range(size):
                    # Separate phase/count offsets; no shared seeds even across error variants.
                    case_seed = seed * 1_000_000 + phase_index * 100_000 + (count - 10) * 10_000 + index
                    layout = LAYOUTS[(index + count - 10) % 4]
                    error = ERRORS[(index // 4 + count - 10) % 5]
                    kwargs = {}
                    if phase == "stress":
                        # Held-out error structure, beyond a change of random seed.
                        error = "smooth" if index % 2 == 0 else "hashed"
                        kwargs = {"error_per_channel": True, "error_scale_m": (25., 800.)[(index // 2) % 2]}
                    scenario = generate(seed=case_seed, count=count, layout=layout, error_model=error, **kwargs)
                    data = scenario.to_dict()
                    case_id = f"{phase}_n{count}_{index:05d}"
                    relative = f"scenarios/{case_id}.json"
                    save(study / relative, data, exclusive=True)
                    splits[phase].append({"id": case_id, "path": relative, "seed": case_seed,
                                          "count": count, "layout": layout, "error": error,
                                          "scenario_sha256": digest(data)})
        save(study / "splits.json", splits, exclusive=True)
        manifest = {"schema_version": 1, "created_at": now(), "git_revision": revision(),
                    "source": "local synthetic scenarios, not official scores", "mode": 3,
                    "baseline": "bounded", "search_space": SPACE, "split_seed": seed,
                    "sizes_per_count": dict(zip(PHASES, sizes)), "splits_sha256": digest(splits),
                    "source_hashes": source_manifest(), "environment": environment(),
                    "protocol": {"minimum_gain_pct": 0.5, "max_count_regression_pct": 1.0,
                                 "max_case_regression_pct": 10.0, "p95_may_increase": False,
                                 "all_runs_must_be_valid": True, "confirmation_budget_fixed": True,
                                 "note": "Research adoption gates; not a mathematical reliability guarantee"}}
        save(study / "manifest.json", manifest, exclusive=True)
    audit_splits(study)
    return manifest


def audit_splits(study):
    study = Path(study)
    splits = read(study / "splits.json")
    if set(splits) != set(PHASES):
        raise ValueError("Missing or unknown phase")
    seen_seeds, seen_hashes, seen_ids = set(), set(), set()
    for phase, records in splits.items():
        if not records:
            raise ValueError("Empty split")
        for record in records:
            data = read(study / record["path"])
            value = digest(data)
            if value != record["scenario_sha256"] or data["seed"] != record["seed"]:
                raise ValueError("Scenario integrity failed")
            if len(data["targets"]) != record["count"]:
                raise ValueError("Target-count manifest mismatch")
            if record["seed"] in seen_seeds or value in seen_hashes or record["id"] in seen_ids:
                raise ValueError("Duplicate or leaking scene")
            seen_seeds.add(record["seed"]); seen_hashes.add(value); seen_ids.add(record["id"])
    return {"passed": True, "cases": len(seen_ids), "splits": {k: len(v) for k, v in splits.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--seed", type=int, default=2026091201)
    for name, size in (("train", 10), ("development", 20), ("test", 100), ("stress", 20)):
        parser.add_argument(f"--{name}-per-count", type=int, default=size)
    args = vars(parser.parse_args())
    make_splits(**args)
    print(audit_splits(args["study"]), flush=True)


if __name__ == "__main__":
    main()
