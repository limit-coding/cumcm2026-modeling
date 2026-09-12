"""Complete, disjoint synthetic maps and prespecified experiment budgets."""
from pathlib import Path
from adaptive_learning.common import save, read, now, digest, environment, revision, writer_lock
from adaptive_learning.policy_factory import check_baseline
from adaptive_learning.make_splits import audit_splits
from .common import source_manifest
from .policy import SPACE


def create(study, *, seed=2026091217, per_count=(20, 20, 100, 20), population=12, generations=4):
    check_baseline()
    from jammer_sim.scenario import generate
    study = Path(study)
    with writer_lock(study):
        if (study / "manifest.json").exists():
            raise FileExistsError(study)
        splits = {}
        for phase_index, (phase, size) in enumerate(zip(("train", "development", "test", "stress"), per_count)):
            records = []
            for count in range(10, 17):
                for index in range(size):
                    case_seed = seed * 1000000 + phase_index * 100000 + (count - 10) * 10000 + index
                    layout = ("uniform", "boundary", "clustered", "minimum_radius")[(index + count - 10) % 4]
                    error = ("zero", "constant_positive", "constant_negative", "hashed", "smooth")[(index // 4 + count - 10) % 5]
                    kwargs = {}
                    if phase == "stress":
                        error = "smooth" if index % 2 == 0 else "hashed"
                        kwargs = dict(error_per_channel=True, error_scale_m=(25., 800.)[(index // 2) % 2])
                    scenario = generate(seed=case_seed, count=count, layout=layout, error_model=error, **kwargs).to_dict()
                    case_id = f"{phase}_n{count}_{index:05d}"
                    relative = f"scenarios/{case_id}.json"
                    save(study / relative, scenario, exclusive=True)
                    records.append(dict(id=case_id, path=relative, seed=case_seed, count=count,
                                        layout=layout, error=error, scenario_sha256=digest(scenario)))
            splits[phase] = records
        save(study / "splits.json", splits, exclusive=True)
        selected_indices = sorted(set(min(per_count[0] - 1, n) for n in (0, 3, 7, 10, 14, 18)))
        small_ids = [r["id"] for r in splits["train"] if int(r["id"].rsplit("_", 1)[1]) in selected_indices]
        contract = dict(population=population, generations=generations, elite_count=max(3, population // 4),
                        cohorts=[dict(mode=mode, seed=s) for mode, s in
                                 (("sensing", 1701), ("local", 1702), ("local", 1703),
                                  ("macro", 1704), ("joint", 1705), ("joint", 1706), ("joint", 1707))],
                        random_control_seed=1799, random_control_trials=population * generations,
                        small_train_ids=small_ids, full_train_finalists_max=16,
                        development_finalists_max=6, objective="undiscounted episode time / N; equal map weight",
                        selection="training-only rank; development chooses one frozen candidate")
        manifest = dict(created_at=now(), source="synthetic_not_official", mode=3, split_seed=seed,
                        git_revision=revision(), per_count=list(per_count), contract=contract, search_space=SPACE,
                        environment=environment(), source_hashes=source_manifest(), splits_sha256=digest(splits),
                        protocol=dict(minimum_gain_pct=.5, max_count_regression_pct=1.,
                                      max_case_regression_pct=10., p95_may_increase=False))
        save(study / "manifest.json", manifest, exclusive=True)
    return {"manifest": manifest, "split_audit": audit_splits(study)}
