"""State-dependent candidate policy; no simulator, scenario or truth access.

Geometry certifies reception, clearing and coverage. Learned scores choose among
certified plans/measurement locations. Episodic training lives outside this file.
"""
from dataclasses import replace
import math
import numpy as np

from released_transfer_model import Hybrid
from transfer_policy import Sensing
from guarded_policy import GuardedFusion
from geometry3 import circle, clear_point, next_measure, route_order
from reference_b import sensor_candidates, overhead


# name: (lower, upper, initial); all scores are expressed in seconds.
SPACE = {
    "bundle_weight": (0., 1.5, .5),
    "bundle_radius": (-.75, .75, 0.),
    "bundle_density": (-.75, .75, 0.),
    "bundle_threshold": (0., 6., 2.),
    "detour": (0., 90., 30.),
    "local_future": (.15, 1.75, 1.),
    "local_radius": (-.75, .75, 0.),
    "local_continue": (0., 1., 0.),
    "local_ready": (0., 30., 0.),
    "macro_latency": (0., .75, .25),
    "macro_first": (-.25, .75, 0.),
    "macro_scan": (-1., 1., 0.),
    "macro_coverage": (-100., 100., 0.),
    "macro_ready": (0., 80., 0.),
    "macro_persist": (0., 80., 0.),
    "macro_uncertainty": (-.75, 1.5, 0.),
    "macro_guard": (0., 80., 20.),
}
DEFAULTS = {k: v[2] for k, v in SPACE.items()}
MODES = ("identity", "sensing", "local", "macro", "joint")


