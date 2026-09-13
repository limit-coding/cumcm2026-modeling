"""Browser/local adapter around the unchanged observation-only controllers."""
import hashlib,json,math,platform,time
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Polygon,Point
from scene_factory import case
from directional import DirectionalSession
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport
from controller import Controller as Original3,Config as Config3
from controller4 import Controller as Original4,Config as Config4
from guarded_policy import GuardedFusion
from research_policy4 import Research4
from active_policy_b import PolicyB,Options as ActiveOptions
from transfer_policy import Hybrid
from learned_policy import LearnedBounded

def validate(config):
    bounds={'mode':(3,4),'count':(10,16),'seed':(0,2147483647),'profile':(0,7)}
    c={k:config.get(k,v) for k,v in dict(mode=3,count=13,seed=42,profile=1,layout='uniform',error='hashed').items()}
    for k,(low,high) in bounds.items():
        if type(c[k]) is not int or not low<=c[k]<=high:raise ValueError(f'Invalid {k}')
    if c['layout'] not in ('uniform','boundary','clustered','minimum_radius'):raise ValueError('Invalid layout')
    if c['error'] not in ('zero','constant_positive','constant_negative','hashed','smooth'):raise ValueError('Invalid error')
    return c

def run_case(config,policy='recommended',notify=None):
    c=validate(config);mode=c['mode']
    if policy not in ('recommended','baseline','active_b_cost','bounded','learned'):raise ValueError('Unknown policy')
    if policy in ('active_b_cost','bounded','learned') and mode!=3:raise ValueError('This policy supports question 3 only')
    scenario,directions=case(mode,c['count'],c['seed'],c['layout'],c['error'],c['profile'])
    session=Session(scenario) if mode==3 else DirectionalSession(scenario,directions)
    scene=dict(scenario=scenario.to_dict(),directions=directions)
    scene_hash=hashlib.sha256(json.dumps(scene,sort_keys=True).encode()).hexdigest()
    events=[];steps=[];violations=[];accounting=0;last_progress=0
    truth={t.channel:Point(t.x,t.y) for t in scenario.targets}
    robot=Robot(LocalTransport(session.dispatch),log=events.append,prefix='web')
    Parent=(Original3 if policy=='baseline' else GuardedFusion) if mode==3 else (Original4 if policy=='baseline' else Research4)
    kwargs={} if policy=='baseline' else dict(variant='all') if mode==3 else dict(research_variant='q4_combo')
    if policy=='active_b_cost':
        Parent=PolicyB
        kwargs=dict(options=ActiveOptions(**json.loads((Path(__file__).parent/'active_b_options.json').read_text())))
    if policy=='bounded':Parent,kwargs=Hybrid,dict(research_variant='bounded')
    elif policy=='learned':Parent,kwargs=LearnedBounded,{}
    def check(ctl,ch):
        if ch in ctl.known:violations.append(Polygon(ctl.known[ch]).distance(truth[ch]))
    class Checked(Parent):
        def call(self,path,p=None,ch=None):
            nonlocal accounting,last_progress
            before=self.position.copy();previous=self.channel
            result=super().call(path,p,ch)
            if p is not None:
                accounting+=round(math.dist(before,p)/5*1e6)
                if path=='/measure':accounting+=5_000_000+int(previous!=ch)*1_000_000
                elif path=='/clear':accounting+=3_000_000+int(result['clear_result']=='success')*2_000_000
                steps.append(dict(x=float(p[0]),y=float(p[1]),channel=ch,path=path,
                    kind=result.get('measure_result',result.get('clear_result')),time=result['virtual_time_s'],
                    bearing=result.get('svd_deg')))
                if notify and len(steps)-last_progress>=40:
                    last_progress=len(steps);notify(f'{len(steps)} actions; {result["virtual_time_s"]:.0f} s')
            return result
        def measure(self,ch,q):
            r=super().measure(ch,q);check(self,ch);return r
    def log(e):
        if e.get('event')=='local':check(ctl,e['channel'])
    cfg=json.loads((Path(__file__).parent/f'config{mode}.json').read_text(encoding='utf-8-sig'))
    ctl=Checked(lambda path,args:robot.action(path,**args),(Config3 if mode==3 else Config4)(**cfg),log,**kwargs)
    started=time.monotonic();r=ctl.run();cpu=time.monotonic()-started;ev=session.evaluation()
    deviation=max(violations,default=0.);time_error=abs(r['virtual_time_s']-accounting/1e6)
    valid=bool(r['complete'] and ev['cleared_fraction']==1 and deviation<1e-6 and time_error<1e-8
               and r['cleared_count']==ev['cleared_count'] and abs(r['virtual_time_s']-ev['virtual_time_s'])<1e-7)
    actions=[dict(path=e['path'],position=e['request'].get('position'),channel=e['request'].get('channel')) for e in events if e.get('kind')=='request']
    targets=[dict(channel=t.channel,x=t.x,y=t.y,radius=t.radius,direction=directions.get(t.channel)) for t in scenario.targets]
    return dict(config=c,policy=policy,variant=policy if policy in ('bounded','learned') else 'active_b_cost' if policy=='active_b_cost' else 'strong7' if mode==3 and policy=='baseline' else 'guarded_all' if mode==3 else 'q4_original' if policy=='baseline' else 'q4_combo',
        valid=valid,complete=r['complete'],cleared=r['cleared_count'],total=c['count'],
        time_s=r['virtual_time_s'],per_source_s=r['virtual_time_s']/c['count'],move_m=r['move_m'],
        measure_count=r['measure_count'],scan_count=r['scan_count'],failed_clears=r['failed_clears'],
        costs=ev['cost_seconds'],program_s=cpu,stop_reason=r['stop_reason'],
        inclusion_violation_m=deviation,time_error_s=time_error,scene_sha256=scene_hash,
        action_sha256=hashlib.sha256(json.dumps(actions,sort_keys=True).encode()).hexdigest(),
        targets=targets,steps=steps,versions=dict(python=platform.python_version(),numpy=np.__version__,shapely=shapely.__version__),
        source='synthetic_not_official',engine_version='1.0.0')
