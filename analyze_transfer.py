"""Frozen-stage checks, development selection, and paired confirmation reporting."""
from pathlib import Path
import sys,json,hashlib,importlib.util,argparse,itertools,math
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/01_41机制迁移实验';OUT=HERE/'results'
sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('transfer_experiment',HERE/'experiment.py')
ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
import numpy as np
from scipy import stats
from analyze_stability import write_csv

def load(stage):
    rows=[json.loads(s) for s in (OUT/f'{stage}.jsonl').read_text(encoding='utf-8').splitlines()]
    design=json.loads((OUT/f'{stage}_design.json').read_text())
    assert design['hashes']==ex.hashes()
    expected={(j[3],j[7]):j for j in design['jobs']}
    assert len(rows)==len(expected)==len({(r['seed'],r['variant']) for r in rows})
    assert {(r['seed'],r['variant']) for r in rows}==set(expected)
    for r in rows:
        assert tuple(r[k] for k in ('mode','stage','n','seed','layout','error','profile','variant'))==tuple(expected[r['seed'],r['variant']][:8])
        assert r['valid']==ex.old.valid(r)
    base={r['seed']:r for r in rows if r['variant']=='h000'}
    assert all(r['scenario_sha256']==base[r['seed']]['scenario_sha256'] for r in rows)
    return rows,design

def paired(rows,v):
    a={r['seed']:r for r in rows if r['variant']=='h000'}
    b={r['seed']:r for r in rows if r['variant']==v}
    assert set(a)==set(b)
    seeds=sorted(a)
    x=np.array([a[s]['virtual_time_s']/a[s]['n'] for s in seeds])
    y=np.array([b[s]['virtual_time_s']/b[s]['n'] for s in seeds])
    return seeds,x,y,np.array([a[s]['n'] for s in seeds])

def summary(rows):
    records=[]
    for v in sorted({r['variant'] for r in rows}):
        _,base,_,_=paired(rows,v)
        for n in ['macro']+list(range(10,17)):
            rr=[r for r in rows if r['variant']==v and (n=='macro' or r['n']==n)]
            if not rr:continue
            x=np.array([r['virtual_time_s']/r['n'] for r in rr])
            records.append(dict(variant=v,n=n,cases=len(rr),valid=sum(r['valid'] for r in rr),
                mean_s=float(x.mean()),sd_s=float(x.std(ddof=1)) if len(x)>1 else 0.,
                p95_s=float(np.quantile(x,.95)),cvar95_s=float(np.mean(sorted(x,reverse=True)[:math.ceil(len(x)*.05)])),
                mean_total_s=float(np.mean([r['virtual_time_s'] for r in rr])),
                mean_move_m=float(np.mean([r['move_m'] for r in rr])),
                mean_measure_count=float(np.mean([r['measure_count'] for r in rr])),
                mean_switch_count=float(np.mean([r['switch_count'] for r in rr])),
                mean_program_s=float(np.mean([r['program_time_s'] for r in rr]))))
    return records

