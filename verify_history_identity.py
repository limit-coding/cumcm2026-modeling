"""Compare the history wrapper's baseline against the original bounded controller."""
from analyze_history_prediction import ROOT,HERE,OUT,load
import importlib.util,json

def main():
    rows,_=load('smoke')
    spec=importlib.util.spec_from_file_location('original_transfer_identity',ROOT/'output/01_41机制迁移实验/experiment.py')
    original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
    original.old.HERE=HERE
    checks=[]
    for ref in sorted((r for r in rows if r['variant']=='baseline'),key=lambda r:r['seed']):
        saved=OUT/f'q3_identity/{ref["seed"]}_bounded/summary.json'
        r=json.loads(saved.read_text(encoding='utf-8')) if saved.exists() else original.execute((3,'identity',ref['n'],ref['seed'],ref['layout'],ref['error'],ref['profile'],'bounded',True))
        fields=('action_trace_sha256','scenario_sha256','virtual_time_s','cleared_count','valid')
        assert r['valid'] and all(r[k]==ref[k] for k in fields)
        checks.append(dict(seed=ref['seed'],n=ref['n'],fields=list(fields),valid=True,action_trace_sha256=r['action_trace_sha256']))
    assert len(checks)==7
    (OUT/'identity.json').write_text(json.dumps(dict(valid=True,additional_runs=7,checks=checks),indent=2),encoding='utf-8')
    print('Original bounded identity: 7/7')

if __name__=='__main__':main()
