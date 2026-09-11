import bootstrap_active
from bootstrap_active import HERE,PROJECT
import hashlib,json,platform
from released_active import create_controller,recommendation
from run_stability import case
from jammer_sim.engine import Session
from experiments4 import DirectionalSession
from jammer_sim.client import Robot,LocalTransport

def main():
    out=HERE/'results';checks=[];runs=0
    policyhash=hashlib.sha256((HERE/'policies.py').read_bytes()).hexdigest()
    for mode in (3,4):
        selected=json.loads((out/f'q{mode}_selected.json').read_text());assert selected['policy_sha256']==policyhash
        assert selected['test_seen'] is False
        bystage={}
        for stage in ['smoke','dev','test','stress','cpu']:
            rows=json.loads((out/f'q{mode}_{stage}.json').read_text());design=json.loads((out/f'q{mode}_{stage}_design.json').read_text())
            assert len(rows)==len(design['jobs']) and all(r['valid'] for r in rows)
            assert design['hashes']['policies.py']==policyhash
            scene={}
            for r in rows:
                if r['seed'] in scene:assert scene[r['seed']]==r['scenario_sha256']
                scene[r['seed']]=r['scenario_sha256']
            bystage[stage]=set(scene);runs+=len(rows)
        for a in bystage:
            for b in bystage:
                if a!=b:assert not bystage[a]&bystage[b]
        rows=json.loads((out/f'q{mode}_test.json').read_text());variant=recommendation(mode)
        for n in (10,13,16):
            ref=min([r for r in rows if r['variant']==variant and r['n']==n],key=lambda r:r['seed'])
            scenario,directions=case(mode,n,ref['seed'],ref['layout'],ref['error'],ref['profile'])
            session=Session(scenario) if mode==3 else DirectionalSession(scenario,directions)
            events=[];robot=Robot(LocalTransport(session.dispatch),log=events.append)
            ctl=create_controller(mode,lambda path,args:robot.action(path,**args));r=ctl.run();ev=session.evaluation()
            req=[dict(path=e['path'],position=e['request'].get('position'),channel=e['request'].get('channel')) for e in events if e.get('kind')=='request']
            digest=hashlib.sha256(json.dumps(req,sort_keys=True).encode()).hexdigest()
            assert r['complete'] and ev['cleared_fraction']==1 and r['virtual_time_s']==ref['virtual_time_s']
            assert digest==ref['action_trace_sha256']
            checks.append(dict(mode=mode,n=n,seed=ref['seed'],variant=variant,trace_match=True,time_match=True,complete=True))
    # Prior policy/core files must remain byte-identical to the preceding release.
    prior=json.loads((PROJECT/'output/科研迁移稳定性实验/results/delivery_verification.json').read_text(encoding='utf-8-sig'))
    oldfiles=0
    for file,digest in prior['hashes'].items():
        if file.endswith('.py'):
            assert hashlib.sha256((PROJECT/file).read_bytes()).hexdigest()==digest,file
            oldfiles+=1
    hashes={str(p.relative_to(PROJECT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.rglob('*')
            if p.is_file() and p.suffix in ('.py','.md','.json','.csv','.png') and p.name!='delivery.json'}
    result=dict(passed=True,predefined_runs=runs,factory_replays=checks,previous_python_files_unchanged=oldfiles,
        separate_case_audit_replays=6,policy_frozen=True,stage_seeds_disjoint=True,python=platform.python_version(),hashes=hashes)
    (out/'delivery.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='hashes'},indent=2))

if __name__=='__main__':main()
