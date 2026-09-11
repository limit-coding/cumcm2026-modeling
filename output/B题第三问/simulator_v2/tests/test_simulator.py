import concurrent.futures
from copy import deepcopy
import http.client
import json
import math
from pathlib import Path
import random
import tempfile
import threading
import unittest

from jammer_sim.analysis import summarize_events, verify_evaluation
from jammer_sim.baseline import BEARING_BOUND_DEG, constrain, coverage_stations, run
from jammer_sim.client import ActionRejected, HttpTransport, LocalTransport, Robot
from jammer_sim.engine import InterfaceClosed, Limits, Session
from jammer_sim.scenario import ERROR_MODELS, LAYOUTS, ErrorField, Scenario, Target, generate
from jammer_sim.server import make_server


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now

    def timestamp_ms(self):
        return 1_760_000_000_000 + int(self.now * 1000)


def fixture(*targets, mode="zero"):
    return Scenario(17, tuple(targets), error_model=mode, fixture=True)


def payload(key="id", **fields):
    return dict(arena_id="default", robot_id="local-robot", request_id=key, **fields)


def call(session, path, key="id", **fields):
    return session.dispatch(path, json.dumps(payload(key, **fields)).encode())


def action(session, path, key, x=0, y=0, channel=1):
    return call(session, path, key, position=dict(x=x, y=y), channel=channel)


