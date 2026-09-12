"""Independent factory replay and evidence consistency checks after freezing."""
import bootstrap_research
from bootstrap_research import HERE,PROJECT
import hashlib,json,platform
from collections import Counter
import numpy,scipy,shapely
from jammer_sim.engine import Session
from jammer_sim.client import Robot,LocalTransport
from experiments4 import DirectionalSession
from released_research import create_controller,recommendation
from run_stability import case,valid

def main():
    out=HERE/'results';checks=[];total=0
    decisions=json.loads((out/'final_decision.json').read_text(encoding='utf-8'))
    for mode in (3,4):
        selected=json.loads((out/f'q{mode}_selected.json').read_text(encoding='utf-8'))
        rows=json.loads((out/f'q{mode}_test.json').read_text(encoding='utf-8'))
        dev=json.loads((out/f'q{mode}_dev.json').read_text(encoding='utf-8'))
        assert not ({r['seed'] for r in rows}&{r['seed'] for r in dev})
        counts=Counter((r['variant'],r['n']) for r in rows)
        assert set(counts.values())=={100}
        assert len({(r['variant'],r['seed']) for r in rows})==len(rows)
        assert all(valid(r) and r['n']==r['total_targets']==r['cleared_count'] for r in rows)
        assert not selected['test_seen']
        policy_name=f'research_policy{mode}.py'
        assert selected['policy_hash'][policy_name]==hashlib.sha256((HERE/policy_name).read_bytes()).hexdigest()
        for seed in {r['seed'] for r in rows}:
            assert len({r['scenario_sha256'] for r in rows if r['seed']==seed})==1
        if mode==4:
            assert all(0<r['directed_count']<r['n'] for r in rows)
        for stage in ('smoke','dev','test','stress','cpu'):
            records=json.loads((out/f'q{mode}_{stage}.json').read_text(encoding='utf-8'))
            assert all(valid(r) for r in records)
            total+=len(records)
        final=recommendation(mode)
        refs=[r for r in rows if r['variant']==final]
        for n in (10,13,16):
            r=next(r for r in refs if r['n']==n and r['seed']%1000==0)
            scenario,directions=case(mode,n,r['seed'],r['layout'],r['error'],r['profile'])
            session=Session(scenario) if mode==3 else DirectionalSession(scenario,directions)
            events=[];robot=Robot(LocalTransport(session.dispatch),log=events.append,prefix='factory-proof')
            ctl=create_controller(mode,lambda path,args:robot.action(path,**args))
            result=ctl.run();ev=session.evaluation()
            requests=[dict(path=e['path'],position=e['request'].get('position'),channel=e['request'].get('channel'))
                      for e in events if e.get('kind')=='request']
            digest=hashlib.sha256(json.dumps(requests,sort_keys=True).encode()).hexdigest()
            assert digest==r['action_trace_sha256']
            assert result['complete'] and ev['cleared_fraction']==1
            assert abs(result['virtual_time_s']-r['virtual_time_s'])<1e-8
            checks.append(dict(mode=mode,n=n,seed=r['seed'],variant=final,trace_match=True,time_match=True,complete=True))
    geometry=json.loads((HERE/'rules_audit/results/geometry_verification.json').read_text())
    assert geometry['continuous_polygon_covered'] and geometry['paired_cut_max_truth_violation_m']==0
    files=list(HERE.glob('*.py'))+list(HERE.glob('*.md'))+list((HERE/'figures').glob('*.png'))
    files+=list(out.glob('q*.json'))+[out/'final_decision.json']
    for folder in ('融合优化实验','交替点组实验','扫描点密度实验','持续优化','B题第一问/code',
                   'B题第三问/code','B题第三问/simulator/jammer_sim','B题第四问/code'):
        files+=list((PROJECT/'output'/folder).glob('*.py'))
    verification=dict(passed=True,benchmark_runs=total,factory_replays=len(checks),factory_checks=checks,
                      hundred_cases_per_source_count=True,paired_hashes_match=True,policy_frozen_since_development=True,
                      python=platform.python_version(),numpy=numpy.__version__,scipy=scipy.__version__,shapely=shapely.__version__,
                      source='existing local synthetic engine, no official scores',
                      hashes={str(p.relative_to(PROJECT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (out/'delivery_verification.json').write_text(json.dumps(verification,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(dict(passed=True,benchmark_runs=total,factory_replays=len(checks),checks=checks),indent=2))

if __name__=='__main__':main()
