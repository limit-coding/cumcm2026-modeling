"""Independent B3 experiments. Never write into imported baseline modules."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
B3 = ROOT / 'output/B题第三问'
sys.path.insert(0, str(B3 / 'code'))
sys.path.insert(0, str(B3 / 'simulator_v2'))
