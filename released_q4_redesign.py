"""Evidence-gated Q4 factory; accepts only the public transport and logger."""
from pathlib import Path
import json,hashlib,sys
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/第四问结构优化实验'
sys.path.insert(0,str(HERE))
import bootstrap_redesign
from q4_redesign import Redesign4
from controller4 import Config

def recommendation():
    decision=json.loads((HERE/'results/decision.json').read_text(encoding='utf-8'))
    canonical=json.loads((HERE/'canonical_source_hashes.json').read_text(encoding='utf-8'))
    if canonical.keys()!=decision['hashes'].keys():raise RuntimeError('Incomplete source manifest')
    for relative,expected in decision['hashes'].items():
        data=(ROOT/relative).read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected and hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()!=canonical[relative]:
            raise RuntimeError('Audited Q4 source/config changed: '+relative)
    choice=decision['recommended'];lane=decision['lanes'].get(choice,{})
    return choice if decision['adopt'] and lane.get('passed') and all(lane['gates'].values()) else 'base'

def create_controller(transport,decision_log=None):
    cfg=Config(**json.loads((ROOT/'output/B题第四问/results/selected_config.json').read_text(encoding='utf-8')))
    return Redesign4(transport,cfg,decision_log,research_variant=recommendation())
