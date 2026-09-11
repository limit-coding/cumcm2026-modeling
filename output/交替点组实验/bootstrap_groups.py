from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
sys.path.insert(0,str(PROJECT/'output/扫描点密度实验'))
sys.path.insert(0,str(PROJECT/'output/持续优化'))
import bootstrap
