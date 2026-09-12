import json
from dataclasses import asdict
from experiments4 import ROOT,Config,suite

if __name__=='__main__':
    selected=json.loads((ROOT/'results/selected_config.json').read_text())
    ring_base=dict(asdict(Config()),search='ring',policy='baseline',share=False,prune=False,opportunistic=False)
    mesh_base=json.loads((ROOT/'results/ranking.json').read_text())[-1]['config']
    jobs=[]
    for name,cfg in [('selected',selected),('ring_baseline',ring_base),('mesh_baseline',mesh_base)]:
        for seed in range(200,220):
            for layout in ('uniform','boundary','clustered','minimum_radius'):
                for error in ('zero','constant_positive','constant_negative','hashed','smooth'):
                    # Beam assignment independent of error field; every scene is mixed.
                    beam=['mixed','outward','inward','tangent'][(seed-200)%4]
                    keep=f'{name}_{seed}_{layout}_{error}' if seed==200 and error=='smooth' else None
                    jobs.append((seed,layout,error,beam,cfg,keep))
    suite(jobs,'validation.json')
