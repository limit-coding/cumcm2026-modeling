"""Adapt frozen upstream constructors without changing their models or defaults."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace


def prepare(spec):
    runtime = Path(spec['runtime'])
    policy = spec['implementation']
    if policy == 'value':
        base = runtime/'q3_value_runner'
        sys.path[:0] = [str(base), str(base/'output/B题第三问/simulator')]
        filename = base/'run_decision_model.py'
    elif policy in ('learned', 'rl4', 'rl6'):
        base = runtime/'learned_policy_runner'
        sys.path[:0] = [str(base), str(base/'vendor')]
        filename = base/'run.py'
    else:
        raise ValueError('Unknown validation policy: '+policy)
    module_spec = importlib.util.spec_from_file_location('frozen_validation_runner', filename)
    runner = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(runner)
    if policy == 'value':
        release, model = runner.load_release(base/'decision_learning/release/proposed.json')
        if release['family'] != 'value':
            raise RuntimeError('Expected proposed value tree, not bounded best.json')
        return lambda send, log: runner.controller(send, log, 'best', release, model)
    runner.verify_sources()
    return lambda send, log: runner.controller(
        SimpleNamespace(action=lambda path, **fields: send(path, fields)), policy, log)
