from solver import *
from finalize_results import posterior
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

plt.rcParams.update({'font.family':'Arial Unicode MS','axes.unicode_minus':False,'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':220})
data=json.loads((ROOT/'results/final.json').read_text())

def save(fig,name):
    fig.savefig(ROOT/'figures'/f'{name}.png',bbox_inches='tight')
    fig.savefig(ROOT/'figures'/f'{name}.svg',bbox_inches='tight')
    plt.close(fig)

# Candidate map. Heatmap is descriptive; guarantees use separate certified sweeps.
a=np.linspace(0,1020,103);b=np.linspace(0,1000,101);z=np.full((len(b),len(a)),np.nan);p=prior()
for j,y in enumerate(b):
 for i,x in enumerate(a):
  if min(margins([x,y]))>=0:z[j,i]=worst([x,y],p,.15,inflate=True)
np.savez_compressed(ROOT/'results/candidate_map.npz',a=a,b=b,z=z)
fig,ax=plt.subplots(figsize=(8.2,5.1))
levels=[110,120,150,200,300,500,800,1100,1500]
im=ax.contourf(a,b,z,levels=levels,cmap='YlGnBu_r',extend='max')
cs=ax.contour(a,b,z,levels=[120,150,200,300,500],colors='#f3f5f7',linewidths=.8);ax.clabel(cs,fmt='%d m',fontsize=9)
ang=np.linspace(0,2*np.pi,1000)
for r in [5,1000]:
 center=np.array([r*np.cos(EPS),-r*np.sin(EPS)])
 xx=center[0]+1000*np.cos(ang);yy=center[1]+1000*np.sin(ang)
 ax.plot(xx,yy,color='#566573',lw=1,alpha=.7)
ax.add_patch(Rectangle((810,520),30,25,fill=False,edgecolor='#db362d',lw=2))
q=data['refined']['q'];ax.scatter(*q,c='#e83124',marker='*',s=140,zorder=10)
ax.annotate('精度优先点\n(843.03, 545.53)',q,xytext=(590,810),arrowprops={'arrowstyle':'->','color':'#bd3026'},fontsize=10)
ax.annotate('候选矩形', (825,530),xytext=(470,700),arrowprops={'arrowstyle':'->','color':'#ff7968'},fontsize=10,color='white')
ax.set(xlim=(0,1030),ylim=(0,1010),xlabel='沿首次示向度前进 a / m',ylabel='垂直偏移 |b| / m',title='保证不丢失全向信号的候选区域及最坏直径')
fig.colorbar(im,ax=ax,label='最坏定位区域直径 / m',shrink=.85)
fig.tight_layout();save(fig,'candidate_region')

fig,ax=plt.subplots(figsize=(8,3.8))
rr=data['pareto'];xx=[r['budget']/5+5 for r in rr];yy=[r['upper'] for r in rr]
ax.plot(xx,yy,'o-',color='#205b84',lw=2)
ax.scatter(data['practical']['time'],data['practical']['upper'],s=70,color='#cf3d31',zorder=5)
for idx in [0,2,4,6,8]:ax.annotate(f"{rr[idx]['budget']} m",(xx[idx],yy[idx]),xytext=(6,7),textcoords='offset points',fontsize=9)
ax.set(xlabel='从首次检测结束到第二次检测结束的时间 / s',ylabel='最坏定位区域直径上界 / m',title='移动距离预算与定位精度的折中')
ax.grid(alpha=.18);fig.tight_layout();save(fig,'pareto')

q=np.array(data['refined']['q']);g,h=np.array(data['refined']['witness_points'])
betas=np.arctan2(np.array([g[1]-q[1],h[1]-q[1]]),np.array([g[0]-q[0],h[0]-q[0]]));beta=float(np.mean(betas))
po=posterior(q,beta,prior(arcs=128))
fig,axes=plt.subplots(1,2,figsize=(9.2,3.8),gridspec_kw={'width_ratios':[1.2,1]})
ax=axes[0]
ax.fill(p[:,0],p[:,1],color='#9bbdd3',alpha=.65,label='首次可能区域')
for goal in [g,h]:
 ax.plot([0,goal[0]],[0,goal[1]],color='#3c7190',lw=1)
 ax.plot([q[0],goal[0]],[q[1],goal[1]],color='#d47730',lw=1.2)
ax.scatter([0,q[0]],[0,q[1]],color=['black','#cf3d31'],s=40)
ax.annotate('首点', (0,0),xytext=(8,12),textcoords='offset points')
ax.annotate('第二点', q,xytext=(-55,-22),textcoords='offset points')
ax.set(xlabel='a / m',ylabel='b / m',title='两次读数均相同的目标对')
ax.set_aspect('equal');ax.grid(alpha=.15)
ax=axes[1];ax.fill(po[:,0],po[:,1],facecolor='#eed9bb',edgecolor='#ac671e',alpha=.75)
ax.plot([g[0],h[0]],[g[1],h[1]],'o-',color='#b9362c',lw=2)
ax.annotate('G',g,xytext=(4,-10),textcoords='offset points');ax.annotate('H',h,xytext=(-12,8),textcoords='offset points')
ax.text(1408,-42,f"|GH| = {np.linalg.norm(g-h):.6f} m",fontsize=10)
ax.set(xlabel='a / m',ylabel='b / m',title='最坏定位区域局部放大',xlim=(1385,1510),ylim=(-50,45));ax.grid(alpha=.15);ax.set_aspect('equal')
fig.tight_layout();save(fig,'worst_case')

fig,ax=plt.subplots(figsize=(8,3.6))
samples=data['verification']['stats'];labels=['精度优先','500 m 最优候选','沿示向线前进 500 m'];idx=np.arange(3)
ax.bar(idx-.18,[r['diameter_median'] for r in samples],width=.36,label='样本中位数',color='#3f7c9d')
ax.bar(idx+.18,[r['diameter_p95'] for r in samples],width=.36,label='样本 95% 分位数',color='#a8c3d1')
ax.set(xticks=idx,xticklabels=labels,ylabel='定位区域直径 / m',title='每种策略 3000 个同一批合成场景的比较')
ax.legend(frameon=False);ax.grid(axis='y',alpha=.15);fig.tight_layout();save(fig,'validation')
print('Figures complete')
