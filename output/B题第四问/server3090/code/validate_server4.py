"""Run locked B4 policy against the user's v2 engine plus directional reception.
Set B4_ROOT and JAMMER_V2_ROOT explicitly. No policy parameters are tuned here.
"""
import os,sys,json,math,time,hashlib,platform,statistics,argparse,threading
from pathlib import Path
from dataclasses import asdict
from concurrent.futures import ProcessPoolExecutor
V2=Path(os.environ['JAMMER_V2_ROOT']).resolve()
B4=Path(os.environ['B4_ROOT']).resolve()
sys.path.insert(0,str(V2))
import jammer_sim.engine as engine
from jammer_sim.client import Robot,LocalTransport,HttpTransport
from jammer_sim.server import make_server
assert Path(engine.__file__).resolve().parent.parent==V2
sys.path.insert(0,str(B4/'code'))
import experiments4 as exp
from controller4 import Controller,Config
from stress4 import stress_case

class DirectionalV2(engine.Session):
    """Keep v2 targets/truth intact; gate only the public measurement response."""
    def __init__(self,scenario,directions,**kwargs):
        super().__init__(scenario,**kwargs)
        self.directions=dict(directions)
    def _execute(self,path,data):
        result,audit=super()._execute(path,data)
        if path=='/measure':
            ch=int(data['channel']); target=self._targets.get(ch)
            angle=self.directions.get(ch)
            if target is not None and ch not in self._cleared and angle is not None:
                p=data['position'];dot=math.cos(angle)*(p['x']-target.x)+math.sin(angle)*(p['y']-target.y)
                audit['truth'].update(beam_angle_rad=angle,beam_dot_m=dot)
                if dot < -1e-10:
                    result[1]['measure_result']='no_signal'
                    result[1].pop('svd_deg',None)
                    audit['response']=dict(result[1])
        return result,audit
exp.DirectionalSession=DirectionalV2

def job_run(job):
    kind,seed,layout,error,beam,cfg=job
    if kind=='stress':
        s,d=stress_case(seed,error)
        row=exp.evaluate_case(s,d,cfg,'adversarial_mixed')
    else:row=exp.run_one((seed,layout,error,beam,cfg,None))
    row['group']=kind
    return row

def jobs_for(group,seeds,cfg):
    return [(group,s,l,e,['mixed','outward','inward','tangent'][(s-min(seeds))%4],cfg)
            for s in seeds for l in ('uniform','boundary','clustered','minimum_radius')
            for e in ('zero','constant_positive','constant_negative','hashed','smooth')]

def batch(jobs,workers):
    t=time.perf_counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:rows=list(pool.map(job_run,jobs))
    return rows,time.perf_counter()-t

def fingerprint(rows):
    fields=('seed','layout','error_model','beam','cleared_count','virtual_time_s','measure_count','failed_clears','complete')
    return hashlib.sha256(json.dumps([{k:r[k] for k in fields} for r in rows],sort_keys=True).encode()).hexdigest()

def check_rows(rows):
    assert all(r['complete'] and r['cleared_fraction']==1 and r['evaluator_agrees'] for r in rows)
    assert max(r['max_inclusion_violation_m'] for r in rows)<1e-6
    assert max(r['time_accounting_error_s'] for r in rows)<.002

