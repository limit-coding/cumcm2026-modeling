from active_solver import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
plt.rcParams.update({'font.family':'Arial Unicode MS','axes.unicode_minus':False,'font.size':10,'savefig.dpi':200})
r=json.loads((ROOT/'results/active_results.json').read_text());old=json.loads((ROOT/'results/final.json').read_text());q=np.array(r['refined']['q']);qa=np.array(old['refined']['q'])
def save(fig,name):
 fig.savefig(ROOT/'figures'/f'{name}.png',bbox_inches='tight');fig.savefig(ROOT/'figures'/f'{name}.svg',bbox_inches='tight');plt.close(fig)
x=np.linspace(730,1080,100);y=np.linspace(350,800,100);z=np.empty((len(y),len(x)));dn=z.copy();margin=z.copy();f=ActiveObjective(16,.05)
for j,b in enumerate(y):
 for i,a in enumerate(x):
  rr=f.evaluate([a,b],True);z[j,i]=rr['worst'];dn[j,i]=rr['no_signal'];margin[j,i]=min(margins([a,b]))
np.savez_compressed(ROOT/'results/active_map.npz',x=x,y=y,worst=z,no_signal=dn)
fig,ax=plt.subplots(figsize=(8,5));cs=ax.contourf(x,y,z,[98,100,105,111,120,140,180,250],cmap='YlGnBu_r',extend='both');fig.colorbar(cs,ax=ax,label='三分支最坏直径 / m')
cs1=ax.contour(x,y,dn,[50,100,150],colors='#a54417',linestyles='--');ax.clabel(cs1,fmt=lambda v:f'无信号 {v:.0f} m',fontsize=8)
ax.contour(x,y,margin,[0],colors='black',linewidths=1.4)
for name,p,offset in [('A',qa,(-80,-95)),('B',q,(-45,80))]:
 ax.scatter(*p,marker='*',s=160,c='#b72038');ax.annotate(f'Policy {name}\n({p[0]:.2f}, {p[1]:.2f})',p,xytext=p+offset,arrowprops={'arrowstyle':'->'},fontsize=10)
ax.text(735,370,'黑实线内侧为 guaranteed-hit 域\n虚线为 no_signal 后验直径',fontsize=9);ax.set(xlabel='沿首次示向方向 a / m',ylabel='垂直偏移 |b| / m',title='允许丢信号后的选点区域  镜像点等价');save(fig,'active_region')
fig,axs=plt.subplots(1,2,figsize=(10,3.5));p=prior(arcs=128);nh=np.array(r['refined']['branches']['no_signal_hull']);hull=ConvexHull(nh)
axs[0].add_patch(Polygon(p,color='#cbd7e5'));axs[0].add_patch(Polygon(nh[hull.vertices],color='#b72038'));axs[0].plot([0,q[0]],[0,q[1]],'k--',lw=1);axs[0].scatter(*q,s=40,c='black');axs[0].text(q[0]+15,q[1],'S₂');axs[0].set(xlim=(-20,1530),ylim=(-70,550),xlabel='x / m',ylabel='y / m',title='完整扇形与第二点');axs[0].set_aspect('equal')
xx=np.linspace(5,110,1000);yy=np.linspace(-2.1,2.1,200);X,Y=np.meshgrid(xx,yy);pts=np.c_[X.ravel(),Y.ravel()];mask=(np.linalg.norm(pts,axis=1)>5)&(abs(np.arctan2(pts[:,1],pts[:,0]))<=EPS)&(np.linalg.norm(pts-q,axis=1)>1000)&(2*pts@q<q@q)
axs[1].contourf(X,Y,mask.reshape(X.shape),levels=[.5,1.5],colors=['#b72038'],alpha=.65);axs[1].plot([5,110],np.array([5,110])*np.tan(EPS),'k-',lw=.6);axs[1].plot([5,110],-np.array([5,110])*np.tan(EPS),'k-',lw=.6);axs[1].set(xlabel='x / m',ylabel='y / m',title='no_signal 后验放大  纵轴放大显示');fig.tight_layout();save(fig,'active_posterior')
fig,ax=plt.subplots(figsize=(7.5,4));ax.plot([a['budget'] for a in old['pareto']]+[old['refined']['distance']],[a['upper'] for a in old['pareto']]+[old['refined']['upper']],'o-',label='Policy A')
ax.plot([a['budget'] for a in r['budgets']],[a['fine']['worst'] for a in r['budgets']],'s--',label='Policy B');ax.scatter([np.linalg.norm(q)],[r['refined']['branches']['worst']],marker='*',s=160);ax.axhline(110.9693,c='gray',lw=.8);ax.set(xlim=(480,1105),ylim=(90,260),xlabel='移动预算 / m',ylabel='最坏定位直径上界 / m',title='移动预算对照  低预算时两策略结果接近');ax.legend();fig.tight_layout();save(fig,'active_pareto')
