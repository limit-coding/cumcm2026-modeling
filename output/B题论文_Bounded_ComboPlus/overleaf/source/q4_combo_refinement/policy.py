"""Observation-only Combo ablations and bounded local completion candidates.

Load the selected simulator/controller backend before importing this module.
The certified geometry and unknown-source termination rules are inherited.
"""
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'output/科研迁移稳定性实验'))
from research_policy4 import Research4
from geometry4 import circle, clear_point, pair_probes, clip, optical_grid
from improvements import closest_clear


class ComboCandidate(Research4):
    def __init__(self, *args, refinement='finish', **kwargs):
        super().__init__(*args, research_variant='q4_combo', **kwargs)
        self.refinement = refinement
        self.finished_locally = 0
        self.probe_fallbacks = 0
        self.skipped_after_count = 0
        self.center_attempts = 0
        if refinement == 'no_count':
            self.count_bound = False
        if refinement == 'no_prune':
            self.config.prune = False
        if refinement == 'threshold36':
            self.config.optical_threshold = 36.
        if refinement == 'threshold25':
            self.config.optical_threshold = 25.
        if refinement == 'action':
            self.action_proxy = True
        if refinement in ('threshold65', 'threshold80', 'threshold100'):
            self.config.optical_threshold = float(refinement.removeprefix('threshold'))
        if refinement in ('fraction30', 'fraction35', 'fraction45', 'fraction50', 'fraction55', 'fraction60'):
            self.config.fraction = int(refinement.removeprefix('fraction')) / 100
        if refinement == 'opportunistic':
            self.config.opportunistic = True
        if refinement not in {'identity', 'no_count', 'no_prune', 'no_exact',
                              'blocking', 'finish', 'finish50', 'threshold36',
                              'threshold25', 'action', 'scan_stop', 'threshold65',
                              'threshold80', 'threshold100', 'fraction45', 'fraction50',
                              'fraction55', 'fraction60', 'opportunistic', 'fraction30',
                              'fraction35', 'center100', 'center200', 'center400'}:
            raise ValueError(refinement)

    def scan(self, q):
        if self.refinement != 'scan_stop':
            return super().scan(q)
        channels = sorted(self.unknown)
        if self.channel in channels:
            channels.remove(self.channel)
            channels.insert(0, self.channel)
        completed = True
        for i, ch in enumerate(channels):
            if not self.unknown:
                self.skipped_after_count += len(channels) - i
                completed = False
                break
            self.measure(ch, q)
        # A partial channel sweep is not added as a full coverage witness.
        if channels and completed:
            self.cert.add(q)
            self.scan_points.append(np.asarray(q).copy())
        if self.config.share:
            self.share(q)
        self.log(dict(event='scan', point=list(map(float, q)),
                      remaining_area_m2=self.cert.remaining.area))

    def localize(self, ch):
        self._step(ch)
        if self.refinement == 'blocking':
            while ch in self.known:
                self._step(ch)
        if self.refinement in ('finish', 'finish50') and ch in self.known:
            q = closest_clear(self.known[ch], self.position)
            # Avoid a fresh global route when the last observation certifies
            # a nearby clear. A distance cap limits greedy target commitment.
            limit = 50. if self.refinement == 'finish50' else 20.
            if q is not None and np.linalg.norm(q - self.position) <= limit:
                self.clear(ch, q)
                self.finished_locally += 1

    def _step(self, ch):
        # Same step as Research4, with one explicit clear-point ablation.
        if ch not in self.known:
            return
        step = self.local_steps.get(ch, 0)
        self.local_steps[ch] = step + 1
        poly = self.known[ch]
        c, r = circle(poly)
        clear_fn = clear_point if self.refinement == 'no_exact' else closest_clear
        q = clear_fn(poly, self.position)
        if q is not None:
            self.clear(ch, q)
            return
        if step >= 12:
            self.optical_fallbacks += 1
            for q in optical_grid(poly, self.position, bearing=self.anchors[ch][1]):
                if self.clear(ch, q, False):
                    return
            raise RuntimeError('Finite optical coverage failed')
        if self.refinement.startswith('center'):
            threshold = float(self.refinement.removeprefix('center'))
            if r <= threshold and not any(np.linalg.norm(c - p) < .01
                                          for p in self.history.get(ch, [])):
                # A center silence conveys no distance exclusion. The next
                # visit can still use the original atomic certified pair.
                self.center_attempts += 1
                self.measure(ch, c)
                if self.config.share:
                    self.share(self.position.copy(), exclude=ch)
                return
        if r <= self.config.optical_threshold and not any(
                np.linalg.norm(c - p) < .01 for p in self.optical_attempts.get(ch, [])):
            self.clear(ch, c, False)
            return
        anchor, angle = self.anchors[ch]
        try:
            probes, e, cut, bound = pair_probes(poly, anchor, angle, self.config.fraction)
        except RuntimeError:
            if not self.refinement.startswith('fraction'):
                raise
            probes, e, cut, bound = pair_probes(poly, anchor, angle, .4)
            self.probe_fallbacks += 1
        probes.sort(key=lambda p: np.linalg.norm(p - self.position))
        kinds = []
        for q in probes:
            kind = self.measure(ch, q)
            kinds.append(kind)
            if kind != 'no_signal':
                break
        if kinds == ['no_signal', 'no_signal']:
            self.known[ch] = clip(poly, e, float(e @ anchor + cut))
            if not len(self.known[ch]):
                raise RuntimeError('Empty paired-silence set')
            self.pair_negative_cuts += 1
        self.log(dict(event='local', channel=ch, step=step,
                      paired_cut=kinds == ['no_signal', 'no_signal'],
                      radius_before_m=r, probe_radius_bound_m=float(bound), results=kinds))
        if self.config.share:
            self.share(self.position.copy(), exclude=ch)

    def run(self):
        result = super().run()
        result.update(refinement=self.refinement, finished_locally=self.finished_locally,
                      probe_fallbacks=self.probe_fallbacks, skipped_after_count=self.skipped_after_count,
                      center_attempts=self.center_attempts)
        return result
