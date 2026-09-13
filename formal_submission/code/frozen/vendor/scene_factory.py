import math,random
from jammer_sim.scenario import generate

def case(mode,n,seed,layout,error,profile):
    scenario=generate(seed=seed,count=n,layout=layout,error_model=error)
    directions={}
    if mode==4:
        rng=random.Random(seed+778129)
        fraction=(.25,.5,.75,.5,.5)[profile] if profile<5 else 0. if profile==5 else 1.
        count=round(n*fraction)
        if profile<5:count=max(1,min(n-1,count))
        chosen=set(rng.sample([t.channel for t in scenario.targets],count))
        for t in scenario.targets:
            radial=math.atan2(t.y,t.x)
            angle=(radial if profile in (3,6) else radial+math.pi/2 if profile==4
                   else radial+math.pi if profile==7 else rng.uniform(0,2*math.pi))
            directions[t.channel]=angle if t.channel in chosen else None
    return scenario,directions
