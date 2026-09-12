"""Preserve frozen joint-sector sources and local evidence bytes."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/跨频道探针实验'
HELPERS=('analyze_cross.py','audit_cross.py','verify_cross_kernel.py','verify_cross_identity.py',
         'run_cross_model.py','diagnose_cross.py','review_cross_mechanism.py','archive_cross.py',
         'finalize_cross_docs.py','prepare_cross_experiment.py','prepare_cross_delivery.py','verify_cross_delivery.py',
         'analyze_q4_transfer.py')


def main():
    frozen=json.loads((HERE/'results/frozen.json').read_text(encoding='utf-8'));canonical={}
    with zipfile.ZipFile(HERE/'source_snapshot.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,expected in frozen.items():
            data=(ROOT/name).read_bytes();assert hashlib.sha256(data).hexdigest()==expected,name
            canonical[name]=hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest();z.writestr(name,data)
    (HERE/'canonical_source_hashes.json').write_text(json.dumps(canonical,indent=2),encoding='utf-8')
    paths=[p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='delivery_manifest.json']
    paths += [ROOT/p for p in HELPERS]
    manifest={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    (HERE/'delivery_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print('Archived sources',len(frozen),'delivery files',len(manifest))

if __name__=='__main__':main()
