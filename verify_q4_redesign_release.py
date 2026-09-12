"""Verify the observation-only release factory against frozen confirmation runs."""
from pathlib import Path
import json,hashlib
from released_q4_redesign import recommendation,create_controller,HERE
from run_stability import case
from experiments4 import DirectionalSession
from jammer_sim.client import Robot,LocalTransport
from jammer_sim.analysis import summarize_events,verify_evaluation

def main():
    choice=recommendation();rows=[json.loads(s) for s in (HERE/'results/test.jsonl').read_text(encoding='utf-8').splitlines()]
    refs=[]
    for n in (10,13,16):
        group=sorted((r for r in rows if r['variant']==choice and r['n']==n),key=lambda r:r['seed'])
        refs.extend([group[0],group[-1]])
    checks=[]
    for ref in refs:
        scenario,directions=case(4,ref['n'],ref['seed'],ref['layout'],ref['error'],ref['profile'])
        session=DirectionalSession(scenario,directions);events=[]
        robot=Robot(LocalTransport(session.dispatch),log=events.append,prefix='factory')
        ctl=create_controller(lambda path,args:robot.action(path,**args));result=ctl.run();evaluation=session.evaluation()
        summary=summarize_events(events);audit=verify_evaluation(summary,evaluation)
        assert result['complete'] and evaluation['cleared_fraction']==1 and summary['clean_exit'] and summary['integrity_ok'] and not summary['rejected_requests']
        assert audit['matches_truth_accounting'] and result['virtual_time_s']==ref['virtual_time_s']
        requests=[dict(path=e['path'],position=e['request'].get('position'),channel=e['request'].get('channel')) for e in events if e['kind']=='request']
        digest=hashlib.sha256(json.dumps(requests,sort_keys=True).encode()).hexdigest();assert digest==ref['action_trace_sha256']
        path=HERE/f'results/release_factory/{ref["seed"]}';path.mkdir(parents=True,exist_ok=True)
        (path/'events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events),encoding='utf-8')
        checks.append(dict(seed=ref['seed'],n=ref['n'],variant=choice,valid=True,virtual_time_s=result['virtual_time_s'],action_trace_sha256=digest,audit=audit))
    result=dict(valid=True,additional_runs=len(checks),cases=checks)
    (HERE/'results/release_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('Public factory matches frozen confirmation:',len(checks),'/',len(checks))

if __name__=='__main__':main()
