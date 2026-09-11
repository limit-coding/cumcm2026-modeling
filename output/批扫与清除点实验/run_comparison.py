"""Balanced paired comparison against the existing local engine, not a simulator."""
import bootstrap_batch
from bootstrap_batch import HERE, PROJECT
import argparse, hashlib, json, math, random, time
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
import numpy as np
from shapely.geometry import Polygon, Point
from jammer_sim.scenario import generate
from jammer_sim.engine import Session
from jammer_sim.client import Robot, LocalTransport
from controller import Controller, Config
from improvements import Improved3
from group_policy import GroupPolicy
from fusion_policy import FusionPolicy, OPTIONS
from count_bound_policy import BoundOriginal, BoundFusion
from guarded_policy import GuardedFusion
from policies import SequentialPolicy
import density
from batch_policy import BatchPolicy, VARIANTS as NEW

HISTORICAL = ['strong7', 'exact', 'center', 'center_exact',
              'common8', 'common9', 'free8', 'free9',
              'p1_fixed', 'p2_fixed', 'p1_dynamic', 'p2_dynamic',
              'tri_pool', 'tri_stage', 'tri_adaptive', 'square_pool',
              'square_stage', 'square_adaptive', 'square_rr'] + list(OPTIONS) + [
              'bound_original', 'bound_all', 'guarded_all']
LAYOUTS = ('uniform', 'boundary', 'clustered', 'minimum_radius')
ERRORS = ('zero', 'constant_positive', 'constant_negative', 'hashed', 'smooth')


def implementation(v):
    if v in NEW: return BatchPolicy, dict(variant=v)
    if v == 'strong7' or v in density.VARIANTS: return Controller, {}
    if v in ('exact', 'center', 'center_exact'):
        return Improved3, dict(exact_clear=v != 'center', center=v != 'exact')
    if v.startswith(('p1_', 'p2_')):
        return SequentialPolicy, dict(deferred=v.startswith('p2'), dynamic=v.endswith('dynamic'))
    if v.startswith(('tri_', 'square_')):
        prefix, mode = v.split('_')
        return GroupPolicy, dict(m=3 if prefix == 'tri' else 4, mode=mode)
    if v == 'bound_original': return BoundOriginal, {}
    if v == 'bound_all': return BoundFusion, dict(variant='all')
    if v == 'guarded_all': return GuardedFusion, dict(variant='all')
    return FusionPolicy, dict(variant=v)


def valid(r):
    return (r.get('complete', False) and r.get('cleared_fraction') == 1 and
            r.get('max_inclusion_violation_m', math.inf) < 1e-6 and
            r.get('max_negative_violation_m', math.inf) < 1e-6 and
            r.get('uncertified_clears', 1) == 0 and
            r.get('max_ready_true_distance_m', math.inf) <= 19.80001 and
            r.get('rounded_time_error_s', math.inf) < 1e-8 and
            r.get('evaluator_agrees', False))


