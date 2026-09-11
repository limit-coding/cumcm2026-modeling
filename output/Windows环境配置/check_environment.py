"""Check local dependencies without starting or entering a simulator test."""
import sys
from pathlib import Path

import numpy as np
import requests
import scipy
from scipy.spatial.distance import pdist


def main():
    root = Path(__file__).resolve().parent
    print("Python:", sys.version.split()[0])
    print("Executable:", sys.executable)
    print("NumPy:", np.__version__)
    print("SciPy:", scipy.__version__)
    print("Requests:", requests.__version__)
    distance = float(pdist(np.array([[0.0, 0.0], [3.0, 4.0]]))[0])
    if distance != 5.0:
        raise RuntimeError("Numerical dependency check failed")
    exe = root / "simulator" / "jammers-simulator.exe"
    if not exe.is_file():
        raise FileNotFoundError(exe)
    print("Simulator:", exe)
    print("PASS: dependencies and simulator file are ready.")
    print("API: http://127.0.0.1:2026 (available only during a test)")
    print("No simulator test has been started or entered by this check.")


if __name__ == "__main__":
    main()
