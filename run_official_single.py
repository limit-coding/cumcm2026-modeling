"""One selected frozen policy on a manually started official session; no UI clicks."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

import run_official_batch as batch
from official_batch.single_support import session

ROOT = Path(__file__).resolve().parent
RUNTIMES = ROOT/'output/官方八策略持续测试'
OUTPUT = ROOT/'output/正式单局测试'
WORKER = ROOT/'official_batch/eight_worker.py'
SELECTED_POLICIES = {3: 'q3_learned_b447ed93', 4: 'q4_rl6_b447ed93'}


def candidates():
    return json.loads((ROOT/'official_batch/extra_candidates.json').read_text(encoding='utf-8'))


def selected_candidates(entries):
    selected = []
    for question, key in SELECTED_POLICIES.items():
        matches = [c for c in entries if c['key'] == key and c['question'] == question]
        if len(matches) != 1:
            raise RuntimeError(f'第{question}问已选策略缺失或重复：{key}')
        selected.append(matches[0])
    return selected


def spec_for(candidate):
    runtime = (RUNTIMES/candidate['runtime']).resolve()
    if not runtime.is_relative_to((RUNTIMES/'versions').resolve()):
        raise ValueError('Invalid frozen runtime location')
    manifest = json.loads((runtime.parent/'manifest.json').read_text(encoding='utf-8'))
    for name, digest in manifest['files'].items():
        if hashlib.sha256((runtime/name).read_bytes()).hexdigest() != digest:
            raise RuntimeError('冻结源码发生变化：'+name)
    return dict(candidate, runtime=str(runtime), version=candidate['source_version'], single_run=True)


def claim_case(folder, mode, question, case, record):
    claims = folder/'claims'
    claims.mkdir(parents=True, exist_ok=True)
    path = claims/f'{mode}_q{question}_{case}.json'
    try:
        with path.open('x', encoding='utf-8') as stream:
            json.dump(record, stream, ensure_ascii=False, indent=2)
    except FileExistsError as exc:
        raise RuntimeError('此案例已由单局入口登记过，拒绝再次进入。请查看原日志，不要重复双击。') from exc


def finish_record(spec, out, state, exit_code):
    summary = json.loads((out/'summary.json').read_text(encoding='utf-8'))
    if summary.get('policy') != spec['key'] or summary.get('source') != 'official_windows_'+spec['test_mode']:
        raise RuntimeError('运行摘要的策略或测试类型不符。')
    session(state, spec['question'], spec['test_mode'], '测试已结束', spec['case'], spec['team'])
    public = summary['public_metrics']
    completed = bool(exit_code == 0 and summary['complete'] and public['integrity_ok'] and public['clean_exit'])
    record = dict(mode=spec['test_mode'], policy=spec['key'], version=spec['version'],
                  case_code=spec['case'], program_exit_code=exit_code, program_completed=completed,
                  end_screen_verified=True, official_total=None, official_full_clear_verified=None,
                  cleared_count=summary['cleared_count'], virtual_time_s=summary['virtual_time_s'],
                  program_time_s=summary['program_time_s'],
                  upload_status='请在官方模拟器确认当前案例上传成功；脚本不代替官方上传状态')
    if spec['test_mode'] == 'practice':
        total, _, _ = batch.end_counts(state, spec['question'], spec['case'])
        record.update(official_total=total, official_full_clear_verified=completed and total==summary['cleared_count'])
    if state.get('Executable'):
        source = Path(state['Executable']).parent/'JammersSimulatorData/behavior-logs'
        logs = list(source.glob('*'+spec['case']+'.jlog'))
        if len(logs) == 1:
            shutil.copy2(logs[0], out/logs[0].name)
            record.update(encrypted_log=logs[0].name, encrypted_log_sha256=hashlib.sha256(logs[0].read_bytes()).hexdigest())
    batch.save(out/'single_verification.json', record)
    return record


def wait_for_end(spec, timeout=20):
    deadline = time.monotonic()+timeout
    while True:
        state = batch.ui()
        if '测试已结束' in batch.names(state):
            session(state, spec['question'], spec['test_mode'], '测试已结束', spec['case'], spec['team'])
            if spec['test_mode'] == 'formal':
                return state
            try:
                batch.end_counts(state, spec['question'], spec['case'])
                return state
            except (ValueError, RuntimeError):
                # The ended badge can precede the practice count panel by a frame.
                pass
        if time.monotonic() >= deadline:
            raise RuntimeError('尚未确认完整的官方结束页，请人工检查模拟器；不会重跑此局。')
        time.sleep(.25)


def execute(candidate, mode, confirmed_practice=False):
    spec = spec_for(candidate)
    spec['test_mode'] = mode
    print(f"\n问题{spec['question']} / {candidate['label']} / 版本 {spec['version']}", flush=True)
    with batch.batch_lock():
        batch.enable_ui_server()
        case, team = session(batch.ui(), spec['question'], mode)
        print(f"当前{'正式' if mode=='formal' else '演练'}案例：{case}\n登录队号：{team}", flush=True)
        if mode == 'formal' or not confirmed_practice:
            if input('确认策略和案例无误，输入 RUN 执行这一局（其他输入取消）：').strip() != 'RUN':
                return 0
        # Recheck after operator confirmation, then again inside the worker before /enter.
        state = batch.ui()
        session(state, spec['question'], mode, case=case, team=team)
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        slot = OUTPUT/f'{mode}_q{spec["question"]}_{stamp}'
        slot.mkdir(parents=True, exist_ok=False)
        out = slot/'result'
        spec.update(team=team, case=case, out=str(out))
        claim_case(OUTPUT, mode, spec['question'], case, dict(directory=str(slot), policy=spec['key'], version=spec['version']))
        batch.save(slot/'session.json', spec)
        batch.save(slot/'start_ui.json', state)
        print('开始执行；日志目录：'+str(slot), flush=True)
        process = None
        try:
            with (slot/'console.log').open('w', encoding='utf-8') as log:
                process = subprocess.Popen([sys.executable, '-B', '-X', 'utf8', str(WORKER), str(slot/'session.json')],
                                           cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                           creationflags=subprocess.CREATE_NO_WINDOW)
                code = process.wait(timeout=25*60)
            if not (out/'summary.json').exists():
                raise RuntimeError('程序未生成摘要，请查看 console.log；不要重新进入同一案例。')
            state = wait_for_end(spec)
            batch.save(out/'official_ui.json', state)
            # Capture failure must not discard a completed run's verification.
            try:
                batch.ui(screenshot=out/'official_result.png')
            except RuntimeError as exc:
                (out/'capture_error.txt').write_text(str(exc), encoding='utf-8')
            record = finish_record(spec, out, state, code)
            print(f"程序执行 {record['program_time_s']:.2f} 秒，记录清除 {record['cleared_count']} 个。", flush=True)
            print('正式测试不显示真实总数，本程序不宣称已获官方全清认证。' if mode=='formal'
                  else f"演练全清核验：{record['official_full_clear_verified']}", flush=True)
            print('请确认官方当前案例日志上传成功，并导出日志。不要立即关闭模拟器。', flush=True)
            return 0 if record['program_completed'] else 1
        except BaseException as exc:
            if process is not None and process.poll() is None:
                subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            batch.save(slot/'launcher_error.json', dict(error=str(exc), automatic_retry=False))
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('formal','practice'), default='formal')
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument('--policy', help='高级入口：冻结候选的完整 key')
    choice.add_argument('--question', type=int, choices=(3,4), help='使用已选策略：第三问 learned，第四问 rl6')
    parser.add_argument('--check-all', action='store_true', help='核验八项源码和构造，不连接模拟器')
    parser.add_argument('--check-selected', action='store_true', help='仅核验最终选择 learned / rl6，不连接模拟器')
    parser.add_argument('--confirmed-practice', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.confirmed_practice and args.mode != 'practice':
        parser.error('正式测试不能跳过策略和案例确认。')
    entries = candidates()
    if args.check_all or args.check_selected:
        target = ROOT/'tmp/formal_preflight'
        target.mkdir(parents=True, exist_ok=True)
        for c in entries if args.check_all else selected_candidates(entries):
            spec = spec_for(c)
            file = target/(c['key']+'.json')
            batch.save(file, spec)
            subprocess.run([sys.executable,'-B','-X','utf8',str(WORKER),str(file),'--check'],
                           cwd=ROOT, check=True, capture_output=True)
            print('检查通过：'+c['label'], flush=True)
        return 0
    if args.question:
        candidate = next(c for c in selected_candidates(entries) if c['question'] == args.question)
    elif not args.policy:
        selected = selected_candidates(entries)
        print('已确定第三问 learned、第四问 rl6；请选择本局题目：')
        for i,c in enumerate(selected,1):
            print(f"{i}. 第{c['question']}问 / {c['label']}")
        number = input('输入编号，其他输入取消：').strip()
        if not number.isdigit() or not 1<=int(number)<=len(selected):
            return 0
        candidate = selected[int(number)-1]
    else:
        candidate = next((c for c in entries if c['key']==args.policy), None)
        if candidate is None:
            raise ValueError('未知策略 key')
    return execute(candidate,args.mode,args.confirmed_practice)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (Exception, KeyboardInterrupt) as exc:
        print('\n执行停止：'+str(exc)+'\n没有自动开局或重试。已有日志均保留。', file=sys.stderr)
        raise SystemExit(1)
