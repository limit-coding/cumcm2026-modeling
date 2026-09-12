"""Package only the audited policy closure and explicit, evidence-bound releases."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from adaptive_learning.common import read, save, digest, now
from decision_value.common import source_manifest


def build(study, cem_study, value_study, report, output):
    study, cem_study, value_study, report, output = map(Path, (study, cem_study, value_study, report, output))
    output.mkdir(parents=True, exist_ok=True)
    validation = read(study / "validation.json")
    audits = {name: read(path / "independent_audit.json") for name, path in
              (("final", study), ("cem", cem_study), ("value", value_study))}
    if not all(r["passed"] for r in audits.values()):
        raise ValueError("Independent audit must pass before packaging")
    manifest = read(study / "manifest.json")
    sources = source_manifest()
    for name, expected in manifest["source_hashes"].items():
        actual = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if actual != expected:
            raise ValueError("Source differs from validated runtime: " + name)
        sources[name] = expected
    for name in ("decision_learning/reports/final_audit.py", "decision_learning/reports/build_report.py",
                 "decision_learning/reports/build_release.py", "decision_value/reports/audit_value.py",
                 "decision_learning/reports/serial_benchmark.py",
                 "decision_learning/reports/sync_evidence.py",
                 "decision_value/reports/test_exact.py", "decision_value/README.md", "decision_learning/README.md",
                 "decision_value/PLAN.md", "decision_learning/PLAN.md"):
        sources[name] = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    sources["run_decision_model.py"] = hashlib.sha256((ROOT / "run_decision_model.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    selected = validation["candidate"]["candidate"]
    if selected["family"] == "cem" and selected["spec"]["mode"] == "bounded":
        selected = dict(family="bounded", spec={})
    shared = dict(created_at=now(), source="synthetic_not_official", official_validated=False,
                  source_files=sources, source_environment=manifest["environment"],
                  validation_sha256=digest(validation), audit_sha256={name: digest(data) for name, data in audits.items()})
    proposed = dict(**shared, **selected, adopted=bool(validation["adopt"]))
    if selected["family"] == "value":
        name = selected["spec"]["model_sha256"]
        model = read(study / "models" / (name + ".json"))
        if digest(model) != name:
            raise ValueError("Model differs from selected artifact")
        proposed["model_file"] = "value_model.json"
        save(output / proposed["model_file"], model)
    proposed["release_id"] = digest(proposed)
    save(output / "proposed.json", proposed)
    best = proposed if validation["adopt"] else dict(**shared, family="bounded", spec={}, adopted=False,
                   decision="Retain frozen bounded baseline; proposed optimization did not pass every gate")
    if "release_id" not in best:
        best["release_id"] = digest(best)
    save(output / "best.json", best)
    for name, path in (("validation.json", study / "validation.json"), ("candidate.json", study / "candidate.json"),
                       ("candidate_seal.json", study / "candidate_seal.json"), ("final_audit.json", study / "independent_audit.json"),
                       ("cem_audit.json", cem_study / "independent_audit.json"), ("value_audit.json", value_study / "independent_audit.json")):
        shutil.copyfile(path, output / name)
    portability_note = ""
    if (report / "serial_benchmark.json").exists() and not read(report / "serial_benchmark.json")["passed"]:
        portability_note = "\n本轮成绩来自冻结 Linux 环境。Mac 抽样复跑均有效，但未达到动作/费用完全一致；坐标浮点差异可能改变合成 hashed 误差场的观测，具体诊断见结果报告。\n"
    (output / "README.md").write_text("# 第三问冻结决策策略\n\n"
        + ("新候选通过本轮合成确认和审计，best.json 指向新候选。" if validation["adopt"] else "新候选未通过全部采纳条件，best.json 保留 bounded；proposed.json 保留本轮冻结候选供复现。")
        + "\n\n从解压后的根目录执行：\n\n```bash\npython3 -m pip install -r requirements.txt\npython3 run_decision_model.py --check\npython3 run_decision_model.py --compare --seed 42 --count 13\n```\n\n"
        "默认使用本地合成模拟器。算法部署时不训练，价值模型如被选中则使用随包 JSON 树。所有日志写入 decision_learning/manual_runs。\n\n"
        "复现冻结候选与两项对照的同图运行：\n\n```bash\npython3 run_decision_model.py --release decision_learning/release/proposed.json --compare --seed 42 --count 13\n```\n\n"
        "源码校验包括公开策略、仿真器与研究代码的冻结依赖。requirements.txt 固定数值库版本；更换平台后应重新进行动作一致性和运行检查。\n\n"
        "官方演练由用户手动开启问题 3 后，可显式传入 `--backend official --robot-id <ID> --url <URL>`；本次未运行官方正式测试。\n" + portability_note, encoding="utf-8")
    requirements = "\n".join(f"{name}=={version}" for name, version in manifest["environment"]["packages"].items() if version) + "\n"
    (output / "requirements.txt").write_text(requirements, encoding="utf-8")
    archive_path = output / "q3_decision_policy.zip"
    files = {name: ROOT / name for name in sources}
    for path in output.iterdir():
        if path.is_file() and path.suffix in (".json", ".md", ".txt") and path.name != "package_manifest.json":
            files["decision_learning/release/" + path.name] = path
    files["requirements.txt"] = output / "requirements.txt"
    files["README.md"] = output / "README.md"
    for path in report.iterdir():
        if path.is_file() and path.suffix in (".json", ".md", ".html", ".png", ".csv"):
            files["decision_learning/results/" + path.name] = path
    files["decision_learning/reports/FINAL_PROTOCOL.md"] = ROOT / "decision_learning/reports/FINAL_PROTOCOL.md"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in sorted(files.items()):
            archive.write(path, arcname=name)
    result = dict(created_at=now(), path=str(archive_path.resolve()), files=len(files),
                  sha256=hashlib.sha256(archive_path.read_bytes()).hexdigest(), best_release=best["release_id"],
                  file_hashes={name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(files.items())})
    save(output / "package_manifest.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--study", required=True)
    p.add_argument("--cem-study", required=True)
    p.add_argument("--value-study", required=True)
    p.add_argument("--report", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    print(build(args.study, args.cem_study, args.value_study, args.report, args.output))
