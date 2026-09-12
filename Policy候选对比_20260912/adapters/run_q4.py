"""Replay the Q4 policies on one shared v2 scenario definition."""
import argparse
from dataclasses import asdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1] / '源码快照'
sys.path.insert(0, str(ROOT))
LABELS = {
    'baseline': '01 Baseline 原主策略',
    'ab': '07 AB 联合评分与覆盖优化',
    'github': 'GitHub q4_combo 科研迁移组合',
    'github_plus': 'Combo35 优化版（0.35 探测分割，证书回退）',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', choices=LABELS, required=True)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--count', type=int, choices=range(10, 17))
    parser.add_argument('--layout', choices=['uniform', 'boundary', 'clustered', 'minimum_radius'], default='uniform')
    parser.add_argument('--error', choices=['zero', 'constant_positive', 'constant_negative', 'hashed', 'smooth'], default='hashed')
    parser.add_argument('--beam', choices=['mixed', 'outward', 'inward', 'tangent'], default='mixed')
    parser.add_argument('--no-open', action='store_true')
    parser.add_argument('--scenario', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    print('第四问 · ' + LABELS[args.policy], flush=True)
    if args.seed is None:
        args.seed = int((input('场景种子 [回车 42]：').strip() or '42') if sys.stdin.isatty() else '42')
    if args.count is None:
        args.count = int((input('目标数量 10～16 [回车 13]：').strip() or '13') if sys.stdin.isatty() else '13')
    if args.count not in range(10, 17):
        parser.error('目标数量必须为 10～16。')

    # Load v2 before any research bootstrap can add the older engine to sys.path.
    from b4_policy_benchmark.backend import (
        Config, Locked, VARIANTS, DirectionalV2, Robot, LocalTransport,
        recipes, decode_case, summarize_events, verify_evaluation,
    )
    from cases_q4 import make_case
    from jammer_sim.report import write_report
    from shapely.geometry import Point, Polygon

    base = recipes()[0]
    parent, kwargs = Locked, {}
    if args.policy == 'ab':
        parent = VARIANTS['AB']
    elif args.policy == 'github':
        sys.path.insert(0, str(ROOT / 'output/科研迁移稳定性实验'))
        from research_policy4 import Research4
        parent, kwargs = Research4, {'research_variant': 'q4_combo'}
    elif args.policy == 'github_plus':
        from q4_combo_refinement.policy import ComboCandidate
        parent, kwargs = ComboCandidate, {'refinement': 'fraction35'}

    data = json.loads(args.scenario.read_text(encoding='utf-8'))
    scenario, directions = decode_case(data)
    fingerprint = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=False)

    def save(name, value):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')

    save('scenario.json', data)
    events, actions, decisions, inclusion = [], [], [], []
    session = DirectionalV2(scenario, directions, audit=actions.append)
    robot = Robot(LocalTransport(session.dispatch), log=events.append, prefix='q4-experience')
    truth = {t.channel: Point(t.x, t.y) for t in scenario.targets}

    def check(channel):
        if channel in policy.known:
            inclusion.append(float(Polygon(policy.known[channel]).distance(truth[channel])))

    class Checked(parent):
        def measure(self, channel, point):
            result = super().measure(channel, point)
            check(channel)
            return result

    def log(event):
        decisions.append(event)
        if event.get('event') == 'local':
            check(event['channel'])

    # Only public action responses reach the controller. Scenario truth stays in the evaluator.
    policy = Checked(lambda path, fields: robot.action(path, **fields), Config(**base['config']), log, **kwargs)
    save('run.json', dict(policy=LABELS[args.policy], scenario_sha256=fingerprint,
                          config=asdict(policy.config), engine='v2_directional_local'))
    print(f'正在运行：种子 {args.seed}，{args.count} 个目标。完成后可播放轨迹。', flush=True)
    start = time.monotonic()
    try:
        result = policy.run()
    except BaseException:
        session.abort()
        raise
    finally:
        for name, rows in [('events', events), ('actions', actions), ('decisions', decisions)]:
            (out / f'{name}.jsonl').write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows), encoding='utf-8')
        print(f'结果目录：{out}', flush=True)
    wall = time.monotonic() - start
    evaluation = session.evaluation()
    public = summarize_events(events)
    verification = verify_evaluation(public, evaluation)
    passed = bool(result['complete'] and evaluation['cleared_fraction'] == 1
                  and public['clean_exit'] and public['integrity_ok']
                  and verification['matches_truth_accounting'] and max(inclusion, default=0) <= 1e-6)
    summary = dict(policy=LABELS[args.policy], policy_key=args.policy,
                   scenario_sha256=fingerprint, evaluation=evaluation, public_metrics=public,
                   verification=verification, policy_result=result, passed=passed,
                   max_inclusion_violation_m=max(inclusion, default=0), program_time_s=wall)
    save('summary.json', summary)
    replay = out / 'replay.html'
    write_report(replay, scenario, actions, summary, problem=4, directions=directions)
    print(f"清除：{evaluation['cleared_count']}/{evaluation['total_targets']}；核验：{'通过' if passed else '未通过'}")
    print(f"完整虚拟耗时：{evaluation['virtual_time_s']:.2f} 秒；平均：{evaluation['average_clear_time_s']:.2f} 秒/个")
    print(f'程序耗时：{wall:.2f} 秒。各版使用相同种子、数量及其他参数即可比较。')
    if not args.no_open and sys.platform == 'darwin':
        subprocess.run(['open', str(replay)], check=False)
    return 0 if passed else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print('\n已中断。')
        raise SystemExit(130)
    except (OSError, ValueError) as exc:
        print(f'运行失败：{exc}', file=sys.stderr)
        raise SystemExit(1)
