import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from jammer_sim.benchmarks import physics_digest
from jammer_sim.gpu import filter_scalar
from jammer_sim.scheduler import RunLock, atomic_json, experiment, jobs_for, merge, read_json, run_parallel, worker_count


def small(**kwargs):
    return experiment(seeds=2, layouts=["uniform"], error_models=["smooth"], **kwargs)


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_recovery_does_not_terminate_live_lock_owner(self):
        process = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"],
                                   stdin=subprocess.PIPE)
        path = self.root / ".scheduler.lock"
        try:
            atomic_json(path, dict(pid=process.pid, host=socket.gethostname(), token="live"))
            with self.assertRaisesRegex(ValueError, "still alive"):
                with RunLock(self.root, recover=True):
                    self.fail("acquired a live process's lock")
            self.assertIsNone(process.poll())
            self.assertEqual(read_json(path)["token"], "live")
        finally:
            process.communicate(timeout=10)
        with RunLock(self.root, recover=True):
            self.assertEqual(read_json(path)["pid"], os.getpid())

    def test_worker_selection_and_validation(self):
        self.assertTrue(1 <= worker_count("auto") <= 4)
        self.assertGreaterEqual(worker_count("all"), 1)
        self.assertEqual(worker_count("7"), 7)
        for value in ("0", "-2", "bad"):
            with self.assertRaises(ValueError):
                worker_count(value)
        with self.assertRaises(ValueError):
            experiment(seeds=0)

    def test_spawn_parallel_matches_one_worker(self):
        config = small()
        a = run_parallel(self.root/"one", config, workers="1", progress=False)
        b = run_parallel(self.root/"two", config, workers="2", progress=False)
        self.assertTrue(a["all_passed"] and b["all_passed"])
        self.assertEqual(physics_digest(read_json(self.root/"one/results.json")), physics_digest(read_json(self.root/"two/results.json")))

    def test_partial_resume_preserves_completed_checkpoints(self):
        config = small()
        out = self.root/"resume"
        partial = run_parallel(out, config, workers="1", limit=1, progress=False, checkpoint_sync=False)
        self.assertFalse(partial["checkpoint_sync"])
        self.assertEqual(partial["completed"], 1)
        self.assertFalse(partial["complete"])
        saved = {p.name: p.read_bytes() for p in (out/"checkpoints").glob("*.json")}
        final = run_parallel(out, config, workers="2", resume=True, progress=False)
        self.assertTrue(final["all_passed"])
        for name, content in saved.items():
            self.assertEqual((out/"checkpoints"/name).read_bytes(), content)

    def test_resume_rejects_changed_experiment(self):
        out = self.root/"config"
        run_parallel(out, small(), workers="1", limit=0, progress=False)
        with self.assertRaises(ValueError):
            run_parallel(out, small(policy_params={"grid_step": 18}), resume=True, progress=False)
        self.assertFalse((out/".scheduler.lock").exists())

    def test_corrupt_checkpoint_is_not_silently_counted(self):
        out, config = self.root/"corrupt", small()
        run_parallel(out, config, workers="2", progress=False)
        path = next((out/"checkpoints").glob("*.json"))
        path.write_text('{"truncated":', encoding="utf-8")
        with self.assertRaises(ValueError):
            run_parallel(out, config, resume=True, progress=False)
        result = run_parallel(out, config, resume=True, repair_corrupt=True, workers="1", progress=False)
        self.assertTrue(result["all_passed"])
        self.assertEqual(len(list((out/"corrupt").iterdir())), 1)

    def test_static_shards_merge_exactly_without_duplicates(self):
        config = small()
        shards = []
        for index in range(3):
            out = self.root/f"shard{index}"
            run_parallel(out, config, workers="2", shard_count=3, shard_index=index, progress=False)
            shards.append(out)
        result = merge(shards, self.root/"merged")
        self.assertEqual(result["completed"], len(jobs_for(config)))
        self.assertTrue(result["all_passed"])
        with self.assertRaises(ValueError):
            merge(shards+[shards[0]], self.root/"duplicate")
        self.assertFalse((self.root/"duplicate").exists())

    def test_partial_merge_is_labelled_incomplete(self):
        config, out = small(), self.root/"shard"
        run_parallel(out, config, workers="1", shard_count=2, shard_index=0, progress=False)
        result = merge([out], self.root/"partial")
        self.assertFalse(result["complete"])
        self.assertEqual(result["pending"], 2)

    def test_crashed_worker_retried_in_new_process(self):
        config = small(policies=["tests.scheduler_fixtures:crash_once"], policy_params={"marker": str(self.root/"marker")})
        result = run_parallel(self.root/"crash_once", config, workers="1", max_retries=1, progress=False)
        self.assertTrue(result["all_passed"])

    def test_permanent_crash_is_bounded_and_checkpointed(self):
        config = small(policies=["tests.scheduler_fixtures:crash"])
        result = run_parallel(self.root/"crash", config, workers="1", max_retries=0, progress=False)
        self.assertTrue(result["complete"])
        self.assertEqual(result["failed"], 2)
        rows = read_json(self.root/"crash/results.json")
        self.assertTrue(all(r["result"]["exitcode"] == 7 for r in rows))

    def test_hung_job_is_terminated(self):
        config = small(policies=["tests.scheduler_fixtures:stall"])
        started = time.monotonic()
        result = run_parallel(self.root/"stall", config, workers="2", job_timeout=.15, max_retries=0, progress=False)
        self.assertEqual(result["failed"], 2)
        self.assertLess(time.monotonic()-started, 8)
        self.assertTrue(all(r["result"]["infrastructure_error"] == "job_timeout" for r in read_json(self.root/"stall/results.json")))

    def test_policy_failure_diagnostics_and_retry_history(self):
        config, out = small(policies=["tests.scheduler_fixtures:fail"]), self.root/"fail"
        first = run_parallel(out, config, workers="1", progress=False)
        self.assertEqual(first["failed"], 2)
        self.assertEqual(len(list((out/"failures").glob("*.json"))), 2)
        run_parallel(out, config, workers="1", resume=True, retry_failed=True, progress=False)
        self.assertEqual(len(list((out/"history").glob("*.json"))), 2)
        self.assertTrue(all(r["attempt"] == 2 for r in read_json(out/"results.json")))

    def test_lock_excludes_other_scheduler_and_recovers_dead_owner(self):
        out = self.root/"locked"
        out.mkdir()
        with RunLock(out):
            with self.assertRaises(ValueError):
                with RunLock(out):
                    pass
            with self.assertRaises(ValueError):
                with RunLock(out, recover=True):
                    pass
        atomic_json(out/".scheduler.lock", dict(pid=2_000_000_000, host=socket.gethostname(), token="dead"))
        with RunLock(out, recover=True):
            self.assertTrue((out/".scheduler.lock").exists())
        self.assertFalse((out/".scheduler.lock").exists())

    @unittest.skipIf(os.name == "nt", "SIGTERM graceful interruption test is Unix-specific")
    def test_sigterm_preserves_progress_and_stops_workers(self):
        out = self.root/"interrupted"
        root = Path(__file__).resolve().parents[1]
        process = subprocess.Popen([sys.executable,"-m","jammer_sim","parallel","--out",str(out),
                                    "--seeds","100","--workers","2"],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            deadline = time.monotonic()+10
            while time.monotonic() < deadline and not list((out/"checkpoints").glob("*.json")):
                if process.poll() is not None:
                    self.fail(process.communicate())
                time.sleep(.02)
            process.send_signal(signal.SIGTERM)
            stdout, stderr = process.communicate(timeout=10)
            self.assertEqual(process.returncode, 130, stdout+stderr)
            result = read_json(out/"summary.json")
            self.assertEqual(result["status"], "interrupted")
            self.assertGreater(result["completed"], 0)
            self.assertFalse(result["complete"])
            self.assertFalse((out/".scheduler.lock").exists())
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


class CandidateFilterTests(unittest.TestCase):
    def test_scalar_joint_radius_and_optical_constraints(self):
        points = [[1000,0],[999,0],[1001,0],[1500,0],[1501,0]]
        history = [dict(kind="direction", station=[0,0], bearing_deg=0), dict(kind="no_signal",station=[2000,0])]
        self.assertEqual(filter_scalar(points,history), [False,True,False,False,False])
        self.assertEqual(filter_scalar([[20,0],[20.1,0]], [dict(kind="no_target_in_range",station=[0,0])]), [False,True])

    def test_near_and_domain_boundaries(self):
        self.assertEqual(filter_scalar([[5,0],[5.0001,0]], [dict(kind="near",station=[0,0])]), [True,False])
        self.assertEqual(filter_scalar([[1800,0],[1800.1,0]], []), [True,False])


if __name__ == "__main__":
    unittest.main()
