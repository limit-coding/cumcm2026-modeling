"""Run, resume and freeze a decision-policy experiment with independent confirmation."""
import argparse
from pathlib import Path
import numpy as np
from adaptive_learning.common import read, save, now, digest, canonical, writer_lock
from adaptive_learning.statistics import paired, gates
from .common import check_study, normalize_spec
from .study import create
from .evaluate import evaluate_many, candidate_id
from . import search

BASELINE = normalize_spec({"mode": "bounded"})
LEARNED = normalize_spec({"mode": "identity"})


def training_rows(specs, results, baseline, origin):
    return [dict(spec=s, candidate_id=candidate_id(s), fitness=search.fitness(results[candidate_id(s)], baseline),
                 origin=origin, cases=len(baseline), failures=sum(not r["valid"] for r in results[candidate_id(s)]))
            for s in {candidate_id(s): normalize_spec(s) for s in specs}.values()]


def run(study, workers=40, stop_after="test"):
    study = Path(study).resolve()
    with writer_lock(study):
        manifest = check_study(study)
        contract = manifest["contract"]
        ids = contract["small_train_ids"]
        baseline_id, learned_id = candidate_id(BASELINE), candidate_id(LEARNED)
        # This contract forbids resuming training after a candidate was frozen.
        if not (study / "candidate.json").exists():
            screen_specs = search.screen_design()
            if not (study / "screen.json").exists():
                save(study / "screen_pending.json", dict(created_at=now(), specs=screen_specs, case_ids=ids))
                rows = evaluate_many(study, "train", [BASELINE] + screen_specs, workers=workers, case_ids=ids)
                screen = training_rows(screen_specs, rows, rows[baseline_id], "screen")
                save(study / "screen.json", dict(completed_at=now(), trials=screen))
            screen = read(study / "screen.json")["trials"]
            print(canonical({"stage": "screen_complete", "best": min(screen, key=lambda r: r["fitness"])}), flush=True)
            if stop_after == "screen":
                return
            states = [search.initial_state(cohort, screen) for cohort in contract["cohorts"]]
            history = list(screen)
            for generation in range(contract["generations"]):
                path = study / f"generation_{generation:02d}.json"
                if path.exists():
                    saved = read(path)
                    states = saved["next_states"]
                    history += saved["trials"]
                    continue
                groups = [search.propose(s, generation, contract["population"]) for s in states]
                specs = [s for group in groups for s in group]
                save(study / f"generation_{generation:02d}_pending.json",
                     dict(created_at=now(), states=states, groups=groups, case_ids=ids))
                rows = evaluate_many(study, "train", [BASELINE] + specs, workers=workers, case_ids=ids)
                trials, next_states = [], []
                for state, group in zip(states, groups):
                    group_rows = training_rows(group, rows, rows[baseline_id], f"cem_{state['mode']}_{state['seed']}_g{generation}")
                    trials += group_rows
                    next_states.append(search.update(state, group_rows, contract["elite_count"]))
                save(path, dict(completed_at=now(), trials=trials, next_states=next_states))
                states = next_states
                history += trials
                print(canonical({"stage": "generation_complete", "generation": generation,
                                 "best": min(trials, key=lambda r: r["fitness"])}), flush=True)
            if not (study / "random_control.json").exists():
                anchor = min((r for r in screen if r["spec"]["mode"] == "joint"), key=lambda r: r["fitness"])["spec"]
                specs = search.random_control(anchor, contract["random_control_seed"], contract["random_control_trials"])
                save(study / "random_control_pending.json", dict(created_at=now(), specs=specs, case_ids=ids))
                rows = evaluate_many(study, "train", [BASELINE] + specs, workers=workers, case_ids=ids)
                trials = training_rows(specs, rows, rows[baseline_id], "random_control_joint")
                save(study / "random_control.json", dict(completed_at=now(), trials=trials))
            history += read(study / "random_control.json")["trials"]
            # Include each search restart and each architecture before filling by rank.
            all_ranked = sorted(history, key=lambda r: (r["fitness"], r["candidate_id"]))
            chosen = {}
            def add(row):
                if len(chosen) < contract["full_train_finalists_max"]:
                    chosen[row["candidate_id"]] = row["spec"]
            for state in states:
                add(next(r for r in all_ranked if r["candidate_id"] == candidate_id(state["incumbent"])))
            for mode in ("identity", "sensing", "local", "macro", "joint"):
                add(next(r for r in all_ranked if r["spec"]["mode"] == mode))
            add(min(read(study / "random_control.json")["trials"], key=lambda r: r["fitness"]))
            for row in all_ranked:
                add(row)
            specs = list(chosen.values())
            if not (study / "full_training.json").exists():
                save(study / "full_training_pending.json", dict(created_at=now(), specs=specs))
                rows = evaluate_many(study, "train", [BASELINE, LEARNED] + specs, workers=workers)
                trials = training_rows(specs, rows, rows[baseline_id], "full_training")
                summaries = {candidate_id(s): paired(rows[candidate_id(s)], rows[baseline_id]) for s in specs}
                save(study / "full_training.json", dict(completed_at=now(), trials=trials, summaries=summaries,
                                                        history=history))
            full = read(study / "full_training.json")
            print(canonical({"stage": "training_complete", "best": min(full["trials"], key=lambda r: r["fitness"])}), flush=True)
            if stop_after == "train":
                return
            ranked = sorted(full["trials"], key=lambda r: (r["fitness"], r["candidate_id"]))
            dev_specs = {candidate_id(LEARNED): LEARNED}
            for mode in ("sensing", "local", "macro", "joint"):
                found = next((r for r in ranked if r["spec"]["mode"] == mode), None)
                if found:
                    dev_specs[found["candidate_id"]] = found["spec"]
            for row in ranked:
                if len(dev_specs) >= contract["development_finalists_max"]:
                    break
                dev_specs[row["candidate_id"]] = row["spec"]
            if not (study / "development.json").exists():
                save(study / "development_pending.json", dict(created_at=now(), specs=list(dev_specs.values())))
                rows = evaluate_many(study, "development", [BASELINE] + list(dev_specs.values()), workers=workers)
                summaries = {key: paired(rows[key], rows[baseline_id]) for key in dev_specs}
                # Development screens reliability before selecting the fastest mean.
                eligible = [key for key, s in summaries.items() if s["all_valid"]
                            and s["worst_regression_pct"] <= 10.
                            and all(v["regression_pct"] <= 1. for v in s["by_count"].values())]
                if eligible:
                    winner = min(eligible, key=lambda key: summaries[key]["candidate_mean"])
                    selected = dev_specs[winner]
                    if summaries[winner]["candidate_mean"] >= summaries[winner]["baseline_mean"]:
                        selected = BASELINE
                else:
                    selected = BASELINE
                save(study / "development.json", dict(completed_at=now(), specs=dev_specs,
                         summaries=summaries, eligible=eligible, selected_spec=selected))
            development = read(study / "development.json")
            print(canonical({"stage": "development_complete", "selected": development["selected_spec"]}), flush=True)
            if stop_after == "development":
                return
            candidate = dict(created_at=now(), spec=development["selected_spec"],
                             candidate_id=candidate_id(development["selected_spec"]),
                             manifest_sha256=digest(manifest), development_sha256=digest(development))
            save(study / "candidate.json", candidate, exclusive=True)
            save(study / "candidate_seal.json", dict(candidate_sha256=digest(candidate)), exclusive=True)
        candidate = read(study / "candidate.json")
        if digest(candidate) != read(study / "candidate_seal.json")["candidate_sha256"]:
            raise ValueError("Frozen candidate was changed")
        summaries, controls = {}, {}
        for phase in ("test", "stress"):
            rows = evaluate_many(study, phase, [BASELINE, LEARNED, candidate["spec"]], workers=workers)
            summaries[phase] = paired(rows[candidate["candidate_id"]], rows[baseline_id], resamples=10000)
            controls[phase] = paired(rows[candidate["candidate_id"]], rows[learned_id], resamples=10000)
        checks = gates(summaries["test"], manifest["protocol"])
        checks["beats_learning_version"] = controls["test"]["all_valid"] and controls["test"].get("gain_ci95_pct", [0])[0] > 0
        stress = summaries["stress"]
        checks["stress"] = stress["all_valid"] and stress.get("gain_pct", -1) >= 0 and stress.get("worst_regression_pct", 100) <= 10
        result = dict(completed_at=now(), candidate=candidate, against_bounded=summaries,
                      against_learned=controls, gates=checks, adopt=all(checks.values()))
        save(study / "validation.json", result)
        print(canonical({"stage": "confirmation_complete", **result}), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", required=True)
    p.add_argument("--workers", type=int, default=40)
    p.add_argument("--seed", type=int, default=2026091217)
    p.add_argument("--create", action="store_true")
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--stop-after", choices=("screen", "train", "development", "test"), default="test")
    args = p.parse_args()
    if args.create:
        options = dict(per_count=(1, 1, 1, 1), population=4, generations=1) if args.smoke else {}
        create(args.study, seed=args.seed, **options)
    run(args.study, workers=args.workers, stop_after=args.stop_after)


if __name__ == "__main__":
    main()
