"""Sequential official practice automation using visible Windows UI controls."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
HERE = ROOT / 'official_batch'
CASE = re.compile(r'[A-Z0-9]{4}(?:-[A-Z0-9]{4}){3}')
_ui_bridge = None


def enable_ui_server():
    global _ui_bridge
    if _ui_bridge is None:
        from official_batch.ui_bridge import UIBridge
        _ui_bridge = UIBridge()


def save(path, data):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(path)


def names(state, kind='Text'):
    return [r['Name'] for r in state['Rows'] if r['Type'] == 'ControlType.' + kind]


def button(state, name):
    return any(r['Name'] == name and r['Enabled'] and r['Type'] == 'ControlType.Button' for r in state['Rows'])


def session_case(state, problem, status):
    texts = names(state)
    if f'问题{problem} 演练 测试' not in texts or status not in texts:
        raise RuntimeError('未确认指定问题的演练状态；已停止。')
    codes = set(x for x in texts if CASE.fullmatch(x))
    if len(codes) != 1:
        raise RuntimeError('无法唯一识别当前案例编码。')
    return codes.pop()


def end_counts(state, problem, case):
    if session_case(state, problem, '测试已结束') != case:
        raise RuntimeError('结束页案例与本局不一致。')
    texts = names(state)
    index = texts.index('本次演练测试干扰源数量')
    values = [int(x) for x in texts[index+1:index+9] if x.isdigit()]
    if len(values) != 3 or values[0] <= 0 or values[0] != values[1] + values[2] or (problem == 3 and values[2]):
        raise RuntimeError('无法核对官方结束页目标总数。')
    return values


def ui(action='inspect', problem=3, screenshot=None):
    if _ui_bridge is not None:
        return _ui_bridge.call(action, problem, screenshot)
    command = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(HERE/'ui.ps1'),
               '-Action', action, '-Problem', str(problem)]
    if screenshot:
        command += ['-Screenshot', str(screenshot)]
    result = subprocess.run(command, capture_output=True, encoding='utf-8', errors='replace',
                            timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError('官方窗口操作失败：' + result.stderr.strip())
    return json.loads(result.stdout)


def dismiss_completion(state, screenshot=None):
    inspect = lambda: ui(screenshot=screenshot) if screenshot is not None else ui()
    for problem in (3, 4):
        if f'问题{problem}演练测试完成' in names(state, 'Window'):
            try:
                ui('confirm', problem)
            except RuntimeError:
                # The completion dialog can disappear between inspection and
                # invocation. Accept that only on the same completed case.
                current = inspect()
                if f'问题{problem}演练测试完成' in names(current, 'Window'):
                    raise
                if session_case(current, problem, '测试已结束') != session_case(state, problem, '测试已结束'):
                    raise RuntimeError('关闭完成提示期间案例发生变化，停止核验。')
                return current
            return inspect()
    return inspect() if screenshot is not None else state


def prepare_menu(state):
    state = dismiss_completion(state)
    if button(state, '返回演练测试'):
        for problem in (3, 4):
            if f'问题{problem} 演练 测试' in names(state):
                ui('return', problem)
                return ui()
    return state


def start(problem, team, used_cases, prepared_state=None):
    state = prepare_menu(ui()) if prepared_state is None else prepared_state
    if '队号 ' + team not in names(state) or not button(state, f'开始问题{problem}演练测试'):
        raise RuntimeError('请登录官方模拟器并停在演练选择页；不会接管正在进行的测试。')
    ui('start', problem)
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        time.sleep(0.25)
        state = ui()
        if '等待机器狗进入' not in names(state):
            continue
        case = session_case(state, problem, '等待机器狗进入')
        if case in used_cases:
            raise RuntimeError('案例编码重复，未向已有案例发送动作。')
        if '队号 ' + team not in names(state):
            raise RuntimeError('登录队号发生变化。')
        try:
            with socket.create_connection(('127.0.0.1', 2026), timeout=1):
                return case, state
        except OSError:
            continue
    raise RuntimeError('等待演练接口超时；请查看模拟器。')


def worker(spec_path):
    spec = json.loads(Path(spec_path).read_text(encoding='utf-8'))
    out = Path(spec['out'])
    if spec['problem'] == 3:
        from b3_policy_lab.catalog import get
        from b3_policy_lab.run import execute
        summary = execute(get(spec['policy']), out, base_url='http://127.0.0.1:2026',
                          robot_id=spec['team'], case_code=spec['case'])
        return 0 if summary['complete'] else 1
    sys.path.insert(0, str(ROOT/'output/B题第四问/code'))
    import run_http4
    sys.argv = ['run_http4.py', '--base-url', 'http://127.0.0.1:2026', '--robot-id', spec['team'],
                '--mode', 'practice', '--run-dir', str(out)]
    run_http4.main()
    return 0


def completed_state(problem, case):
    """The ended badge can precede rendering of the official count summary."""
    deadline = time.monotonic() + 20
    while True:
        state = ui()
        if '测试已结束' in names(state):
            # Never wait through a switch to another problem or case.
            if session_case(state, problem, '测试已结束') != case:
                raise RuntimeError('结束页案例与本局不一致。')
            if '本次演练测试干扰源数量' in names(state):
                try:
                    end_counts(state, problem, case)
                    return state
                except (ValueError, RuntimeError):
                    # Counts can also appear over several render frames.
                    pass
        if time.monotonic() > deadline:
            raise RuntimeError('算法停止后未出现完整的官方结束页与目标总数。')
        time.sleep(0.25)


def verify(out, problem, case):
    state = completed_state(problem, case)
    total, omni, directional = end_counts(state, problem, case)
    state = dismiss_completion(state, screenshot=out/'official_result.png')
    end_counts(state, problem, case)
    save(out/'official_ui.json', state)
    summary = json.loads((out/'summary.json').read_text(encoding='utf-8'))
    # Recount accepted events independently, including failed clear costs and exit.
    from b3_policy_lab import B3
    from jammer_sim.analysis import summarize_events, read_jsonl
    public = summarize_events(read_jsonl(out/'events.jsonl'))
    if public['cleared_count'] != summary['cleared_count'] or public['cleared_count'] > total:
        raise RuntimeError('公共日志清除数量与摘要或官方总数不符。')
    passed = bool(summary.get('complete') and public['integrity_ok'] and public['clean_exit'] and public['cleared_count'] == total)
    record = dict(case_code=case, official_total=total, omnidirectional=omni, directional=directional,
                  cleared_count=public['cleared_count'], clearance_rate=public['cleared_count']/total,
                  virtual_time_s=public['virtual_time_s'], average_time_s=summary.get('average_time_s'),
                  program_time_s=summary.get('program_time_s'), failed_clear_count=public['failed_clear_count'],
                  integrity_ok=public['integrity_ok'], clean_exit=public['clean_exit'], passed=passed,
                  source='official_windows_practice', verification_status='official_end_screen_verified')
    log_names = [n for n in names(state) if n.startswith(f'practice-p{problem}-') and n.endswith(case+'.jlog')]
    if len(log_names) == 1 and state.get('Executable'):
        source = Path(state['Executable']).parent/'JammersSimulatorData/behavior-logs'/log_names[0]
        if source.is_file():
            shutil.copy2(source, out/source.name)
            record.update(encrypted_log=source.name, encrypted_log_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    save(out/'official_verification.json', record)
    summary.update(official_total=total, clearance_rate=record['clearance_rate'],
                   verification_status=record['verification_status'], passed=passed)
    save(out/'summary.json', summary)
    return record


def report(batch, records, status, error=None):
    save(batch/'results.json', dict(status=status, error=error, runs=records))
    lines = ['# 官方演练批量结果', '', f'状态：{status}', '',
             '各局为官方独立随机案例；不同策略的耗时差不能直接当作同场景提升。', '',
             '| 序号 | 问题 | 策略 | 清除/总数 | 秒/目标 | 全清核验 |', '|---|---|---|---|---|---|']
    for row in records:
        average = row.get('average_time_s')
        lines.append(f"| {row['index']} | {row['problem']} | {row['policy']} | {row['cleared_count']}/{row['official_total']} | "
                     + (f'{average:.2f}' if average is not None else '—') + f" | {'通过' if row['passed'] else '未通过'} |")
    if error:
        lines += ['', '停止原因：' + error]
    (batch/'汇总.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')


@contextmanager
def batch_lock():
    import msvcrt
    path = ROOT/'tmp/official_batch.lock'
    path.parent.mkdir(exist_ok=True)
    with path.open('a+b') as stream:
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError('已有自动演练在运行，请勿同时启动两个批次。') from exc
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--problem', type=int, choices=(3, 4), default=3)
    parser.add_argument('--policies', nargs='+', help='第三问策略名；all 为全部43种')
    parser.add_argument('--rounds', type=int, default=3)
    parser.add_argument('--check', action='store_true', help='只检查环境和策略，不操作窗口')
    parser.add_argument('--worker', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args.worker)
    if os.name != 'nt':
        parser.error('自动操作官方模拟器需要 Windows。')
    if args.rounds < 1:
        parser.error('--rounds 必须大于0。')
    from b3_policy_lab.catalog import entries, get, build
    if args.problem == 4 and args.policies:
        parser.error('第四问使用已有锁定策略，不接受第三问策略名。')
    policies = args.policies or (['frozen', 'active_b_cost'] if args.problem == 3 else ['selected_b4'])
    if policies == ['all']:
        policies = [e['id'] for e in entries()]
    if args.problem == 3:
        from jammer_sim.client import Robot, HttpTransport
        for policy in policies:
            build(get(policy), Robot(HttpTransport('http://127.0.0.1:1')), lambda _: None)
    else:
        subprocess.run([sys.executable, '-B', '-X', 'utf8', str(ROOT/'output/B题第四问/code/run_http4.py'), '--help'],
                       check=True, stdout=subprocess.DEVNULL)
    if args.check:
        print(f'检查通过：问题{args.problem}，{len(policies)}种策略，{args.rounds}轮；未操作窗口或发送接口请求。')
        return 0
    with batch_lock():
        state = ui()
        teams = [t[3:].strip() for t in names(state) if re.fullmatch(r'队号 \d+', t)]
        if len(set(teams)) != 1:
            raise RuntimeError('请先在官方模拟器登录；程序从界面读取队号，不需要密码。')
        team = teams[0]
        batch = HERE/'results'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        batch.mkdir(parents=True)
        commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        save(batch/'plan.json', dict(problem=args.problem, policies=policies, rounds=args.rounds, commit=commit,
                                    source='official_practice', design='independent_random_cases_alternating_order',
                                    runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
        records, used_cases = [], set()
        print(f'结果目录：{batch}\n共 {len(policies)*args.rounds} 局。Ctrl+C立即中断；在结果目录创建 STOP 文件可在本局后停止。', flush=True)
        report(batch, records, 'running')
        try:
            for round_number in range(1, args.rounds+1):
                order = policies if round_number % 2 else list(reversed(policies))
                for policy in order:
                    if (batch/'STOP').exists():
                        report(batch, records, 'stopped_by_user')
                        return 0
                    index = len(records)+1
                    print(f'[{index}/{len(policies)*args.rounds}] 第{round_number}轮 {policy}：开始演练', flush=True)
                    case, state = start(args.problem, team, used_cases)
                    used_cases.add(case)
                    out = batch/f'{index:03d}_{policy}'
                    spec_path = batch/f'{index:03d}_session.json'
                    save(spec_path, dict(problem=args.problem, policy=policy, team=team, case=case, out=str(out)))
                    with (batch/f'{index:03d}_console.log').open('w', encoding='utf-8') as console:
                        result = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(Path(__file__).resolve()), '--worker', str(spec_path)],
                                                cwd=ROOT, stdout=console, stderr=subprocess.STDOUT, timeout=1200)
                    if not (out/'summary.json').is_file():
                        raise RuntimeError(f'{policy} 未生成摘要，请查看本局 console.log。')
                    row = verify(out, args.problem, case)
                    row.update(index=index, problem=args.problem, policy=policy, round=round_number, directory=out.name)
                    records.append(row)
                    report(batch, records, 'running')
                    print(f"  {row['cleared_count']}/{row['official_total']} 清除；平均 {row['average_time_s']} 秒/目标；核验 {'通过' if row['passed'] else '未通过'}", flush=True)
                    if result.returncode or not row['passed']:
                        raise RuntimeError('本局未通过完整核验，已保留日志并停止后续测试。')
                    ui('return', args.problem)
            report(batch, records, 'completed')
            print(f'批量完成：{len(records)} 局。汇总：{batch / "汇总.md"}', flush=True)
            return 0
        except (Exception, KeyboardInterrupt) as exc:
            error = '用户中断；请检查模拟器当前状态。' if isinstance(exc, KeyboardInterrupt) else str(exc)
            report(batch, records, 'stopped', error)
            print(f'已停止：{error}\n日志保留：{batch}', file=sys.stderr)
            return 130 if isinstance(exc, KeyboardInterrupt) else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (Exception, KeyboardInterrupt) as exc:
        print(f'无法运行：{exc}', file=sys.stderr)
        raise SystemExit(1)
