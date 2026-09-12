"""Train, atomically checkpoint, and resume the local Q3 Bayesian optimizer."""
import argparse
from pathlib import Path

from .common import check_study, digest, now, read, save, writer_lock
from .evaluate import candidate_id, evaluate_phase
from .make_splits import audit_splits
from .optimizer import propose
from .statistics import objective, paired


def train(study, *, trials=24, initial=8, learner_seed=120912, workers=4, until=None):
    if type(trials) is not int or trials < initial or initial < 6:
        raise ValueError("Require trials >= initial >= 6")
    if not 0 <= learner_seed < 2**30:
        raise ValueError("Learner seed must be in [0, 2**30)")
    if until is not None and not 0 <= until <= trials:
        raise ValueError("until must be between 0 and the declared trial budget")
    study = Path(study)
    with writer_lock(study):
        manifest = check_study(study)
        audit_splits(study)
        if (study / "candidate.json").exists():
            raise RuntimeError("Candidate is frozen; training may not continue in this study")
        contract = {"manifest_sha256": digest(manifest), "trials": trials,
                    "initial": initial, "learner_seed": learner_seed,
                    "optimizer": "sklearn Matérn GP + expected improvement, 2048 Sobol points + grid"}
        state_path = study / "optimizer_state.json"
        if state_path.exists():
            state = read(state_path)
            if state["contract"] != contract:
                raise RuntimeError("Resume must preserve the optimizer, seed and declared budget")
        else:
            state = {"schema_version": 1, "contract": contract, "trials": [], "pending": None,
                     "created_at": now(), "status": "training"}
            save(state_path, state)
        limit = trials if until is None else until
        if len(state["trials"]) >= limit:
            return state
        baseline = evaluate_phase(study, "train", workers=workers, original=True)
        if not all(r["valid"] for r in baseline):
            raise RuntimeError("Training baseline contains failures; inspect saved evidence")
        while len(state["trials"]) < limit:
            index = len(state["trials"])
            if state["pending"] is None:
                values, proposal = propose(state["trials"], seed=learner_seed, initial=initial)
                state["pending"] = {"index": index, "parameters": values, "proposal": proposal}
                save(state_path, state)
            pending = state["pending"]
            print(f"trial {index + 1}/{trials} {pending['proposal']['method']} {pending['parameters']}", flush=True)
            rows = evaluate_phase(study, "train", pending["parameters"], workers=workers)
            summary = paired(rows, baseline)
            from .policy_factory import DEFAULTS
            if pending["parameters"] == DEFAULTS and (not summary["all_valid"] or summary["changed_traces"] != 0):
                raise RuntimeError("Default-parameter controller does not reproduce frozen bounded")
            trial = {**pending, "candidate_id": candidate_id(pending["parameters"]),
                     "summary": summary, "objective": objective(summary), "completed_at": now()}
            # Persist the learning update before proposing the next parameter vector.
            state["trials"].append(trial)
            state["pending"] = None
            state["status"] = "trained" if len(state["trials"]) == trials else "training"
            save(state_path, state)
            print(f"  mean paired delta={trial['objective']:.6f} s/target; "
                  f"changed traces={summary.get('changed_traces')}; valid={summary['all_valid']}", flush=True)
        return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--trials", type=int, default=24)
    parser.add_argument("--initial", type=int, default=8)
    parser.add_argument("--learner-seed", type=int, default=120912)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--until", type=int)
    args = vars(parser.parse_args())
    result = train(**args)
    print(f"Saved {len(result['trials'])} completed trials; status={result['status']}", flush=True)


if __name__ == "__main__":
    main()
