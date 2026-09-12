"""Show actual function-call reductions from the paired instrumented profile."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/续策计算复用实验'
record=json.loads((HERE/'results/profile.json').read_text(encoding='utf-8'))
functions=('continuation','circle','predict');labels=('Local continuation','Minimum enclosing circle','Legacy prediction')
fig,axes=plt.subplots(1,3,figsize=(12,4),layout='constrained')
for fn,label,ax in zip(functions,labels,axes):
    values=[]
    for run in record['runs']:
        values.append(sum(r['total_calls'] for r in run['continuation'] if r['function']==fn))
    bars=ax.bar(['Original d2_50','Both'],values,color=['#888888','#218b87'])
    ax.bar_label(bars,labels=[f'{v:,}' for v in values],padding=4)
    ax.set(ylim=(0,max(values)*1.35),title=label,ylabel='Actual call count')
    ax.text(.5,.98,f'{100*(1-values[1]/values[0]):.1f}% fewer calls',transform=ax.transAxes,ha='center',va='top')
fig.suptitle('Historical worst scene: seed 170203084, 13 sources\nSame actions and 3328.505989 simulated seconds; profile timings are not benchmark results')
(HERE/'figures').mkdir(exist_ok=True)
fig.savefig(HERE/'figures/profile_calls.png',dpi=160)
plt.close(fig)
