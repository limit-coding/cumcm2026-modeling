"""Bounded integration checks, separate from the frozen count holdout."""
import argparse
from dataclasses import asdict
import gzip
import json
from pathlib import Path
import tempfile
from .benchmark import make_case, run_one, atomic_json, normalized_actions
from .backend import (recipes,decode_case,DirectionalV2,Robot,LocalTransport,Config,Locked,
                      Scenario,Target)

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    rules=[]
    for position,want in [((1000.,0.),'direction'),((1000.00001,0.),'no_signal'),((0.,1000.),'direction'),
                          ((-.001,100.),'no_signal'),((0.,5.),'near'),((-1.,0.),'no_signal'),((1.,0.),'near')]:
        scenario=Scenario(1,(Target(1,0.,0.,1000.),),fixture=True,error_model='zero')
        session=DirectionalV2(scenario,{1:0.});robot=Robot(LocalTransport(session.dispatch))
        robot.action('/enter')
        got=robot.action('/measure',position=dict(zip(('x','y'),position)),channel=1)['measure_result']
        assert got==want,(position,got,want)
        response=robot.action('/clear',position={'x':-20.,'y':0.},channel=1)
        assert response['clear_result']=='success'
        robot.action('/exit');rules.append(dict(position=position,expected=want,actual=got))
    nested=0
    for i in range(16):
        previous={};angles={}
        for n in range(10,17):
            case=make_case(759100+i,('uniform','boundary','clustered','minimum_radius')[i//4],
                           'smooth',('mixed','outward','inward','tangent')[i%4],n)
            scenario,directions=decode_case(json.loads(json.dumps(case)));current={t.channel:t for t in scenario.targets}
            assert len(current)==n and 0<sum(a is not None for a in directions.values())<n
            assert all(current[ch]==t and directions[ch]==angles[ch] for ch,t in previous.items())
            previous,angles=current,directions;nested+=1
    checks=[];recipe=recipes()[0]
    for n,layout,error,beam in [(10,'boundary','constant_negative','outward'),(16,'minimum_radius','hashed','tangent')]:
        case=make_case(759200+n,layout,error,beam,n)
        streams=[]
        for backend in ('local','http'):
            suite=a.out/f'n{n}_{backend}';(suite/'cases').mkdir(parents=True)
            atomic_json(suite/'cases/case.json',case)
            row=run_one(str(suite),recipe,'case',backend)
            assert row['passed'],row
            with gzip.open(suite/'runs'/recipe['id']/'case/trace.json.gz','rt') as f:data=json.load(f)
            streams.append(normalized_actions(data['truth']))
        assert streams[0]==streams[1],'HTTP/local action mismatch'
        scenario,directions=decode_case(json.loads(json.dumps(case)));truth=[]
        session=DirectionalV2(scenario,directions,audit=truth.append)
        robot=Robot(LocalTransport(session.dispatch),prefix='q4-benchmark')
        result=Locked(lambda path,args:robot.action(path,**args),Config(**recipe['config'])).run()
        assert result['complete'] and normalized_actions(truth)==streams[0],'Instrumentation changes frozen behavior'
        checks.append(dict(count=n,http_local_actions_equal=True,passive_telemetry_equal=True,actions=len(truth)))
    atomic_json(a.out/'checks.json',dict(rules=rules,nested_cases=nested,integration=checks))
    print('PASS: directional rules, 112 nested cases, two complete HTTP/local and frozen-controller action comparisons',flush=True)

if __name__=='__main__':main()
