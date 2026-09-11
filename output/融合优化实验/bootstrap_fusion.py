from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
for name in ('持续优化','扫描点密度实验','交替点组实验'):
    sys.path.insert(0,str(PROJECT/'output'/name))
import bootstrap
