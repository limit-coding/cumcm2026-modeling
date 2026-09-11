from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
OUT=PROJECT/'output'
for p in (HERE/'runtime',OUT/'B题第一问/code',OUT/'B题第三问/code',OUT/'B题第四问/code',OUT/'B题第三问/simulator'):
    sys.path.insert(0,str(p))
