"""Launch a frozen validation candidate in an isolated subprocess."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
POLICIES = {
    'bounded': (3, '第三问 bounded 对照'),
    'learned': (3, '第三问 固定参数学习版'),
    'value': (3, '第三问 价值树（第二批实验候选）'),
    'combo35': (4, '第四问 Combo+ 对照'),
    'rl4': (4, '第四问 局部 RL'),
    'rl6': (4, '第四问 扩展 RL（优先验证）'),
}
CHECK = "import sys,numpy,scipy,shapely; assert sys.version_info >= (3,12); assert (numpy.__version__,scipy.__version__,shapely.__version__)==('2.4.4','1.17.1','2.1.2')"


def verify_files():
    files = json.loads((ROOT / 'MANIFEST.json').read_text(encoding='utf-8'))['files']
    for name, digest in files.items():
        path = ROOT / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError('文件缺失或已改变，请重新完整下载：' + name)


def compatible(python):
    if not python.is_file():
        return False
    try:
        return subprocess.run([str(python), '-c', CHECK], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def prepare_python():
    suffix = 'Scripts/python.exe' if os.name == 'nt' else 'bin/python'
    env = ROOT / '.venv'
    candidates = [env / suffix, Path(sys.executable), ROOT.parent / '.venv' / suffix,
                  ROOT / 'learned_policy_runner/.venv' / suffix]
    for python in candidates:
        if compatible(python):
            return python
    if sys.version_info < (3, 12):
        raise RuntimeError('请安装 Python 3.12（64位），安装时勾选 Add Python to PATH。')
    python = env / suffix
    if not python.exists():
        subprocess.run([sys.executable, '-m', 'venv', str(env)], check=True)
    print('首次准备环境，正在安装依赖，需要联网。', flush=True)
    subprocess.run([str(python), '-m', 'pip', 'install', '-r', str(ROOT / 'requirements.txt')], check=True)
    if not compatible(python):
        raise RuntimeError('依赖检查未通过，请保留窗口中的错误信息。')
    return python


def command(python, policy, args):
    prefix = [str(python), '-B', '-X', 'utf8']
    if policy == 'value':
        base = ROOT / 'q3_value_runner'
        result = prefix + [str(base / 'run_decision_model.py'), '--release',
                           str(base / 'decision_learning/release/proposed.json')]
    else:
        result = prefix + [str(ROOT / 'learned_policy_runner/run.py'), '--policy', policy]
    if args.check or args.check_all:
        return result + ['--check']
    result += ['--backend', 'local' if args.local else 'official']
    if args.local:
        result += ['--seed', str(42 if args.seed is None else args.seed),
                   '--count', str(13 if args.count is None else args.count)]
    else:
        result += ['--robot-id', args.robot_id, '--url', args.url]
    return result


def main():
    parser = argparse.ArgumentParser(description='Windows 第三/四问策略验证包；默认连接已开始的官方演练。')
    parser.add_argument('--policy', choices=POLICIES)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--check-all', action='store_true')
    parser.add_argument('--local', action='store_true', help='本地合成试跑，不连接官方模拟器')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--count', type=int, choices=range(10, 17))
    parser.add_argument('--robot-id')
    parser.add_argument('--url', default='http://127.0.0.1:2026')
    args = parser.parse_args()
    if not args.local and (args.seed is not None or args.count is not None):
        parser.error('--seed 和 --count 只能与 --local 一起使用。')
    verify_files()
    if not args.policy and not args.check_all:
        keys = list(POLICIES)
        print('\n请选择策略：')
        for i, key in enumerate(keys, 1):
            print(f'  {i}. {POLICIES[key][1]}')
        print('  0. 检查全部策略（不连接模拟器）')
        choice = input('输入编号后回车：').strip()
        if choice == '0':
            args.check_all = True
        elif choice in [str(i) for i in range(1, len(keys) + 1)]:
            args.policy = keys[int(choice) - 1]
        else:
            raise ValueError('编号无效，请重新启动。')
    python = prepare_python()
    print('使用 Python：' + str(python), flush=True)
    if not (args.check or args.check_all or args.local):
        question, label = POLICIES[args.policy]
        print(f'\n当前策略：{label}\n请先在官方模拟器手动开始【问题{question}演练】，等接口就绪。', flush=True)
        if not args.robot_id:
            args.robot_id = input('输入已登录的队号：').strip()
        if not args.robot_id:
            raise ValueError('队号不能为空。')
        input(f'确认问题{question}演练已就绪，按回车运行；Ctrl+C取消：')
    for policy in (list(POLICIES) if args.check_all else [args.policy]):
        print('\n正在' + ('检查：' if args.check or args.check_all else '运行：') + POLICIES[policy][1], flush=True)
        code = subprocess.run(command(python, policy, args), cwd=ROOT).returncode
        if code:
            return code
    if args.check_all:
        print('\n六项检查全部通过。现在可以开始官方演练。', flush=True)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('\n已中断。请检查模拟器当前状态。', file=sys.stderr)
        raise SystemExit(130)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print('启动失败：' + str(exc), file=sys.stderr)
        raise SystemExit(1)
