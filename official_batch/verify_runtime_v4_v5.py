"""Offline trace-equivalence check between the package runner and HTTP adapter."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

from runtime_v4_v5_policy import prepare


def verify(spec, seed, count, layout, profile):
    runtime = Path(spec['runtime'])
    factory = prepare(spec)
    def no_actions(*args, **kwargs):
        raise AssertionError('Constructor sent an action')
    factory(no_actions, lambda row: None)
    assert 'local_engine' not in sys.modules, 'Official adapter imported local evaluator'
    assert 'jammer_sim.engine' not in sys.modules, 'Official adapter imported simulation engine'
    bad = dict(spec, implementation='base')
    try:
        prepare(bad)
    except ValueError:
        pass
    else:
        raise AssertionError('Adapter accepted a different algorithm')

    # Evaluator capabilities are introduced only here, outside the adapter.
    import local_engine as engine
    from jammer_sim.client import LocalTransport, Robot
    expected = engine.execute((spec['question'], 'adapter_check', count, seed,
                               layout, 'hashed', profile, spec['implementation'], False))
    scenario, directions = engine.case(spec['question'], count, seed, layout, 'hashed', profile)
    session = engine.Session(scenario) if spec['question'] == 3 else engine.DirectionalSession(scenario, directions)
    events = []
    robot = Robot(LocalTransport(session.dispatch), log=events.append)
    controller = factory(lambda path, fields: robot.action(path, **fields), lambda row: None)
    result = controller.run()
    requests = [dict(path=e['path'], position=e['request'].get('position'), channel=e['request'].get('channel'))
                for e in events if e.get('kind') == 'request']
    trace = hashlib.sha256(json.dumps(requests, sort_keys=True).encode()).hexdigest()
    module_spec = importlib.util.spec_from_file_location('frozen_analysis', runtime/'_official_analysis.py')
    analysis = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(analysis)
    public = analysis.summarize_events(events)
    assert expected['valid'] and result['complete']
    assert public['integrity_ok'] and public['clean_exit']
    assert result['cleared_count'] == count == public['cleared_count']
    assert trace == expected['action_trace_sha256'], 'Adapter changed actions'
    assert abs(result['virtual_time_s'] - expected['virtual_time_s']) < 1e-8
    assert abs(result['virtual_time_s'] - public['virtual_time_s']) < 1e-8
    return dict(key=spec['key'], seed=seed, count=count, layout=layout, profile=profile,
                passed=True, trace_sha256=trace, virtual_time_s=result['virtual_time_s'],
                source='local_adapter_equivalence_not_official')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec', type=Path)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--count', type=int, default=13)
    parser.add_argument('--layout', default='uniform')
    parser.add_argument('--profile', type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(verify(json.loads(args.spec.read_text(encoding='utf-8')), args.seed,
                            args.count, args.layout, args.profile), ensure_ascii=False))
