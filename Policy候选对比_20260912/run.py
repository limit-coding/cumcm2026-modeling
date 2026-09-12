"""Eight frozen candidates, shared scenarios, separate policy processes."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
import webbrowser

HERE = Path(__file__).resolve().parent
RUNTIME = HERE / '源码快照'
CANDIDATES = {
    'q3_01': (3, '01 Baseline', 'frozen'),
    'q3_41': (3, '41 Policy B', 'active_b_cost'),
    'q3_fusion': (3, '学长融合 guarded_all', 'b3_fusion_standalone.py'),
    'q3_fusion_new': (3, '新融合 compact_near', 'b3_fusion_compact.py'),
    'q4_01': (4, '01 Baseline', 'baseline'),
    'q4_07ab': (4, '07A（实际为07 AB）', 'ab'),
    'q4_combo': (4, '学长 Combo', 'github'),
    'q4_combo_plus': (4, 'Combo+（Combo35）', 'github_plus'),
}


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_sources():
    expected = json.loads((HERE/'源码指纹.json').read_text(encoding='utf-8'))
    changed = [name for name, sha in expected.items()
               if not (RUNTIME/name).is_file() or digest(RUNTIME/name) != sha]
    if changed:
        raise RuntimeError('冻结源码发生变化，请另建版本后测试：' + ', '.join(changed))
    return len(expected)


def child(*args):
    return subprocess.run([sys.executable, '-B', '-X', 'utf8', str(HERE/'run.py'), *map(str, args)],
                          cwd=HERE, check=False).returncode


def worker(args):
    sys.path.insert(0, str(RUNTIME))
    sys.path.insert(0, str(HERE/'adapters'))
    if args.prepare:
        if args.question == 3:
            import b3_policy_lab
            from jammer_sim.scenario import generate
            generate(seed=args.seed, count=args.count, layout=args.layout,
                     error_model=args.error).save(args.scenario)
        else:
            from cases_q4 import make_case
            save(args.scenario, make_case(args.seed, args.layout, args.error, args.beam, args.count))
        return 0
    question, label, key = CANDIDATES[args.policy]
    if question == 3 and args.policy in ('q3_01', 'q3_41'):
        from b3_policy_lab.catalog import get, build
        from b3_policy_lab.run import execute
        from jammer_sim.client import Robot, HttpTransport
        from jammer_sim.scenario import Scenario
        if args.check:
            build(get(key), Robot(HttpTransport('http://127.0.0.1:1')), lambda row: None)
            print('构造通过：' + label)
            return 0
        summary = execute(get(key), args.out, scenario=Scenario.load(args.scenario))
        return 0 if summary['passed'] else 1
    if question == 3:
        command = [sys.executable, '-B', str(RUNTIME/key)]
        command += ['--check'] if args.check else [
            '--scenario', str(args.scenario), '--output-dir', str(args.out), '--no-open']
        return subprocess.run(command, cwd=HERE, check=False).returncode
    if args.check:
        from b4_policy_benchmark.backend import Config, Locked, VARIANTS, recipes, Robot, HttpTransport
        parent, kwargs = Locked, {}
        if key == 'ab':
            parent = VARIANTS['AB']
        elif key == 'github':
            sys.path.insert(0, str(RUNTIME/'output/科研迁移稳定性实验'))
            from research_policy4 import Research4
            parent, kwargs = Research4, {'research_variant': 'q4_combo'}
        elif key == 'github_plus':
            from q4_combo_refinement.policy import ComboCandidate
            parent, kwargs = ComboCandidate, {'refinement': 'fraction35'}
        robot = Robot(HttpTransport('http://127.0.0.1:1'))
        parent(lambda path, fields: robot.action(path, **fields), Config(**recipes()[0]['config']),
               lambda row: None, **kwargs)
        print('构造通过：' + label)
        return 0
    return subprocess.run([sys.executable, '-B', str(HERE/'adapters/run_q4.py'), '--policy', key,
                           '--seed', str(args.seed), '--count', str(args.count), '--scenario',
                           str(args.scenario), '--output-dir', str(args.out), '--no-open'],
                          cwd=HERE, check=False).returncode


def main():
    parser = argparse.ArgumentParser(description='第三、四问 8 个候选 policy 同场景体验')
    parser.add_argument('--policy', choices=CANDIDATES)
    parser.add_argument('--question', type=int, choices=[3, 4])
    parser.add_argument('--all', action='store_true', help='运行所选问题全部候选；不指定问题则运行8个')
    parser.add_argument('--check', action='store_true', help='核对源码并检查策略构造，不运行场景')
    parser.add_argument('--seed', type=int)
    parser.add_argument('--count', type=int, choices=range(10, 17))
    parser.add_argument('--layout', choices=['uniform', 'boundary', 'clustered', 'minimum_radius'], default='uniform')
    parser.add_argument('--error', choices=['hashed', 'smooth', 'zero', 'constant_positive', 'constant_negative'], default='hashed')
    parser.add_argument('--beam', choices=['mixed', 'outward', 'inward', 'tangent'], default='mixed')
    parser.add_argument('--no-open', action='store_true')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--prepare', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--scenario', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--out', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args)
    if args.policy and args.all:
        parser.error('--policy 与 --all 不能同时使用')
    if args.policy and args.question and CANDIDATES[args.policy][0] != args.question:
        parser.error('策略与问题编号不一致')
    if not (args.policy or args.all or args.check):
        parser.print_help()
        return 0
    keys = [args.policy] if args.policy else [k for k, v in CANDIDATES.items()
                                             if args.question is None or v[0] == args.question]
    print(f'源码核验：{check_sources()} 个文件逐字节一致。', flush=True)
    if args.check:
        codes = [child('--worker', '--policy', key, '--check') for key in keys]
        return int(any(codes))
    for name, default, prompt in [('seed', 42, '场景种子'), ('count', 13, '目标数量10～16')]:
        if getattr(args, name) is None:
            value = input(f'{prompt} [回车 {default}]：').strip() if sys.stdin.isatty() else ''
            setattr(args, name, int(value or default))
    if args.count not in range(10, 17):
        parser.error('目标数量必须在10～16之间')
    batch = HERE/'测试结果'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    batch.mkdir(parents=True, exist_ok=False)
    common = ['--seed', args.seed, '--count', args.count, '--layout', args.layout,
              '--error', args.error, '--beam', args.beam]
    scenarios = {}
    for question in sorted({CANDIDATES[key][0] for key in keys}):
        path = batch/f'q{question}_scenario.json'
        if child('--worker', '--prepare', '--question', question, '--scenario', path, *common):
            raise RuntimeError('场景生成失败，结果目录：' + str(batch))
        scenarios[question] = path
    import platform
    save(batch/'批次信息.json', dict(seed=args.seed, count=args.count, layout=args.layout,
         error=args.error, beam=args.beam, candidates=keys, python=sys.version, platform=platform.platform(),
         source_manifest_sha256=digest(HERE/'源码指纹.json'),
         entry_sha256={str(p.relative_to(HERE)): digest(p) for p in [HERE/'run.py', *sorted((HERE/'adapters').glob('*.py'))]},
         scenario_sha256={str(q): digest(p) for q, p in scenarios.items()}))
    rows = []
    for key in keys:
        question, label, _ = CANDIDATES[key]
        print(f'\n开始 Q{question} · {label}', flush=True)
        out = batch/key
        code = child('--worker', '--policy', key, '--scenario', scenarios[question], '--out', out, *common)
        summaries = list(out.rglob('summary.json')) if out.exists() else []
        row = dict(policy=key, title=label, question=question, exit_code=code,
                   passed=False, average_time_s=None, scenario_sha256=digest(scenarios[question]))
        if len(summaries) == 1:
            path = summaries[0]
            summary = json.loads(path.read_text(encoding='utf-8'))
            evaluation = summary.get('evaluation', {})
            row.update(passed=code == 0 and bool(summary.get('passed')),
                       cleared_count=evaluation.get('cleared_count', summary.get('cleared_count')),
                       total_targets=evaluation.get('total_targets'),
                       average_time_s=evaluation.get('average_clear_time_s', summary.get('average_time_s')),
                       virtual_time_s=evaluation.get('virtual_time_s', summary.get('virtual_time_s')),
                       failed_clear_count=summary.get('public_metrics', {}).get('failed_clear_count'),
                       summary=str(path.relative_to(batch)))
            # Ensure every controller actually ran the shared scene, including embedded bundles.
            actual = json.loads((path.parent/'scenario.json').read_text(encoding='utf-8'))
            expected = json.loads(scenarios[question].read_text(encoding='utf-8'))
            row['same_scenario'] = actual == expected
            row['passed'] = row['passed'] and row['same_scenario']
        else:
            row['error'] = '未生成唯一摘要，请查看终端报错和候选目录日志'
        rows.append(row)
        save(batch/'对比结果.json', rows)
        lines = ['# 本批候选对比', '', f'种子 {args.seed}；{args.count} 个目标；{args.layout} / {args.error} / {args.beam}。',
                 '', '每问内使用同一个场景文件。按完整虚拟秒/目标比较，越小越好；两问不混排。', '',
                 '| 问题 | 候选 | 核验 | 清除 | 秒/目标 | 失败清除尝试 | 回放 |', '|---|---|---|---|---|---|---|']
        for r in rows:
            average = f"{r['average_time_s']:.3f}" if r['average_time_s'] is not None else '—'
            replay = Path(r['summary']).parent/'replay.html' if 'summary' in r else None
            link = f'[打开]({replay.as_posix()})' if replay else '—'
            lines.append(f"| {r['question']} | {r['title']} | {'通过' if r['passed'] else '失败'} | {r.get('cleared_count', '—')}/{r.get('total_targets', '—')} | {average} | {r.get('failed_clear_count', '—')} | {link} |")
        (batch/'对比结果.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
        print(f"完成 {key}：{'通过' if row['passed'] else '失败'}；秒/目标 {row['average_time_s']}", flush=True)
        if not args.no_open and len(keys) == 1 and summaries:
            replay = summaries[0].parent/'replay.html'
            if replay.exists():
                webbrowser.open(replay.as_uri())
    print('\n对比结果：' + str(batch/'对比结果.md'), flush=True)
    return int(any(not row['passed'] for row in rows))


if __name__ == '__main__':
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ.setdefault(name, '1')
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print('\n已中断，已生成的日志保留。', file=sys.stderr)
        raise SystemExit(130)
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)
