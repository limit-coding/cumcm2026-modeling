"""Illustrate the detector region separately from the unknown-source region."""
from pathlib import Path
import sys
import numpy as np
from shapely.geometry import MultiPoint,Point
from shapely.ops import nearest_points
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/定向可见域实验'
sys.path.insert(0,str(HERE))
from visibility_geometry import visible_kernel

def main():
    p=np.array([[280.,-60.],[440.,-60.],[440.,60.],[280.,60.]])
    a=np.array([[-500.,-140.],[-500.,140.],[-350.,0.]])
    k=visible_kernel(p,a)
    fig,ax=plt.subplots(figsize=(10,4.8),layout='constrained')
    for i,v in enumerate(p):
        hull=MultiPoint(np.vstack((a,v))).convex_hull
        ax.plot(*np.asarray(hull.exterior.coords).T,color='gray',lw=.8,alpha=.65,label='Vertex convex hulls' if i==0 else None)
    ax.fill(*np.asarray(k.exterior.coords).T,color='#23a383',alpha=.4,label='K: guaranteed-visible detector positions')
    ax.fill(*p.T,color='#ea9b43',alpha=.7,label='P: possible source positions')
    ax.scatter(*a.T,c='#24364b',s=45,label='Actual positive observations')
    q=np.array(nearest_points(k,Point(*p.mean(axis=0)))[0].coords[0])
    ax.scatter(*q,marker='*',c='#b1335b',s=150,label='Example next detector position')
    ax.annotate('Visibility does not guarantee useful angle separation',xy=q,xytext=(-80,205),
                ha='center',fontsize=10,arrowprops={'arrowstyle':'->','color':'#b1335b'})
    ax.set(aspect='equal',xlabel='x (m)',ylabel='y (m)',ylim=(-220,245),title='Geometric illustration only; no performance data')
    ax.legend(loc='lower center',fontsize=8,ncol=2)
    (HERE/'figures').mkdir(exist_ok=True)
    fig.savefig(HERE/'figures/visible_region.png',dpi=170);plt.close(fig)

if __name__=='__main__':main()
