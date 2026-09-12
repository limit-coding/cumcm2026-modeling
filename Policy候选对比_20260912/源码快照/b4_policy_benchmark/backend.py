"""Load the same v2 engine and directional overlay as run_b4_local.py."""
import os
import sys
import json
from . import ROOT

V2 = ROOT / 'output/B题第三问/simulator_v2'
B4 = ROOT / 'b4_optimization_lab/snapshot/output/B题第四问'
os.environ['JAMMER_V2_ROOT'] = str(V2)
os.environ['B4_ROOT'] = str(B4)
# Import v2 first, before frozen controller dependencies can add legacy paths.
sys.path.insert(0, str(V2))
from jammer_sim import engine
from jammer_sim.client import Robot, LocalTransport, HttpTransport
from jammer_sim.scenario import Scenario, Target, generate
from jammer_sim.analysis import summarize_events, verify_evaluation
from jammer_sim.server import make_server
assert engine.__file__ == str(V2 / 'jammer_sim/engine.py')
sys.path.insert(0, str(ROOT / 'output/B题第四问/server3090/code'))
from validate_server4 import DirectionalV2
sys.path.insert(0, str(ROOT / 'b4_optimization_lab'))
from prototype import VARIANTS, Config, Locked, Baseline
import controller4
assert controller4.__file__ == str(B4 / 'code/controller4.py')

def recipes():
    data = json.loads((ROOT / 'b4_optimization_lab/policy_collection/candidate_inventory.json').read_text())
    assert data['count'] == len(data['entries']) == 41
    return data['entries']

def policy_class(recipe):
    return VARIANTS[recipe['variant']] if recipe['kind'] == 'prototype' else Baseline

def decode_case(data):
    spec = dict(data['scenario'])
    assert spec.pop('schema_version') == 1
    assert spec.pop('source') == 'synthetic_not_official'
    spec['targets'] = tuple(Target(**t) for t in spec['targets'])
    return Scenario(**spec), {int(ch): angle for ch, angle in data['directions'].items()}
