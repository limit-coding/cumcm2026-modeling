"""Paired selection and confirmation for the guaranteed-visible-region study."""
from pathlib import Path
import sys,json,hashlib,importlib.util,argparse,itertools
import numpy as np
import analyze_q4_transfer as support
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/定向可见域实验';OUT=HERE/'results'
sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('visibility_experiment',HERE/'experiment.py')
ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)
BASE='base';support.HERE=HERE;support.OUT=OUT;support.ex=ex;support.BASE=BASE
load=support.load;paired=support.paired;summarize=support.summarize;write_csv=support.write_csv

def select():
    assert not (OUT/'selected.json').exists()
    rows,_=load('dev');reg,_=load('regression');load('smoke');metrics={}
    for v in ex.VARIANTS:
        _,a,b,_=paired(rows,v);_,ra,rb,_=paired(reg,v)
        metrics[v]=dict(mean_s=float(b.mean()),gain_pct=float(100*(1-b.mean()/a.mean())),
            worst_regression_pct=float(100*np.max(b/a-1)),historical_worst_pct=float(100*np.max(rb/ra-1)),
            valid=all(r['valid'] and r['visibility_stats']['safe_silences']==0 for r in rows+reg if r['variant']==v),
            mechanisms={k:sum(r['visibility_stats'][k] for r in rows if r['variant']==v) for k in rows[0]['visibility_stats']})
    candidates=[v for v in ex.VARIANTS if v!=BASE and metrics[v]['valid']]
    eligible=[v for v in candidates if metrics[v]['worst_regression_pct']<=30 and metrics[v]['historical_worst_pct']<=10]
    chosen=min(eligible or candidates,key=lambda v:(metrics[v]['mean_s'],v)) if candidates else BASE
    result=dict(selected=chosen,release_hold=not bool(eligible),eligible=eligible,metrics=metrics,hashes=ex.hashes(),test_seen=False,
        dev_sha256=hashlib.sha256((OUT/'dev.jsonl').read_bytes()).hexdigest(),regression_sha256=hashlib.sha256((OUT/'regression.jsonl').read_bytes()).hexdigest())
    (OUT/'selected.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    write_csv(OUT/'development_summary.csv',summarize(rows))
    print(json.dumps({k:result[k] for k in ('selected','release_hold','eligible','metrics')},indent=2))

def analyze():
    sel=json.loads((OUT/'selected.json').read_text(encoding='utf-8'));assert sel['hashes']==ex.hashes();v=sel['selected']
    for stage in ('dev','regression'):
        assert sel[stage+'_sha256']==hashlib.sha256((OUT/(stage+'.jsonl')).read_bytes()).hexdigest()
    stages={s:load(s)[0] for s in ('smoke','dev','regression','test','stress','cpu')}
    assert load('cpu')[1]['workers']==1
    for s,t in itertools.combinations(('smoke','dev','test','stress','cpu'),2):assert not {r['seed'] for r in stages[s]}&{r['seed'] for r in stages[t]}
    rows=stages['test'];seeds,a,b,counts=paired(rows,v);assert len(a)==700 and all(sum(counts==n)==100 for n in range(10,17))
    rng=np.random.default_rng(140009121)
    def interval(x,y):
        ix=rng.integers(0,len(x),size=(6000,len(x)))
        return list(map(float,np.quantile(100*(1-y[ix].mean(axis=1)/x[ix].mean(axis=1)),[.025,.975])))
    ix=np.concatenate([rng.choice(np.flatnonzero(counts==n),size=(6000,100),replace=True) for n in range(10,17)],axis=1)
    ci=list(map(float,np.quantile(100*(1-b[ix].mean(axis=1)/a[ix].mean(axis=1)),[.025,.975])))
    gain=float(100*(1-b.mean()/a.mean()));worst=int(np.argmax(b/a-1));stats=summarize(rows);table={(r['variant'],r['n']):r for r in stats}
    cpu=[r['program_time_s'] for r in stages['cpu'] if r['variant']==v];_,sa,sb,sn=paired(stages['stress'],v)
    gates=dict(all_correct=all(r['valid'] for rr in stages.values() for r in rr),
        zero_certified_silence=all(r['visibility_stats']['safe_silences']==0 for rr in stages.values() for r in rr),
        baseline_identity=json.loads((OUT/'identity.json').read_text(encoding='utf-8'))['valid'],
        geometry_properties=json.loads((OUT/'geometry_verification.json').read_text(encoding='utf-8'))['valid'],
        eligible_development=not sel['release_hold'],gain_at_least_half_percent=gain>=.5,ci_positive=ci[0]>0,
        no_count_over_one_percent_worse=all(b[counts==n].mean()<=1.01*a[counts==n].mean() for n in range(10,17)),
        wins_at_least_55pct=np.mean(b<a-1e-7)>=.55,worst_at_most_30pct=max(b/a-1)<=.30,
        p95_not_worse=table[v,'macro']['p95_s']<=table[BASE,'macro']['p95_s'],
        cvar95_not_worse=table[v,'macro']['cvar95_s']<=table[BASE,'macro']['cvar95_s'],
        historical_at_most_10pct=sel['metrics'][v]['historical_worst_pct']<=10,
        stress_count_no_over_one_percent_worse=all(sb[sn==n].mean()<=1.01*sa[sn==n].mean() for n in range(10,17)),
        cpu_mean_at_most_2s=np.mean(cpu)<=2.,cpu_p95_at_most_5s=np.quantile(cpu,.95)<=5.)
    gates={k:bool(x) for k,x in gates.items()};adopt=all(gates.values())
    result=dict(selected=v,recommended=v if adopt else 'base',adopt=adopt,gates=gates,gain_pct=gain,ci95_pct=ci,
        wins=int(sum(b<a-1e-7)),cases=len(a),worst_seed=int(seeds[worst]),worst_regression_pct=float(100*(b[worst]/a[worst]-1)),
        cpu_mean_s=float(np.mean(cpu)),cpu_p95_s=float(np.quantile(cpu,.95)),stage_runs={s:len(rr) for s,rr in stages.items()},hashes=ex.hashes(),
        confirmed_safe_measures=sum(r['visibility_stats']['safe_measures'] for r in rows if r['variant']==v))
    (OUT/'decision.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    write_csv(OUT/'confirmation_by_count.csv',stats);write_csv(OUT/'stress_by_count.csv',summarize(stages['stress']))
    write_csv(OUT/'confirmation_cases.csv',[{k:r[k] for k in ('variant','n','seed','layout','error','profile','virtual_time_s','move_m','measure_count','switch_count','failed_clears','directional_silences','valid','action_trace_sha256')} for r in rows])
    count_rows=[]
    for n in range(10,17):
        x=a[counts==n];y=b[counts==n];ic=interval(x,y)
        count_rows.append(dict(n=n,baseline_s=float(x.mean()),candidate_s=float(y.mean()),gain_pct=float(100*(1-y.mean()/x.mean())),ci_low=ic[0],ci_high=ic[1],wins=int(sum(y<x-1e-7))))
    write_csv(OUT/'paired_by_count.csv',count_rows)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    figs=HERE/'figures';figs.mkdir(exist_ok=True)
    fig,axes=plt.subplots(2,2,figsize=(13,8),layout='constrained')
    for strategy,label in ((BASE,'Current exact'),(v,v)):
        axes[0,0].plot(range(10,17),[table[strategy,n]['mean_s'] for n in range(10,17)],'o-',label=label)
    axes[0,0].set(title='100 paired scenes per source count',xlabel='Source count',ylabel='Mean seconds / source');axes[0,0].legend()
    axes[0,1].boxplot([100*(1-b[counts==n]/a[counts==n]) for n in range(10,17)],tick_labels=range(10,17),showfliers=True)
    axes[0,1].axhline(0,c='black',ls='--');axes[0,1].set(title='Every paired gain, including outliers',xlabel='Source count',ylabel='Time saved (%)')
    dev=sel['metrics'];names=list(dev)
    axes[1,0].barh(names,[dev[x]['gain_pct'] for x in names]);axes[1,0].axvline(0,c='black');axes[1,0].set(title='Development screening',xlabel='Mean time saved (%)')
    xx=np.arange(2);width=.35
    axes[1,1].bar(xx-width/2,[table[x,'macro']['p95_s'] for x in (BASE,v)],width,label='P95')
    axes[1,1].bar(xx+width/2,[table[x,'macro']['cvar95_s'] for x in (BASE,v)],width,label='Worst 5% mean')
    axes[1,1].set(xticks=xx,xticklabels=['Current exact',v],title='Tail costs',ylabel='Seconds / source');axes[1,1].legend()
    fig.savefig(figs/'comparison.png',dpi=160);plt.close(fig)
    lines=['# 保证可见域：论文借鉴、解析条件与实际跑分','',f'候选 `{v}`；采纳={adopt}；推荐仍为当前exact。' if not adopt else f'候选 `{v}` 通过全部门槛，采纳。',
        '',f'七种源数各100场配对，原本地{a.mean():.4f}、候选{b.mean():.4f}秒/源；平均节省{gain:.4f}%，95%区间[{ci[0]:.4f}%, {ci[1]:.4f}%]，胜{result["wins"]}/700场。',
        f'最坏确认场景{seeds[worst]}退化{result["worst_regression_pct"]:.3f}%。确认候选共执行{result["confirmed_safe_measures"]}次保证可见的替换测量。',
        '', '|源数|当前exact秒/源|候选秒/源|节省|胜场/100|','|---:|---:|---:|---:|---:|']
    for r in count_rows:lines.append(f'|{r["n"]}|{r["baseline_s"]:.4f}|{r["candidate_s"]:.4f}|{r["gain_pct"]:+.4f}%|{r["wins"]}|')
    lines+=['','## 开发：几何正确是否足够','','|配置|平均节省|最坏退化|历史最坏退化|保证测量|不良收缩|','|---|---:|---:|---:|---:|---:|']
    for key,m in sorted(dev.items(),key=lambda x:x[1]['mean_s']):lines.append(f'|{key}|{m["gain_pct"]:+.4f}%|{m["worst_regression_pct"]:.3f}%|{m["historical_worst_pct"]:.3f}%|{m["mechanisms"]["safe_measures"]}|{m["mechanisms"]["poor_contractions"]}|')
    lines+=['','## 成本构成','','|方案|P95秒/源|最慢5%均值|平均移动米|平均测量|平均静默|','|---|---:|---:|---:|---:|---:|']
    for key in (BASE,v):
        m=table[key,'macro'];lines.append(f'|{key}|{m["p95_s"]:.3f}|{m["cvar95_s"]:.3f}|{m["mean_move_m"]:.2f}|{m["mean_measure_count"]:.2f}|{m["mean_directional_silences"]:.2f}|')
    lines+=['','## 历史反例','','|种子|基线总秒|候选总秒|退化|','|---:|---:|---:|---:|']
    for seed in sorted({r['seed'] for r in stages['regression']}):
        rr={r['variant']:r['virtual_time_s'] for r in stages['regression'] if r['seed']==seed}
        lines.append(f'|{seed}|{rr[BASE]:.3f}|{rr[v]:.3f}|{100*(rr[v]/rr[BASE]-1):+.3f}%|')
    lines+=['','## 预先门槛','','|门槛|通过|','|---|---|']+[f'|{k}|{value}|' for k,value in gates.items()]
    lines+=['',f'串行程序墙钟均值{np.mean(cpu):.3f}s，P95 {np.quantile(cpu,.95):.3f}s。预设阶段共{sum(result["stage_runs"].values())}次，另有7次基线回放。',
        '', '![性能与消融](figures/comparison.png)',
        '', '安全测点集合和源位置集合是两回事。有限顶点判定的连续证明见PROOF.md，400组几何属性检查见results/geometry_verification.json。论文与开源材料的真实阅读范围、适配和不适用点见SOURCES.md。',
        '', '全部采用现有本地合成引擎，不是官方成绩。未生成完整论文。保存数学模块和负结果不等于启用默认策略；未在确认后重新调参或换候选。']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('selected','adopt','gain_pct','ci95_pct','wins','worst_seed','worst_regression_pct','confirmed_safe_measures','gates')},indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['select','analyze']);a=ap.parse_args()
    (select if a.action=='select' else analyze)()
