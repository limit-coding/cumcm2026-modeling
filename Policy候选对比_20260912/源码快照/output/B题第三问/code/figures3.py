from pathlib import Path
import json
import math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle

ROOT=Path(__file__).resolve().parents[1]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                     'axes.spines.right':False,'axes.titleweight':'bold','figure.dpi':150})
BLUE='#2463a4';ORANGE='#da7835';GREEN='#36846b'


def save(fig,name):
    fig.savefig(ROOT/'figures'/name,dpi=190,bbox_inches='tight',facecolor='white')
    plt.close(fig)


def main():
    summary=json.loads((ROOT/'results/summary.json').read_text())
    fig,ax=plt.subplots(figsize=(7.0,5.3))
    ax.add_patch(Circle((0,0),1.8,facecolor='#f3f6fa',edgecolor='black',lw=1.5))
    ax.add_patch(Circle((0,0),1.0,fill=False,color=BLUE,lw=1.2))
    for i in range(6):
        t=i*math.pi/3
        x,y=1.125*math.cos(t),1.125*math.sin(t)
        ax.add_patch(Circle((x,y),1.0,fill=False,color=BLUE,alpha=.55,lw=.9))
        ax.plot([x,1.725*math.cos(t)],[y,1.725*math.sin(t)],color=ORANGE,lw=4,solid_capstyle='round')
        ax.scatter([x],[y],s=25,c=BLUE,zorder=5)
        ax.text(x+.07,y+.07,f'S{i+1}',fontsize=9)
    ax.scatter(0,0,c='black',s=30);ax.text(.07,.07,'O')
    ax.plot([],[],c=BLUE,label='Guaranteed sensing disks (1 km)')
    ax.plot([],[],c=ORANGE,lw=4,label='Safe radial intervals: 1.125 to 1.725 km')
    ax.set(xlim=(-2.2,2.2),ylim=(-2.15,2.15),xlabel='East (km)',ylabel='North (km)',aspect='equal')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.12),frameon=False,fontsize=9)
    save(fig,'coverage.png')

    labels=['Uniform','Boundary','Clustered','Min. radius']
    keys=['uniform','boundary','clustered','minimum_radius']
    a=[summary['by_layout'][k]['selected']['mean_s'] for k in keys]
    b=[summary['by_layout'][k]['baseline']['mean_s'] for k in keys]
    fig,axes=plt.subplots(1,2,figsize=(10.2,4.2),gridspec_kw={'width_ratios':[1.2,1]})
    x=np.arange(4)
    for dx,vals,color,label in [(-.19,b,ORANGE,'Search-first baseline'),(.19,a,BLUE,'Optimized policy')]:
        bar=axes[0].bar(x+dx,vals,.36,color=color,label=label)
        axes[0].bar_label(bar,fmt='%.0f',fontsize=8,padding=2)
    axes[0].set(xticks=x,xticklabels=labels,ylabel='Mean time per target (s)',ylim=(0,490))
    axes[0].legend(fontsize=8,frameon=False,loc='upper right')
    axes[0].grid(axis='y',alpha=.15);axes[0].set_axisbelow(True)
    rows=json.loads((ROOT/'results/validation.json').read_text())
    lookup={(r['seed'],r['layout'],r['error_model']):r for r in rows if r['config']['policy']=='baseline'}
    for k,color,label in zip(keys,[BLUE,ORANGE,GREEN,'#9365a6'],labels):
        rr=[r for r in rows if r['config']['policy']=='adaptive' and r['layout']==k]
        axes[1].scatter([lookup[(r['seed'],r['layout'],r['error_model'])]['average_time_s'] for r in rr],
                        [r['average_time_s'] for r in rr],s=14,c=color,alpha=.6,label=label,edgecolors='none')
    axes[1].plot([100,550],[100,550],c='#888888',ls='--',lw=1)
    axes[1].set(xlabel='Baseline (s / target)',ylabel='Optimized (s / target)',xlim=(100,550),ylim=(100,550))
    axes[1].legend(fontsize=8,frameon=False,loc='upper left')
    fig.tight_layout(w_pad=2)
    save(fig,'validation.png')

    fig,axes=plt.subplots(1,2,figsize=(10.2,4.5))
    for ax,name,title,color in zip(axes,['baseline','selected'],['Search-first baseline','Optimized policy'],[ORANGE,BLUE]):
        folder=ROOT/'results/runs'/f'{name}_200_uniform_smooth'
        scenario=json.loads((folder/'scenario.json').read_text())
        stats=json.loads((folder/'summary.json').read_text())
        events=[json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
        points=[[0.,0.]]
        for e in events:
            if e.get('kind')=='request' and 'position' in e['request']:
                p=e['request']['position'];points.append([p['x']/1000,p['y']/1000])
        xy=np.array(points)
        ax.add_patch(Circle((0,0),1.8,facecolor='#f7f9fb',edgecolor='#7c8490',lw=1))
        ax.plot(xy[:,0],xy[:,1],c=color,lw=1.0,alpha=.75)
        targets=np.array([[t['x']/1000,t['y']/1000] for t in scenario['targets']])
        ax.scatter(targets[:,0],targets[:,1],marker='*',s=45,c=GREEN,label='True targets (evaluation only)',zorder=4)
        ax.scatter(0,0,c='black',s=20,zorder=5)
        ax.set(aspect='equal',xlim=(-2,2),ylim=(-2,2),xlabel='East (km)',ylabel='North (km)',
               title=f"{title}\n{stats['virtual_time_s']:.0f} s; {stats['move_m']/1000:.2f} km")
        ax.legend(fontsize=7,loc='lower right',frameon=False)
    fig.tight_layout(w_pad=2)
    save(fig,'routes.png')

    fig,ax=plt.subplots(figsize=(8.2,3.0))
    left=np.zeros(2)
    for key,label,color in [('move','Movement',BLUE),('measure','Measurements',ORANGE),('switch','Channel switches','#9365a6'),('optical','Optical',GREEN),('laser','Clearing','#b5bdc7')]:
        val=[summary[name]['mean_cost'][key] for name in ['baseline','selected']]
        ax.barh(['Baseline','Optimized'],val,left=left,color=color,label=label,height=.48)
        left+=val
    for y,x in enumerate(left):ax.text(x+40,y,f'{x:.0f} s',va='center',fontsize=10)
    ax.set(xlabel='Mean complete-task virtual time (s)',xlim=(0,5400))
    ax.legend(ncol=5,loc='upper center',bbox_to_anchor=(.5,-.25),frameon=False,fontsize=8)
    ax.invert_yaxis()
    save(fig,'costs.png')


if __name__=='__main__':main()
