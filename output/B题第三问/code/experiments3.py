"""Evaluator: synthetic truth lives here, never in the controller."""
from pathlib import Path
import argparse
from dataclasses import asdict
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'simulator'))
from jammer_sim.scenario import generate
from jammer_sim.engine import Session
from jammer_sim.client import Robot, LocalTransport, JsonlWriter
from controller import Controller, Config


def run_one(job):
    seed,layout,error,config,keep = job
    scenario = generate(seed=seed,layout=layout,error_model=error)
    audits = []
    session = Session(scenario,audit=audits.append)
    events,decisions=[],[]
    robot = Robot(LocalTransport(session.dispatch),log=events.append,prefix=f'case-{seed}')
    controller = Controller(lambda path,args:robot.action(path,**args),Config(**config),decisions.append)
    result = controller.run()
    evaluation = session.evaluation()
    result.update(seed=seed,layout=layout,error_model=error,source='synthetic_not_official',
                  total_targets=evaluation['total_targets'],cleared_fraction=evaluation['cleared_fraction'],
                  cost_seconds=evaluation['cost_seconds'])
    recomputed = result['move_m']/5+result['measure_count']*5+result['switch_count']+result['cleared_count']*5+result['failed_clears']*3
    result['time_accounting_error_s'] = abs(recomputed-result['virtual_time_s'])
    result['evaluator_agrees'] = (result['cleared_count']==evaluation['cleared_count'] and
                                 abs(result['virtual_time_s']-evaluation['virtual_time_s'])<1e-7)
    # Clairvoyant relaxation used only by evaluator: open visit path >= MST.
    xyz=np.array([[0.,0.]]+[[t.x,t.y] for t in scenario.targets])
    radius=np.array([0.]+[20.]*len(scenario.targets))
    distances=np.maximum(0.,np.linalg.norm(xyz[:,None,:]-xyz[None,:,:],axis=2)-radius[:,None]-radius[None,:])
    used={0}; mst=0.
    while len(used)<len(xyz):
        edge=min((distances[i,j],j) for i in used for j in range(len(xyz)) if j not in used)
        mst+=edge[0];used.add(edge[1])
    result['clairvoyant_lower_bound_s']=mst/5+5*len(scenario.targets)
    if keep:
        path=ROOT/'results'/'runs'/keep
        path.mkdir(parents=True,exist_ok=True)
        scenario.save(path/'scenario.json')
        for name,data in [('summary',result),('evaluation',evaluation)]:
            (path/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
        for name,data in [('events',events),('decisions',decisions),('evaluator_audit',audits)]:
            (path/f'{name}.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in data))
    return result


def suite(jobs,filename,workers=4):
    rows=[]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for row in pool.map(run_one,jobs):
            rows.append(row)
            print(json.dumps({k:row[k] for k in ['seed','layout','error_model','complete','cleared_fraction','average_time_s','program_time_s']}) ,flush=True)
            (ROOT/'results'/filename).write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--layout',default='uniform')
    p.add_argument('--error',default='smooth')
    p.add_argument('--local',default=None)
    p.add_argument('--policy',default=None)
    p.add_argument('--keep',default='smoke')
    a=p.parse_args()
    selected=ROOT/'results/selected_config.json'
    config=json.loads(selected.read_text()) if selected.exists() else asdict(Config())
    if a.policy is not None:config['policy']=a.policy
    if a.local is not None:config['local']=a.local
    print(json.dumps(run_one((a.seed,a.layout,a.error,config,a.keep)),ensure_ascii=False,indent=2))
