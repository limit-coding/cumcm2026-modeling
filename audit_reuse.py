"""Independently recalculate public-log fees; compare saved decision payloads."""
from pathlib import Path
import json,math
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/续策计算复用实验';OUT=HERE/'results'
def main():
    audits=[]
    for file in sorted(OUT.glob('q3_*/*/events.jsonl')):
        events=[json.loads(s) for s in file.read_text(encoding='utf-8').splitlines()]
        requests={};xy=(0.,0.);channel=1;accounting=0;accepted=0;measures=0;switches=0;clears=set();failed=0;clean_exit=False
        for e in events:
            if e['kind']=='request':requests[e['request']['request_id']]=e
            if e['kind']!='response':continue
            response=e['response'];assert e['http_status']==200 and response['accepted']
            request=requests[e['request_id']]['request'];path=e['path'];accepted+=1
            if 'position' in request:
                point=request['position'];q=(point['x'],point['y']);accounting+=round(math.dist(xy,q)/5.*1e6);xy=q
                if path=='/measure':
                    switch=int(channel!=request['channel']);accounting+=5_000_000+switch*1_000_000
                    measures+=1;switches+=switch;channel=request['channel']
                elif path=='/clear':
                    success=response['clear_result']=='success';accounting+=3_000_000+int(success)*2_000_000
                    if success:clears.add(request['channel'])
                    else:failed+=1
            assert abs(response['virtual_time_s']-accounting/1e6)<1e-7
            if path=='/exit':clean_exit=True
        summary=json.loads((file.parent/'summary.json').read_text(encoding='utf-8'))
        assert clean_exit and len(clears)==summary['n'] and accounting/1e6==summary['virtual_time_s']
        assert measures==summary['measure_count'] and switches==summary['switch_count'] and failed==summary['failed_clears']
        audits.append(dict(path=file.relative_to(HERE).as_posix(),accepted_actions=accepted,valid=True))
    result=dict(valid=True,scope='Saved per-count representative and historical full logs; other confirmation rows retain action hashes',
        files=len(audits),accepted_actions=sum(r['accepted_actions'] for r in audits),audits=audits)
    (OUT/'public_log_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    pairs=[]
    for file in sorted(OUT.glob('q3_*/*_original/decisions.jsonl')):
        seed=file.parent.name.split('_')[0]
        expected=file.read_text(encoding='utf-8').splitlines()
        for variant in ('lazy','memo','both'):
            other=file.parent.parent/(seed+'_'+variant)/'decisions.jsonl'
            if other.exists():
                actual=other.read_text(encoding='utf-8').splitlines()
                assert len(actual)==len(expected)
                assert all(json.loads(a)==json.loads(b) for a,b in zip(actual,expected)),str(other)
                pairs.append(dict(stage=file.parent.parent.name,seed=int(seed),variant=variant,decisions=len(actual)))
    (OUT/'decision_log_audit.json').write_text(json.dumps(dict(valid=True,pairs=pairs),indent=2),encoding='utf-8')
    print('Public logs',result['files'],'accepted actions',result['accepted_actions'],'decision pairs',len(pairs))
if __name__=='__main__':main()