class PhysicsTests(unittest.TestCase):
    def test_official_199_second_example(self):
        s = Session(fixture(), clock=FakeClock())
        self.assertEqual(call(s, "/enter")[1]["virtual_time_s"], 0)
        self.assertEqual(action(s, "/measure", "m1", 300, 400)[1]["virtual_time_s"], 105)
        self.assertEqual(action(s, "/measure", "m2", 300, 400, 2)[1]["virtual_time_s"], 111)
        self.assertEqual(action(s, "/clear", "c1", 300, 0, 3)[1]["virtual_time_s"], 194)
        self.assertEqual(action(s, "/measure", "m3", 300, 0, 2)[1]["virtual_time_s"], 199)
        self.assertEqual(call(s, "/exit", "exit")[1]["virtual_time_s"], 199)

    def test_near_boundary(self):
        s = Session(fixture(Target(1, 5, 0, 1000)))
        call(s, "/enter")
        self.assertEqual(action(s, "/measure", "at5")[1]["measure_result"], "near")
        r = action(s, "/measure", "above5", -0.00000001)[1]
        self.assertEqual(r["measure_result"], "direction")
        self.assertEqual(r["svd_deg"], 0)
        self.assertNotIn("svd_deg", action(s, "/measure", "below5", .01)[1])

    def test_reception_boundary_and_fixed_radius(self):
        s = Session(fixture(Target(1, 1000, 0, 1000)))
        call(s, "/enter")
        for key, x, expected in (("a", 0, "direction"), ("b", -1e-7, "no_signal"),
                                 ("c", 0, "direction"), ("d", 2200, "no_signal")):
            self.assertEqual(action(s, "/measure", key, x)[1]["measure_result"], expected)

    def test_clear_boundary_and_single_removal(self):
        s = Session(fixture(Target(3, 20, 0, 1000)))
        call(s, "/enter")
        fail = action(s, "/clear", "outside", -1e-6, channel=3)[1]
        self.assertEqual(fail["clear_result"], "no_target_in_range")
        self.assertEqual(s.channel, 1)
        self.assertEqual(action(s, "/clear", "at20", channel=3)[1]["clear_result"], "success")
        self.assertEqual(s.channel, 1)
        self.assertEqual(action(s, "/clear", "again", channel=3)[1]["clear_result"], "no_target_in_range")
        self.assertEqual(action(s, "/measure", "after", channel=3)[1]["measure_result"], "no_signal")
        self.assertEqual(s.evaluation()["cleared_count"], 1)

    def test_only_requested_channel_is_cleared(self):
        s = Session(fixture(Target(1, 0, 0, 1000), Target(2, 0, 0, 1500)))
        call(s, "/enter")
        action(s, "/clear", "one")
        self.assertEqual(action(s, "/measure", "two", channel=2)[1]["measure_result"], "near")

    def test_compass_and_wrap_rounding(self):
        for x, y, expected in ((100, 0, 0), (0, 100, 90), (-100, 0, 180), (0, -100, 270), (100, -.001, 0)):
            with self.subTest(x=x, y=y):
                s = Session(fixture(Target(1, x, y, 1000)))
                call(s, "/enter")
                self.assertEqual(action(s, "/measure", "m")[1]["svd_deg"], expected)

    def test_movement_uses_previous_clear_position(self):
        s = Session(fixture())
        call(s, "/enter")
        action(s, "/clear", "c", 30, 40, 20)
        self.assertEqual(action(s, "/measure", "m", 30, 40)[1]["virtual_time_s"], 18)

    def test_movement_is_microsecond_accumulation(self):
        s = Session(fixture())
        call(s, "/enter")
        for k in range(100):
            action(s, "/measure", str(k), 1 if k % 2 == 0 else 0, 1 if k % 2 == 0 else 0)
        self.assertEqual(s.virtual_us, 100 * (5_000_000 + round(math.sqrt(2) / 5 * 1e6)))

    def test_outside_domain_allowed(self):
        s = Session(fixture())
        call(s, "/enter")
        r = action(s, "/measure", "outside", 3000, -3000)[1]
        self.assertTrue(r["accepted"])
        self.assertEqual(r["measure_result"], "no_signal")

    def test_public_response_has_no_truth(self):
        s = Session(fixture(Target(1, 100, 0, 1000)))
        enter = call(s, "/enter")[1]
        self.assertEqual(set(enter), {"accepted", "real_timestamp_ms", "virtual_time_s", "max_virtual_duration_s", "max_real_duration_s", "remaining_real_duration_s"})
        reading = action(s, "/measure", "m")[1]
        self.assertEqual(set(reading), {"accepted", "real_timestamp_ms", "virtual_time_s", "measure_result", "svd_deg"})
        clear = action(s, "/clear", "c", 100)[1]
        self.assertEqual(set(clear), {"accepted", "real_timestamp_ms", "virtual_time_s", "clear_result"})


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.s = Session(fixture(), clock=FakeClock())
        call(self.s, "/enter", "enter")

    def assert_rejected_unchanged(self, data, status=400):
        before = (self.s.virtual_us, self.s.position, self.s.channel)
        actual, response = self.s.dispatch("/measure", json.dumps(data).encode())
        self.assertEqual(actual, status)
        self.assertEqual(response, dict(accepted=False, real_timestamp_ms=1_760_000_000_000, virtual_time_s=0))
        self.assertEqual(before, (self.s.virtual_us, self.s.position, self.s.channel))

    def test_bad_coordinates(self):
        for value in (float("nan"), float("inf"), -float("inf"), 2000000.01, -2000000.01, True, "0", None, 10**400):
            with self.subTest(value=str(value)[:30]):
                self.assert_rejected_unchanged(payload(position=dict(x=value, y=0), channel=1))

    def test_bad_channels(self):
        for channel in (True, False, 0, 21, -1, 1.5, "1", None):
            with self.subTest(channel=channel):
                self.assert_rejected_unchanged(payload(position=dict(x=0, y=0), channel=channel))
        self.assertTrue(action(self.s, "/measure", "float", channel=1.0)[1]["accepted"])

    def test_missing_unknown_and_mismatched_fields(self):
        good = payload(position=dict(x=300, y=400), channel=1)
        for key in good:
            bad = deepcopy(good)
            del bad[key]
            self.assert_rejected_unchanged(bad)
        for bad in ({**good, "typo": 1}, {**good, "arena_id": "wrong"}, {**good, "robot_id": "other"},
                    {**good, "position": dict(x=300, y=400, z=0)}):
            self.assert_rejected_unchanged(bad, 200)
        self.assertTrue(self.s.dispatch("/measure", json.dumps(good).encode())[1]["accepted"])

    def test_identifier_limits_and_format(self):
        for value in ("", "a" * 129, "\x00", "hidden\u200b", "\ud800", 1):
            bad = payload(value, position=dict(x=0, y=0), channel=1)
            self.assert_rejected_unchanged(bad)
        good = payload("中" * 42, position=dict(x=0, y=0), channel=1)
        self.assertTrue(self.s.dispatch("/measure", json.dumps(good).encode())[1]["accepted"])

    def test_strict_json(self):
        raw = json.dumps(payload(position=dict(x=0, y=0), channel=1)).encode()
        bad_bodies = [b'[]', b'null', b'\xef\xbb\xbf' + raw, b'\xff', b'{',
                      raw[:-1] + b', "channel": 2}', raw.replace(b'"x": 0', b'"x": 0, "x": 1'),
                      b'{"extra":' + b'[' * 16 + b'0' + b']' * 16 + b'}']
        for bad in bad_bodies:
            with self.subTest(body=bad[:50]):
                self.assertEqual(self.s.dispatch("/measure", bad)[0], 400)

    def test_path_method_and_media(self):
        raw = json.dumps(payload()).encode()
        for path in ("/enter/", "/enter?x=1", "/Enter", "/truth"):
            self.assertEqual(self.s.dispatch(path, raw)[0], 404)
        self.assertEqual(self.s.dispatch("/enter", raw, method="GET")[0], 405)
        for media in ("text/plain", "application/json; x=1", "application/json; charset=latin1", "application/json; charset=utf-8; x=1"):
            self.assertEqual(self.s.dispatch("/enter", raw, content_type=media)[0], 415)
        self.assertEqual(self.s.dispatch("/enter", raw, content_encoding="gzip")[0], 415)
        self.assertEqual(self.s.dispatch("/enter", b" " * 65537)[0], 413)
        self.assertEqual(self.s.dispatch("/enter", raw, content_type="application/json; charset=utf-8")[0], 200)

    def test_idempotency_immutable_response_and_conflicts(self):
        a = action(self.s, "/measure", "m", 300, 400)
        action(self.s, "/measure", "m2", 400, 400, 2)
        current = self.s.virtual_us
        self.assertEqual(action(self.s, "/measure", "m", 300.0, 400.0, 1.0), a)
        self.assertEqual(self.s.virtual_us, current)
        a[1]["virtual_time_s"] = -10
        self.assertEqual(action(self.s, "/measure", "m", 300, 400)[1]["virtual_time_s"], 105)
        self.assertEqual(action(self.s, "/measure", "m", 300, 401)[0], 409)
        self.assertEqual(action(self.s, "/clear", "m", 300, 400)[0], 409)

    def test_retried_clear_is_only_charged_once(self):
        s = Session(fixture(Target(1, 0, 0, 1000)))
        call(s, "/enter")
        first = action(s, "/clear", "remove")
        self.assertEqual(first, action(s, "/clear", "remove"))
        self.assertEqual(s.virtual_us, 5_000_000)
        self.assertEqual(s.evaluation()["cleared_count"], 1)

    def test_record_cap_local_assumption(self):
        s = Session(fixture(), limits=Limits(max_records=1))
        first = call(s, "/enter")
        self.assertEqual(call(s, "/enter"), first)
        self.assertEqual(action(s, "/measure", "m")[0], 429)

    def test_concurrent_different_action_rejected_same_action_waits(self):
        entered, release = threading.Event(), threading.Event()
        def slow_audit(row):
            if row["path"] == "/measure":
                entered.set()
                if not release.wait(2):
                    raise RuntimeError("test synchronization timeout")
        s = Session(fixture(), audit=slow_audit)
        call(s, "/enter")
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            first = pool.submit(action, s, "/measure", "m")
            self.assertTrue(entered.wait(2))
            self.assertEqual(action(s, "/measure", "other")[0], 409)
            same = pool.submit(action, s, "/measure", "m")
            release.set()
            self.assertEqual(first.result(), same.result())
        self.assertEqual(s.virtual_us, 5_000_000)


