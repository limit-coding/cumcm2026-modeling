"""Labelled analytic example, distinct from measured benchmark results."""
from pathlib import Path
import json, math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent/'output/路线边际价值实验'
q=np.array([-1000.,0.]);nxt=np.array([1000.,0.]);c=np.array([0.,0.])
ys=np.linspace(0,700,200)
cost=2*np.sqrt(1000**2+ys**2)-2000
delta=300.;added=2*math.hypot(1000,delta)-2000
fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
for yy,label,color in [(0,'Before: center','#555555'),(delta,'Branch +300m','#0072b2'),(-delta,'Branch -300m','#d55e00')]:
    axes[0].plot([-1000,0,1000],[0,yy,0],'-o',label=label,color=color)
axes[0].set(aspect='equal',xlabel='x (m)',ylabel='y (m)',title='Schematic: same fixed visit order')
axes[0].legend()
axes[1].plot(ys,cost/5.,color='#0072b2')
axes[1].scatter([delta],[added/5.],c='#d55e00')
axes[1].annotate(f'{added/5.:.3f}s',xy=(delta,added/5.),xytext=(delta+30,added/5.+5))
axes[1].set(xlabel='Symmetric branch displacement (m)',ylabel='Route correction penalty (s)',title='Revealed travel can penalize information')
fig.suptitle('Analytic example only; not a sampled scene or measured policy gain')
(HERE/'figures').mkdir(exist_ok=True)
fig.savefig(HERE/'figures/convexity_example.png',dpi=160);plt.close(fig)
(HERE/'results/analytic_example.json').write_text(json.dumps(dict(example_only=True,added_m=added,penalty_s=added/5.,branch_mean_equals_center=True),indent=2),encoding='utf-8')
print('Schematic penalty seconds:',added/5.)

# The second panel file uses actual retained historical runs, not the schematic.
rows=[json.loads(s) for s in (HERE/'results/regression.jsonl').read_text(encoding='utf-8').splitlines()]
base={r['seed']:r for r in rows if r['variant']=='baseline'}
r=max((r for r in rows if r['variant']=='fixed_100'),key=lambda x:x['virtual_time_s']/base[x['seed']]['virtual_time_s'])
a=base[r['seed']]
keys=('seed','n','layout','error','virtual_time_s','move_m','measure_count','switch_count','failed_clears','valid')
delta=[(r['move_m']-a['move_m'])/5,5*(r['measure_count']-a['measure_count']),r['switch_count']-a['switch_count']]
assert a['failed_clears']==r['failed_clears']==0
assert abs(sum(delta)-(r['virtual_time_s']-a['virtual_time_s']))<1e-4
data=dict(baseline={k:a[k] for k in keys},fixed_100={k:r[k] for k in keys},
          delta_components_s=dict(zip(('move','measure','switch'),delta)),total_delta_s=r['virtual_time_s']-a['virtual_time_s'])
(HERE/'results/historical_failure.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
fig,ax=plt.subplots(figsize=(7,4),layout='constrained');values=delta+[sum(delta)]
ax.bar(['Travel','Measurements','Switches','Total'],values,color=['#d55e00' if x>0 else '#0072b2' for x in values])
for i,v in enumerate(values):ax.annotate(f'{v:+.2f}',(i,v),xytext=(0,5 if v>=0 else -15),textcoords='offset points',ha='center')
ax.axhline(0,color='black',lw=.8)
ax.set(title=f'Historical regression: fixed_100, seed {r["seed"]}, n={r["n"]}',ylabel='Extra task seconds vs current bounded')
fig.savefig(HERE/'figures/historical_costs.png',dpi=160);plt.close(fig)
