"""Check the submission payload without network or policy execution."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'MANIFEST.json').read_text(encoding='utf-8'))
for name, expected in manifest['files'].items():
    assert hashlib.sha256((root/name).read_bytes()).hexdigest()==expected, name
logs=list((root/'official_logs').glob('*.jlog'))
assert len(logs)==6
runs=json.loads((root/'results/results.json').read_text(encoding='utf-8'))
assert sorted((r['question'],r['index']) for r in runs)==[(q,i) for q in (3,4) for i in (1,2,3)]
for r in runs:
    assert hashlib.sha256((root/'official_logs'/r['encrypted_log']).read_bytes()).hexdigest()==r['sha256']
print('Verified',len(manifest['files']),'files and six original official logs.')
