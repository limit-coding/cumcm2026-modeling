"""Independent baseline identity in the original checked local evaluator."""
from analyze_q4_transfer import ex,HERE,OUT,BASE,load
from research_policy4 import Research4
import json

def main():
    rows,_=load('smoke');cases=[]
    for r in rows:
        if r['variant']!=BASE:continue
        ex.old.Research4=Research4
        b=ex.old.execute((4,'identity',r['n'],r['seed'],r['layout'],r['error'],r['profile'],'q4_combo',False))
        assert b['valid'] and r['valid']
        for field in ('scenario_sha256','action_trace_sha256','virtual_time_s','cleared_count'):
            assert b[field]==r[field],(r['seed'],field)
        cases.append(dict(n=r['n'],seed=r['seed'],action_trace_sha256=b['action_trace_sha256']))
    assert len(cases)==7
    (OUT/'identity.json').write_text(json.dumps(dict(valid=True,additional_runs=7,cases=cases),indent=2),encoding='utf-8')
    print('BASELINE IDENTITY: 7/7 exact action traces and virtual times')

if __name__=='__main__':main()
