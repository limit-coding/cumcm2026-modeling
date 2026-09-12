"""Seed-block comparisons and saved-log integrity audit; no model fitting."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/第四问Combo优化'


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def case(r):
    return tuple(r[k] for k in ('n', 'seed', 'layout', 'error', 'beam'))


def comparison(rows, policy, reference='combo'):
    base = {case(r): r for r in rows if r['policy'] == reference}
    chosen = [r for r in rows if r['policy'] == policy]
    blocks = defaultdict(list)
    for r in chosen:
        blocks[r['seed']].append(r['per_target_s'] - base[case(r)]['per_target_s'])
    block_means = np.array([np.mean(v) for _, v in sorted(blocks.items())])
    rng = np.random.default_rng(20260912)
    boot = rng.choice(block_means, (10000, len(block_means)), replace=True).mean(axis=1)
    differences = np.array([r['per_target_s'] - base[case(r)]['per_target_s'] for r in chosen])
    times = [r['per_target_s'] for r in chosen]
    ref_mean = np.mean([base[case(r)]['per_target_s'] for r in chosen])
    return dict(policy=policy, reference=reference, cases=len(chosen), seed_blocks=len(blocks),
                passed=sum(r['passed'] for r in chosen), mean_s=float(np.mean(times)),
                reference_mean_s=float(ref_mean), delta_s=float(differences.mean()),
                delta_ci95=list(map(float, np.quantile(boot, [.025, .975]))),
                improvement_pct=float(-differences.mean()/ref_mean*100),
                wins=int(sum(differences < -1e-8)), ties=int(sum(abs(differences) <= 1e-8)),
                losses=int(sum(differences > 1e-8)),
                sd=float(np.std(times, ddof=1)), p95=float(np.quantile(times, .95)),
                worst_regression_s=float(differences.max()), best_saving_s=float(-differences.min()),
                costs_delta={k: float(np.mean([r['costs'][k]-base[case(r)]['costs'][k]
                                             for r in chosen])) for k in chosen[0]['costs']},
                mean_tail_s=float(np.mean([r['tail_s'] for r in chosen])),
                mean_wall_s=float(np.mean([r['wall_s'] for r in chosen])))


def audit_one(job):
    split, r = job
    n, seed, layout, error, beam = case(r)
    folder = OUT / split / 'runs' / f'{n}_{seed}_{layout}_{error}_{beam}' / r['policy']
    data = read(folder / 'scenario.json')
    data['directions'] = {int(k): v for k, v in data['directions'].items()}
    def digest(v):
        return hashlib.sha256(json.dumps(v, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    assert digest(data) == r['scenario_sha256']
    with gzip.open(folder / 'trace.json.gz', 'rt') as stream:
        trace = json.load(stream)
    pos, channel, total, cleared = [0, 0], 1, 0, set()
    costs = dict.fromkeys(['move', 'switch', 'measure', 'optical', 'laser'], 0)
    for a in trace['actions']:
        assert a['response']['accepted'] and a['from_position'] == pos
        q = a['to_position']
        expected = dict.fromkeys(costs, 0)
        expected['move'] = round(math.dist(pos, q)/5*1000000)
        if a['path'] == '/measure':
            new_channel = a['request']['channel']
            expected['switch'] = 1000000*(new_channel != channel)
            expected['measure'] = 5000000
            channel = new_channel
        elif a['path'] == '/clear':
            expected['optical'] = 3000000
            if a['response']['clear_result'] == 'success':
                expected['laser'] = 2000000
                assert a['request']['channel'] not in cleared
                cleared.add(a['request']['channel'])
        assert a['cost_us'] == expected
        total += sum(expected.values())
        for k in costs:
            costs[k] += expected[k]
        assert abs(total/1000000-a['response']['virtual_time_s']) < 1e-8
        pos = q
    normalized = [dict(path=a['path'], request={k: v for k, v in a['request'].items()
                                               if k in ('position', 'channel')},
                       response={k: v for k, v in a['response'].items()
                                 if k not in ('real_timestamp_ms', 'remaining_real_duration_s')})
                  for a in trace['actions']]
    assert digest(normalized) == r['action_sha256']
    assert abs(total/1000000-r['total_s']) < 1e-8
    assert all(abs(costs[k]/1000000-r['costs'][k]) < 1e-8 for k in costs)
    assert len(cleared) == n and r['passed'] and r['max_inclusion_violation_m'] <= 1e-6
    return len(trace['actions'])


def select():
    candidates = []
    ablations = {'combo', 'identity', 'no_count', 'no_prune', 'no_exact', 'blocking'}
    for split in ['pilot', 'pilot2', 'pilot3']:
        rows = read(OUT / split / 'results.json')
        for k in sorted({r['policy'] for r in rows} - ablations):
            c = comparison(rows, k)
            c['split'] = split
            candidates.append(c)
    winner = min((c for c in candidates if c['passed'] == c['cases']), key=lambda c: (c['mean_s'], c['policy']))
    result = dict(winner=winner['policy'], development_result=winner,
                  candidates=candidates, selection_rule='Minimum paired pilot mean; all development cases must pass.',
                  holdout_opened=False, policy_sha256=hashlib.sha256((ROOT/'q4_combo_refinement/policy.py').read_bytes()).hexdigest())
    path = OUT / 'selection.json'
    assert not path.exists(), 'Winner was already frozen'
    save(path, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def analyze():
    selection = read(OUT / 'selection.json')
    winner = selection['winner']
    stats, audits = {}, {}
    for split in ['smoke', 'pilot', 'pilot2', 'pilot3', 'holdout', 'stress']:
        folder = OUT / split
        rows = read(folder / 'results.json')
        manifest = read(folder / 'manifest.json')
        assert len(rows) == len(manifest['maps'])*len(manifest['policies'])
        for f, expected in manifest['source_hashes'].items():
            assert hashlib.sha256((folder/'source'/f).read_bytes()).hexdigest() == expected
        groups = defaultdict(list)
        for r in rows:
            groups[case(r)].append(r)
        assert len(groups) == len(manifest['maps'])
        for group in groups.values():
            assert len({r['scenario_sha256'] for r in group}) == 1
            assert {r['policy'] for r in group} == set(manifest['policies'])
        with ProcessPoolExecutor(max_workers=4) as pool:
            counts = list(pool.map(audit_one, [(split, r) for r in rows]))
        audits[split] = dict(cases=len(rows), actions=sum(counts), matched_maps=len(groups),
                             all_passed=True, source_snapshots_verified=True)
        stats[split] = {k: comparison(rows, k) for k in manifest['policies']}
        if split in ('holdout', 'stress'):
            stats[split]['by_count'] = {str(n): {k: comparison([r for r in rows if r['n']==n], k)
                                               for k in manifest['policies']}
                                       for n in sorted({r['n'] for r in rows})}
        if split == 'pilot':
            baseline = {case(r): r for r in rows if r['policy'] == 'combo'}
            audits[split]['identity_equal_actions'] = sum(
                r['action_sha256'] == baseline[case(r)]['action_sha256']
                for r in rows if r['policy'] == 'identity')
        print('Audited', split, len(rows), flush=True)
    assert hashlib.sha256((ROOT/'q4_combo_refinement/policy.py').read_bytes()).hexdigest() == selection['policy_sha256']
    save(OUT/'statistics.json', stats)
    save(OUT/'audit.json', audits)
    print('Holdout:', json.dumps(stats['holdout'][winner], ensure_ascii=False))
    print('Stress:', json.dumps(stats['stress'][winner], ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--select', action='store_true')
    args = parser.parse_args()
    select() if args.select else analyze()
