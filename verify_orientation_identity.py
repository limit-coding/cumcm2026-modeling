"""Replay original exact against this round's base wrapper, same seven scenes."""
from analyze_orientation import ex,HERE,OUT,load
from q4_redesign import Redesign4
import json

def main():
    rows,_=load('smoke');ex.old.Research4=Redesign4;checks=[]
    for r in rows:
        if r['variant']!='base':continue
        saved=OUT/f'q4_identity/{r["seed"]}_exact/summary.json'
        b=json.loads(saved.read_text(encoding='utf-8')) if saved.exists() else ex.old.execute((4,'identity',r['n'],r['seed'],r['layout'],r['error'],r['profile'],'exact',True))
        fields=('action_trace_sha256','virtual_time_s','scenario_sha256','cleared_count','valid')
        assert r['valid'] and all(b[k]==r[k] for k in fields)
        checks.append(dict(n=r['n'],seed=r['seed'],fields=list(fields),valid=True))
    assert len(checks)==7
    (OUT/'identity.json').write_text(json.dumps(dict(valid=True,additional_runs=7,cases=checks),indent=2),encoding='utf-8')
    print('Baseline identity:',len(checks),'/7')

if __name__=='__main__':main()
