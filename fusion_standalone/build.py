"""Freeze guarded_all and its local/HTTP runner into one portable Python script."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import textwrap
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main():
    files = {}
    sources = [
        'output/B题第一问/code/geometry.py',
        'output/B题第三问/code/geometry3.py',
        'output/B题第三问/code/controller.py',
        'output/交替点组实验/group_policy.py',
        'output/交替点组实验/geometry_groups.py',
        *['output/融合优化实验/' + name + '.py' for name in
          ('fusion_policy', 'routing_fusion', 'count_bound_policy', 'guarded_policy')],
    ]
    manifest = {}
    for source in sources:
        data = (ROOT / source).read_bytes()
        files[Path(source).name] = data
        manifest[source] = hashlib.sha256(data).hexdigest()
    # Only safe_bounds is needed; importing density otherwise imports evaluators.
    source = 'output/扫描点密度实验/density.py'
    raw = (ROOT / source).read_text(encoding='utf-8')
    node = next(n for n in ast.parse(raw).body if isinstance(n, ast.FunctionDef) and n.name == 'safe_bounds')
    files['density.py'] = ('import math\n\n' + ast.get_source_segment(raw, node) + '\n').encode()
    manifest[source] = hashlib.sha256((ROOT / source).read_bytes()).hexdigest()
    # Flat bundled imports replace repository-specific bootstrap path setup.
    for name in ('bootstrap_fusion.py', 'bootstrap_groups.py'):
        files[name] = b'from pathlib import Path\nHERE = Path(__file__).resolve().parent\n'
    sim = ROOT / 'output/B题第三问/simulator_v2/jammer_sim'
    for name in ('__init__', 'client', 'analysis', 'engine', 'scenario', 'protocol', 'server', 'report'):
        path = sim / (name + '.py')
        files['jammer_sim/' + path.name] = path.read_bytes()
        manifest[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    config = ROOT / 'output/B题第三问/results/selected_config.json'
    files['selected_config.json'] = config.read_bytes()
    manifest[str(config.relative_to(ROOT))] = hashlib.sha256(config.read_bytes()).hexdigest()
    files['standalone_runner.py'] = (HERE / 'runner.py').read_bytes()
    files['source_manifest.json'] = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 9, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    payload = archive.getvalue()
    loader = '''#!/usr/bin/env python3
"""第三问融合策略 guarded_all：单文件单局测试，不依赖原仓库。

Python 3.10+；依赖：python -m pip install numpy scipy shapely
本地测试：python b3_fusion_standalone.py --seed 42
检查环境：python b3_fusion_standalone.py --check
官方演练：python b3_fusion_standalone.py --backend official --robot-id 队号
内嵌源码由 fusion_standalone/build.py 生成；修改源码后重新打包。
"""
import base64
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import zipfile

PAYLOAD_SHA256 = {digest!r}
PAYLOAD = (
{encoded}
)


def main():
    sys.dont_write_bytecode = True
    payload = base64.b64decode(PAYLOAD)
    if hashlib.sha256(payload).hexdigest() != PAYLOAD_SHA256:
        raise RuntimeError('内嵌代码校验失败，请重新复制脚本。')
    with tempfile.TemporaryDirectory(prefix='b3_fusion_') as folder:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            archive.extractall(folder)
        sys.path.insert(0, folder)
        from standalone_runner import main as run
        return run(Path(__file__).resolve(), PAYLOAD_SHA256)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        print('\\n已中断；已产生的日志保留。', file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f'运行失败：{{type(exc).__name__}}: {{exc}}', file=sys.stderr)
        raise SystemExit(1)
'''
    encoded = '\n'.join('    ' + repr(line) for line in textwrap.wrap(base64.b64encode(payload).decode(), 100))
    target = ROOT / 'b3_fusion_standalone.py'
    target.write_text(loader.format(digest=hashlib.sha256(payload).hexdigest(), encoded=encoded), encoding='utf-8')
    print(f'{target} ({target.stat().st_size:,} bytes)')


if __name__ == '__main__':
    main()
