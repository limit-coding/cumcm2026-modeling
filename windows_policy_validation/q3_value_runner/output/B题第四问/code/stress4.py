import math,json
import numpy as np
from experiments4 import ROOT,Scenario,Target,evaluate_case


def stress_case(kind,error):
    n=16 if kind%2==0 else 10
    a=np.arange(n)*2*math.pi/n+.017
    radius=np.ones(n)*1800
    if kind in (0,1,2):p=radius[:,None]*np.c_[np.cos(a),np.sin(a)]
    elif kind==3:p=np.linspace(-1790,1790,n)[:,None]*np.array([[1.,0.]])
    elif kind==4:
        p=np.c_[995*np.cos(a),995*np.sin(a)];p[:,0]+=.01
    elif kind==5:p=np.c_[np.where(np.arange(n)%2,1780.,-1780.),np.linspace(-10,10,n)]
    elif kind==6:
        p=np.zeros((n,2));p[:,0]=np.resize([0.,5.,5.000001,19.999999,20.,20.000001],n)
    elif kind==7:p=np.tile([1799.,0.],(n,1))
    elif kind==8:
        p=np.c_[np.linspace(-1700,1700,n),np.sin(a)*.001]
    else:p=1800*np.c_[np.cos(a+math.pi/12),np.sin(a+math.pi/12)]
    targets=tuple(Target(i+1,*map(float,q),1000.) for i,q in enumerate(p))
    directions={}
    for i,q in enumerate(p):
        radial=math.atan2(q[1],q[0])
        directions[i+1]=None if i==0 else radial+(math.pi if kind==1 else math.pi/2 if kind in (2,3,8) else 0)
    return Scenario(9000+kind,targets,error_model=error,layout=f'stress_{kind}'),directions


if __name__=='__main__':
    cfg=json.loads((ROOT/'results/selected_config.json').read_text());rows=[]
    for kind in range(10):
        for error in ('zero','constant_positive','constant_negative','hashed','smooth'):
            scenario,directions=stress_case(kind,error)
            row=evaluate_case(scenario,directions,cfg,'adversarial_mixed',f'stress_{kind}_{error}' if error=='smooth' else None)
            rows.append(row)
            print(kind,error,row['complete'],row['cleared_fraction'],row['stop_reason'],flush=True)
    (ROOT/'results/stress.json').write_text(json.dumps(rows,indent=2))
