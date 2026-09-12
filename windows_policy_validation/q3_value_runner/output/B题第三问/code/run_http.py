"""Run one manually prepared official/practice HTTP session; never starts GUI tests."""
from pathlib import Path
import argparse
from dataclasses import asdict
import json
import sys
import time
import hashlib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'simulator'))
from jammer_sim.client import Robot, HttpTransport, JsonlWriter
from controller import Controller, Config


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-url',default='http://127.0.0.1:2026')
    p.add_argument('--robot-id',required=True)
    p.add_argument('--mode',choices=['practice','formal'],required=True,
                   help='Operator declaration; public API cannot verify the GUI mode')
    p.add_argument('--case-code',default=None)
    p.add_argument('--config',type=Path,default=ROOT/'results/selected_config.json')
    p.add_argument('--run-dir',type=Path,required=True)
    args=p.parse_args()
    args.run_dir.mkdir(parents=True,exist_ok=False)
    config=Config(**json.loads(args.config.read_text()))
    events=JsonlWriter(args.run_dir/'events.jsonl')
    decisions=JsonlWriter(args.run_dir/'decisions.jsonl')
    robot=Robot(HttpTransport(args.base_url,timeout=5),robot_id=args.robot_id,log=events)
    meta=dict(source='official_http_pending_verification',operator_declared_mode=args.mode,
              case_code=args.case_code,config=asdict(config),started_unix=time.time(),
              official_practice_total=None,original_encrypted_log=None)
    (args.run_dir/'run.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
    try:
        result=Controller(lambda path,fields:robot.action(path,**fields),config,decisions).run()
        result.update(source='official_http_observations',case_code=args.case_code,
                      operator_declared_mode=args.mode)
        (args.run_dir/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        events.close()
        decisions.close()


if __name__=='__main__':
    main()
