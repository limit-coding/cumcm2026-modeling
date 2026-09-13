"""Single Excel writer; do not block the next practice case on formatting."""
import atexit
import subprocess
import time


class BackgroundExcel:
    def __init__(self, root, folder, flags=0):
        self.root, self.folder, self.flags = root, folder, flags
        self.process = self.log = None
        atexit.register(self.finish)

    def _reap(self):
        if self.process is None:
            return True
        if self.process.poll() is None:
            if time.monotonic() - self.started < 120:
                return False
            self.process.kill()
            self.process.wait(timeout=5)
        if self.process.returncode:
            print('Excel后台导出失败；成绩已保存，下轮重试。', flush=True)
        self.log.close()
        self.process = self.log = None
        return True

    def request(self):
        if not self._reap():
            return
        exporter = self.root/'official_batch/export_eight_xlsx.mjs'
        if not exporter.exists():
            return
        self.log = (self.folder/'xlsx_export.log').open('a', encoding='utf-8')
        try:
            # workbook_data.json is atomically replaced; the exporter reads one
            # complete snapshot. Never run two exporters against the same file.
            self.process = subprocess.Popen(['node', str(exporter), str(self.folder)],
                cwd=self.root, stdout=self.log, stderr=subprocess.STDOUT, creationflags=self.flags)
            self.started = time.monotonic()
        except OSError as exc:
            self.log.close()
            self.log = None
            print('Excel后台导出暂未启动：'+str(exc), flush=True)

    def finish(self):
        if self.process is not None:
            try:
                self.process.wait(timeout=120)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
            self._reap()
