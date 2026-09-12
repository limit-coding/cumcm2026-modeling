from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
sys.path.insert(0,str(PROJECT/'output/第四问结构优化实验'))
import bootstrap_redesign
sys.path.insert(0,str(PROJECT/'output/01_41机制迁移实验'))