class LifecycleTests(unittest.TestCase):
    def test_before_enter_and_repeated_enter(self):
        s = Session(fixture())
        self.assertFalse(action(s, "/measure", "m")[1]["accepted"])
        self.assertFalse(call(s, "/exit", "e")[1]["accepted"])
        enter = call(s, "/enter", "e")
        self.assertTrue(enter[1]["accepted"])
        self.assertEqual(call(s, "/enter", "e"), enter)
        self.assertFalse(call(s, "/enter", "new")[1]["accepted"])

    def test_late_enter_returns_actual_remaining_seconds(self):
        clock = FakeClock()
        s = Session(fixture(), clock=clock)
        clock.now = 400.25
        self.assertEqual(call(s, "/enter")[1]["remaining_real_duration_s"], 1099)

    def test_real_deadline_exactly(self):
        clock = FakeClock()
        s = Session(fixture(), clock=clock)
        call(s, "/enter")
        clock.now = 1199.999
        self.assertTrue(action(s, "/measure", "last")[1]["accepted"])
        clock.now = 1200
        with self.assertRaises(InterfaceClosed):
            action(s, "/measure", "late")
        self.assertEqual(s.end_reason, "real_timeout")
        self.assertEqual(s.virtual_us, 5_000_000)

    def test_window_timeout_before_enter(self):
        clock = FakeClock()
        s = Session(fixture(), clock=clock)
        clock.now = 1500
        with self.assertRaises(InterfaceClosed):
            call(s, "/enter")
        self.assertEqual(s.end_reason, "window_timeout")
        self.assertIsNone(s.evaluation()["program_runtime_s"])

    def test_admitted_action_completes_when_real_deadline_crossed(self):
        class AdvancingField:
            def value(self, *args):
                clock.now = 1201
                return 0
        clock = FakeClock()
        s = Session(fixture(Target(1, 100, 0, 1000)), clock=clock)
        call(s, "/enter")
        s._field = AdvancingField()
        clock.now = 1199.9
        self.assertTrue(action(s, "/measure", "last")[1]["accepted"])
        self.assertEqual(s.virtual_us, 5_000_000)
        self.assertEqual(s.end_reason, "real_timeout")

    def test_crossing_virtual_limit_completes_one_action(self):
        s = Session(fixture(), limits=Limits(virtual_s=6))
        call(s, "/enter")
        action(s, "/measure", "m1")
        self.assertEqual(action(s, "/measure", "m2")[1]["virtual_time_s"], 10)
        self.assertEqual(s.end_reason, "virtual_timeout")
        with self.assertRaises(InterfaceClosed):
            call(s, "/exit", "e")

    def test_no_automatic_exit_when_all_targets_cleared(self):
        s = Session(fixture(Target(1, 0, 0, 1000)))
        call(s, "/enter")
        action(s, "/clear", "c")
        self.assertEqual(s.state, "active")
        self.assertTrue(action(s, "/measure", "m")[1]["accepted"])
        self.assertEqual(call(s, "/exit", "exit")[1]["exit_reason"], "user_exit")
        with self.assertRaises(InterfaceClosed):
            call(s, "/exit", "exit")

    def test_zero_clear_average_is_undefined(self):
        s = Session(generate())
        call(s, "/enter")
        call(s, "/exit", "exit")
        self.assertIsNone(s.evaluation()["average_clear_time_s"])

    def test_audit_disk_failure_ends_after_committed_action(self):
        def broken_writer(row):
            if row["path"] == "/clear":
                raise OSError("disk full")
        s = Session(fixture(Target(1, 0, 0, 1000)), audit=broken_writer)
        call(s, "/enter")
        with self.assertRaises(InterfaceClosed):
            action(s, "/clear", "c")
        self.assertEqual(s.evaluation()["cleared_count"], 1)
        self.assertEqual(s.virtual_us, 5_000_000)
        self.assertEqual(s.end_reason, "technical_error")
        self.assertTrue(s._cache["c"][1][1]["accepted"])


