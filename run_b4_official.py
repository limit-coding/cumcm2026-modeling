"""One-session Windows official Q4 practice launcher with three fixed policies."""
import argparse
from dataclasses import asdict
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
B4 = ROOT / 'output/B题第四问'
LABELS = {'baseline': '原版 baseline（ring_baseline）',
          'benchmark': 'Benchmark 优化版（selected_b4）',
          'github': 'GitHub 更新版（q4_combo）'}


def create_policy(policy, transport, decisions=None):
    sys.path.insert(0, str(B4 / 'code'))
    from controller4 import Config, Controller
    if policy == 'baseline':
        # Exact ring_baseline definition in validate4.py.
        config = Config(search='ring', policy='baseline', share=False,
                        prune=False, opportunistic=False)
        return Controller(transport, config, decisions), 'ring_baseline'
    config = Config(**json.loads((B4 / 'results/selected_config.json').read_text(encoding='utf-8')))
    if policy == 'benchmark':
        return Controller(transport, config, decisions), 'selected_b4'
    if policy != 'github':
        raise ValueError(policy)
    sys.path.insert(0, str(ROOT / 'output/科研迁移稳定性实验'))
    from research_policy4 import Research4
    return Research4(transport, config, decisions, research_variant='q4_combo'), 'q4_combo'


def open_simulator():
    if os.name != 'nt':
        return
    running = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq jammers-simulator.exe', '/FO', 'CSV', '/NH'],
                             capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if b'jammers-simulator.exe' in running.stdout.lower():
        return
    candidates = [parent / 'simulator/jammers-simulator.exe' for parent in (ROOT, *ROOT.parents)]
    candidates.extend(ROOT / ('CUMCM2026Problems/B题/CUMCM2026B/' + folder + '/jammers-simulator.exe')
                      for folder in ('Jammers-simulator-full', 'Jammers-simulator'))
    for executable in candidates:
        if executable.is_file():
            subprocess.Popen([str(executable)], cwd=executable.parent)
            print('已打开官方模拟器，请登录并准备问题4演练。')
            return
    print('请手动打开官方模拟器并登录。')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', choices=LABELS, required=True)
    parser.add_argument('--check', action='store_true', help='Check without opening or contacting simulator')
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / 'output/B题第三问/simulator'))
    from jammer_sim.client import Robot, HttpTransport, JsonlWriter
    def no_actions(*unused):
        raise RuntimeError('Environment check must not send actions')
    checked, variant = create_policy(args.policy, no_actions)
    if args.check:
        print(f'检查通过：{LABELS[args.policy]}；Python：{sys.executable}')
        print(json.dumps(asdict(checked.config), ensure_ascii=False))
        print('未启动或连接模拟器。')
        return 0
    print(f'第四问官方演练 — {LABELS[args.policy]}\n', flush=True)
    open_simulator()
    print('在官方界面点击「开始问题4演练测试」，等待5秒倒计时结束。')
    print('每局只运行一个策略；比较下一策略前请重新开始一局演练。\n')
    settings_path = ROOT / 'tmp/b4_practice_settings.json'
    try:
        settings = json.loads(settings_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        settings = {}
    default_id = settings.get('robot_id', '')
    robot_id = input(f'参赛队号 [回车使用 {default_id}]：' if default_id else '参赛队号：').strip() or default_id
    if not robot_id:
        print('未输入队号，已取消。')
        return 1
    case_code = input('测试案例编码 [可留空]：').strip()
    if input('确认问题4演练接口已开放，按回车运行；输入 q 取消：').strip().lower() == 'q':
        return 0
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps({'robot_id': robot_id}, ensure_ascii=False, indent=2), encoding='utf-8')
    run_dir = B4 / 'official_runs' / variant / datetime.now().strftime('practice_%Y%m%d_%H%M%S_%f')
    run_dir.mkdir(parents=True, exist_ok=False)
    events = JsonlWriter(run_dir / 'events.jsonl')
    decisions = JsonlWriter(run_dir / 'decisions.jsonl')
    print(f'\n本局策略：{variant}\n日志：{run_dir}\n', flush=True)
    try:
        robot = Robot(HttpTransport('http://127.0.0.1:2026'), robot_id=robot_id, log=events)
        controller, variant = create_policy(args.policy, lambda path, fields: robot.action(path, **fields), decisions)
        source_file = Path(sys.modules[type(controller).__module__].__file__)
        revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        metadata = dict(operator_declared_mode='practice', policy=variant,
                        base_url='http://127.0.0.1:2026', official_case_code=case_code or None,
                        original_encrypted_log=None, config=asdict(controller.config),
                        git_commit=revision, controller_sha256=hashlib.sha256(source_file.read_bytes()).hexdigest(),
                        started_unix=time.time(), python=sys.executable)
        (run_dir / 'run.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
        result = controller.run()
        result.update(policy=variant, operator_declared_mode='practice',
                      source='http_observations_pending_external_verification')
        (run_dir / 'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    finally:
        events.close()
        decisions.close()
    print('\n========== 本局结果 ==========')
    print(f"策略：{variant}\n清除数量：{result['cleared_count']} 个")
    print(f"平均虚拟耗时：{result['average_time_s']:.2f} 秒/个")
    print(f"程序实际耗时：{result['program_time_s']:.2f} 秒")
    print('完成状态：' + ('正常完成' if result.get('complete') else '未完成'))
    if not result.get('complete'):
        print(f"停止原因：{result.get('stop_reason')}")
    print('请对照官方结束页目标总数核对清除率。')
    print(f'日志：{run_dir}')
    return 0 if result.get('complete') else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print('\n操作已中断，请查看模拟器当前状态。')
        raise SystemExit(130)
    except Exception as exc:
        print(f'运行失败：{exc}\n请检查环境、队号和问题4演练接口状态。', file=sys.stderr)
        raise SystemExit(1)
