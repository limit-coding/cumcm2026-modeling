"""One policy, one session, one immutable output directory."""
import argparse
from datetime import datetime
import hashlib
import json
import platform
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

from . import ROOT, B3, HERE
from .catalog import entries, get, build


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def source_hashes():
    from .github_strategies import source_files as github_sources
    paths = list(HERE.glob('*.py')) + [HERE/'catalog.json', HERE/'active_snapshot_source.json', ROOT/'run_b3_policy.py']
    paths += list((ROOT/'policy_experiments').glob('*.py'))
    paths += list((B3/'simulator_v2/jammer_sim').glob('*.py'))
    paths += [B3/'code/controller.py', B3/'code/geometry3.py', ROOT/'output/B题第一问/code/geometry.py']
    paths += github_sources() + list((ROOT/'output/B题第四问/code').glob('*.py'))
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def execute(entry, out, *, scenario=None, base_url=None, robot_id='local-robot', case_code='', progress=True):
    from jammer_sim.client import Robot, HttpTransport, JsonlWriter
    from jammer_sim.analysis import summarize_events, read_jsonl, verify_evaluation
    from jammer_sim.engine import Session
    from jammer_sim.server import make_server
    from jammer_sim.report import write_report

    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    local = scenario is not None
    info = dict(policy=entry['id'], recipe=entry, source='synthetic_not_official' if local else 'official_http_pending_verification',
                backend='v2_http' if local else 'official_http', case_code=case_code,
                operator_declared_mode=None if local else 'practice',
                python=sys.version, platform=platform.platform(), source_sha256=source_hashes(), status='running')
    if local:
        scenario.save(out/'scenario.json')
        info['scenario_sha256'] = hashlib.sha256((out/'scenario.json').read_bytes()).hexdigest()
        info.update(seed=scenario.seed, layout=scenario.layout, error_model=scenario.error_model)
    save(out/'run.json', info)
    events = JsonlWriter(out/'events.jsonl')
    decisions = JsonlWriter(out/'decisions.jsonl')
    truth = JsonlWriter(out/'truth.jsonl') if local else None
    server = thread = session = None
    result = dict(complete=False, stop_reason='not_started')
    error = None
    interrupted = False
    started = time.monotonic()
    try:
        if local:
            session = Session(scenario, audit=truth)
            server = make_server(session, port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base_url = f'http://127.0.0.1:{server.server_port}'
        last = [time.monotonic()]
        def event_log(row):
            events(row)
            if progress and row.get('kind') == 'response':
                response = row['response']
                if response.get('clear_result') == 'success' or time.monotonic()-last[0] >= 5:
                    print(f"  动作 {row['path']} / 已清除 {len(robot.cleared_channels) + int(response.get('clear_result') == 'success')} / 虚拟时间 {response.get('virtual_time_s', 0):.1f} s", flush=True)
                    last[0] = time.monotonic()
        robot = Robot(HttpTransport(base_url, timeout=5), robot_id=robot_id, log=event_log)
        policy = build(entry, robot, decisions)
        result = policy.run()
        if not result.get('complete'):
            error = str(result.get('stop_reason') or 'Policy returned incomplete without a reason')
            (out/'error.txt').write_text(error + '\n', encoding='utf-8')
    except (Exception, KeyboardInterrupt) as exc:
        interrupted = isinstance(exc, KeyboardInterrupt)
        error = f'{type(exc).__name__}: {exc}'
        result = dict(complete=False, stop_reason=error)
        (out/'error.txt').write_text(traceback.format_exc(), encoding='utf-8')
        if session is not None:
            session.abort()
    finally:
        if thread is not None:
            server.shutdown()
            thread.join()
        if server is not None:
            server.server_close()
        events.close()
        decisions.close()
        if truth is not None:
            truth.close()
    wall = time.monotonic()-started
    public = summarize_events(read_jsonl(out/'events.jsonl'))
    complete = bool(result.get('complete') and public['clean_exit'] and public['integrity_ok'])
    summary = dict(policy=entry['id'], title=entry['title'], source=info['source'], case_code=case_code,
                   complete=complete, stop_reason=result.get('stop_reason'), policy_result=result,
                   cleared_count=public['cleared_count'], virtual_time_s=public['virtual_time_s'],
                   average_time_s=public['virtual_time_s']/public['cleared_count'] if public['cleared_count'] else None,
                   program_time_s=wall, public_metrics=public, error=error,
                   official_total=None, clearance_rate=None, verification_status='pending_official_total' if not local else 'local_truth')
    if local:
        evaluation = session.evaluation()
        verification = verify_evaluation(public, evaluation)
        summary.update(evaluation=evaluation, verification=verification,
                       clearance_rate=evaluation['cleared_fraction'])
        complete = complete and evaluation['cleared_fraction'] == 1 and verification['matches_truth_accounting']
    # Grid baselines intentionally try multiple clear points; failures count as costs.
    summary['passed'] = bool(complete)
    summary['zero_failed_clear'] = public['failed_clear_count'] == 0
    info['status'] = ('passed' if local else 'completed_pending_official_verification') if complete else 'failed'
    save(out/'summary.json', summary)
    save(out/'run.json', info)
    if local:
        write_report(out/'replay.html', scenario, read_jsonl(out/'truth.jsonl'), summary)
    average = summary['average_time_s']
    text = f'{average:.2f}' if average is not None else '未定义'
    total = str(summary['evaluation']['total_targets']) if local else '待填写官方结束页总数'
    (out/'体验记录.md').write_text(
        f"# {entry['id']} · {entry['title']}\n\n"
        f"- 场景来源：{info['source']}\n- 案例编码：{case_code or '未填写'}\n"
        f"- 已清除：{summary['cleared_count']} / {total}\n- 平均虚拟耗时：{text} 秒/个\n"
        f"- 程序实际耗时：{wall:.2f} 秒\n- 失败清除尝试：{public['failed_clear_count']}\n"
        f"- 停止原因：{summary['stop_reason']}\n\n"
        "体验后填写：\n\n- 官方结束页目标总数（Mac 无需填）：\n- 走路是否绕远：\n- 定位是否反复：\n- 清除是否及时：\n- 喜欢/不喜欢的地方：\n- 结束页截图或补充说明：\n",
        encoding='utf-8')
    if interrupted:
        raise KeyboardInterrupt
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy')
    parser.add_argument('--backend', choices=['local', 'official'], default='local')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--check', action='store_true', help='仅检查依赖、策略及构造，不连接接口')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--layout', choices=['uniform','boundary','clustered','minimum_radius'], default='uniform')
    parser.add_argument('--error-model', choices=['smooth','hashed','zero','constant_positive','constant_negative'], default='smooth')
    parser.add_argument('--scenario', type=Path, help='Mac 重用落盘场景')
    parser.add_argument('--no-open', action='store_true')
    args = parser.parse_args()
    if args.list:
        for entry in entries():
            print(f"{entry['number']:02d}  {entry['id']}: {entry['title']}")
        return 0
    if not args.policy:
        parser.error('--policy required (or use --list)')
    entry = get(args.policy)
    if args.check:
        import numpy, scipy, shapely
        from jammer_sim.client import Robot, HttpTransport
        # Construction must never send requests.
        build(entry, Robot(HttpTransport('http://127.0.0.1:1')), lambda row: None)
        print(f"检查通过：{entry['id']}；Python {platform.python_version()}；未连接模拟器。")
        return 0
    print(f"\nPolicy {entry['number']:02d}：{entry['title']} ({entry['id']})\n{entry['description']}\n")
    robot_id, case_code, scenario = 'local-robot', '', None
    if args.backend == 'local':
        from jammer_sim.scenario import generate, Scenario
        if args.scenario:
            scenario = Scenario.load(args.scenario)
        else:
            seed = args.seed
            if seed is None:
                seed = int(input('场景种子 [回车 42；对比不同 Policy 时使用相同种子]：').strip() or '42')
            scenario = generate(seed=seed, layout=args.layout, error_model=args.error_model)
        print(f'自建 v2 / seed {scenario.seed} / {scenario.layout} / {scenario.error_model}', flush=True)
    else:
        if args.seed is not None or args.scenario or args.layout != 'uniform' or args.error_model != 'smooth':
            parser.error('官方场景由官方界面选择，不能设置本地种子、布局或误差。')
        print('请在官方模拟器登录，启动「问题3演练测试」，等待5秒倒计时结束。')
        print('每次切换 Policy 都需要先在官方界面重新开始一局；模式由界面决定。')
        settings_path = ROOT/'tmp/b3_practice_settings.json'
        try:
            settings = json.loads(settings_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            settings = {}
        default = settings.get('robot_id', '')
        robot_id = input(f'登录队号 [{default or "必填"}]：').strip() or default
        if not robot_id:
            raise ValueError('未输入队号，已取消')
        case_code = input('案例编码 [可留空]：').strip()
        if input('确认问题3演练接口已就绪，回车运行；输入 q 取消：').strip().lower() == 'q':
            return 0
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        save(settings_path, dict(robot_id=robot_id))
    out = ROOT/'第三问Policy体验/运行结果'/args.backend/entry['id']/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    print(f'日志目录：{out}\n正在运行……', flush=True)
    summary = execute(entry, out, scenario=scenario, base_url='http://127.0.0.1:2026', robot_id=robot_id, case_code=case_code)
    print('\n策略完成状态：' + ('完成' if summary['passed'] else '未完成或核验失败'))
    total = str(summary['evaluation']['total_targets']) if scenario else '待核对官方总数'
    print(f"清除数量：{summary['cleared_count']} / {total}")
    average = summary['average_time_s']
    print('平均虚拟耗时：' + (f'{average:.2f} 秒/个' if average is not None else '未定义'))
    print(f"失败清除尝试：{summary['public_metrics']['failed_clear_count']}")
    print(f"停止原因：{summary['stop_reason']}\n结果目录：{out}")
    if scenario is None:
        print('请核对官方结束页总数，并填写本局 体验记录.md；脚本完成不等于已核验100%清除。')
    elif not args.no_open:
        webbrowser.open((out/'replay.html').as_uri())
    return 0 if summary['passed'] else 1
