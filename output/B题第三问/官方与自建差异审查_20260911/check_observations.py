import sys,json,hashlib,zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from shapely.geometry import Point,Polygon
ROOT = next(p for p in Path(__file__).resolve().parents if (p/'b3_policy_lab/catalog.json').is_file())
sys.path.insert(0,str(ROOT))
import b3_policy_lab
from geometry3 import disk_outer,observe
OUT=ROOT/'output/B题第三问/官方与自建差异审查_20260911/evidence'
rows=json.loads((OUT/'official_rows.json').read_text(encoding='utf-8'))
checks=[]
for row in rows:
    events=[json.loads(s) for s in (ROOT/row['path']/'events.jsonl').read_text(encoding='utf-8').splitlines()]
    requests={e['request']['request_id']:e for e in events if e['kind']=='request'}
    candidates={};cleared=set();constraints=0;seen=set();issues=[]
    for e in events:
        if e['kind']!='response' or not e['response'].get('accepted') or e['request_id'] in seen: continue
        seen.add(e['request_id']);q=requests[e['request_id']]['request'];path=e['path'];response=e['response']
        if path not in ('/measure','/clear'):continue
        ch=q['channel'];p=np.array([q['position']['x'],q['position']['y']])
        if ch in cleared:continue
        region=candidates.get(ch,Polygon(disk_outer([0,0],1800)))
        if path=='/measure':
            kind=response['measure_result']
            if kind=='direction':
                region=region.intersection(Polygon(observe(disk_outer([0,0],1800),p,response['svd_deg'])))
            elif kind=='near':region=region.intersection(Polygon(disk_outer(p,5)))
            elif kind=='no_signal':region=region.difference(Point(*p).buffer(999.999,quad_segs=256))
        elif response['clear_result']=='success':
            region=region.intersection(Polygon(disk_outer(p,20)));cleared.add(ch)
        else:region=region.difference(Point(*p).buffer(19.999,quad_segs=256))
        candidates[ch]=region;constraints+=1
    for ch in cleared:
        if candidates[ch].is_empty:issues.append(ch)
    checks.append(dict(path=row['path'],cleared_targets=len(cleared),constraints=constraints,
                       feasible_cleared_targets=len(cleared)-len(issues),inconsistent_channels=issues))
result=dict(note='Outer feasible sets test necessary geometric constraints, not exact hidden target reconstruction or fixed-radius/shared-error existence.',
            runs=checks, cleared_targets=sum(r['cleared_targets'] for r in checks),
            feasible_targets=sum(r['feasible_cleared_targets'] for r in checks))
result['engine_files_equal']={name:(ROOT/'output/B题第三问/simulator/jammer_sim'/name).read_bytes()==(ROOT/'output/B题第三问/simulator_v2/jammer_sim'/name).read_bytes() for name in ['engine.py','scenario.py','client.py','protocol.py']}
ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
excerpts={}
for path in (ROOT/'CUMCM2026Problems/B题/附件').glob('*.docx'):
    with zipfile.ZipFile(path) as archive:doc=ET.fromstring(archive.read('word/document.xml'))
    paragraphs=[''.join(n.text or '' for n in p.findall('.//w:t',ns)) for p in doc.findall('.//w:p',ns)]
    excerpts[path.name]=[s for s in paragraphs if any(k in s for k in ['误差','接收半径','切换','虚拟时','初始位置'])]
(OUT/'rule_excerpts.json').write_text(json.dumps(excerpts,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'observation_check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='runs'},ensure_ascii=False))
print('Rule excerpts saved to rule_excerpts.json')
