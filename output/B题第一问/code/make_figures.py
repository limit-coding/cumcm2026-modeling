from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon

ROOT=Path(__file__).resolve().parents[1]
F=ROOT/'figures';F.mkdir(exist_ok=True)
plt.rcParams.update({'font.family':'Heiti SC','font.size':11,'axes.unicode_minus':False,
                     'axes.spines.top':False,'axes.spines.right':False,
                     'savefig.dpi':220,'figure.facecolor':'white'})
E=json.loads((ROOT/'results/examples.json').read_text())
B=json.loads((ROOT/'results/benchmarks.json').read_text())
S=json.loads((ROOT/'results/sensitivity.json').read_text())
blue='#25608b';red='#b83c3c';green='#36806a'


def save(fig,name):
    fig.savefig(F/(name+'.png'),bbox_inches='tight',pad_inches=.15)
    fig.savefig(F/(name+'.svg'),bbox_inches='tight',pad_inches=.15)
    plt.close(fig)


def region(ax,p,color=blue):
    ax.add_patch(Polygon(p,closed=True,facecolor=color,alpha=.12,edgecolor='none'))
    pp=np.vstack((p,p[0]));ax.plot(pp[:,0],pp[:,1],color=color,lw=1.8)
    ax.scatter(p[:,0],p[:,1],c=color,s=22,zorder=5)
    ax.set_aspect('equal');ax.set_xlabel('x / 米');ax.set_ylabel('y / 米')


e=E['equilateral_counterexample'];p=np.asarray(e['output']['vertices'])
fig,axes=plt.subplots(1,2,figsize=(10.5,4.1),gridspec_kw={'width_ratios':[1,1.15]})
s=np.asarray(e['input']['stations']);theta=e['input']['bearings_deg']
for i in range(3):
    for a in [theta[i]-1,theta[i]+1]:
        v=np.array([np.cos(np.deg2rad(a)),np.sin(np.deg2rad(a))])
        end=s[i]+1100*v
        axes[0].plot([s[i,0],end[0]],[s[i,1],end[1]],color=blue,alpha=.5,lw=.8)
    axes[0].scatter(*s[i],c='black',s=22)
    axes[0].annotate(f'S{i+1}  {theta[i]:g}°',s[i],xytext=(4,5),textcoords='offset points')
region(axes[0],p)
axes[0].set_xlim(-1200,750);axes[0].set_ylim(-1050,1100)
axes[0].set_title('三个检测点及六条误差边界')
ax=axes[1];region(ax,p)
mid=np.asarray(e['output']['diameter_midpoint']);c=np.asarray(e['output']['mec_center'])
ax.add_patch(Circle(mid,20,fill=False,ls='--',lw=1.8,color=red,label='直径 D 的圆盘  R=20'))
ax.add_patch(Circle(c,e['output']['mec_radius_m'],fill=False,lw=1.8,color=green,label='最小覆盖圆盘  R=23.094'))
ax.scatter(*mid,c=red,marker='x',s=40);ax.scatter(*c,c=green,marker='+',s=55)
for label,v,off in zip(['A','B','C'],p,[(-12,-8),(6,-8),(5,6)]):
    ax.annotate(label,v,xytext=off,textcoords='offset points',weight='bold')
ax.set_xlim(-9,49);ax.set_ylim(-25,44);ax.set_title('交会区域放大图')
ax.set_xlabel('')
ax.legend(loc='upper center',bbox_to_anchor=(.5,-.09),frameon=False,fontsize=10)
fig.tight_layout(w_pad=2)
save(fig,'counterexample')

fig,axes=plt.subplots(1,2,figsize=(10.4,4.2))
for ax,key,title in zip(axes,['two_stations','three_stations'],['两个检测点  四边形','加入第三个检测点  六边形']):
    e=E[key]['output'];p=np.asarray(e['vertices']);region(ax,p)
    a,b=e['diameter_pair'];ax.plot(p[[a,b],0],p[[a,b],1],color=red,lw=2,label=f"D={e['diameter_m']:.6f} 米")
    ax.add_patch(Circle(e['mec_center'],e['mec_radius_m'],fill=False,color=green,ls='--',lw=1.4))
    for i,v in enumerate(p):ax.annotate(str(i+1),v,xytext=(4,4),textcoords='offset points',fontsize=9)
    ax.set_xlim(-23,23);ax.set_ylim(477,523);ax.set_title(title);ax.legend(frameon=False,loc='lower center',fontsize=10)
fig.tight_layout(w_pad=2)
save(fig,'example_regions')

fig,axes=plt.subplots(1,2,figsize=(10.4,3.6))
a=S['crossing_angle'];axes[0].semilogy([r['crossing_angle_deg'] for r in a],[r['D'] for r in a],'o-',color=blue,ms=4)
axes[0].set_xlabel('两条中心示向线的夹角 / 度');axes[0].set_ylabel('定位区域直径 D / 米')
axes[0].set_title('检测点至真实源均为 1000 米');axes[0].grid(alpha=.18)
a=S['error_bound'];axes[1].plot([r['epsilon_deg'] for r in a],[r['D'] for r in a],'o-',color=blue,ms=4)
axes[1].axvline(1,color=red,ls='--',lw=1)
axes[1].set_xlabel('角误差半宽 ε / 度');axes[1].set_ylabel('定位区域直径 D / 米')
axes[1].set_title('标准双站算例的误差敏感性');axes[1].grid(alpha=.18)
fig.tight_layout(w_pad=2)
save(fig,'sensitivity')

fig,axes=plt.subplots(1,2,figsize=(10.4,3.5))
r=B['intersection']
axes[0].loglog([x['n'] for x in r],[x['complete_ms'] for x in r],'o-',color=blue,label='完整优化程序')
q=[x for x in r if x['brute_ms'] is not None]
axes[0].loglog([x['n'] for x in q],[x['brute_ms'] for x in q],'s--',color=red,label='交点枚举及顶点穷举')
axes[0].set_xlabel('检测点数 n');axes[0].set_ylabel('时间 / 毫秒');axes[0].legend(frameon=False,fontsize=9)
r=B['diameter'];axes[1].loglog([x['h'] for x in r],[x['calipers_ms'] for x in r],'o-',color=blue,label='旋转卡壳')
q=[x for x in r if x['pairwise_ms'] is not None]
axes[1].loglog([x['h'] for x in q],[x['pairwise_ms'] for x in q],'s--',color=red,label='逐对穷举')
axes[1].set_xlabel('凸多边形顶点数 h');axes[1].set_ylabel('时间 / 毫秒');axes[1].legend(frameon=False,fontsize=9)
for ax in axes:ax.grid(alpha=.18)
fig.tight_layout(w_pad=2)
save(fig,'performance')
print('Created four figures')
