import sys, json, hashlib
from pathlib import Path
from collections import Counter
ROOT = next(p for p in Path(__file__).resolve().parents if (p/'b3_policy_lab/catalog.json').is_file())
sys.path.insert(0, str(ROOT))
import b3_policy_lab
from b3_policy_lab.run import source_hashes
from jammer_sim.analysis import read_jsonl, summarize_events

current = source_hashes()
rows = []
empty_runs = []
paths = list((ROOT/'第三问Policy体验/运行结果/official').rglob('summary.json'))
paths += list((ROOT/'output/B题第三问/official_runs').rglob('summary.json'))
paths += list((ROOT/'official_batch/results').glob('*/0*/summary.json'))
for path in sorted(paths):
    if 'selected_b4' in str(path): continue
    folder=path.parent
    if not (folder/'events.jsonl').exists(): continue
    summary=json.loads(path.read_text(encoding='utf-8'))
    run=json.loads((folder/'run.json').read_text(encoding='utf-8'))
    events=read_jsonl(folder/'events.jsonl')
    public=summarize_events(events)
    resp=[e for e in events if e['kind']=='response' and e['response'].get('accepted')]
    if not resp:
        print('NO_ACCEPTED_ACTIONS ' + str(folder.relative_to(ROOT)))
        empty_runs.append(dict(path=str(folder.relative_to(ROOT)),error=summary.get('error'),policy=summary.get('policy')))
        continue
    verification={}
    for name in ['verification.json','official_verification.json']:
        if (folder/name).exists(): verification=json.loads((folder/name).read_text(encoding='utf-8'))
    hashes=run.get('source_sha256',{})
    mismatches=[k for k,v in hashes.items() if k in current and current[k]!=v]
    row=dict(path=str(folder.relative_to(ROOT)), policy=summary.get('policy','legacy_controller'),
             cleared=public['cleared_count'], total=verification.get('official_total',summary.get('official_total')),
             average=summary.get('average_time_s'), virtual=public['virtual_time_s'],
             official_virtual=resp[-1]['response']['virtual_time_s'],
             counts=Counter(e['response'].get('measure_result') for e in resp if e['path']=='/measure'),
             cost=public['cost_seconds'], measurements=public['measurement_count'],
             passed_accounting=public['integrity_ok'], failures=public['failed_clear_count'],
             source_mismatches=mismatches, recipe=run.get('recipe'),
             signature=hashlib.sha256(json.dumps(run.get('recipe'),sort_keys=True).encode()).hexdigest(),
             first_ms=resp[0]['response'].get('real_timestamp_ms'),
             case=run.get('case_code',run.get('official_case_code')), issues=public['integrity_issues'])
    rows.append(row)
    print(json.dumps({k:v for k,v in row.items() if k not in ['recipe','signature','issues']},ensure_ascii=False))
out=ROOT/'output/B题第三问/官方与自建差异审查_20260911/evidence'
out.mkdir(exist_ok=True)
(out/'official_rows.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
(out/'empty_runs.json').write_text(json.dumps(empty_runs,ensure_ascii=False,indent=2),encoding='utf-8')
