"""Only used by scheduler failure-injection tests."""
import os
from pathlib import Path
import time


def crash(robot, log):
    os._exit(7)


def stall(robot, log):
    time.sleep(60)


def fail(robot, log):
    raise RuntimeError("intentional policy failure")


def crash_once(robot, log, marker):
    from jammer_sim.baseline import run
    p = Path(marker)
    if not p.exists():
        p.write_text("first worker crashed", encoding="utf-8")
        os._exit(7)
    return run(robot, log)
