"""Serial, counterbalanced program-wall-time replay after parallel jobs finish."""
import bootstrap_fusion
from bootstrap_fusion import HERE
import json
import numpy as np
from evaluate_fusion import execute,valid
from compare import LAYOUTS,ERRORS

def main():
    out=HERE/'results';sel=json.loads((out/'selection.json').read_text())['primary_candidate'];variants=['strong7','tri_pool',sel]
    formal=json.loads((out/'test.json').read_text());hashes={(r['seed'],r['variant']):r['action_trace_sha256'] for r in formal}
    # Warm imports and pure geometry caches before timed comparisons.
    for v in variants:assert valid(execute((100899,'uniform','zero',v,None,None)))
    rows=[]
    for i in range(20):
        for repeat in range(2):
            order=variants[i%3:]+variants[:i%3]
            if repeat:order=order[::-1]
            for v in order:
                r=execute((102000+i,LAYOUTS[i%4],ERRORS[(i//4)%5],v,None,None))
                assert valid(r) and r['action_trace_sha256']==hashes[(102000+i,v)]
                rows.append(dict(seed=r['seed'],variant=v,repeat=repeat,program_time_s=r['program_time_s'],action_trace_matches=True))
        if (i+1)%5==0:print('serial timing',i+1,'/20',flush=True)
    summary={v:dict(mean_s=float(np.mean([r['program_time_s'] for r in rows if r['variant']==v])),p95_s=float(np.quantile([r['program_time_s'] for r in rows if r['variant']==v],.95))) for v in variants}
    (out/'serial_timing.json').write_text(json.dumps(dict(rows=rows,summary=summary),indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
