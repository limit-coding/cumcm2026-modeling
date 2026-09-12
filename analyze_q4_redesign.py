"""Two prespecified adoption lanes: heuristic gain and exact fee dominance."""
from pathlib import Path
import sys,json,hashlib,importlib.util,argparse,itertools
import numpy as np
import analyze_q4_transfer as support
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/第四问结构优化实验';OUT=HERE/'results'
sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('redesign_experiment',HERE/'experiment.py')
ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
BASE='base'
support.HERE=HERE;support.OUT=OUT;support.ex=ex;support.BASE=BASE
load=support.load;paired=support.paired;summarize=support.summarize;write_csv=support.write_csv

def select():
    assert not (OUT/'selected.json').exists(),'Selection is already frozen'
    rows,_=load('dev');reg,_=load('regression');load('smoke');metrics={}
    for v in ex.VARIANTS:
        _,a,b,_=paired(rows,v);_,ra,rb,_=paired(reg,v)
        metrics[v]=dict(mean_s=float(b.mean()),gain_pct=float(100*(1-b.mean()/a.mean())),
            worst_regression_pct=float(100*np.max(b/a-1)),historical_worst_pct=float(100*np.max(rb/ra-1)),
            valid=all(r['valid'] for r in rows+reg if r['variant']==v),
            mechanisms={k:sum(r['mechanisms'][k] for r in rows if r['variant']==v) for k in rows[0]['mechanisms']})
    candidates=[v for v in ex.VARIANTS if v not in ('base','exact') and metrics[v]['valid']]
    eligible=[v for v in candidates if metrics[v]['worst_regression_pct']<=30 and metrics[v]['historical_worst_pct']<=10]
    chosen=min(eligible or candidates,key=lambda v:(metrics[v]['mean_s'],v)) if candidates else 'base'
    result=dict(selected=chosen,exact_fallback='exact',release_hold=not bool(eligible),eligible=eligible,metrics=metrics,
        hashes=ex.hashes(),test_seen=False,dev_sha256=hashlib.sha256((OUT/'dev.jsonl').read_bytes()).hexdigest(),regression_sha256=hashlib.sha256((OUT/'regression.jsonl').read_bytes()).hexdigest())
    (OUT/'selected.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    write_csv(OUT/'development_summary.csv',summarize(rows))
    print(json.dumps({k:result[k] for k in ('selected','release_hold','eligible','metrics')},indent=2))

def interval(a,b,counts,seed=9130141):
    rng=np.random.default_rng(seed)
    ix=np.concatenate([rng.choice(np.flatnonzero(counts==n),size=(6000,sum(counts==n)),replace=True) for n in sorted(set(counts))],axis=1)
    return list(map(float,np.quantile(100*(1-b[ix].mean(axis=1)/a[ix].mean(axis=1)),[.025,.975])))

def analyze():
    sel=json.loads((OUT/'selected.json').read_text(encoding='utf-8'));assert sel['hashes']==ex.hashes()
    stages={s:load(s)[0] for s in ('smoke','dev','regression','test','stress','cpu')}
    assert load('cpu')[1]['workers']==1
    for s,t in itertools.combinations(('smoke','dev','test','stress','cpu'),2):assert not {r['seed'] for r in stages[s]}&{r['seed'] for r in stages[t]}
    identity=json.loads((OUT/'identity.json').read_text(encoding='utf-8'))['valid']
    trace=json.loads((OUT/'dominance_audit.json').read_text(encoding='utf-8'))
    rows=stages['test'];stats=summarize(rows);lookup={(r['variant'],r['n']):r for r in stats};results={};counts_table=[]
    for v in dict.fromkeys(('exact',sel['selected'])):
        seeds,a,b,counts=paired(rows,v);assert len(a)==700 and all(sum(counts==n)==100 for n in range(10,17))
        ci=interval(a,b,counts);gain=float(100*(1-b.mean()/a.mean()));worst=int(np.argmax(b/a-1))
        cpu=[r['program_time_s'] for r in stages['cpu'] if r['variant']==v]
        _,sa,sb,sn=paired(stages['stress'],v)
        gates=dict(all_correct=all(r['valid'] for rr in stages.values() for r in rr),baseline_identity=identity,
            ci_positive=ci[0]>0,cpu_mean_at_most_2s=np.mean(cpu)<=2.,cpu_p95_at_most_5s=np.quantile(cpu,.95)<=5.)
        if v=='exact':
            all_never_worse=True;all_same_motion=True
            for rr in stages.values():
                _,aa,bb,nn=paired(rr,v);all_never_worse &= bool(np.all((bb-aa)*nn<=1e-7))
                base={r['seed']:r for r in rr if r['variant']=='base'}
                all_same_motion &= all(abs(r['move_m']-base[r['seed']]['move_m'])<=1e-6 for r in rr if r['variant']==v)
            gates.update(all_scenes_never_worse=all_never_worse,all_motion_identical=all_same_motion,
                each_count_never_worse=all(b[counts==n].mean()<=a[counts==n].mean()+1e-7 for n in range(10,17)),
                complete_public_trace_dominance=trace['valid'] and trace['cases']==700 and trace['additional_runs']==1400)
        else:
            gates.update(eligible_development=not sel['release_hold'],gain_at_least_half_percent=gain>=.5,
                no_count_over_one_percent_worse=all(b[counts==n].mean()<=1.01*a[counts==n].mean() for n in range(10,17)),
                wins_at_least_55pct=np.mean(b<a-1e-7)>=.55,worst_at_most_30pct=max(b/a-1)<=.30,
                p95_not_worse=lookup[v,'macro']['p95_s']<=lookup[BASE,'macro']['p95_s'],
                cvar95_not_worse=lookup[v,'macro']['cvar95_s']<=lookup[BASE,'macro']['cvar95_s'],
                historical_at_most_10pct=sel['metrics'][v]['historical_worst_pct']<=10,
                stress_count_no_over_one_percent_worse=all(sb[sn==n].mean()<=1.01*sa[sn==n].mean() for n in range(10,17)))
        gates={k:bool(value) for k,value in gates.items()}
        results[v]=dict(passed=all(gates.values()),gates=gates,gain_pct=gain,ci95_pct=ci,wins=int(sum(b<a-1e-7)),
            ties=int(sum(np.abs((b-a)*counts)<=1e-7)),worst_seed=int(seeds[worst]),worst_regression_pct=float(100*(b[worst]/a[worst]-1)),
            cpu_mean_s=float(np.mean(cpu)),cpu_p95_s=float(np.quantile(cpu,.95)))
        for n in range(10,17):
            x=a[counts==n];y=b[counts==n];ic=interval(x,y,counts[counts==n])
            counts_table.append(dict(variant=v,n=n,baseline_s=float(x.mean()),candidate_s=float(y.mean()),gain_pct=float(100*(1-y.mean()/x.mean())),ci_low=ic[0],ci_high=ic[1],wins=int(sum(y<x-1e-7))))
    selected=sel['selected'];recommended=selected if results[selected]['passed'] else 'exact' if results['exact']['passed'] else 'base'
    decision=dict(selected=selected,recommended=recommended,adopt=recommended!='base',lanes=results,hashes=ex.hashes(),stage_runs={s:len(rr) for s,rr in stages.items()})
    (OUT/'decision.json').write_text(json.dumps(decision,indent=2),encoding='utf-8')
    write_csv(OUT/'confirmation_by_count.csv',stats);write_csv(OUT/'paired_by_count.csv',counts_table)
    write_csv(OUT/'stress_by_count.csv',summarize(stages['stress']))
    write_csv(OUT/'confirmation_cases.csv',[{k:r[k] for k in ('variant','n','seed','layout','error','profile','virtual_time_s','move_m','measure_count','switch_count','failed_clears','valid','action_trace_sha256')} for r in rows])
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    figs=HERE/'figures';figs.mkdir(exist_ok=True)
    fig,axes=plt.subplots(2,2,figsize=(13,8),layout='constrained');names=['base','exact',selected]
    for v in dict.fromkeys(names):
        axes[0,0].plot(range(10,17),[lookup[v,n]['mean_s'] for n in range(10,17)],'o-',label=v)
    axes[0,0].set(title='Independent confirmation: 100 scenes per source count',xlabel='Source count',ylabel='Mean seconds / source');axes[0,0].legend()
    for v in dict.fromkeys(names[1:]):
        values=[r for r in counts_table if r['variant']==v]
        axes[0,1].plot([r['n'] for r in values],[r['gain_pct'] for r in values],'o-',label=v)
    axes[0,1].axhline(0,c='black',ls='--');axes[0,1].set(title='Paired mean gain (negative means slower)',xlabel='Source count',ylabel='Time saved (%)');axes[0,1].legend()
    dev=sel['metrics'];order=sorted(dev,key=lambda v:dev[v]['gain_pct'])
    axes[1,0].barh(order,[dev[v]['gain_pct'] for v in order]);axes[1,0].axvline(0,c='black');axes[1,0].set(title='Development screening: all 13 candidates',xlabel='Time saved vs base (%)')
    _,a,b,n=paired(rows,'exact');axes[1,1].boxplot([(a[n==i]-b[n==i])*i for i in range(10,17)],tick_labels=range(10,17),showfliers=True)
    axes[1,1].axhline(0,c='black',ls='--');axes[1,1].set(title='Exact fee removal: absolute task savings',xlabel='Source count',ylabel='Seconds saved per entire task')
    fig.savefig(figs/'comparison.png',dpi=160);plt.close(fig)
    lines=['# 第四问重新对比 01/41：结构改进结果','',f'启发式候选 `{selected}`；最终推荐 `{recommended}`；采纳={decision["adopt"]}。',
        '', '本轮先比较 01 的几何证据/完成策略与 41 的真实费用意识，再重新设计第四问模块，没有将第三问全向探测器直接运行在第四问。具体方法与提前门槛见 PLAN.md。',
        '',f'预设阶段共 {sum(decision["stage_runs"].values())} 次；另有7次基线身份核验和1400次完整配对动作审计。全部来源是现有本地合成引擎，非官方跑分。',
        '', '|配置|确认平均秒/源|平均节省|95%区间|胜/平/负（700场）|最坏退化|','|---|---:|---:|---|---|---:|']
    for v,z in results.items():
        lines.append(f'|{v}|{lookup[v,"macro"]["mean_s"]:.6f}|{z["gain_pct"]:+.6f}%|[{z["ci95_pct"][0]:.6f}%, {z["ci95_pct"][1]:.6f}%]|{z["wins"]}/{z["ties"]}/{700-z["wins"]-z["ties"]}|{z["worst_regression_pct"]:.6f}%|')
    lines += [f'',f'原本地均值：{lookup[BASE,"macro"]["mean_s"]:.6f}秒/源。两个预先分支的角色不同：启发式要证明足够收益；exact要证明删除冗余后逐场不变慢，不能用小样本平均替代动作审计。',
        '', '## 按源数配对','','|源数|配置|原本地秒/源|候选秒/源|节省|胜场/100|','|---:|---|---:|---:|---:|---:|']
    for r in sorted(counts_table,key=lambda r:(r['n'],r['variant'])):lines.append(f'|{r["n"]}|{r["variant"]}|{r["baseline_s"]:.6f}|{r["candidate_s"]:.6f}|{r["gain_pct"]:+.5f}%|{r["wins"]}|')
    lines+=['','每种源数的总任务均值为该行秒/源乘源数。逐组区间为描述性分析，不据此事后挑选场景策略。','', '## 开发消融和机制触发','','|方案|开发节省|历史最坏退化|省无源扫描|共享重排|负圆更新|就近完成|补扫|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for v in sorted(dev,key=lambda v:dev[v]['mean_s']):
        z=dev[v];m=z['mechanisms'];lines.append(f'|{v}|{z["gain_pct"]:+.5f}%|{z["historical_worst_pct"]:+.5f}%|{m["skipped_absent"]}|{m["reordered_batches"]}|{m["optical_memory_updates"]}|{m["ready_completions"]}|{m["extra_scans"]}|')
    lines+=['','## 历史与压力','','|历史种子|本地总秒|exact总秒|启发式总秒|','|---:|---:|---:|---:|']
    for seed in sorted({r['seed'] for r in stages['regression']}):
        rr={r['variant']:r for r in stages['regression'] if r['seed']==seed}
        lines.append(f'|{seed}|{rr[BASE]["virtual_time_s"]:.3f}|{rr["exact"]["virtual_time_s"]:.3f}|{rr[selected]["virtual_time_s"]:.3f}|')
    for v,z in results.items():
        lines+=['',f'### {v} 的门槛','','|门槛|通过|','|---|---|']+[f'|{k}|{value}|' for k,value in z['gates'].items()]
        lines.append(f'\n串行程序耗时均值{z["cpu_mean_s"]:.3f}s、P95 {z["cpu_p95_s"]:.3f}s。')
    lines+=['','## 可视化与证据','','![结构优化比较](figures/comparison.png)',
        '', '原始逐场结果在 results/*.jsonl，分源数与成本 CSV 在同目录。记录所有失败收益、零触发模块和历史反例；未根据确认集重新选择第二个启发式。研究代码及证据保留不等于将全部功能开启到默认版。']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({k:decision[k] for k in ('selected','recommended','adopt','lanes','stage_runs')},indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['select','analyze']);args=ap.parse_args()
    (select if args.action=='select' else analyze)()