class ScenarioTests(unittest.TestCase):
    def test_all_generated_scenarios_obey_q3(self):
        for layout in LAYOUTS:
            for seed in range(30):
                s = generate(seed, layout=layout)
                self.assertTrue(10 <= len(s.targets) <= 16)
                self.assertEqual(len({t.channel for t in s.targets}), len(s.targets))
                for t in s.targets:
                    self.assertLessEqual(math.hypot(t.x, t.y), 1800)
                    self.assertTrue(1000 <= t.radius <= 1500)

    def test_scene_serialization_reproduces_all_data(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "scene.json"
            scene = generate(22, error_per_channel=True)
            scene.save(p)
            self.assertEqual(Scenario.load(p), scene)

    def test_invalid_scenes_rejected(self):
        for targets in ((Target(1, 1801, 0, 1000),), (Target(1, 0, 0, 999),),
                        (Target(1, 0, 0, 1000), Target(1, 1, 1, 1000)), (Target(21, 0, 0, 1000),)):
            with self.assertRaises(ValueError):
                fixture(*targets)
        with self.assertRaises(ValueError):
            Scenario(1, ())
        with self.assertRaises(ValueError):
            generate(count=9)

    def test_error_stationarity_bound_and_channel_assumptions(self):
        rng = random.Random(25)
        for mode in ERROR_MODELS:
            field = ErrorField(generate(17, error_model=mode))
            for _ in range(100):
                p = (rng.uniform(-2000, 2000), rng.uniform(-2000, 2000))
                v = field.value(*p, 1)
                self.assertTrue(-1 <= v <= 1)
                field.value(27, 81, 2)
                self.assertEqual(v, field.value(*p, 1))
                self.assertEqual(v, field.value(*p, 2))
            self.assertEqual(field.value(0, 0, 1), field.value(-0.0, 0.0, 1))
        per_channel = ErrorField(generate(17, error_model="hashed", error_per_channel=True))
        self.assertNotEqual(per_channel.value(0, 0, 1), per_channel.value(0, 0, 2))

    def test_repeated_observation_unchanged_after_other_actions(self):
        s = Session(fixture(Target(1, 100, 0, 1000), mode="hashed"))
        call(s, "/enter")
        first = action(s, "/measure", "a")[1]["svd_deg"]
        action(s, "/measure", "b", 400, 100, 2)
        self.assertEqual(action(s, "/measure", "c")[1]["svd_deg"], first)


class EndToEndTests(unittest.TestCase):
    def test_baseline_all_layouts_and_error_models(self):
        for layout in LAYOUTS:
            for mode in ERROR_MODELS:
                with self.subTest(layout=layout, mode=mode):
                    events = []
                    s = Session(generate(42, layout=layout, error_model=mode))
                    robot = Robot(LocalTransport(s.dispatch), log=events.append)
                    robot.enter()
                    stop = run(robot)
                    robot.exit()
                    public = summarize_events(events)
                    self.assertTrue(public["integrity_ok"])
                    self.assertTrue(verify_evaluation(public, s.evaluation())["matches_truth_accounting"])
                    self.assertEqual(s.evaluation()["cleared_fraction"], 1)
                    self.assertEqual(stop["reason"], "per_channel_continuous_coverage")

    def test_boundary_targets_and_near_origin(self):
        targets = tuple(Target(i + 1, 1800 * math.cos(i * math.pi / 5), 1800 * math.sin(i * math.pi / 5), 1000) for i in range(10))
        targets += (Target(11, 0, 0, 1000), Target(12, 5, 0, 1000))
        for mode in ERROR_MODELS:
            s = Session(Scenario(3, targets, error_model=mode))
            r = Robot(LocalTransport(s.dispatch))
            r.enter()
            run(r)
            r.exit()
            self.assertEqual(s.evaluation()["cleared_count"], 12)

    def test_second_station_geometric_margin(self):
        eps = math.radians(BEARING_BOUND_DEG)
        # The squared distance is convex in target distance; its maximum lies
        # at one of the radial endpoints. Probe the full angle interval too.
        worst = max(math.hypot(d * math.cos(eps * k / 100) - 750,
                               d * math.sin(eps * k / 100) - 150)
                    for d in (5, 1500) for k in range(-100, 101))
        self.assertLess(worst, 1000)

    def test_continuous_coverage_cell_corners(self):
        stations = coverage_stations()
        self.assertEqual(len(stations), 9)
        for x in (-1800, -600, 600, 1800):
            for y in (-1800, -600, 600, 1800):
                self.assertAlmostEqual(min(math.dist((x, y), p) for p in stations), 600 * math.sqrt(2))

    def test_lost_response_retry_preserves_id_and_counts_once(self):
        events, posted = [], []
        s = Session(fixture(Target(1, 0, 0, 1000)))
        class LoseClearResponse(LocalTransport):
            lost = False
            def post(self, path, data):
                posted.append(deepcopy(data))
                response = super().post(path, data)
                if path == "/clear" and not self.lost:
                    self.lost = True
                    raise ConnectionError("synthetic lost response after execution")
                return response
        robot = Robot(LoseClearResponse(s.dispatch), log=events.append)
        robot.enter()
        robot.clear(0, 0, 1)
        robot.exit()
        self.assertEqual(posted[1], posted[2])
        summary = summarize_events(events)
        self.assertTrue(summary["integrity_ok"])
        self.assertEqual(summary["cleared_count"], 1)
        self.assertEqual(summary["virtual_time_s"], 5)
        self.assertEqual(summary["retry_count"], 1)

    def test_network_failure_remains_unknown(self):
        events = []
        class BrokenTransport:
            def post(self, path, data):
                raise ConnectionError("closed")
        r = Robot(BrokenTransport(), log=events.append, retries=0)
        with self.assertRaises(ConnectionError):
            r.enter()
        result = summarize_events(events)
        self.assertFalse(result["integrity_ok"])
        self.assertEqual(len(result["unknown_requests"]), 1)

    def test_rejection_does_not_reset_client_state(self):
        s = Session(fixture())
        r = Robot(LocalTransport(s.dispatch))
        r.enter()
        r.measure(300, 400, 1)
        with self.assertRaises(ActionRejected):
            r.measure(9999999, 0, 1)
        self.assertEqual(r.virtual_time_s, 105)
        self.assertEqual(r.position, (300, 400))

    def test_summary_detects_missing_and_corrupted_records(self):
        events = []
        s = Session(fixture())
        r = Robot(LocalTransport(s.dispatch), log=events.append)
        r.enter()
        r.measure(300, 400, 1)
        r.exit()
        damaged = deepcopy(events)
        index = next(i for i, e in enumerate(damaged) if e["kind"] == "response" and e["path"] == "/measure")
        damaged[index]["response"]["virtual_time_s"] = 104
        self.assertFalse(summarize_events(damaged)["integrity_ok"])
        damaged = deepcopy(events)
        del damaged[index]
        self.assertEqual(len(summarize_events(damaged)["unknown_requests"]), 1)

    def test_policy_never_receives_truth_bearing_error_or_radius(self):
        logs = []
        s = Session(generate(12))
        r = Robot(LocalTransport(s.dispatch), log=logs.append)
        r.enter()
        run(r)
        r.exit()
        text = json.dumps(logs)
        for key in ("targets", "true_bearing_deg", "error_deg", "reception_radius_m", "total_targets", "seed"):
            self.assertNotIn('"' + key + '"', text)


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.s = Session(generate(45))
        self.server = make_server(self.s, port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .01})
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_full_http_policy_matches_local(self):
        remote = Robot(HttpTransport(self.url), prefix="paired")
        local_session = Session(generate(45))
        local = Robot(LocalTransport(local_session.dispatch), prefix="paired")
        for r in (remote, local):
            r.enter()
            run(r)
            r.exit()
        left, right = self.s.evaluation(), local_session.evaluation()
        for key in ("cleared_channels", "virtual_time_s", "cost_seconds", "accepted_actions", "movement_distance_m"):
            self.assertEqual(left[key], right[key])
        with self.assertRaises((OSError, http.client.HTTPException)):
            remote.measure(0, 0, 1)

    def test_raw_http_contract(self):
        cases = [("GET", "/enter", b"", {}, 405), ("POST", "/enter/", b"{}", {}, 404),
                 ("POST", "/enter", b"{}", {"Content-Type": "text/plain"}, 415),
                 ("POST", "/enter", b"{}", {"Content-Type": "application/json"}, 400),
                 ("POST", "/enter", b"x" * 65537, {"Content-Type": "application/json"}, 413)]
        for method, path, body, headers, expected in cases:
            with self.subTest(method=method, path=path, expected=expected):
                conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
                conn.request(method, path, body, headers)
                response = conn.getresponse()
                self.assertEqual(response.status, expected)
                self.assertFalse(json.loads(response.read())["accepted"])
                conn.close()


if __name__ == "__main__":
    unittest.main()
