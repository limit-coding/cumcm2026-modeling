"""Exercise the real public factory, then independently recompute event costs."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/01_41机制迁移实验'
sys.path.insert(0,str(HERE))
import bootstrap_transfer
from released_transfer_model import recommendation,create_controller
from run_stability import case
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport
from jammer_sim.analysis import summarize_events,verify_evaluation

def main():
    variant=recommendation()
    rows=[json.loads(s) for s in (HERE/'results/test.jsonl').read_text(encoding='utf-8').splitlines()]
    selected=[]
    for n in (10,13,16):
        group=sorted((r for r in rows if r['variant']==variant and r['n']==n),key=lambda r:r['seed'])
        selected += [group[0],group[-1]]
    evidence=[]
    for ref in selected:
        scenario,directions=case(3,ref['n'],ref['seed'],ref['layout'],ref['error'],0)
        events=[];decisions=[];session=Session(scenario)
        robot=Robot(LocalTransport(session.dispatch),log=events.append,prefix='factory')
        ctl=create_controller(lambda path,args:robot.action(path,**args),decisions.append)
        result=ctl.run();evaluation=session.evaluation();public=summarize_events(events)
        check=verify_evaluation(public,evaluation)
        assert result['complete'] and evaluation['cleared_fraction']==1 and public['clean_exit'] and public['integrity_ok'] and not public['rejected_requests']
        assert check['matches_truth_accounting'] and result['virtual_time_s']==ref['virtual_time_s']
        requests=[dict(path=e['path'],position=e['request'].get('position'),channel=e['request'].get('channel')) for e in events if e['kind']=='request']
        digest=hashlib.sha256(json.dumps(requests,sort_keys=True).encode()).hexdigest()
        assert digest==ref['action_trace_sha256']
        path=HERE/f'results/release_factory/{ref["seed"]}';path.mkdir(parents=True,exist_ok=True)
        (path/'events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events),encoding='utf-8')
        record=dict(seed=ref['seed'],n=ref['n'],variant=variant,valid=True,virtual_time_s=result['virtual_time_s'],action_trace_sha256=digest,independent_audit=check)
        evidence.append(record)
    result=dict(valid=True,additional_runs=len(evidence),cases=evidence)
    (HERE/'results/release_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
