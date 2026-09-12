"""Run an evidence-selected Q3 decision policy through public robot interfaces."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time

ROOT = Path(__file__).resolve().parent


def save(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def load_release(path):
    from adaptive_learning.common import digest
    path = Path(path).resolve()
    release = json.loads(path.read_text(encoding="utf-8"))
    if digest({k: v for k, v in release.items() if k != "release_id"}) != release["release_id"]:
        raise RuntimeError("发布策略配置已改变，冻结指纹校验失败")
    for name, expected in release["source_files"].items():
        actual = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if actual != expected:
            raise RuntimeError("发布策略源码已改变：" + name)
    model = None
    if release["family"] == "value":
        model = json.loads((path.parent / release["model_file"]).read_text(encoding="utf-8"))
        if digest(model) != release["spec"]["model_sha256"]:
            raise RuntimeError("价值模型校验失败")
    return release, model


def controller(transport, log, policy, release=None, model=None):
    from dataclasses import replace
    from adaptive_learning.policy_factory import check_baseline, config
    from released_transfer_model import Hybrid
    check_baseline()
    if policy == "best":
        if release is None:
            raise ValueError("缺少已冻结的发布策略")
        if release["family"] == "cem":
            from decision_learning.policy import DecisionPolicy
            return DecisionPolicy(transport, config(), log, **release["spec"])
        if release["family"] == "value":
            from decision_value.policy import ValuePolicy
            return ValuePolicy(transport, config(), log, model=model, margin_s=release["spec"]["margin_s"])
        policy = release["family"]
    candidate = Hybrid(transport, config(), log, research_variant="bounded")
    if policy == "learned":
        candidate.sense.options = replace(candidate.sense.options, future_weight=.5)
    elif policy != "bounded":
        raise ValueError(policy)
    return candidate


def execute(folder, transport, *, policy, release=None, model=None, robot_id="local-robot", evaluation=None):
    from adaptive_learning.common import environment
    from jammer_sim.client import Robot, JsonlWriter
    folder.mkdir(parents=True, exist_ok=False)
    events = JsonlWriter(folder / "events.jsonl")
    decisions = JsonlWriter(folder / "decisions.jsonl")
    robot = Robot(transport, robot_id=robot_id, log=events, prefix="decision")
    summary = dict(policy=policy, source="synthetic_not_official" if evaluation else "official_http_unverified",
                   status="running", environment=environment(), official_total=None,
                   official_full_clear_verified=False,
                   release=None if release is None else release.get("release_id"))
    save(folder / "summary.json", summary)
    start = time.monotonic()
    try:
        result = controller(lambda path, args: robot.action(path, **args), decisions,
                            policy, release, model).run()
        summary.update(result=result, status="completed_pending_official_verification" if result["complete"] else "incomplete")
        if evaluation is not None:
            measured = evaluation()
            valid = (result["complete"] and measured["cleared_count"] == measured["total_targets"]
                     and measured["end_reason"] == "user_exit" and measured["virtual_time_s"] == result["virtual_time_s"])
            summary.update(evaluation=measured, local_valid=bool(valid), status="local_passed" if valid else "local_failed")
    except BaseException as exc:
        summary.update(status="interrupted" if isinstance(exc, KeyboardInterrupt) else "failed",
                       error=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        summary.update(program_s=time.monotonic() - start, observed_cleared_count=len(robot.cleared_channels),
                       observed_virtual_time_s=robot.virtual_time_s)
        events.close()
        decisions.close()
        save(folder / "summary.json", summary)
    return summary


def main():
    p = argparse.ArgumentParser(description="第三问决策层优化版本；默认本地合成试跑，不会现场训练。")
    p.add_argument("--release", type=Path, default=ROOT / "decision_learning/release/best.json")
    p.add_argument("--policy", choices=("best", "bounded", "learned"), default="best")
    p.add_argument("--backend", choices=("local", "official"), default="local")
    p.add_argument("--compare", action="store_true", help="同一合成地图比较 best、bounded 和旧学习版")
    p.add_argument("--seed", type=int)
    p.add_argument("--count", type=int, choices=range(10, 17))
    p.add_argument("--layout", choices=("uniform", "boundary", "clustered", "minimum_radius"), default="uniform")
    p.add_argument("--error", choices=("zero", "constant_positive", "constant_negative", "hashed", "smooth"), default="hashed")
    p.add_argument("--url", default="http://127.0.0.1:2026")
    p.add_argument("--robot-id")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    from adaptive_learning.policy_factory import check_baseline
    check_baseline()
    from jammer_sim.client import LocalTransport, HttpTransport
    release, model = (load_release(args.release) if args.policy == "best" or args.compare else (None, None))
    if release is not None:
        status = "本轮采纳" if release["adopted"] else ("保留基线" if release["family"] == "bounded" else "实验候选，未通过全部采纳门槛")
        print(f"冻结策略：{release['family']}（{status}）")
    if args.check:
        controller(lambda *a: (_ for _ in ()).throw(RuntimeError("check must not send actions")), lambda _: None,
                   args.policy, release, model)
        print("检查通过：已验证源码并构造策略；未连接模拟器。")
        return 0
    policies = ["bounded", "learned", "best"] if args.compare else [args.policy]
    scenario = None
    if args.backend == "official":
        if args.compare or args.count is not None or args.seed is not None:
            p.error("官方接口不支持同图重置对比，也不能指定地图种子或真实数量。")
        if not args.robot_id:
            p.error("连接官方接口必须显式提供 --robot-id，并先手动开启问题3演练。")
    else:
        from jammer_sim.scenario import generate
        scenario = generate(seed=42 if args.seed is None else args.seed, count=args.count or 13,
                            layout=args.layout, error_model=args.error)
    folder = ROOT / "decision_learning/manual_runs" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    folder.mkdir(parents=True, exist_ok=False)
    if scenario:
        scenario.save(folder / "scenario.json")
    summaries = []
    for policy in policies:
        evaluation = None
        if scenario:
            from jammer_sim.engine import Session
            session = Session(scenario, robot_id=args.robot_id or "local-robot")
            transport, evaluation = LocalTransport(session.dispatch), session.evaluation
        else:
            transport = HttpTransport(args.url)
        summary = execute(folder / policy, transport, policy=policy, release=release, model=model,
                          robot_id=args.robot_id or "local-robot", evaluation=evaluation)
        summaries.append(summary)
        print(f"{policy}: {summary['status']}，清除 {summary['observed_cleared_count']}，总耗时 {summary['observed_virtual_time_s']:.6f} 秒")
    print("日志：" + str(folder))
    if not scenario:
        print("请核对官方结束页的目标总数；本脚本不自行宣称官方全清已核验。")
    return 0 if all(s.get("local_valid", s.get("result", {}).get("complete", False)) for s in summaries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