def execute(job):
    stage, n, seed, layout, error, variant, keep = job
    scenario = generate(seed=seed, count=n, layout=layout, error_model=error)
    digest = hashlib.sha256(json.dumps(scenario.to_dict(), sort_keys=True).encode()).hexdigest()
    session = Session(scenario)
    events, decisions = [], []
    robot = Robot(LocalTransport(session.dispatch), log=events.append, prefix='batch-compare')
    truth = {t.channel: np.array([t.x, t.y]) for t in scenario.targets}
    misses, negatives, uncertified = [], [], []
    accounting_us = [0]
    parent, kwargs = implementation(variant)

    class Checked(parent):
        def call(self, path, p=None, ch=None):
            before, previous = self.position.copy(), self.channel
            if path == '/clear':
                safe = False
                if ch in self.known:
                    safe = np.max(np.linalg.norm(self.known[ch]-p, axis=1)) <= 19.80001
                cert = getattr(self, 'certificates', {}).get(ch)
                if cert:
                    if 'vertices' in cert:
                        safe |= np.max(np.linalg.norm(np.asarray(cert['vertices'])-p, axis=1)) <= 19.80001
                    else:
                        safe |= np.linalg.norm(np.asarray(cert['point'])-p)+cert['radius_m'] <= 19.80001
                last = getattr(self, '_audit_near', None)
                if last and last[0] == ch:
                    safe |= np.linalg.norm(last[1]-p)+5 <= 19.80001
                if not safe: uncertified.append(ch)
            response = super().call(path, p, ch)
            if p is not None:
                accounting_us[0] += round(math.dist(before, p)/5*1_000_000)
                if path == '/measure':
                    accounting_us[0] += 5_000_000+1_000_000*int(previous != ch)
                    self._audit_near = (ch, np.asarray(p).copy()) if response['measure_result'] == 'near' else None
                elif path == '/clear':
                    accounting_us[0] += 3_000_000+2_000_000*int(response['clear_result'] == 'success')
            return response

        def measure(self, ch, q):
            kind = super().measure(ch, q)
            if ch in self.known:
                misses.append(float(Polygon(self.known[ch]).distance(Point(*truth[ch]))))
            rem = getattr(self, 'rem_by_channel', {})
            if ch in truth and (ch in self.unknown or ch in getattr(self, 'empty', set())) and ch in rem:
                negatives.append(math.inf if rem[ch].is_empty else float(rem[ch].distance(Point(*truth[ch]))))
            return kind

    config = Config(**json.loads((PROJECT/'output/B题第三问/results/selected_config.json').read_text(encoding='utf-8')))
    context = density.strategy(*density.VARIANTS[variant]) if variant in density.VARIANTS else nullcontext()
    with context:
        ctl = Checked(lambda path, args: robot.action(path, **args), config, decisions.append, **kwargs)
        result = ctl.run()
    ev = session.evaluation()
    certificates = result.get('ready_certificates', [])
    if isinstance(certificates, dict):
        certificates = [dict(channel=int(ch), **cert) for ch, cert in certificates.items()]
    ready_dist = max((float(np.linalg.norm(np.asarray(c['point'])-truth[c['channel']])) for c in certificates), default=0.)
    result.update(stage=stage, n=n, seed=seed, layout=layout, error_model=error,
                  variant=variant, scenario_sha256=digest, total_targets=ev['total_targets'],
                  cleared_fraction=ev['cleared_fraction'], cost_seconds=ev['cost_seconds'],
                  max_inclusion_violation_m=max(misses, default=0.),
                  max_negative_violation_m=max(negatives, default=0.),
                  uncertified_clears=len(uncertified), max_ready_true_distance_m=ready_dist,
                  rounded_time_error_s=abs(result['virtual_time_s']-accounting_us[0]/1e6),
                  evaluator_agrees=result['cleared_count'] == ev['cleared_count'] and abs(result['virtual_time_s']-ev['virtual_time_s']) < 1e-7,
                  source='existing local synthetic engine; not official score')
    requests = [dict(path=e['path'], position=e['request'].get('position'), channel=e['request'].get('channel'))
                for e in events if e.get('kind') == 'request']
    result['action_trace_sha256'] = hashlib.sha256(json.dumps(requests, sort_keys=True).encode()).hexdigest()
    if keep or not valid(result):
        path = HERE/'results'/stage/f'{seed}_{variant}'
        path.mkdir(parents=True, exist_ok=True)
        scenario.save(path/'scenario.json')
        for name, rows in [('events', events), ('decisions', decisions)]:
            (path/f'{name}.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in rows), encoding='utf-8')
        (path/'summary.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    # Full per-action traces and certificates live in representative/failure logs.
    for key in ('ready_certificates', 'batch_visits', 'visits', 'sweep_plans'):
        result.pop(key, None)
    result['valid'] = valid(result)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', choices=['smoke', 'main', 'confirm'], default='smoke')
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--variants', nargs='+')
    args = ap.parse_args()
    variants = args.variants or (list(NEW) if args.stage == 'smoke' else
               HISTORICAL+list(NEW) if args.stage == 'main' else ['strong7', 'guarded_all']+list(NEW))
    jobs = []
    start_seed = dict(smoke=110000, main=120000, confirm=130000)[args.stage]
    for n in range(10, 17):
        combinations = [(LAYOUTS[(n-10)%4], ERRORS[(n-10)%5])] if args.stage == 'smoke' else [(l, e) for l in LAYOUTS for e in ERRORS]
        for j, (layout, error) in enumerate(combinations):
            seed = start_seed+(n-10)*100+j
            for v in variants:
                jobs.append((args.stage, n, seed, layout, error, v, j == 0 and n == 10))
    random.Random(start_seed).shuffle(jobs)
    out = HERE/'results'
    out.mkdir(exist_ok=True)
    manifest = dict(stage=args.stage, variants=variants, jobs=jobs,
                    source_hashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.py')})
    (out/f'{args.stage}_design.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    rows = []
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for r in pool.map(execute, jobs):
            rows.append(r)
            if not valid(r):
                print('FAIL', r['seed'], r['variant'], r['stop_reason'],
                      r['uncertified_clears'], r['max_inclusion_violation_m'], flush=True)
            if len(rows) % 36 == 0 or len(rows) == len(jobs):
                print(args.stage, len(rows), '/', len(jobs), 'elapsed', round(time.monotonic()-start, 1), flush=True)
                (out/f'{args.stage}.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
    print('valid', sum(valid(r) for r in rows), '/', len(rows), flush=True)


if __name__ == '__main__':
    main()
