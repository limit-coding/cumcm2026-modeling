"""Serialized physics and lifecycle. Never include truth in public responses."""
from copy import deepcopy
from dataclasses import dataclass
import math
import threading
import time

from .protocol import PATHS, ProtocolError, fingerprint, identifier, parse_body, validate
from .scenario import ErrorField, finite


class InterfaceClosed(ConnectionError):
    """Equivalent to a closed official interface; has no JSON response."""


class Clock:
    def monotonic(self):
        return time.monotonic()

    def timestamp_ms(self):
        return time.time_ns() // 1_000_000


@dataclass(frozen=True)
class Limits:
    window_s: float = 1500
    real_s: float = 1200
    virtual_s: float = 360000
    max_records: int = 200000  # Local protection assumption; official count unspecified.

    def __post_init__(self):
        if not all(finite(v) and v > 0 for v in (self.window_s, self.real_s, self.virtual_s)):
            raise ValueError("time limits must be finite and positive")
        if type(self.max_records) is not int or self.max_records <= 0:
            raise ValueError("max_records must be a positive integer")


class Session:
    def __init__(self, scenario, robot_id="local-robot", limits=None, clock=None, audit=None):
        if not identifier(robot_id, 64):
            raise ValueError("invalid robot_id")
        self.scenario = scenario
        self.robot_id = robot_id
        self.limits = limits or Limits()
        self.clock = clock or Clock()
        self._audit = audit
        self._field = ErrorField(scenario)
        self._targets = {t.channel: t for t in scenario.targets}
        self._cleared = set()
        self._cache = {}
        self._lock = threading.Lock()
        self._inflight = None
        self.state = "ready"
        self.end_reason = None
        self.opened_at = self.clock.monotonic()
        self.entered_at = None
        self.ended_at = None
        self.position = (0.0, 0.0)
        self.channel = 1
        self.virtual_us = 0
        self.action_count = 0
        self.components_us = dict(move=0, switch=0, measure=0, optical=0, laser=0)
        self.distance_m = 0.0

    def rejection(self, status=200):
        return status, {"accepted": False, "real_timestamp_ms": self.clock.timestamp_ms(), "virtual_time_s": 0}

    def _end(self, reason, at=None):
        self.state, self.end_reason = "ended", reason
        self.ended_at = self.clock.monotonic() if at is None else at

    def _expire(self):
        if self.state == "ended":
            return
        now = self.clock.monotonic()
        window_deadline = self.opened_at + self.limits.window_s
        real_deadline = math.inf if self.entered_at is None else self.entered_at + self.limits.real_s
        if now >= min(window_deadline, real_deadline):
            self._end("window_timeout" if window_deadline <= real_deadline else "real_timeout",
                      min(window_deadline, real_deadline))
        elif self.virtual_us >= round(self.limits.virtual_s * 1_000_000):
            self._end("virtual_timeout")

    def poll(self):
        # Do not expire an action already admitted before the deadline.
        with self._lock:
            self._expire()
            return self.state

    def abort(self):
        with self._lock:
            self._expire()
            if self.state != "ended":
                self._end("manual_abort")

    def dispatch(self, path, body, method="POST", content_type="application/json", content_encoding=None):
        if path not in PATHS:
            return self.rejection(404)
        if method != "POST":
            return self.rejection(405)
        try:
            data = parse_body(body, content_type, content_encoding)
            known = validate(path, data)
        except ProtocolError as exc:
            return self.rejection(exc.status)
        if not known or data["arena_id"] != "default" or data["robot_id"] != self.robot_id:
            return self.rejection()
        key, signature = data["request_id"], fingerprint(path, data)
        if not self._lock.acquire(blocking=False):
            if self._inflight is not None and self._inflight != (key, signature):
                return self.rejection(409)
            # Same in-flight action: wait for its original complete response.
            # The network endpoint may still close after an ending action.
            with self._lock:
                previous = self._cache.get(key)
                if previous and previous[0] == signature:
                    return deepcopy(previous[1])
                return self.rejection(409)
        try:
            self._expire()
            if self.state == "ended":
                raise InterfaceClosed("test ended")
            if key in self._cache:
                previous, response = self._cache[key]
                return deepcopy(response) if signature == previous else self.rejection(409)
            if (path == "/enter" and self.state != "ready"
                    or path != "/enter" and self.state != "active"):
                return self.rejection()
            if len(self._cache) >= self.limits.max_records:
                return self.rejection(429)
            self._inflight = (key, signature)
            response, audit_row = self._execute(path, data)
            self._cache[key] = (signature, deepcopy(response))
            if self._audit:
                try:
                    self._audit(audit_row)
                except Exception as exc:
                    # The action has already executed. Preserve its committed
                    # response, terminate the session and report an uncertain
                    # connection outcome rather than pretending it was rejected.
                    self._end("technical_error")
                    raise InterfaceClosed("audit persistence failed after action execution") from exc
            return response
        finally:
            self._inflight = None
            self._lock.release()

    def _execute(self, path, data):
        before = self.position
        fields, truth = {}, {}
        cost = dict(move=0, switch=0, measure=0, optical=0, laser=0)
        distance = 0.0
        if path == "/enter":
            self.state = "active"
            self.entered_at = self.clock.monotonic()
            remaining = min(self.limits.real_s, self.opened_at + self.limits.window_s - self.entered_at)
            fields = dict(max_virtual_duration_s=self.limits.virtual_s,
                          max_real_duration_s=self.limits.real_s,
                          remaining_real_duration_s=max(0, math.floor(remaining)))
        elif path == "/exit":
            self._end("user_exit")
            fields["exit_reason"] = "user_exit"
        else:
            point = (float(data["position"]["x"]), float(data["position"]["y"]))
            ch = int(data["channel"])
            target = self._targets.get(ch) if ch not in self._cleared else None
            target_distance = math.hypot(target.x - point[0], target.y - point[1]) if target else None
            truth = dict(target_present=target is not None, target_distance_m=target_distance)
            distance = math.dist(self.position, point)
            # Chosen tie convention: round each movement to nearest microsecond,
            # ties to even. The official document does not specify half ties.
            cost["move"] = round(distance / 5 * 1_000_000)
            if path == "/measure":
                cost["switch"] = 1_000_000 if ch != self.channel else 0
                cost["measure"] = 5_000_000
                self.channel = ch
                if target is None or target_distance > target.radius:
                    fields["measure_result"] = "no_signal"
                elif target_distance <= 5:
                    fields["measure_result"] = "near"
                else:
                    bearing = math.degrees(math.atan2(target.y - point[1], target.x - point[0])) % 360
                    error = self._field.value(*point, ch)
                    fields.update(measure_result="direction", svd_deg=round((bearing + error) % 360, 2) % 360)
                    truth.update(true_bearing_deg=bearing, error_deg=error,
                                 reception_radius_m=target.radius)
            else:
                success = target is not None and target_distance <= 20
                fields["clear_result"] = "success" if success else "no_target_in_range"
                cost["optical"] = 3_000_000
                cost["laser"] = 2_000_000 if success else 0
                if success:
                    self._cleared.add(ch)
            self.position = point
            self.distance_m += distance
            self.virtual_us += sum(cost.values())
            for k, v in cost.items():
                self.components_us[k] += v
        response = {"accepted": True, "real_timestamp_ms": self.clock.timestamp_ms(),
                    "virtual_time_s": self.virtual_us / 1_000_000, **fields}
        self.action_count += 1
        if self.state != "ended":
            self._expire()
        audit_row = {"action_index": self.action_count, "path": path,
                     "request": deepcopy(data), "response": deepcopy(response),
                     "from_position": list(before), "to_position": list(self.position),
                     "movement_distance_m": distance, "cost_us": cost, "truth": truth,
                     "state_after": self.state, "end_reason": self.end_reason}
        return (200, response), audit_row

    def evaluation(self):
        """Evaluator-only method. This object must never be supplied to a strategy."""
        self.poll()
        duration = None if self.entered_at is None else max(0.0, (
            self.ended_at if self.ended_at is not None else self.clock.monotonic()) - self.entered_at)
        n = len(self._cleared)
        return dict(source="synthetic_not_official", state=self.state, end_reason=self.end_reason,
                    total_targets=len(self._targets), cleared_count=n,
                    cleared_channels=sorted(self._cleared), remaining_channels=sorted(self._targets.keys() - self._cleared),
                    cleared_fraction=n / len(self._targets) if self._targets else None,
                    virtual_time_s=self.virtual_us / 1_000_000,
                    average_clear_time_s=self.virtual_us / 1_000_000 / n if n else None,
                    program_runtime_s=duration, movement_distance_m=self.distance_m,
                    cost_seconds={k: v / 1_000_000 for k, v in self.components_us.items()},
                    accepted_actions=self.action_count)
