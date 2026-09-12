"""Observation-only strategy API, interchangeable local and HTTP transports."""
from copy import deepcopy
import http.client
import json
from pathlib import Path
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
import uuid


class JsonlWriter:
    def __init__(self, path):
        self.stream = Path(path).open("x", encoding="utf-8")
        self.lock = threading.Lock()

    def __call__(self, data):
        with self.lock:
            self.stream.write(json.dumps(data, ensure_ascii=False, allow_nan=False) + "\n")
            self.stream.flush()

    def close(self):
        self.stream.close()


class LocalTransport:
    def __init__(self, dispatch):
        # Interface boundary, not a hostile-code sandbox. No truth getter exposed.
        self.__dispatch = dispatch

    def post(self, path, payload):
        return self.__dispatch(path, json.dumps(payload, allow_nan=False).encode("utf-8"))


class HttpTransport:
    def __init__(self, base_url, timeout=5):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = build_opener(ProxyHandler({}))

    def post(self, path, payload):
        request = Request(self.base_url + path, json.dumps(payload, allow_nan=False).encode("utf-8"),
                          {"Content-Type": "application/json"}, method="POST")
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))


class ActionRejected(RuntimeError):
    def __init__(self, status, response):
        self.status, self.response = status, response
        super().__init__(f"action rejected: HTTP {status}, {response}")


class Robot:
    """Only this object is given to the policy; retries preserve the entire action."""
    def __init__(self, transport, robot_id="local-robot", log=None, retries=2, prefix=None):
        self.__transport = transport
        self.robot_id = robot_id
        self.log = log or (lambda row: None)
        self.retries = retries
        self.prefix = prefix or uuid.uuid4().hex
        self.counter = 0
        self.position = (0.0, 0.0)
        self.channel = 1
        self.virtual_time_s = 0
        self.cleared_channels = set()
        self.deadline = None
        self._serial = threading.Lock()

    def action(self, path, **fields):
        if not self._serial.acquire(blocking=False):
            raise RuntimeError("Robot actions must be serial")
        try:
            self.counter += 1
            payload = dict(arena_id="default", robot_id=self.robot_id,
                           request_id=f"{self.prefix}-{self.counter}", **fields)
            self.log(dict(kind="request", path=path, request=deepcopy(payload), monotonic_s=time.monotonic()))
            for attempt in range(self.retries + 1):
                self.log(dict(kind="attempt", request_id=payload["request_id"], attempt=attempt,
                              monotonic_s=time.monotonic()))
                try:
                    status, response = self.__transport.post(path, payload)
                except (OSError, URLError, http.client.HTTPException) as exc:
                    self.log(dict(kind="network_error", request_id=payload["request_id"], attempt=attempt,
                                  error=type(exc).__name__, outcome="unknown", monotonic_s=time.monotonic()))
                    if attempt == self.retries:
                        raise
                    continue
                self.log(dict(kind="response", path=path, request_id=payload["request_id"],
                              attempt=attempt, http_status=status, response=response, monotonic_s=time.monotonic()))
                if status != 200 or response.get("accepted") is not True:
                    raise ActionRejected(status, response)
                self.virtual_time_s = response["virtual_time_s"]
                if path in ("/measure", "/clear"):
                    self.position = (float(fields["position"]["x"]), float(fields["position"]["y"]))
                if path == "/measure":
                    self.channel = int(fields["channel"])
                if path == "/clear" and response["clear_result"] == "success":
                    self.cleared_channels.add(int(fields["channel"]))
                if path == "/enter":
                    self.deadline = time.monotonic() + response["remaining_real_duration_s"]
                return response
            raise AssertionError("unreachable")
        finally:
            self._serial.release()

    def enter(self):
        return self.action("/enter")

    def measure(self, x, y, channel):
        return self.action("/measure", position=dict(x=x, y=y), channel=channel)

    def clear(self, x, y, channel):
        return self.action("/clear", position=dict(x=x, y=y), channel=channel)

    def exit(self):
        return self.action("/exit")
