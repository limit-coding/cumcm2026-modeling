"""Confirm the public factory reproduces the audited controller's actions."""
import bootstrap_fusion
from bootstrap_fusion import HERE
import json,hashlib
from released_policy import create_controller,recommendation
from jammer_sim.scenario import generate
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport

def main():
    out=HERE/'results';variant=recommendation()['default_variant']
    records=json.loads((out/'bound_test.json').read_text())+json.loads((out/'bound_regression.json').read_text())
    expected={(r['seed'],r['variant']):r for r in records};checks=[]
    for seed in (104000,104250,102250):
        ref=expected[(seed,variant)];scenario=generate(seed=seed,layout=ref['layout'],error_model=ref['error_model']);session=Session(scenario);events=[]
        robot=Robot(LocalTransport(session.dispatch),log=events.append,prefix='release-qa')
        ctl=create_controller(lambda path,fields:robot.action(path,**fields))
        result=ctl.run();ev=session.evaluation()
        requests=[dict(path=e['path'],position=e['request'].get('position'),channel=e['request'].get('channel')) for e in events if e.get('kind')=='request']
        digest=hashlib.sha256(json.dumps(requests,sort_keys=True).encode()).hexdigest()
        assert digest==ref['action_trace_sha256'] and result['complete'] and ev['cleared_fraction']==1
        assert abs(result['virtual_time_s']-ref['virtual_time_s'])<1e-7
        checks.append(dict(seed=seed,variant=variant,actions_match=True,virtual_time_match=True,cleared_fraction=ev['cleared_fraction']))
    (out/'release_factory_checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
    print(json.dumps(checks,indent=2))

if __name__=='__main__':main()
