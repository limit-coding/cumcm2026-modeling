"""Frozen public-observation Q4 decision policy; no online training."""
import json
from pathlib import Path
from .policy import Expanded4
from .actor import Actor
from combo35 import ComboCandidate
from geometry4 import ring_plan,route_multistart
class FrozenRL6(Expanded4):
    def __init__(self,*args,**kwargs):
        payload=json.loads((Path(__file__).parent/'weights.json').read_text(encoding='utf-8'))
        super().__init__(*args,actor=Actor(payload['model'],**payload['selected']['config']),**kwargs)
    def _learns(self,phase):
        return phase in self.actor.phases and phase in self.actor.models
    # Disabled phases always choose the original action. At deployment they do
    # not need the counterfactual features collected for offline training.
    def select_plan(self):
        if self._learns('plan'):return super().select_plan()
        self.config.rotation=0.
        return ring_plan(self.config.inner_n,self.config.outer_n,self.config.inner_radius,self.config.outer_radius,0.)
    def select_route(self,objects):
        if self._learns('route'):return super().select_route(objects)
        return route_multistart(self.position,[o[2] for o in objects],self.config.route_starts)[0]
    def localize(self,ch):
        if self._learns('local'):return super().localize(ch)
        return ComboCandidate.localize(self,ch)
    def share(self,q,exclude=None):
        if self._learns('share'):return super().share(q,exclude)
        return ComboCandidate.share(self,q,exclude)
    def commit(self,ch):
        if self._learns('commit'):return super().commit(ch)
    def optional_scan(self):
        if self._learns('scan'):return super().optional_scan()
