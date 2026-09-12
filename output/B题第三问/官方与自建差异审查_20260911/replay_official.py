import sys,json,math,subprocess,hashlib
from pathlib import Path
ROOT = next(p for p in Path(__file__).resolve().parents if (p/'b3_policy_lab/catalog.json').is_file())
sys.path.insert(0,str(ROOT))
from b3_policy_lab.catalog import build,get

def worker(relative):
    folder=ROOT/relative
    metadata=json.loads((folder/'run.json').read_text(encoding='utf-8'))
    events=[json.loads(s) for s in (folder/'events.jsonl').read_text(encoding='utf-8').splitlines()]
    requests={e['request']['request_id']:e for e in events if e['kind']=='request'}
    actions=[];seen=set()
    for e in events:
        if e['kind']=='response' and e['response'].get('accepted') and e['request_id'] not in seen:
            seen.add(e['request_id']);q=requests[e['request_id']]
            actions.append((q['path'],q['request'],e['response']))
    class RecordedRobot:
        index=0
        max_position_difference=0.
        def action(self,path,**fields):
            if self.index>=len(actions): raise AssertionError('extra action')
            expected,request,response=actions[self.index]
            if path!=expected: raise AssertionError(f'action {self.index}: {path} != {expected}')
            if path in ('/measure','/clear'):
                if fields['channel']!=request['channel']: raise AssertionError(f'channel diverged at {self.index}')
                d=math.hypot(fields['position']['x']-request['position']['x'],fields['position']['y']-request['position']['y'])
                self.max_position_difference=max(d,self.max_position_difference)
                if d>1e-6: raise AssertionError(f'position diverged at {self.index}: {d}m')
            self.index+=1
            return dict(response)
    robot=RecordedRobot()
    recipe=get(metadata['policy'])
    assert recipe==metadata['recipe'], 'current recipe differs'
    result=build(recipe,robot,lambda _:None).run()
    assert robot.index==len(actions),'unused recorded actions'
    assert result['complete']
    return dict(path=relative,policy=metadata['policy'],passed=True,actions=robot.index,
                max_position_difference_m=robot.max_position_difference)

if len(sys.argv)>1:
    try: print(json.dumps(worker(sys.argv[1]),ensure_ascii=False))
    except Exception as exc:
        print(json.dumps(dict(path=sys.argv[1],passed=False,error=repr(exc)),ensure_ascii=False));sys.exit(1)
else:
    rows=json.loads((ROOT/'output/B题第三问/官方与自建差异审查_20260911/evidence/official_rows.json').read_text(encoding='utf-8'))
    selected=[r for r in rows if r['policy'] in ('frozen','active_b_cost','github_guarded_all') and r['first_ms']>=1789134600000]
    results=[]
    for row in selected:
        p=subprocess.run([sys.executable,'-B','-X','utf8',__file__,row['path']],capture_output=True,text=True,encoding='utf-8',timeout=120)
        print(p.stdout.strip(),flush=True)
        if p.stderr: print(p.stderr,flush=True)
        results.append(json.loads(p.stdout))
    (ROOT/'output/B题第三问/官方与自建差异审查_20260911/evidence/transcript_replay.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print('TOTAL',len(results),'PASSED',sum(r['passed'] for r in results),flush=True)
