"""Generate per-count stability tables and figures from frozen paired results."""
import bootstrap_research
from bootstrap_research import HERE
import csv,json,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run_stability import valid

def write_csv(path,rows):
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader();writer.writerows(rows)

def summarize(rows):
    records=[]
    for variant in sorted({r['variant'] for r in rows}):
        for n in [None]+list(range(10,17)):
            rr=[r for r in rows if r['variant']==variant and (n is None or r['n']==n)]
            if not rr:continue
            a=np.array([r['virtual_time_s'] for r in rr]);per=np.array([r['virtual_time_s']/r['n'] for r in rr])
            records.append(dict(variant=variant,n=n or 'macro',cases=len(rr),valid=sum(valid(r) for r in rr),
                mean_total_s=float(a.mean()),mean_per_source_s=float(per.mean()),sd_total_s=float(a.std(ddof=1)),
                cv=float(a.std(ddof=1)/a.mean()),median_s=float(np.median(a)),p90_s=float(np.quantile(a,.9)),
                p95_s=float(np.quantile(a,.95)),worst_s=float(a.max()),best_s=float(a.min()),
                mean_move_s=float(np.mean([r['cost_seconds']['move'] for r in rr])),
                mean_measure_s=float(np.mean([r['cost_seconds']['measure'] for r in rr])),
                mean_switch_s=float(np.mean([r['cost_seconds']['switch'] for r in rr])),
                mean_clear_s=float(np.mean([r['cost_seconds']['optical']+r['cost_seconds']['laser'] for r in rr])),
                mean_failed_clears=float(np.mean([r['failed_clears'] for r in rr])),
                mean_cpu_s=float(np.mean([r['program_time_s'] for r in rr])),
                p95_cpu_s=float(np.quantile([r['program_time_s'] for r in rr],.95))))
    return records

def pair_stats(rows,baseline,selected):
    rr={v:{r['seed']:r for r in rows if r['variant']==v} for v in (baseline,selected)}
    assert rr[baseline].keys()==rr[selected].keys()
    for seed in rr[baseline]:assert rr[baseline][seed]['scenario_sha256']==rr[selected][seed]['scenario_sha256']
    output=[]
    for n in [None]+list(range(10,17)):
        seeds=sorted(s for s,r in rr[baseline].items() if n is None or r['n']==n)
        a=np.array([rr[baseline][s]['virtual_time_s'] for s in seeds]);b=np.array([rr[selected][s]['virtual_time_s'] for s in seeds])
        counts=np.array([rr[baseline][s]['n'] for s in seeds])
        rng=np.random.default_rng(220011+(n or 0))
        inds=np.concatenate([rng.choice(np.flatnonzero(counts==k),size=(6000,sum(counts==k)),replace=True)
                             for k in sorted(set(counts))],axis=1)
        ratios=100*(1-b[inds].mean(axis=1)/a[inds].mean(axis=1))
        alpha=.05 if n is None else .05/7
        lo,hi=np.quantile(ratios,[alpha/2,1-alpha/2])
        worst=int(np.argmin((a-b)/a))
        output.append(dict(n=n or 'macro',cases=len(seeds),baseline=baseline,selected=selected,
            all_valid=all(valid(rr[v][s]) for v in rr for s in seeds),
            gain_pct=float(100*(1-b.mean()/a.mean())),ci_low=float(lo),ci_high=float(hi),confidence=1-alpha,
            win_pct=float(100*np.mean(b<a-1e-7)),worst_regression_pct=float(100*np.max(b/a-1)),
            worst_seed=seeds[worst],median_paired_delta_s=float(np.median(b-a))))
    return output

