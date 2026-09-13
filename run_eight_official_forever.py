"""Continuous eight-policy official practice. Durable records, automatic recovery, no formal tests."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import time
import traceback

import run_official_batch as batch
from official_batch.eight_report import export, atomic_text
from official_batch.archive_failed import known_cases

ROOT = Path(__file__).resolve().parent
BUNDLE = ROOT/'Policy候选对比_20260912'
DEFAULT_OUTPUT = ROOT/'output/官方八策略持续测试'
FLAGS = subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
RETRY_SECONDS = 5


def now():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def freeze(folder):
    expected = json.loads((BUNDLE/'源码指纹.json').read_text(encoding='utf-8'))
    candidates = json.loads((BUNDLE/'候选清单.json').read_text(encoding='utf-8'))
    version = hashlib.sha256(json.dumps([expected,candidates],sort_keys=True).encode()).hexdigest()[:16]
    target = folder/'versions'/version
    runtime = target/'source'
    for name, digest in expected.items():
        raw = (BUNDLE/'源码快照'/name).read_bytes()
        # Git on Windows checks out text with CRLF. Validate canonical LF bytes
        # against the upstream manifest, without touching the checkout.
        if hashlib.sha256(raw).hexdigest()!=digest:
            raw = raw.replace(b'\r\n',b'\n')
        if hashlib.sha256(raw).hexdigest()!=digest:
            raise RuntimeError('Source manifest mismatch: '+name)
        path = runtime/name
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
                raise RuntimeError('Frozen runtime modified: '+name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    batch.save(target/'manifest.json', dict(version=version,files=expected,candidates=candidates))
    registry=ROOT/'official_batch/extra_candidates.json'
    if registry.exists():
        for entry in json.loads(registry.read_text(encoding='utf-8')):
            source=folder/entry['runtime']
            manifest=json.loads((source.parent/'manifest.json').read_text(encoding='utf-8'))
            for name,digest in manifest['files'].items():
                if hashlib.sha256((source/name).read_bytes()).hexdigest()!=digest:
                    raise RuntimeError('Additional candidate source modified: '+name)
            candidates.append(entry)
    if len({c['key'] for c in candidates})!=len(candidates):
        raise RuntimeError('Duplicate candidate keys')
    return runtime, version, candidates


def powershell(script, *args, timeout=40):
    result = subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(script),*map(str,args)],
                            capture_output=True,encoding='utf-8',errors='replace',timeout=timeout,creationflags=FLAGS)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or 'Windows UI command failed')
    return result.stdout


def ensure_ready(args):
    try:
        state = batch.ui()
    except RuntimeError:
        # Startup helper shows the app window for UI Automation, while shell
        # helpers remain hidden. It never starts a second simulator instance.
        powershell(ROOT/'official_batch/ensure_simulator.ps1','-Executable',args.simulator)
        time.sleep(2)
        state = batch.ui()
    texts = batch.names(state)
    if '队号 '+args.team in texts:
        return state
    if '登录模拟器' in texts:
        powershell(ROOT/'official_batch/login.ps1','-CredentialPath',args.credential)
        deadline = time.monotonic()+60
        while time.monotonic()<deadline:
            time.sleep(2)
            state = batch.ui()
            if '队号 '+args.team in batch.names(state):
                return state
        raise RuntimeError('官方登录暂未成功；稍后自动重试')
    raise RuntimeError('官方窗口尚未就绪或登录队号不匹配')


def records(db, version=None):
    # Each candidate key is immutable. Keep historical versions in the same
    # report rather than resetting old sample counts when adding candidates.
    return [json.loads(r[0]) for r in db.execute('SELECT data FROM runs ORDER BY id')]


def active_candidates(candidates, selection=ROOT/'official_batch/active_candidates.json'):
    if not selection.exists():
        active = [c for c in candidates if c.get('enabled', True)]
    else:
        keys = json.loads(selection.read_text(encoding='utf-8'))
        known = {c['key'] for c in candidates}
        if not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
            raise ValueError('Active candidates must be a list of keys')
        if len(set(keys)) != len(keys) or set(keys) - known:
            raise ValueError('Duplicate or unknown active candidate keys')
        active = [c for c in candidates if c['key'] in keys]
    if not active:
        raise ValueError('No active candidates selected')
    return active


def ensure_startable(args, problem):
    """Allow asynchronous page transitions before applying network backoff."""
    state = batch.prepare_menu(ensure_ready(args))
    deadline = time.monotonic() + 5
    while not batch.button(state, f'开始问题{problem}演练测试'):
        if time.monotonic() >= deadline:
            raise RuntimeError('演练入口尚未恢复，等待连接或测试状态恢复后重试；不新增成绩记录')
        # InvokePattern can return before the simulator finishes navigation.
        # Inspect only: do not invoke Return repeatedly or touch another test.
        time.sleep(0.25)
        state = batch.ui()
    return state


def store(db, row):
    db.execute('UPDATE runs SET data=? WHERE id=?',(json.dumps(row,ensure_ascii=False,allow_nan=False),row['index']))
    db.commit()


def recover_owned(row, args):
    """Never send recovery actions to a different case or formal test."""
    state = ensure_ready(args)
    texts = batch.names(state)
    if '测试已结束' in texts:
        batch.prepare_menu(state)
        return
    if row.get('case_code') and f"问题{row['question']} 演练 测试" in texts and row['case_code'] in texts:
        # The worker was killed before recovery. Its action stream cannot race
        # this one; exit applies only to this runner's known practice case.
        from b3_policy_lab import B3
        from jammer_sim.client import HttpTransport, Robot
        try:
            Robot(HttpTransport('http://127.0.0.1:2026',timeout=5),robot_id=args.team).action('/exit')
            for _ in range(12):
                time.sleep(1)
                state = batch.ui()
                if '测试已结束' in batch.names(state):
                    batch.prepare_menu(state)
                    return
        except Exception:
            pass
        # Restart only when the same owned practice case is still visible.
        state = batch.ui()
        if row['case_code'] in batch.names(state) and f"问题{row['question']} 演练 测试" in batch.names(state):
            pid = state['ProcessId']
            subprocess.run(['taskkill','/PID',str(pid),'/T','/F'],capture_output=True,creationflags=FLAGS)
            time.sleep(2)
            ensure_ready(args)


def run_one(args, folder, runtime, version, candidate, index, used, db, round_no, prepared_state=None):
    slot = folder/'runs'/f"{index:07d}_{candidate['key']}"
    slot.mkdir(parents=True,exist_ok=False)
    row = dict(index=index,question=candidate['question'],key=candidate['key'],label=candidate['label'],version=version,
               started=now(),status='starting',passed=False,round=round_no,directory=str(slot.relative_to(folder)))
    store(db,row)
    start_time = time.monotonic()
    row['timings'] = {}
    process = None
    try:
        case, state = batch.start(candidate['question'],args.team,used,prepared_state=prepared_state)
        row['timings']['open_s'] = time.monotonic()-start_time
        row.update(case_code=case,status='running')
        store(db,row)
        used.add(case)
        batch.save(slot/'start_ui.json',state)
        spec = dict(candidate,runtime=str(runtime),version=version,team=args.team,case=case,out=str(slot/'result'))
        batch.save(slot/'session.json',spec)
        with (slot/'console.log').open('w',encoding='utf-8') as console:
            worker_started = time.monotonic()
            process = subprocess.Popen([sys.executable,'-B','-X','utf8',str(ROOT/'official_batch/eight_worker.py'),str(slot/'session.json')],
                         cwd=ROOT,stdout=console,stderr=subprocess.STDOUT,creationflags=FLAGS)
            row['worker_pid'] = process.pid
            store(db,row)
            process.wait(timeout=args.timeout)
            row['timings']['worker_s'] = time.monotonic()-worker_started
        row['program_exit_code'] = process.returncode
        summaries = list((slot/'result').rglob('summary.json'))
        if len(summaries)!=1:
            raise RuntimeError('策略未生成唯一摘要，详见本局console.log')
        out = summaries[0].parent
        row['directory'] = str(out.relative_to(folder))
        verify_started = time.monotonic()
        verified = batch.verify(out,candidate['question'],case)
        row['timings']['verify_s'] = time.monotonic()-verify_started
        from jammer_sim.analysis import read_jsonl,summarize_events
        public = summarize_events(read_jsonl(out/'events.jsonl'))
        average = public['virtual_time_s']/verified['official_total']
        if verified['passed'] and abs(average-verified['average_time_s'])>1e-7:
            raise RuntimeError('摘要时间与官方响应日志复算不一致')
        summary = json.loads(summaries[0].read_text(encoding='utf-8'))
        expected_policy = {'q3_01':'frozen','q3_41':'active_b_cost','q3_fusion':'guarded_all','q3_fusion_new':'compact_near'}.get(candidate['key'],candidate['key'])
        if summary['policy']!=expected_policy:
            raise RuntimeError(f"实际策略标识与候选不符：{summary['policy']} / {expected_policy}")
        row.update(verified)
        row['average_time_s'] = average if verified['passed'] else None
        row['passed'] = bool(verified['passed'] and process.returncode==0)
        row['status'] = 'passed' if row['passed'] else 'failed'
        if not row['passed']:
            row['error'] = summary.get('error') or summary.get('stop_reason') or '全清、日志或进程核验未通过'
    except BaseException as exc:
        if process is not None and process.poll() is None:
            subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True,creationflags=FLAGS)
            process.wait(timeout=20)
        row.update(status='interrupted' if isinstance(exc,KeyboardInterrupt) else 'error',error=f'{type(exc).__name__}: {exc}',passed=False)
        (slot/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
        # Preserve observable official counts even if policy execution failed.
        try:
            state = batch.ui(screenshot=slot/'failure.png')
            batch.save(slot/'failure_ui.json',state)
            if row.get('case_code'):
                total,omni,directional = batch.end_counts(state,row['question'],row['case_code'])
                row.update(official_total=total,omnidirectional=omni,directional=directional)
        except Exception:
            pass
        if isinstance(exc,KeyboardInterrupt):
            raise
    finally:
        row.update(finished=now(),wall_time_s=time.monotonic()-start_time)
        store(db,row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--credential',type=Path,default=ROOT/'tmp/official_practice_credential.xml')
    parser.add_argument('--team',help='默认从本机加密凭据读取')
    parser.add_argument('--simulator',type=Path,default=Path('D:/CUMCM2026B/simulator/jammers-simulator.exe'))
    parser.add_argument('--timeout',type=int,default=1200)
    parser.add_argument('--rounds',type=int,default=0,help='0=无限；每轮八个策略各一局')
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--report-only',action='store_true')
    args = parser.parse_args()
    folder = args.output.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    runtime,version,candidates = freeze(folder)
    active = active_candidates(candidates)
    if args.check:
        for c in active:
            spec = folder/'versions'/version/f"check_{c['key']}.json"
            batch.save(spec,dict(c,runtime=str(folder/c['runtime']) if c.get('runtime') else str(runtime)))
            checked=subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'official_batch/eight_worker.py'),str(spec),'--check'],cwd=ROOT,creationflags=FLAGS,capture_output=True,text=True,encoding='utf-8')
            if checked.returncode:
                raise RuntimeError(checked.stdout+'\n'+checked.stderr)
            print('CHECK '+c['key'],flush=True)
        return 0
    if not args.report_only and not args.team:
        args.team = powershell(ROOT/'official_batch/login.ps1','-CredentialPath',args.credential,'-IdentityOnly').strip()
    with batch.batch_lock():
        db = sqlite3.connect(folder/'observations.sqlite3')
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, version TEXT NOT NULL, data TEXT NOT NULL)')
        db.commit()
        def status(state, **extra):
            value = dict(state=state,updated=now(),pid=os.getpid(),version=version,
                         active_candidates=[c['key'] for c in active],
                         active_labels=[c['label'] for c in active],**extra)
            batch.save(folder/'status.json',value)
            return value
        def report(state, **extra):
            return export(folder,records(db,version),candidates,status(state,**extra))
        if args.report_only:
            report('report_only')
            return 0
        batch.enable_ui_server()
        from official_batch.background_excel import BackgroundExcel
        excel = BackgroundExcel(ROOT, folder, FLAGS)
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
        # Resume interrupted work as an explicit failure, never silently drop it.
        pending = []
        for row in records(db,version):
            if row['status'] in ('starting','running'):
                pending.append(dict(row))
                row.update(status='interrupted',passed=False,finished=now(),error='上次进程中断，保留该局；恢复后使用新案例')
                store(db,row)
        completed_rounds = 0
        failures = 0
        while not (folder/'STOP').exists():
            try:
                for row in pending:
                    # Orphan worker process is terminated only if its command
                    # points to this batch's exact session file.
                    pid = row.get('worker_pid')
                    if pid:
                        powershell(ROOT/'official_batch/stop_orphan.ps1','-WorkerId',pid,'-BatchFolder',folder)
                    recover_owned(row,args)
                pending.clear()
                rows = records(db,version)
                used = known_cases(db, rows)
                counts = {c['key']:sum(r['key']==c['key'] for r in rows) for c in active}
                round_no = min(counts.values())+1
                order = list(active)
                random.Random(20260912+round_no).shuffle(order)
                # Finish least-sampled candidates first after resume.
                order.sort(key=lambda c:counts[c['key']])
                order = [c for c in order if counts[c['key']]==min(counts.values())]
                for c in order:
                    if (folder/'STOP').exists():
                        break
                    menu_started = time.monotonic()
                    prepared_state = ensure_startable(args, c['question'])
                    menu_seconds = time.monotonic()-menu_started
                    candidate_version=c.get('source_version',version)
                    candidate_runtime=folder/c['runtime'] if c.get('runtime') else runtime
                    initial = dict(question=c['question'],key=c['key'],label=c['label'],version=candidate_version,
                                   started=now(),status='starting',passed=False,round=round_no)
                    index = db.execute('INSERT INTO runs(version,data) VALUES (?,?)',(candidate_version,json.dumps(initial,ensure_ascii=False))).lastrowid
                    initial['index'] = index
                    store(db,initial)
                    # run_one immediately stores a complete starting record.
                    report_state = status('running',candidate=c['key'],round=round_no,index=index)
                    print(f"{now()} START {index} Q{c['question']} {c['label']}",flush=True)
                    row = run_one(args,folder,candidate_runtime,candidate_version,c,index,used,db,round_no,prepared_state)
                    row['timings']['menu_s'] = menu_seconds
                    store(db,row)
                    report_started = time.monotonic()
                    report('running',candidate=c['key'],round=round_no,last_index=index)
                    row['timings']['report_s'] = time.monotonic()-report_started
                    store(db,row)
                    print(f"{now()} RESULT {index} {c['key']} passed={row['passed']} count={row.get('official_total')} seconds_each={row.get('average_time_s')}",flush=True)
                    print(f"{now()} TIMING {index} "+json.dumps(row['timings']),flush=True)
                    if row['passed']:
                        # A completed case proves recovery; do not carry old
                        # connection failures into the next strategy's wait.
                        failures = 0
                    if not row['passed']:
                        if not row.get('case_code') and not row.get('worker_pid'):
                            # A failed connection/start is not a reason to sweep
                            # every strategy again at two-second intervals.
                            raise RuntimeError('本局未能启动演练，暂停采样并等待恢复：'+row.get('error','未知启动错误'))
                        pending.append(row)
                        recover_owned(row,args)
                        pending.clear()
                completed_rounds += 1
                failures = 0
                # CSV/JSON update after every run; Excel formatting runs while
                # the next case starts, with at most one writer at a time.
                excel.request()
                if args.rounds and completed_rounds>=args.rounds:
                    report('completed_requested_rounds')
                    return 0
            except KeyboardInterrupt:
                report('stopped_by_user')
                return 130
            except Exception as exc:
                failures += 1
                delay = RETRY_SECONDS
                report('retrying',error=str(exc),retry_after_seconds=delay)
                print(f'{now()} RETRY in {delay}s: {exc}',flush=True)
                for _ in range(delay):
                    if (folder/'STOP').exists():
                        break
                    time.sleep(1)
        report('stopped_by_user')
        return 0


if __name__=='__main__':
    for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
        os.environ.setdefault(name,'1')
    raise SystemExit(main())
