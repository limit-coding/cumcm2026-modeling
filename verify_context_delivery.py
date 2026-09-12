"""Check archived experiment bytes, defaults, and optionally the staged copies."""
from pathlib import Path
import argparse,hashlib,json,shutil,subprocess,sys,zipfile
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/全程续行探针实验'
GIT=shutil.which('git') or str(Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/native/git/cmd/git.exe')

def sha(data):return hashlib.sha256(data).hexdigest()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--staged',action='store_true');a=ap.parse_args()
    manifest=json.loads((HERE/'delivery_manifest.json').read_text(encoding='utf-8'))
    frozen=json.loads((HERE/'results/frozen.json').read_text(encoding='utf-8'))
    with zipfile.ZipFile(HERE/'source_snapshot.zip') as z:
        for name,expected in frozen.items():
            assert sha((ROOT/name).read_bytes())==expected and sha(z.read(name))==expected,name
    for name,expected in manifest.items():assert sha((ROOT/name).read_bytes())==expected,name
    assert sha((HERE/'support/assumption_checks.py').read_bytes())==json.loads((HERE/'results/statistical_diagnostics.json').read_text())['helper_sha256']
    assert sha((ROOT/'releases/B3-B4-Verified-20260912-v4.zip').read_bytes())=='353f9e52e36ddcfb3eab517506b7240573849f445930226de59106db1808160f'
    for module,expected in (('released_transfer_model','bounded'),('released_q4_redesign','exact')):
        result=subprocess.check_output([sys.executable,'-X','utf8','-c',f'from {module} import recommendation; print(recommendation())'],cwd=ROOT,text=True,encoding='utf-8').strip()
        assert result==expected,(module,result)
    result=subprocess.check_output([sys.executable,'-X','utf8','run_context_model.py','--check'],cwd=ROOT,text=True,encoding='utf-8').strip()
    assert result.endswith('base'),result
    checked=0
    if a.staged:
        paths=list(manifest)+['output/全程续行探针实验/delivery_manifest.json','README.md','.gitattributes']
        payload=''.join(':'+p+'\n' for p in paths).encode('utf-8')
        data=subprocess.check_output([GIT,'cat-file','--batch'],input=payload,cwd=ROOT)
        offset=0
        for path in paths:
            end=data.index(b'\n',offset);header=data[offset:end].split();assert header[1]==b'blob',path
            length=int(header[2]);content=data[end+1:end+1+length];offset=end+length+2
            # Root documentation may use checkout line-ending conversion; research bytes must be exact.
            local=(ROOT/path).read_bytes()
            if path in ('README.md','.gitattributes'):assert content.replace(b'\r\n',b'\n')==local.replace(b'\r\n',b'\n'),path
            else:assert content==local,path
            checked+=1
        assert offset==len(data)
    print(json.dumps(dict(valid=True,frozen_sources=len(frozen),delivery_files=len(manifest),staged_files=checked,defaults=['bounded','exact'],v4_unchanged=True)))

if __name__=='__main__':main()
