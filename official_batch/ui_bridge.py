"""Reuse PowerShell for UI inspection; never automatically repeat an action."""
import atexit
import json
from pathlib import Path
import queue
import subprocess
import threading


class UIBridge:
    def __init__(self):
        self.process = None
        self.lock = threading.Lock()
        atexit.register(self.close)

    def close(self):
        process, self.process = self.process, None
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
            process.stdin.close()
            process.stdout.close()

    def _start(self):
        self.close()
        process = subprocess.Popen(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                    '-File', str(Path(__file__).with_name('ui_server.ps1'))],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, encoding='utf-8', bufsize=1, creationflags=subprocess.CREATE_NO_WINDOW)
        self.process = process
        self.responses = queue.Queue()
        def read(stream, responses):
            try:
                for line in stream:
                    responses.put(line)
            finally:
                responses.put(None)
        threading.Thread(target=read, args=(process.stdout, self.responses), daemon=True).start()

    def call(self, action, problem, screenshot=None, timeout=30):
        with self.lock:
            if self.process is None or self.process.poll() is not None:
                self._start()
            try:
                self.process.stdin.write(json.dumps(dict(action=action, problem=problem,
                    screenshot=str(screenshot) if screenshot else None), ensure_ascii=False)+'\n')
                self.process.stdin.flush()
                line = self.responses.get(timeout=timeout)
                if line is None:
                    raise RuntimeError('界面检查进程已退出')
                response = json.loads(line)
            except (OSError, ValueError, queue.Empty, RuntimeError) as exc:
                self.close()
                raise RuntimeError('界面操作未完成；下次重试先重新检查状态') from exc
            if 'error' in response:
                raise RuntimeError('官方窗口操作失败：'+response['error'])
            return response['state']
