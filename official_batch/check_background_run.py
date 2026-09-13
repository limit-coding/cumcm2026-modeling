"""Run one real practice round while measuring simulator foreground transitions."""
import argparse
import ctypes
import json
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulator-pid', required=True, type=int)
    parser.add_argument('--observe-only', action='store_true')
    parser.add_argument('--seconds', type=float, default=90)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    target = root/'tmp/background_check'
    target.mkdir(parents=True, exist_ok=True)
    native = ctypes.WinDLL('user32', use_last_error=True)
    native.GetForegroundWindow.restype = ctypes.c_void_p
    native.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    def foreground():
        pid = ctypes.c_ulong()
        native.GetWindowThreadProcessId(native.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value
    previous = foreground()
    result = dict(initial_simulator_foreground=previous == args.simulator_pid,
                  simulator_foreground_transitions=0, samples=0)
    started = time.monotonic()
    if args.observe_only:
        while time.monotonic()-started < args.seconds:
            current = foreground()
            result['samples'] += 1
            if current == args.simulator_pid and previous != current:
                result['simulator_foreground_transitions'] += 1
            previous = current
            time.sleep(0.05)
        result.update(elapsed_s=round(time.monotonic()-started, 2), observe_only=True)
        (target/'isolated_focus.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result))
        return
    with (target/'runner.log').open('w', encoding='utf-8') as log:
        process = subprocess.Popen([str(root/'.venv/Scripts/python.exe'), '-B', '-X', 'utf8',
                                    str(root/'run_eight_official_forever.py'), '--rounds', '1'],
                                   cwd=root, stdout=log, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        while process.poll() is None:
            current = foreground()
            result['samples'] += 1
            if current == args.simulator_pid and previous != current:
                result['simulator_foreground_transitions'] += 1
            previous = current
            time.sleep(0.05)
        result.update(exit_code=process.returncode, elapsed_s=round(time.monotonic()-started, 2))
    (target/'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
