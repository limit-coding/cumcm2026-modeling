"""Analysis-only; kept outside the frozen policy tree until runs finish."""
from pathlib import Path
import sys,json,math,csv,hashlib
ROOT=Path.cwd();HERE=ROOT/'output/风险约束探针实验'
sys.path.insert(0,str(HERE));import bootstrap_risk
import importlib.util
spec=importlib.util.spec_from_file_location('risk_experiment',HERE/'experiment.py')
experiment=importlib.util.module_from_spec(spec);spec.loader.exec_module(experiment)
from analyze_stability import summarize,pair_stats,write_csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import shapiro

def load(stage):
    rows=[json.loads(s) for s in (HERE/f'results/{stage}.jsonl').read_text(encoding='utf-8').splitlines()]
    design=json.loads((HERE/f'results/{stage}_design.json').read_text())
    want={(j[3],j[7]) for j in design['jobs']};got={(r['seed'],r['variant']) for r in rows}
    assert len(want)==len(design['jobs'])==len(rows)==len(got) and want==got
    assert design['hashes']==experiment.hashes()
    return rows,design

def main():
    out=HERE/'results';figs=HERE/'figures';figs.mkdir(exist_ok=True)
    dev,dd=load('dev');sel=json.loads((out/'selected.json').read_text());chosen=sel['selected']
    scores=[experiment.metrics(dev,'q4_combo',v) for v in dd['variants'] if v!='q4_combo']
    scores.sort(key=lambda s:s['mean'])
    write_csv(out/'development.csv',[{k:v for k,v in s.items() if k!='per_count_gain'} for s in scores])
    lines=['# 风险约束探针实验结果','',f'开发选择 `{chosen}`；开发门槛通过={sel["development_pass"]}。',
       '本轮增加12项组合，另重跑当前默认q4_combo与上一轮未发布的s4_probe_share。以下改善均是本轮同场比较，非跨轮均值相减。','',
       '## 全部开发结果（每源数20场）','','|策略|平均改善|P95增幅|CVaR95增幅|最坏单场退化|开发门槛|','|---|---:|---:|---:|---:|---|']
    for s in scores:lines.append(f"|{s['variant']}|{100*s['gain']:.3f}%|{100*s['p95_regression']:.3f}%|{100*s['cvar_regression']:.3f}%|{100*s['worst_relative_regression']:.2f}%|{s['development_gate']}|")
    fig,ax=plt.subplots(figsize=(10,6),layout='constrained')
    ax.barh([s['variant'] for s in reversed(scores)],[100*s['gain'] for s in reversed(scores)],color=['#167b70' if s['development_gate'] else '#8e999a' for s in reversed(scores)])
    ax.axvline(0,color='black',lw=.7);ax.set(xlabel='Paired mean time saved (%)',title='Development: 20 scenes per source count; green = gate passed')
    fig.savefig(figs/'development.png',dpi=170);plt.close(fig)
    lines+=['','![开发比较](figures/development.png)','']
    if not all((out/f'{stage}.jsonl').exists() for stage in ('test','stress','cpu','regression')):
        lines+=['确认、压力、串行CPU与旧反例审查尚未全部完成；不升级默认模型。']
        (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');return
    test,td=load('test');stress,sd=load('stress');cpu,cd=load('cpu');reg,rd=load('regression')
    assert cd['workers']==1
    for v in td['variants']:
        assert all(sum(r['variant']==v and r['n']==n for r in test)==100 for n in range(10,17))
    for a,b in [('dev','test'),('test','stress'),('test','cpu')]:
        x,_=load(a);y,_=load(b);assert not {r['seed'] for r in x}&{r['seed'] for r in y}
    m=experiment.metrics(test,'q4_combo',chosen);ps=pair_stats(test,'q4_combo',chosen)
    sm=experiment.metrics(stress,'q4_combo',chosen);times=[r['program_time_s'] for r in cpu if r['variant']==chosen]
    gates=dict(correct=all(r['valid'] for r in test+stress+cpu+reg),mean_gain=m['gain']>=.005,
        confidence=ps[0]['ci_low']>0,p95=m['p95_regression']<=.005,cvar=m['cvar_regression']<=.005,
        each_count=min(m['per_count_gain'].values())>=-.01,worst=m['worst_relative_regression']<=.5,
        stress_mean=sm['gain']>=-.01,stress_p95=sm['p95_regression']<=.02,
        cpu_mean=np.mean(times)<=2,cpu_p95=np.quantile(times,.95)<=5)
    gates={k:bool(v) for k,v in gates.items()};confirmation_pass=all(gates.values())
    regbase={r['seed']:r for r in reg if r['variant']=='q4_combo'}
    regression_worst=max(r['virtual_time_s']/regbase[r['seed']]['virtual_time_s']-1 for r in reg if r['variant']==chosen)
    # Separate post-analysis engineering review: never rewrite the planned gates.
    release_hold=regression_worst>.5
    adopt=confirmation_pass and not release_hold
    summary=summarize(test);write_csv(out/'by_count.csv',summary);write_csv(out/'paired.csv',ps)
    write_csv(out/'regression.csv',[{k:r[k] for k in ['seed','variant','valid','virtual_time_s','move_m','scan_count','measure_count','action_trace_sha256']} for r in reg])
    a={r['seed']:r for r in test if r['variant']=='q4_combo'};b={r['seed']:r for r in test if r['variant']==chosen}
    d=np.array([b[k]['virtual_time_s']-a[k]['virtual_time_s'] for k in sorted(a)])
    normal=shapiro(d) if np.ptp(d)>0 else None
    diagnostics=dict(missing=0,duplicate=0,paired_scenes=len(a),difference_mean_s=float(d.mean()),difference_sd_s=float(d.std(ddof=1)),
        normality_W=float(normal.statistic) if normal else None,normality_p=float(normal.pvalue) if normal else None,
        note='Normality diagnostic only; planned inference remains stratified paired bootstrap, no test shopping')
    decision=dict(candidate=chosen,adopt=adopt,recommended=chosen if adopt else 'q4_combo',confirmation_pass=confirmation_pass,
                  release_review=dict(hold=release_hold,old_case_worst_regression=regression_worst,
                    reason='Known >50% regression persists; this is a separate engineering release hold, not a prespecified new-sample gate'),gates=gates,confirmation=m,paired=ps,stress=sm,
                  cpu_mean_s=float(np.mean(times)),cpu_p95_s=float(np.quantile(times,.95)),diagnostics=diagnostics)
    (out/'decision.json').write_text(json.dumps(decision,indent=2),encoding='utf-8')
    lines+=['## 全新确认：每数量100场','',f"候选平均改善 {100*m['gain']:.3f}%，95%分层配对区间 [{ps[0]['ci_low']:.3f}%, {ps[0]['ci_high']:.3f}%]；胜率 {100*m['win_rate']:.1f}%。",
      f"P95变化 {100*m['p95_regression']:+.3f}%，CVaR95变化 {100*m['cvar_regression']:+.3f}%；最坏单场退化 {100*m['worst_relative_regression']:.2f}%。",
      f"压力集平均改善 {100*sm['gain']:.3f}%；串行CPU均值 {np.mean(times):.3f}s，P95 {np.quantile(times,.95):.3f}s。",'',
      '|门槛|通过|','|---|---|',*[f'|{k}|{v}|' for k,v in gates.items()],'',
      '|源数|基线均值/秒|候选均值/秒|候选标准差|候选P95|平均改善|','|---:|---:|---:|---:|---:|---:|']
    lookup={(r['variant'],r['n']):r for r in summary}
    for n in range(10,17):
        x=lookup['q4_combo',n];y=lookup[chosen,n]
        lines.append(f"|{n}|{x['mean_total_s']:.2f}|{y['mean_total_s']:.2f}|{y['sd_total_s']:.2f}|{y['p95_s']:.2f}|{100*m['per_count_gain'][n]:.3f}%|")
    lines+=['','## 旧反例单独复跑','','|种子|策略|时间/秒|批扫次数|正确|','|---:|---|---:|---:|---|']
    for r in sorted(reg,key=lambda r:(r['seed'],r['variant'])):lines.append(f"|{r['seed']}|{r['variant']}|{r['virtual_time_s']:.2f}|{r['scan_count']}|{r['valid']}|")
    fig,axes=plt.subplots(1,3,figsize=(15,4.5),layout='constrained')
    for v in td['variants']:
        for ax,key,title in zip(axes[:2],['mean_total_s','p95_s'],['Mean task time','P95 task time']):
            ax.plot(range(10,17),[lookup[v,n][key] for n in range(10,17)],'o-',label=v);ax.set(title=title,xlabel='Source count',ylabel='Seconds');ax.grid(alpha=.2)
    axes[0].legend(fontsize=7)
    groups=[[100*(1-b[k]['virtual_time_s']/a[k]['virtual_time_s']) for k in a if a[k]['n']==n] for n in range(10,17)]
    axes[2].boxplot(groups,tick_labels=range(10,17));axes[2].axhline(0,ls='--',color='gray');axes[2].set(title='Paired gain: all outliers shown',xlabel='Source count',ylabel='Time saved (%)')
    fig.savefig(figs/'confirmation.png',dpi=170);plt.close(fig)
    lines+=['','![确认结果](figures/confirmation.png)','',
      f"预设新样本门槛全部通过={confirmation_pass}；最终升级={adopt}。",'',
      f"发布复核发现旧反例最大退化 {100*regression_worst:.2f}%，超过本研究一直关注的50%严重退化水平。旧反例在运行前计划中只要求单列回归，未明确列为该轮采纳硬门槛，因此这里是额外工程发布暂缓，不把它冒充事前检验，也不改写已通过的确认统计。保持q4_combo，penalty_base作为有平均收益证据但尚未解决旧长尾的候选保留。",'',
      '无缺失或重复场景；场景哈希逐对一致。正态性只作诊断，不据其更换预定的bootstrap方法。源数分层区间采用Bonferroni调整；开发排行不作确认显著性证据。全部数据来自既有合成评价器，100场零失败不证明真实失败率为零。连续方向证书与样本成功率分别成立。',
      '文献、适用条件与实现映射见[RESEARCH.md](RESEARCH.md)，运行前门槛见[PLAN.md](PLAN.md)。本轮只对第四问开展新实验，第三问仍沿用guarded_all；并未据此声称两问全局最优。']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({k:decision[k] for k in ['candidate','adopt','gates','cpu_mean_s']},indent=2))

if __name__=='__main__':main()
