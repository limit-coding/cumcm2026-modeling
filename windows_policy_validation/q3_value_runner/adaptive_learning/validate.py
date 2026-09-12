"""Select on development maps, seal a candidate, and evaluate untouched test maps."""
import argparse
from pathlib import Path

from .common import check_study, digest, now, read, save, writer_lock
from .evaluate import candidate_id, evaluate_phase
from .make_splits import audit_splits
from .policy_factory import DEFAULTS, parameters
from .statistics import gates, paired


def freeze(study, *, workers=4):
    study = Path(study)
    with writer_lock(study):
        manifest = check_study(study)
        audit_splits(study)
        if (study / "candidate.json").exists():
            return load_candidate(study)
        state = read(study / "optimizer_state.json")
        if state["status"] != "trained" or state["pending"] is not None:
            raise RuntimeError("Finish the declared training budget before development selection")
        eligible = [t for t in state["trials"] if t["summary"]["all_valid"]]
        top = sorted(eligible, key=lambda t: (t["objective"], t["index"]))[:3]
        choices = {candidate_id(DEFAULTS): DEFAULTS}
        for trial in top:
            choices[trial["candidate_id"]] = trial["parameters"]
        baseline = evaluate_phase(study, "development", workers=workers, original=True)
        if not all(r["valid"] for r in baseline):
            raise RuntimeError("Development baseline failed; investigate before selection")
        summaries = {}
        for name, values in choices.items():
            rows = evaluate_phase(study, "development", values, workers=workers)
            summaries[name] = paired(rows, baseline)
            print(f"development {name}: gain={summaries[name].get('gain_pct')}%, "
                  f"valid={summaries[name]['all_valid']}", flush=True)
        valid = [name for name in choices if summaries[name]["all_valid"]]
        if not valid:
            raise RuntimeError("No candidate completed development correctly")
        selected = min(valid, key=lambda name: (summaries[name]["mean_delta_s"], name != candidate_id(DEFAULTS)))
        development = {"selection": "minimum development mean seconds/target among all-valid top-three training candidates and defaults",
                       "choices": choices, "summaries": summaries, "selected": selected}
        save(study / "development.json", development)
        candidate = {"schema_version": 1, "created_at": now(), "name": selected,
                     "parameters": choices[selected], "baseline": "bounded", "mode": 3,
                     "manifest_sha256": digest(manifest), "training_state_sha256": digest(state),
                     "development_sha256": digest(development),
                     "selection_phase": "development", "test_used_for_selection": False,
                     "same_as_baseline": choices[selected] == DEFAULTS}
        save(study / "candidate.json", candidate, exclusive=True)
        save(study / "candidate_seal.json", {"sha256": digest(candidate)}, exclusive=True)
        return candidate


def load_candidate(study):
    study = Path(study)
    candidate = read(study / "candidate.json")
    if digest(candidate) != read(study / "candidate_seal.json")["sha256"]:
        raise RuntimeError("Frozen candidate was modified")
    if candidate["manifest_sha256"] != digest(read(study / "manifest.json")):
        raise RuntimeError("Candidate belongs to another study")
    if candidate["training_state_sha256"] != digest(read(study / "optimizer_state.json")):
        raise RuntimeError("Training changed after freezing")
    if candidate["development_sha256"] != digest(read(study / "development.json")):
        raise RuntimeError("Development evidence changed after freezing")
    parameters(candidate["parameters"])
    return candidate


def validate(study, *, workers=4):
    study = Path(study)
    with writer_lock(study):
        manifest = check_study(study)
        audit = audit_splits(study)
        candidate = load_candidate(study)
        frozen_digest = digest(candidate)
        results = {}
        for phase in ("test", "stress"):
            baseline = evaluate_phase(study, phase, workers=workers, original=True)
            rows = evaluate_phase(study, phase, candidate["parameters"], workers=workers)
            results[phase] = paired(rows, baseline)
            print(f"{phase}: gain={results[phase].get('gain_pct')}%, "
                  f"valid={results[phase]['all_valid']}", flush=True)
        if digest(load_candidate(study)) != frozen_digest:
            raise RuntimeError("Candidate changed during validation")
        test_gates = gates(results["test"], manifest["protocol"])
        stress = results["stress"]
        stress_gates = {"all_valid": stress["all_valid"],
                        "mean_not_worse": stress["all_valid"] and stress["gain_pct"] >= 0,
                        "worst_case": stress["all_valid"] and stress["worst_regression_pct"] <= manifest["protocol"]["max_case_regression_pct"]}
        passed = all(test_gates.values()) and all(stress_gates.values()) and not candidate["same_as_baseline"]
        result = {"created_at": now(), "candidate_sha256": frozen_digest,
                  "candidate": candidate, "split_audit": audit, "results": results,
                  "test_gates": test_gates, "stress_gates": stress_gates,
                  "eligible_for_official_validation": passed, "adopted": False,
                  "decision": "eligible for independent official validation" if passed else "retain frozen bounded baseline",
                  "source": "synthetic independent validation; no official performance claim"}
        save(study / "validation.json", result)
        write_report(study, result)
        return result


def write_report(study, result):
    candidate = result["candidate"]
    lines = ["# 第三问跨局参数学习：独立验证", "",
             "本地合成场景结果，不是官方成绩。训练方法为贝叶斯优化，未训练深度强化学习控制器。", "",
             f"结论：{'可进入官方独立验证' if result['eligible_for_official_validation'] else '保留原 bounded'}。本程序不自动替换默认策略。", "",
             f"候选：`{candidate['name']}`；与默认参数相同：`{candidate['same_as_baseline']}`。", "",
             f"参数：`{candidate['parameters']}`。", "",
             "| 阶段 | 地图数 | 原版秒/目标 | 候选秒/目标 | 节省 | 95%配对区间 | 全部有效 |",
             "|---|---:|---:|---:|---:|---|---|"]
    for phase, summary in result["results"].items():
        if summary["all_valid"]:
            ci = summary["gain_ci95_pct"]
            lines.append(f"| {phase} | {summary['cases']} | {summary['baseline_mean']:.4f} | "
                         f"{summary['candidate_mean']:.4f} | {summary['gain_pct']:.4f}% | "
                         f"[{ci[0]:.4f}%, {ci[1]:.4f}%] | 是 |")
        else:
            lines.append(f"| {phase} | {summary['cases']} | — | — | — | 不删除失败后比较效率 | 否 |")
    lines += ["", "## 判定条件", "", f"最终测试：`{result['test_gates']}`", "",
              f"压力测试：`{result['stress_gates']}`", "",
              "参数仅在训练阶段更新，开发集选候选，冻结后访问最终测试集。置信区间按目标数分层重采样整张地图的配对结果。", "",
              "训练集、开发集的收益含选择偏差，不能替代此处独立结果。不同生成分布与官方迁移仍需后续验证。", "",
              "数据：manifest.json、splits.json、optimizer_state.json、development.json、candidate.json、validation.json，",
              "以及 runs/ 下逐场摘要和压缩动作/决策日志。"]
    Path(study, "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["freeze", "test"])
    parser.add_argument("--study", required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    result = (freeze if args.command == "freeze" else validate)(args.study, workers=args.workers)
    print(result.get("decision", result.get("name")), flush=True)


if __name__ == "__main__":
    main()
