"""Price optional Q3 sensing in task seconds and bound batches per stop."""
import bootstrap_opportunity
import math
import numpy as np
from transfer_policy import Hybrid,Sensing
from reference_b import overhead
from geometry3 import circle,bearing_clip

VARIANTS=tuple(f'{value}_{cap}' for value in ('legacy','travel','cautious') for cap in ('all','one','two'))
BASELINE='legacy_all'

class OpportunitySensing(Sensing):
    def __init__(self,host,options,value,cap):
        super().__init__(host,options)
        self.value=value;self.cap={'all':20,'one':1,'two':2}[cap]
        self.stop_serial=0;self.used_optional=0
        self.schedule_stats=dict(evaluations=0,worthwhile_candidates=0,budget_rejections=0,
                                 optional_executed=0,physical_stops=0,max_optional_at_stop=0)

    def travel_changed(self):
        self.stop_serial+=1;self.used_optional=0
        self.schedule_stats['physical_stops']+=1

    def extra_bundle(self,q,exclude=None):
        if self.value=='legacy' and self.cap==20:return super().extra_bundle(q,exclude)
        self.schedule_stats['evaluations']+=1
        # A proposal at the exact current stop shares its already-used budget.
        used=self.used_optional if np.array_equal(q,self.position) else 0
        budget=max(0,self.cap-used)
        if budget==0:
            self.schedule_stats['budget_rejections']+=1;return [],0.,[]
        start=self.channel if exclude is None else exclude
        choices=[]
        for ch,p in sorted(self.known.items()):
            if ch==exclude or not self.eligible(ch,q):continue
            c,r=circle(p)
            if np.linalg.norm(c-q)>5:
                angle=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))
                if circle(bearing_clip(p,q,angle))[1]>.85*r:continue
            prediction=self.prediction(ch,q)
            old_gain=overhead(p)-prediction['overhead']
            # Both alternatives start at q. The paid optional measurement itself
            # is charged separately. Center-policy costs are proxies, not bounds.
            no_measure=float(np.linalg.norm(c-q))/5.+5.+overhead(p)
            travel_gain=no_measure-prediction['future']
            gain=old_gain if self.value=='legacy' else travel_gain if self.value=='travel' else min(old_gain,travel_gain)
            fee=5.+float(ch!=start);worth=gain-fee
            if worth>self.options.min_saving_s:
                choices.append(dict(channel=ch,benefit_s=gain,fee_s=fee,worth_s=worth,
                                    legacy_benefit_s=old_gain,travel_benefit_s=travel_gain,**prediction))
        self.schedule_stats['worthwhile_candidates']+=len(choices)
        ranked=sorted(choices,key=lambda x:(-x['worth_s'],x['channel']))[:budget]
        self.schedule_stats['budget_rejections']+=max(0,len(choices)-len(ranked))
        # Preserve the original ordering convention among retained channels.
        ranked.sort(key=lambda x:(x['channel']!=start,x['channel']))
        channels=[x['channel'] for x in ranked]
        return channels,sum(x['fee_s']-x['benefit_s'] for x in ranked),ranked

    def execute_bundle(self,q,channels,primary=None):
        if self.value=='legacy' and self.cap==20:return super().execute_bundle(q,channels,primary)
        channels=[ch for ch in channels if ch in self.known and ch!=primary]
        used=self.used_optional if np.array_equal(q,self.position) else 0
        channels=channels[:max(0,self.cap-used)]
        if primary is not None:channels=[primary]+channels
        if len(channels)>1:self.stats['joint_measurements']+=1
        for ch in channels:
            if ch not in self.known:continue
            if np.max(np.linalg.norm(self.known[ch]-q,axis=1))>999.5:raise RuntimeError('Unsafe optional sensing candidate')
            self.measured(ch,q)
            if ch!=primary:
                # Host call detects actual physical travel before this increment.
                self.used_optional+=1;self.stats['extra_measurements']+=1
                self.schedule_stats['optional_executed']+=1
                self.schedule_stats['max_optional_at_stop']=max(self.schedule_stats['max_optional_at_stop'],self.used_optional)
                assert self.used_optional<=self.cap
                self.log(dict(event='optional_sensing_budget',channel=ch,point=q.tolist(),stop_serial=self.stop_serial,
                              used=self.used_optional,limit=self.cap,value=self.value))

class Opportunity3(Hybrid):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        super().__init__(*args,research_variant='bounded',**kwargs)
        self.opportunity_variant=research_variant
        value,cap=research_variant.split('_')
        self.sense=OpportunitySensing(self,self.sense.options,value,cap)

    def call(self,path,p=None,ch=None):
        moved=p is not None and not np.array_equal(self.position,p)
        result=super().call(path,p,ch)
        if moved and hasattr(self,'sense'):self.sense.travel_changed()
        return result

    def run(self):
        result=super().run();result.update(opportunity_variant=self.opportunity_variant,scheduling=self.sense.schedule_stats)
        return result
