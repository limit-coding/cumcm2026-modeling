"""Back up selected existing artifacts; does not build a competition submission."""
from pathlib import Path
import hashlib, json, zipfile
ROOT = Path(__file__).resolve().parents[1]
files = set()
def add(p):
    p = Path(p)
    if p.is_file() and not p.is_symlink(): files.add(p)
def tree(rel, suffixes=None, excluded=()):
    for p in (ROOT/rel).rglob('*'):
        parts = p.relative_to(ROOT/rel).parts
        if any(x in parts for x in ('__pycache__','.git','.venv','build','预览','截图原件') + tuple(excluded)): continue
        if p.name == '.DS_Store': continue
        if suffixes is None or p.suffix.lower() in suffixes: add(p)
text_ext={'.tex','.bib','.md','.json','.py','.txt','.cpp','.npz'}
for p in (ROOT/'最新论文').iterdir():
    if p.suffix in {'.tex','.bib','.md','.json'}: add(p)
add(ROOT/'最新论文/基于有界误差集与费用驱动主动探测的无线电干扰源快速定位与清除 (6).pdf')
for rel in ['AI使用材料_20260913','摘要替换文件','问题分析替换文件','问题三_评审修订_20260913','问题四_评审修订_20260913','问题三四_正式算法重写_20260913','Overleaf第三问直接替换']:
    tree('最新论文/'+rel, text_ext | {'.pdf','.png'})
for rel in ['检验评价核对材料','问题二核对材料','问题三核对材料','问题四核对材料']:
    tree('最新论文/'+rel, {'.py','.json','.md'}, ('修改前备份',))
tree('论文制图', text_ext | {'.pdf','.png','.svg','.html'}, ('补图_20260913 2',))
for q in ['第一问','第二问']:
    tree('output/B题'+q+'/code', text_ext)
    tree('output/B题'+q+'/results', {'.json','.npz'})
    for p in (ROOT/('output/B题'+q)).glob('*.md'): add(p)
tree('adaptive_learning/evidence_20260912', {'.json','.md'})
for base in ['adaptive_learning','q4_decision_safe']:
    for p in (ROOT/base).iterdir():
        if p.suffix in text_ext: add(p)
for name in ['analysis.json','audit.json','candidate.json','final_test.json','final_stress.json','environment.json','diagnostics.json','training_volume.json','worst_case_details.json']:
    add(ROOT/'q4_decision_safe/runs/study_20260912'/name)
# Preserve the earlier full paper project as a clearly dated source baseline.
tree('本地论文_Overleaf导入_20260912', text_ext | {'.cls','.bst','.sty','.pdf','.png','.svg'}, ('fonts',))
add(ROOT/'支撑材料整理清单_20260913.md')
manifest={'kind':'private research snapshot, not final competition submission','date':'2026-09-13','paper_status':'PDF (6) is a local backup only; user confirms a newer paper will be provided; final source pending','files':[]}
for p in sorted(files):
    data=p.read_bytes()
    manifest['files'].append({'path':p.relative_to(ROOT).as_posix(),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
name='Latest-Paper-Evidence-Snapshot-20260913.zip'
with zipfile.ZipFile(ROOT/'downloads'/name,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for row in manifest['files']: z.write(ROOT/row['path'], row['path'])
    z.writestr('SNAPSHOT_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
manifest['archive']=name
manifest['archive_bytes']=(ROOT/'downloads'/name).stat().st_size
manifest['archive_sha256']=hashlib.sha256((ROOT/'downloads'/name).read_bytes()).hexdigest()
(ROOT/'downloads/LATEST_SNAPSHOT_MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
(ROOT/'downloads'/f'{name}.sha256').write_text(f"{manifest['archive_sha256']}  {name}\n")
print(json.dumps({'files':len(files),'raw_bytes':sum(r['bytes'] for r in manifest['files']),'zip_bytes':manifest['archive_bytes']},indent=2))
