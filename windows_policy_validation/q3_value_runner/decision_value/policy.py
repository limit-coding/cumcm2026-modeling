"""Public-belief macro policy. Model parameters are supplied, never loaded here.

The intervention hook is for training: it selects a legal public candidate once,
then resumes the fixed continuation policy. No truth enters this controller.
"""
from dataclasses import replace
import hashlib
import json
import math
import numpy as np
from released_transfer_model import Hybrid
from guarded_policy import GuardedFusion
from geometry3 import circle, clear_point, route_order
from reference_b import overhead
from decision_learning.policy import DecisionPolicy, radius_feature


FEATURES = (
    "delta_route_s", "delta_latency_s", "delta_first_move_s", "scan", "baseline_scan",
    "scan_cost_s", "coverage_fraction", "radius", "radius_log", "ready",
    "persist", "uncertainty_s", "nearby_known", "next_leg_s", "nearest_other_s",
    "known_fraction", "unknown_fraction", "remaining_fraction", "mean_radius_log",
    "baseline_first_s", "baseline_radius_log", "baseline_ready", "baseline_uncertainty_s",
    "outward_alignment", "clear_move_s", "step_fraction", "early_found_fraction",
)


def public_digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def predict(model, features):
    if model["feature_names"] != list(FEATURES):
        raise ValueError("Value feature schema differs")
    # Match scikit-learn tree prediction's float32 feature conversion exactly.
    x = np.asarray(features, np.float32)
    predictions = []
    for tree in model["trees"]:
        node = 0
        while tree["left"][node] != -1:
            node = tree["left"][node] if x[tree["feature"][node]] <= tree["threshold"][node] else tree["right"][node]
        predictions.append(tree["value"][node])
    return float(np.mean(predictions))


class ValuePolicy(Hybrid):
    def __init__(self, transport, config, decision_log=None, *, model=None, margin_s=5., intervention=None):
        super().__init__(transport, config, decision_log, research_variant="bounded")
        self.sense.options = replace(self.sense.options, future_weight=.5)
        self.value_model = model
        self.margin_s = float(margin_s)
        self.intervention = intervention
        self.macro_step = 0
        self.last_target = None
        self.value_stats = dict(choices=0, changes=0, interventions=0, candidates=0)

    def choose_plan(self, points, search_cells):
        baseline = GuardedFusion.choose_plan(self, points, search_cells)
        order0, coords, metrics = baseline
        first0 = order0[0]
        targets = sorted(self.known)
        known_indices = set(range(len(targets)))
        candidates = {first0: baseline}
        for first in range(len(points)):
            if first == first0:
                continue
            rest = [j for j in range(len(points)) if j != first]
            tail = route_order(coords[first], [coords[j] for j in rest], True)
            candidates[first] = ([first] + [rest[j] for j in tail], coords, metrics)
        radii = {i: circle(self.known[ch])[1] for i, ch in enumerate(targets)}
        residuals = {i: overhead(self.known[ch]) for i, ch in enumerate(targets)}
        travel0, latency0 = DecisionPolicy.route_features(self.position, baseline, known_indices)
        distance0 = float(np.linalg.norm(coords[first0] - self.position)) / 5.
        mean_radius = float(np.mean([radius_feature(r) for r in radii.values()])) if radii else 0.
        rows = []
        for first, candidate in candidates.items():
            order, locations, _ = candidate
            scan = first in search_cells
            travel, latency = DecisionPolicy.route_features(self.position, candidate, known_indices)
            q = locations[first]
            move = float(np.linalg.norm(q - self.position)) / 5.
            radius = 0. if scan else radii[first]
            nearby = sum(np.linalg.norm(points[j] - q) < 500. for j in known_indices if j != first)
            others = [float(np.linalg.norm(points[j] - q)) / 5. for j in known_indices if j != first]
            nxt = float(np.linalg.norm(locations[order[1]] - q)) / 5. if len(order) > 1 else 0.
            cp = None if scan else clear_point(self.known[targets[first]], self.position)
            clear_move = move if cp is None else float(np.linalg.norm(cp - self.position)) / 5.
            delta = q - self.position
            alignment = float(q @ delta) / max(1., float(np.linalg.norm(q) * np.linalg.norm(delta)))
            features = [travel - travel0, latency - latency0, move - distance0,
                        float(scan), float(first0 in search_cells), float(scan) * 6. * len(self.unknown),
                        search_cells[first].area / max(1., self.remaining.area) if scan else 0.,
                        radius / 1000., radius_feature(radius), float(not scan and radius <= 19.8),
                        float(not scan and targets[first] == self.last_target), 0. if scan else residuals[first],
                        float(nearby) / 8., nxt, min(others, default=0.), len(targets) / 16.,
                        len(self.unknown) / 20., self.remaining.area / (math.pi * 1800.**2), mean_radius,
                        distance0, radius_feature(radii.get(first0, 0.)),
                        float(first0 in known_indices and radii[first0] <= 19.8), residuals.get(first0, 0.),
                        alignment, clear_move, min(1., self.macro_step / 40.),
                        (len(self.known) + len(self.cleared)) / 16.]
            action = f"target:{targets[first]}" if not scan else f"scan:{first - len(targets)}"
            rows.append(dict(first=first, action=action, features=list(map(float, features)), baseline=first == first0))
        state = dict(step=self.macro_step, point=self.position.tolist(), virtual_time_s=self.virtual_time,
                     channel=int(self.channel), known={str(ch): p.tolist() for ch, p in sorted(self.known.items())},
                     unknown=sorted(self.unknown), remaining_wkb=self.remaining.wkb_hex)
        signature = public_digest(state)
        selected = 0
        predictions = [0.] * len(rows)
        if self.value_model is not None:
            predictions = [0. if r["baseline"] else predict(self.value_model, r["features"]) for r in rows]
            best = min(range(len(rows)), key=lambda k: (predictions[k], k))
            if predictions[best] < -self.margin_s:
                selected = best
        if self.intervention is not None and self.macro_step == self.intervention["step"]:
            if signature != self.intervention["state_signature"]:
                raise ValueError("Intervention prefix does not reproduce the public state")
            found = [i for i, r in enumerate(rows) if r["action"] == self.intervention["action"]]
            if len(found) != 1:
                raise ValueError("Intervention candidate is not uniquely available")
            selected = found[0]
            self.value_stats["interventions"] += 1
        self.log(dict(event="rollout_choice", step=self.macro_step, state_signature=signature,
                      virtual_time_s=self.virtual_time, from_point=self.position.tolist(), chosen=selected,
                      candidates=rows, predicted_delta_s=predictions))
        self.value_stats["choices"] += 1
        self.value_stats["changes"] += int(selected != 0)
        self.value_stats["candidates"] += len(rows)
        self.macro_step += 1
        first = rows[selected]["first"]
        self.last_target = targets[first] if first < len(targets) else None
        result = candidates[first]
        if self.info:
            for _ in range(self.sense.options.max_insertions):
                if not self.sense.information_step(result[1][first]):
                    break
        return result

    def run(self):
        result = super().run()
        result.update(value_stats=self.value_stats, value_margin_s=self.margin_s,
                      value_model_loaded=self.value_model is not None)
        if self.intervention is not None and self.value_stats["interventions"] != 1:
            result.update(complete=False, stop_reason="training intervention was not executed exactly once")
        return result