def rules_and_http(cfg,out):
    cases=[((1000.,0.),'direction'),((1000.00001,0.),'no_signal'),((0.,1000.),'direction'),
           ((-.001,100.),'no_signal'),((0.,5.),'near'),((-1.,0.),'no_signal'),((1.,0.),'near')]
    checks=[]
    for pos,want in cases:
        s=exp.Scenario(1,(exp.Target(1,0.,0.,1000.),),fixture=True,error_model='zero')
        session=DirectionalV2(s,{1:0.});r=Robot(LocalTransport(session.dispatch));r.action('/enter')
        got=r.action('/measure',position=dict(zip(('x','y'),pos)),channel=1)['measure_result']
        assert got==want,(pos,got,want)
        checks.append(dict(position=pos,expected=want,actual=got))
    response=r.action('/clear',position={'x':-20.,'y':0.},channel=1)
    assert response['clear_result']=='success'
    http=[]
    for seed,layout,beam in [(700,'boundary','outward'),(701,'minimum_radius','tangent')]:
        scenario,directions=exp.make_case(seed,layout,'constant_negative',beam);results=[]
        for mode in ('direct','http'):
            events=[];truth=[];session=DirectionalV2(scenario,directions,audit=truth.append)
            if mode=='http':
                server=make_server(session,port=0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                transport=HttpTransport('http://127.0.0.1:'+str(server.server_address[1]))
            else:transport=LocalTransport(session.dispatch)
            robot=Robot(transport,log=events.append)
            try:result=Controller(lambda p,a:robot.action(p,**a),Config(**cfg)).run()
            finally:
                if mode=='http':server.shutdown();server.server_close();thread.join()
            ev=session.evaluation();assert result['complete'] and ev['cleared_fraction']==1
            assert ev['virtual_time_s']==result['virtual_time_s']
            for name,data in [('events',events),('truth',truth)]:
                (out/f'{seed}_{mode}_{name}.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in data))
            results.append(result)
        assert results[0]['virtual_time_s']==results[1]['virtual_time_s']
        assert results[0]['cleared_channels']==results[1]['cleared_channels']
        http.append(dict(seed=seed,equivalent=True,results=results))
    return dict(measurement_checks=checks,rear_optical_clear=True,http=http)

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--mode',choices=['smoke','validate','benchmark'],default='validate');p.add_argument('--workers',type=int,default=4);p.add_argument('--repeats',type=int,default=3);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    cfg=json.loads((B4/'results/selected_config.json').read_text())
    metadata=dict(host=platform.node(),platform=platform.platform(),python=sys.version,cpu_count=os.cpu_count(),engine_file=str(engine.__file__),config=cfg,source='synthetic_not_official',gpu_used=False)
    import numpy,scipy,shapely
    metadata['versions']={m.__name__:m.__version__ for m in (numpy,scipy,shapely)}
    files=[Path(__file__),V2/'jammer_sim/engine.py',V2/'jammer_sim/scenario.py',V2/'jammer_sim/client.py',B4/'code/controller4.py',B4/'code/geometry4.py',B4/'results/selected_config.json']
    metadata['sha256']={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    (a.out/'metadata.json').write_text(json.dumps(metadata,indent=2))
    if a.mode=='benchmark':
        jobs=jobs_for('benchmark',range(200,201),cfg);runs=[]
        for w in (1,4,8):
            for rep in range(a.repeats):
                rows,elapsed=batch(jobs,w);check_rows(rows)
                runs.append(dict(workers=w,repeat=rep,wall_s=elapsed,cases=len(rows),fingerprint=fingerprint(rows)))
                print(json.dumps(runs[-1]),flush=True)
        assert len({r['fingerprint'] for r in runs})==1
        (a.out/'benchmark.json').write_text(json.dumps(runs,indent=2));return
    verification=rules_and_http(cfg,a.out)
    (a.out/'interface_checks.json').write_text(json.dumps(verification,indent=2))
    if a.mode=='smoke':
        rows,elapsed=batch(jobs_for('smoke',range(200,201),cfg),a.workers);check_rows(rows)
        (a.out/'rows.json').write_text(json.dumps(rows,indent=2));print('SMOKE PASS',len(rows),elapsed);return
    base=dict(asdict(Config()),search='ring',policy='baseline',share=False,prune=False,opportunistic=False)
    mesh=json.loads((B4/'results/ranking.json').read_text())[-1]['config']
    groups=[('selected',jobs_for('selected',range(200,220),cfg)),('ring_baseline',jobs_for('ring_baseline',range(200,220),base)),('mesh_baseline',jobs_for('mesh_baseline',range(200,220),mesh)),('fresh',jobs_for('fresh',range(10000,10020),cfg)),('stress',[('stress',k,'',e,'',cfg) for k in range(10) for e in ('zero','constant_positive','constant_negative','hashed','smooth')])]
    summary={}
    for name,jobs in groups:
        rows,elapsed=batch(jobs,a.workers)
        (a.out/(name+'.json')).write_text(json.dumps(rows,indent=2));check_rows(rows)
        summary[name]=dict(cases=len(rows),targets=sum(r['total_targets'] for r in rows),cleared=sum(r['cleared_count'] for r in rows),mean_average_s=statistics.mean(r['virtual_time_s']/r['cleared_count'] for r in rows),wall_s=elapsed,workers=a.workers,max_inclusion_violation_m=max(r['max_inclusion_violation_m'] for r in rows),max_accounting_error_s=max(r['time_accounting_error_s'] for r in rows),fingerprint=fingerprint(rows))
        (a.out/'summary.json').write_text(json.dumps(summary,indent=2));print(name,json.dumps(summary[name]),flush=True)

if __name__=='__main__':main()
