"""Transport-only factory for the evidence-selected version; no simulator imports."""
import bootstrap_fusion
from bootstrap_fusion import HERE,PROJECT
import json
from controller import Controller,Config
from fusion_policy import FusionPolicy

def recommendation():
    return json.loads((HERE/'results/recommended.json').read_text(encoding='utf-8'))

def create_controller(transport,config=None,decision_log=None):
    rec=recommendation()
    if config is None:config=Config(**json.loads((PROJECT/'output/B题第三问/results/selected_config.json').read_text(encoding='utf-8')))
    if rec['default_variant']=='strong7':return Controller(transport,config,decision_log)
    return FusionPolicy(transport,config,decision_log,variant=rec['default_variant'])
