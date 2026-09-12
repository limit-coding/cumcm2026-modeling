"""Final transport-only factory. Historical recommendation stays separately versioned."""
import bootstrap_fusion
from bootstrap_fusion import HERE,PROJECT
import json
from controller import Controller,Config
from fusion_policy import FusionPolicy
from count_bound_policy import BoundFusion,BoundOriginal
from guarded_policy import GuardedFusion

def recommendation():return json.loads((HERE/'results/released.json').read_text(encoding='utf-8'))

def create_controller(transport,config=None,decision_log=None):
    rec=recommendation();variant=rec['default_variant']
    if config is None:config=Config(**json.loads((PROJECT/'output/B题第三问/results/selected_config.json').read_text(encoding='utf-8')))
    if variant=='strong7':return Controller(transport,config,decision_log)
    if variant=='bound_original':return BoundOriginal(transport,config,decision_log)
    cls={'all':FusionPolicy,'bound_all':BoundFusion,'guarded_all':GuardedFusion}[variant]
    return cls(transport,config,decision_log,variant='all')
