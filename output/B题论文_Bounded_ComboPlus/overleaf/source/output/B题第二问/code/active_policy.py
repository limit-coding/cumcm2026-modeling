"""Q3 integration: exact history constraints, no simulator calls.
Use contains() for auditing points; never interpret sampled membership as a
continuous posterior certificate. Existing Policy A remains select_station.py.
"""
from dataclasses import dataclass, field
import numpy as np
from active_solver import search, ActiveObjective, EPS

@dataclass
class JointState:
    observations: list = field(default_factory=list)
    target_radius: float = 1800.
    epsilon: float = EPS
    def update(self,station,kind,bearing_deg=None):
        if kind not in ('direction','near','no_signal'):raise ValueError('Unknown observation')
        if kind=='direction' and bearing_deg is None:raise ValueError('Missing bearing')
        if len(station)!=2 or not np.isfinite(station).all():raise ValueError('Invalid station')
        self.observations.append({'station':list(map(float,station)),'kind':kind,'bearing_deg':bearing_deg})
        return self
    def constraints(self,points):
        g=np.atleast_2d(np.asarray(points,float));lower=np.full(len(g),1000.);strict_upper=np.full(len(g),np.inf)
        geometric=np.linalg.norm(g,axis=1)<=self.target_radius
        for obs in self.observations:
            z=g-np.array(obs['station']);d=np.linalg.norm(z,axis=1);kind=obs['kind']
            if kind=='no_signal':strict_upper=np.minimum(strict_upper,d)
            else:
                lower=np.maximum(lower,d)
                if kind=='near':geometric &= d<=5.
                else:
                    beta=np.deg2rad(obs['bearing_deg']);angle=np.arctan2(z[:,1],z[:,0])-beta
                    geometric &= (d>5.) & (np.abs(np.arctan2(np.sin(angle),np.cos(angle)))<=self.epsilon+1e-13)
        feasible=geometric & (lower<=1500.) & (lower<strict_upper)
        return {'feasible':feasible,'R_lower_closed':lower,'R_upper_closed':np.full(len(g),1500.),'R_upper_strict':strict_upper}
    def contains(self,points):return self.constraints(points)['feasible']
    def to_dict(self):return {'target_radius':self.target_radius,'epsilon_rad':self.epsilon,'observations':self.observations,'radius_model':'same fixed R; lower <= R <= 1500 and R < every no_signal distance'}

def choose_full_sector(s1,bearing_deg,budget=None,side=1,seed=42):
    """Online Policy B for the benchmark FULL sector. Reoptimize if clipped.
    q in local coordinates; return numerical candidate plus conservative bound.
    """
    theta=np.deg2rad(bearing_deg);r=search(seed,budget,step=.003)
    if budget is None:
        from active_experiments import refine
        r.update(refine(r['q']))
    q=np.array(r['q']);q[1]*=side
    rot=np.array([[np.cos(theta),-np.sin(theta)],[np.sin(theta),np.cos(theta)]])
    # Target disk containment suffices by checking both tips and first point.
    offset=np.arctan2(np.sin(np.arctan2(s1[1],s1[0])-theta),np.cos(np.arctan2(s1[1],s1[0])-theta))
    angles=np.array([-EPS,EPS,np.clip(offset,-EPS,EPS)])+theta
    tips=np.asarray(s1)+1500*np.c_[np.cos(angles),np.sin(angles)]
    if np.linalg.norm(s1)>1800 or np.max(np.linalg.norm(tips,axis=1))>1800+1e-9:
        raise ValueError('First sector is clipped; pass clipped prior to ActiveObjective and reoptimize both sides. Full-sector optimum is not certified for this input.')
    verified=ActiveObjective(128,.0001).evaluate(q,True)
    return {'policy':'B','second_station':(np.asarray(s1)+rot@q).tolist(),'local_displacement':q.tolist(),'quality':verified,'state_update':'append actual observation to JointState; preserve radius bounds'}

if __name__=='__main__':
    import json,argparse
    p=argparse.ArgumentParser();p.add_argument('--x',type=float,default=0);p.add_argument('--y',type=float,default=0);p.add_argument('--bearing',type=float,default=0);p.add_argument('--budget',type=float)
    a=p.parse_args();print(json.dumps(choose_full_sector([a.x,a.y],a.bearing,a.budget),ensure_ascii=False,indent=2))
