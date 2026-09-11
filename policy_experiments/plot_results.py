"""Standalone scientific result figure; no application or baseline changes."""
import os
from pathlib import Path
from . import HERE
os.environ['MPLCONFIGDIR']=str(HERE/'audit/matplotlib_cache')
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def plot(out):
    out=Path(out);rows=json.loads((out/'rows.json').read_text())
    summary=json.loads((out/'comparison.json').read_text())['policies']
    names=['frozen','frozen_schedule_gain','frozen_schedule_rollout']
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,2,figsize=(15,10),layout='constrained')
    fig.suptitle('B3 paired benchmark | 200 synthetic cases per policy',fontsize=18,weight='bold')
    labels=['Frozen','Frozen schedule + gain','Frozen schedule + rollout']
    ax=axes[0,0]
    ax.boxplot([[r['average_time_s'] for r in rows if r['policy']==p] for p in names],tick_labels=labels,orientation='horizontal',showfliers=True)
    ax.set_title('A  Localizer-only ablation');ax.set_xlabel('Virtual seconds per target (lower is better)')
    ax=axes[0,1]
    all_names=sorted(summary,key=lambda p:summary[p]['metrics']['average_time_s']['mean'])
    means=[summary[p]['metrics']['average_time_s']['mean'] for p in all_names]
    colors=['#264653' if p=='frozen' else '#2a9d8f' if p.startswith('frozen_schedule') else '#e9a23b' for p in all_names]
    ax.barh(all_names,means,color=colors);ax.invert_yaxis()
    ax.set_title('B  Overall mean');ax.set_xlabel('Virtual seconds per target')
    ax=axes[1,0]
    baseline={r['case']:r for r in rows if r['policy']=='frozen'}
    for name,color in zip(names[1:],['#2a9d8f','#c25283']):
        rs=sorted([r for r in rows if r['policy']==name],key=lambda r:r['case'])
        delta=np.array([r['average_time_s']-baseline[r['case']]['average_time_s'] for r in rs])
        ax.plot(np.arange(len(delta)),np.sort(delta),label=name.removeprefix('frozen_schedule_'),color=color)
    ax.axhline(0,color='#444',linewidth=.8);ax.legend()
    ax.set_title('C  Paired localizer effect distribution');ax.set_xlabel('Cases, sorted within each policy');ax.set_ylabel('Delta seconds per target vs frozen')
    ax=axes[1,1]
    selected=['frozen','frozen_schedule_gain','frozen_schedule_rollout','pdf_immediate_gain','pdf_deferred_gain','pdf_hybrid_gain']
    left=np.zeros(len(selected))
    for stage,color in [('search','#e9a23b'),('localize','#2a9d8f'),('clear','#c25283')]:
        values=np.array([summary[p]['stage_cost_seconds'][stage]['move'] for p in selected])
        ax.barh(selected,values,left=left,label=stage+' movement',color=color);left+=values
    values=np.array([sum(summary[p]['cost_seconds'][k] for k in ('measure','switch','optical','laser')) for p in selected])
    ax.barh(selected,values,left=left,label='fixed actions',color='#718096');ax.invert_yaxis();ax.legend(fontsize=8)
    ax.set_title('D  Mean episode cost decomposition');ax.set_xlabel('Virtual seconds per episode')
    fig.savefig(out/'comparison.png',dpi=170)
    plt.close(fig)


if __name__=='__main__':
    import sys
    plot(Path(sys.argv[1]))
