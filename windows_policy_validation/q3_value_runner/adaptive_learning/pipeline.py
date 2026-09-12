"""Run one fixed local research budget, including a checkpoint/resume boundary."""
import argparse
from pathlib import Path
import subprocess
import sys

from .common import check_study, digest, now, read, save
from .make_splits import make_splits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True)
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--trials", type=int, default=24)
    parser.add_argument("--initial", type=int, default=8)
    parser.add_argument("--learner-seed", type=int, default=120912)
    parser.add_argument("--split-seed", type=int, default=2026091201)
    args = parser.parse_args()
    study = Path(args.study)
    if not (study / "manifest.json").exists():
        make_splits(study, seed=args.split_seed)
    else:
        manifest = check_study(study)
        if manifest["split_seed"] != args.split_seed:
            raise RuntimeError("Pipeline split seed differs from existing study")
    basic = ["--study", str(study), "--workers", str(args.workers)]
    training = basic + ["--trials", str(args.trials), "--initial", str(args.initial),
                        "--learner-seed", str(args.learner_seed)]
    # Separate processes exercise actual persistence and reloading of the optimizer.
    if not (study / "candidate.json").exists():
        subprocess.run([sys.executable, "-B", "-m", "adaptive_learning.train", *training,
                        "--until", str(args.initial)], check=True)
        checkpoint = read(study / "optimizer_state.json")
        before = digest(checkpoint["trials"][:args.initial])
        subprocess.run([sys.executable, "-B", "-m", "adaptive_learning.train", *training], check=True)
        after = read(study / "optimizer_state.json")
        if digest(after["trials"][:args.initial]) != before:
            raise RuntimeError("Resume changed previously completed learning trials")
        save(study / "resume_check.json", {"passed": True, "prefix_trials": args.initial,
             "prefix_sha256": before, "total_trials": len(after["trials"]), "checked_at": now()})
        subprocess.run([sys.executable, "-B", "-m", "adaptive_learning.validate", "freeze", *basic], check=True)
    subprocess.run([sys.executable, "-B", "-m", "adaptive_learning.validate", "test", *basic], check=True)
    result = read(study / "validation.json")
    save(study / "COMPLETE.json", {"finished_at": now(), "validation_sha256": digest(result),
         "decision": result["decision"], "official_tests_started": False})
    print(result["decision"], flush=True)


if __name__ == "__main__":
    main()
