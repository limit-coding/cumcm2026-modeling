"""Paired evaluation using the repository's existing in-process engine."""
import bootstrap
from bootstrap import HERE,OUT
import argparse,hashlib,json,time,sys,platform,math
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from shapely.geometry import Point,Polygon
from jammer_sim.scenario import generate
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport
from experiments4 import make_case,DirectionalSession
from stress4 import stress_case
from controller import Controller as Base3,Config as Config3
from controller4 import Controller as Base4,Config as Config4
from improvements import Improved3,Improved4

LAYOUTS=('uniform','boundary','clustered','minimum_radius')
ERRORS=('zero','constant_positive','constant_negative','hashed','smooth')
VARIANTS={3:{'baseline':None,'exact':dict(exact_clear=True),'center':dict(exact_clear=False,center=True),
             'center_exact':dict(exact_clear=True,center=True)},
          4:{'baseline':None,'exact':dict(exact_clear=True),'pad20':dict(exact_clear=True,padding=20.),
             'pad50':dict(exact_clear=True,padding=50.),'pad100':dict(exact_clear=True,padding=100.)}}


def execute(job):
    mode,seed,layout,error,variant,stress,keep=job
    cfg=json.loads((OUT/f'B题第{"三" if mode==3 else "四"}问/results/selected_config.json').read_text(encoding='utf-8'))
    if stress is not None:
        scenario,directions=stress_case(stress,error)
    elif mode==4:
        scenario,directions=make_case(seed,layout,error)
    else:
        scenario=generate(seed=seed,layout=layout,error_model=error);directions={}
    session=Session(scenario) if mode==3 else DirectionalSession(scenario,directions)
    events=[];decisions=[];violations=[]
    robot=Robot(LocalTransport(session.dispatch),log=events.append,prefix=f'comparison-{mode}-{seed}')
    Parent=(Base3 if mode==3 else Base4) if variant=='baseline' else (Improved3 if mode==3 else Improved4)
    def check(ctl,ch):
        if ch in ctl.known:
            t=next(t for t in scenario.targets if t.channel==ch)
            violations.append(float(Polygon(ctl.known[ch]).distance(Point(t.x,t.y))))
    accounting_us=[0]
    class Checked(Parent):
        def call(self,path,p=None,ch=None):
            before=self.position.copy();previous_channel=self.channel
            response=super().call(path,p,ch)
            if p is not None:
                accounting_us[0]+=round(math.dist(before,p)/5*1_000_000)
                if path=='/measure':accounting_us[0]+=5_000_000+1_000_000*int(previous_channel!=ch)
                elif path=='/clear':accounting_us[0]+=3_000_000+2_000_000*int(response['clear_result']=='success')
            return response
        def measure(self,ch,q):
            result=super().measure(ch,q);check(self,ch);return result
    def log(event):
        decisions.append(event)
        if event.get('event')=='local':check(ctl,event['channel'])
    config=(Config3 if mode==3 else Config4)(**cfg)
    ctl=Checked(lambda path,args:robot.action(path,**args),config,log,**(VARIANTS[mode][variant] or {}))
    result=ctl.run();ev=session.evaluation()
    result.update(problem=mode,seed=seed,layout=layout,error_model=error,variant=variant,
                  parameters=VARIANTS[mode][variant],stress=stress,cleared_fraction=ev['cleared_fraction'],
                  total_targets=ev['total_targets'],cost_seconds=ev['cost_seconds'],
                  max_inclusion_violation_m=max(violations,default=0.),inclusion_checks=len(violations),
                  rounded_time_accounting_error_s=abs(result['virtual_time_s']-accounting_us[0]/1_000_000),
                  time_accounting_error_s=abs(result['virtual_time_s']-(result['move_m']/5+5*result['measure_count']+result['switch_count']+5*result['cleared_count']+3*result['failed_clears'])),
                  evaluator_agrees=result['cleared_count']==ev['cleared_count'] and abs(result['virtual_time_s']-ev['virtual_time_s'])<1e-7,
                  source='same existing synthetic engine; not new official tests')
    requests=[dict(path=e['path'],position=e['request'].get('position'),channel=e['request'].get('channel')) for e in events if e.get('kind')=='request']
    result['action_trace_sha256']=hashlib.sha256(json.dumps(requests,sort_keys=True).encode()).hexdigest()
    if keep:
        path=HERE/'results'/keep/f'q{mode}_{seed}_{variant}'
        path.mkdir(parents=True,exist_ok=True)
        scenario.save(path/'scenario.json')
        if mode==4:(path/'directions.json').write_text(json.dumps(directions),encoding='utf-8')
        for name,rows in [('events',events),('decisions',decisions)]:
            (path/f'{name}.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
        (path/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result


def valid(r):
    return r['complete'] and r['cleared_fraction']==1 and r['max_inclusion_violation_m']<1e-6 and r['rounded_time_accounting_error_s']<1e-9 and r['evaluator_agrees']


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stage',choices=['train','test','stress'],default='train');ap.add_argument('--workers',type=int,default=4)
    args=ap.parse_args();(HERE/'results').mkdir(exist_ok=True)
    selected=json.loads((HERE/'results/selected.json').read_text()) if args.stage!='train' else {}
    jobs=[]
    for mode in (3,4):
        variants=list(VARIANTS[mode]) if args.stage=='train' else list(dict.fromkeys(['baseline','exact',selected[str(mode)]]))
        if args.stage=='stress':
            for kind in range(10):
                for error in ('zero','constant_positive','hashed'):
                    for v in variants:jobs.append((mode,9000+kind,'stress_'+str(kind),error,v,kind,None))
        else:
            count=16 if args.stage=='train' else 40
            for i in range(count):
                seed=(52000 if args.stage=='train' else 62000)+i
                layout=LAYOUTS[i%4];error=ERRORS[i%5] if args.stage=='train' else ERRORS[(i//4)%5]
                for v in variants:jobs.append((mode,seed,layout,error,v,None,args.stage if i==0 else None))
    started=time.monotonic();rows=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for r in pool.map(execute,jobs):
            rows.append(r)
            if not valid(r):print('FAIL',r['problem'],r['seed'],r['variant'],r['stop_reason'],flush=True)
            if len(rows)%12==0:print(args.stage,len(rows),'/',len(jobs),round(time.monotonic()-started,1),flush=True)
            (HERE/f'results/{args.stage}.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    sums={}
    for mode in (3,4):
        sums[str(mode)]={}
        for v in dict.fromkeys(r['variant'] for r in rows if r['problem']==mode):
            rr=[r for r in rows if r['problem']==mode and r['variant']==v]
            sums[str(mode)][v]=dict(mean_s=float(np.mean([r['average_time_s'] for r in rr])),valid=sum(valid(r) for r in rr),cases=len(rr))
    if args.stage=='train':
        for mode in (3,4):
            good={v:s['mean_s'] for v,s in sums[str(mode)].items() if s['valid']==s['cases']}
            selected[str(mode)]=min(good,key=good.get)
        (HERE/'results/selected.json').write_text(json.dumps(selected,indent=2),encoding='utf-8')
    files=[HERE/'improvements.py',HERE/'compare.py',HERE/'bootstrap.py']
    files+=list((OUT/'B题第一问/code').glob('*.py'))
    files+=list((OUT/'B题第三问/simulator/jammer_sim').glob('*.py'))
    for mode in ('三','四'):
        files+=list((OUT/f'B题第{mode}问/code').glob('*.py'))+[OUT/f'B题第{mode}问/results/selected_config.json']
    manifest=dict(stage=args.stage,python=platform.python_version(),wall_s=time.monotonic()-started,workers=args.workers,
                  files={str(p.relative_to(bootstrap.PROJECT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},summary=sums,selected=selected)
    (HERE/f'results/manifest_{args.stage}.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps(sums,indent=2));print('SELECTED',selected)

if __name__=='__main__':main()
