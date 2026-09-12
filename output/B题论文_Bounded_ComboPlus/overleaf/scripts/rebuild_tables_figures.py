"""Reaggregate frozen records; no simulator runs and no official-data imputation."""
from pathlib import Path
import csv,json,hashlib
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'data';T=ROOT/'tables';F=ROOT/'figures'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
def read(name):return json.loads((D/name).read_text())
def csvread(name):return list(csv.DictReader((D/name).open(encoding='utf-8-sig')))
rows=csvread('q3_cases.csv');by={v:sorted([r for r in rows if r['variant']==v],key=lambda r:(int(r['n']),int(r['seed']))) for v in ['h000','ref01','ref41','bounded']}
summary={}; q3vals={}
for v,rr in by.items():
 assert len(rr)==700 and len({(r['n'],r['seed']) for r in rr})==700
 assert all(r['valid']=='True' for r in rr)
 y=np.array([float(r['average_time_s']) for r in rr]);q3vals[v]=y
 assert max(abs(float(r['virtual_time_s'])/int(r['n'])-float(r['average_time_s'])) for r in rr)<1e-7
 summary[v]={'mean':float(y.mean()),'p95':float(np.quantile(y,.95)),'passed':700}
old={r['variant']:r for r in csvread('q3_by_count.csv') if r['n']=='macro'}
for v in summary:assert abs(summary[v]['mean']-float(old[v]['mean_s']))<1e-8
rng=np.random.default_rng(912014101)
# Keep each source-count stratum at its observed size, sample paired indices.
bootbase=np.zeros(6000);bootcand=np.zeros(6000)
for i in range(7):
 idx=rng.integers(0,100,(6000,100))+100*i
 bootbase+=q3vals['h000'][idx].sum(axis=1);bootcand+=q3vals['bounded'][idx].sum(axis=1)
ci3=np.quantile(100*(1-bootcand/bootbase),[.025,.975])
delta3=q3vals['bounded']-q3vals['h000']
lines=[r'\begin{table}[htbp]\centering',r'\caption{第三问冻结测试的完整任务费用，700 个同场景配对}\label{tab:q3results}',r'\begin{tabularx}{\textwidth}{LCCC}\toprule',r'策略 & 完成案例数 & 均值/(s/源) & 95 分位数/(s/源)\\\midrule']
for v,label in [('h000','保护性覆盖基线'),('ref01','参考策略 01'),('ref41','参考策略 41'),('bounded',r'\Bounded{}')]:
 a=summary[v];lines.append(f"{label} & 700/700 & {a['mean']:.3f} & {a['p95']:.3f} \\\\")
lines += [r'\bottomrule\end{tabularx}\end{table}'];(T/'q3_summary.tex').write_text('\n'.join(lines))
q4=read('q4_holdout.json');stress=read('q4_stress.json')
def case(r):return tuple(r[k] for k in ['n','seed','layout','error','beam'])
def comparison(rr,policy,ref='combo'):
 b={case(r):r for r in rr if r['policy']==ref};c=sorted([r for r in rr if r['policy']==policy],key=case)
 assert len({case(r) for r in c})==len(c)
 assert all(r['passed'] and r['verification']['matches_truth_accounting'] for r in c)
 assert max(abs(r['total_s']/r['n']-r['per_target_s']) for r in c)<1e-7
 assert max(abs(sum(r['costs'].values())-r['total_s']) for r in c)<1e-7
 diff=np.array([r['per_target_s']-b[case(r)]['per_target_s'] for r in c]);y=np.array([r['per_target_s'] for r in c])
 blocks=defaultdict(list)
 for r,d in zip(c,diff):blocks[r['seed']].append(d)
 bm=np.array([np.mean(v) for k,v in sorted(blocks.items())]);rng=np.random.default_rng(20260912)
 ci=np.quantile(rng.choice(bm,(10000,len(bm))).mean(axis=1),[.025,.975])
 return {'mean':float(y.mean()),'p95':float(np.quantile(y,.95)),'delta':float(diff.mean()),'ci95':ci.tolist(),'cases':len(c),'blocks':len(blocks),'wins':int((diff<0).sum())},diff
