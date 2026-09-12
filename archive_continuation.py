"""Archive the frozen policy, design and evidence without newline drift."""
from pathlib import Path
import json,hashlib,zipfile
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/局部续策价值实验'
HELPERS=('analyze_continuation.py','verify_continuation.py','audit_continuation.py','archive_continuation.py','analyze_q4_transfer.py','run_continuation_model.py','plot_continuation_diagnostics.py')

def main():
    frozen=json.loads((HERE/'results/frozen.json').read_text(encoding='utf-8'));canonical={}
    with zipfile.ZipFile(HERE/'source_snapshot.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for relative,expected in frozen.items():
            data=(ROOT/relative).read_bytes();assert hashlib.sha256(data).hexdigest()==expected,relative
            canonical[relative]=hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest();z.writestr(relative,data)
    (HERE/'canonical_source_hashes.json').write_text(json.dumps(canonical,indent=2),encoding='utf-8')
    paths=[p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='delivery_manifest.json']
    paths += [ROOT/p for p in HELPERS]
    manifest={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    (HERE/'delivery_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print('Archived sources',len(frozen),'delivery files',len(manifest))

if __name__=='__main__':main()
