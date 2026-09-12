"""Prepare an isolated environment, then run the portable CLI."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
CHECK = "import sys, numpy, scipy, shapely; assert sys.version_info >= (3, 12); assert (numpy.__version__, scipy.__version__, shapely.__version__) == ('2.4.4', '1.17.1', '2.1.2')"


def compatible(python):
    if not python.exists():
        return False
    try:
        return subprocess.run([str(python),'-c',CHECK], capture_output=True).returncode == 0
    except OSError:
        return False

def main():
    suffix = 'Scripts/python.exe' if sys.platform=='win32' else 'bin/python'
    env = ROOT / '.venv'
    candidates = [ROOT.parent/'.venv'/suffix, Path(sys.executable), env/suffix]
    python = next((p for p in candidates if compatible(p)), None)
    if python is None:
        if sys.version_info < (3,12):
            print('未找到兼容环境，需要安装 Python 3.12 或更新版本后重新启动。')
            return 1
        python = env / suffix
        if not python.exists():
            subprocess.run([sys.executable,'-m','venv',str(env)], check=True)
        print('没有兼容的现成环境，正在安装到本目录 .venv，需要联网。', flush=True)
        subprocess.run([str(python),'-m','pip','install','-r',str(ROOT/'requirements.txt')], check=True)
        if not compatible(python):
            raise RuntimeError('安装后依赖检查未通过。')
    print('使用 Python：' + str(python), flush=True)
    return subprocess.run([str(python),'-B','-X','utf8',str(ROOT/'run.py'),*sys.argv[1:]], cwd=ROOT).returncode

if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f'启动失败：{exc}', file=sys.stderr)
        raise SystemExit(1)