def parameters(values=None):
    result = dict(DEFAULTS)
    if values is not None:
        if set(values) - set(SPACE):
            raise ValueError("Unknown decision parameter")
        result.update(values)
    for key, value in result.items():
        lo, hi, _ = SPACE[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not lo <= value <= hi:
            raise ValueError(f"Invalid decision parameter {key}: {value}")
        result[key] = float(value)
    return result


def radius_feature(radius):
    return float(np.clip(math.log2(max(radius, 19.8) / 19.8) / 6., 0., 1.))


class DecisionSensing(Sensing):
    def extra_bundle(self, q, exclude=None):
        if self.host.decision_mode not in ("sensing", "joint"):
            return super().extra_bundle(q, exclude)
        w = self.host.weights
        channels, net, detail = [], 0., []
        centers = {ch: circle(p)[0] for ch, p in self.known.items()}
        from geometry3 import bearing_clip
        for ch, poly in sorted(self.known.items()):
            if ch == exclude or not self.eligible(ch, q):
                continue
            center, radius = circle(poly)
            if np.linalg.norm(center - q) > 5:
                angle = math.degrees(math.atan2(center[1] - q[1], center[0] - q[0]))
                if circle(bearing_clip(poly, q, angle))[1] > .85 * radius:
                    continue
            pred = self.prediction(ch, q)
            density = min(1., sum(np.linalg.norm(c - center) < 500. for j, c in centers.items() if j != ch) / 4.)
            factor = float(np.clip(w["bundle_weight"] + w["bundle_radius"] * radius_feature(radius)
                                   + w["bundle_density"] * density, 0., 2.))
            benefit = factor * (overhead(poly) - pred["overhead"])
            start = self.channel if exclude is None else exclude
            fee = 5. + float(ch != start)
            if benefit - fee > w["bundle_threshold"]:
                channels.append(ch)
                net += fee - benefit
                detail.append(dict(channel=ch, benefit_s=benefit, fee_s=fee,
                                   effective_weight=factor, radius_feature=radius_feature(radius),
                                   density_feature=density, **pred))
        start = self.channel if exclude is None else exclude
        if start in channels:
            channels.remove(start)
            channels.insert(0, start)
        return channels, net, detail


class DecisionPolicy(Hybrid):
    def __init__(self, transport, config, decision_log=None, *, weights=None, mode="joint"):
        if mode not in MODES:
            raise ValueError(mode)
        super().__init__(transport, config, decision_log, research_variant="bounded")
        self.weights = parameters(weights)
        self.decision_mode = mode
        w = self.weights
        options = replace(self.sense.options, future_weight=w["bundle_weight"],
                          min_saving_s=w["bundle_threshold"], max_detour_m=w["detour"])
        self.sense = DecisionSensing(self, options)
        self.previous_target = None
        self.continuation = None
        self.decision_stats = dict(macro_choices=0, macro_changed=0, local_choices=0,
                                   local_changed=0, candidate_plans=0)

    @staticmethod
    def route_features(position, result, known_indices):
        order, coords, _ = result
        travel, arrivals = 0., []
        for k, idx in enumerate(order):
            travel += float(np.linalg.norm(coords[idx] - (position if k == 0 else coords[order[k - 1]]))) / 5.
            if idx in known_indices:
                arrivals.append(travel)
        return travel, float(np.mean(arrivals)) if arrivals else 0.

    def choose_plan(self, points, search_cells):
        # Call the pure planner before any sensing action changes the host state.
        baseline = GuardedFusion.choose_plan(self, points, search_cells)
        selected = baseline
        targets = sorted(self.known)
        if self.decision_mode in ("macro", "joint") and len(points) > 1:
            w = self.weights
            candidates = [baseline]
            _, base_coords, metrics = baseline
            # Every pending target and certified search region can be selected first.
            # The continuation is re-ordered; only the first macro-action executes.
            seen = {tuple(baseline[0])}
            for first in range(len(points)):
                rest = [j for j in range(len(points)) if j != first]
                tail = route_order(base_coords[first], [base_coords[j] for j in rest], True)
                order = [first] + [rest[j] for j in tail]
                if tuple(order) not in seen:
                    candidates.append((order, base_coords, metrics))
                    seen.add(tuple(order))
            known_indices = set(range(len(targets)))
            radii = {i: circle(self.known[ch])[1] for i, ch in enumerate(targets)}
            overheads = {i: overhead(self.known[ch]) for i, ch in enumerate(targets)}
            remaining_area = max(1., self.remaining.area)
            rows = []
            for index, candidate in enumerate(candidates):
                order, coords, _ = candidate
                first = order[0]
                travel, latency = self.route_features(self.position, candidate, known_indices)
                distance = float(np.linalg.norm(coords[first] - self.position)) / 5.
                scan = first in search_cells
                coverage = search_cells[first].area / remaining_area if scan else 0.
                ready = float(not scan and radii[first] <= 19.8)
                persist = float(not scan and targets[first] == self.previous_target)
                uncertainty = 0. if scan else overheads[first]
                changed = float(first != baseline[0][0])
                score = (travel + w["macro_latency"] * latency + w["macro_first"] * distance
                         + w["macro_scan"] * float(scan) * (6. * len(self.unknown))
                         + w["macro_coverage"] * coverage - w["macro_ready"] * ready
                         - w["macro_persist"] * persist + w["macro_uncertainty"] * uncertainty
                         + w["macro_guard"] * changed)
                rows.append(dict(index=index, first=first, score_s=score, travel_s=travel,
                                 latency_s=latency, first_move_s=distance, scan=scan,
                                 coverage=coverage, ready=ready, persist=persist,
                                 uncertainty_s=uncertainty, baseline_changed=bool(changed)))
            winner = min(range(len(rows)), key=lambda k: (rows[k]["score_s"], k))
            selected = candidates[winner]
            self.decision_stats["macro_choices"] += 1
            self.decision_stats["macro_changed"] += int(selected[0][0] != baseline[0][0])
            self.decision_stats["candidate_plans"] += len(candidates)
            self.log(dict(event="decision_macro", targets=targets, chosen=winner,
                          candidates=rows, from_point=self.position.tolist()))
        order, coords, _ = selected
        self.continuation = coords[order[1]].copy() if len(order) > 1 else None
        first = order[0]
        self.previous_target = targets[first] if first < len(targets) else None
        if self.info:
            for _ in range(self.sense.options.max_insertions):
                if not self.sense.information_step(coords[first]):
                    break
        return selected

    def localize(self, ch):
        if self.decision_mode not in ("local", "joint"):
            return super().localize(ch)
        if ch not in self.known:
            return
        step = self.local_steps.get(ch, 0)
        if step >= 18:
            raise RuntimeError("Per-channel localization step cap")
        poly = self.known[ch]
        center, radius = circle(poly)
        q = clear_point(poly, self.position)
        old = self.phase
        self.phase = "localize"
        try:
            if q is not None:
                self.clear(ch, q)
                return
            fallback = self.poor.get(ch, 0) or self.sense._poor.get(ch, 0) or step >= 3
            legacy = next_measure(poly, self.position, "center" if fallback else self.config.local, self.config.lateral)
            q, channels = legacy, []
            if not fallback:
                candidates = [legacy] + sensor_candidates(poly, self.position)
                ranked = []
                w = self.weights
                factor = float(np.clip(w["local_future"] + w["local_radius"] * radius_feature(radius), .05, 2.5))
                for point in candidates:
                    if np.max(np.linalg.norm(poly - point, axis=1)) > 999.5:
                        continue
                    extras, net, _ = self.sense.extra_bundle(point, exclude=ch)
                    pred = self.sense.prediction(ch, point)
                    immediate = float(np.linalg.norm(point - self.position)) / 5. + 5. + float(ch != self.channel)
                    base_score = immediate + pred["future"] + net
                    continuation = (0. if self.continuation is None else
                                    float(np.linalg.norm(point - self.continuation) - np.linalg.norm(center - self.continuation)) / 5.)
                    score = immediate + factor * pred["future"] + net + w["local_continue"] * continuation - w["local_ready"] * pred["ready"]
                    ranked.append((score, base_score, point, extras, dict(immediate_s=immediate,
                                  future_s=pred["future"], factor=factor, extra_net_s=net,
                                  continuation_s=continuation, ready=pred["ready"])))
                self.sense.stats["candidates"] += len(ranked)
                if ranked:
                    chosen = min(range(len(ranked)), key=lambda i: (ranked[i][0], i))
                    original = min(range(len(ranked)), key=lambda i: (ranked[i][1], i))
                    _, _, q, channels, _ = ranked[chosen]
                    self.sense.stats["dynamic_actions"] += 1
                    self.decision_stats["local_choices"] += 1
                    self.decision_stats["local_changed"] += int(np.linalg.norm(q - ranked[original][2]) > 1e-5)
                    self.log(dict(event="decision_local", channel=ch, chosen=chosen, reference=original,
                                  candidates=[dict(score_s=s, reference_score_s=b, point=p.tolist(), **detail)
                                              for s, b, p, _, detail in ranked]))
            else:
                self.sense.stats["center_fallbacks"] += 1
            self.sense.execute_bundle(q, channels, primary=ch)
            self.local_steps[ch] = step + 1
            if ch in self.known:
                self.poor[ch] = self.poor.get(ch, 0) + int(circle(self.known[ch])[1] > .8 * radius)
            if self.config.share_measurements:
                self.share(q, exclude=ch)
        finally:
            self.phase = old

    def run(self):
        result = super().run()
        result.update(decision_mode=self.decision_mode, decision_weights=self.weights,
                      decision_stats=self.decision_stats)
        return result
