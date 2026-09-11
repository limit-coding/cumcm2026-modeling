"""Manual B3 policy comparison, separate from all historical experiments."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
B3 = ROOT / 'output/B题第三问'
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(B3 / 'code'))
sys.path.insert(0, str(B3 / 'simulator_v2'))
