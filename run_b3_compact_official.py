"""One official Q3 practice run, using the desktop batch UI and verification."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check policy without operating simulator')
    args = parser.parse_args()
    entry = ROOT / 'b3_fusion_compact.py'
    check = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(entry), '--check'], cwd=ROOT)
    if check.returncode or args.check:
        return check.returncode
    import run_official_batch as batch
    from run_b4_official import open_simulator
    open_simulator()
    with batch.batch_lock():
        state = batch.ui()
        teams = {text[3:].strip() for text in batch.names(state) if re.fullmatch(r'队号 \d+', text)}
        if len(teams) != 1:
            raise RuntimeError('请在官方模拟器登录后重新运行；无需在脚本中输入密码。')
        team = teams.pop()
        # Accept only the operator-prepared, not-yet-entered Q3 practice session.
        if '等待机器狗进入' in batch.names(state):
            case = batch.session_case(state, 3, '等待机器狗进入')
            if '尚未进入' not in batch.names(state):
                raise RuntimeError('当前会话不是尚未进入状态，请查看模拟器。')
            with socket.create_connection(('127.0.0.1', 2026), timeout=2):
                pass
        else:
            case, state = batch.start(3, team, set())
        folder = ROOT / 'official_batch/results' / datetime.now().strftime('compact_near_%Y%m%d_%H%M%S_%f')
        folder.mkdir(parents=True, exist_ok=False)
        batch.save(folder / 'plan.json', dict(problem=3, policy='compact_near', case=case,
                   source='official_windows_practice', runs=1,
                   entry_sha256=hashlib.sha256(entry.read_bytes()).hexdigest(),
                   commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()))
        batch.report(folder, [], 'running')
        print(f'第三问 compact_near：接入演练 {case}\n结果目录：{folder}', flush=True)
        records = []
        try:
            with (folder / 'console.log').open('w', encoding='utf-8') as console:
                result = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(entry),
                    '--backend', 'official', '--robot-id', team, '--case-code', case,
                    '--output-dir', str(folder), '--no-open'], input='\n', encoding='utf-8',
                    cwd=ROOT, stdout=console, stderr=subprocess.STDOUT, timeout=1200)
            summaries = list((folder / 'official').glob('*/summary.json'))
            if len(summaries) != 1:
                raise RuntimeError('未找到唯一结果摘要，请查看 console.log；不会自动重试这一局。')
            out = summaries[0].parent
            row = batch.verify(out, 3, case)
            row.update(index=1, problem=3, policy='compact_near', round=1,
                       directory=str(out.relative_to(folder)))
            records.append(row)
            passed = result.returncode == 0 and row['passed']
            batch.report(folder, records, 'completed' if passed else 'failed')
            print(f"清除 {row['cleared_count']}/{row['official_total']}；平均 {row['average_time_s']:.2f} 秒/个；"
                  f"官方核验：{'通过' if passed else '未通过'}", flush=True)
            print(f"总虚拟耗时 {row['virtual_time_s']:.2f} 秒 ÷ 已清除 {row['cleared_count']} 个"
                  f" = {row['average_time_s']:.2f} 秒/个。不同案例请同时比较总耗时与平均值。", flush=True)
            print(f'汇总：{folder / "汇总.md"}', flush=True)
            return 0 if passed else 1
        except (Exception, KeyboardInterrupt) as exc:
            batch.report(folder, records, 'stopped', str(exc) or '用户中断')
            raise


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print('已中断，请查看模拟器状态；日志已保留。', file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f'运行失败：{exc}', file=sys.stderr)
        raise SystemExit(1)
