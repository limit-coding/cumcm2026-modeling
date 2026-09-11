from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
for name in ('融合优化实验', '双Policy动态点数实验'):
    sys.path.insert(0, str(PROJECT / 'output' / name))
import bootstrap_fusion
