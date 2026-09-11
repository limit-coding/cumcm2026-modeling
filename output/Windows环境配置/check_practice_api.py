"""Four-action interface check. Start a PRACTICE test in the simulator first."""
import argparse
import json
import time
import uuid
from datetime import datetime
from pathlib import Path

import requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot-id", required=True)
    parser.add_argument("--practice", action="store_true", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    logs = root / "logs"
    logs.mkdir(exist_ok=True)
    log_path = logs / f"interface-check-{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    session = requests.Session()
    session.trust_env = False
    records = []

    def action(path, **fields):
        payload = {
            "arena_id": "default",
            "robot_id": args.robot_id,
            "request_id": f"check-{uuid.uuid4().hex}",
            **fields,
        }
        for attempt in range(3):
            try:
                response = session.post(
                    "http://127.0.0.1:2026" + path,
                    json=payload,
                    timeout=(3, 15),
                )
                break
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 2:
                    raise
                time.sleep(1)
        record = {
            "path": path,
            "request": {**payload, "robot_id": "<provided-at-runtime>"},
            "http_status": response.status_code,
            "response": response.json(),
        }
        records.append(record)
        log_path.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
            encoding="utf-8",
        )
        print(path, json.dumps(record["response"], ensure_ascii=False), flush=True)
        response.raise_for_status()
        if record["response"].get("accepted") is not True:
            raise RuntimeError(f"{path} rejected; see {log_path}")
        return record["response"]

    print("PRACTICE interface check only; not an algorithm benchmark.", flush=True)
    try:
        action("/enter")
        try:
            action("/measure", position={"x": 0, "y": 0}, channel=1)
            action("/clear", position={"x": 0, "y": 0}, channel=1)
        finally:
            action("/exit")
    finally:
        session.close()
    print("PASS: all four simulator endpoints accepted requests.")
    print("Log:", log_path)


if __name__ == "__main__":
    main()
