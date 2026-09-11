"""Run the locked B3 controller against the user's v2 synthetic HTTP server."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import threading

ROOT = Path(__file__).resolve().parent
B3 = ROOT / 'output/B题第三问'
V2 = B3 / 'simulator_v2'
sys.path.insert(0, str(B3 / 'code'))
sys.path.insert(0, str(V2))
from jammer_sim.analysis import read_jsonl, summarize_events, verify_evaluation
from jammer_sim.client import HttpTransport, JsonlWriter, Robot
from jammer_sim.engine import Session
from jammer_sim.report import write_report
from jammer_sim.runner import metadata, save_json
from jammer_sim.scenario import ERROR_MODELS, LAYOUTS, generate
from jammer_sim.server import make_server
from controller import Config, Controller


def comparison(out, result, evaluation, config, problem_root, label):
    average = result['average_time_s']
    average_text = f'{average:.2f}' if average is not None else '未定义'
    rows = [
        f'# {label}自建与官方结果对照', '',
        '自建场景与官方场景不同，下表用于核对同一策略的运行表现，不能将耗时差直接解释成模拟器误差或算法提升。', '',
        '| 场景 | 清除数量/总数 | 平均虚拟耗时（秒/个） | 本地程序耗时（秒） |',
        '| --- | --- | --- | --- |',
        f"| 本次自建 v2 | {result['cleared_count']}/{evaluation['total_targets']} | {average_text} | {result['program_time_s']:.2f} |",
    ]
    official_dirs = sorted((problem_root / 'official_runs').glob('*/verification.json'),
                           key=lambda p: p.stat().st_mtime, reverse=True)
    if official_dirs:
        source = official_dirs[0]
        official = json.loads(source.read_text(encoding='utf-8'))
        official_config = json.loads((source.parent / 'run.json').read_text(encoding='utf-8'))['config']
        rows += [
            f"| 官方演练 {official['case_code']} | {official['cleared_count']}/{official['official_total_from_end_screen']} | {official['average_virtual_time_s']:.2f} | {official['local_program_time_s']:.2f} |",
            '', '当前参数与这份官方记录' + ('一致。' if official_config == config else '不同，请勿作为同参数比较。'),
            '', f'官方证据目录：{source.parent}',
        ]
    else:
        rows += ['', '尚未找到已经核对官方目标总数的 verification.json，暂不补造官方清除率。']
    rows += ['', '官方不提供目标坐标、接收半径和误差场，无法将官方案例编码直接作为自建场景种子。',
             '', '改变种子可以运行新的合成场景；相同种子、布局、误差模型、代码和参数可用于重复实验。',
             '', '回放中的目标真值仅来自自建评估器，未传给控制策略。']
    (out / '对比说明.md').write_text('\n'.join(rows) + '\n', encoding='utf-8')


def main(problem=3):
    label = '第三问' if problem == 3 else '第四问'
    problem_root = ROOT / 'output' / ('B题' + label)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--layout', choices=LAYOUTS, default='uniform')
    parser.add_argument('--error-model', choices=ERROR_MODELS, default='smooth')
    if problem == 4:
        parser.add_argument('--beam', choices=['mixed', 'outward', 'inward', 'tangent', 'all', 'omni'], default='mixed')
    args = parser.parse_args()
    print(f'{label}自建模拟器 v2：使用与官方演练相同的优化算法和锁定参数。')
    print('本次运行使用本地合成场景，不需要登录官方模拟器。\n')
    seed = args.seed
    if seed is None:
        seed = int(input('输入场景种子 [回车使用 42，换个整数可换场景]：').strip() or '42')
    config_path = problem_root / 'results/selected_config.json'
    config = json.loads(config_path.read_text(encoding='utf-8'))
    controller_type, config_type = Controller, Config
    directions = None
    overlay = None
    if problem == 4:
        # Reuse the directional layer previously validated on the 3090 server.
        os.environ['JAMMER_V2_ROOT'] = str(V2)
        os.environ['B4_ROOT'] = str(problem_root)
        sys.path.insert(0, str(problem_root / 'server3090/code'))
        import validate_server4 as overlay
        controller_type, config_type = overlay.Controller, overlay.Config
        scenario, directions = overlay.exp.make_case(seed, args.layout, args.error_model, args.beam)
    else:
        scenario = generate(seed=seed, layout=args.layout, error_model=args.error_model)
    out = problem_root / 'local_runs' / datetime.now().strftime(f'v2_seed{seed}_%Y%m%d_%H%M%S_%f')
    out.mkdir(parents=True, exist_ok=False)
    scenario.save(out / 'scenario.json')
    if directions is not None:
        save_json(out / 'directions.json', directions)
    policy_name = f'locked_b{problem}_controller'
    info = metadata(source='synthetic_not_official', backend='v2_http', policy=policy_name,
                    seed=seed, layout=args.layout, error_model=args.error_model, config=config, status='running')
    files = [B3 / 'code/controller.py', B3 / 'code/geometry3.py',
             ROOT / 'output/B题第一问/code/geometry.py', config_path]
    if overlay is not None:
        info.update(beam=args.beam, directed_count=sum(v is not None for v in directions.values()),
                    directional_overlay=str(Path(overlay.__file__).relative_to(ROOT)))
        files += [problem_root / 'code/controller4.py', problem_root / 'code/geometry4.py',
                  problem_root / 'code/experiments4.py', Path(overlay.__file__)]
    info['policy_sha256'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    save_json(out / 'run.json', info)
    events, decisions, truth = [JsonlWriter(out / name) for name in ('events.jsonl', 'decisions.jsonl', 'truth.jsonl')]
    session = (overlay.DirectionalV2(scenario, directions, audit=truth)
               if overlay is not None else Session(scenario, audit=truth))
    server = thread = None
    try:
        server = make_server(session, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        robot = Robot(HttpTransport(f'http://127.0.0.1:{server.server_port}'), log=events)
        print('正在运行自建场景……', flush=True)
        result = controller_type(lambda path, fields: robot.action(path, **fields), config_type(**config), decisions).run()
    except BaseException:
        session.abort()
        info['status'] = 'interrupted_or_failed'
        save_json(out / 'run.json', info)
        raise
    finally:
        if thread is not None:
            server.shutdown()
            thread.join()
        if server is not None:
            server.server_close()
        events.close()
        decisions.close()
        truth.close()
    evaluation = session.evaluation()
    public = summarize_events(read_jsonl(out / 'events.jsonl'))
    verification = verify_evaluation(public, evaluation)
    passed = (result['complete'] and public['integrity_ok'] and public['clean_exit']
              and verification['matches_truth_accounting'] and evaluation['cleared_fraction'] == 1)
    summary = dict(source='synthetic_not_official', policy=policy_name, policy_stop=result,
                   passed=passed, error=None if passed else result['stop_reason'], evaluation=evaluation,
                   public_metrics=public, verification=verification)
    save_json(out / 'summary.json', summary)
    info['status'] = 'passed' if passed else 'failed'
    save_json(out / 'run.json', info)
    write_report(out / 'replay.html', scenario, read_jsonl(out / 'truth.jsonl'), summary,
                 problem=problem, directions=directions)
    comparison(out, result, evaluation, config, problem_root, label)
    print('\n完成状态：' + ('正常完成' if passed else '未通过，请查看 summary.json'))
    print(f"清除数量：{result['cleared_count']}/{evaluation['total_targets']}")
    if directions is not None:
        print(f"其中定向目标：{sum(v is not None for v in directions.values())} 个")
    average = result['average_time_s']
    print('平均虚拟耗时：' + (f'{average:.2f} 秒/个' if average is not None else '暂无'))
    print(f"程序实际耗时：{result['program_time_s']:.2f} 秒")
    print(f'结果目录：{out}')
    print('打开目录内 replay.html 可看轨迹回放；对比说明.md 中列有官方演练数据。')
    return 0 if passed else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print('\n已中断自建运行。')
        raise SystemExit(130)
    except (OSError, ValueError) as exc:
        print(f'运行失败：{exc}')
        raise SystemExit(1)
