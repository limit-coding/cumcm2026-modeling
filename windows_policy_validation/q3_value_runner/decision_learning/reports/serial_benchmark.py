"""Post-confirmation serial latency and cross-platform action reproducibility check."""
import argparse
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from adaptive_learning.common import read, save, now, environment, digest
from decision_learning.reports.final_comparison import BOUNDED, LEARNED, key


def run(study, output):
    study, output = Path(study), Path(output)
    sealed = read(study / "candidate.json")
    if digest(sealed) != read(study / "candidate_seal.json")["sha256"]:
        raise ValueError("Candidate seal differs")
    selected = sealed["candidate"]
    records = read(study / "splits.json")["test"]
    sample = [next(r for r in records if r["count"] == n) for n in range(10, 17)]
    result = []
    for label, candidate in (("bounded", BOUNDED), ("old learned", LEARNED), ("selected", selected)):
        rows = []
        for record in sample:
            path = study / record["path"]
            folder = output / "runs" / label.replace(" ", "_") / key(candidate) / record["id"]
            if candidate["family"] == "cem":
                from decision_learning.evaluate import run_case
                row = run_case(path, candidate["spec"], log_directory=folder)
            else:
                from decision_value.evaluate import run_case
                model = read(study / "models" / (candidate["spec"]["model_sha256"] + ".json"))
                row = run_case(path, candidate["spec"], model=model, log_directory=folder)
            reference = read(study / "runs/test" / key(candidate) / record["id"] / "summary.json")
            row.update(case=record, source="post-confirmation serial portability check", label=label,
                       matches_confirmation_trace=row["action_trace_sha256"] == reference["action_trace_sha256"],
                       matches_confirmation_cost=row["virtual_time_s"] == reference["virtual_time_s"])
            save(folder / "summary.json", row)
            rows.append(row)
        result.append(dict(label=label, cases=len(rows), wall_mean_s=statistics.mean(r["wall_time_s"] for r in rows),
                           wall_median_s=statistics.median(r["wall_time_s"] for r in rows), wall_max_s=max(r["wall_time_s"] for r in rows),
                           all_valid=all(r["valid"] for r in rows),
                           all_traces_match=all(r["matches_confirmation_trace"] for r in rows),
                           all_costs_match=all(r["matches_confirmation_cost"] for r in rows)))
        print(result[-1], flush=True)
    summary = dict(created_at=now(), environment=environment(), candidate_sha256=digest(sealed),
                   map_rule="First prespecified test case for each target count; no selection on outcomes", results=result,
                   passed=all(r["all_valid"] and r["all_traces_match"] and r["all_costs_match"] for r in result))
    save(output / "serial_benchmark.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    run(args.study, args.output)
