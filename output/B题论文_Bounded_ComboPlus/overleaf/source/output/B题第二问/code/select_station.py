"""Select S2 from user-supplied S1/bearing. No simulator requests are made."""
import argparse
from solver import *

def choose(x,y,bearing,budget=1005,eps_deg=1.):
    if not all(map(math.isfinite,[x,y,bearing,budget,eps_deg])):raise ValueError('Inputs must be finite')
    if not 0<eps_deg<=10 or not 5<budget<=1005:raise ValueError('Require 0<epsilon<=10 degrees and 5<budget<=1005 m')
    theta=np.deg2rad(bearing%360);eps=np.deg2rad(eps_deg)
    p=prior(eps,64,True,[x,y],theta)
    choices=[]
    for sign in [1,-1]:
        pp=p.copy();pp[:,1]*=sign
        r=solve(budget,.005,eps,p=np.ascontiguousarray(pp))
        q=np.array(r['q']);q[1]*=sign
        upper=worst(q,p,.0005,eps,True)
        choices.append((upper,q))
    upper,q=min(choices,key=lambda v:v[0])
    rot=np.array([[np.cos(theta),-np.sin(theta)],[np.sin(theta),np.cos(theta)]])
    world=np.array([x,y])+rot@q
    return {'first_station':[x,y],'first_bearing_deg':bearing%360,'epsilon_deg':eps_deg,'budget_m':budget,'second_station':world.tolist(),'local_displacement':q.tolist(),'distance_m':float(np.linalg.norm(q)),'move_plus_measure_seconds':float(np.linalg.norm(q)/5+5),'worst_diameter_upper_m':upper,'reception_constraint_margins_m2':margins(q,eps).tolist(),'scope':'Conservative four-disk reception region; target-disk prior included; no new global optimality certificate.'}

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for name in ['x','y','bearing']:a.add_argument('--'+name,type=float,required=True)
    a.add_argument('--budget',type=float,default=None);a.add_argument('--epsilon',type=float,default=1.)
    a.add_argument('--policy',choices=['A','B'],default='A',help='A: guaranteed hit; B: informative no-signal (full sector, epsilon=1 degree)')
    args=a.parse_args()
    if args.policy=='B':
        if args.epsilon!=1.:a.error('Policy B benchmark currently requires epsilon=1 degree')
        from active_policy import choose_full_sector
        result=choose_full_sector([args.x,args.y],args.bearing,args.budget)
    else:result=choose(args.x,args.y,args.bearing,1005 if args.budget is None else args.budget,args.epsilon)
    print(json.dumps(result,ensure_ascii=False,indent=2))
