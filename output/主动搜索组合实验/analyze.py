import bootstrap_active
from bootstrap_active import HERE
import json,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from analyze_stability import summarize,pair_stats,write_csv
from experiment import metrics

def main():
    out=HERE/'results';figs=HERE/'figures';figs.mkdir(exist_ok=True)
    decisions={};lines=['# 主动搜索组合：冻结后确认结果','',
      '每问每种源数量100场全新合成场景；位置、接收半径、误差、方向逐场配对。机器人总时间含移动、测量、换频和清除。正改善表示更快。',
      '候选及采纳阈值在开发前固定；按开发集选择一项进入确认集。未用确认结果重新调参。详见[计划](PLAN.md)、[研究取舍](RESEARCH.md)和[方法说明](METHOD.md)。','']
    for mode in (3,4):
        sel=json.loads((out/f'q{mode}_selected.json').read_text());base=sel['baseline'];chosen=sel['selected']
        rows=json.loads((out/f'q{mode}_test.json').read_text());design=json.loads((out/f'q{mode}_test_design.json').read_text())
        assert len(rows)==len(design['jobs'])
        assert all(sum(r['variant']==v and r['n']==n for r in rows)==100 for n in range(10,17) for v in design['variants'])
        ss=summarize(rows);ps=pair_stats(rows,base,chosen);m=metrics(rows,base,chosen)
        stress=json.loads((out/f'q{mode}_stress.json').read_text());cpu=json.loads((out/f'q{mode}_cpu.json').read_text())
        for stage,data in [('stress',stress),('cpu',cpu)]:
            manifest=json.loads((out/f'q{mode}_{stage}_design.json').read_text())
            assert len(data)==len(manifest['jobs'])
            if stage=='cpu':assert manifest['workers']==1
        st=metrics(stress,base,chosen);cp=[r['program_time_s'] for r in cpu if r['variant']==chosen]
        gates=dict(correct=all(r['valid'] for r in rows+stress+cpu),mean_gain=m['gain']>=.005,
          confidence=ps[0]['ci_low']>0,p95=m['p95_regression']<=.005,cvar95=m['cvar_regression']<=.005,
          each_count=min(m['per_count_gain'].values())>=-.01,worst_case=m['worst_relative_regression']<=.5,
          stress_mean=st['gain']>=-.01,stress_p95=st['p95_regression']<=.02,
          cpu_mean=float(np.mean(cp))<=2,cpu_p95=float(np.quantile(cp,.95))<=5)
        adopt=all(gates.values());rec=chosen if adopt else base
        decisions[str(mode)]=dict(candidate=chosen,baseline=base,recommended=rec,adopt=adopt,gates=gates,
          confirmation=m,paired=ps,stress=st,cpu_mean_s=float(np.mean(cp)),cpu_p95_s=float(np.quantile(cp,.95)))
        lookup={(r['variant'],r['n']):r for r in ss}
        for v in design['variants']:
            for n in ['macro']+list(range(10,17)):
                a=np.sort([r['virtual_time_s'] for r in rows if r['variant']==v and (n=='macro' or r['n']==n)])
                lookup[v,n]['cvar95_s']=float(np.mean(a[-math.ceil(.05*len(a)):]))
        write_csv(out/f'q{mode}_by_count.csv',ss);write_csv(out/f'q{mode}_paired.csv',ps)
        write_csv(out/f'q{mode}_stress_summary.csv',summarize(stress));write_csv(out/f'q{mode}_cpu_summary.csv',summarize(cpu))
        write_csv(out/f'q{mode}_development.csv',[{k:v for k,v in s.items() if k!='per_count_gain'} for s in sel['scores']])
        write_csv(out/f'q{mode}_cases.csv',[{k:r[k] for k in ['variant','seed','n','layout','error','profile','directed_count','valid','virtual_time_s','move_m','measure_count','switch_count','failed_clears','scenario_sha256','action_trace_sha256']} for r in rows])
        a=lookup[base,'macro'];b=lookup[chosen,'macro']
        lines += [f'## 第{mode}问','',f'开发选中 `{chosen}`；最终推荐 `{rec}`。采纳新候选：**{adopt}**。', '',
          f"确认集 {len(rows)} 次运行、压力集 {len(stress)} 次运行、CPU集 {len(cpu)} 次运行，全部审计通过={gates['correct']}。基线平均 {a['mean_total_s']:.2f}s，候选 {b['mean_total_s']:.2f}s；改善 {m['gain']*100:.3f}%，95%配对区间 [{ps[0]['ci_low']:.3f}%, {ps[0]['ci_high']:.3f}%]，胜率 {m['win_rate']*100:.1f}%。",'',
          f"P95变化 {m['p95_regression']*100:+.3f}%，CVaR95变化 {m['cvar_regression']*100:+.3f}%；单场最大相对退步 {m['worst_relative_regression']*100:.2f}%，种子 {ps[0]['worst_seed']}。尾部变化为负表示降低。",'',
          f"压力集平均改善 {st['gain']*100:.3f}%，P95变化 {st['p95_regression']*100:+.3f}%。候选单进程程序时间均值 {np.mean(cp):.3f}s，P95 {np.quantile(cp,.95):.3f}s。",'',
          '|门槛|通过|','|---|---|']
        lines += [f'|{k}|{v}|' for k,v in gates.items()]
        lines += ['', '|源数|基线总秒|候选总秒|候选秒/源|候选标准差|候选CV|基线P95|候选P95|候选CVaR95|改善|', '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for n in range(10,17):
            a=lookup[base,n];b=lookup[chosen,n]
            lines.append(f"|{n}|{a['mean_total_s']:.2f}|{b['mean_total_s']:.2f}|{b['mean_per_source_s']:.2f}|{b['sd_total_s']:.2f}|{b['cv']:.3f}|{a['p95_s']:.2f}|{b['p95_s']:.2f}|{b['cvar95_s']:.2f}|{m['per_count_gain'][n]*100:.2f}%|")
        lines += ['', '分层区间和胜率见paired.csv；七个分层区间采用Bonferroni调整。标准差描述不同场景间差异，不是同一场景的随机运行抖动。','',
          '### 全部开发候选（剔除指不推荐，原始结果保留）','', '|候选|均值秒|改善|P95变化|最坏相对退步|开发门槛|','|---|---:|---:|---:|---:|---|']
        for s in sorted(sel['scores'],key=lambda x:x['mean']):
            lines.append(f"|{s['variant']}|{s['mean']:.2f}|{s['gain']*100:+.3f}%|{s['p95_regression']*100:+.3f}%|{s['worst_relative_regression']*100:.2f}%|{s['development_gate']}|")
        if mode==4:
            old=pair_stats(rows,'q4_original',chosen);decisions['4']['vs_original']=old
            lines += ['', f"相对更早原版q4_original，候选改善 {old[0]['gain_pct']:.3f}%，95%区间 [{old[0]['ci_low']:.3f}%, {old[0]['ci_high']:.3f}%]；单场最大退步 {old[0]['worst_regression_pct']:.2f}%。新方案相对上一轮稳定不代表逐场优于更早原版。", '']
            write_csv(out/'q4_vs_original.csv',old)
        fig,axes=plt.subplots(1,3,figsize=(15,4.6),constrained_layout=True)
        for v in design['variants']:
            for ax,key,title in zip(axes,['mean_total_s','p95_s','cvar95_s'],['Mean task time','P95 task time','Mean worst 5% (CVaR95)']):
                ax.plot(range(10,17),[lookup[v,n][key] for n in range(10,17)],'o-',label=v)
                ax.set(xlabel='Number of sources',ylabel='Seconds',title=title);ax.grid(alpha=.2)
        axes[0].legend(fontsize=8);fig.suptitle(f'Q{mode}: 100 fresh paired scenes per source count')
        fig.savefig(figs/f'q{mode}_stability.png',dpi=170);plt.close(fig)
        aa={r['seed']:r for r in rows if r['variant']==base}
        fig,axes=plt.subplots(1,2,figsize=(12,4.8),constrained_layout=True)
        groups=[[100*(1-r['virtual_time_s']/aa[r['seed']]['virtual_time_s']) for r in rows if r['variant']==chosen and r['n']==n] for n in range(10,17)]
        axes[0].boxplot(groups,tick_labels=range(10,17));axes[0].axhline(0,ls='--',c='gray')
        axes[0].set(title='Paired savings, all outliers shown',xlabel='Number of sources',ylabel='Time saved (%)')
        ordered=sorted(sel['scores'],key=lambda s:s['gain']);axes[1].barh([s['variant'] for s in ordered],[100*s['gain'] for s in ordered],color=['#238b45' if s['development_gate'] else '#888888' for s in ordered])
        axes[1].axvline(0,color='black',lw=.8);axes[1].tick_params(axis='y',labelsize=7)
        axes[1].set(title='Development combinations (green = gate passed)',xlabel='Mean time saved (%)')
        fig.savefig(figs/f'q{mode}_combinations.png',dpi=170);plt.close(fig)
        lines += ['',f'![Q{mode}稳定性](figures/q{mode}_stability.png)','',f'![Q{mode}组合与退化分布](figures/q{mode}_combinations.png)','']
    lines += ['## 适用范围','', '所有数据来自已有本地合成评价引擎，不是官方成绩。100场无失败不能推出真实失败率为零；方向覆盖证书的确定性依据和样本正确率分别报告。对最终确认结果不再调参。未通过门槛的候选不进入推荐工厂。']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (out/'decision.json').write_text(json.dumps(decisions,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({k:{f:v[f] for f in ['candidate','recommended','adopt','gates']} for k,v in decisions.items()},indent=2))

if __name__=='__main__':main()
