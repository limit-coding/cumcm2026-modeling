"""Run from any directory: python /path/to/simulator/run_demo.py [demo options]."""
from datetime import datetime
import os
from pathlib import Path
import sys

from jammer_sim.__main__ import main


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    arguments = sys.argv[1:]
    if not any(a == "--out" or a.startswith("--out=") for a in arguments):
        arguments += ["--out", "runs/demo_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f")]
    sys.argv = [sys.argv[0], "demo", *arguments]
    sys.exit(main())
