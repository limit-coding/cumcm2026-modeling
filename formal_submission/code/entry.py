"""Run one of the two submitted frozen policies. No action without an explicit mode."""
import argparse
from pathlib import Path
import subprocess
import sys

def main():
    parser = argparse.ArgumentParser(description='第三问 learned / 第四问 rl6 冻结策略')
    parser.add_argument('--question', type=int, choices=(3, 4), required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true', help='仅检查源码和构造，不连接模拟器')
    mode.add_argument('--local', action='store_true', help='自建合成场景验证，非正式案例重放')
    mode.add_argument('--official', action='store_true', help='连接已经手动启动的官方会话')
    parser.add_argument('--robot-id', help='当前登录队号，通过参数传入')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--count', type=int, choices=range(10, 17))
    args = parser.parse_args()
    if (args.seed is not None or args.count is not None) and not args.local:
        parser.error('--seed / --count 只能用于本地合成场景')
    if args.official and not args.robot_id:
        parser.error('官方接口需要 --robot-id；不要把队号写入源码')
    policy = 'learned' if args.question == 3 else 'rl6'
    command = [sys.executable, '-B', '-X', 'utf8', str(Path(__file__).parent/'frozen/run.py'), '--policy', policy]
    if args.check:
        command.append('--check')
    elif args.local:
        command += ['--backend', 'local', '--seed', str(args.seed if args.seed is not None else 42),
                    '--count', str(args.count if args.count is not None else 13)]
    else:
        print(f'确认当前已手动启动问题{args.question}，接口已就绪，且本案例未运行过本策略。')
        if input('输入 RUN 执行一次（其他输入取消）：').strip() != 'RUN':
            return 0
        command += ['--backend', 'official', '--robot-id', args.robot_id]
    return subprocess.run(command, cwd=Path(__file__).parent).returncode

if __name__ == '__main__':
    raise SystemExit(main())
