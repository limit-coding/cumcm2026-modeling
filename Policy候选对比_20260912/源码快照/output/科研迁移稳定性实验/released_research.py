"""Public controller factory: observations via transport, no scenario arguments."""
import bootstrap_research
from bootstrap_research import HERE,PROJECT
import json
from controller import Config as Config3
from controller4 import Config as Config4,Controller as Original4
from guarded_policy import GuardedFusion
from research_policy3 import Research3
from research_policy4 import Research4

def recommendation(mode):
    return json.loads((HERE/'results/final_decision.json').read_text(encoding='utf-8'))[str(mode)]['recommended']

def create_controller(mode,transport,decision_log=None):
    if mode not in (3,4):raise ValueError('mode must be 3 or 4')
    variant=recommendation(mode)
    cfg=json.loads((PROJECT/f'output/B题第{"三" if mode==3 else "四"}问/results/selected_config.json').read_text(encoding='utf-8'))
    if mode==3:
        if variant=='guarded_all':return GuardedFusion(transport,Config3(**cfg),decision_log,variant='all')
        return Research3(transport,Config3(**cfg),decision_log,research_variant=variant)
    if variant=='q4_original':return Original4(transport,Config4(**cfg),decision_log)
    return Research4(transport,Config4(**cfg),decision_log,research_variant=variant)
