"""Recompute public metrics from append-only request/response logs."""
import json
import math
from pathlib import Path


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def summarize_events(events):
    requests, completed, rejected = {}, {}, set()
    issues = []
    position, channel = (0.0, 0.0), 1
    costs = dict(move=0, switch=0, measure=0, optical=0, laser=0)
    cleared = set()
    virtual_us = 0
    distance = 0.0
    measurements = failed_clear = retries = 0
    entered_at = exited_at = None
    accepted_count = 0
    for event in events:
        kind = event["kind"]
        if kind == "request":
            key = event["request"]["request_id"]
            if key in requests and requests[key]["request"] != event["request"]:
                issues.append(f"request ID changed: {key}")
            requests[key] = event
        elif kind == "attempt":
            retries += event["attempt"] > 0
        elif kind == "response":
            key, response = event["request_id"], event["response"]
            if key not in requests:
                issues.append(f"response without request: {key}")
                continue
            if event["http_status"] != 200 or response.get("accepted") is not True:
                rejected.add(key)
                continue
            if key in completed:
                if response != completed[key]:
                    issues.append(f"duplicate response changed: {key}")
                continue
            completed[key] = response
            accepted_count += 1
            request = requests[key]["request"]
            path = requests[key]["path"]
            if path == "/enter":
                if entered_at is not None:
                    issues.append("multiple accepted enter actions")
                entered_at = event["monotonic_s"]
            elif entered_at is None:
                issues.append("accepted action before enter")
            if path in ("/measure", "/clear"):
                p = (request["position"]["x"], request["position"]["y"])
                step_distance = math.dist(position, p)
                distance += step_distance
                move_us = round(step_distance / 5 * 1_000_000)
                costs["move"] += move_us
                virtual_us += move_us
                position = p
                ch = int(request["channel"])
                if path == "/measure":
                    switch_us = int(ch != channel) * 1_000_000
                    costs["switch"] += switch_us
                    costs["measure"] += 5_000_000
                    virtual_us += switch_us + 5_000_000
                    channel = ch
                    measurements += 1
                else:
                    success = response.get("clear_result") == "success"
                    if success and ch in cleared:
                        issues.append(f"target cleared twice: {ch}")
                    if success:
                        cleared.add(ch)
                    else:
                        failed_clear += 1
                    costs["optical"] += 3_000_000
                    costs["laser"] += 2_000_000 * success
                    virtual_us += 3_000_000 + 2_000_000 * success
            elif path == "/exit":
                exited_at = event["monotonic_s"]
            # Independently recomputed; a different rounding convention may
            # require tolerance when analyzing future official runs.
            if abs(response["virtual_time_s"] - virtual_us / 1_000_000) > 0.0000011:
                issues.append(f"virtual time mismatch: {key}")
    unknown = sorted(requests.keys() - completed.keys() - rejected)
    n = len(cleared)
    return dict(cleared_count=n, cleared_channels=sorted(cleared), virtual_time_s=virtual_us / 1_000_000,
                average_clear_time_s=virtual_us / 1_000_000 / n if n else None,
                movement_distance_m=distance, cost_seconds={k: v / 1_000_000 for k, v in costs.items()},
                measurement_count=measurements, failed_clear_count=failed_clear,
                accepted_actions=accepted_count, retry_count=retries, rejected_requests=sorted(rejected),
                unknown_requests=unknown, integrity_issues=issues,
                clean_exit=exited_at is not None,
                local_observed_runtime_s=exited_at - entered_at if entered_at is not None and exited_at is not None else None,
                integrity_ok=not issues and not unknown)


def verify_evaluation(public, truth):
    mismatches = []
    for key in ("cleared_count", "cleared_channels", "virtual_time_s", "accepted_actions", "cost_seconds"):
        if public[key] != truth[key]:
            mismatches.append(key)
    if not math.isclose(public["movement_distance_m"], truth["movement_distance_m"], abs_tol=1e-7):
        mismatches.append("movement_distance_m")
    return {"matches_truth_accounting": not mismatches, "mismatched_fields": mismatches}
