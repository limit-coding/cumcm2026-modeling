"""Post-run mechanism evidence: discovery timelines and saved-trace predictions."""
from analyze_context import HERE,OUT,load,write_csv
import json
import numpy as np

def timeline(folder):
    events=[json.loads(s) for s in (folder/'events.jsonl').read_text(encoding='utf-8').splitlines()]
    requests={};found={};cleared={};series=[dict(seconds=0.,found=0,cleared=0)]
    for e in events:
        if e['kind']=='request':requests[e['request']['request_id']]=e
        if e['kind']!='response':continue
        r=e['response'];req=requests[e['request_id']]['request'];ch=req.get('channel')
        changed=False
        if r.get('measure_result')=='direction' and ch not in found:
            found[ch]=r['virtual_time_s'];changed=True
        if r.get('clear_result')=='success':
            cleared[ch]=r['virtual_time_s'];changed=True
        if changed:series.append(dict(seconds=r['virtual_time_s'],found=len(found),cleared=len(cleared)))
    return series,found,cleared

def main():
    rows,_=load('regression');v=json.loads((OUT/'selected.json').read_text())['selected']
    base={r['seed']:r for r in rows if r['variant']=='base'}
    worst=max((r for r in rows if r['variant']==v),key=lambda r:r['virtual_time_s']/base[r['seed']]['virtual_time_s'])
    seed=worst['seed'];summary=[];all_rows=[]
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(13,5),layout='constrained')
    for strategy in ('base','prior',v):
        series,found,cleared=timeline(OUT/f'q4_regression/{seed}_{strategy}')
        for row in series:all_rows.append(dict(seed=seed,variant=strategy,**row))
        for ax,key in zip(axes,('found','cleared')):
            ax.step([r['seconds'] for r in series],[r[key] for r in series],where='post',label=strategy)
            ax.set(xlabel='Virtual seconds',ylabel='Source count',title=key.capitalize());ax.legend()
        r=next(r for r in rows if r['variant']==strategy and r['seed']==seed)
        summary.append(dict(variant=strategy,seed=seed,last_discovery_s=max(found.values()),last_clear_s=max(cleared.values()),scan_count=r['scan_count'],move_m=r['move_m'],measure_count=r['measure_count'],failed_clears=r['failed_clears'],last_discovered_channel=max(found,key=found.get),valid=r['valid']))
    fig.suptitle(f'Historical regression {seed}: detection and removal are distinct')
    (HERE/'figures').mkdir(exist_ok=True);fig.savefig(HERE/'figures/historical_progress.png',dpi=160);plt.close(fig)
    write_csv(OUT/'historical_timeline.csv',all_rows)
    (OUT/'historical_mechanism.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    calibration=[]
    for file in sorted(OUT.glob('q4_*/*/decisions.jsonl')):
        # Representatives, regressions and worst replay are not a random sample.
        if not any(file.parent.parent.name==f'q4_{s}' for s in ('smoke','dev','test','stress','cpu','regression')):continue
        scene=json.loads((file.parent/'summary.json').read_text(encoding='utf-8'))
        if scene['variant']!=v:continue
        for line in file.read_text(encoding='utf-8').splitlines():
            event=json.loads(line);prediction=event.get('prediction',{})
            if 'first_signal' not in prediction:continue
            p=prediction['first_signal'];actual=event['results'][0]=='direction'
            calibration.append(dict(seed=scene['seed'],stage=scene['stage'],channel=event['channel'],fraction=event['fraction'],p_first=p,actual_first=int(actual),brier=(p-int(actual))**2))
    write_csv(OUT/'saved_prediction_diagnostics.csv',calibration)
    dev,_=load('dev');effects=[];mechanisms=[]
    base={r['seed']:r for r in dev if r['variant']=='base'}
    for variant in sorted({r['variant'] for r in dev}):
        group=[r for r in dev if r['variant']==variant]
        mechanisms.append(dict(variant=variant,**{k:sum(r['context_stats'][k] for r in group) for k in group[0]['context_stats']}))
    for weight in (25,50,100):
        off={r['seed']:r for r in dev if r['variant']==f'c0_w{weight}'}
        on={r['seed']:r for r in dev if r['variant']==f'c1_w{weight}'}
        delta=[(on[s]['virtual_time_s']-off[s]['virtual_time_s'])/off[s]['n'] for s in sorted(off)]
        effects.append(dict(weight=weight,commit_minus_no_commit_s_per_source=float(np.mean(delta)),cases=len(delta)))
    write_csv(OUT/'development_commit_effect.csv',effects);write_csv(OUT/'context_mechanisms.csv',mechanisms)
    print(json.dumps(dict(historical=summary,prediction_records=len(calibration),commit_effects=effects,mechanisms=mechanisms),indent=2))

if __name__=='__main__':main()
