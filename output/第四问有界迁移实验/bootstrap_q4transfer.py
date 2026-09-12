from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
sys.path.insert(0,str(PROJECT/'output/科研迁移稳定性实验'))
import bootstrap_research
sys.path.insert(0,str(PROJECT/'output/01_41机制迁移实验'))
