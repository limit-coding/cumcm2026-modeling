"""Only public transport, logging and frozen numeric parameters enter a controller.

No scenario, evaluator, seed or true source count is imported by this module.
This is an interface separation for trusted code, not a hostile-code sandbox.
"""
from dataclasses import replace
import math

from .common import PACKAGE, ROOT, read

SPACE = read(PACKAGE / "search_space.json")
NAMES = tuple(SPACE["parameters"])
DEFAULTS = {name: field["default"] for name, field in SPACE["parameters"].items()}


def parameters(values=None):
    values = DEFAULTS if values is None else values
    if set(values) != set(NAMES):
        raise ValueError("Exactly the three declared learning parameters are required")
    result = {}
    for name in NAMES:
        value = values[name]
        spec = SPACE["parameters"][name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number")
        if not spec["low"] <= value <= spec["high"]:
            raise ValueError(f"{name} is outside its frozen search range")
        result[name] = float(value)
    return result


def policy_class():
    from released_transfer_model import Hybrid

    class LearningBounded(Hybrid):
        def __init__(self, transport, config, decision_log=None, *, learning_parameters=None):
            values = parameters(learning_parameters)
            super().__init__(transport, config, decision_log, research_variant="bounded")
            self.sense.options = replace(self.sense.options, **values)
            self.learning_parameters = values

        def run(self):
            result = super().run()
            result["learning_parameters"] = dict(self.learning_parameters)
            return result

    return LearningBounded


def config():
    from released_transfer_model import Config
    return Config(**read(ROOT / "output/B题第三问/results/selected_config.json"))


def check_baseline():
    from released_transfer_model import recommendation
    if recommendation() != "bounded":
        raise RuntimeError("This study requires the audited bounded baseline")


def create_controller(transport, decision_log=None, *, learning_parameters=None):
    check_baseline()
    return policy_class()(transport, config(), decision_log, learning_parameters=learning_parameters)
