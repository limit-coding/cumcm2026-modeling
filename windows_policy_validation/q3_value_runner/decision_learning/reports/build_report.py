"""Build auditable result tables and figures from completed, sealed comparisons."""
import argparse
from collections import defaultdict
import csv
import gzip
import html
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from adaptive_learning.common import read, save, digest
from adaptive_learning.statistics import paired
from decision_learning.reports.final_comparison import key, BOUNDED, LEARNED


def load_rows(study, phase, candidate):
    return [read(study / "runs" / phase / key(candidate) / r["id"] / "summary.json")
            for r in read(study / "splits.json")[phase]]


def build(study, cem_study, value_study, output):
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    study, cem_study, value_study, output = map(Path, (study, cem_study, value_study, output))
    sizes = {phase: len(rows) for phase, rows in read(study / "splits.json").items()}
    cem_manifest = read(cem_study / "manifest.json")
    if (sizes != dict(development=140, test=700, stress=140)
            or cem_manifest["per_count"] != [20, 20, 100, 20]
            or cem_manifest["contract"]["generations"] != 4
            or cem_manifest["contract"]["population"] != 12):
        raise ValueError("This performance report requires the complete prespecified study, not a functional pilot")
    output.mkdir(parents=True, exist_ok=True)
    validation = read(study / "validation.json")
    manifest = read(study / "manifest.json")
    development = read(study / "development.json")
    final_audit = read(study / "independent_audit.json")
    cem_audit = read(cem_study / "independent_audit.json")
    value_audit = read(value_study / "independent_audit.json")
    selected = validation["candidate"]["candidate"]
    candidates = [BOUNDED, LEARNED, selected]
    labels = ["bounded", "old learned", "selected"]
    groups, costs, csv_rows, stats = {}, {}, [], {}
    for phase in ("test", "stress"):
        rows = [load_rows(study, phase, c) for c in candidates]
        for name, group in zip(labels, rows):
            costs[f"{phase}/{name}"] = {cost: statistics.mean(r["evaluation"]["cost_seconds"][cost] / r["case"]["count"] for r in group)
                                        for cost in ("move", "switch", "measure", "optical", "laser")}
            stats[f"{phase}/{name}"] = {field: statistics.mean(r["policy"].get(field, 0) for r in group)
                                        for field in ("scan_count", "measure_count", "switch_count", "failed_clears")}
            stats[f"{phase}/{name}"].update(
                actions=sum(r["evaluation"]["accepted_actions"] for r in group),
                changes=sum(r["policy"].get("decision_stats", {}).get("macro_changed", r["policy"].get("value_stats", {}).get("changes", 0)) for r in group))
        for i, record in enumerate(read(study / "splits.json")[phase]):
            csv_rows.append(dict(phase=phase, case=record["id"], count=record["count"], layout=record["layout"], error=record["error"],
                                 bounded_s_per_target=rows[0][i]["seconds_per_target"], learned_s_per_target=rows[1][i]["seconds_per_target"],
                                 selected_s_per_target=rows[2][i]["seconds_per_target"],
                                 gain_pct=(1 - rows[2][i]["seconds_per_target"] / rows[0][i]["seconds_per_target"]) * 100))
        groups[phase] = {}
        for field in ("count", "layout", "error"):
            for value in sorted({str(r["case"][field]) for r in rows[0]}):
                filtered = [[r for r in group if str(r["case"][field]) == value] for group in rows]
                groups[phase][f"{field}/{value}"] = paired(filtered[2], filtered[0], resamples=10000)
    with (output / "per_map_results.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)
    evidence = dict(validation=validation, final_audit=final_audit, cem_audit=cem_audit, value_audit=value_audit,
                    final_manifest=manifest, common_development=development,
                    value_collection=read(value_study / "collection.json"), value_models=read(value_study / "models.json"),
                    model_export=read(value_study / "model_export.json"),
                    by_group=groups, mean_cost_seconds_per_target=costs, decision_statistics=stats,
                    source="synthetic_not_official", validation_sha256=digest(validation))
    if selected["family"] == "cem":
        from decision_learning.evaluate import candidate_id
        name = candidate_id(selected["spec"])
        history = read(cem_study / "full_training.json")["history"]
        evidence["selected_training_origins"] = sorted({r["origin"] for r in history if r["candidate_id"] == name})
    serial_path = output / "serial_benchmark.json"
    if serial_path.exists():
        evidence["serial_benchmark"] = read(serial_path)
    for diagnostic in ("portability_diagnostic", "linux_serial_benchmark"):
        if (output / (diagnostic + ".json")).exists():
            evidence[diagnostic] = read(output / (diagnostic + ".json"))
    save(output / "report_data.json", evidence)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), layout="constrained")
    tests = [r for r in csv_rows if r["phase"] == "test"]
    a = np.array([r["bounded_s_per_target"] for r in tests])
    b = np.array([r["selected_s_per_target"] for r in tests])
    points = axes[0, 0].scatter(a, b, c=[r["count"] for r in tests], s=13, alpha=.55, cmap="viridis")
    fig.colorbar(points, ax=axes[0, 0], label="Target count", ticks=range(10, 17), shrink=.8)
    lo, hi = min(a.min(), b.min()), max(a.max(), b.max())
    axes[0, 0].plot([lo, hi], [lo, hi], "--", color="#718096")
    axes[0, 0].set(xlabel="Bounded: seconds per target", ylabel="Selected: seconds per target", title="700 paired held-out maps; below line is faster")
    names = [f"count/{n}" for n in range(10, 17)]
    gains = [groups["test"][n]["gain_pct"] for n in names]
    intervals = [groups["test"][n]["gain_ci95_pct"] for n in names]
    axes[0, 1].errorbar(range(10, 17), gains, yerr=[[g - ci[0] for g, ci in zip(gains, intervals)], [ci[1] - g for g, ci in zip(gains, intervals)]], fmt="o", capsize=3, color="#087f8c")
    axes[0, 1].axhline(0, color="#718096", linestyle="--")
    axes[0, 1].set(xlabel="Target count", ylabel="Gain vs bounded (%)", title="Paired 95% bootstrap intervals")
    axes[1, 0].hist([r["gain_pct"] for r in tests], bins=35, color="#087f8c", edgecolor="white")
    axes[1, 0].axvline(0, color="#aa4444", linestyle="--")
    axes[1, 0].set(xlabel="Per-map gain vs bounded (%)", ylabel="Maps", title="Individual-map improvements and regressions")
    bottom = np.zeros(3)
    for cost, color in zip(("move", "measure", "switch", "optical", "laser"), ("#254b62", "#087f8c", "#e4b363", "#aaa", "#ddd")):
        values = [costs[f"test/{label}"][cost] for label in labels]
        axes[1, 1].bar(labels, values, bottom=bottom, label=cost, color=color)
        bottom += np.array(values)
    axes[1, 1].set(ylabel="Mean seconds per target", title="Virtual-time cost decomposition")
    axes[1, 1].legend(fontsize=8)
    fig.savefig(output / "confirmation.png")
    plt.close(fig)
    extremes = [max(tests, key=lambda r: r["gain_pct"]), min(tests, key=lambda r: r["gain_pct"])]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), layout="constrained")
    for ax, sample, title in zip(axes, extremes, ("Largest improvement", "Largest regression")):
        record = next(r for r in read(study / "splits.json")["test"] if r["id"] == sample["case"])
        for candidate, label, color in ((BOUNDED, "bounded", "#8b98a5"), (selected, "selected", "#087f8c")):
            path = study / "runs/test" / key(candidate) / record["id"] / "events.jsonl.gz"
            locations = [[0., 0.]]
            with gzip.open(path, "rt", encoding="utf-8") as stream:
                for event in map(json.loads, stream):
                    if event["kind"] == "request" and event["request"].get("position") is not None:
                        p = event["request"]["position"]
                        q = [p["x"], p["y"]] if isinstance(p, dict) else p
                        if q != locations[-1]:
                            locations.append(q)
            xy = np.asarray(locations)
            ax.plot(xy[:, 0], xy[:, 1], "-o", linewidth=.8, markersize=2, alpha=.8, label=label, color=color)
        ax.add_patch(plt.Circle((0, 0), 1800, fill=False, linestyle="--", color="#b8c1cb"))
        ax.scatter([0], [0], marker="*", s=70, color="#e4b363", zorder=5)
        ax.set(aspect="equal", xlabel="x (m)", ylabel="y (m)",
               title=f"{title}: {sample['gain_pct']:+.2f}%\n{record['id']} / {record['layout']}")
        ax.legend(fontsize=8)
    fig.savefig(output / "extreme_paths.png")
    plt.close(fig)
    training = []
    contract = read(cem_study / "manifest.json")["contract"]
    for name in ["screen.json"] + [f"generation_{i:02d}.json" for i in range(contract["generations"])] + ["random_control.json"]:
        trials = read(cem_study / name)["trials"]
        scheduled = contract["population"] * len(contract["cohorts"]) if name.startswith("generation_") else len(trials)
        training.append(dict(stage=name.removesuffix(".json"), scheduled_proposals=scheduled,
                             recorded_candidate_scores=len(trials), unique_candidate_specs=len({r["candidate_id"] for r in trials}),
                             best_fitness=min(r["fitness"] for r in trials), failures=sum(r.get("failures", 0) for r in trials)))
    save(output / "training_stages.json", training)
    def line(label, summary):
        ci = summary["gain_ci95_pct"]
        return f"| {label} | {summary['cases']} | {summary['candidate_mean']:.6f} | {summary['baseline_mean']:.6f} | {summary['gain_pct']:.3f}% | [{ci[0]:.3f}%, {ci[1]:.3f}%] |"
    verdict = "通过预设采纳门槛" if validation["adopt"] and all(x["passed"] for x in (final_audit, cem_audit, value_audit)) else "未通过全部采纳条件，不能据此替换稳定默认策略"
    measured_runs = (cem_audit["completed_valid_runs"] + len(cem_audit["failed_runs_retained"])
                     + value_audit["valid_runs_replayed"] + len(value_audit["failed_runs_retained"])
                     + final_audit["valid_runs_replayed"] + len(final_audit["failed_runs_retained"]))
    report = ["# 第三问：扩大决策层后的优化结果", "", verdict + "。", "",
              f"本轮完成 17 维状态相关策略搜索，以及 27 个公开状态/动作特征的反事实价值学习，共执行 {measured_runs:,} 场研究仿真（不含功能检查、跨平台复跑和动作重放）。所有结论仅适用于本轮合成场景和搜索预算，不是全局最优证明，也不是官方成绩。", "",
              "## 冻结后的独立确认", "", "| 比较 | 地图数 | 候选秒/目标 | 对照秒/目标 | 平均提升 | 配对 95% 区间 |", "|---|---:|---:|---:|---:|---:|"]
    for phase, title in (("test", "确认"), ("stress", "压力")):
        for against, baseline in (("against_bounded", "bounded"), ("against_learned", "旧学习版")):
            report.append(line(f"{title} vs {baseline}", validation[against][phase]))
    report += ["", "![独立确认图](confirmation.png)", "", "![改善最大和退化最大实例的公开轨迹](extreme_paths.png)", "", "## 预设门槛", ""]
    gate_labels = dict(all_valid="全部运行有效并正常全清", minimum_gain="相对 bounded 平均提升至少 0.5%",
                       positive_interval="相对 bounded 的配对 95% 提升区间下限大于 0",
                       count_regression="各目标数量分组平均退化不超过 1%", worst_case="最坏单图退化不超过 10%",
                       p95="每图单位目标费用的 P95 不增加", beats_old_learning="相对旧学习版的配对 95% 提升区间下限大于 0",
                       stress="压力集全部有效、平均不退化且最坏单图退化不超过 10%")
    report += [f"- {gate_labels.get(name, name)}：{'通过' if ok else '未通过'}" for name, ok in validation["gates"].items()]
    test = validation["against_bounded"]["test"]
    report += ["", f"确认集胜/平/负：{test['wins']}/{test['ties']}/{test['cases']-test['wins']-test['ties']}；最坏单图退化 {test['worst_regression_pct']:.3f}%，地图 `{test['worst_case']}`；P95 从 {test['baseline_p95']:.6f} 变为 {test['candidate_p95']:.6f} 秒/目标。", "",
               "## 共同开发集的候选比较", "", "以下 140 张地图用于选择，不能当作最终确认成绩。", "",
               "| 候选 | 秒/目标 | 相对 bounded 提升 | 最坏退化 | 通过开发限制 |", "|---|---:|---:|---:|---|"]
    for candidate in manifest["candidates"]:
        name = key(candidate)
        summary = development["summaries"][name]
        if candidate["family"] == "cem":
            mode_names = dict(bounded="原 bounded", identity="旧固定权重", sensing="状态化额外测量", local="定位测点", macro="宏动作", joint="联合决策")
            description = mode_names[candidate["spec"]["mode"]] + " / " + name[-6:]
        else:
            model_meta = next(m for m in evidence["value_models"]["models"] if m["sha256"] == candidate["spec"]["model_sha256"])
            config = model_meta["config"]
            description = f"价值树（深度 {config['max_depth']} / 叶节点样本 {config['min_samples_leaf']} / 阈值 {candidate['spec']['margin_s']:g}s）"
        if candidate == selected:
            description += "（选定）"
        if summary["all_valid"]:
            report.append(f"| {description} | {summary['candidate_mean']:.6f} | {summary['gain_pct']:.3f}% | {summary['worst_regression_pct']:.3f}% | {'是' if name in development['eligible'] else '否'} |")
        else:
            report.append(f"| {description} | 运行失败 | — | — | 否 |")
    report += ["",
               "## 训练与证据", "", "训练采用整图分离。CEM 在 140 张训练图的固定 42 张子集搜索，再进行完整训练图复评和自身开发筛选；价值模型使用 112 张图收集单动作干预标签、28 张图检验闭环行为。两条路线候选在另外 140 张共同开发图比较，冻结一个候选后才运行 700 张确认图与 140 张压力图。", "",
               "CEM 有 7 个起点，每个 4 代、每代 12 次提议；48 次 joint 随机搜索只匹配一个起点的提议预算，重复候选会缓存，因此不宣称实际计算量完全相同。价值模型标签为一次动作替换后，按固定旧策略完成整局的真实费用差；部署时可能连续替换动作，效果以闭环确认结果为准。", "",
               f"CEM 审计重算 {cem_audit['training_feedback_recomputed']} 条训练反馈，重放 {cem_audit['actions_replayed']:,} 个动作；价值模型审计重算 {value_audit['labels_and_prefixes_recomputed']} 条标签/前缀、重拟合 {value_audit['refit_models']} 个模型，重放 {value_audit['actions_replayed']:,} 个动作；最终比较重放 {final_audit['actions_replayed']:,} 个动作。", "",
               f"保留的失败回合数：CEM {len(cem_audit['failed_runs_retained'])}、价值模型 {len(value_audit['failed_runs_retained'])}、最终比较 {len(final_audit['failed_runs_retained'])}。训练候选失败会受惩罚或被排除，不能用未完成的低耗时计作优势。", "",
               "树导出时发现并修复了分裂阈值的 float32 舍入差异。最终模型采用与训练库比较等价的网格阈值，逐分裂点邻值、全部训练行预测和独立重拟合均受核验；原失败导出记录保留。", "",
               "模型只读取公开信念状态与候选动作特征；真实位置、总数和种子仅用于离线生成、计分与正确性审计。清除证书、覆盖判断、完成上限及正常退出检查贯穿所有运行。", "",
               "- 逐图数据：[per_map_results.csv](per_map_results.csv)", "- 分组、成本和审计：[report_data.json](report_data.json)", "- 冻结选择规则：[FINAL_PROTOCOL.md](../reports/FINAL_PROTOCOL.md)", "",
               "## 冻结候选", "", "```json", json.dumps(selected, ensure_ascii=False, indent=2), "```", ""]
    if "serial_benchmark" in evidence:
        serial = evidence["serial_benchmark"]
        report += ["## 串行程序耗时与跨平台复跑", "", "固定取确认集中每个目标数的第一张地图，在本机串行复跑。计时包含策略执行、模拟器响应与逐动作几何审计，不含 Python 启动和模块导入；这些程序运行秒数与上面的虚拟比赛费用是不同指标。", "",
                   "| 策略 | 地图数 | 程序平均秒 | 程序中位秒 | 程序最大秒 | 动作/费用与确认一致 |", "|---|---:|---:|---:|---:|---|"]
        for row in serial["results"]:
            report.append(f"| {row['label']} | {row['cases']} | {row['wall_mean_s']:.3f} | {row['wall_median_s']:.3f} | {row['wall_max_s']:.3f} | {'是' if row['all_traces_match'] and row['all_costs_match'] else '否，见 JSON'} |")
        report += ["", f"本机环境：Python {serial['environment']['python']}；{serial['environment']['platform']}。", ""]
    if "portability_diagnostic" in evidence:
        d = evidence["portability_diagnostic"]
        report += [f"Mac 抽样复跑的 21 场均有效，但逐位动作一致 {d['exact_traces']}/21、费用完全一致 {d['exact_costs']}/21，最大整局虚拟费用差为 {d['max_abs_virtual_delta_s']:.6f} 秒，因此不能声称跨平台精确复现。", "",
                   "定位实例：bounded 的 test_n13_00000 在第 22 个请求处坐标仅相差约 2.87e-10 米，但 hashed 误差场对坐标的 float.hex 表示取哈希，观测角从 Linux 的 275.23° 变为 Mac 的 275.96°；下一定位点相差约 9.31 米。这解释了该实例的后续路径变化，不代表已逐一归因全部差异。冻结模拟器未被修改，主结果保留原 Linux 环境统计。", ""]
    if "linux_serial_benchmark" in evidence:
        linux = evidence["linux_serial_benchmark"]
        report += [f"服务器原环境的同一组 21 场串行复跑：{'全部有效，动作及费用与确认完全一致' if linux['passed'] else '未达到完全一致，详见 linux_serial_benchmark.json'}。", ""]
    (output / "REPORT.md").write_text("\n".join(report), encoding="utf-8")
    # Self-contained HTML with embedded plot; readable without a local web server.
    import base64
    image = base64.b64encode((output / "confirmation.png").read_bytes()).decode()
    try:
        from markdown_it import MarkdownIt
        body = MarkdownIt("commonmark").enable("table").render("\n".join(report))
    except ImportError:
        body = "<pre>" + html.escape("\n".join(report)) + "</pre>"
    body = body.replace('src="confirmation.png"', 'src="data:image/png;base64,' + image + '"')
    body = body.replace('src="extreme_paths.png"', 'src="data:image/png;base64,' + base64.b64encode((output / "extreme_paths.png").read_bytes()).decode() + '"')
    (output / "REPORT.html").write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>第三问决策层优化</title><style>body{font:16px/1.7 system-ui,sans-serif;color:#1d2939;max-width:1120px;margin:36px auto;padding:0 24px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:8px 12px;border-bottom:1px solid #ddd;text-align:left}img{max-width:100%;height:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f6f8;padding:18px;font-size:13px}h1{font-size:30px}h2{margin-top:32px}a{color:#087f8c}</style>' + body + '</html>', encoding="utf-8")
    return evidence


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--cem-study", required=True)
    p.add_argument("--value-study", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    build(args.study, args.cem_study, args.value_study, args.output)
