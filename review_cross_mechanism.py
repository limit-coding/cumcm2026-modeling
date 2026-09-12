"""First divergent endpoints, actual shared feedback, and count-controlled factors."""
from analyze_cross import ROOT,HERE,OUT,load,write_csv
from cross_prediction import endpoint_value
from probe_prediction import hypotheses
from geometry4 import observe,disk_outer,circle
import json,math
import numpy as np

def actions(path):
    events=[json.loads(s) for s in path.read_text(encoding='utf-8').splitlines()]
    responses={e['request_id']:e['response'] for e in events if e['kind']=='response'}
    return [(e,responses[e['request']['request_id']]) for e in events if e['kind']=='request']

def main():
    old=ROOT/'output/全程续行探针实验/results/q4_worst_replay'
    series=[actions(old/f'230206011_{v}/events.jsonl') for v in ('base','prior')]
    def key(r):return r['path'],r['request'].get('position'),r['request'].get('channel')
    index=next(i for i,(a,b) in enumerate(zip(*series)) if key(a[0])!=key(b[0]))
    known={};positive={};negative={};history={}
    for req,resp in series[0][:index]:
        if req['path']!='/measure':continue
        r=req['request'];ch=r['channel'];q=np.array([r['position']['x'],r['position']['y']]);kind=resp['measure_result']
        history.setdefault(ch,[]).append(q)
        if kind=='direction':
            known[ch]=observe(known.get(ch,disk_outer([0,0],1800.)),q,resp['svd_deg']);positive.setdefault(ch,[]).append(q)
        elif kind=='no_signal':negative.setdefault(ch,[]).append(q)
    ch=series[0][index][0]['request']['channel'];others=[]
    for k,p in sorted(known.items()):
        if k==ch:continue
        c,r=circle(p);pos=positive.get(k,[]);neg=negative.get(k,[])
        others.append((k,p,c,r,history[k],pos,neg,hypotheses(p,pos,neg)))
    summaries=[];feedback=[]
    for variant,rr in zip(('base','prior'),series):
        pp=rr[index][0]['request']['position'];q=np.array([pp['x'],pp['y']]);net,count,details=endpoint_value(q,others)
        same=[]
        for req,resp in rr[index:]:
            p=req['request'].get('position')
            if p!=pp:break
            if req['path']=='/measure':
                k=req['request']['channel'];kind=resp['measure_result'];same.append((k,kind))
                feedback.append(dict(variant=variant,channel=k,result=kind,x=q[0],y=q[1],time_s=resp['virtual_time_s']))
        summaries.append(dict(variant=variant,first_request_index=index,channel=ch,point=q.tolist(),distance_from_start_m=float(np.linalg.norm(q)),
            shared_net_proxy_s=net,eligible_shared_channels=count,endpoint_measurements=same,predicted_details=details))
    result=dict(seed=230206011,common_prefix_requests=index,endpoint_separation_m=math.dist(summaries[0]['point'],summaries[1]['point']),
        travel_distance_difference_m=abs(summaries[0]['distance_from_start_m']-summaries[1]['distance_from_start_m']),cases=summaries,
        interpretation='Historical first divergence only; candidate prediction uses public prefix. Subsequent full-route causation is not isolated.')
    (OUT/'first_divergence.json').write_text(json.dumps(result,indent=2),encoding='utf-8');write_csv(OUT/'first_endpoint_feedback.csv',feedback)
    dev,_=load('dev');mechanisms=[];effects=[]
    for variant in sorted({r['variant'] for r in dev}):
        group=[r for r in dev if r['variant']==variant]
        mechanisms.append(dict(variant=variant,**{k:sum(r['cross_stats'][k] for r in group) for k in group[0]['cross_stats']}))
    for weight in (25,50,100):
        off={r['seed']:r for r in dev if r['variant']==f'j0_w{weight}'};on={r['seed']:r for r in dev if r['variant']==f'j1_w{weight}'}
        effects.append(dict(weight=weight,joint_minus_plain_s_per_source=float(np.mean([(on[s]['virtual_time_s']-off[s]['virtual_time_s'])/off[s]['n'] for s in off])),cases=len(off)))
    write_csv(OUT/'development_joint_effect.csv',effects);write_csv(OUT/'cross_mechanisms.csv',mechanisms)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for variant,c in (('base','#3878a6'),('prior','#ce7635')):
        d=next(s for s in summaries if s['variant']==variant);q=np.array(d['point'])
        axes[0].plot(q[0],q[1],'o',label=f'{variant}: {d["distance_from_start_m"]:.6f}m from start',color=c)
    ends=np.array([s['point'] for s in summaries]);axes[0].plot(ends[:,0],ends[:,1],'--',color='gray')
    axes[0].set(xlabel='x (m)',ylabel='y (m)',xlim=(-8,62),ylim=(578,620),aspect='equal',title='First endpoints: 52.84m apart (zoomed)');axes[0].legend(loc='lower center',fontsize=9)
    channels=sorted({r['channel'] for r in feedback});xx=np.arange(len(channels))
    for j,variant in enumerate(('base','prior')):
        mapping={r['channel']:r['result'] for r in feedback if r['variant']==variant}
        axes[1].bar(xx+(j-.5)*.35,[(-1 if k not in mapping else int(mapping[k]=='direction')) for k in channels],.35,label=variant)
    axes[1].set(xticks=xx,xticklabels=channels,yticks=[-1,0,1],yticklabels=['Not measured','Silent','Bearing'],xlabel='Channel',title='Actual observations at the first endpoint');axes[1].legend()
    figs=HERE/'figures';figs.mkdir(exist_ok=True);fig.savefig(figs/'first_endpoint.png',dpi=160);plt.close(fig)
    print(json.dumps(dict(first_divergence=result,joint_effects=effects,mechanisms=mechanisms),indent=2))

if __name__=='__main__':main()
