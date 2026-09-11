import bootstrap_active
from bootstrap_active import HERE
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from experiment import execute

def main():
    out=HERE/'results';figs=HERE/'figures';figs.mkdir(exist_ok=True)
    rows=json.loads((out/'q4_test.json').read_text())
    baseline={r['seed']:r for r in rows if r['variant']=='q4_combo'}
    selected=json.loads((out/'q4_selected.json').read_text())['selected']
    worst=max([r for r in rows if r['variant']==selected],key=lambda r:r['virtual_time_s']/baseline[r['seed']]['virtual_time_s'])
    result=[];fig,axes=plt.subplots(1,3,figsize=(15,5),constrained_layout=True)
    for ax,variant in zip(axes,['q4_original','q4_combo',selected]):
        ref=next(r for r in rows if r['seed']==worst['seed'] and r['variant']==variant)
        r=execute((4,'audit',ref['n'],ref['seed'],ref['layout'],ref['error'],ref['profile'],variant,True))
        assert r['valid'] and r['action_trace_sha256']==ref['action_trace_sha256'] and r['virtual_time_s']==ref['virtual_time_s']
        folder=out/f'q4_audit/{ref["seed"]}_{variant}'
        events=[json.loads(s) for s in (folder/'events.jsonl').read_text().splitlines()]
        scenario=json.loads((folder/'scenario.json').read_text())
        path=np.array([[0.,0.]]+[[e['request']['position']['x'],e['request']['position']['y']] for e in events if e.get('kind')=='request' and 'position' in e['request']])
        xy=np.array([[t['x'],t['y']] for t in scenario['scenario']['targets']])
        ax.plot(path[:,0],path[:,1],lw=.8,alpha=.65);ax.scatter(xy[:,0],xy[:,1],marker='x',color='red')
        a=np.linspace(0,2*np.pi,200);ax.plot(1800*np.cos(a),1800*np.sin(a),'k--',lw=.6)
        ax.set_aspect('equal');ax.set(xlabel='x (m)',ylabel='y (m)',title=f"{variant}\n{r['virtual_time_s']:.1f}s; {r['scan_count']} scans")
        req={e['request']['request_id']:e['request'] for e in events if e.get('kind')=='request'};seen={}
        for e in events:
            if e.get('kind')=='response' and e.get('path')=='/measure' and e['response']['measure_result']!='no_signal':
                seen.setdefault(req[e['request_id']]['channel'],e['response']['virtual_time_s'])
        result.append(dict(variant=variant,seed=ref['seed'],valid=r['valid'],trace_match=True,total_s=r['virtual_time_s'],
            scan_count=r['scan_count'],move_m=r['move_m'],measure_count=r['measure_count'],
            last_discovered=max(seen,key=seen.get),last_discovered_s=max(seen.values())))
    fig.suptitle(f"Worst candidate regression, seed {worst['seed']}; no parameter changes")
    fig.savefig(figs/'q4_worst.png',dpi=160);plt.close(fig)
    # Known old regression is NOT part of the new confirmation statistics.
    legacy=[]
    for variant in ['q4_original','q4_combo',selected]:
        r=execute((4,'legacy_regression',16,426013,'clustered','hashed',0,variant,True))
        legacy.append({k:r[k] for k in ['variant','seed','valid','virtual_time_s','scan_count','move_m']})
    (out/'case_audit.json').write_text(json.dumps(dict(new_worst=result,legacy_regression=legacy),indent=2),encoding='utf-8')
    print(json.dumps(dict(new_worst=result,legacy_regression=legacy),indent=2))

if __name__=='__main__':main()
