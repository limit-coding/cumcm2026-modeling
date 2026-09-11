"""Preserve exact frozen bytes; audit Git newline differences without editing code."""
from pathlib import Path
import json,hashlib,zipfile,subprocess,argparse
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/01_41机制迁移实验'

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--git',default='git');a=ap.parse_args()
    frozen=json.loads((HERE/'results/frozen.json').read_text(encoding='utf-8'))
    canonical={};raw={}
    for rel,expected in frozen.items():
        data=(ROOT/rel).read_bytes();assert hashlib.sha256(data).hexdigest()==expected
        raw[rel]=data;canonical[rel]=hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()
    with zipfile.ZipFile(HERE/'source_snapshot.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for rel,data in sorted(raw.items()):
            info=zipfile.ZipInfo(rel,date_time=(2026,9,12,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data)
    with zipfile.ZipFile(HERE/'source_snapshot.zip') as z:
        assert all(hashlib.sha256(z.read(rel)).hexdigest()==expected for rel,expected in frozen.items())
    (HERE/'canonical_source_hashes.json').write_text(json.dumps(canonical,indent=2),encoding='utf-8')
    output=subprocess.run([a.git,'cat-file','--batch'],cwd=ROOT,input=''.join(':'+p+'\n' for p in frozen).encode('utf-8'),stdout=subprocess.PIPE,check=True).stdout
    offset=0;differences=[]
    for rel,expected in frozen.items():
        end=output.index(b'\n',offset);size=int(output[offset:end].split()[-1]);data=output[end+1:end+1+size];offset=end+2+size
        assert hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()==canonical[rel],rel
        if hashlib.sha256(data).hexdigest()!=expected:differences.append(rel)
    result=dict(valid=True,frozen_files=len(frozen),newline_only_index_differences=differences,
        snapshot_sha256=hashlib.sha256((HERE/'source_snapshot.zip').read_bytes()).hexdigest())
    (HERE/'results/archive_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(dict(valid=True,frozen_files=len(frozen),newline_only_differences=len(differences))))
if __name__=='__main__':main()
