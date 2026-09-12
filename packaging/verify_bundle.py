"""Verify a locally built bundle and replay both released comparisons."""
from pathlib import Path
import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import tempfile
import zipfile


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('bundle', type=Path)
    args = ap.parse_args()
    package = args.bundle.resolve()
    target = Path(tempfile.mkdtemp(prefix='b3-b4-package-qa-')).resolve()
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
        for member in archive.namelist():
            assert (target/member).resolve().is_relative_to(target)
        archive.extractall(target)
    root = target/package.stem
    manifest = json.loads((root/'MANIFEST.json').read_text(encoding='utf-8'))
    for name, expected in manifest['files'].items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == expected, name
    for directory in ('路线边际价值实验', '局部续策价值实验', '续策计算复用实验', '测向残差预测实验',
                      '朝向分区外包实验', '朝向联合记忆实验', '分支预测探针实验', '全程续行探针实验', '跨频道探针实验'):
        folder = root/'output'/directory
        if not folder.exists():
            continue
        for name in ('delivery_manifest.json', 'results/frozen.json'):
            for path, expected in json.loads((folder/name).read_text(encoding='utf-8')).items():
                assert hashlib.sha256((root/path).read_bytes()).hexdigest() == expected, path
    commands = [
        ['launch.py', '--check'],
        ['launch.py', '--mode', '3', '--compare'],
        ['launch.py', '--mode', '4', '--compare'],
        ['launch.py', '--mode', '3'],
        ['launch.py', '--mode', '4'],
    ]
    if (root/'run_continuation_model.py').exists():
        commands.append(['run_continuation_model.py', '--strategy', 'd2_50', '--seed', '42', '--count', '13'])
    if (root/'run_reuse_model.py').exists():
        commands.extend([
            ['run_reuse_model.py', '--check'],
            ['run_reuse_model.py', '--strategy', 'original', '--seed', '42', '--count', '13'],
            ['run_reuse_model.py', '--strategy', 'recommended', '--seed', '42', '--count', '13'],
        ])
    if (root/'run_history_model.py').exists():
        commands.extend([
            ['run_history_model.py', '--check'],
            ['run_history_model.py', '--strategy', 'recommended', '--seed', '42', '--count', '13'],
            ['run_history_model.py', '--strategy', 'local_50', '--seed', '42', '--count', '13'],
        ])
    checks = []
    for script in ('run_orientation_model.py','run_joint_model.py','run_probe_model.py','run_context_model.py','run_cross_model.py'):
        if (root/script).exists():commands.append([script,'--check'])
    if (root/'run_cross_model.py').exists():
        commands.extend([
            ['run_cross_model.py','--strategy','base','--seed','42','--count','13'],
            ['run_cross_model.py','--strategy','j1_w100','--seed','42','--count','13'],
            ['launch.py','--mode','4','--candidate','--seed','42','--count','13'],
        ])
    for command in commands:
        result = subprocess.run([sys.executable, '-X', 'utf8', *command], cwd=root,
                                capture_output=True, text=True, encoding='utf-8')
        checks.append(dict(args=command, exit_code=result.returncode,
                           stdout=result.stdout.replace(str(root), '<extracted_bundle>'),
                           stderr=result.stderr.replace(str(root), '<extracted_bundle>')))
        print('CHECK', command, 'exit', result.returncode, flush=True)
        if result.returncode:
            raise RuntimeError(result.stdout+'\n'+result.stderr)
        if command[0] == 'launch.py' and '--mode' in command and '--candidate' not in command:
            rows = [json.JSONDecoder().raw_decode(result.stdout[m.start():])[0]
                    for m in re.finditer(r'^\{', result.stdout, re.MULTILINE)]
            mode = command[command.index('--mode') + 1]
            variants = {'3': ['h000', 'bounded'], '4': ['base', 'exact']}[mode]
            expected = variants if '--compare' in command else variants[-1:]
            assert [r['variant'] for r in rows] == expected, command
            assert all(r['valid'] and r['cleared_count'] == r['n'] == 13 and r['seed'] == 42
                       for r in rows), command
    if manifest.get('channel') == 'stable':
        command = ['launch.py', '--mode', '4', '--candidate']
        result = subprocess.run([sys.executable, '-X', 'utf8', *command], cwd=root,
                                capture_output=True, text=True, encoding='utf-8')
        assert result.returncode == 2 and 'unrecognized arguments: --candidate' in result.stderr
        checks.append(dict(args=command, exit_code=result.returncode, expected_exit_code=2,
                           passed=True, stdout=result.stdout, stderr=result.stderr))
        print('CHECK stable candidate option rejected as expected', flush=True)
    if (root/'run_reuse_model.py').exists():
        replay_checks = [c for c in checks if c['args'][0] == 'run_reuse_model.py' and '--strategy' in c['args']]
        original, optimized = [json.JSONDecoder().raw_decode(c['stdout'])[0] for c in replay_checks]
        for field in ('action_trace_sha256', 'virtual_time_s', 'cleared_count', 'valid'):
            assert original[field] == optimized[field], field
        assert original['valid'] and optimized['variant'] == 'both'
    if (root/'run_history_model.py').exists():
        replays = [json.JSONDecoder().raw_decode(c['stdout'])[0] for c in checks
                   if c['args'][0] == 'run_history_model.py' and '--strategy' in c['args']]
        # The history experiment calls its unchanged bounded control 'baseline'.
        assert [r['variant'] for r in replays] == ['baseline', 'local_50']
        assert all(r['valid'] and r['cleared_count'] == 13 for r in replays)
    if (root/'run_cross_model.py').exists():
        replays=[json.JSONDecoder().raw_decode(c['stdout'])[0] for c in checks
                 if c['args'][0]=='run_cross_model.py' and '--strategy' in c['args']]
        launched=json.JSONDecoder().raw_decode(next(c['stdout'] for c in checks if '--candidate' in c['args']))[0]
        assert [r['variant'] for r in replays]==['base','j1_w100']
        assert all(r['valid'] and r['cleared_count']==13 for r in replays)
        for field in ('action_trace_sha256','virtual_time_s','cleared_count','valid'):
            assert launched[field]==replays[1][field],field
    report = dict(package=package.name, sha256=hashlib.sha256(package.read_bytes()).hexdigest(),
                  source_commit=manifest['source_commit'], files=len(manifest['files']),
                  python=sys.version, platform=platform.system(), macos_tested=False, checks=checks)
    destination = package.with_suffix('.validation.json')
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Validation saved:', destination)


if __name__ == '__main__':
    main()
