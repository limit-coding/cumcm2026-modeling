#!/usr/bin/env bash
set -euo pipefail
cd /mnt/sdg/lc/home/b3-policy-benchmark-yisjGw
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
root=runs/count_balanced_200
mkdir -p "$root"
for count in 10 11 12 13 14 15 16; do
  suite="$root/n$count"
  .venv/bin/python -B -m b3_benchmark.benchmark --suite "$suite" --seed-start 732001 --seed-count 10 --target-count "$count" --workers 32
  .venv/bin/python -B -m b3_benchmark.audit "$suite" --workers 24
  .venv/bin/python -B -m b3_benchmark.report "$suite" --no-charts
done
.venv/bin/python - <<'PY'
from pathlib import Path
import hashlib, json, tarfile
root=Path('runs/count_balanced_200')
with tarfile.open(root/'count_results.tar.gz', 'w:gz') as archive:
    for path in sorted(root.rglob('*')):
        rel=path.relative_to(root)
        if not path.is_file() or 'runs' in rel.parts or path.name.endswith(('.lock','.log','.pid','.tar.gz')):
            continue
        archive.add(path,arcname=str(rel))
path=root/'count_results.tar.gz'
(root/'package_sha256.txt').write_text(hashlib.sha256(path.read_bytes()).hexdigest()+'\n')
assert all(json.loads((root/f'n{n}/audit.json').read_text())['passed']==8600 for n in range(10,17))
(root/'pipeline_complete.txt').write_text('complete\n')
PY
