import math, random
from dataclasses import replace
from b4_policy_benchmark.backend import generate

def make_case(seed, layout, error, beam, count):
    full = generate(seed=seed, count=16, layout=layout, error_model=error)
    rng = random.Random(seed+190571)
    directed = set(rng.sample([t.channel for t in full.targets], 8))
    directions = {}
    for t in full.targets:
        a = math.atan2(t.y,t.x)
        directions[t.channel] = (a if beam=='outward' else a+math.pi if beam=='inward'
                                else a+math.pi/2 if beam=='tangent' else rng.uniform(0,2*math.pi)) if t.channel in directed else None
    order = list(full.targets)
    random.Random(seed+802119).shuffle(order)
    selected = {t.channel for t in order[:count]}
    scenario = replace(full, targets=tuple(t for t in full.targets if t.channel in selected))
    directions = {ch:a for ch,a in directions.items() if ch in selected}
    return dict(scenario=scenario.to_dict(), directions=directions, count=count, beam=beam)
