"""Connect one already prepared session. Does not start practice/formal tests."""
from pathlib import Path
import sys,argparse,json,time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent/'B题第三问/simulator'))
from jammer_sim.client import Robot,HttpTransport,JsonlWriter
from controller4 import Controller,Config


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-url',default='http://127.0.0.1:2026')
    p.add_argument('--robot-id',required=True)
    p.add_argument('--mode',choices=['local','practice','formal'],default='local')
    p.add_argument('--config',type=Path,default=ROOT/'results/selected_config.json')
    p.add_argument('--run-dir',type=Path,required=True)
    a=p.parse_args();a.run_dir.mkdir(parents=True,exist_ok=False)
    cfg=json.loads(a.config.read_text());events=JsonlWriter(a.run_dir/'events.jsonl');decisions=JsonlWriter(a.run_dir/'decisions.jsonl')
    robot=Robot(HttpTransport(a.base_url),robot_id=a.robot_id,log=events)
    (a.run_dir/'run.json').write_text(json.dumps(dict(operator_declared_mode=a.mode,
      base_url=a.base_url,config=cfg,started_unix=time.time(),official_case_code=None,original_encrypted_log=None),indent=2))
    try:
        result=Controller(lambda path,fields:robot.action(path,**fields),Config(**cfg),decisions).run()
        result.update(source='http_observations_pending_external_verification',operator_declared_mode=a.mode)
        (a.run_dir/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:events.close();decisions.close()

if __name__=='__main__':main()
