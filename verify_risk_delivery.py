"""Re-run the worst new case and check retained evidence without changing policy."""
from pathlib import Path
import json,sys,importlib.util,hashlib
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/风险约束探针实验'
sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('risk_experiment',HERE/'experiment.py')
ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)

def main():
    out=HERE/'results';sel=json.loads((out/'selected.json').read_text())
    assert ex.hashes()==sel['hashes']
    data=[json.loads(s) for s in (out/'test.jsonl').read_text(encoding='utf-8').splitlines()]
    base={r['seed']:r for r in data if r['variant']=='q4_combo'}
    worst=max((r for r in data if r['variant']==sel['selected']),key=lambda r:r['virtual_time_s']/base[r['seed']]['virtual_time_s'])
    replays=[]
    for variant in ['q4_combo','s4_probe_share',sel['selected']]:
        ref=next(r for r in data if r['seed']==worst['seed'] and r['variant']==variant)
        r=ex.execute((4,'worst_replay',ref['n'],ref['seed'],ref['layout'],ref['error'],ref['profile'],variant,True))
        assert r['valid'] and r['scenario_sha256']==ref['scenario_sha256'] and r['action_trace_sha256']==ref['action_trace_sha256'] and r['virtual_time_s']==ref['virtual_time_s']
        replays.append({k:r[k] for k in ['seed','variant','valid','virtual_time_s','move_m','scan_count','action_trace_sha256']})
    stage_counts={}
    for stage in ['smoke','dev','test','stress','cpu','regression']:
        rr=[json.loads(s) for s in (out/f'{stage}.jsonl').read_text(encoding='utf-8').splitlines()]
        des=json.loads((out/f'{stage}_design.json').read_text())
        assert len(rr)==len(des['jobs']) and all(r['valid'] for r in rr)
        stage_counts[stage]=len(rr)
    release=json.loads((out/'decision.json').read_text())
    assert not release['adopt'] and release['recommended']=='q4_combo'
    report=dict(valid=True,stage_counts=stage_counts,predefined_runs_excluding_old_regression=sum(v for k,v in stage_counts.items() if k!='regression'),
        old_regression_runs=stage_counts['regression'],new_worst_replays=replays,policy_hashes_unchanged=True,
        evidence_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob('*.jsonl')},
        recommendation='q4_combo',release_hold='Known old-case degradation remains; average gain retained as research evidence')
    (out/'delivery.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