def main():
    out=HERE/'results';figs=HERE/'figures';figs.mkdir(exist_ok=True)
    all_results={};lines=['# 第三问优化与第四问迁移：每个源数100组稳定性','',
        '数据来自原有本地合成评价引擎；参数仅由开发集选取，最终场景不参与调参。每问10—16源各100场，所有策略逐场共用场景与误差。第四问还共用方向字典。所有速度比较以完整清除和审计通过为前提。','']
    for mode in (3,4):
        selected=json.loads((out/f'q{mode}_selected.json').read_text(encoding='utf-8'))
        chosen=selected['selected'];base=selected['baseline']
        rows=json.loads((out/f'q{mode}_test.json').read_text(encoding='utf-8'))
        design=json.loads((out/f'q{mode}_test_design.json').read_text(encoding='utf-8'))
        assert len(rows)==len(design['jobs'])
        assert all(sum(r['n']==n and r['variant']==v for r in rows)==100 for n in range(10,17) for v in design['variants'])
        ss=summarize(rows);ps=pair_stats(rows,base,chosen)
        stress=json.loads((out/f'q{mode}_stress.json').read_text(encoding='utf-8')) if (out/f'q{mode}_stress.json').exists() else []
        cpu=json.loads((out/f'q{mode}_cpu.json').read_text(encoding='utf-8')) if (out/f'q{mode}_cpu.json').exists() else []
        write_csv(out/f'q{mode}_stability_by_count.csv',ss);write_csv(out/f'q{mode}_paired_gain.csv',ps)
        write_csv(out/f'q{mode}_cases.csv',[{k:r.get(k) for k in ('variant','n','seed','layout','error','profile','directed_count','valid',
                     'virtual_time_s','average_time_s','move_m','measure_count','switch_count','failed_clears','program_time_s','scenario_sha256','action_trace_sha256')} for r in rows])
        if stress:write_csv(out/f'q{mode}_stress_summary.csv',summarize(stress))
        if cpu:write_csv(out/f'q{mode}_cpu_summary.csv',summarize(cpu))
        overall=ps[0]
        adopt=chosen!=base and overall['all_valid'] and overall['ci_low']>0 and all(valid(r) for r in stress)
        final=chosen if adopt else base
        all_results[str(mode)]=dict(development_choice=chosen,baseline=base,adopt=adopt,recommended=final,
                                   paired=ps,stability=ss,stress_valid=sum(valid(r) for r in stress),stress_runs=len(stress),
                                   cpu=summarize(cpu) if cpu else [])
        lookup={(r['variant'],r['n']):r for r in ss}
        lines += [f'## 第{mode}问','',f'开发集选中 `{chosen}`；确认后推荐 `{final}`。最终集 {sum(valid(r) for r in rows)}/{len(rows)} 条运行通过；独立压力测试 {sum(valid(r) for r in stress)}/{len(stress)} 条通过。', '',
                  f"相对 `{base}`，开发所选方案在最终集总时间变化对应节省 {overall['gain_pct']:.3f}%，95%配对区间 [{overall['ci_low']:.3f}%, {overall['ci_high']:.3f}%]，逐场胜率 {overall['win_pct']:.1f}%，最差一场退化 {overall['worst_regression_pct']:.2f}%。正节省表示更快。",'',
                  '|源数|每策略场数|基准总时间 秒|候选总时间 秒|候选秒/源|标准差 秒|CV|P95 秒|最差 秒|节省|','|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for p in ps[1:]:
            n=p['n'];a=lookup[base,n];b=lookup[chosen,n]
            lines.append(f"|{n}|100|{a['mean_total_s']:.2f}|{b['mean_total_s']:.2f}|{b['mean_per_source_s']:.2f}|{b['sd_total_s']:.2f}|{b['cv']:.3f}|{b['p95_s']:.2f}|{b['worst_s']:.2f}|{p['gain_pct']:.2f}%|")
        lines += ['', '各源数的区间、胜率、最差退化场景种子见对应 paired_gain.csv；源数分层区间采用7层Bonferroni调整，名义总体95%。Bootstrap是有限合成场景集上的近似推断。','',
                  '|源数|完整通过|基准P95 秒|候选P95 秒|候选胜率|分层同时区间|','|---:|---:|---:|---:|---:|---|']
        for p in ps[1:]:
            n=p['n'];a=lookup[base,n];b=lookup[chosen,n]
            lines.append(f"|{n}|{b['valid']}/100|{a['p95_s']:.2f}|{b['p95_s']:.2f}|{p['win_pct']:.1f}%|[{p['ci_low']:.2f}%,{p['ci_high']:.2f}%]|")
        lines += ['', '### 开发候选及取舍','', '|方案|开发均值总时间 秒|','|---|---:|']
        for v,t in sorted(selected['development_scores'].items(),key=lambda x:x[1]):lines.append(f'|{v}|{t:.2f}|')
        fig,axes=plt.subplots(1,2,figsize=(12,4.7),constrained_layout=True)
        for v in design['variants']:
            values=[lookup[v,n]['mean_total_s'] for n in range(10,17)]
            axes[0].plot(range(10,17),values,'o-',label=v)
            axes[1].plot(range(10,17),[lookup[v,n]['p95_s'] for n in range(10,17)],'o-',label=v)
        for ax,title in zip(axes,('Mean total task time','95th percentile total task time')):
            ax.set(xlabel='Number of sources',ylabel='Seconds',title=title);ax.grid(alpha=.2);ax.legend(fontsize=8)
        fig.suptitle(f'Q{mode}: 100 paired scenes per source count')
        fig.savefig(figs/f'q{mode}_stability.png',dpi=170);plt.close(fig)
        fig,ax=plt.subplots(figsize=(9,5),constrained_layout=True)
        groups=[[100*(1-r['virtual_time_s']/next(t['virtual_time_s'] for t in rows if t['variant']==base and t['seed']==r['seed']))
                 for r in rows if r['variant']==chosen and r['n']==n] for n in range(10,17)]
        ax.boxplot(groups,tick_labels=range(10,17),showfliers=True)
        ax.axhline(0,color='black',linestyle='--',lw=1)
        ax.set(xlabel='Number of sources',ylabel='Time saved vs baseline (%)',title=f'Q{mode}: distribution across the same individual scenes')
        fig.savefig(figs/f'q{mode}_paired_distribution.png',dpi=170);plt.close(fig)
        lines += ['',f'![第{mode}问稳定性](figures/q{mode}_stability.png)','',f'![第{mode}问配对分布](figures/q{mode}_paired_distribution.png)','']
    lines += ['## 结论范围','',
              '每层100场无失败不是全域正确性的统计证明。若把100次视作独立同分布伯努利试验，0失败的单侧95%失败率上界约2.95%；这里是有意分层设计，场景分布也非官方分布，该数字仅说明“100%真实可靠”不能从100场推出。几何覆盖证书提供另外一条确定性依据，其前提必须满足。', '',
              'Q4最终集均含全向与定向源；全向/全定向极端比例在压力集单列。CPU数字取单独单工作进程测试，最终虚拟耗时与并行机器负载无关。没有调用正式测试接口、没有产生官方成绩或完整论文。']
    (HERE/'稳定性结果.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (out/'final_decision.json').write_text(json.dumps(all_results,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({k:{field:v[field] for field in ('development_choice','recommended','adopt')} for k,v in all_results.items()},indent=2))

if __name__=='__main__':main()
