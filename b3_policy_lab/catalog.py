"""Frozen recipes; loading the catalog never runs a tuning script."""
import json
from . import HERE


def entries():
    return json.loads((HERE / 'catalog.json').read_text(encoding='utf-8'))


def get(name):
    for entry in entries():
        if entry['id'] == name:
            return entry
    raise ValueError('未知 Policy: ' + name)


def build(entry, robot, log):
    if entry['kind'] == 'github':
        from .github_strategies import build as build_github
        return build_github(entry, robot, log)
    if entry['kind'] == 'grid':
        from jammer_sim.baseline import run

        class GridPolicy:
            def run(self):
                robot.enter()
                result = run(robot, log, reverse=entry['reverse'])
                robot.exit()
                return dict(complete=True, stop_reason=result['reason'])
        return GridPolicy()
    from controller import Controller, Config
    io = lambda path, fields: robot.action(path, **fields)
    if entry['kind'] == 'controller':
        return Controller(io, Config(**entry['config']), log)
    if entry['kind'] == 'active':
        from .active_snapshot import PolicyB, Options
        return PolicyB(io, Config(**entry['config']), log, Options(**entry['options']))
    from policy_experiments.policies import build_policy
    return build_policy(entry['id'], io, entry['config'], log)
