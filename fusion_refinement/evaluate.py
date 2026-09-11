"""Paired v2 evaluation; all candidate outputs live outside released results."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'


def run(job):
    suite, case, variant = job
    from b3_benchmark import benchmark
    from b3_policy_lab.catalog import get
    from b3_policy_lab.github_strategies import imports
    recipe = dict(get('github_guarded_all'))
    recipe['id'] = variant
    original = benchmark.build
    if variant != 'guarded_all':
        def build(entry, robot, log):
            with imports():
                from controller import Config
                from compact_policy import CompactFusion
                return CompactFusion(lambda path, fields: robot.action(path, **fields),
                                     Config(**entry['config']), log, variant='all', refinement=variant)
        benchmark.build = build
    try:
        return benchmark.run_one(suite, recipe, case)
    finally:
        benchmark.build = original


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--suite', default='pilot')
    ap.add_argument('--count', type=int, default=60)
    ap.add_argument('--seed', type=int, default=941000)
    ap.add_argument('--variants', nargs='+', default=['guarded_all', 'actual', 'near', 'both'])
    ap.add_argument('--workers', type=int, default=6)
    args = ap.parse_args()
    from b3_benchmark.benchmark import atomic_json, fingerprint
    from jammer_sim.scenario import generate
    suite = ROOT/'fusion_refinement'/args.suite
    (suite/'cases').mkdir(parents=True, exist_ok=True)
    sources = fingerprint()
    sources.update({str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in Path(__file__).parent.glob('*.py')})
    spec = dict(seed=args.seed, count=args.count, variants=args.variants, sources=sources,
                metric='equal-case mean virtual seconds per target', source='synthetic_not_official')
    if (suite/'spec.json').exists():
        assert json.loads((suite/'spec.json').read_text()) == spec
    else:
        atomic_json(suite/'spec.json', spec)
    layouts = ['uniform', 'boundary', 'clustered', 'minimum_radius']
    errors = ['zero', 'constant_positive', 'constant_negative', 'hashed', 'smooth']
    jobs, rows = [], []
    for i in range(args.count):
        case = f'{args.seed+i}_{layouts[i%4]}_{errors[(i//4)%5]}'
        path = suite/'cases'/(case+'.json')
        if not path.exists():
            generate(seed=args.seed+i, layout=layouts[i%4], error_model=errors[(i//4)%5]).save(path)
        for v in args.variants:
            saved = suite/'runs'/v/case/'summary.json'
            if saved.exists():
                rows.append(json.loads(saved.read_text()))
            else:
                jobs.append((str(suite), case, v))
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run, job) for job in jobs]
        for f in as_completed(futures):
            r = f.result()
            rows.append(r)
            if not r['passed']:
                print('FAIL', r['policy'], r['case'], r['error'], flush=True)
            if len(rows) % 20 == 0:
                print(f'{len(rows)}/{args.count*len(args.variants)} elapsed {time.monotonic()-start:.1f}s', flush=True)
            atomic_json(suite/'rows.json', rows)
    baseline = {r['case']: r for r in rows if r['policy'] == 'guarded_all'}
    summary = {}
    for v in args.variants:
        rr = [r for r in rows if r['policy'] == v]
        avg = lambda key: sum(r[key] for r in rr)/len(rr)
        summary[v] = dict(cases=len(rr), passed=sum(r['passed'] for r in rr),
                          average_time_s=avg('average_time_s'), move_m=avg('move_m'),
                          policy_wall_s=avg('policy_wall_s'), failed_clears=sum(r['failed_clear_count'] for r in rr),
                          wins=sum(r['average_time_s'] < baseline[r['case']]['average_time_s']-1e-6 for r in rr))
    atomic_json(suite/'summary.json', summary)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    main()
