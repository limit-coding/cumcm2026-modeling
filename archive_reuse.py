"""Freeze source bytes and all research delivery evidence."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/续策计算复用实验'
HELPERS=('verify_reuse.py','analyze_reuse.py','audit_reuse.py','archive_reuse.py','run_reuse_model.py','profile_reuse.py','plot_reuse_profile.py','diagnose_reuse_statistics.py')

def main():
    frozen=json.loads((HERE/'results/frozen.json').read_text(encoding='utf-8'));canonical={}
    with zipfile.ZipFile(HERE/'source_snapshot.zip','w',zipfile.ZIP_DEFLATED) as z:
        for path,expected in frozen.items():
            data=(ROOT/path).read_bytes();assert hashlib.sha256(data).hexdigest()==expected,path
            canonical[path]=hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest();z.writestr(path,data)
    (HERE/'canonical_source_hashes.json').write_text(json.dumps(canonical,indent=2),encoding='utf-8')
    paths=[p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='delivery_manifest.json']
    paths += [ROOT/p for p in HELPERS]
    manifest={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    (HERE/'delivery_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print('Frozen sources',len(frozen),'delivery files',len(manifest))

if __name__=='__main__':main()
