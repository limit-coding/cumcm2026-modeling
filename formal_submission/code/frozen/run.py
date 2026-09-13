"""Run frozen Q3/Q4 candidates through public local or official interfaces."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'vendor'))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def verify_sources():
    manifest = json.loads((ROOT / 'source_manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest['files'].items():
        if hashlib.sha256((ROOT / 'vendor' / name).read_bytes()).hexdigest() != expected:
            raise RuntimeError('策略文件已改变：' + name)


def controller(robot, policy, log):
    transport = lambda path, args: robot.action(path, **args)
    if policy in ('rl4','rl6','combo35'):
        from controller4 import Config
        from combo35 import ComboCandidate
        cfg = Config(**json.loads((ROOT/'vendor/config4.json').read_text(encoding='utf-8-sig')))
        if policy == 'combo35':return ComboCandidate(transport,cfg,log,refinement='fraction35')
        if policy=='rl6':
            from rl6_runtime import FrozenRL6
            return FrozenRL6(transport,cfg,log)
        from rl4_runtime import FrozenRL4
        return FrozenRL4(transport,cfg,log)
    from controller import Config
    from learned_policy import LearnedBounded
    from transfer_policy import Hybrid
    cfg = Config(**json.loads((ROOT / 'vendor/config3.json').read_text(encoding='utf-8-sig')))
    if policy == 'learned':
        return LearnedBounded(transport, cfg, log)
    return Hybrid(transport, cfg, log, research_variant='bounded')


def execute(out, policy, transport, robot_id='local-robot', source='official_http', evaluation=None):
    from jammer_sim.client import JsonlWriter, Robot
    import numpy, scipy, shapely
    out.mkdir(parents=True, exist_ok=False)
    events = JsonlWriter(out / 'events.jsonl')
    decisions = JsonlWriter(out / 'decisions.jsonl')
    robot = Robot(transport, robot_id=robot_id, log=events)
    started = time.monotonic()
    question = 4 if policy in ('rl4','rl6','combo35') else 3
    parameters = dict(max_detour_m=30,min_saving_s=2,future_weight=.5 if policy=='learned' else 1) if question==3 else dict(refinement='fraction35')
    if policy in ('rl4','rl6'):
        payload=json.loads((ROOT/'vendor'/f'{policy}_runtime/weights.json').read_text(encoding='utf-8'))
        parameters=dict(checkpoint_sha256=payload['checkpoint_sha256'],selected=payload['selected'],learning_during_run=False)
    summary = dict(source=source, policy=policy, question=question, status='running',
                   parameters=parameters,
                   versions=dict(python=platform.python_version(), numpy=numpy.__version__, scipy=scipy.__version__, shapely=shapely.__version__),
                   official_total=None, official_full_clear_verified=False)
    save(out / 'summary.json', summary)
    try:
        result = controller(robot, policy, decisions).run()
        summary.update(result=result, status='completed_pending_official_verification' if result['complete'] else 'incomplete')
        if evaluation is not None:
            ev = evaluation()
            valid = bool(result['complete'] and ev['cleared_fraction']==1 and ev['end_reason']=='user_exit'
                         and ev['virtual_time_s']==result['virtual_time_s'])
            summary.update(evaluation=ev, local_valid=valid, status='local_passed' if valid else 'local_failed')
    except BaseException as exc:
        summary.update(status='interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed', error=type(exc).__name__+': '+str(exc))
        raise
    finally:
        summary['program_s'] = time.monotonic() - started
        summary['observed_cleared_count'] = len(robot.cleared_channels)
        summary['observed_virtual_time_s'] = robot.virtual_time_s
        events.close(); decisions.close()
        save(out / 'summary.json', summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description='第三问固定参数 / 第四问冻结RL策略；不会边跑边学习。')
    parser.add_argument('--backend', choices=['official','local'], default='official')
    parser.add_argument('--policy', choices=['learned','bounded','rl4','rl6','combo35'], default='learned')
    parser.add_argument('--url', default='http://127.0.0.1:2026')
    parser.add_argument('--robot-id', help='官方模拟器已登录的队号；仅用于接口和本地日志')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--count', type=int, choices=range(10,17))
    parser.add_argument('--check', action='store_true', help='只检查依赖和构造，不连接任何模拟器')
    args = parser.parse_args()
    question = 4 if args.policy in ('rl4','rl6','combo35') else 3
    verify_sources()
    from jammer_sim.client import Robot, HttpTransport, LocalTransport
    if args.check:
        controller(Robot(HttpTransport('http://127.0.0.1:1')), args.policy, lambda row: None)
        print('检查通过：源码、依赖与策略构造正常；未连接模拟器。')
        return 0
    evaluation = None
    scenario = None
    if args.backend == 'official':
        if args.seed is not None or args.count is not None:
            parser.error('官方场景由模拟器决定，不能传入 --seed 或 --count。')
        print(f'本策略对应问题{question}。请先在官方模拟器开始问题{question}演练，等待接口就绪。')
        if not args.robot_id:
            args.robot_id = input('已登录的队号：').strip()
            if not args.robot_id:
                parser.error('队号不能为空。')
            input(f'确认本局为问题{question}演练且接口已就绪，按回车运行（Ctrl+C 取消）：')
        transport = HttpTransport(args.url)
    else:
        from scene_factory import case
        from jammer_sim.engine import Session
        from directional import DirectionalSession
        scenario, directions = case(question,args.count or 13,42 if args.seed is None else args.seed,'uniform','hashed',1)
        session = Session(scenario,robot_id=args.robot_id or 'local-robot') if question==3 else DirectionalSession(scenario,directions,robot_id=args.robot_id or 'local-robot')
        transport, evaluation = LocalTransport(session.dispatch), session.evaluation
    out = ROOT / 'runs' / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'_'+args.backend+'_'+args.policy)
    print('日志目录：' + str(out), flush=True)
    result = execute(out, args.policy, transport, args.robot_id or 'local-robot',
                     'synthetic_not_official' if evaluation else 'official_http', evaluation)
    if scenario is not None:
        save(out / 'scenario.json', scenario.to_dict())
        if question==4:save(out/'directions.json',directions)
    print('状态：' + result['status'])
    print(f"已观测清除 {result['observed_cleared_count']} 个；虚拟耗时 {result['observed_virtual_time_s']:.3f} 秒。")
    if evaluation is None:
        print('请核对官方结束页总数；脚本完成不等于已核验全清，也不代表官方综合分数。')
    return 0 if result.get('local_valid',result.get('result',{}).get('complete',False)) else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('\n已中断，日志保留。请检查模拟器当前状态。', file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f'运行失败：{exc}', file=sys.stderr)
        raise SystemExit(1)
