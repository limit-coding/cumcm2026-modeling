"""Observation-only inference from the problem's source-count upper bound."""
import bootstrap_fusion
from controller import Controller
from fusion_policy import FusionPolicy

class CountBoundMixin:
    def measure(self,ch,q):
        kind=super().measure(ch,q)
        assert not (set(self.known)&self.cleared)
        if len(self.known)+len(self.cleared)==16 and self.unknown:
            self.count_bound_eliminated=sorted(self.unknown)
            self.log(dict(event='observed_source_count_bound',known=len(self.known),cleared=len(self.cleared),excluded_unknown=sorted(self.unknown)))
            self.unknown.clear()
        return kind
    def run(self):
        result=super().run()
        result['count_bound_eliminated']=getattr(self,'count_bound_eliminated',[])
        result['count_bound_enabled']=True
        return result

class BoundFusion(CountBoundMixin,FusionPolicy):pass
class BoundOriginal(CountBoundMixin,Controller):pass
