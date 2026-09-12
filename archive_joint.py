"""Preserve frozen joint-sector sources and local evidence bytes."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/朝向联合记忆实验'
HELPERS=('analyze_joint.py','audit_joint.py','verify_joint_geometry.py','verify_joint_identity.py',
         'run_joint_model.py','diagnose_joint.py','plot_joint_geometry.py','archive_joint.py',
         'finalize_joint_docs.py','prepare_joint_experiment.py','verify_joint_delivery.py','analyze_q4_transfer.py')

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
