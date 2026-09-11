"""Batch observations and reuse of clearance locations; observation-only policies."""
import bootstrap_batch
import numpy as np
from shapely.geometry import Polygon
from group_policy import GroupPolicy
from geometry3 import (circle, clear_point, next_measure, observe, disk_outer,
                       cover_disk, route_order)

VARIANTS = ('tri_immediate', 'tri_deferred', 'tri_all20_immediate',
            'tri_all20_deferred', 'erase_chain', 'erase_chain_guard')


class BatchPolicy(GroupPolicy):
    def __init__(self, *args, variant='tri_immediate', **kwargs):
        super().__init__(*args, m=3, mode='stage', **kwargs)
        self.batch_variant = variant
        self.deferred = variant.endswith('deferred')
        self.literal20 = 'all20' in variant
        self.chain = variant.startswith('erase_chain')
        self.ready = {}
        self.ready_certificates = []
        self.batch_visits = []
        self.initial_pending = True
        self.fallback_scan_count = 0
        self.ready_remeasures = 0
        self.center_fallback = False
        self.last_measure_at = {}

    def mark_ready(self, ch):
        if ch not in self.known or ch in self.ready:
            return
        c, r = circle(self.known[ch])
        if r <= 19.8:
            self.ready[ch] = c.copy()
            cert = dict(channel=ch, point=c.tolist(), radius_m=float(r),
                        vertices=self.known[ch].tolist(), time_s=self.virtual_time)
            self.ready_certificates.append(cert)
            self.log(dict(event='ready', **cert))

    def measure(self, ch, q):
        if ch in self.ready:
            self.ready_remeasures += 1
        response = self.call('/measure', q, ch)
        kind = response['measure_result']
        self.last_measure_at[ch] = tuple(map(float, q))
        if ch in self.cleared or ch in self.empty or ch in self.ready:
            return kind
        was_unknown = ch in self.unknown
        if kind == 'near':
            self.known[ch] = disk_outer(q, 5.)
            self.unknown.discard(ch)
        elif kind == 'direction':
            prior = self.known.get(ch, disk_outer([0, 0], 1800.))
            updated = observe(prior, np.asarray(q), response['svd_deg'])
            if was_unknown:
                feasible = Polygon(updated).intersection(self.rem_by_channel[ch]).convex_hull
                if not feasible.is_empty and feasible.geom_type == 'Polygon':
                    updated = np.asarray(feasible.exterior.coords)[:-1]
                else:
                    self.fallbacks += 1
            self.known[ch] = updated
            self.unknown.discard(ch)
        elif kind == 'no_signal':
            if was_unknown:
                key = (self.rem_by_channel[ch].wkb, tuple(map(float, q)))
                if key not in self.remaining_cache:
                    self.remaining_cache[key] = self.rem_by_channel[ch].difference(cover_disk(q))
                self.rem_by_channel[ch] = self.remaining_cache[key]
                if self.rem_by_channel[ch].is_empty:
                    self.empty.add(ch)
                    self.unknown.discard(ch)
            elif ch in self.known:
                # Silence excludes only the guaranteed reception disk. Taking a
                # convex hull is conservative and may lose some negative gain.
                feasible = Polygon(self.known[ch]).difference(cover_disk(q)).convex_hull
                if feasible.is_empty or feasible.geom_type != 'Polygon':
                    raise RuntimeError('Known-source silence contradicts feasible set')
                self.known[ch] = np.asarray(feasible.exterior.coords)[:-1]
        else:
            raise RuntimeError('Unknown measure result')
        self.mark_ready(ch)
        if len(self.known) + len(self.cleared) == 16:
            self.empty.update(self.unknown)
            self.unknown.clear()
        return kind

    def clear(self, ch, q):
        ok = super().clear(ch, q)
        self.ready.pop(ch, None)
        return ok

    def clear_ready(self, batch=False):
        # Receding open route; clearance destinations remain full-set certified.
        while self.ready:
            channels = sorted(self.ready)
            points = [clear_point(self.known[ch], self.position) for ch in channels]
            if batch:
                idx = route_order(self.position, points, True)[0]
            else:
                idx = min(range(len(channels)), key=lambda j: np.linalg.norm(points[j]-self.position))
            self.clear(channels[idx], points[idx])

    def scan_at(self, q, channels=None, index=None):
        if self.initial_pending:
            self.initial_pending = False
            if not self.chain:
                return  # First actual batch is at group A's first node.
        q = np.asarray(q)
        selected = list(range(1, 21)) if self.literal20 else sorted(self.unknown | (set(self.known)-set(self.ready)))
        if not self.literal20:
            selected = [ch for ch in selected if self.last_measure_at.get(ch) != tuple(map(float, q))]
        if self.channel in selected:
            selected.remove(self.channel)
            selected.insert(0, self.channel)
        if not selected:
            return
        before = self.measure_count
        for ch in selected:
            # Resolved during this batch (e.g. source-count bound) need no query.
            if not self.literal20 and ch not in self.unknown and ch not in self.known:
                continue
            self.measure(ch, q)
            if index is not None:
                self.measured_nodes[ch].add(index)
        self.scan_points.append(q.copy())
        self.batch_visits.append(dict(point=q.tolist(), index=index,
                                      tests=self.measure_count-before, ready=len(self.ready)))
        self.refresh()
        self.log(dict(event='batch_scan', **self.batch_visits[-1]))
        if not self.chain and not self.deferred:
            self.clear_ready()

    def localize(self, ch):
        old = self.phase
        self.phase = 'localize'
        try:
            for step in range(18):
                if ch not in self.known:
                    return
                self.mark_ready(ch)
                if ch in self.ready:
                    if not self.deferred:
                        self.clear(ch, clear_point(self.known[ch], self.position))
                    return
                q = next_measure(self.known[ch], self.position,
                                 'center' if step >= 3 else self.config.local,
                                 self.config.lateral)
                if self.measure(ch, q) == 'no_signal':
                    raise RuntimeError('Guaranteed local reception failed')
            raise RuntimeError('Localization cap')
        finally:
            self.phase = old

    def share(self, q, exclude=None):
        # Batch scans deliberately share observations once per stop, rather
        # than recursively triggering scans inside each localization step.
        return

    def nearest_target(self):
        return min(self.known, key=lambda ch: np.linalg.norm(
            (clear_point(self.known[ch], self.position) if ch in self.ready
             else circle(self.known[ch])[0])-self.position))

    def fallback_scan(self):
        self.refresh()
        available = [i for i in self.nodes if self.useful(i)]
        candidates = [(i, self.nodes[i]) for i in available]
        if not self.center_fallback:
            candidates.append((-1, np.zeros(2)))
        if not candidates:
            raise RuntimeError('Coverage exhausted with unresolved channels')
        i, q = min(candidates, key=lambda item: np.linalg.norm(item[1]-self.position))
        self.fallback_scan_count += 1
        if i == -1:
            self.center_fallback = True
        self.scan_at(q, index=None if i == -1 else i)

    def shared_loop(self):
        if not self.chain:
            for group in (0, 1):
                pending = list(range(group*3, group*3+3))
                while pending and (self.unknown or set(self.known)-set(self.ready)):
                    i = min(pending, key=lambda j: np.linalg.norm(self.nodes[j]-self.position))
                    pending.remove(i)
                    self.scan_at(self.nodes[i], index=i)
            while self.unknown:
                self.fallback_scan()
            while set(self.known)-set(self.ready):
                candidates = set(self.known)-set(self.ready)
                ch = min(candidates, key=lambda c: np.linalg.norm(circle(self.known[c])[0]-self.position))
                self.localize(ch)
            self.clear_ready(batch=self.deferred)
        else:
            self.center_fallback = True  # Initial center batch already executed.
            for _ in range(200):
                if not self.known and not self.unknown:
                    break
                if self.known:
                    ch = self.nearest_target()
                    self.localize(ch)
                    q = self.position.copy()
                    if self.batch_variant == 'erase_chain_guard':
                        # Skip only provably useless unknown-channel queries;
                        # unresolved known targets still use reception-safe share.
                        active = sorted(self.unknown | (set(self.known)-set(self.ready)))
                        for c in active:
                            # A preceding observation may reach the 16-source
                            # bound and resolve the rest of this snapshot.
                            if c not in self.unknown and c not in self.known:
                                continue
                            if c in self.unknown:
                                useful = not self.rem_by_channel[c].intersection(cover_disk(q)).is_empty
                            else:
                                useful = np.max(np.linalg.norm(self.known[c]-q, axis=1)) <= 999.5
                            if useful and self.last_measure_at.get(c) != tuple(map(float, q)):
                                self.measure(c, q)
                        self.scan_points.append(q.copy())
                        self.batch_visits.append(dict(point=q.tolist(), index='clear', ready=len(self.ready)))
                        self.refresh()
                    else:
                        self.scan_at(q)
                else:
                    self.fallback_scan()
            else:
                raise RuntimeError('Chain cap')
        self.refresh()
        if self.known or self.unknown or self.ready:
            raise RuntimeError('Final unresolved state')
        self.reason = 'continuous_coverage_and_all_found_cleared'

    def run(self):
        result = super().run()
        result.update(batch_variant=self.batch_variant,
                      ready_certificates=self.ready_certificates,
                      ready_remeasures=self.ready_remeasures,
                      batch_visits=self.batch_visits,
                      fallback_scan_count=self.fallback_scan_count)
        return result
