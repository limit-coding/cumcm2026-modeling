"""Replay worst paired scene; independently audit retained public action logs."""
from analyze_cross import ex,HERE,OUT,BASE,load
import json,math

def main():
    rows,_=load('test');v=json.loads((OUT/'selected.json').read_text(encoding='utf-8'))['selected']
    base={r['seed']:r for r in rows if r['variant']==BASE}
    chosen=max((r for r in rows if r['variant']==v),key=lambda r:r['virtual_time_s']/base[r['seed']]['virtual_time_s'])
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    fig,axes=plt.subplots(1,3,figsize=(18,6),layout='constrained');replays=[]
    for strategy,ax in zip((BASE,'prior',v),axes):
        ref=next(r for r in rows if r['seed']==chosen['seed'] and r['variant']==strategy)
        saved=OUT/f'q4_worst_replay/{ref["seed"]}_{strategy}/summary.json'
        r=json.loads(saved.read_text(encoding='utf-8')) if saved.exists() else ex.execute((4,'worst_replay',ref['n'],ref['seed'],ref['layout'],ref['error'],ref['profile'],strategy,True))
        assert r['valid'] and r['action_trace_sha256']==ref['action_trace_sha256'] and r['virtual_time_s']==ref['virtual_time_s']
        events=[json.loads(s) for s in (OUT/f'q4_worst_replay/{r["seed"]}_{strategy}/events.jsonl').read_text(encoding='utf-8').splitlines()]
        points=[[0.,0.]]
        for event in events:
            if event.get('kind')=='request' and event['request'].get('position'):
                p=event['request']['position'];points.append([p['x'],p['y']])
        scenario,directions=ex.old.case(4,r['n'],r['seed'],r['layout'],r['error'],r['profile'])
        ax.plot(*np.asarray(points).T,lw=.9,color='#3878a6',alpha=.8)
        for t in scenario.targets:
            angle=directions[t.channel];ax.scatter(t.x,t.y,c='#c54f35',s=22,marker='o' if angle is None else '^')
            if angle is not None:ax.arrow(t.x,t.y,100*math.cos(angle),100*math.sin(angle),head_width=24,color='#c54f35')
        ax.scatter([0],[0],marker='*',s=90,c='black');ax.add_patch(plt.Circle((0,0),1800,fill=False,ls='--',color='gray'))
        ax.set(xlim=(-1950,1950),ylim=(-1950,1950),aspect='equal',xlabel='x (m)',ylabel='y (m)',title=f'{strategy}: {r["virtual_time_s"]:.1f}s; {r["measure_count"]} measurements')
        replays.append({k:r[k] for k in ('variant','seed','n','layout','error','profile','virtual_time_s','move_m','measure_count','switch_count','failed_clears','directional_silences','action_trace_sha256','valid','mechanisms','probe_stats','cross_stats')})
    fig.suptitle(f'Worst cross-channel probe regression: seed {chosen["seed"]}, n={chosen["n"]}\nTrue positions/orientations displayed only after policy execution')
    (HERE/'figures').mkdir(exist_ok=True);fig.savefig(HERE/'figures/worst_routes.png',dpi=160);plt.close(fig)
    (OUT/'worst_replay.json').write_text(json.dumps(dict(valid=True,additional_runs=3,cases=replays),indent=2),encoding='utf-8')
    audits=[]
    for file in sorted(OUT.glob('q4_*/*/events.jsonl')):
        events=[json.loads(s) for s in file.read_text(encoding='utf-8').splitlines()]
        scene=json.loads((file.parent/'scenario.json').read_text(encoding='utf-8'))
        targets={t['channel']:t for t in scene['scenario']['targets']}
        orientations={int(k):v for k,v in scene['directions'].items()}
        geometry_checks=0;max_clear_distance=0.
        requests={};xy=(0.,0.);channel=1;accounting=0;accepted=0;measures=0;switches=0;clears=set();failed=0;clean_exit=False
        for e in events:
            if e['kind']=='request':requests[e['request']['request_id']]=e
            if e['kind']!='response':continue
            response=e['response'];assert e['http_status']==200 and response['accepted']
            request=requests[e['request_id']]['request'];path=e['path'];accepted+=1
            if 'position' in request:
                point=request['position'];q=(point['x'],point['y']);accounting+=round(math.dist(xy,q)/5.*1e6);xy=q
                if path=='/measure':
                    switch=int(channel!=request['channel']);accounting+=5_000_000+switch*1_000_000
                    measures+=1;switches+=switch;channel=request['channel']
                    t=targets.get(channel);kind=response['measure_result'];visible=False
                    if t and channel not in clears:
                        distance=math.dist(xy,(t['x'],t['y']));angle=orientations[channel]
                        front=angle is None or math.cos(angle)*(xy[0]-t['x'])+math.sin(angle)*(xy[1]-t['y'])>=-1e-10
                        visible=distance<=t['radius'] and front
                    expected=('near' if distance<=5. else 'direction') if visible else 'no_signal'
                    assert kind==expected,(file,channel,kind,expected)
                    if kind=='direction':
                        bearing=math.degrees(math.atan2(t['y']-xy[1],t['x']-xy[0]))
                        assert abs((response['svd_deg']-bearing+180.)%360.-180.)<=1.005001
                    geometry_checks+=1
                elif path=='/clear':
                    success=response['clear_result']=='success';accounting+=3_000_000+int(success)*2_000_000
                    t=targets.get(request['channel'])
                    distance=math.dist(xy,(t['x'],t['y'])) if t else math.inf
                    assert success==(t is not None and request['channel'] not in clears and distance<=20.)
                    geometry_checks+=1
                    if success:
                        max_clear_distance=max(max_clear_distance,distance);clears.add(request['channel'])
                    else:failed+=1
            assert abs(response['virtual_time_s']-accounting/1e6)<1e-7
            if path=='/exit':clean_exit=True
        summary=json.loads((file.parent/'summary.json').read_text(encoding='utf-8'))
        assert clean_exit and len(clears)==summary['n'] and accounting/1e6==summary['virtual_time_s']
        assert measures==summary['measure_count'] and switches==summary['switch_count'] and failed==summary['failed_clears']
        audits.append(dict(path=file.relative_to(HERE).as_posix(),accepted_actions=accepted,geometry_checks=geometry_checks,max_clear_distance_m=max_clear_distance,valid=True))
    result=dict(valid=True,scope='Saved representative full logs plus historical cases and worst replay; not every confirmation trace',
        files=len(audits),accepted_actions=sum(r['accepted_actions'] for r in audits),geometry_checks=sum(r['geometry_checks'] for r in audits),max_clear_distance_m=max(r['max_clear_distance_m'] for r in audits),audits=audits)
    (OUT/'public_log_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(dict(worst=replays,audit_files=result['files'],accepted_actions=result['accepted_actions']),indent=2))

if __name__=='__main__':main()
