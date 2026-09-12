"""Synthetic validation harness only. Truth is separated from public policy input."""
from pathlib import Path
import sys,json,math,time,argparse,random
from dataclasses import asdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from shapely.geometry import Point,Polygon
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent/'B题第三问/simulator'))
from jammer_sim.scenario import generate,Scenario,Target
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport
from controller4 import Controller,Config


class DirectionalSession(Session):
    def __init__(self,scenario,directions,**kwargs):
        super().__init__(scenario,**kwargs);self.directions=directions

    def _execute(self,path,data):
        target=None
        if path=='/measure':
            ch=data['channel'];target=self._targets.get(ch)
            ang=self.directions.get(ch)
            if target is not None and ang is not None:
                dx=data['position']['x']-target.x;dy=data['position']['y']-target.y
                # Closed half-plane; exact zero-distance is inside every half-plane.
                dot=math.cos(ang)*dx+math.sin(ang)*dy
                if dot < -1e-10:self._targets.pop(ch)
                else:target=None
            else:target=None
        try:return super()._execute(path,data)
        finally:
            if target is not None:self._targets[target.channel]=target


def make_case(seed,layout,error,beam='mixed'):
    scenario=generate(seed=seed,layout=layout,error_model=error)
    rng=random.Random(seed+190571)
    n=len(scenario.targets)
    selected=rng.sample([t.channel for t in scenario.targets],
                        n if beam=='all' else 0 if beam=='omni' else rng.randint(1,n-1))
    directions={t.channel:None for t in scenario.targets}
    for t in scenario.targets:
        if t.channel in selected:
            radial=math.atan2(t.y,t.x)
            directions[t.channel]=radial if beam=='outward' else radial+math.pi if beam=='inward' else radial+math.pi/2 if beam=='tangent' else rng.uniform(0,2*math.pi)
    return scenario,directions


def run_one(job):
    seed,layout,error,beam,cfg,keep=job
    scenario,directions=make_case(seed,layout,error,beam)
    return evaluate_case(scenario,directions,cfg,beam,keep)


def evaluate_case(scenario,directions,cfg,beam='custom',keep=None):
    seed,layout,error=scenario.seed,scenario.layout,scenario.error_model
    session=DirectionalSession(scenario,directions)
    events=[];decisions=[];inclusion=[]
    robot=Robot(LocalTransport(session.dispatch),log=events.append,prefix=f'b4-{seed}')
    class Checked(Controller):
        def measure(self,ch,q):
            result=super().measure(ch,q)
            if ch in self.known:
                target=next(t for t in scenario.targets if t.channel==ch)
                inclusion.append(Polygon(self.known[ch]).distance(Point(target.x,target.y)))
            return result
    def log_decision(event):
        decisions.append(event)
        if event.get('event')=='local':
            ch=event['channel']
            if ch in ctl.known:
                target=next(t for t in scenario.targets if t.channel==ch)
                inclusion.append(Polygon(ctl.known[ch]).distance(Point(target.x,target.y)))
    ctl=Checked(lambda path,args:robot.action(path,**args),Config(**cfg),log_decision)
    result=ctl.run();ev=session.evaluation()
    result.update(seed=seed,layout=layout,error_model=error,beam=beam,source='synthetic_not_official',
                  total_targets=ev['total_targets'],cleared_fraction=ev['cleared_fraction'],
                  directed_count=sum(v is not None for v in directions.values()),cost_seconds=ev['cost_seconds'])
    result['max_inclusion_violation_m']=max(inclusion,default=0.)
    result['inclusion_checks']=len(inclusion)
    result['time_accounting_error_s']=abs(result['virtual_time_s']-(result['move_m']/5+5*result['measure_count']+result['switch_count']+5*result['cleared_count']+3*result['failed_clears']))
    result['evaluator_agrees']=result['cleared_count']==ev['cleared_count'] and result['virtual_time_s']==ev['virtual_time_s']
    xyz=np.asarray([[0.,0.]]+[[t.x,t.y] for t in scenario.targets])
    rad=np.asarray([0.]+[20.]*len(scenario.targets))
    distances=np.maximum(0.,np.linalg.norm(xyz[:,None,:]-xyz[None,:,:],axis=2)-rad[:,None]-rad[None,:])
    used={0};lower=0.
    while len(used)<len(xyz):
        edge=min((distances[i,j],j) for i in used for j in range(len(xyz)) if j not in used)
        lower+=edge[0];used.add(edge[1])
    result['clairvoyant_mst_lower_bound_s']=lower/5+len(scenario.targets)*5
    if keep:
        out=ROOT/'results/runs'/keep;out.mkdir(parents=True,exist_ok=True)
        data=scenario.to_dict();data['directions_rad']=directions
        (out/'scenario.json').write_text(json.dumps(data,indent=2))
        (out/'summary.json').write_text(json.dumps(result,indent=2))
        for name,rows in [('events',events),('decisions',decisions)]:
            (out/(name+'.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    return result


def suite(jobs,name,workers=4):
    rows=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for row in pool.map(run_one,jobs):
            rows.append(row)
            if not row['complete']:print('FAIL',row['seed'],row['stop_reason'],flush=True)
            if len(rows)%20==0:print(name,len(rows),'/',len(jobs),round(time.monotonic()-start,1),flush=True)
    (ROOT/'results'/name).write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seed',type=int,default=101);p.add_argument('--keep',default='smoke')
    a=p.parse_args();print(json.dumps(run_one((a.seed,'uniform','smooth','mixed',asdict(Config()),a.keep)),indent=2))
