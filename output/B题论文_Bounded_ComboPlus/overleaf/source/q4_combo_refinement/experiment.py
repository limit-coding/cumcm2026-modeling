"""New matched maps, source fingerprints and full accounting for Combo changes."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import gzip
import hashlib
import json
import os
import shutil
from pathlib import Path
import sys
import time

for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[key] = '1'
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from b4_policy_benchmark.backend import (Config, Locked, VARIANTS, DirectionalV2,
    Robot, LocalTransport, recipes, decode_case, summarize_events, verify_evaluation)
from b4_policy_benchmark.benchmark import make_case, fingerprint, normalized_actions
from q4_combo_refinement.policy import ComboCandidate, Research4
from shapely.geometry import Polygon, Point
import numpy as np

OUT = ROOT / 'output/第四问Combo优化'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    temp.replace(path)


def execute(job):
    split, n, seed, layout, error, beam, key = job
    out = OUT / split / 'runs' / f'{n}_{seed}_{layout}_{error}_{beam}' / key
    data = make_case(seed, layout, error, beam, n)
    scenario, directions = decode_case(data)
    events, actions, decisions, inclusion = [], [], [], []
    session = DirectionalV2(scenario, directions, audit=actions.append)
    robot = Robot(LocalTransport(session.dispatch), log=events.append, prefix='combo-refine')
    truth = {t.channel: Point(t.x, t.y) for t in scenario.targets}
    if key in ('baseline', 'ab'):
        parent, kwargs = (Locked if key == 'baseline' else VARIANTS['AB']), {}
    elif key == 'combo':
        parent, kwargs = Research4, {'research_variant': 'q4_combo'}
    else:
        parent, kwargs = ComboCandidate, {'refinement': key}

    def check(ch):
        if ch in policy.known:
            inclusion.append(float(Polygon(policy.known[ch]).distance(truth[ch])))

    class Checked(parent):
        def measure(self, ch, q):
            result = super().measure(ch, q)
            check(ch)
            return result

    def log(event):
        decisions.append(event)
        if event.get('event') == 'local':
            check(event['channel'])

    policy = Checked(lambda path, fields: robot.action(path, **fields),
                     Config(**recipes()[0]['config']), log, **kwargs)
    start = time.monotonic()
    result = policy.run()
    wall = time.monotonic() - start
    evaluation = session.evaluation()
    public = summarize_events(events)
    verification = verify_evaluation(public, evaluation)
    clears = [a['response']['virtual_time_s'] for a in actions
              if a['path'] == '/clear' and a['response'].get('clear_result') == 'success']
    passed = bool(result.get('complete') and evaluation['cleared_fraction'] == 1
                  and public['clean_exit'] and public['integrity_ok']
                  and verification['matches_truth_accounting'] and max(inclusion, default=0) <= 1e-6)
    row = dict(n=n, seed=seed, layout=layout, error=error, beam=beam, policy=key,
               passed=passed, per_target_s=evaluation['virtual_time_s']/n,
               total_s=evaluation['virtual_time_s'], wall_s=wall,
               tail_s=evaluation['virtual_time_s']-clears[-1] if clears else None,
               costs=public['cost_seconds'], measure_count=public['measurement_count'],
               failed_clear_count=public['failed_clear_count'],
               max_inclusion_violation_m=max(inclusion, default=0), inclusion_checks=len(inclusion),
               scenario_sha256=digest(data), action_sha256=digest(normalized_actions(actions)),
               config=asdict(policy.config), result=result, verification=verification)
    save(out / 'scenario.json', data)
    save(out / 'summary.json', row)
    with gzip.open(out / 'trace.json.gz', 'wt', encoding='utf-8', compresslevel=1) as stream:
        json.dump(dict(events=events, actions=actions, decisions=decisions, evaluation=evaluation), stream,
                  ensure_ascii=False, allow_nan=False)
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--split', required=True, choices=['smoke', 'pilot', 'pilot2', 'pilot3', 'holdout', 'stress'])
    parser.add_argument('--policies', required=True)
    parser.add_argument('--workers', type=int, default=6)
    args = parser.parse_args()
    keys = args.policies.split(',')
    if args.split == 'smoke':
        maps = [(n, s, 'uniform', 'hashed', 'mixed') for n in [10, 16] for s in [42, 941201]]
    elif args.split in ('pilot', 'pilot2', 'pilot3'):
        maps = [(n, s, 'uniform', 'hashed', 'mixed') for n in [10, 13, 16] for s in range(941200, 941224)]
    elif args.split == 'holdout':
        maps = [(n, s, 'uniform', 'hashed', 'mixed') for n in range(10, 17) for s in range(942000, 942050)]
    else:
        maps = [(n, 943000+i, l, e, b) for n in [10, 13, 16]
                for i, (l, b) in enumerate((l, b) for l in ['boundary', 'clustered', 'minimum_radius']
                                          for b in ['outward', 'inward', 'tangent'])
                for e in ['zero', 'constant_positive', 'constant_negative', 'hashed', 'smooth']]
    hashes = fingerprint()
    paths = list(Path(__file__).resolve().parent.glob('*.py'))
    paths += [ROOT / 'output/科研迁移稳定性实验/research_policy4.py', ROOT / 'output/持续优化/improvements.py']
    for p in paths:
        hashes[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    spec = dict(maps=maps, policies=keys, source_hashes=hashes, python=sys.version,
                numpy=np.__version__, executable=sys.executable)
    folder = OUT / args.split
    manifest = folder / 'manifest.json'
    if manifest.exists():
        assert json.loads(manifest.read_text()) == json.loads(json.dumps(spec)), 'Refuse to mix changed runs'
    else:
        save(manifest, spec)
        for f in hashes:
            dest = folder / 'source' / f
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, dest)
    jobs = [(args.split, *m, k) for m in maps for k in keys]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(execute, j) for j in jobs]):
            rows.append(future.result())
            if len(rows) % 50 == 0:
                print(args.split, len(rows), '/', len(jobs), flush=True)
    rows.sort(key=lambda r: (r['n'], r['seed'], r['layout'], r['error'], r['beam'], r['policy']))
    save(folder / 'results.json', rows)
    for key in keys:
        subset = [r for r in rows if r['policy'] == key]
        print(key, 'pass', sum(r['passed'] for r in subset), '/', len(subset),
              'sec/target', round(np.mean([r['per_target_s'] for r in subset]), 3), flush=True)


if __name__ == '__main__':
    main()
