"""Run one frozen candidate against the official loopback API, in isolation."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback


def run_release(spec,check=False):
    import importlib
    mode = spec.get('test_mode', 'practice')
    if mode not in ('practice', 'formal'):
        raise ValueError('Unknown test mode')
    if mode == 'formal' and not spec.get('single_run'):
        raise ValueError('Formal mode requires the guarded single-run launcher')
    source = 'official_windows_' + mode
    runtime=Path(spec['runtime'])
    if spec.get('adapter') in ('windows_validation', 'runtime_v4_v5'):
        if spec['adapter'] == 'runtime_v4_v5':
            from runtime_v4_v5_policy import prepare
            analysis_path = runtime/'_official_analysis.py'
        else:
            from validation_policy import prepare
            analysis_path = runtime/'q3_value_runner/output/B题第三问/simulator/jammer_sim/analysis.py'
        create_controller = prepare(spec)
        actual = spec['implementation']
        # The learned runner vendors only the transport. Read metrics with the
        # kit's frozen standalone analyser without replacing its client package.
        module_spec = importlib.util.spec_from_file_location('frozen_event_analysis',
            analysis_path)
        analysis = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(analysis)
        summarize_events, read_jsonl = analysis.summarize_events, analysis.read_jsonl
    else:
        sys.path.insert(0,str(runtime/'output/B题第三问/simulator'))
        factory=importlib.import_module(spec['factory'])
        actual=factory.recommendation()
        create_controller = factory.create_controller
        from jammer_sim.analysis import summarize_events,read_jsonl
    from jammer_sim.client import Robot,HttpTransport,JsonlWriter
    if actual!=spec['implementation']:
        raise RuntimeError(f'Release factory selected {actual}, expected {spec["implementation"]}')
    if check:
        def no_actions(*args,**kwargs):raise AssertionError('Constructor sent actions')
        controller=create_controller(no_actions,lambda r:None)
        print(json.dumps(dict(key=spec['key'],actual=actual,config=asdict(controller.config)),ensure_ascii=False),flush=True)
        return 0
    out=Path(spec['out'])
    out.mkdir(parents=True,exist_ok=False)
    def save(name,value):
        (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    events,decisions=JsonlWriter(out/'events.jsonl'),JsonlWriter(out/'decisions.jsonl')
    started=time.monotonic()
    result,error={},None
    try:
        robot=Robot(HttpTransport('http://127.0.0.1:2026',timeout=5),robot_id=spec['team'],log=events)
        send = lambda path,fields:robot.action(path,**fields)
        if spec.get('single_run'):
            from single_support import guarded_send
            send = guarded_send(spec, robot)
        controller=create_controller(send,decisions)
        save('run.json',dict(policy=spec['key'],implementation=actual,config=asdict(controller.config),
             factory=spec.get('factory',spec.get('adapter')),version=spec['version'],official_case_code=spec['case'],source=source,
             operator_declared_mode=mode))
        result=controller.run()
    except Exception:
        error=traceback.format_exc()
        (out/'error.txt').write_text(error,encoding='utf-8')
    finally:
        events.close()
        decisions.close()
    public=summarize_events(read_jsonl(out/'events.jsonl'))
    complete=bool(result.get('complete') and public['integrity_ok'] and public['clean_exit'])
    save('summary.json',dict(policy=spec['key'],complete=complete,policy_result=result,error=error,
         cleared_count=public['cleared_count'],virtual_time_s=public['virtual_time_s'],
         average_time_s=public['virtual_time_s']/public['cleared_count'] if public['cleared_count'] else None,
         program_time_s=time.monotonic()-started,public_metrics=public,source=source))
    return 0 if complete else 1


def run(spec, check=False):
    runtime = Path(spec['runtime'])
    sys.path.insert(0, str(runtime))
    if spec.get('factory') or spec.get('adapter'):
        return run_release(spec,check)
    key, implementation = spec['key'], spec['implementation']
    if key in ('q3_fusion', 'q3_fusion_new'):
        command = [sys.executable, '-B', '-X', 'utf8', str(runtime / implementation)]
        if check:
            command += ['--check']
        else:
            command += ['--backend', 'official', '--robot-id', spec['team'], '--case-code', spec['case'],
                        '--output-dir', spec['out'], '--no-open']
        return subprocess.run(command, input='\n', encoding='utf-8', cwd=runtime).returncode
    if key in ('q3_01', 'q3_41'):
        from b3_policy_lab.catalog import get, build
        from b3_policy_lab.run import execute
        from jammer_sim.client import Robot, HttpTransport
        if check:
            build(get(implementation), Robot(HttpTransport('http://127.0.0.1:1')), lambda r: None)
            return 0
        summary = execute(get(implementation), Path(spec['out']), base_url='http://127.0.0.1:2026',
                          robot_id=spec['team'], case_code=spec['case'])
        return 0 if summary['complete'] else 1
    # This is exactly the four-candidate bundle's class/config selection.
    # The local simulator is not instantiated; only HttpTransport is used.
    from b4_policy_benchmark.backend import Config, Locked, VARIANTS, recipes, Robot, HttpTransport
    from jammer_sim.client import JsonlWriter
    from jammer_sim.analysis import summarize_events, read_jsonl
    parent, kwargs = Locked, {}
    if implementation == 'ab':
        parent = VARIANTS['AB']
    elif implementation == 'github':
        sys.path.insert(0, str(runtime / 'output/科研迁移稳定性实验'))
        from research_policy4 import Research4
        parent, kwargs = Research4, {'research_variant': 'q4_combo'}
    elif implementation == 'github_plus':
        from q4_combo_refinement.policy import ComboCandidate
        parent, kwargs = ComboCandidate, {'refinement': 'fraction35'}
    elif implementation != 'baseline':
        raise ValueError(implementation)
    config = Config(**recipes()[0]['config'])
    if check:
        def no_actions(*args, **kwargs):
            raise AssertionError('Construction sent an action')
        controller = parent(no_actions, config, lambda r: None, **kwargs)
        print(json.dumps({'key': key, 'class': type(controller).__name__, 'config': asdict(controller.config),
                          'kwargs': kwargs}, ensure_ascii=False))
        return 0
    out = Path(spec['out'])
    out.mkdir(parents=True, exist_ok=False)
    def save(name, value):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    events, decisions = JsonlWriter(out/'events.jsonl'), JsonlWriter(out/'decisions.jsonl')
    started = time.monotonic()
    result, error = {}, None
    try:
        robot = Robot(HttpTransport('http://127.0.0.1:2026', timeout=5), robot_id=spec['team'], log=events)
        controller = parent(lambda path, fields: robot.action(path, **fields), config, decisions, **kwargs)
        save('run.json', dict(policy=key, implementation=implementation, config=asdict(controller.config),
                             kwargs=kwargs, source='official_windows_practice', official_case_code=spec['case'],
                             operator_declared_mode='practice', version=spec['version']))
        result = controller.run()
    except Exception:
        error = traceback.format_exc()
        (out/'error.txt').write_text(error, encoding='utf-8')
    finally:
        events.close()
        decisions.close()
    public = summarize_events(read_jsonl(out/'events.jsonl'))
    complete = bool(result.get('complete') and public['integrity_ok'] and public['clean_exit'])
    save('summary.json', dict(policy=key, complete=complete, policy_result=result, error=error,
         cleared_count=public['cleared_count'], virtual_time_s=public['virtual_time_s'],
         average_time_s=public['virtual_time_s']/public['cleared_count'] if public['cleared_count'] else None,
         program_time_s=time.monotonic()-started, public_metrics=public, source='official_windows_practice'))
    return 0 if complete else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('spec', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raise SystemExit(run(json.loads(args.spec.read_text(encoding='utf-8')), args.check))
