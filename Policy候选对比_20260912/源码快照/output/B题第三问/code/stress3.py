"""Adversarial fixtures and real HTTP boundary test; evaluator owns all truth."""
from dataclasses import asdict
import json
import math
from pathlib import Path
import sys
import threading
import numpy as np

from experiments3 import ROOT
from controller import Controller,Config
from jammer_sim.scenario import Scenario,Target,generate,ERROR_MODELS
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport,HttpTransport
from jammer_sim.server import make_server


def fixture(kind,error):
    count=10 if kind%2 else 16
    targets=[]
    for i in range(count):
        theta=2*math.pi*i/count+math.pi/6
        if kind==0: # exact outer boundary, minimum reception
            x,y=1800*math.cos(theta),1800*math.sin(theta)
        elif kind==1: # radial line, strong triangulation degeneracy
            x,y=-1799+i*3598/(count-1),0.
        elif kind==2: # optical/near boundaries and co-located different channels
            x,y=[0.,5.,5.0001,19.9999,20.,20.0001,999.9999,1000.,1000.0001,1499.9999,1500.,1500.0001,1799.,-1800.,-20.,-5.][i],0.
        elif kind==3: # tiny cluster near edge
            x,y=1780+3*math.cos(theta),3*math.sin(theta)
        elif kind==4: # two separated clusters
            x,y=(-1 if i%2 else 1)*(1750+5*math.cos(theta)),5*math.sin(theta)
        elif kind==5: # all within optical range at start
            x,y=19.99*math.cos(theta),19.99*math.sin(theta)
        elif kind==6: # angular wrap near zero
            x,y=100+i*40,(-1 if i%2 else 1)*.001
        else: # around search circle boundary junctions
            t=(i%6)*math.pi/3+math.pi/6
            rad=1800 if i<6 else 1000.001
            x,y=rad*math.cos(t),rad*math.sin(t)
        targets.append(Target(i+1,x,y,1000. if kind!=6 else 1500.))
    return Scenario(9000+kind,tuple(targets),error,f'adversarial_{kind}')


def run(scenario,cfg,http=False):
    session=Session(scenario)
    server=None
    if http:
        server=make_server(session,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        transport=HttpTransport(f'http://127.0.0.1:{server.server_port}')
    else:
        transport=LocalTransport(session.dispatch)
    robot=Robot(transport)
    try:
        result=Controller(lambda p,args:robot.action(p,**args),cfg).run()
        result.update(session.evaluation())
        result['controller_complete']=result['complete']
        result.update(seed=scenario.seed,layout=scenario.layout,error_model=scenario.error_model,http=http)
        return result
    finally:
        if server:
            server.shutdown();server.server_close();thread.join()


if __name__=='__main__':
    cfg=Config(**json.loads((ROOT/'results/selected_config.json').read_text()))
    rows=[]
    for kind in range(8):
        for error in ERROR_MODELS:
            result=run(fixture(kind,error),cfg)
            rows.append(result)
            print(kind,error,result['complete'],result['cleared_fraction'],flush=True)
    (ROOT/'results/stress.json').write_text(json.dumps(rows,indent=2))
    scenario=generate(42001)
    local=run(scenario,cfg)
    http=run(scenario,cfg,http=True)
    assert local['complete'] and http['complete']
    assert local['virtual_time_s']==http['virtual_time_s']
    assert local['cleared_channels']==http['cleared_channels']
    (ROOT/'results/http_equivalence.json').write_text(json.dumps({'local':local,'http':http,'equivalent':True},indent=2))
