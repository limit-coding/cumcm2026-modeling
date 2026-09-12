import importlib.util
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('portable_runner', ROOT/'run.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
from jammer_sim.client import LocalTransport, HttpTransport
from jammer_sim.engine import Session
from directional import DirectionalSession
from scene_factory import case


def signature(path):
    events = [json.loads(line) for line in path.read_text().splitlines()]
    return [(e['path'], {k:v for k,v in e['request'].items() if k in ('position','channel')})
            for e in events if e['kind']=='request']


class RunnerTests(unittest.TestCase):
    def test_local_http_equivalence(self):
        runner.verify_sources()
        for policy in ('learned', 'bounded','rl4','rl6','combo35'):
            with self.subTest(policy=policy), tempfile.TemporaryDirectory() as tmp:
                question=4 if policy in ('rl4','rl6','combo35') else 3
                scenario, directions = case(question,10,42,'uniform','hashed',1)
                local = Session(scenario) if question==3 else DirectionalSession(scenario,directions)
                remote = Session(scenario,robot_id='mock-team') if question==3 else DirectionalSession(scenario,directions,robot_id='mock-team')

                class Handler(BaseHTTPRequestHandler):
                    def do_POST(self):
                        status, payload = remote.dispatch(self.path, self.rfile.read(int(self.headers['Content-Length'])))
                        data = json.dumps(payload).encode()
                        self.send_response(status)
                        self.send_header('Content-Type','application/json')
                        self.send_header('Content-Length',str(len(data)))
                        self.end_headers(); self.wfile.write(data)

                    def log_message(self, *args):
                        pass

                with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
                    thread = threading.Thread(target=server.serve_forever, daemon=True)
                    thread.start()
                    try:
                        a = runner.execute(Path(tmp)/'local', policy, LocalTransport(local.dispatch),
                                           source='synthetic_not_official', evaluation=local.evaluation)
                        b = runner.execute(Path(tmp)/'http', policy, HttpTransport(f'http://127.0.0.1:{server.server_port}'), robot_id='mock-team')
                    finally:
                        server.shutdown(); thread.join()
                self.assertTrue(a['local_valid'])
                self.assertEqual(a['question'],question)
                self.assertEqual(b['status'],'completed_pending_official_verification')
                self.assertFalse(b['official_full_clear_verified'])
                self.assertIsNone(b['official_total'])
                self.assertEqual(remote.evaluation()['cleared_fraction'],1)
                self.assertEqual(a['observed_virtual_time_s'], b['observed_virtual_time_s'])
                self.assertEqual(signature(Path(tmp)/'local/events.jsonl'), signature(Path(tmp)/'http/events.jsonl'))

    def test_network_failure_preserves_logs(self):
        class Broken:
            def post(self, path, payload):
                raise OSError('mock disconnected')
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'failed'
            result = runner.execute(out,'learned',Broken())
            self.assertFalse(result['result']['complete'])
            summary = json.loads((out/'summary.json').read_text())
            self.assertEqual(summary['status'],'incomplete')
            self.assertIn('OSError',summary['result']['stop_reason'])
            self.assertFalse(summary['official_full_clear_verified'])
            events = [json.loads(line) for line in (out/'events.jsonl').read_text().splitlines()]
            self.assertEqual(sum(e['kind']=='network_error' for e in events),6)
            self.assertEqual([e['path'] for e in events if e['kind']=='request'],['/enter','/exit'])

    def test_cli_checks_and_rejects_official_seed(self):
        check = subprocess.run([sys.executable,str(ROOT/'run.py'),'--check'], capture_output=True)
        self.assertEqual(check.returncode,0,check.stderr)
        bad = subprocess.run([sys.executable,str(ROOT/'run.py'),'--seed','42','--robot-id','mock-team'], capture_output=True)
        self.assertEqual(bad.returncode,2,bad.stderr)


if __name__=='__main__':
    unittest.main()
