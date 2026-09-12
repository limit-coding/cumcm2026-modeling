"""Development data diagnostics, not independent-confirmation claims."""
from pathlib import Path
import json,csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
HERE=Path(__file__).resolve().parent/'output/局部续策价值实验';OUT=HERE/'results'
rows=[json.loads(s) for s in (OUT/'dev.jsonl').read_text(encoding='utf-8').splitlines()]
data=[]
for v in sorted({r['variant'] for r in rows}):
    rr=[r for r in rows if r['variant']==v]
    data.append(dict(variant=v,cases=len(rr),mean_s=np.mean([r['virtual_time_s']/r['n'] for r in rr]),
        mean_extra=np.mean([r['mechanisms']['extra_measurements'] for r in rr]),
        branch_pairs=np.mean([r['continuation_stats']['branch_pairs'] for r in rr]),
        near_deleted=np.mean([r['continuation_stats']['near_deleted'] for r in rr])))
with (OUT/'development_diagnostics.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
fig,axes=plt.subplots(1,2,figsize=(12,4.5),layout='constrained')
base=next(r for r in data if r['variant']=='baseline')
for prefix,color in [('d1','#0072b2'),('d2','#d55e00')]:
    rs=[next(r for r in data if r['variant']==f'{prefix}_{w}') for w in (25,50,100)]
    axes[0].plot([r['mean_extra'] for r in rs],[r['mean_s'] for r in rs],'-o',label=prefix,color=color)
    offsets={'d1_25':(-35,-18),'d2_25':(8,8),'d1_50':(-38,8),'d2_50':(8,-18),'d1_100':(8,8),'d2_100':(8,-18)}
    for r in rs:axes[0].annotate(r['variant'].split('_')[1]+'%',(r['mean_extra'],r['mean_s']),xytext=offsets[r['variant']],textcoords='offset points')
    axes[1].plot([25,50,100],[r['branch_pairs'] for r in rs],'-o',label=prefix,color=color)
axes[0].scatter([base['mean_extra']],[base['mean_s']],marker='*',s=120,c='black',label='bounded')
axes[0].set(xlabel='Mean optional measurements per scene',ylabel='Mean seconds / source',title='Less sensing is not always faster')
axes[0].legend();axes[1].legend()
axes[0].margins(y=.10)
axes[1].set(xlabel='Continuation weight (%)',ylabel='Mean hypothetical before/after pairs per scene',title='Prediction work (not CPU seconds)')
fig.suptitle('Development diagnostics: 140 common scenes per strategy')
(HERE/'figures').mkdir(exist_ok=True);fig.savefig(HERE/'figures/development_diagnostics.png',dpi=160);plt.close(fig)
print('Saved development diagnostics for',len(data),'strategies')