qs={v:comparison(q4,v)[0] for v in ['baseline','ab','combo','fraction35']}
for v,a in qs.items():
 o=read('q4_statistics.json')['holdout'][v]
 assert abs(a['mean']-o['mean_s'])<1e-8
 assert np.max(abs(np.array(a['ci95'])-o['delta_ci95']))<1e-8
lines=[r'\begin{table}[htbp]\centering',r'\caption{第四问独立留出比较，350 个场景、50 个种子族}\label{tab:q4results}',r'\begin{tabularx}{\textwidth}{LCCC}\toprule',r'策略 & 完成案例数 & 均值/(s/源) & 95 分位数/(s/源)\\\midrule']
for v,label in [('baseline','原始控制器'),('ab','AB'),('combo','Combo'),('fraction35',r'\ComboPlus{}')]:
 a=qs[v];lines.append(f"{label} & 350/350 & {a['mean']:.3f} & {a['p95']:.3f} \\\\")
lines += [r'\bottomrule\end{tabularx}\end{table}'];(T/'q4_summary.tex').write_text('\n'.join(lines))
# Geometry schematic is explicitly illustrative, not an unrecorded simulation.
fig,ax=plt.subplots(figsize=(8,3.15));a,b,h=100,900,55;t=a+.35*(b-a)
poly=np.array([[a,-8],[b,-h],[b,h],[a,8]])
ax.add_patch(Polygon(poly,fc='#dbe6ef',ec='#253e52',lw=1.3));left=np.array([[a,-8],[t,-(8+(h-8)*(t-a)/(b-a))],[t,8+(h-8)*(t-a)/(b-a)],[a,8]])
ax.add_patch(Polygon(left,fc='#69ada9',ec='none',alpha=.65))
for yy,label in [(h+10,r'$q_+$'),(-h-10,r'$q_-$')]:
 ax.scatter(t,yy,c='#b35336',s=35,zorder=3);ax.text(t+18,yy,label,va='center');ax.plot([0,t],[0,yy],ls='--',c='#888',lw=.9)
ax.plot([t,t],[-80,80],c='#b35336',lw=1.1);ax.scatter(0,0,c='k',s=25);ax.text(-20,-17,r'$A$');ax.text(560,8,'Excluded after two silences',fontsize=10,ha='center');ax.text(245,4,'Retained',ha='center');ax.text(t,86,r'$t=a+0.35(b-a)$',ha='center')
ax.set(xlabel='Axial coordinate (m), illustrative',ylabel='Lateral coordinate (m)',xlim=(-45,950),ylim=(-90,110));ax.spines[['top','right']].set_visible(False);fig.tight_layout();fig.savefig(F/'paired_probe.pdf');plt.close(fig)
fig,axes=plt.subplots(1,3,figsize=(10,3.2),sharey=True)
d4=comparison(q4,'fraction35')[1];ss,ds=comparison(stress,'fraction35')
for ax,y,label,c in zip(axes,[delta3,d4,ds],['Q3: Bounded - baseline\n700 paired cases','Q4: Combo+ - Combo\n350 holdout cases','Q4: Combo+ - Combo\n135 stress cases'],['#267f85','#315f9a','#b15b34']):
 x=np.sort(y);ecdf=np.arange(1,len(x)+1)/len(x)
 ax.step(x,ecdf,where='post',color=c,lw=1.6);ax.axvline(0,c='gray',ls=':',lw=1);ax.set_title(label,fontsize=10);ax.set_xlabel('Time difference (s/source)');ax.grid(alpha=.15);ax.set_ylim(0,1.02)
axes[0].set_ylabel('Cumulative fraction');fig.tight_layout();fig.savefig(F/'paired_changes.pdf');plt.close(fig)
checks={'q3':summary,'q3_recomputed_ci95_pct':ci3.tolist(),'q3_saved_ci95_pct':read('q3_decision.json')['ci95_pct'],'q3_wins':int((delta3<0).sum()),'q4':qs,'q4_stress':ss,'data_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(D.iterdir()) if f.is_file() and f.name not in {'reaggregation_checks.json','reproduction_smoke.json'}}}
(ROOT/'data/reaggregation_checks.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False))
print(json.dumps({k:v for k,v in checks.items() if k!='data_sha256'},ensure_ascii=False,indent=2))
