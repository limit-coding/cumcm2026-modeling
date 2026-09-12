import bootstrap_research
from bootstrap_research import HERE
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run_stability import execute,valid

def main():
    out=HERE/'results'
    decision=json.loads((out/'final_decision.json').read_text(encoding='utf-8'))['4']
    seed=decision['paired'][0]['worst_seed']
    rows=json.loads((out/'q4_test.json').read_text(encoding='utf-8'))
    refs=[r for r in rows if r['seed']==seed]
    results=[];fig,axes=plt.subplots(1,2,figsize=(12,6),constrained_layout=True)
    for ax,ref in zip(axes,refs):
        job=(4,'case_audit',ref['n'],seed,ref['layout'],ref['error'],ref['profile'],ref['variant'],True)
        r=execute(job)
        assert valid(r) and r['action_trace_sha256']==ref['action_trace_sha256']
        folder=out/f'q4_case_audit/{seed}_{r["variant"]}'
        events=[json.loads(line) for line in (folder/'events.jsonl').read_text(encoding='utf-8').splitlines()]
        scenario=json.loads((folder/'scenario.json').read_text(encoding='utf-8'))
        path=[[0.,0.]]
        for event in events:
            p=event.get('request',{}).get('position')
            if event.get('kind')=='request' and p:path.append([p['x'],p['y']])
        path=np.asarray(path)
        ax.plot(path[:,0],path[:,1],'-',lw=.8,alpha=.6,label='Action trajectory')
        targets=scenario['scenario']['targets'];xy=np.array([[t['x'],t['y']] for t in targets])
        ax.scatter(xy[:,0],xy[:,1],marker='x',c='red',label='True sources (audit only)')
        angles=np.linspace(0,2*np.pi,200);ax.plot(1800*np.cos(angles),1800*np.sin(angles),'k--',lw=.7)
        ax.scatter([0],[0],marker='*',s=90,c='green')
        ax.set_aspect('equal');ax.set(xlabel='x (m)',ylabel='y (m)',title=f"{r['variant']}\nT={r['virtual_time_s']:.1f}s; scans={r['scan_count']}")
        ax.legend(fontsize=8)
        results.append({k:r[k] for k in ('variant','seed','n','layout','error','profile','directed_count','virtual_time_s',
                       'move_m','measure_count','switch_count','scan_count','failed_clears','cost_seconds','max_inclusion_violation_m','valid')})
        requests={event['request']['request_id']:event['request'] for event in events if event.get('kind')=='request'}
        seen={}
        for event in events:
            if event.get('kind')=='response' and event.get('path')=='/measure':
                response=event['response'];ch=requests[event['request_id']]['channel']
                if response['measure_result']!='no_signal':seen.setdefault(ch,response['virtual_time_s'])
        last=max(seen,key=seen.get)
        results[-1].update(last_discovered_channel=last,last_discovery_time_s=seen[last],
                           discovery_times_s=seen)
    fig.suptitle('Post-hoc audit of the largest relative Q4 regression; parameters unchanged')
    fig.savefig(HERE/'figures/q4_worst_case.png',dpi=160);plt.close(fig)
    (out/'worst_case_audit.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print(json.dumps(results,indent=2))

if __name__=='__main__':main()
