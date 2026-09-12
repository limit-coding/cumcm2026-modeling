"""Show persistent sector geometry on a fixed offline illustration."""
from analyze_joint import HERE,OUT
from joint_geometry import SectorBank
import math,json
import numpy as np
from shapely.geometry import Polygon,Point
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
    rng=np.random.default_rng(210999012);g=rng.uniform(-1000,1000,2);theta=rng.uniform(-math.pi,math.pi)
    positive=[];negative=[];bank=SectorBank(256,2);records=[]
    for t in range(3):
        for sign,points in ((1,positive),(-1,negative)):
            for j in range(2):
                angle=theta+rng.uniform(-1.55,1.55)+(0 if sign==1 else math.pi)
                points.append(g+rng.uniform(100,400)*np.array([math.cos(angle),math.sin(angle)]))
        half=300-40*t;poly=g+np.array([[-half,-half],[half,-half],[half,half],[-half,half]])
        memory,stats=bank.update(poly,positive,negative);reset,_=SectorBank(256,2).update(poly,positive,negative)
        assert Polygon(memory).distance(Point(*g))<1e-6
        records.append(dict(step=t+1,input_poly=poly.tolist(),persistent_poly=memory.tolist(),reset_poly=reset.tolist(),
                            input_area_m2=Polygon(poly).area,persistent_area_m2=Polygon(memory).area,reset_area_m2=Polygon(reset).area,stats=stats))
    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    ax=axes[0];ax.fill(*(poly-g).T,color='gray',alpha=.15,label='Current input')
    for region in bank.regions:
        if region is not None:ax.plot(*np.vstack([region-g,region[0]-g]).T,color='#77a3b2',alpha=.2,lw=.5)
    for region,label,color in ((reset,'Reset per update','#b1782d'),(memory,'Persistent sectors','#b4494e')):
        ax.plot(*np.vstack([region-g,region[0]-g]).T,color=color,lw=2,label=label)
    ax.scatter(0,0,c='black',marker='*',s=65,label='Truth (offline only)')
    ax.set(aspect='equal',xlabel='Relative x (m)',ylabel='Relative y (m)',title='Separate angle branches survive projection');ax.legend(fontsize=8)
    final=records[-1]
    ax.text(.98,.02,f"Reset area: {final['reset_area_m2']:.1f} m²\nPersistent: {final['persistent_area_m2']:.1f} m²",transform=ax.transAxes,ha='right',va='bottom',fontsize=8,bbox=dict(facecolor='white',alpha=.85,edgecolor='none'))
    for field,label in (('input_area_m2','Input region'),('reset_area_m2','Reset'),('persistent_area_m2','Persistent')):
        axes[1].plot([1,2,3],[r[field] for r in records],'o-',label=label)
    axes[1].set(xticks=[1,2,3],xlabel='Public-history update',ylabel='Outer polygon area (m²)',title='Geometry illustration; not a task-time score');axes[1].legend()
    (HERE/'figures').mkdir(exist_ok=True);fig.savefig(HERE/'figures/joint_geometry.png',dpi=160);plt.close(fig)
    (OUT/'geometry_illustration.json').write_text(json.dumps(dict(offline_only=True,additional_policy_runs=0,records=records),indent=2),encoding='utf-8')

if __name__=='__main__':main()
