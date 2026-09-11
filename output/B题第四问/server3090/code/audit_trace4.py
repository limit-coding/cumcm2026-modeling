"""Independent evaluator of saved server action traces; never called by policy."""
from pathlib import Path
import sys,json,math
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent/'code'))
from experiments4 import make_case
rows=[]
for seed,layout,beam in [(700,'boundary','outward'),(701,'minimum_radius','tangent')]:
    s,directions=make_case(seed,layout,'constant_negative',beam)
    targets={t.channel:t for t in s.targets};normalized=[]
    for mode in ('direct','http'):
        trace=[json.loads(x) for x in (ROOT/'validation'/f'{seed}_{mode}_truth.jsonl').read_text().splitlines()]
        pos=(0.,0.);channel=1;virtual_us=0;cleared=set();action_rows=[]
        for event in trace:
            path=event['path'];req=event['request'];resp=event['response'];cost=0
            if path in ('/measure','/clear'):
                q=(float(req['position']['x']),float(req['position']['y']));ch=req['channel']
                cost+=round(math.hypot(q[0]-pos[0],q[1]-pos[1])/5*1e6)
                t=targets.get(ch) if ch not in cleared else None
                dist=math.hypot(t.x-q[0],t.y-q[1]) if t else math.inf
                if path=='/measure':
                    cost+=5000000+1000000*(channel!=ch);channel=ch
                    angle=directions.get(ch)
                    visible=t is not None and dist<=t.radius
                    if visible and angle is not None:
                        visible=(math.cos(angle)*(q[0]-t.x)+math.sin(angle)*(q[1]-t.y)>=-1e-10)
                    want='no_signal' if not visible else 'near' if dist<=5 else 'direction'
                    assert resp['measure_result']==want
                    if want=='direction':
                        a=math.degrees(math.atan2(t.y-q[1],t.x-q[0]))%360
                        bearing=round((a-1)%360,2)%360
                        assert resp['svd_deg']==bearing
                    else:assert 'svd_deg' not in resp
                else:
                    ok=dist<=20;cost+=5000000 if ok else 3000000
                    assert resp['clear_result']==('success' if ok else 'no_target_in_range')
                    if ok:cleared.add(ch)
                pos=q
            virtual_us+=cost
            assert resp['virtual_time_s']==virtual_us/1e6
            public={k:v for k,v in resp.items() if k not in ('real_timestamp_ms','remaining_real_duration_s')}
            assert not set(public)&{'truth','target','targets','beam_angle_rad','beam_dot_m'}
            request={k:v for k,v in req.items() if k!='request_id'}
            action_rows.append((path,request,public))
        assert len(cleared)==len(targets)
        normalized.append(action_rows)
        rows.append(dict(seed=seed,mode=mode,actions=len(trace),cleared=len(cleared),virtual_time_s=virtual_us/1e6,all_actions_independently_verified=True))
    assert normalized[0]==normalized[1]
(ROOT/'trace_audit.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))
