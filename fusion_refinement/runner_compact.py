"""Single-session compact_near runner; embedded by build.py."""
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


def source_hashes():
    root = Path(__file__).resolve().parent
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.suffix in ('.py', '.json')}


def build(entry, robot, log):
    from controller import Config
    from compact_policy import CompactFusion
    return CompactFusion(lambda path, fields: robot.action(path, **fields),
                         Config(**entry['config']), log, variant='all')

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')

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


def main(script_path, payload_sha256):
    parser = argparse.ArgumentParser(description='第三问融合策略 compact_near · 独立单局测试')
    parser.add_argument('--check', action='store_true', help='仅检查依赖和策略构造，不连接接口')
    parser.add_argument('--backend', choices=['local', 'official'], default='local')
    parser.add_argument('--seed', type=int, help='本地场景种子，默认 42')
    parser.add_argument('--layout', choices=['uniform', 'boundary', 'clustered', 'minimum_radius'])
    parser.add_argument('--error-model', choices=['smooth', 'hashed', 'zero', 'constant_positive', 'constant_negative'],
                        help='本地误差模型，默认 hashed（与原融合入口一致）')
    parser.add_argument('--scenario', type=Path, help='复用已有本地 scenario.json')
    parser.add_argument('--robot-id', help='官方登录队号；未指定时交互输入')
    parser.add_argument('--base-url', default='http://127.0.0.1:2026', help='官方演练接口地址')
    parser.add_argument('--case-code', default='', help='官方案例编码，仅用于日志')
    parser.add_argument('--output-dir', type=Path, help='结果父目录，默认脚本旁的 fusion_runs')
    parser.add_argument('--no-open', action='store_true', help='不自动打开本地 HTML 回放')
    args = parser.parse_args()
    if args.backend == 'official' and any(x is not None for x in
            (args.seed, args.layout, args.error_model, args.scenario)):
        parser.error('官方场景由官方界面选择，不能指定本地场景参数。')
    if args.scenario and any(x is not None for x in (args.seed, args.layout, args.error_model)):
        parser.error('--scenario 不能与种子、布局或误差参数同时使用。')
    if args.backend == 'local' and (args.robot_id or args.case_code or args.base_url != 'http://127.0.0.1:2026'):
        parser.error('队号、案例编码和接口地址仅用于 --backend official。')
    try:
        import numpy, scipy, shapely
    except ImportError as exc:
        raise RuntimeError('请先用当前 Python 安装依赖：python -m pip install numpy scipy shapely') from exc
    from jammer_sim.client import Robot, HttpTransport
    root = Path(__file__).resolve().parent
    entry = dict(id='compact_near', title='融合改进版（近程扫描）',
                 config=json.loads((root/'selected_config.json').read_text(encoding='utf-8')),
                 payload_sha256=payload_sha256,
                 upstream_source_sha256=json.loads((root/'source_manifest.json').read_text(encoding='utf-8')),
                 dependencies=dict(numpy=numpy.__version__, scipy=scipy.__version__, shapely=shapely.__version__))
    if args.check:
        def no_requests(path, fields):
            raise AssertionError('环境检查不允许发送动作')
        from controller import Config
        from compact_policy import CompactFusion
        CompactFusion(no_requests, Config(**entry['config']), variant='all')
        print(f'检查通过：compact_near；Python {platform.python_version()}；未发送动作。')
        print('依赖版本：' + json.dumps(entry['dependencies']))
        return 0
    scenario, robot_id = None, 'local-robot'
    if args.backend == 'local':
        from jammer_sim.scenario import Scenario, generate
        scenario = Scenario.load(args.scenario) if args.scenario else generate(
            seed=args.seed if args.seed is not None else 42,
            layout=args.layout or 'uniform', error_model=args.error_model or 'hashed')
        print(f'compact_near · 本地 v2 合成场景 / seed {scenario.seed} / {scenario.layout} / {scenario.error_model}')
    else:
        print('请在官方模拟器启动「问题3演练测试」，等待倒计时结束；每次运行前需重新开始一局。')
        robot_id = (args.robot_id or input('登录队号：')).strip()
        if not robot_id:
            parser.error('官方演练需要登录队号。')
        if input('确认演练接口已就绪，回车运行；输入 q 取消：').strip().lower() == 'q':
            return 0
    parent = (args.output_dir or script_path.parent/'fusion_compact_runs').resolve()
    out = parent/args.backend/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    print(f'结果目录：{out}', flush=True)
    summary = execute(entry, out, scenario=scenario, base_url=args.base_url,
                      robot_id=robot_id, case_code=args.case_code)
    total = str(summary['evaluation']['total_targets']) if scenario else '待核对官方总数'
    print('策略完成状态：' + ('完成' if summary['passed'] else '未完成或核验失败'))
    print(f"清除数量：{summary['cleared_count']} / {total}")
    avg = summary['average_time_s']
    print('平均虚拟耗时：' + (f'{avg:.2f} 秒/源' if avg is not None else '未定义'))
    print(f"失败清除次数：{summary['public_metrics']['failed_clear_count']}；程序耗时：{summary['program_time_s']:.2f} 秒")
    print(f"停止原因：{summary['stop_reason']}")
    print(f'结果目录：{out}')
    if scenario is None:
        print('请对照官方结束页核对总数；当前仅完成接口与日志核验。')
    else:
        print('本地合成场景结果，不是官方成绩。')
        if not args.no_open:
            webbrowser.open((out/'replay.html').as_uri())
    return 0 if summary['passed'] else 1
