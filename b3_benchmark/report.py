"""Paired leaderboards, seed-cluster uncertainty and two disjoint 500-case halves."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import numpy as np

from .benchmark import atomic_json, digest


def stats(values):
    a=np.asarray([x for x in values if x is not None],float)
    if len(a)==0:return {k:None for k in ('mean','median','p90','p95','worst','std','cv')}
    return dict(mean=float(a.mean()),median=float(np.median(a)),p90=float(np.percentile(a,90)),
                p95=float(np.percentile(a,95)),worst=float(a.max()),std=float(a.std()),
                cv=float(a.std()/a.mean()) if a.mean() else None)


def summarize(rows, recipes, expected_cases):
    groups=defaultdict(list)
    for row in rows:groups[row['policy']].append(row)
    names={r['id']:r for r in recipes}
    assert set(groups)==set(names),'Missing policies'
    base={r['case']:r for r in groups['frozen']}
    assert len(base)==expected_cases and len(base)==len(groups['frozen'])
    seeds=sorted({r['seed'] for r in rows})
    half=len(seeds)//2
    halves=[set(seeds[:half]),set(seeds[half:])]
    rng=np.random.default_rng(612739)
    bootstrap_idx=rng.integers(0,len(seeds),size=(10000,len(seeds)))
    summary=[]
    for name,rr in groups.items():
        assert len(rr)==expected_cases and {r['case'] for r in rr}==set(base),'Unpaired or duplicated case set'
        assert all(r['scenario_sha256']==base[r['case']]['scenario_sha256'] for r in rr),'Scenario mismatch'
        eligible=all(r['passed'] and r['average_time_s'] is not None for r in rr)
        success=[r for r in rr if r['passed']]
        # Failed runs remain visible and can never be ranked by truncated averages.
        metrics={key:stats([r[key] for r in success]) for key in ('average_time_s','virtual_time_s','move_m','measure_count','switch_count','policy_wall_s','failed_clear_count')}
        paired=[(r,base[r['case']]) for r in rr if r['passed'] and base[r['case']]['passed']]
        deltas=[r['average_time_s']-b['average_time_s'] for r,b in paired]
        improvements=[100*(1-r['average_time_s']/b['average_time_s']) for r,b in paired]
        vs=dict(paired_cases=len(paired),wins=sum(d < -1e-6 for d in deltas),ties=sum(abs(d)<=1e-6 for d in deltas),
                losses=sum(d > 1e-6 for d in deltas),mean_delta_s=float(np.mean(deltas)) if deltas else None,
                worst_regression_s=max(deltas) if deltas else None,
                worst_regression_pct=max(-v for v in improvements) if improvements else None,
                improvement_pct=None,improvement_ci95_pct=None,mean_delta_ci95_s=None)
        if len(paired)==expected_cases:
            sd=np.array([np.mean([r['average_time_s']-b['average_time_s'] for r,b in paired if r['seed']==seed]) for seed in seeds])
            sb=np.array([np.mean([b['average_time_s'] for r,b in paired if r['seed']==seed]) for seed in seeds])
            boots=sd[bootstrap_idx].mean(axis=1)
            base_boot=sb[bootstrap_idx].mean(axis=1)
            vs.update(improvement_pct=float(-100*sd.mean()/sb.mean()),
                      improvement_ci95_pct=np.percentile(-100*boots/base_boot,[2.5,97.5]).tolist(),
                      mean_delta_ci95_s=np.percentile(boots,[2.5,97.5]).tolist())
        strata={}
        for factor in ('layout','error_model','total_targets'):
            strata[factor]={}
            for value in sorted({r[factor] for r in rr}):
                subset=[r for r in rr if r[factor]==value]
                pb=[(r,base[r['case']]) for r in subset if r['passed'] and base[r['case']]['passed']]
                strata[factor][str(value)]=dict(cases=len(subset),passed=sum(r['passed'] for r in subset),
                    average_time_s=stats([r['average_time_s'] for r in subset if r['passed']]),
                    mean_delta_s=float(np.mean([r['average_time_s']-b['average_time_s'] for r,b in pb])) if pb else None)
        splits=[]
        for h in halves:
            subset=[r for r in rr if r['seed'] in h]
            pb=[(r,base[r['case']]) for r in subset if r['passed'] and base[r['case']]['passed']]
            s=stats([r['average_time_s'] for r in subset if r['passed']])
            bmean=float(np.mean([b['average_time_s'] for r,b in pb])) if pb else None
            splits.append(dict(cases=len(subset),passed=sum(r['passed'] for r in subset),**s,
                               improvement_pct=float(100*(1-s['mean']/bmean)) if subset and len(pb)==len(subset) else None))
        item=dict(policy=name,number=names[name]['number'],title=names[name]['title'],kind=names[name]['kind'],
            runs=len(rr),passed=sum(r['passed'] for r in rr),eligible=eligible,
            clearance_rate=sum(r['cleared_count'] for r in rr)/sum(r['total_targets'] for r in rr),
            total_cleared=sum(r['cleared_count'] for r in rr),total_targets=sum(r['total_targets'] for r in rr),
            failed_clear_attempts=sum(r['failed_clear_count'] for r in rr),metrics=metrics,vs_frozen=vs,strata=strata,halves=splits,
            mean_cost_seconds={k:float(np.mean([r['cost_seconds'][k] for r in success])) if success else None for k in ('move','measure','switch','optical','laser')},
            failures=[dict(case=r['case'],reason=r['stop_reason'],cleared=r['cleared_count'],total=r['total_targets']) for r in rr if not r['passed']])
        summary.append(item)
    summary.sort(key=lambda s:(not s['eligible'],s['metrics']['average_time_s']['mean'] if s['metrics']['average_time_s']['mean'] is not None else float('inf')))
    qualified=[s for s in summary if s['eligible']]
    for rank,s in enumerate(qualified,1):s['mean_rank']=rank
    for rank,s in enumerate(sorted(qualified,key=lambda s:s['metrics']['average_time_s']['p95']),1):s['p95_rank']=rank
    for h in (0,1):
        for rank,s in enumerate(sorted(qualified,key=lambda s:s['halves'][h]['mean'] if s['halves'][h]['mean'] is not None else float('inf')),1):s['halves'][h]['mean_rank']=rank
    winners={metric:min(qualified,key=lambda s:s['metrics']['average_time_s'][metric])['policy'] if qualified else None for metric in ('mean','p95','worst','std')}
    return dict(policies=summary,winners=winners,case_count=expected_cases,seed_clusters=len(seeds),bootstrap_repeats=10000,
                confidence_intervals='paired seed-cluster bootstrap; exploratory, no multiple-comparison correction')


def f(x):return '—' if x is None else f'{x:.2f}'


def write_report(suite, result, manifest):
    policies=result['policies']; by_name={p['policy']:p for p in policies}
    cases=result['case_count']; n=len(policies)
    out=suite/'report';out.mkdir(exist_ok=True)
    atomic_json(out/'leaderboard.json',result)
    w=result['winners']
    def label(name):
        if name is None:return '无合格候选'
        p=by_name[name];return f"{p['number']:02d} `{name}`"
    lines=[f'# 第三问 {n} Policy 配对 Benchmark','',
        f'本次使用自建 v2，**{n} 个 Policy × {cases} 个相同场景 = {n*cases:,} 局**。策略及来源以本次 manifest 的完整配方为准，对应体验入口编号。没有在本批测试中调参、剔除弱策略或修改模拟器规则。','',
        f"- 平均效率最佳：{label(w['mean'])}。",
        f"- 尾部稳定性最佳（P95最低）：{label(w['p95'])}。",
        f"- 本批最坏场景耗时最低：{label(w['worst'])}。",
        f"- 跨场景标准差最低：{label(w['std'])}。",'',
        '主指标是每局总虚拟时间 / 实际清除目标数，再对场景等权平均，单位均为秒/目标。先判断清除完整性，再比较效率与尾部；不以部分清除的低耗时排名。稳定性分为清除可靠性和跨场景耗时尾部，不能只看标准差。','',
        '## 完整榜单','',
        '| 均值名次 | 入口编号 / Policy | 通过局数 | mean | median | P95 | worst | std | 相对主策略改善 | 配对胜/负 |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for p in policies:
        s=p['metrics']['average_time_s'];v=p['vs_frozen']
        lines.append(f"| {p.get('mean_rank','不合格')} | {p['number']:02d} `{p['policy']}` | {p['passed']}/{p['runs']} | {f(s['mean'])} | {f(s['median'])} | {f(s['p95'])} | {f(s['worst'])} | {f(s['std'])} | {f(v['improvement_pct'])}% | {v['wins']}/{v['losses']} |")
    lines += ['', '未通过策略的时间统计只描述成功子集，不参与排名。原始网格基线的失败清除尝试是预期行为，实际失败次数和成本全部计入；它与未完成整局是两回事。', '',
              '## 前后两半是否复现','',
              '按完整种子簇分成互不重叠的前后两半，每半保留四布局和五误差。观察均值名次和相对主策略改善是否保持；这不是跑到500场后换策略。','',
              '| 编号 / Policy | 前半名次 | 前半 mean | 后半名次 | 后半 mean | 前半改善 | 后半改善 | 配对改善95%区间 |',
              '|---|---:|---:|---:|---:|---:|---:|---|']
    for p in policies:
        a,b=p['halves'];ci=p['vs_frozen']['improvement_ci95_pct']
        ci_text=f'[{f(ci[0])}%, {f(ci[1])}%]' if ci else '—'
        lines.append(f"| {p['number']:02d} `{p['policy']}` | {a.get('mean_rank','—')} | {f(a['mean'])} | {b.get('mean_rank','—')} | {f(b['mean'])} | {f(a['improvement_pct'])}% | {f(b['improvement_pct'])}% | {ci_text} |")
    lines += ['', '正改善表示更快。区间按种子簇进行10000次配对bootstrap，保留同种子下布局/误差相关性；多个候选属于探索性比较，未做多重比较校正。少量领先、区间跨零或两半方向反复，均不应当作稳定升级证据。', '',
              '## 分层与最坏退化','',
              '| 编号 / Policy | uniform mean | boundary mean | clustered mean | minimum radius mean | 对主策略最坏退化 s/目标 |',
              '|---|---:|---:|---:|---:|---:|']
    for p in policies:
        vals=[p['strata']['layout'].get(l,{}).get('average_time_s',{}).get('mean') for l in ('uniform','boundary','clustered','minimum_radius')]
        lines.append(f"| {p['number']:02d} `{p['policy']}` | "+' | '.join(f(x) for x in vals)+f" | {f(p['vs_frozen']['worst_regression_s'])} |")
    lines += ['', '完整五误差模型及目标数分层、P90、运行时间、移动/检测/切频、清除失败尝试和所有失败原因保存在 `leaderboard.json`。', '',
              '## 场景、可靠性与官方验证边界','',
              f"- 新种子 {manifest['spec']['seed_start']}–{manifest['spec']['seed_start']+manifest['spec']['seed_count']-1}，共{result['seed_clusters']}个种子簇；每种布局/误差等权，不代表官方隐藏场景分布。",
              '- 不在相同确定性种子上机械重复1000次；本轮使用不同场景。相同地点的误差固定，策略的排名采样种子也固定。',
              '- 100%测试通过只表示本批观测结果，不等于所有可能场景可靠性保证；1000场也不是1000个独立种子，统计按种子簇处理。',
              '- 保留原1200秒程序时限、360000秒虚拟时限及全部动作计时。主批量使用同一个Session的LocalTransport减少HTTP开销；传输等价检查另存于验证目录。',
              '- 策略只接收公开动作接口；独立评估器在结束后核对总数、清除率、日志与微秒计账。每个策略读取同一份落盘场景，场景哈希逐场核对。',
              '- 程序实际耗时含本机并发负载与日志收集；与虚拟耗时分开，不能直接外推Windows HTTP墙钟时间。',
              '- 用户在官方观察到的180–280秒来自另一批未知场景，本榜不将其当作配对参照，也不声称模拟器已精准复刻官方分布。', '',
              '## 复核材料','',
              '- `leaderboard.json`：全部指标与失败清单。',
              '- `../rows.json`：全部逐场指标与场景/策略/日志哈希。',
              '- `../manifest.json`、`../case_manifest.json`、`../source/`：运行规格、环境、场景索引与冻结源码。',
              '- `../runs/<policy>/<case>/trace.json.gz`：完整动作、响应、决策和独立真值，保留失败局。',
              '- `../audit.json`：全量日志重算和计账核验。',
              '',f"环境：Python {manifest['environment']['python'].split()[0]}，NumPy {manifest['environment']['numpy']}，SciPy {manifest['environment']['scipy']}，Shapely {manifest['environment']['shapely']}。",'']
    (out/'Benchmark.md').write_text('\n'.join(lines),encoding='utf-8')
    return out


def charts(out,result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    ps=[p for p in result['policies'] if p['eligible']]
    labels=[f"{p['number']:02d} {p['policy']}" for p in ps]
    mean=[p['metrics']['average_time_s']['mean'] for p in ps]
    p95=[p['metrics']['average_time_s']['p95'] for p in ps]
    y=np.arange(len(ps))
    colors=[{'controller':'#3976ac','experiment':'#bd7533','grid':'#878d94','active':'#349775','github':'#9467bd'}[p['kind']] for p in ps]
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':9}):
        fig,ax=plt.subplots(figsize=(12,15),layout='constrained')
        ax.hlines(y,mean,p95,color=colors,alpha=.55,lw=2)
        ax.scatter(mean,y,c=colors,s=24,label='Mean')
        ax.scatter(p95,y,facecolors='white',edgecolors=colors,s=25,label='P95')
        ax.set_yticks(y,labels);ax.invert_yaxis();ax.set_xlabel('Virtual seconds per cleared target (lower is better)')
        ax.set_title(f"B3 policy benchmark | {result['case_count']} paired scenarios per policy\nFilled: mean; open: P95 | Synthetic simulator, not official scores",loc='left',pad=15)
        ax.grid(axis='x',alpha=.2);ax.spines[['top','right']].set_visible(False);ax.legend(loc='lower right')
        fig.savefig(out/'leaderboard.png',dpi=160);plt.close(fig)
        selected=ps[:12]
        fig,ax=plt.subplots(figsize=(11,6),layout='constrained')
        for p in selected:
            s=p['metrics']['average_time_s'];ax.scatter(s['mean'],s['p95'],s=45)
            ax.annotate(f"{p['number']:02d}",(s['mean'],s['p95']),xytext=(4,4),textcoords='offset points')
        ax.set_xlabel('Mean virtual seconds / target');ax.set_ylabel('P95 virtual seconds / target')
        ax.set_title('Top 12 by mean: efficiency versus tail stability\nNumbers match the manual launchers; bottom-left is better',loc='left')
        ax.grid(alpha=.2);fig.savefig(out/'efficiency_stability.png',dpi=160);plt.close(fig)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('suite',type=Path);parser.add_argument('--no-charts',action='store_true')
    args=parser.parse_args();suite=args.suite
    manifest=json.loads((suite/'manifest.json').read_text())
    case_hashes=json.loads((suite/'case_manifest.json').read_text())
    rows=json.loads((suite/'rows.json').read_text())
    result=summarize(rows,manifest['spec']['recipes'],len(case_hashes))
    out=write_report(suite,result,manifest)
    if not args.no_charts:charts(out,result)
    print(json.dumps(result['winners']))


if __name__=='__main__':main()
