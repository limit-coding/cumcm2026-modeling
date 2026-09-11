"""Extensible experimental factories. No monkeypatches or edits to baseline."""
from dataclasses import dataclass, asdict
import math
import time
import numpy as np
from controller import Controller, Config
from geometry3 import DOMAIN, disk_outer, observe, circle, clear_point, cover_disk
from .planners import EmptySweepPlanner, TargetLocalizer, LocalizerConfig, open_tsp, CLEAR_RADIUS


@dataclass(frozen=True)
class ExperimentConfig:
    timing: str = 'immediate'
    localizer: str = 'gain'
    hybrid_detour_s: float = 10.
    lateral: float = 30.
    max_local_steps: int = 18


class FrozenLocalizerAblation(Controller):
    """Original run/scan/measure/clear retained; only next local measurement differs.

    The loop below reproduces the frozen localize loop including safety limits,
    poor-step fallback, share and guaranteed-clear placement.
    """
    def __init__(self, io, config, log, mode):
        super().__init__(io,config,log)
        self.target_localizer=TargetLocalizer(LocalizerConfig(mode,config.lateral))

    def localize(self,ch):
        poor_steps=0
        for step in range(18):
            if ch not in self.known:
                return
            poly=self.known[ch]
            c,r=circle(poly)
            q=clear_point(poly,self.position)
            if q is not None:
                self.clear(ch,q)
                return
            fallback=bool(poor_steps or step>=3)
            q=self.target_localizer.select(poly,self.position,fallback)
            self.log({'event':'localize','channel':ch,'radius_m':r,
                      'mode':'center' if fallback else self.target_localizer.config.mode,
                      'point':list(map(float,q))})
            result=self.measure(ch,q)
            if result=='no_signal':
                raise RuntimeError('Guaranteed reception failed: model/interface mismatch')
            if ch in self.known:
                poor_steps += circle(self.known[ch])[1] > .8*r
            if self.config.share_measurements:
                self.share(q,exclude=ch)
        raise RuntimeError('Localization safety limit exceeded; do not claim completion')


