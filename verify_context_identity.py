"""Check two wrapped controls against their original implementations."""
from analyze_context import ex,HERE,OUT,load
from probe_policy import Probe4
import json

def main():
    rows,_=load('smoke');ex.old.Research4=Probe4;checks=[]
    for r in rows:
        if r['variant'] not in ('base','prior'):continue
        strategy='base' if r['variant']=='base' else 'joint_travel'
        saved=OUT/f'q4_identity/{r["seed"]}_{strategy}/summary.json'
        b=json.loads(saved.read_text(encoding='utf-8')) if saved.exists() else ex.old.execute((4,'identity',r['n'],r['seed'],r['layout'],r['error'],r['profile'],strategy,True))
        fields=('action_trace_sha256','virtual_time_s','scenario_sha256','cleared_count','valid')
        assert r['valid'] and all(b[k]==r[k] for k in fields)
        checks.append(dict(n=r['n'],seed=r['seed'],variant=r['variant'],original=strategy,fields=list(fields),valid=True))
    assert len(checks)==14
    (OUT/'identity.json').write_text(json.dumps(dict(valid=True,additional_runs=14,cases=checks),indent=2),encoding='utf-8')
    print('Control identities:',len(checks),'/14')

if __name__=='__main__':main()
