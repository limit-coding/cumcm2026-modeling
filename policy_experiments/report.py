"""Unified metrics, paired effects and conservative all-clear eligibility."""
import csv
import json
from pathlib import Path
import numpy as np
from .runner import save


def stats(values):
    a=np.asarray([v for v in values if v is not None],float)
    if not len(a):
        return dict.fromkeys(('mean','median','p90','p95','worst','std'))
    return dict(mean=float(np.mean(a)),median=float(np.median(a)),p90=float(np.percentile(a,90)),
                p95=float(np.percentile(a,95)),worst=float(np.max(a)),std=float(np.std(a)))


def fmt(value, signed=False):
    return 'N/A' if value is None else format(value, '+.2f' if signed else '.2f')


def report(out):
    out=Path(out)
    rows=json.loads((out/'rows.json').read_text())
    groups={p:[r for r in rows if r['policy']==p] for p in sorted({r['policy'] for r in rows})}
    baseline={r['case']:r for r in groups.get('frozen',[])}
    metrics=['average_time_s','virtual_time_s','move_m','measure_count','switch_count',
             'clear_success_count','clear_failure_count','discovery_to_clear_mean_s']
    summary={}
    paired=[]
    for p,rs in groups.items():
        s=dict(runs=len(rs),passed=sum(r['passed'] for r in rs),
               clearance_rate=sum(r['cleared_count'] for r in rs)/sum(r['total_targets'] for r in rs),
               eligible=all(r['passed'] for r in rs),
               metrics={m:stats([r[m] for r in rs if r[m] is not None]) for m in metrics},
               cost_seconds={k:float(np.mean([r['cost_seconds'][k] for r in rs])) for k in rs[0]['cost_seconds']},
               stage_cost_seconds={stage:{k:float(np.mean([r['stage_cost_seconds'][stage][k] for r in rs]))
                                  for k in rs[0]['cost_seconds']} for stage in ('search','localize','clear')})
        if baseline:
            assert {r['case'] for r in rs}==set(baseline),'Unpaired case sets'
            for r in rs:
                b=baseline[r['case']]
                assert r['scenario_sha256']==b['scenario_sha256']
                comparable = r['average_time_s'] is not None and b['average_time_s'] is not None and b['average_time_s'] > 0
                paired.append(dict(policy=p,case=r['case'],both_passed=r['passed'] and b['passed'],
                            delta_average_s=r['average_time_s']-b['average_time_s'] if comparable else None,
                            improvement_pct=100*(1-r['average_time_s']/b['average_time_s']) if comparable else None,
                            delta_move_s=r['cost_seconds']['move']-b['cost_seconds']['move'],
                            delta_measure_s=r['cost_seconds']['measure']-b['cost_seconds']['measure'],
                            delta_switch_s=r['cost_seconds']['switch']-b['cost_seconds']['switch'],
                            delta_clear_s=sum(r['cost_seconds'][k]-b['cost_seconds'][k] for k in ('optical','laser'))))
            effects=[x for x in paired if x['policy']==p]
            comparable = all(x['delta_average_s'] is not None for x in effects)
            s['vs_frozen']=dict(delta_mean_s=float(np.mean([x['delta_average_s'] for x in effects])) if comparable else None,
                mean_paired_improvement_pct=float(np.mean([x['improvement_pct'] for x in effects])) if comparable else None,
                aggregate_mean_improvement_pct=100*(1-s['metrics']['average_time_s']['mean']/np.mean([b['average_time_s'] for b in baseline.values()])) if comparable else None,
                paired_wins=sum(x['both_passed'] and x['delta_average_s'] is not None and x['delta_average_s'] < -1e-6 for x in effects),
                paired_losses=sum(x['both_passed'] and x['delta_average_s'] is not None and x['delta_average_s'] > 1e-6 for x in effects))
        summary[p]=s
    eligible={p:s for p,s in summary.items() if s['eligible']}
    winners={metric:min(eligible,key=lambda p:eligible[p]['metrics']['average_time_s'][metric]) if eligible else None
             for metric in ('mean','std','p95','worst')}
    save(out/'comparison.json',dict(policies=summary,winners=winners,metrics_unit='virtual_seconds',
         primary_metric='episode total virtual time / cleared targets; failures always ineligible'))
    with (out/'comparison.csv').open('w',newline='') as f:
        fields=['policy','runs','passed','clearance_rate','eligible']+[f'{m}_{stat}' for m in metrics for stat in ('mean','median','p90','p95','worst','std')]+['improvement_pct']
        writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader()
        for p,s in summary.items():
            row=dict(policy=p,**{k:s[k] for k in ('runs','passed','clearance_rate','eligible')})
            row.update({f'{m}_{stat}':value for m in metrics for stat,value in s['metrics'][m].items()})
            row['improvement_pct']=s.get('vs_frozen',{}).get('aggregate_mean_improvement_pct')
            writer.writerow(row)
    if paired:
        with (out/'paired.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(paired[0]));writer.writeheader();writer.writerows(paired)
    lines=['# B3 冻结 baseline 与独立实验配对比较','',
           '数据来源：本地 synthetic_not_official v2；不能外推为官方案例成绩。各行使用完全相同的案例文件、seed、固定误差场、规则与计时核账。',
           '', '主指标为每局总虚拟时间 / 已清目标数，再对案例等权汇总；任何漏目标、异常退出、日志核账失败或 clear 失败均无资格成为优胜者。发现到清除的等待时间另列，避免批量清除延迟被主指标掩盖。',
           '', '| Policy | 全清通过 | 清除率 | mean 秒/个 | median | P90 | P95 | worst | std | 相对 baseline |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for p,s in sorted(summary.items(),key=lambda item:(not item[1]['eligible'],item[1]['metrics']['average_time_s']['mean'] if item[1]['metrics']['average_time_s']['mean'] is not None else float('inf'))):
        m=s['metrics']['average_time_s']; delta=s.get('vs_frozen',{}).get('aggregate_mean_improvement_pct',0)
        lines.append(f"| {p} | {s['passed']}/{s['runs']} | {s['clearance_rate']:.2%} | "+' | '.join(fmt(m[k]) for k in ('mean','median','p90','p95','worst','std'))+f' | {fmt(delta,True)}% |')
    lines+=['',f"平均最好：{winners['mean']}。标准差最低：{winners['std']}；P95 最低：{winners['p95']}；worst 最低：{winners['worst']}。仅是本批样本排名。",'',
            '| Policy | 每局总秒 | 移动米 | measure 次 | 切频次 | clear 成功/失败次 | 发现到清除均值秒 |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for p,s in summary.items():
        m=s['metrics']
        lines.append(f"| {p} | {fmt(m['virtual_time_s']['mean'])} | {fmt(m['move_m']['mean'])} | {fmt(m['measure_count']['mean'])} | {fmt(m['switch_count']['mean'])} | {fmt(m['clear_success_count']['mean'])}/{fmt(m['clear_failure_count']['mean'])} | {fmt(m['discovery_to_clear_mean_s']['mean'])} |")
    lines+=['','完整 mean / median / P90 / P95 / worst / std（含每局总虚拟时间）见 comparison.csv / comparison.json。每局原始值与逐目标等待时间见 rows.json。',
            '', '| Policy | 搜索移动秒 | 定位移动秒 | clear 移动秒 | 检测固定秒 | 切频秒 | clear 固定秒 |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for p,s in summary.items():
        c=s['cost_seconds']; stage=s['stage_cost_seconds']
        lines.append(f"| {p} | {stage['search']['move']:.2f} | {stage['localize']['move']:.2f} | {stage['clear']['move']:.2f} | {c['measure']:.2f} | {c['switch']:.2f} | {c['optical']+c['laser']:.2f} |")
    lines+=['','归因边界：frozen_schedule_gain/rollout 仅替换冻结调度中的 localizer；PDF 组仅在同 localizer 下比较 clear timing、同 timing 下比较 localizer。PDF 全方案与 frozen 的差异同时包含搜索调度变化，不可归为 clear timing 单一收益。',
            '', '逐场配对差值、移动/检测/切频/clear 分解见 paired.csv；正 improvement 表示更快。',
            '', '| 控制变量比较（实验 - 对照） | mean 秒/个变化 | 改善比例 |', '|---|---:|---:|']
    pairs=[]
    for loc in ('frozen','gain','rollout'):
        for timing in ('deferred','hybrid'):
            pairs.append((f'pdf_immediate_{loc}',f'pdf_{timing}_{loc}'))
    for timing in ('immediate','deferred','hybrid'):
        for loc in ('gain','rollout'):
            pairs.append((f'pdf_{timing}_frozen',f'pdf_{timing}_{loc}'))
    for control,experiment in pairs:
        if control in summary and experiment in summary:
            a=summary[control]['metrics']['average_time_s']['mean'];b=summary[experiment]['metrics']['average_time_s']['mean']
            if a is not None and b is not None and a > 0 and summary[control]['eligible'] and summary[experiment]['eligible']:
                lines.append(f'| {experiment} - {control} | {b-a:+.2f} | {100*(1-b/a):+.2f}% |')
            else:
                lines.append(f'| {experiment} - {control} | 不合格/未定义 | 不参与收益判断 |')
    (out/'comparison.md').write_text('\n'.join(lines)+'\n')
    # Stratified views expose improvements that only occur in one scenario type.
    strata={}
    for dimension in ('layout','error_model'):
        strata[dimension]={v:{p:dict(passed=sum(r['passed'] for r in rs if r[dimension]==v),
            count=sum(r[dimension]==v for r in rs),
            average_time_s=stats([r['average_time_s'] for r in rs if r[dimension]==v]))
            for p,rs in groups.items()} for v in sorted({r[dimension] for r in rows})}
    save(out/'strata.json',strata)


if __name__=='__main__':
    import sys
    report(Path(sys.argv[1]))
