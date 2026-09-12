import bootstrap_groups
from bootstrap_groups import HERE
import json
import numpy as np
from shapely.geometry import Polygon,Point
from group_policy import GroupPolicy
from geometry3 import DOMAIN
from evaluate_groups import execute,valid,VARIANTS

def main():
    def no_signal(path,args):return dict(accepted=True,virtual_time_s=5.,measure_result='no_signal')
    ctl=GroupPolicy(no_signal,m=4)
    ctl.measure(1,ctl.nodes[0])
    assert ctl.rem_by_channel[2].equals(DOMAIN)
    assert ctl.rem_by_channel[1].area<DOMAIN.area and 1 in ctl.unknown
    # Even all A observations must not mark the partial-coverage channel empty.
    ctl.measure(1,np.array([0.,0.]))
    for i in range(4):ctl.measure(1,ctl.nodes[i])
    assert 1 in ctl.unknown and not ctl.rem_by_channel[1].is_empty
    witness=ctl.rem_by_channel[1].representative_point()
    assert ctl.rem_by_channel[1].covers(witness)
    for i in range(4,8):ctl.measure(1,ctl.nodes[i])
    assert 1 not in ctl.unknown and 1 in ctl.empty
    assert ctl.rem_by_channel[2].equals(DOMAIN)
    tests=[]
    for variant in VARIANTS:
        r=execute((90001,'minimum_radius','hashed',variant,None,f'functional/{variant}'))
        assert valid(r),(variant,r['stop_reason'])
        if variant=='square_rr':
            assert all(len(h)<=2 and (len(h)<2 or h[0]!=h[1]) for h in r['rr_history'].values())
        tests.append(dict(variant=variant,complete=r['complete'],mean_s=r['average_time_s']))
    (HERE/'results/functional.json').write_text(json.dumps(dict(channel_isolation='passed',
        partial_coverage_not_empty='passed',a_hole_witness=[witness.x,witness.y],both_groups_empty='passed',cases=tests),indent=2),encoding='utf-8')
    print(json.dumps(tests,indent=2))

if __name__=='__main__':main()
