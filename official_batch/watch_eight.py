"""Detached watchdog. One instance, persistent logs, restart after crashes."""
from datetime import datetime
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'output/官方八策略持续测试'
OUT.mkdir(parents=True,exist_ok=True)
lock = (OUT/'watchdog.lock').open('a+b')
lock.seek(0,2)
if lock.tell()==0:
    lock.write(b'0')
    lock.flush()
lock.seek(0)
try:
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
except OSError:
    raise SystemExit(0)
python = ROOT/'.venv/Scripts/python.exe'
while not (OUT/'STOP').exists():
    try:
        with (OUT/'后台运行.log').open('a',encoding='utf-8') as log:
            log.write(f'\n{datetime.now().isoformat()} watchdog starting runner\n')
            log.flush()
            worker = subprocess.Popen([str(python),'-B','-X','utf8',str(ROOT/'run_eight_official_forever.py')],
                         cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW)
            (OUT/'watchdog.json').write_text(json.dumps(dict(watchdog_pid=os.getpid(),runner_pid=worker.pid,
                         started=datetime.now().astimezone().isoformat(),output=str(OUT)),ensure_ascii=False,indent=2),encoding='utf-8')
            worker.wait()
            log.write(f'{datetime.now().isoformat()} runner exited {worker.returncode}\n')
            log.flush()
    except Exception as exc:
        with (OUT/'后台运行.log').open('a',encoding='utf-8') as log:
            log.write(f'{datetime.now().isoformat()} watchdog error {type(exc).__name__}: {exc}\n')
    for _ in range(20):
        if (OUT/'STOP').exists():
            break
        time.sleep(1)
