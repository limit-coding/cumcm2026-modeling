"""Count-stratified Q3/Q4 runs using the existing evaluation engines."""
import bootstrap_research
from bootstrap_research import HERE,PROJECT
import argparse,hashlib,json,math,platform,random,time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from shapely.geometry import Polygon,Point
from jammer_sim.scenario import generate
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport
from experiments4 import DirectionalSession
from controller import Controller as Original3,Config as Config3
from controller4 import Controller as Original4,Config as Config4
from guarded_policy import GuardedFusion
from research_policy3 import Research3,VARIANTS as V3
from research_policy4 import Research4,VARIANTS as V4

LAYOUTS=('uniform','boundary','clustered','minimum_radius')
ERRORS=('zero','constant_positive','constant_negative','hashed','smooth')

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
    if mode==3:
        Parent=Original3 if variant=='strong7' else GuardedFusion if variant=='guarded_all' else Research3
        kwargs={} if variant=='strong7' else dict(variant='all') if variant=='guarded_all' else dict(research_variant=variant)
    else:
        Parent=Original4 if variant=='q4_original' else Research4
        kwargs={} if variant=='q4_original' else dict(research_variant=variant)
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
    config_path=PROJECT/f'output/B题第{"三" if mode==3 else "四"}问/results/selected_config.json'
    cfg=(Config3 if mode==3 else Config4)(**json.loads(config_path.read_text(encoding='utf-8')))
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
        path=HERE/f'results/q{mode}_{stage}/{seed}_{variant}'
        path.mkdir(parents=True,exist_ok=True)
        (path/'scenario.json').write_text(json.dumps(scenario_data,indent=2),encoding='utf-8')
        for name,rows in [('events',events),('decisions',decisions)]:
            (path/f'{name}.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
        (path/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--mode',type=int,choices=[3,4],required=True)
    ap.add_argument('--stage',choices=['smoke','dev','test','stress','cpu'],default='dev')
    ap.add_argument('--workers',type=int,default=6);ap.add_argument('--variants',nargs='+')
    args=ap.parse_args();mode=args.mode;stage=args.stage
    out=HERE/'results';out.mkdir(exist_ok=True)
    selected=json.loads((out/f'q{mode}_selected.json').read_text()) if stage in ('test','stress','cpu') else {}
    baseline='guarded_all' if mode==3 else 'q4_original'
    variants=args.variants or (list(V3 if mode==3 else V4) if stage in ('dev','smoke') else
               list(dict.fromkeys((['strong7',baseline,selected['selected']] if mode==3 else [baseline,selected['selected']]))))
    jobs=[];seed_base=mode*100000+dict(smoke=0,dev=10000,test=20000,stress=30000,cpu=40000)[stage]
    for n in range(10,17):
        total=dict(smoke=1,dev=10,test=100,stress=12,cpu=3)[stage]
        for j in range(total):
            if stage in ('test','stress'):
                layout=LAYOUTS[(j//5)%4];error=ERRORS[j%5]
            else:layout=LAYOUTS[j%4];error=ERRORS[j%5]
            profile=j//20 if stage=='test' else j%5
            if stage=='stress':layout='boundary' if j%2 else 'minimum_radius';profile=5+j%3
            seed=seed_base+(n-10)*1000+j
            for v in variants:jobs.append((mode,stage,n,seed,layout,error,profile,v,j==0 and n==10))
    random.Random(seed_base).shuffle(jobs)
    manifest=dict(mode=mode,stage=stage,jobs=jobs,variants=variants,python=platform.python_version(),
        source_hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.py')})
    (out/f'q{mode}_{stage}_design.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    rows=[];start=time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for row in pool.map(execute,jobs):
            rows.append(row)
            if not valid(row):print('FAIL',mode,stage,row['seed'],row['variant'],row['stop_reason'],flush=True)
            if len(rows)%30==0 or len(rows)==len(jobs):
                print(mode,stage,len(rows),'/',len(jobs),'elapsed',round(time.monotonic()-start,1),flush=True)
                (out/f'q{mode}_{stage}.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    if stage=='dev':
        scores={v:float(np.mean([r['virtual_time_s'] for r in rows if r['variant']==v]))
                for v in variants if all(valid(r) for r in rows if r['variant']==v)}
        winner=min(scores,key=scores.get)
        decision=dict(selected=winner,baseline=baseline,development_scores=scores,
                      criterion='minimum equal-count mean total time among all-valid development candidates',
                      test_seen=False,policy_hash=manifest['source_hashes'])
        (out/f'q{mode}_selected.json').write_text(json.dumps(decision,indent=2),encoding='utf-8')
        print(json.dumps(decision,indent=2),flush=True)
    print('VALID',sum(valid(r) for r in rows),'/',len(rows),flush=True)

if __name__=='__main__':main()
