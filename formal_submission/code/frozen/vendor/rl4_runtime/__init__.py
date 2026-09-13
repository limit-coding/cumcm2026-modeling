"""Frozen Q4 neural policy; no optimizer or simulator truth at inference."""
import json
from pathlib import Path
import numpy as np
from .network import Actor,initial_weights
from .policy import RL4

class FrozenRL4(RL4):
    def __init__(self,*args,**kwargs):
        payload=json.loads((Path(__file__).parent/'weights.json').read_text(encoding='utf-8'))
        if payload.get('method','').startswith('rollout_action_value'):
            from .value_actor import ValueActor
            options={k:payload['selected'][k] for k in ('mode','risk')} if payload['method']=='rollout_action_value_risk' else {}
            super().__init__(*args,actor=ValueActor(payload['model'],payload['selected']['margin'],**options),**kwargs)
            return
        weights={k:np.asarray(v,dtype=np.float32) for k,v in payload['weights'].items()}
        expected=initial_weights()
        if weights.keys()!=expected.keys():raise ValueError('Invalid RL weight names')
        for k,v in weights.items():
            if v.shape!=expected[k].shape or not np.isfinite(v).all():raise ValueError('Invalid RL weights: '+k)
        super().__init__(*args,actor=Actor(weights,stochastic=False),**kwargs)
