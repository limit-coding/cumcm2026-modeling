"""Observation-only B3 policy. Transport is the only environment capability."""
from dataclasses import dataclass, asdict
import math
import time
import numpy as np
from shapely.geometry import Polygon
from geometry3 import (DOMAIN, disk_outer, observe, circle, stations,
                       cover_disk, clear_point, next_measure, route_order,
                       sectors, flexible_route, bearing_clip)


@dataclass
class Config:
    policy: str = 'adaptive'  # baseline: search first; adaptive: interleave
    local: str = 'lookahead'
    lateral: float = 60.
    opportunistic_area: float = 800000.
    improve_route: bool = True
    rho: float = 1125.
    rotation: float = 0.
    sector_pruning: bool = False
    flexible_stations: bool = False
    auto_rotation: bool = False
    share_measurements: bool = False
    use_negative_information: bool = False


class Controller:
    def __init__(self, transport, config=None, decision_log=None):
        self.io = transport
        self.config = config or Config()
        self.log = decision_log or (lambda x: None)
        self.position = np.zeros(2)
        self.channel = 1
        self.unknown = set(range(1,21))
        self.known = {}
        self.cleared = set()
        self.remaining = DOMAIN
        self.scan_points = []
        self.virtual_time = 0.
        self.measure_count = self.clear_count = self.failed_clears = 0
        self.move_m = 0.
        self.switches = 0
        self.actions = 0
        self.deadline = math.inf
        self.reason = None

    def call(self, path, p=None, ch=None):
        if path != '/exit' and time.monotonic() >= self.deadline:
            raise TimeoutError('Actual remaining program time nearly exhausted')
        args = {} if p is None else {'position':{'x':float(p[0]),'y':float(p[1])},'channel':int(ch)}
        response = self.io(path,args)
        if response.get('accepted') is not True:
            raise RuntimeError('Rejected action; local state unchanged')
        self.virtual_time = response['virtual_time_s']
        self.actions += 1
        if p is not None:
            self.move_m += float(np.linalg.norm(self.position-p))
            self.position = np.array(p,float)
        if path == '/measure':
            self.measure_count += 1
            self.switches += self.channel != ch
            self.channel = ch
        if path == '/clear':
            self.clear_count += 1
        return response

    def clear(self, ch, q):
        response = self.call('/clear',q,ch)
        if response['clear_result'] == 'success':
            self.cleared.add(ch)
            self.known.pop(ch,None)
            self.unknown.discard(ch)
            return True
        self.failed_clears += 1
        # With a verified covering disk or near signal this violates the model.
        raise RuntimeError('Guaranteed clear failed; preserve log for calibration')

    def measure(self, ch, q):
        response = self.call('/measure',q,ch)
        kind = response['measure_result']
        if kind == 'near':
            self.clear(ch,q)
        elif kind == 'direction':
            prior = self.known.get(ch, disk_outer([0,0],1800.))
            updated = observe(prior,np.array(q),response['svd_deg'])
            if ch in self.unknown and self.config.use_negative_information:
                feasible = Polygon(updated).intersection(self.remaining).convex_hull
                if feasible.is_empty or feasible.geom_type != 'Polygon':
                    raise RuntimeError('Negative information inconsistent with signal')
                updated = np.array(feasible.exterior.coords)[:-1]
            self.known[ch] = updated
            self.unknown.discard(ch)
        elif kind != 'no_signal':
            raise RuntimeError('Unknown measure result')
        return kind

    def scan(self, q):
        previously_known = sorted(self.known)
        channels = sorted(self.unknown)
        if self.channel in channels:
            channels.remove(self.channel)
            channels.insert(0,self.channel)
        for ch in channels:
            self.measure(ch,q)
        # Every still-unknown channel was measured here and returned no signal.
        if channels:
            self.remaining = self.remaining.difference(cover_disk(q))
            self.scan_points.append(np.array(q))
        # Opportunistic triangulation of already discovered targets.
        for ch in previously_known:
            if ch not in self.known:
                continue
            poly = self.known[ch]
            c,r = circle(poly)
            if r > 19.8 and np.linalg.norm(c-q) > 30 and np.max(np.linalg.norm(poly-q,axis=1)) < 999.5:
                self.measure(ch,q)
        self.log({'event':'scan','point':list(map(float,q)), 'remaining_area_m2':self.remaining.area,
                  'unknown':sorted(self.unknown),'cleared':len(self.cleared)})

    def localize(self,ch):
        poor_steps = 0
        for step in range(18):
            if ch not in self.known:
                return
            poly = self.known[ch]
            c,r = circle(poly)
            q = clear_point(poly,self.position)
            if q is not None:
                self.clear(ch,q)
                return
            mode = 'center' if poor_steps or step >= 3 else self.config.local
            q = next_measure(poly,self.position,mode,self.config.lateral)
            self.log({'event':'localize','channel':ch,'radius_m':r,'mode':mode,
                      'point':list(map(float,q))})
            result = self.measure(ch,q)
            if result == 'no_signal':
                raise RuntimeError('Guaranteed reception failed: model/interface mismatch')
            if ch in self.known:
                poor_steps += circle(self.known[ch])[1] > .8*r
            if self.config.share_measurements:
                self.share(q,exclude=ch)
        raise RuntimeError('Localization safety limit exceeded; do not claim completion')

    def share(self,q,exclude=None):
        for ch in sorted(list(self.known)):
            if ch==exclude:
                continue
            poly=self.known[ch]
            c,r=circle(poly)
            if r<30 or np.linalg.norm(c-q)<30 or np.max(np.linalg.norm(poly-q,axis=1))>999.5:
                continue
            angle=math.degrees(math.atan2(c[1]-q[1],c[0]-q[0]))
            predicted=circle(bearing_clip(poly,q,angle))[1]
            if predicted < .5*r and r-predicted>35:
                self.measure(ch,q)

    def run(self):
        started = time.monotonic()
        ent = self.call('/enter')
        self.deadline = time.monotonic()+max(0.,ent['remaining_real_duration_s']-5.)
        rotation=self.config.rotation
        nodes = {i:q for i,q in enumerate(stations(self.config.rho,rotation))}
        cells=sectors(rotation)
        try:
            self.scan(self.position.copy())
            if self.config.auto_rotation:
                target_points=[circle(p)[0] for p in self.known.values()]
                choices=[]
                for rot in np.arange(12)*math.pi/36:
                    points=target_points+list(stations(self.config.rho,rot))
                    order=route_order(self.position,points,True)
                    length=sum(np.linalg.norm(points[j]-(self.position if k==0 else points[order[k-1]])) for k,j in enumerate(order))
                    choices.append((length,rot))
                rotation=min(choices)[1]
                nodes={i:q for i,q in enumerate(stations(self.config.rho,rotation))}
                cells=sectors(rotation)
            for iteration in range(150):
                if len(self.cleared)==16:
                    self.reason='count_upper_bound'
                    break
                # Empty geometry, never small-area tolerance, certifies absence.
                if self.remaining.is_empty:
                    self.unknown.clear()
                if not self.known and not self.unknown:
                    self.reason='continuous_coverage_and_all_found_cleared'
                    break
                search = [(i,q) for i,q in nodes.items() if not self.remaining.intersection(cells[i] if self.config.sector_pruning else cover_disk(q)).is_empty] if self.unknown else []
                targets = sorted(self.known)
                if self.config.policy == 'baseline' and search:
                    i,q = min(search,key=lambda item:np.linalg.norm(item[1]-self.position))
                    self.scan(q)
                    nodes.pop(i)
                    continue
                objects = [('target',ch,circle(self.known[ch])[0]) for ch in targets]
                objects += [('search',i,q) for i,q in search]
                if not objects:
                    raise RuntimeError('Coverage incomplete but no planned search point')
                points=[x[2] for x in objects]
                if self.config.flexible_stations:
                    order,coords=flexible_route(self.position,points,set(range(len(targets),len(objects))),self.config.improve_route)
                    objects=[(kind,key,coords[i]) for i,(kind,key,_) in enumerate(objects)]
                else:
                    order = route_order(self.position,points,self.config.improve_route)
                kind,key,q = objects[order[0]]
                if kind == 'search':
                    self.scan(q)
                    nodes.pop(key)
                else:
                    self.localize(key)
                    if self.config.share_measurements:
                        self.share(self.position.copy())
                    if self.config.policy=='adaptive' and self.unknown and self.remaining.intersection(cover_disk(self.position)).area >= self.config.opportunistic_area:
                        self.scan(self.position.copy())
            else:
                raise RuntimeError('Global safety limit exceeded')
        except Exception as exc:
            self.reason='incomplete: '+type(exc).__name__+': '+str(exc)
        # Preserve exit failures, not a successful-looking partial result.
        try:
            self.call('/exit')
        except Exception as exc:
            self.reason += '; exit_unconfirmed: '+str(exc)
        complete = self.reason in ('count_upper_bound','continuous_coverage_and_all_found_cleared')
        return {'source':'policy_observations','config':asdict(self.config),'complete':complete,
                'stop_reason':self.reason,'cleared_count':len(self.cleared), 'cleared_channels':sorted(self.cleared),
                'virtual_time_s':self.virtual_time, 'average_time_s':self.virtual_time/len(self.cleared) if self.cleared else None,
                'program_time_s':time.monotonic()-started,'move_m':self.move_m,'measure_count':self.measure_count,
                'switch_count':self.switches,'clear_count':self.clear_count,'failed_clears':self.failed_clears,
                'remaining_area_m2':self.remaining.area,'actions':self.actions,'scan_count':len(self.scan_points)}
