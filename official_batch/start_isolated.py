"""Keep official practice on a separate Win32 desktop, without switching to it."""
import argparse
import ctypes
from datetime import datetime
import json
import msvcrt
import os
from pathlib import Path
import subprocess
from desktop_process import DesktopProcess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'output/官方八策略持续测试'
DESKTOP = 'CUMCMOfficialPractice'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulator', type=Path, default=Path('D:/CUMCM2026B/simulator/jammers-simulator.exe'))
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT/'isolated.lock').open('a+b') as lock:
        lock.seek(0, 2)
        if not lock.tell():
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return
        if (OUT/'STOP').exists():
            raise RuntimeError('Remove the STOP marker before starting practice.')
        check = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                                "if ([System.Diagnostics.Process]::GetProcessesByName('jammers-simulator').Length -gt 0) { exit 2 }"],
                               capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if check.returncode:
            raise RuntimeError('An existing simulator is running. Finish its practice and close it before starting isolated mode.')
        native = ctypes.WinDLL('user32', use_last_error=True)
        native.CreateDesktopW.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_void_p,
                                         ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
        native.CreateDesktopW.restype = ctypes.c_void_p
        native.CloseDesktop.argtypes = [ctypes.c_void_p]
        desktop = native.CreateDesktopW(DESKTOP, None, None, 0, 0x01FF, None)
        if not desktop:
            raise ctypes.WinError(ctypes.get_last_error())
        simulator = None
        try:
            simulator = DesktopProcess([args.simulator], cwd=args.simulator.parent, desktop=DESKTOP)
            with (OUT/'isolated.log').open('a', encoding='utf-8') as log:
                watcher = DesktopProcess([ROOT/'.venv/Scripts/pythonw.exe', '-B', '-X', 'utf8',
                                          ROOT/'official_batch/desktop_entry.py'], cwd=ROOT, desktop=DESKTOP)
                (OUT/'isolated_desktop.json').write_text(json.dumps(dict(
                    desktop=DESKTOP, keeper_pid=os.getpid(), simulator_pid=simulator.pid,
                    watcher_pid=watcher.pid, started=datetime.now().astimezone().isoformat()), indent=2), encoding='utf-8')
                watcher.wait()
                watcher.close()
        finally:
            # The watcher exits after STOP and the current practice finishes.
            if simulator is not None and simulator.poll() is None:
                simulator.terminate()
                simulator.wait(timeout=15)
            if simulator is not None:
                simulator.close()
            native.CloseDesktop(desktop)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        import traceback
        OUT.mkdir(parents=True, exist_ok=True)
        with (OUT/'isolated.log').open('a', encoding='utf-8') as log:
            traceback.print_exc(file=log)
        raise
