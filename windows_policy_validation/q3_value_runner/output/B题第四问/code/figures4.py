from pathlib import Path
import json,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle,Polygon as PatchPolygon,Wedge
from geometry4 import ring_plan,DOMAIN,EPS
ROOT=Path(__file__).resolve().parents[1]
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':160})
BLUE='#245c91';ORANGE='#d5813e';GREEN='#3a8a72';GRAY='#728496'


def save(fig,name):
    fig.savefig(ROOT/'figures'/name,dpi=190,bbox_inches='tight',facecolor='white');plt.close(fig)


def main():
    s=json.loads((ROOT/'results/summary.json').read_text())
    rows=json.loads((ROOT/'results/validation.json').read_text())
    pts,ids,pieces=ring_plan()
    fig,axes=plt.subplots(1,2,figsize=(10,4.5))
    ax=axes[0];ax.add_patch(Circle((0,0),1.8,fc='#eef3f8',ec='black',lw=1))
    for r in [.995,1.866]:ax.add_patch(Circle((0,0),r,fill=False,ec=GRAY,ls='--',lw=.7))
    ax.scatter(pts[1:9,0]/1000,pts[1:9,1]/1000,c=BLUE,s=30,label='8 inner stations  r = 995 m')
    ax.scatter(pts[9:,0]/1000,pts[9:,1]/1000,c=ORANGE,s=30,label='12 outer stations  r = 1866 m')
    ax.scatter([0],[0],c='black',s=25,label='Initial station')
    ax.set(aspect='equal',xlim=(-2.1,2.1),ylim=(-2.1,2.1),xlabel='East (km)',ylabel='North (km)',title='21 stations with a continuous certificate')
    ax.legend(fontsize=8,loc='lower center',bbox_to_anchor=(.5,-.35),frameon=False)
    ax=axes[1];a=np.arange(6)*math.pi/3;old=np.vstack(([0,0],1.125*np.c_[np.cos(a),np.sin(a)]))
    ax.add_patch(Circle((0,0),1.8,fc='#f7f7f7',ec='black',lw=1))
    ax.add_patch(Wedge((1.8,0),1.,-90,90,fc='#f2cfaa',ec=ORANGE,alpha=.8))
    ax.scatter(old[:,0],old[:,1],c=GRAY,s=25,label='Q3 search stations')
    ax.scatter([1.8],[0],marker='*',s=160,c=ORANGE,zorder=5,label='Outward-facing source')
    ax.annotate('All 7 stations are behind the source',xy=(.7,.6),xytext=(-1.8,1.4),fontsize=9,arrowprops={'arrowstyle':'->','color':GRAY})
    ax.set(aspect='equal',xlim=(-2.0,2.9),ylim=(-2,2),xlabel='East (km)',title='Why the Q3 guarantee does not carry over')
    ax.legend(fontsize=8,loc='lower center',bbox_to_anchor=(.5,-.35),frameon=False)
    save(fig,'coverage.png')

    fig,ax=plt.subplots(figsize=(9,3.1))
    h=1500*math.tan(EPS);cut=600
    ax.fill([0,1500,1500],[0,h,-h],color='#dce8f2',label='Bearing-feasible region')
    ax.fill([cut,1500,1500,cut],[-cut*math.tan(EPS),-h,h,cut*math.tan(EPS)],color='#f1ceb0',label='Removed after both probes are silent')
    ax.plot([cut,cut],[-h-1,h+1],c=BLUE,lw=2);ax.scatter([cut,cut],[-h-1,h+1],c=BLUE)
    ax.scatter([0],[0],c='black',zorder=5);ax.text(0,-15,'Positive anchor A',fontsize=9)
    ax.scatter([350],[0],marker='*',c=ORANGE,s=110,zorder=5);ax.text(280,9,'Example source',fontsize=9)
    ax.annotate('',xy=(170,0),xytext=(335,0),arrowprops={'arrowstyle':'->','color':ORANGE})
    ax.text(190,-23,'Emission toward A',fontsize=9)
    ax.text(cut+20,h+1,'q+',fontsize=10);ax.text(cut+20,-h-2,'q-',fontsize=10)
    ax.set(xlim=(-50,1550),ylim=(-50,50),xlabel='Forward distance from positive anchor (m)',ylabel='Lateral distance (m)',title='A valid paired-silence cut uses the positive anchor')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.3),ncol=2,frameon=False,fontsize=8)
    save(fig,'paired_probes.png')

    fig,axes=plt.subplots(1,2,figsize=(10.2,4))
    keys=['uniform','boundary','clustered','minimum_radius'];labels=['Uniform','Boundary','Clustered','Min. radius']
    x=np.arange(4)
    for dx,key,col,lab in [(-.19,'ring_baseline',ORANGE,'Same-coverage baseline'),(.19,'selected',BLUE,'Optimized')]:
        vals=[s['layout'][k][key]['mean_s'] for k in keys]
        bars=axes[0].bar(x+dx,vals,.36,color=col,label=lab);axes[0].bar_label(bars,fmt='%.0f',fontsize=8,padding=3)
    axes[0].set(xticks=x,xticklabels=labels,ylabel='Time per target (s)',ylim=(0,770));axes[0].legend(fontsize=8,frameon=False)
    aa=[r['average_time_s'] for r in rows[:400]];bb=[r['average_time_s'] for r in rows[400:800]]
    axes[1].scatter(bb,aa,s=10,alpha=.4,c=BLUE)
    axes[1].plot([200,1000],[200,1000],ls='--',c=GRAY,lw=1)
    axes[1].set(xlabel='Same-coverage baseline (s/target)',ylabel='Optimized (s/target)',xlim=(200,1000),ylim=(200,1000),title='400 paired cases  all below equality')
    save(fig,'validation.png')

    fig,axes=plt.subplots(1,2,figsize=(10.2,3.7))
    names=['mesh_baseline','ring_baseline','selected'];labels=['27-station baseline','21-station baseline','Optimized']
    bottom=np.zeros(3)
    for cost,color,label in [('move',BLUE,'Movement'),('measure',ORANGE,'Sensing'),('switch',GREEN,'Switching'),('optical',GRAY,'Optical'),('laser','#a4b3bf','Removal')]:
        vals=[s[n]['cost_means'][cost] for n in names];axes[0].bar(labels,vals,bottom=bottom,color=color,label=label);bottom+=vals
    axes[0].set(ylabel='Complete virtual task time (s)');axes[0].tick_params(axis='x',labelsize=8)
    axes[0].legend(fontsize=8,frameon=False,ncol=3,loc='upper center',bbox_to_anchor=(.5,1.20))
    beams=['inward','mixed','tangent','outward']
    vals=[s['beam'][b]['selected']['mean_s'] for b in beams]
    bars=axes[1].bar(['Inward','Random','Tangential','Outward'],vals,color=[GREEN,BLUE,GRAY,ORANGE]);axes[1].bar_label(bars,fmt='%.1f',padding=3)
    axes[1].set(ylim=(0,620),ylabel='Optimized time per target (s)',title='Directional orientation sensitivity')
    save(fig,'costs.png')

    fig,axes=plt.subplots(1,2,figsize=(10.2,4.6))
    for ax,name,title in zip(axes,['ring_baseline','selected'],['Search first, then clear','Interleaved optimized policy']):
        folder=ROOT/f'results/runs/{name}_200_boundary_smooth'
        scenario=json.loads((folder/'scenario.json').read_text());events=[json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
        pos=[[0,0]]
        for ev in events:
            if ev['kind']=='request' and 'position' in ev['request']:
                q=ev['request']['position'];pos.append([q['x'],q['y']])
        path=np.asarray(pos)/1000
        ax.add_patch(Circle((0,0),1.8,fc='#f7f9fb',ec='black',lw=.9))
        ax.plot(path[:,0],path[:,1],color=BLUE,lw=.7,alpha=.8)
        for t in scenario['targets']:
            ax.scatter(t['x']/1000,t['y']/1000,marker='*',s=70,c=ORANGE,zorder=5)
            theta=scenario['directions_rad'][str(t['channel'])]
            if theta is not None:
                ax.arrow(t['x']/1000,t['y']/1000,.18*math.cos(theta),.18*math.sin(theta),width=.005,head_width=.045,color=ORANGE,zorder=6)
        ax.scatter(pts[:,0]/1000,pts[:,1]/1000,s=8,c=GRAY)
        result=json.loads((folder/'summary.json').read_text())
        ax.set(aspect='equal',xlim=(-2.1,2.1),ylim=(-2.1,2.1),xlabel='East (km)',ylabel='North (km)',title=f'{title}\n{result["virtual_time_s"]:.0f} s  {result["cleared_count"]} sources')
    save(fig,'routes.png')

if __name__=='__main__':main()