def select():
    assert not (OUT/'selected.json').exists(),'Selection already locked'
    rows,_=load('dev');reg,_=load('regression');load('smoke')
    metrics={}
    for v in ex.VARIANTS:
        _,a,b,_=paired(rows,v);_,ra,rb,_=paired(reg,v)
        valid=all(r['valid'] for r in rows+reg if r['variant']==v)
        metrics[v]=dict(mean_s=float(b.mean()),gain_pct=float(100*(1-b.mean()/a.mean())),
             worst_regression_pct=float(100*np.max(b/a-1)),historical_worst_pct=float(100*np.max(rb/ra-1)),valid=valid)
    choices=[v for v in ex.VARIANTS if v not in ('h000','ref01','ref41') and metrics[v]['valid']]
    eligible=[v for v in choices if metrics[v]['worst_regression_pct']<=30 and metrics[v]['historical_worst_pct']<=10]
    chosen=min(eligible or choices,key=lambda v:(metrics[v]['mean_s'],v))
    result=dict(selected=chosen,release_hold=not bool(eligible),eligible=eligible,metrics=metrics,
                hashes=ex.hashes(),dev_sha256=hashlib.sha256((OUT/'dev.jsonl').read_bytes()).hexdigest(),
                regression_sha256=hashlib.sha256((OUT/'regression.jsonl').read_bytes()).hexdigest(),test_seen=False)
    (OUT/'selected.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    write_csv(OUT/'development_summary.csv',summary(rows))
    # All seven factorial contrasts are descriptive, not post-selection tests.
    means={v:metrics[v]['mean_s'] for v in ex.VARIANTS if v.startswith('h')}
    contrasts=[]
    for size in range(1,4):
        for ix in itertools.combinations(range(3),size):
            effect=sum(np.prod([1 if v[i+1]=='1' else -1 for i in ix])*m for v,m in means.items())/4
            contrasts.append(dict(term=''.join('DJI'[i] for i in ix),effect_seconds_per_source=float(effect)))
    write_csv(OUT/'factorial_contrasts.csv',contrasts)
    print(json.dumps(result,indent=2)[:7000])

def analyze():
    selected=json.loads((OUT/'selected.json').read_text());assert selected['hashes']==ex.hashes()
    stages={s:load(s)[0] for s in ['smoke','dev','regression','test','stress','cpu']}
    assert load('cpu')[1]['workers']==1
    for s,t in itertools.combinations(['smoke','dev','test','stress','cpu'],2):
        assert not {r['seed'] for r in stages[s]}&{r['seed'] for r in stages[t]}
    rows=stages['test'];v=selected['selected'];ss=summary(rows);lookup={(r['variant'],r['n']):r for r in ss}
    for strategy in {r['variant'] for r in rows}:
        assert all(sum(r['variant']==strategy and r['n']==n for r in rows)==100 for n in range(10,17))
    seeds,a,b,counts=paired(rows,v);rng=np.random.default_rng(912014101)
    inds=np.concatenate([rng.choice(np.flatnonzero(counts==n),size=(6000,sum(counts==n)),replace=True) for n in range(10,17)],axis=1)
    intervals=np.quantile(100*(1-b[inds].mean(axis=1)/a[inds].mean(axis=1)),[.025,.975])
    gain=float(100*(1-b.mean()/a.mean()));worst=int(np.argmax(b/a-1))
    cpu=[r['program_time_s'] for r in stages['cpu'] if r['variant']==v]
    reg=selected['metrics'][v]['historical_worst_pct']
    gates=dict(all_correct=all(r['valid'] for rr in stages.values() for r in rr),
        eligible_development=not selected['release_hold'],gain_at_least_half_percent=gain>=.5,ci_positive=intervals[0]>0,
        no_count_over_one_percent_worse=all(lookup[v,n]['mean_s']<=1.01*lookup['h000',n]['mean_s'] for n in range(10,17)),
        wins_at_least_55pct=float(np.mean(b<a-1e-7))>=.55,worst_at_most_30pct=np.max(b/a-1)<=.30,
        p95_not_worse=lookup[v,'macro']['p95_s']<=lookup['h000','macro']['p95_s'],
        cvar95_not_worse=lookup[v,'macro']['cvar95_s']<=lookup['h000','macro']['cvar95_s'],
        historical_at_most_10pct=reg<=10,cpu_mean_at_most_2s=np.mean(cpu)<=2,cpu_p95_at_most_5s=np.quantile(cpu,.95)<=5,
        baseline_identity=json.loads((OUT/'identity.json').read_text(encoding='utf-8'))['valid'])
    gates={k:bool(vv) for k,vv in gates.items()};adopt=all(gates.values())
    result=dict(selected=v,adopt=adopt,recommended=v if adopt else 'h000',gates=gates,gain_pct=gain,
        ci95_pct=list(map(float,intervals)),wins=int(np.sum(b<a-1e-7)),cases=len(a),
        worst_seed=seeds[worst],worst_regression_pct=float(100*(b[worst]/a[worst]-1)),
        worst_baseline_s_per_source=float(a[worst]),worst_candidate_s_per_source=float(b[worst]),
        cpu_mean_s=float(np.mean(cpu)),cpu_p95_s=float(np.quantile(cpu,.95)),
        stage_runs={s:len(rr) for s,rr in stages.items()},hashes=ex.hashes())
    (OUT/'decision.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    write_csv(OUT/'confirmation_by_count.csv',ss)
    write_csv(OUT/'confirmation_cases.csv',[{k:r[k] for k in ['variant','n','seed','layout','error','valid','virtual_time_s','average_time_s','move_m','measure_count','switch_count','action_trace_sha256']} for r in rows])
    delta=b-a
    diagnostics=dict(shapiro_p=float(stats.shapiro(delta).pvalue),min_delta=float(delta.min()),max_delta=float(delta.max()),
        retained_all_outliers=True,primary_inference='prespecified stratified paired bootstrap, not switched after normality test')
    (OUT/'diagnostics.json').write_text(json.dumps(diagnostics,indent=2))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    figs=HERE/'figures';figs.mkdir(exist_ok=True)
    fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    styles={'h000':'Local baseline','ref01':'Policy 01','ref41':'Policy 41',v:f'Transfer {v}'}
    for strategy in styles:
        axes[0,0].plot(range(10,17),[lookup[strategy,n]['mean_s'] for n in range(10,17)],'o-',label=styles[strategy])
    axes[0,0].set(title='100 paired scenes per source count',xlabel='Source count',ylabel='Mean seconds per source');axes[0,0].legend(fontsize=8)
    axes[0,1].boxplot([100*(1-b[counts==n]/a[counts==n]) for n in range(10,17)],tick_labels=range(10,17),showfliers=True)
    axes[0,1].axhline(0,color='black',ls='--',lw=1);axes[0,1].set(title='Transfer gain vs local: all outliers retained',xlabel='Source count',ylabel='Seconds saved (%)')
    names=list(styles);xx=np.arange(len(names));width=.35
    axes[1,0].bar(xx-width/2,[lookup[s,'macro']['p95_s'] for s in names],width,label='P95')
    axes[1,0].bar(xx+width/2,[lookup[s,'macro']['cvar95_s'] for s in names],width,label='Worst 5% mean')
    axes[1,0].set(xticks=xx,xticklabels=names,title='Tail task costs',ylabel='Seconds per source');axes[1,0].legend()
    dev=selected['metrics'];names=list(dev)
    axes[1,1].barh(names,[dev[s]['gain_pct'] for s in names],color=['#1b8072' if s==v else '#859db6' for s in names]);axes[1,1].axvline(0,color='black',lw=1)
    axes[1,1].set(title='Development ablation (not confirmation)',xlabel='Mean time saved vs local (%)')
    fig.savefig(figs/'comparison.png',dpi=170);plt.close(fig)
    lines=['# 01与41机制迁移：结果与取舍','',f'开发固定选中 `{v}`；最终采纳={adopt}。本轮推荐 `{result["recommended"]}`。',
       'ref01=01号，ref41=41号，h000=此前本地guarded_all；bounded=本地调度+动态测点+费用筛选联合测量+30m/1次信息点预算。',
       f'确认集每源数100场，共700个配对场景；四种配置共{len(rows)}次新运行。所有阶段共{sum(result["stage_runs"].values())}次，另有7次基线一致性回放。',
       '',f'相对本地平均秒/源改善{gain:.3f}%，95%配对区间[{intervals[0]:.3f}%,{intervals[1]:.3f}%]；胜{result["wins"]}/700场，最大单场退化{result["worst_regression_pct"]:.2f}%。',
       '', '|源数|本地秒/源|01秒/源|41秒/源|迁移秒/源|迁移节省|','|---:|---:|---:|---:|---:|---:|']
    for n in range(10,17):
        vals=[lookup[s,n]['mean_s'] for s in ('h000','ref01','ref41',v)]
        lines.append(f'|{n}|'+ '|'.join(f'{x:.3f}' for x in vals)+f'|{100*(1-vals[3]/vals[0]):.3f}%|')
    lines+=['','## 同场总体比较','','|方案|均值秒/源|P95秒/源|最慢5%均值|平均移动米|平均测量次数|','|---|---:|---:|---:|---:|---:|']
    for strategy in ('ref01','ref41','h000',v):
        m=lookup[strategy,'macro']
        lines.append(f'|{strategy}|{m["mean_s"]:.3f}|{m["p95_s"]:.3f}|{m["cvar95_s"]:.3f}|{m["mean_move_m"]:.2f}|{m["mean_measure_count"]:.2f}|')
    lines+=['','## 开发候选：哪些思想值得保留','','|配置|平均秒/源|平均节省|最坏退化|历史最坏退化|正确|','|---|---:|---:|---:|---:|---|']
    for strategy,m in sorted(dev.items(),key=lambda kv:kv[1]['mean_s']):
        lines.append(f'|{strategy}|{m["mean_s"]:.3f}|{m["gain_pct"]:.3f}%|{m["worst_regression_pct"]:.2f}%|{m["historical_worst_pct"]:.2f}%|{m["valid"]}|')
    lines+=['','hDJI分别表示动态主测点、按费用联合/共享测量、规划动作前信息航点；finish01表示连续定位；bounded表示30m/1次的完整组合。具体边界见DESIGN_REVIEW.md。',
        '', '## 历史场景回归','','|种子|01总秒|41总秒|本地总秒|候选总秒|候选相对本地|','|---:|---:|---:|---:|---:|---:|']
    for seed in sorted({r['seed'] for r in stages['regression']}):
        rr={r['variant']:r['virtual_time_s'] for r in stages['regression'] if r['seed']==seed}
        lines.append(f'|{seed}|{rr["ref01"]:.3f}|{rr["ref41"]:.3f}|{rr["h000"]:.3f}|{rr[v]:.3f}|{100*(rr[v]/rr["h000"]-1):+.3f}%|')
    lines+=[
        '', '## 预先门槛','','|审核项|通过|','|---|---|',*[f'|{k}|{vv}|' for k,vv in gates.items()],
        '',f'串行程序耗时均值{np.mean(cpu):.3f}s，P95 {np.quantile(cpu,.95):.3f}s；独立于虚拟任务时间。',
        '',f'确认集最坏种子{seeds[worst]}，本地{a[worst]:.3f}秒/源，迁移{b[worst]:.3f}秒/源；保留所有离群场景。',
        '', '![方案对比、长尾和消融](figures/comparison.png)',
        '', '分层标准差、P95、CVaR95及成本见confirmation_by_count.csv。开发全因子主效应和交互见factorial_contrasts.csv，不能把开发效果当新确认结果。未选候选没有被删除，也没有根据确认集换第二名。',
        '', '本轮仅验证第三问全向源。第四问的定向可见性不允许直接沿用保证接收检查；本轮未声称已迁移第四问。全部是合成数据，无官方成绩、无完整论文。']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['selected','adopt','recommended','gain_pct','ci95_pct','worst_seed','worst_regression_pct','gates']},indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['select','analyze']);args=ap.parse_args()
    (select if args.action=='select' else analyze)()
