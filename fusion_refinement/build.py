"""Package the selected near variant on top of the unchanged released bundle."""
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import textwrap
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))


def main():
    import b3_fusion_standalone as original
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(original.PAYLOAD))) as z:
        files = {name:z.read(name) for name in z.namelist()}
    manifest = json.loads(files['source_manifest.json'])
    for name, digest in manifest.items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest, name
    files['compact_policy.py'] = (HERE/'compact_policy.py').read_bytes()
    runner = files['standalone_runner.py'].decode()
    runner = runner.replace('from guarded_policy import GuardedFusion', 'from compact_policy import CompactFusion')
    runner = runner.replace('GuardedFusion(', 'CompactFusion(')
    runner = runner.replace('guarded_all', 'compact_near').replace('最终融合版（独立测试）','融合改进版（近程扫描）')
    runner = runner.replace("script_path.parent/'fusion_runs'", "script_path.parent/'fusion_compact_runs'")
    (HERE/'runner_compact.py').write_text(runner)
    files['standalone_runner.py'] = runner.encode()
    for name in ('compact_policy.py','runner_compact.py'):
        manifest['fusion_refinement/'+name] = hashlib.sha256((HERE/name).read_bytes()).hexdigest()
    files['source_manifest.json'] = json.dumps(manifest,ensure_ascii=False,indent=2).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(files.items()):
            info = zipfile.ZipInfo(name,date_time=(2026,9,12,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,data)
    payload = buffer.getvalue()
    # Reuse the tested loader; only the documented name and payload change.
    loader = (ROOT/'b3_fusion_standalone.py').read_text()
    start = loader.index('PAYLOAD_SHA256 = ')
    end = loader.index('\n\n\ndef main():',start)
    encoded = '\n'.join('    '+repr(s) for s in textwrap.wrap(base64.b64encode(payload).decode(),100))
    loader = loader[:start]+f'PAYLOAD_SHA256 = {hashlib.sha256(payload).hexdigest()!r}\nPAYLOAD = (\n{encoded}\n)'+loader[end:]
    loader = loader.replace('guarded_all','compact_near').replace('b3_fusion_standalone.py','b3_fusion_compact.py').replace('fusion_standalone/build.py','fusion_refinement/build.py')
    target = ROOT/'b3_fusion_compact.py'
    target.write_text(loader)
    launcher = (ROOT/'启动第三问融合策略.command').read_text()
    launcher = launcher.replace('guarded_all','compact_near').replace('b3_fusion_standalone.py','b3_fusion_compact.py').replace('fusion_runs','fusion_compact_runs').replace('第三问融合策略','第三问融合改进版')
    path = ROOT/'启动第三问融合改进版.command'
    path.write_text(launcher)
    path.chmod(0o755)
    print(target)


if __name__=='__main__':
    main()
