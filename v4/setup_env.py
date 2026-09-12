from pathlib import Path
import argparse,subprocess,sys,venv
ROOT=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--run',action='store_true');a,rest=ap.parse_known_args()
    if rest and not a.run:ap.error('Run parameters require --run')
    if sys.version_info<(3,11):raise SystemExit('Install Python 3.11 or newer; recommended 3.12.')
    python=ROOT/'.venv'/('Scripts/python.exe' if sys.platform=='win32' else 'bin/python')
    if not python.exists():venv.EnvBuilder(with_pip=True).create(ROOT/'.venv')
    ready=subprocess.run([str(python),'-c','import numpy,scipy,shapely'],capture_output=True).returncode==0
    if not ready:subprocess.run([str(python),'-m','pip','install','-r',str(ROOT/'requirements.txt')],check=True)
    command=[str(python),'-X','utf8',str(ROOT/'run.py')]
    subprocess.run(command+['--check'],cwd=ROOT,check=True)
    if a.run:return subprocess.run(command+rest,cwd=ROOT).returncode
    return 0

if __name__=='__main__':raise SystemExit(main())
