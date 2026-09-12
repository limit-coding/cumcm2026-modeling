"""Prespecified Q4 selection, paired analysis and static scientific figures."""
from pathlib import Path
import sys,json,hashlib,importlib.util,argparse,itertools,csv,math
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/第四问有界迁移实验';OUT=HERE/'results'
sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('q4transfer_experiment',HERE/'experiment.py')
ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
import numpy as np
BASE=ex.BASELINE

def write_csv(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def load(stage):
    rows=[json.loads(s) for s in (OUT/f'{stage}.jsonl').read_text(encoding='utf-8').splitlines()]
    design=json.loads((OUT/f'{stage}_design.json').read_text(encoding='utf-8'))
    assert design['hashes']==ex.hashes()
    expected={(j[3],j[7]):j for j in design['jobs']}
    assert len(rows)==len(expected)==len({(r['seed'],r['variant']) for r in rows})
    assert {(r['seed'],r['variant']) for r in rows}==set(expected)
    base={r['seed']:r for r in rows if r['variant']==BASE}
    for r in rows:
        assert tuple(r[k] for k in ('mode','stage','n','seed','layout','error','profile','variant'))==tuple(expected[r['seed'],r['variant']][:8])
        assert r['valid']==ex.old.valid(r)
        assert r['scenario_sha256']==base[r['seed']]['scenario_sha256']
    return rows,design

def paired(rows,v):
    a={r['seed']:r for r in rows if r['variant']==BASE};b={r['seed']:r for r in rows if r['variant']==v}
    assert set(a)==set(b);seeds=sorted(a)
    return seeds,np.array([a[s]['virtual_time_s']/a[s]['n'] for s in seeds]),np.array([b[s]['virtual_time_s']/b[s]['n'] for s in seeds]),np.array([a[s]['n'] for s in seeds])

def select():
    assert not (OUT/'selected.json').exists(),'Selection already locked'
    rows,_=load('dev');reg,_=load('regression');load('smoke');metrics={}
    for v in ex.VARIANTS:
        _,a,b,_=paired(rows,v);_,ra,rb,_=paired(reg,v)
        metrics[v]=dict(mean_s=float(b.mean()),gain_pct=float(100*(1-b.mean()/a.mean())),
            worst_regression_pct=float(100*np.max(b/a-1)),historical_worst_pct=float(100*np.max(rb/ra-1)),
            valid=all(r['valid'] for r in rows+reg if r['variant']==v))
    choices=[v for v in ex.VARIANTS if v!=BASE and metrics[v]['valid']]
    eligible=[v for v in choices if metrics[v]['worst_regression_pct']<=30 and metrics[v]['historical_worst_pct']<=10]
    chosen=min(eligible or choices,key=lambda v:(metrics[v]['mean_s'],v)) if choices else BASE
    result=dict(selected=chosen,release_hold=not bool(eligible),eligible=eligible,metrics=metrics,hashes=ex.hashes(),test_seen=False,
        dev_sha256=hashlib.sha256((OUT/'dev.jsonl').read_bytes()).hexdigest(),regression_sha256=hashlib.sha256((OUT/'regression.jsonl').read_bytes()).hexdigest())
    (OUT/'selected.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    contrasts=[]
    for length in range(1,4):
        for factors in itertools.combinations(range(3),length):
            effect=sum(np.prod([1 if v[2*k+1]=='1' else -1 for k in factors])*m['mean_s'] for v,m in metrics.items())/4
            contrasts.append(dict(term=''.join('DJI'[i] for i in factors),effect_seconds_per_source=float(effect)))
    write_csv(OUT/'factorial_contrasts.csv',contrasts)
    print(json.dumps(result,indent=2)[:7000])

def summarize(rows):
    output=[]
    for v in sorted({r['variant'] for r in rows}):
        for n in ['macro']+list(range(10,17)):
            rr=[r for r in rows if r['variant']==v and (n=='macro' or r['n']==n)]
            x=np.array([r['virtual_time_s']/r['n'] for r in rr])
            if not rr:continue
            out=dict(variant=v,n=n,cases=len(rr),mean_s=float(x.mean()),sd_s=float(x.std(ddof=1)),
                p95_s=float(np.quantile(x,.95)),cvar95_s=float(np.mean(sorted(x,reverse=True)[:math.ceil(len(x)*.05)])))
            for k in ('virtual_time_s','move_m','measure_count','switch_count','failed_clears','directional_silences','program_time_s'):
                out['mean_'+k]=float(np.mean([r[k] for r in rr]))
            output.append(out)
    return output

def analyze():
    sel=json.loads((OUT/'selected.json').read_text(encoding='utf-8'));v=sel['selected'];assert sel['hashes']==ex.hashes()
    stages={s:load(s)[0] for s in ['smoke','dev','regression','test','stress','cpu']}
    assert load('cpu')[1]['workers']==1
    for s,t in itertools.combinations(['smoke','dev','test','stress','cpu'],2):
        assert not {r['seed'] for r in stages[s]}&{r['seed'] for r in stages[t]}
    rows=stages['test'];seeds,a,b,counts=paired(rows,v)
    assert len(a)==700 and all(sum(counts==n)==100 for n in range(10,17))
    rng=np.random.default_rng(912041120)
    indices=np.concatenate([rng.choice(np.flatnonzero(counts==n),size=(6000,100),replace=True) for n in range(10,17)],axis=1)
    ci=np.quantile(100*(1-b[indices].mean(axis=1)/a[indices].mean(axis=1)),[.025,.975]);gain=float(100*(1-b.mean()/a.mean()))
    summaries=summarize(rows);table={(r['variant'],r['n']):r for r in summaries}
    cpu=[r['program_time_s'] for r in stages['cpu'] if r['variant']==v]
    _,sa,sb,sn=paired(stages['stress'],v);worst=int(np.argmax(b/a-1))
    gates=dict(all_correct=all(r['valid'] for rr in stages.values() for r in rr),eligible_development=not sel['release_hold'],
        gain_at_least_half_percent=gain>=.5,ci_positive=ci[0]>0,
        no_count_over_one_percent_worse=all(b[counts==n].mean()<=1.01*a[counts==n].mean() for n in range(10,17)),
        wins_at_least_55pct=np.mean(b<a-1e-7)>=.55,worst_at_most_30pct=max(b/a-1)<=.30,
        p95_not_worse=table[v,'macro']['p95_s']<=table[BASE,'macro']['p95_s'],
        cvar95_not_worse=table[v,'macro']['cvar95_s']<=table[BASE,'macro']['cvar95_s'],
        historical_at_most_10pct=sel['metrics'][v]['historical_worst_pct']<=10,
        stress_count_no_over_one_percent_worse=all(sb[sn==n].mean()<=1.01*sa[sn==n].mean() for n in range(10,17)),
        cpu_mean_at_most_2s=np.mean(cpu)<=2.,cpu_p95_at_most_5s=np.quantile(cpu,.95)<=5.,
        baseline_identity=json.loads((OUT/'identity.json').read_text(encoding='utf-8'))['valid'])
    gates={k:bool(x) for k,x in gates.items()};adopt=all(gates.values())
    result=dict(selected=v,recommended=v if adopt else 'q4_combo',adopt=adopt,gates=gates,gain_pct=gain,ci95_pct=list(map(float,ci)),
        wins=int(np.sum(b<a-1e-7)),cases=len(a),worst_seed=int(seeds[worst]),worst_regression_pct=float(100*(b[worst]/a[worst]-1)),
        cpu_mean_s=float(np.mean(cpu)),cpu_p95_s=float(np.quantile(cpu,.95)),stage_runs={s:len(rr) for s,rr in stages.items()},hashes=ex.hashes())
    (OUT/'decision.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    write_csv(OUT/'confirmation_by_count.csv',summaries);write_csv(OUT/'stress_by_count.csv',summarize(stages['stress']))
    write_csv(OUT/'confirmation_cases.csv',[{k:r[k] for k in ('variant','n','seed','layout','error','profile','directed_count','virtual_time_s','move_m','measure_count','switch_count','failed_clears','directional_silences','valid','scenario_sha256','action_trace_sha256')} for r in rows])
    counts_table=[]
    for n in range(10,17):
        x=a[counts==n];y=b[counts==n];idx=rng.integers(0,100,size=(6000,100));interval=np.quantile(100*(1-y[idx].mean(axis=1)/x[idx].mean(axis=1)),[.025,.975])
        counts_table.append(dict(n=n,baseline_s=float(x.mean()),candidate_s=float(y.mean()),gain_pct=float(100*(1-y.mean()/x.mean())),
            ci_low=float(interval[0]),ci_high=float(interval[1]),wins=int(sum(y<x-1e-7))))
    write_csv(OUT/'paired_by_count.csv',counts_table)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    figs=HERE/'figures';figs.mkdir(exist_ok=True)
    fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    for strategy,label in [(BASE,'Local Q4 combo'),(v,'Bounded transfer '+v)]:
        axes[0,0].plot(range(10,17),[table[strategy,n]['mean_s'] for n in range(10,17)],'o-',label=label)
    axes[0,0].set(title='100 paired scenes per source count',xlabel='Source count',ylabel='Mean seconds per source');axes[0,0].legend(fontsize=8)
    axes[0,1].boxplot([100*(1-b[counts==n]/a[counts==n]) for n in range(10,17)],tick_labels=range(10,17),showfliers=True)
    axes[0,1].axhline(0,color='black',ls='--');axes[0,1].set(title='All paired gains, including adverse scenes',xlabel='Source count',ylabel='Time saved (%)')
    names=[BASE,v];xx=np.arange(2);width=.35
    axes[1,0].bar(xx-width/2,[table[s,'macro']['p95_s'] for s in names],width,label='P95')
    axes[1,0].bar(xx+width/2,[table[s,'macro']['cvar95_s'] for s in names],width,label='Worst 5% mean')
    axes[1,0].set(xticks=xx,xticklabels=names,title='Tail costs',ylabel='Seconds per source');axes[1,0].legend()
    dev=sel['metrics'];names=list(dev)
    axes[1,1].barh(names,[dev[s]['gain_pct'] for s in names],color=['#137c73' if s==v else '#859db6' for s in names])
    axes[1,1].axvline(0,color='black');axes[1,1].set(title='Development combinations (not confirmation)',xlabel='Mean time saved vs local (%)')
    fig.savefig(figs/'comparison.png',dpi=170);plt.close(fig)
    lines=['# 第四问迁移：同场验证与取舍','',f'锁定候选 `{v}`；最终采纳：{adopt}；推荐版本：`{result["recommended"]}`。',
        '',f'确认集七种源数各 100 场，共 700 对、1400 次运行。全部预设阶段 {sum(result["stage_runs"].values())} 次；基线身份验证另 7 次。',
        f'等源数平均秒/源改善 {gain:.3f}%，分层配对 bootstrap 95% 区间 [{ci[0]:.3f}%, {ci[1]:.3f}%]；胜 {result["wins"]}/700 场。最坏确认场景退化 {result["worst_regression_pct"]:.3f}%，种子 {seeds[worst]}。',
        '', '## 每种源数：相同场景比较','','|源数|本地秒/源|候选秒/源|平均节省|95%区间（未作多重校正）|胜场/100|','|---:|---:|---:|---:|---|---:|']
    for z in counts_table:lines.append(f'|{z["n"]}|{z["baseline_s"]:.3f}|{z["candidate_s"]:.3f}|{z["gain_pct"]:+.3f}%|[{z["ci_low"]:.3f}%, {z["ci_high"]:.3f}%]|{z["wins"]}|')
    lines+=['','每个源数的总任务均值等于上表秒/源乘以源数；完整总时间、标准差、成本分解在 CSV。七个子组区间为描述性辅助，主检验是预先指定的总体分层配对区间。',
        '', '## 时间与尾部','','|方案|均值秒/源|P95|最慢5%均值|平均移动米|测量次数|失败清除|定向静默|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for strategy in (BASE,v):
        m=table[strategy,'macro'];lines.append(f'|{strategy}|{m["mean_s"]:.3f}|{m["p95_s"]:.3f}|{m["cvar95_s"]:.3f}|{m["mean_move_m"]:.2f}|{m["mean_measure_count"]:.2f}|{m["mean_failed_clears"]:.2f}|{m["mean_directional_silences"]:.2f}|')
    lines+=['','## 八组合开发消融','','|配置|平均节省|最坏退化|历史最坏退化|正确|','|---|---:|---:|---:|---|']
    for strategy,m in sorted(dev.items(),key=lambda z:z[1]['mean_s']):lines.append(f'|{strategy}|{m["gain_pct"]:+.3f}%|{m["worst_regression_pct"]:.3f}%|{m["historical_worst_pct"]:.3f}%|{m["valid"]}|')
    lines+=['','D=动态双探针，J=方向可见性代理与成本共享，I=有界信息点。候选在确认集开始前选定；不根据确认结果换第二名。完整方案、门槛和适用边界见 PLAN.md。',
        '', '## 历史反例','','|种子|本地总秒|候选总秒|候选退化|','|---:|---:|---:|---:|']
    for seed in sorted({r['seed'] for r in stages['regression']}):
        rr={r['variant']:r['virtual_time_s'] for r in stages['regression'] if r['seed']==seed}
        lines.append(f'|{seed}|{rr[BASE]:.3f}|{rr[v]:.3f}|{100*(rr[v]/rr[BASE]-1):+.3f}%|')
    lines+=['','历史 426013 中当前 q4_combo 本身比更早 q4_original 慢约 218%，本轮相对当前本地的比较不代表解决了旧版本的全部反例。',
        '', '## 压力与发布门槛','','|源数|压力本地秒/源|压力候选秒/源|节省|','|---:|---:|---:|---:|']
    for n in range(10,17):
        x=sa[sn==n].mean();y=sb[sn==n].mean();lines.append(f'|{n}|{x:.3f}|{y:.3f}|{100*(1-y/x):+.3f}%|')
    lines+=['','|门槛|通过|','|---|---|']+[f'|{k}|{passed}|' for k,passed in gates.items()]
    lines+=['',f'候选单进程程序墙钟耗时：均值 {np.mean(cpu):.3f} s，P95 {np.quantile(cpu,.95):.3f} s。与虚拟机器人任务时间严格分开。',
        '', '![迁移结果](figures/comparison.png)',
        '', '保留全部失败收益与离群场景，未删除不利数据。100 组/源数不保证其他分布或每次运行都更快。所有成绩来自现有本地合成引擎，不是官方成绩。']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('selected','adopt','recommended','gain_pct','ci95_pct','wins','worst_seed','worst_regression_pct','gates')},indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['select','analyze']);args=ap.parse_args()
    (select if args.action=='select' else analyze)()
