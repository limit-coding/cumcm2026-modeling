from pathlib import Path
import hashlib,json,math,random
import numpy as np
from shapely.geometry import Point,Polygon
from jammer_sim.scenario import generate
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport
from directional import DirectionalSession
from policy import Policy,Config,STRATEGY
ROOT=Path(__file__).resolve().parent.parent
def case(mode,n,seed,layout,error,profile):
    scenario=generate(seed=seed,count=n,layout=layout,error_model=error)
    directions={}
    if mode==4:
        rng=random.Random(seed+778129)
        fraction=(.25,.5,.75,.5,.5)[profile] if profile<5 else 0. if profile==5 else 1.
        count=round(n*fraction)
        if profile<5:count=max(1,min(n-1,count))
        chosen=set(rng.sample([t.channel for t in scenario.targets],count))
        for t in scenario.targets:
            radial=math.atan2(t.y,t.x)
            angle=(radial if profile in (3,6) else radial+math.pi/2 if profile==4
                   else radial+math.pi if profile==7 else rng.uniform(0,2*math.pi))
            directions[t.channel]=angle if t.channel in chosen else None
    return scenario,directions

def valid(r):
    return (r.get('complete',False) and r.get('cleared_fraction')==1 and
            r.get('max_inclusion_violation_m',math.inf)<1e-6 and
            r.get('time_error_s',math.inf)<1e-8 and r.get('evaluator_agrees',False))

def execute(job):
    mode,stage,n,seed,layout,error,profile,variant,keep=job
    scenario,directions=case(mode,n,seed,layout,error,profile)
    scenario_data=dict(scenario=scenario.to_dict(),directions=directions)
    digest=hashlib.sha256(json.dumps(scenario_data,sort_keys=True).encode()).hexdigest()
    session=Session(scenario) if mode==3 else DirectionalSession(scenario,directions)
    events=[];decisions=[];misses=[];accounting=[0]
    truth={t.channel:Point(t.x,t.y) for t in scenario.targets}
    robot=Robot(LocalTransport(session.dispatch),log=events.append,prefix='research')
    Parent=Policy
    kwargs=dict(research_variant=STRATEGY)
    def check(ctl,ch):
        if ch in ctl.known:misses.append(float(Polygon(ctl.known[ch]).distance(truth[ch])))
    class Checked(Parent):
        def call(self,path,p=None,ch=None):
            before=self.position.copy();previous=self.channel
            result=super().call(path,p,ch)
            if p is not None:
                accounting[0]+=round(math.dist(before,p)/5*1e6)
                if path=='/measure':accounting[0]+=5_000_000+int(previous!=ch)*1_000_000
                elif path=='/clear':accounting[0]+=3_000_000+int(result['clear_result']=='success')*2_000_000
            return result
        def measure(self,ch,q):
            result=super().measure(ch,q);check(self,ch);return result
    def log(event):
        decisions.append(event)
        if event.get('event')=='local':check(ctl,event['channel'])
    cfg=Config(**json.loads((ROOT/'config.json').read_text(encoding='utf-8')))
    ctl=Checked(lambda path,args:robot.action(path,**args),cfg,log,**kwargs)
    result=ctl.run();ev=session.evaluation()
    result.update(mode=mode,stage=stage,n=n,seed=seed,layout=layout,error=error,profile=profile,
        variant=variant,scenario_sha256=digest,cleared_fraction=ev['cleared_fraction'],
        total_targets=ev['total_targets'],directed_count=sum(a is not None for a in directions.values()),
        max_inclusion_violation_m=max(misses,default=0.),inclusion_checks=len(misses),
        time_error_s=abs(result['virtual_time_s']-accounting[0]/1e6),cost_seconds=ev['cost_seconds'],
        evaluator_agrees=result['cleared_count']==ev['cleared_count'] and abs(result['virtual_time_s']-ev['virtual_time_s'])<1e-7,
        source='existing local synthetic engine; not official score')
    requests=[dict(path=e['path'],position=e['request'].get('position'),channel=e['request'].get('channel'))
              for e in events if e.get('kind')=='request']
    result['action_trace_sha256']=hashlib.sha256(json.dumps(requests,sort_keys=True).encode()).hexdigest()
    result['valid']=valid(result)
    if keep or not result['valid']:
        path=ROOT/'runs'/stage
        path.mkdir(parents=True,exist_ok=True)
        (path/'scenario.json').write_text(json.dumps(scenario_data,indent=2),encoding='utf-8')
        for name,rows in [('events',events),('decisions',decisions)]:
            (path/f'{name}.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
        (path/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result
