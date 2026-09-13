"""Frozen public-input candidate from the completed learning study."""
from dataclasses import replace
from transfer_policy import Hybrid
class LearnedBounded(Hybrid):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,research_variant='bounded',**kwargs)
        self.sense.options=replace(self.sense.options,max_detour_m=30.,min_saving_s=2.,future_weight=.5)