class PDFPolicy(Controller):
    """Per-channel EMPTY/SEARCHING/LOCALIZING/READY/CLEARED state machine."""
    def __init__(self,io,config,log,experiment):
        super().__init__(io,config,log)
        self.experiment=experiment
        self.planner=EmptySweepPlanner()
        self.target_localizer=TargetLocalizer(LocalizerConfig(experiment.localizer,experiment.lateral))
        self.pending={}
        self.states={ch:'SEARCHING' for ch in range(1,21)}
        self.phase='search'

    def measure(self,ch,q):
        response=self.call('/measure',q,ch)
        kind=response['measure_result']
        if kind=='near':
            self.known[ch]=disk_outer(q,5.)
            self.unknown.discard(ch)
        elif kind=='direction':
            self.known[ch]=observe(self.known.get(ch,disk_outer([0,0],1800.)),np.asarray(q),response['svd_deg'])
            self.unknown.discard(ch)
        elif kind!='no_signal':
            raise RuntimeError('Unknown measure result')
        return kind

    def clear(self,ch,q):
        previous=self.phase
        self.phase='clear'
        try:
            success=super().clear(ch,q)
        finally:
            self.phase=previous
        if success:
            self.pending.pop(ch,None)
            self.states[ch]='CLEARED'
        return success

    def ready(self,ch):
        poly=self.known[ch]
        center,r=circle(poly)
        if r > CLEAR_RADIUS or np.max(np.linalg.norm(poly-center,axis=1))>CLEAR_RADIUS:
            raise RuntimeError('Invalid clear certificate')
        self.pending[ch]=center.copy()
        self.states[ch]='READY'
        self.log({'event':'ready','channel':ch,'radius_m':r,'point':center.tolist(),
                  'virtual_time_s':self.virtual_time,'polygon':poly.tolist()})
        immediate=self.experiment.timing=='immediate'
        if self.experiment.timing=='hybrid':
            # Freeze the currently planned continuation; do not replan it via truth.
            if ch<20:
                _,route=self.planner.plan(self.position)
                continuation=route[0]
                detour=(np.linalg.norm(center-self.position)+np.linalg.norm(continuation-center)-np.linalg.norm(continuation-self.position))/5
            else:
                detour=0.
            immediate=detour<=self.experiment.hybrid_detour_s
            self.log({'event':'hybrid','channel':ch,'detour_s':float(detour),
                      'threshold_s':self.experiment.hybrid_detour_s,'immediate':bool(immediate)})
        if immediate:
            self.clear(ch,center)

    def localize(self,ch):
        self.phase='localize'
        self.states[ch]='LOCALIZING'
        poor_steps=0
        for step in range(self.experiment.max_local_steps):
            poly=self.known[ch]
            _,r=circle(poly)
            if r<=CLEAR_RADIUS:
                self.ready(ch)
                return
            fallback=bool(poor_steps or step>=3)
            q=self.target_localizer.select(poly,self.position,fallback)
            self.log({'event':'localize','channel':ch,'radius_m':r,'point':q.tolist(),
                      'mode':'center' if fallback else self.experiment.localizer})
            if self.measure(ch,q)=='no_signal':
                raise RuntimeError('Guaranteed reception failed')
            poor_steps += circle(self.known[ch])[1] > .8*r
        raise RuntimeError('Localization safety limit exceeded')

    def run(self):
        started=time.monotonic()
        try:
            ent=self.call('/enter')
            self.deadline=time.monotonic()+max(0.,ent['remaining_real_duration_s']-5)
            for ch in range(1,21):
                # PDF Policy 1 allows this bound after actual success only.
                # Apply identically to all timings: pending alone never triggers it.
                if len(self.cleared)==16:
                    self.reason='count_upper_bound'
                    break
                self.phase='search'
                choice,route=self.planner.plan(self.position)
                self.log({'event':'sweep_plan','channel':ch,**choice,'points':route.tolist()})
                remaining=DOMAIN
                for q in route:
                    kind=self.measure(ch,q)
                    if kind!='no_signal':
                        self.localize(ch)
                        break
                    remaining=remaining.difference(cover_disk(q))
                else:
                    if not remaining.is_empty:
                        raise RuntimeError('Sweep lacks continuous coverage certificate')
                    self.states[ch]='EMPTY'
                    self.unknown.discard(ch)
                    self.log({'event':'empty','channel':ch,'remaining_area_m2':remaining.area})
            if self.pending:
                channels=sorted(self.pending)
                points=[self.pending[ch] for ch in channels]
                order,length=open_tsp(self.position,points)
                self.log({'event':'batch_route','channels':[channels[i] for i in order],
                          'length_m':length,'algorithm':'exact_held_karp_open'})
                for i in order:
                    self.clear(channels[i],points[i])
            if len(self.cleared)==16:
                self.reason='count_upper_bound'
            elif all(s in ('EMPTY','CLEARED') for s in self.states.values()):
                self.reason='continuous_coverage_and_all_found_cleared'
            else:
                raise RuntimeError('Unresolved channels at exit')
        except Exception as exc:
            self.reason='incomplete: '+type(exc).__name__+': '+str(exc)
        try:
            self.call('/exit')
        except Exception as exc:
            self.reason += '; exit_unconfirmed: '+str(exc)
        return dict(complete=self.reason in ('count_upper_bound','continuous_coverage_and_all_found_cleared'),
                    stop_reason=self.reason,experiment=asdict(self.experiment),states=self.states,
                    cleared_count=len(self.cleared),virtual_time_s=self.virtual_time,
                    program_time_s=time.monotonic()-started,remaining_pending=sorted(self.pending))


# Registration is deliberately data + constructor; future plugins can register
# another constructor with the same (io, frozen_config_dict, decision_log) API.
REGISTRY={}

def register(name,factory):
    if name=='frozen' or name in REGISTRY:
        raise ValueError('Duplicate/reserved policy name')
    REGISTRY[name]=factory


def build_policy(name,io,config,log):
    return REGISTRY[name](io,config,log)


def _pdf_factory(timing,localizer):
    def build(io,config,log):
        return PDFPolicy(io,Config(**config),log,ExperimentConfig(timing,localizer,lateral=config['lateral']))
    return build


for _timing in ('immediate','deferred','hybrid'):
    for _localizer in ('frozen','gain','rollout'):
        register(f'pdf_{_timing}_{_localizer}',_pdf_factory(_timing,_localizer))
for _mode in ('gain','rollout'):
    register(f'frozen_schedule_{_mode}',lambda io,cfg,log,mode=_mode:FrozenLocalizerAblation(io,Config(**cfg),log,mode))
