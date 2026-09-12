"""Illustrate the outer projection and summarize its measured mechanism costs."""
from analyze_orientation import HERE,OUT,load
import json,math
import numpy as np
from shapely.geometry import Polygon,Point
from orientation_geometry import project_outer
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
    g=np.array([0.,0.]);poly=np.array([[-250.,-250.],[250.,-250.],[250.,250.],[-250.,250.]])
    theta=.37;u=np.array([math.cos(theta),math.sin(theta)]);tangent=np.array([-u[1],u[0]])
    positive=[300*tangent+10*u,-300*tangent+10*u]
    negative=[250*tangent-10*u,-250*tangent-10*u]
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained');ax=axes[0]
    ax.fill(*poly.T,color='gray',alpha=.15,label='Original position region')
    records=[]
    for bins,color in ((32,'#5588aa'),(64,'#d79b35'),(128,'#b34c4c')):
        result,stats=project_outer(poly,positive,negative,bins);shape=Polygon(result)
        assert shape.distance(Point(*g))<1e-6
        ax.plot(*np.vstack([result,result[0]]).T,color=color,label=f'{bins} sectors; area {shape.area:.0f} m²')
        records.append(dict(bins=bins,original_area_m2=Polygon(poly).area,projected_area_m2=shape.area,contains_truth=True,stats=stats))
    ax.scatter(*np.asarray(positive).T,c='green',marker='+',s=75,label='Detected')
    ax.scatter(*np.asarray(negative).T,c='purple',marker='x',s=45,label='Qualified silence')
    ax.scatter(*g,c='black',marker='*',s=70,label='Truth (illustration only)')
    ax.arrow(0,0,80*u[0],80*u[1],head_width=12,color='black')
    ax.set(aspect='equal',xlabel='x (m)',ylabel='y (m)',title='Continuous orientations retained with slack');ax.legend(fontsize=8,loc='lower left')
    dev=json.loads((OUT/'selected.json').read_text(encoding='utf-8'))['metrics']
    for name,r in dev.items():
        if name=='base':continue
        xx=r['mechanisms']['sectors_examined']/140
        axes[1].scatter(xx,r['gain_pct'],c='#b34c4c' if name.startswith('eager') else '#5588aa')
        offset=(3,-17) if name=='delayed_64' else (3,6)
        axes[1].annotate(name,(xx,r['gain_pct']),xytext=offset,textcoords='offset points',fontsize=8)
    axes[1].axhline(.5,c='black',ls='--',label='Prespecified adoption floor')
    axes[1].set(xlabel='Mean sectors examined per development scene',ylabel='Development time saved (%)',title='More contraction work is not an adoption proof',ylim=(.05,.55));axes[1].margins(x=.2);axes[1].legend()
    fig.savefig(HERE/'figures/geometry_and_work.png',dpi=160);plt.close(fig)
    (OUT/'geometry_illustration.json').write_text(json.dumps(dict(illustration_only=True,additional_policy_runs=0,cases=records),indent=2),encoding='utf-8')

if __name__=='__main__':main()
