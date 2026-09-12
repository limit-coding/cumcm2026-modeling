from pathlib import Path
import hashlib
import json
import shutil
import zipfile

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'交付包'/'B3算法运行包'
DEST.mkdir(parents=True,exist_ok=True)


def put(src,relative):
    dst=DEST/relative
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dst)


def main():
    put(ROOT/'运行与复现说明.md','开始阅读.md')
    put(ROOT/'requirements.txt','requirements.txt')
    prefix=Path('output/B题第三问')
    for name in ['B题第三问_计算与算法报告.docx','B题第三问_计算与算法报告.pdf','B题第三问_计算与算法报告.md',
                 '运行与复现说明.md','requirements.txt']:
        put(ROOT/name,prefix/name)
    for folder,pattern in [('code','*.py'),('figures','*.png'),('results','*.json'),
                           ('simulator/jammer_sim','*.py'),('simulator/tests','*.py'),('simulator','*.md')]:
        for p in (ROOT/folder).glob(pattern):
            if p.name=='build_delivery3.py':continue
            put(p,prefix/p.relative_to(ROOT))
    for p in (ROOT/'results/runs').rglob('*'):
        if p.is_file() and p.suffix in ('.json','.jsonl') and p.parent.name.startswith(('selected_200','baseline_200')):
            put(p,prefix/p.relative_to(ROOT))
    put(ROOT.parent/'B题第一问/code/geometry.py','output/B题第一问/code/geometry.py')
    manifest={str(p.relative_to(DEST)):hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(DEST.rglob('*')) if p.is_file() and p.name!='MANIFEST.json'}
    (DEST/'MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    archive=ROOT/'B题第三问_算法与复现实验.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(DEST.rglob('*')):
            if p.is_file():z.write(p,Path(DEST.name)/p.relative_to(DEST))
    print(json.dumps(dict(archive=str(archive),files=len(manifest),bytes=archive.stat().st_size,
                         sha256=hashlib.sha256(archive.read_bytes()).hexdigest()),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
