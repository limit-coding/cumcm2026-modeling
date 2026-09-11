"""Interactive launcher for an already prepared problem 3 practice session."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PYTHON = ROOT / '.venv/Scripts/python.exe'


def main(problem=3):
    label = '第三问' if problem == 3 else '第四问'
    problem_root = ROOT / 'output' / ('B题' + label)
    entry = problem_root / 'code' / ('run_http.py' if problem == 3 else 'run_http4.py')
    settings_path = ROOT / f'tmp/b{problem}_practice_settings.json'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check environment without connecting to a simulator')
    args = parser.parse_args()
    if not PYTHON.is_file() or not entry.is_file():
        print(f'缺少项目 Python 环境或{label}代码，请保留完整项目目录。')
        return 1
    check = subprocess.run([str(PYTHON), '-X', 'utf8', str(entry), '--help'],
                           cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if check.returncode:
        print(f'{label}运行环境检查失败：\n' + check.stderr)
        return 1
    if args.check:
        print(f'检查通过：项目 Python、{label}入口和依赖可用。未连接模拟器。')
        return 0

    print(f'{label}官方演练\n')
    print(f'1. 在官方模拟器登录，点击「开始问题{problem}演练测试」。')
    print('2. 等待 5 秒倒计时结束，确认机器狗接口已开放。')
    print(f'运行模式由模拟器界面决定，请确认当前是问题{problem}演练。\n')
    settings = {}
    try:
        settings = json.loads(settings_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        pass
    default_id = settings.get('robot_id', '')
    prompt = f'参赛队号 [回车使用 {default_id}]：' if default_id else '请输入当前登录参赛队号：'
    robot_id = input(prompt).strip() or default_id
    if not robot_id:
        print('未输入队号，已取消。')
        return 1
    case_code = input('测试案例编码 [可留空，直接回车]：').strip()
    ready = input('接口就绪后按回车开始；输入 q 取消：').strip()
    if ready.lower() == 'q':
        print('已取消，未发送动作。')
        return 0
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps({'robot_id': robot_id}, indent=2), encoding='utf-8')
    run_dir = problem_root / 'official_runs' / datetime.now().strftime('practice_%Y%m%d_%H%M%S_%f')
    command = [str(PYTHON), '-X', 'utf8', str(entry), '--base-url', 'http://127.0.0.1:2026',
               '--robot-id', robot_id, '--mode', 'practice', '--run-dir', str(run_dir)]
    if case_code and problem == 3:
        command += ['--case-code', case_code]
    print(f'\n本局日志：{run_dir}\n正在运行，请保持模拟器联网……\n', flush=True)
    result = subprocess.run(command, cwd=ROOT)
    if case_code and problem == 4 and (run_dir / 'run.json').is_file():
        metadata_path = run_dir / 'run.json'
        metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
        metadata['official_case_code'] = case_code
        metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    if result.returncode:
        print('\n运行失败。请保留上面的报错；检查模拟器是否登录、已启动演练并开放接口，以及队号是否一致。')
        print(f'本局日志目录：{run_dir}')
        return result.returncode
    summary_path = run_dir / 'summary.json'
    if not summary_path.is_file():
        print(f'未生成结果摘要，请检查日志：{run_dir}')
        return 1
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    print('\n========== 本局结果 ==========')
    print('完成状态：' + ('正常完成' if summary.get('complete') else '未完成'))
    print(f"清除数量：{summary['cleared_count']} 个")
    average = summary.get('average_time_s')
    print('平均虚拟耗时：' + (f'{average:.2f} 秒/个' if average is not None else '暂无'))
    print(f"程序实际耗时：{summary['program_time_s']:.2f} 秒")
    if not summary.get('complete'):
        print(f"停止原因：{summary.get('stop_reason')}")
    print('请对照官方结束页的目标总数，核对是否全部清除。')
    print(f'日志已保存：{run_dir}')
    return 0 if summary.get('complete') else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print('\n操作已中断；若模拟器仍在测试，请查看界面状态。')
        raise SystemExit(130)
