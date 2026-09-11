"""Paired and source-count-stratified analysis; no missing failures hidden."""
import bootstrap_batch
from bootstrap_batch import HERE
import csv, hashlib, json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run_comparison import NEW, valid

LABELS = {'strong7':'Original 7', 'guarded_all':'Released fusion',
          'tri_immediate':'Triangles: immediate', 'tri_deferred':'Triangles: deferred',
          'tri_all20_immediate':'20 queries: immediate', 'tri_all20_deferred':'20 queries: deferred',
          'erase_chain':'Clear-site chain', 'erase_chain_guard':'Filtered clear-site chain'}
CN = {'strong7':'原七点', 'guarded_all':'当前融合版',
      'tri_immediate':'三点组·立即清除', 'tri_deferred':'三点组·统一清除',
      'tri_all20_immediate':'逐站20次·立即', 'tri_all20_deferred':'逐站20次·统一',
      'erase_chain':'清除点连续复用', 'erase_chain_guard':'清除点复用·过滤查询'}


def csv_write(path, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def summary(rows):
    groups = {}
    for r in rows:
        groups.setdefault(r['variant'], []).append(r)
    out = []
    for v, rr in groups.items():
        for n in [None]+list(range(10,17)):
            ss = [r for r in rr if n is None or r['n'] == n]
            times = np.array([r['virtual_time_s'] for r in ss])
            per = np.array([r['virtual_time_s']/r['n'] for r in ss])
            out.append(dict(variant=v, n=n or 'equal_count_macro', cases=len(ss),
                valid=sum(valid(r) for r in ss), mean_total_s=float(times.mean()),
                mean_per_source_s=float(per.mean()), median_total_s=float(np.median(times)),
                p95_total_s=float(np.quantile(times,.95)), sd_total_s=float(times.std(ddof=1)),
                mean_move_s=float(np.mean([r['cost_seconds']['move'] for r in ss])),
                mean_measure_s=float(np.mean([r['cost_seconds']['measure'] for r in ss])),
                mean_switch_s=float(np.mean([r['cost_seconds']['switch'] for r in ss])),
                mean_clear_s=float(np.mean([r['cost_seconds']['optical']+r['cost_seconds']['laser'] for r in ss])),
                mean_measure_count=float(np.mean([r['measure_count'] for r in ss])),
                mean_program_s=float(np.mean([r['program_time_s'] for r in ss])),
                mean_fallback_scans=float(np.mean([r.get('fallback_scan_count',0) for r in ss]))))
    return out


def paired(rows):
    indexed = {}
    for r in rows:
        indexed.setdefault(r['variant'], {})[(r['n'],r['seed'])] = r
    keys = sorted(indexed['guarded_all'])
    counts = np.array([k[0] for k in keys])
    base = np.array([indexed['guarded_all'][k]['virtual_time_s'] for k in keys])
    rng = np.random.default_rng(991205)
    indices = np.concatenate([rng.choice(np.flatnonzero(counts==n), size=(6000,sum(counts==n)), replace=True)
                              for n in range(10,17)], axis=1)
    comparisons = []
    for v, group in indexed.items():
        assert sorted(group) == keys
        assert all(group[k]['scenario_sha256'] == indexed['guarded_all'][k]['scenario_sha256'] for k in keys)
        t = np.array([group[k]['virtual_time_s'] for k in keys])
        gain = (base-t)/base*100
        boot = (1-t[indices].mean(axis=1)/base[indices].mean(axis=1))*100
        alpha = .05/len(NEW) if v in NEW else .05
        ci = np.quantile(boot, [alpha/2,1-alpha/2])
        worst = int(np.argmin(gain))
        comparisons.append(dict(variant=v, valid=all(valid(r) for r in group.values()),
            total_gain_pct=float(100*(1-t.mean()/base.mean())),
            per_source_gain_pct=float(100*(1-np.mean(t/counts)/np.mean(base/counts))),
            total_gain_ci_low=float(ci[0]), total_gain_ci_high=float(ci[1]),
            interval_confidence=1-alpha, win_pct=float(100*np.mean(t<base-1e-7)),
            worst_gain_pct=float(gain.min()), worst_seed=keys[worst][1], worst_n=keys[worst][0],
            median_paired_difference_s=float(np.median(t-base))))
    return comparisons


def main():
    out = HERE/'results'; figs = HERE/'figures'; figs.mkdir(exist_ok=True)
    results = {}
    for stage in ('main','confirm'):
        path = out/f'{stage}.json'
        if not path.exists(): continue
        rows = json.loads(path.read_text(encoding='utf-8'))
        expected = json.loads((out/f'{stage}_design.json').read_text(encoding='utf-8'))
        assert len(rows) == len(expected['jobs']), 'Refuse partial-run conclusions'
        sums = summary(rows); pairs = paired(rows)
        csv_write(out/f'{stage}_by_count.csv', sums)
        csv_write(out/f'{stage}_paired.csv', pairs)
        csv_write(out/f'{stage}_case_metrics.csv', [
            {k:r.get(k) for k in ('variant','n','seed','layout','error_model','scenario_sha256','valid',
             'virtual_time_s','average_time_s','move_m','measure_count','switch_count','program_time_s',
             'fallback_scan_count','ready_remeasures','stop_reason','action_trace_sha256')} for r in rows])
        results[stage] = dict(runs=len(rows), valid=sum(valid(r) for r in rows), summaries=sums, comparisons=pairs)
    (out/'analysis.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
    if 'confirm' not in results:
        print('Main complete; confirmation still pending'); return
    rows = json.loads((out/'confirm.json').read_text(encoding='utf-8'))
    sums = results['confirm']['summaries']; pairs = {r['variant']:r for r in results['confirm']['comparisons']}
    variants = ['strong7','guarded_all']+list(NEW)
    table = {(r['variant'],r['n']):r for r in sums}
    fig, axes = plt.subplots(1,2,figsize=(14,5.5),constrained_layout=True)
    for v in variants:
        for ax, key, label in zip(axes, ('mean_total_s','mean_per_source_s'), ('Mean total task time (s)','Mean time per source (s)')):
            ax.plot(range(10,17), [table[v,n][key] for n in range(10,17)], marker='o',label=LABELS[v],linewidth=1.8)
            ax.set(xlabel='Number of sources',ylabel=label); ax.grid(alpha=.2)
    axes[1].legend(fontsize=8)
    fig.suptitle('Independent confirmation: 20 identical paired scenes per source count')
    fig.savefig(figs/'by_source_count.png',dpi=170); plt.close(fig)
    fig, ax = plt.subplots(figsize=(11,5),constrained_layout=True)
    left = np.zeros(len(variants))
    for key,label in [('mean_move_s','Travel'),('mean_measure_s','Measurement'),('mean_switch_s','Channel switch'),('mean_clear_s','Clearance')]:
        values = [table[v,'equal_count_macro'][key] for v in variants]
        ax.barh([LABELS[v] for v in variants],values,left=left,label=label);left+=values
    ax.set(xlabel='Mean total virtual task time (s)',title='Cost decomposition; source counts equally weighted')
    ax.legend(loc='lower right');ax.invert_yaxis()
    fig.savefig(figs/'cost_decomposition.png',dpi=170);plt.close(fig)
    old = results['main']['summaries']; global_rows = [r for r in old if r['n']=='equal_count_macro']
    order = [r['variant'] for r in sorted(global_rows,key=lambda r:(r['valid']<r['cases'],r['mean_per_source_s']))]
    mt = {(r['variant'],r['n']):r for r in old}
    values = np.array([[100*(mt[v,n]['mean_total_s']/mt['guarded_all',n]['mean_total_s']-1) for n in range(10,17)] for v in order])
    fig,ax=plt.subplots(figsize=(10,13),constrained_layout=True)
    im=ax.imshow(values,aspect='auto',cmap='RdYlGn_r',vmin=-10,vmax=80)
    ax.set(xticks=range(7),xticklabels=range(10,17),yticks=range(len(order)),yticklabels=order,
           xlabel='Number of sources',title='All 36 strategies: time change vs released fusion (%)\nNegative = faster; common 140-scene comparison')
    for i in range(len(order)):
        for j in range(7):ax.text(j,i,f'{values[i,j]:.1f}',ha='center',va='center',fontsize=7)
    fig.colorbar(im,ax=ax,label='Relative total-time change (%); colors saturated above 80%',extend='both')
    fig.savefig(figs/'all_strategies_heatmap.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,5),constrained_layout=True)
    grouped={(r['variant'],r['seed']):r for r in rows}
    seeds=sorted(r['seed'] for r in rows if r['variant']=='guarded_all')
    for ax,v in zip(axes,('tri_immediate','erase_chain')):
        x=np.array([grouped['guarded_all',s]['virtual_time_s'] for s in seeds]);y=np.array([grouped[v,s]['virtual_time_s'] for s in seeds])
        n=[grouped[v,s]['n'] for s in seeds]
        sc=ax.scatter(x,y,c=n,cmap='viridis',s=18,alpha=.8)
        bounds=[min(x.min(),y.min()),max(x.max(),y.max())];ax.plot(bounds,bounds,'k--',lw=1)
        ax.set(xlabel='Released fusion: total time (s)',ylabel='Candidate: total time (s)',title=LABELS[v])
    fig.colorbar(sc,ax=axes,label='Source count');fig.savefig(figs/'paired_scenes.png',dpi=170);plt.close(fig)
    lines=['# 结果分析：两组三点批扫与清除点复用','',
           '本文件由实际结果生成。主比较140场×36策略，独立确认另140场×8策略；每种源数各20场，场景及固定空间误差场逐一相同，SHA256已核对。',
           f"修复后主比较有效结果 {results['main']['valid']}/{results['main']['runs']}；独立确认完整通过 {results['confirm']['valid']}/{results['confirm']['runs']}。所有速度结论以完整清除、位置包含性、清除证据和独立计时审计通过为前提。",'',
           '首轮主比较有10次状态更新错误；修复后重跑受影响策略全部140场，原130个成功场景动作哈希不变。包括42次烟雾、5040次首次主比较、140次修复回归、1120次独立确认，本轮执行6342次，不能写成6342次首次全部成功。原失败记录见 `results/before_state_fix/`。', '',
           '## 独立确认的总体对比','',
           '7个源数层等样本；任务总时间是主要物理指标，秒/源保留用于与历史表述衔接。正节省代表快于当前融合版。区间按源数分层配对bootstrap；六个新策略分别使用99.1667%区间，按Bonferroni控制为名义总体95%置信水平。Bootstrap区间是有限样本近似，不是严格覆盖保证。','',
           '|策略|完成/场数|总时间 秒|秒/源|总时间节省|同时区间|胜率|',
           '|---|---:|---:|---:|---:|---|---:|']
    for v in variants:
        s=table[v,'equal_count_macro'];p=pairs[v]
        interval='参照' if v=='guarded_all' else f"[{p['total_gain_ci_low']:.2f}%, {p['total_gain_ci_high']:.2f}%]"
        lines.append(f"|{CN[v]}|{s['valid']}/{s['cases']}|{s['mean_total_s']:.2f}|{s['mean_per_source_s']:.2f}|{p['total_gain_pct']:.2f}%|{interval}|{p['win_pct']:.1f}%|")
    lines += ['', '原七点区间为单独95%描述性区间；未与六个新策略混为同一检验族。', '', '## 按相同源数比较总任务时间','',
              '|策略|10源|11源|12源|13源|14源|15源|16源|','|---|'+'---:|'*7]
    for v in variants:lines.append('|'+CN[v]+'|'+'|'.join(f"{table[v,n]['mean_total_s']:.1f}" for n in range(10,17))+'|')
    lines += ['', '## 相同源数下的秒/源','', '|策略|10源|11源|12源|13源|14源|15源|16源|','|---|'+'---:|'*7]
    for v in variants:lines.append('|'+CN[v]+'|'+'|'.join(f"{table[v,n]['mean_per_source_s']:.2f}" for n in range(10,17))+'|')
    lines += ['', '同一n内 T/n 只是T的常数缩放，排序完全一致。只有源数相同但位置不同仍不充分，因此这里还固定每一场的坐标、接收半径及空间误差。单个种子不代表整体性能。', '',
              '## 36种历史与新增策略的主比较','', '|策略|有效场数|总时间 秒|秒/源|','|---|---:|---:|---:|']
    for s in sorted(global_rows,key=lambda r:(r['valid']<r['cases'],r['mean_per_source_s'])):
        lines.append(f"|{s['variant']}|{s['valid']}/{s['cases']}|{s['mean_total_s']:.2f}|{s['mean_per_source_s']:.2f}|")
    lines += ['', '## 可视化与逐场数据','',
              '![按源数比较](figures/by_source_count.png)','', '![成本拆分](figures/cost_decomposition.png)','',
              '![全部策略](figures/all_strategies_heatmap.png)','', '![同场景配对](figures/paired_scenes.png)','',
              '- `results/confirm_by_count.csv`：各源数层的均值、标准差、中位数、P95、成本与程序耗时。',
              '- `results/confirm_case_metrics.csv`：每一场的参数、SHA256、总时间及动作摘要哈希。',
              '- `results/main_case_metrics.csv`：全部5040次主比较原始指标。',
              '- `results/*_design.json`：预先生成的种子、场景、策略和随机运行顺序。',
              '- `results/main/`、`results/confirm/`：同场景代表日志与完整可行域证书。', '',
              '## 复现','', '在仓库根目录、已安装融合版依赖的Python环境运行：','', '```text',
              'python output/批扫与清除点实验/run_comparison.py --stage smoke --workers 6',
              'python output/批扫与清除点实验/run_comparison.py --stage main --workers 6',
              'python output/批扫与清除点实验/run_comparison.py --stage confirm --workers 6',
              'python output/批扫与清除点实验/analyze_comparison.py','```','',
              '并发测试的program_time_s含机器负载影响，不能作为严谨的单策略CPU排名。虚拟时间由动作计费，与并发执行速度无关。本轮不宣称官方成绩，不修改当前发布策略，不生成论文。']
    (HERE/'结果分析.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps([dict(variant=v, total_gain=pairs[v]['total_gain_pct'], per_source=table[v,'equal_count_macro']['mean_per_source_s']) for v in variants],indent=2))


if __name__=='__main__':main()
