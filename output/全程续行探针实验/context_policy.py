"""Residual route evaluation and one-next-scan commitment, layered on Q4 probes."""
import bootstrap_context
import numpy as np
import controller4,probe_policy
from geometry4 import circle
from probe_policy import Probe4
from context_geometry import choose_context,committed_order

BASELINE='base'
CANDIDATES=tuple(f'c{commit}_w{blend}' for commit in (0,1) for blend in (25,50,100))
VARIANTS=(BASELINE,'prior')+CANDIDATES

class Context4(Probe4):
    def __init__(self,*args,research_variant=BASELINE,**kwargs):
        if research_variant not in VARIANTS:raise ValueError(research_variant)
        super().__init__(*args,research_variant='base' if research_variant=='base' else 'joint_travel',**kwargs)
        self.context_variant=research_variant;self.route_context=[];self.scan_goal=None
        self.context_stats=dict(route_captures=0,committed_choices=0,context_choices=0,context_fallbacks=0)
        if research_variant in CANDIDATES:
            c,w=research_variant.split('_');self.commit=bool(int(c[1:]));self.blend=int(w[1:])/100

    def scan(self,q):
        super().scan(q)
        # A performed scan ends this commitment; pruning can also invalidate it.
        self.scan_goal=None

    def localize(self,ch):
        if self.context_variant not in CANDIDATES:return super().localize(ch)
        original=probe_policy.choose
        def contextual(poly,position,anchor,angle,fraction,positive,negative,mode):
            rest=[];seen=False
            for kind,key,q in self.route_context:
                if kind=='target':
                    if key not in self.known:continue
                    if key==ch:seen=True;continue
                    q=circle(self.known[key])[0]
                rest.append(q)
            if not seen:
                self.context_stats['context_fallbacks']+=1
                return original(poly,position,anchor,angle,fraction,positive,negative,mode)
            result=choose_context(poly,position,anchor,angle,fraction,positive,negative,rest,self.blend)
            if result is None:
                self.context_stats['context_fallbacks']+=1
                return original(poly,position,anchor,angle,fraction,positive,negative,mode)
            self.context_stats['context_choices']+=1
            return result
        probe_policy.choose=contextual
        try:return super().localize(ch)
        finally:probe_policy.choose=original

    def run(self):
        original=controller4.route_multistart
        if self.context_variant in CANDIDATES:
            def capture(position,points,*args,**kwargs):
                order=original(position,points,*args,**kwargs)
                targets=sorted(self.known);ns=len(points)-len(targets)
                if ns<0:raise RuntimeError('Public routing context mismatch')
                pts=np.asarray(points)
                if self.scan_goal is not None and not any(np.linalg.norm(q-self.scan_goal)<1e-6 for q in pts[:ns]):self.scan_goal=None
                if self.commit:
                    order,changed=committed_order(order,pts,ns,self.scan_goal)
                    self.context_stats['committed_choices']+=int(changed)
                objects=[('search',tuple(q),q.copy()) for q in pts[:ns]]
                objects += [('target',ch,q.copy()) for ch,q in zip(targets,pts[ns:])]
                self.route_context=[objects[i] for i in order]
                if self.commit and self.scan_goal is None:
                    self.scan_goal=next((q.copy() for kind,key,q in self.route_context if kind=='search'),None)
                self.context_stats['route_captures']+=1
                return order
            controller4.route_multistart=capture
        try:r=super().run()
        finally:controller4.route_multistart=original
        r.update(context_variant=self.context_variant,context_stats=self.context_stats)
        return r
