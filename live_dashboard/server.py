"""Read-only Excel leaderboard. Python standard library; no workbook writes."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
from pathlib import Path
import re
import sqlite3
import threading
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
DEFAULT_SOURCE = HERE.parent / "output" / "官方八策略持续测试"
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
TZ = timezone(timedelta(hours=8))
APP_ID = "math-model-excel-dashboard-v1"


def read_sheets(content):
    """Read cached values only; never execute Excel formulas or external links."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared = ["".join(t.text or "" for t in item.findall(".//s:t", NS))
                      for item in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        rels = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(
            archive.read("xl/_rels/workbook.xml.rels"))}
        sheets = {}
        for sheet in ET.fromstring(archive.read("xl/workbook.xml")).find("s:sheets", NS):
            rid = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            target = rels[rid]
            target = target.lstrip("/") if target.startswith("/") else "xl/" + target
            root = ET.fromstring(archive.read(target))
            cells = {}
            for row in root.findall("s:sheetData/s:row", NS):
                for cell in row:
                    kind = cell.attrib.get("t")
                    value = cell.find("s:v", NS)
                    value = value.text if value is not None else None
                    if kind == "s" and value is not None:
                        value = shared[int(value)]
                    elif kind == "inlineStr":
                        value = "".join(t.text or "" for t in cell.findall(".//s:t", NS))
                    elif kind == "e":
                        raise ValueError("Excel 含错误值：" + cell.attrib["r"])
                    elif value is not None and kind not in ("str", "d"):
                        value = float(value)
                        if not math.isfinite(value):
                            raise ValueError("Excel 含非有限数值")
                        if value.is_integer():
                            value = int(value)
                    cells[cell.attrib["r"]] = value
            sheets[sheet.attrib["name"]] = cells
        return sheets


def excel_time(value):
    if isinstance(value, (int, float)):
        # This workbook's exporter converts ISO timestamps to UTC Excel serials.
        return (datetime(1899, 12, 30, tzinfo=timezone.utc) + timedelta(days=value)).astimezone(TZ).isoformat()
    if isinstance(value, str) and value:
        parsed = datetime.fromisoformat(value)
        return parsed.replace(tzinfo=TZ).isoformat() if parsed.tzinfo is None else parsed.isoformat()
    return None


def parse_workbook(content):
    sheets = read_sheets(content)
    summary, detail = sheets["策略与数量汇总"], sheets["逐局官方记录"]
    overview = []
    header = next(int(re.search(r"\d+$", key).group()) for key, value in summary.items()
                  if key.startswith("A") and value == "问题"
                  and summary.get("C" + re.search(r"\d+$", key).group()) == "局数")
    r = header + 1
    while isinstance(summary.get(f"A{r}"), (int, float)) and summary.get(f"B{r}"):
        get = lambda col: summary.get(f"{col}{r}")
        if get("B") is not None:
            overview.append(dict(question=get("A"), name=get("B"), attempts=get("C"),
                                 passed=get("D"), failed=get("E"), pass_rate=get("F"),
                                 mean=get("G"), median=get("H"), p90=get("I"),
                                 matched_mean=get("J"), common_counts=get("K"),
                                 min_group_runs=get("L")))
        r += 1
    runs = []
    row_numbers = sorted({int(re.search(r"\d+$", key).group()) for key in detail})
    for r in row_numbers:
        get = lambda col: detail.get(f"{col}{r}")
        if r < 7 or not isinstance(get("A"), (int, float)):
            continue
        runs.append(dict(index=get("A"), question=get("B"), name=get("C"),
                         version=get("D"), count=get("E"), omni=get("F"), directional=get("G"),
                         cleared=get("H"), total_seconds=get("I"), mean=get("J"), wall=get("K"),
                         passed=get("L") == "通过", status=get("M"),
                         started=excel_time(get("O")), finished=excel_time(get("P")),
                         error=get("Q")))
    if not overview or sum(x["attempts"] for x in overview) != len(runs):
        raise ValueError("Excel 汇总与逐局记录不一致，等待下次完整导出")
    for item in overview:
        selected = [r for r in runs if r["question"] == item["question"] and r["name"] == item["name"]]
        if len(selected) != item["attempts"] or sum(r["passed"] for r in selected) != item["passed"]:
            raise ValueError("Excel 策略汇总与明细不一致")
    recent = [r for r in runs if r["started"] and r["finished"]][-64:]
    hourly = None
    if len(recent) >= 8:
        seconds = (datetime.fromisoformat(recent[-1]["finished"]) -
                   datetime.fromisoformat(recent[0]["started"])).total_seconds()
        if seconds > 0:
            hourly = len(recent) * 3600 / seconds
    short_recent = recent[-12:]
    short_hourly = None
    if len(short_recent) >= 8:
        seconds = (datetime.fromisoformat(short_recent[-1]['finished']) -
                   datetime.fromisoformat(short_recent[0]['started'])).total_seconds()
        if seconds > 0:
            short_hourly = len(short_recent) * 3600 / seconds
    return dict(overview=overview, runs=runs, workbook_note=summary.get("A3"),
                hourly=hourly, rate_sample=len(recent),
                short_hourly=short_hourly, short_rate_sample=len(short_recent))


