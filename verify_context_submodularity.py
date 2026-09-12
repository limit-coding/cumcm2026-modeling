"""Explicit counterexample: triangle-certificate area is not submodular."""
from pathlib import Path
import sys,json,math
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/全程续行探针实验'
sys.path.insert(0,str(HERE));import bootstrap_context
from geometry4 import Certificate

def main():
    pts=np.array([[0.,0.],[700.,0.],[350.,350*math.sqrt(3)]])
    def covered(ids):
        c=Certificate();area=c.remaining.area
        for i in ids:c.add(pts[i])
        return area-c.remaining.area
    values={name:covered(ids) for name,ids in [('A',[]),('A+e',[2]),('B',[0,1]),('B+e',[0,1,2])]}
    small=values['A+e']-values['A'];large=values['B+e']-values['B']
    analytic=700**2*math.sqrt(3)/4
    assert small==0. and large>0 and abs(large-analytic)<1e-6
    result=dict(valid=True,is_submodular=False,points=pts.tolist(),A=[],B=[0,1],e=2,values_m2=values,marginal_A_m2=small,marginal_B_m2=large,analytic_triangle_m2=analytic,
        claim='Counterexample for area certified by this implementation, not for every alternative information utility.')
    out=HERE/'results';out.mkdir(exist_ok=True)
    (out/'submodularity_counterexample.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
    axes[0].fill(pts[:,0],pts[:,1],alpha=.2);axes[0].scatter(pts[:,0],pts[:,1])
    for label,p in zip(('b0','b1','e'),pts):axes[0].annotate(label,p,xytext=(5,7),textcoords='offset points')
    axes[0].set(aspect='equal',xlabel='x (m)',ylabel='y (m)',title='All three nodes needed for this certificate');axes[0].margins(.15)
    axes[1].bar(['Add e to empty A','Add e to B={b0,b1}'],[small,large]);axes[1].set(ylabel='Additional certified area (square metres)',title='Increasing marginal gain violates submodularity')
    axes[1].margins(y=.2)
    for i,x in enumerate((small,large)):axes[1].annotate(f'{x:,.1f}',(i,x),ha='center',xytext=(0,5),textcoords='offset points')
    (HERE/'figures').mkdir(exist_ok=True);fig.savefig(HERE/'figures/submodularity.png',dpi=160);plt.close(fig)
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
