"""Observation-only Q3 factory, gated by the completed mechanism-transfer audit."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/01_41机制迁移实验'
sys.path.insert(0,str(HERE))
import bootstrap_transfer
from transfer_policy import Hybrid
from controller import Config

def recommendation():
    decision=json.loads((HERE/'results/decision.json').read_text(encoding='utf-8'))
    canonical=json.loads((HERE/'canonical_source_hashes.json').read_text(encoding='utf-8'))
    if canonical.keys()!=decision['hashes'].keys():raise RuntimeError('Source manifest incomplete')
    for relative,expected in decision['hashes'].items():
        data=(ROOT/relative).read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected and hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()!=canonical[relative]:
            raise RuntimeError('Audited source/config changed: '+relative)
    return decision['selected'] if decision['adopt'] and all(decision['gates'].values()) else 'h000'

def create_controller(transport,decision_log=None):
    """Only public transport and decision logging enter the policy."""
    variant=recommendation()
    cfg=Config(**json.loads((ROOT/'output/B题第三问/results/selected_config.json').read_text(encoding='utf-8')))
    return Hybrid(transport,cfg,decision_log,research_variant=variant)