def add_program_times(runs, source):
    """Join the exact recorded run to its policy timer; never substitute UI wall time."""
    for run in runs:
        run['program_seconds'] = None
    source = Path(source).resolve()
    try:
        with closing(sqlite3.connect((source / 'observations.sqlite3').as_uri() + '?mode=ro', uri=True)) as db:
            records = {}
            for (payload,) in db.execute('SELECT data FROM runs'):
                try:
                    row = json.loads(payload)
                    records[(row['index'], row['question'], row['label'], row['version'])] = row
                except (ValueError, KeyError, TypeError):
                    continue
    except sqlite3.Error:
        return
    for run in runs:
        row = records.get((run['index'], run['question'], run['name'], run['version']))
        if not row or not row.get('directory'):
            continue
        try:
            value = row.get('program_time_s')
            if type(value) in (int, float) and math.isfinite(value) and value >= 0:
                run['program_seconds'] = value
                continue
            path = (source / row['directory'] / 'summary.json').resolve()
            if not path.is_relative_to(source):
                continue
            value = json.loads(path.read_text(encoding='utf-8-sig')).get('program_time_s')
            if type(value) in (int, float) and math.isfinite(value) and value >= 0:
                run['program_seconds'] = value
        except (OSError, ValueError, TypeError, AttributeError):
            continue


class Snapshot:
    def __init__(self, source):
        self.source = Path(source)
        self.lock = threading.Lock()
        self.key = None
        self.cached = None

    def get(self):
        with self.lock:
            warning = None
            try:
                files = [p for p in [self.source / "官方策略成绩.xlsx",
                                     self.source / "官方策略成绩_最新.xlsx"] if p.is_file()]
                if not files:
                    raise FileNotFoundError("尚未找到官方策略成绩.xlsx，等待测试程序导出")
                path = max(files, key=lambda p: p.stat().st_mtime_ns)
                before = path.stat()
                key = (str(path), before.st_mtime_ns, before.st_size)
                if key != self.key:
                    content = path.read_bytes()
                    after = path.stat()
                    if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size):
                        raise ValueError("Excel 正在更新")
                    parsed = parse_workbook(content)
                    add_program_times(parsed['runs'], self.source)
                    parsed.update(source=path.name, source_updated=datetime.fromtimestamp(
                        before.st_mtime, TZ).isoformat())
                    self.cached, self.key = parsed, key
            except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile) as error:
                if self.cached is None:
                    raise ValueError("暂时无法读取成绩，请稍后刷新：" + str(error)) from error
                warning = "Excel 暂时不可读取，保留上次成功的成绩；5 秒后重试。"
            status = {}
            try:
                raw = json.loads((self.source / "status.json").read_text(encoding="utf-8-sig"))
                status = {k: raw.get(k) for k in ("state", "updated", "round", "index", "last_index", "candidate", "active_candidates", "active_labels")}
            except (OSError, ValueError):
                status = {"state": "unknown"}
            try:
                archived = json.loads((self.source/'archive_summary.json').read_text(encoding='utf-8'))
                count = archived.get('archived_failed_runs')
                if type(count) is int and count >= 0:
                    status['archived_failed_runs'] = count
            except (OSError, ValueError):
                pass
            return {**self.cached, "status": status, "warning": warning,
                    "checked_at": datetime.now(TZ).isoformat()}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        try:
            if path == "/api/health":
                payload, mime = json.dumps({"app": APP_ID}).encode(), "application/json"
            elif path == "/api/data":
                payload = json.dumps(self.server.snapshot.get(), ensure_ascii=False, allow_nan=False).encode("utf-8")
                mime = "application/json; charset=utf-8"
            elif path in ("/", "/index.html", "/app.js", "/style.css"):
                name = "index.html" if path == "/" else path[1:]
                payload = (HERE / name).read_bytes()
                mime = {"index.html": "text/html", "app.js": "text/javascript", "style.css": "text/css"}[name] + "; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
        except (OSError, ValueError) as error:
            payload = json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8")
            mime = "application/json; charset=utf-8"
            self.send_response(503)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError:
        with urllib.request.urlopen(url + "/api/health", timeout=2) as response:
            if json.load(response).get("app") != APP_ID:
                raise RuntimeError("端口已被其他程序占用，请使用 --port 指定其他端口")
        if args.open_browser:
            webbrowser.open(url)
        return
    server.snapshot = Snapshot(args.source)
    if args.open_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
