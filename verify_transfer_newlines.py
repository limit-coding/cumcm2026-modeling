"""Accept only Git newline normalization, reject other source modifications."""
from pathlib import Path
import tempfile,zipfile,json,hashlib
import released_transfer_model as release
HERE=release.HERE

def main():
    frozen=json.loads((HERE/'results/frozen.json').read_text(encoding='utf-8'))
    original_root=release.ROOT
    with tempfile.TemporaryDirectory(prefix='newline_check_',dir=HERE) as name:
        temporary=Path(name).resolve();assert temporary.parent==HERE.resolve()
        with zipfile.ZipFile(HERE/'source_snapshot.zip') as archive:
            for rel,expected in frozen.items():
                raw=archive.read(rel);assert hashlib.sha256(raw).hexdigest()==expected
                path=(temporary/rel).resolve();assert path.is_relative_to(temporary)
                path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw.replace(b'\r\n',b'\n'))
        try:
            release.ROOT=temporary
            assert release.recommendation()=='bounded'
            path=temporary/'output/B题第三问/code/controller.py'
            path.write_bytes(path.read_bytes()+b'\n# unintended content change\n')
            rejected=False
            try:release.recommendation()
            except RuntimeError:rejected=True
            assert rejected
        finally:release.ROOT=original_root
    assert release.recommendation()=='bounded'
    (HERE/'results/newline_verification.json').write_text(json.dumps(dict(valid=True,lf_checkout_accepted=True,non_newline_change_rejected=True,policy_runs=0),indent=2))
    print('LF checkout accepted; other content change rejected; original workspace unchanged')
if __name__=='__main__':main()
