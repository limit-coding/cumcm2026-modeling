"""Independent algebra checks: a residual proxy is not an identifiable bias estimate."""
from pathlib import Path
import json,math
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/测向残差预测实验'

def bearing(x,p):
    d=x[:2]-p
    return math.atan2(d[1],d[0])+x[2]

def jacobian(x,p):
    d=x[:2]-p
    return np.array([-d[1]/np.dot(d,d),d[0]/np.dot(d,d),1.])

def main():
    rng=np.random.default_rng(19050912);max_error=0.
    for _ in range(200):
        x=np.r_[rng.uniform(200,1200,2),rng.uniform(-.01,.01)]
        p=rng.uniform(-1000,0,2)
        delta=np.array([1e-3,1e-3,1e-6])
        numerical=np.array([(bearing(x+np.eye(3)[j]*delta[j],p)-bearing(x-np.eye(3)[j]*delta[j],p))/(2*delta[j]) for j in range(3)])
        max_error=max(max_error,float(np.max(abs(numerical-jacobian(x,p)))))
    assert max_error<1e-7
    target=np.array([1000.,500.]);stations=np.array([[0.,0.],[100.,0.]])
    observed=np.array([math.atan2(*(target-p)[::-1]) for p in stations])
    alternative_bias=math.radians(1.)
    directions=np.c_[np.cos(observed-alternative_bias),np.sin(observed-alternative_bias)]
    distances=np.linalg.solve(np.c_[directions[0],-directions[1]],stations[1]-stations[0])
    alternative=stations[0]+distances[0]*directions[0]
    assert min(distances)>0
    measurement_error=max(abs(bearing(np.r_[alternative,alternative_bias],p)-a) for p,a in zip(stations,observed))
    assert measurement_error<1e-12 and np.linalg.norm(alternative-target)>1.
    J=np.array([jacobian(np.r_[target,0.],p) for p in stations])
    assert np.linalg.matrix_rank(J)==2
    third=np.array([500.,-600.]);J3=np.vstack([J,jacobian(np.r_[target,0.],third)])
    assert np.linalg.matrix_rank(J3)==3
    result=dict(valid=True,finite_difference_cases=200,max_jacobian_error=max_error,
        two_bearings=dict(stations=stations.tolist(),target=target.tolist(),alternative_target=alternative.tolist(),alternative_bias_deg=1.,same_measurement_max_error_rad=measurement_error,position_difference_m=float(np.linalg.norm(alternative-target)),jacobian_rank=2),
        third_station=third.tolist(),three_bearing_rank=3,
        condition_number_position_m=float(np.linalg.cond(J3)),condition_number_position_km=float(np.linalg.cond(J3@np.diag([1000.,1000.,1.]))),
        interpretation='Constructed geometry, not a universal observability theorem. Bias in radians; conditioning depends on state units. Two observations can admit different position/bias pairs.')
    (HERE/'results/observability_checks.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
