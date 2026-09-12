"""Read audited v2 rows and write count-specific leaderboards."""
import argparse
from collections import defaultdict, Counter
import json
from pathlib import Path
import numpy as np

def write_json(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')

def paired(rows,base):
    groups=defaultdict(list);ds=[]
    for r in rows:
        d=r['average_time_s']-base[r['case']]['average_time_s']
        groups[r['seed']].append(d);ds.append(d)
    blocks=np.array([np.mean(x) for x in groups.values()])
    rng=np.random.default_rng(817223)
    boot=blocks[rng.integers(0,len(blocks),(10000,len(blocks)))].mean(axis=1)
    return dict(paired_delta_s=float(np.mean(ds)),ci95_delta_s=np.percentile(boot,[2.5,97.5]).tolist(),
                win_rate=float(np.mean(np.array(ds)<-1e-6)),tie_rate=float(np.mean(np.abs(ds)<=1e-6)),
                independent_seed_families=len(blocks))

def build(suite):
    rows=json.loads((suite/'rows.json').read_text())
    audit=json.loads((suite/'audit.json').read_text())
    manifest=json.loads((suite/'manifest.json').read_text());spec=manifest['spec']
    assert audit['runs']==audit['passed']==len(rows),'Complete replay audit required'
    recipes={r['id']:r for r in spec['recipes']};cases=json.loads((suite/'case_manifest.json').read_text())
    assert len(rows)==len(recipes)*len(cases)
    assert len({(r['policy'],r['case']) for r in rows})==len(rows)
    assert all(r['count']==r['total_targets']==spec['count'] and r['scenario_sha256']==cases[r['case']] for r in rows)
    base={r['case']:r for r in rows if r['number']==1}
    groups={p:[r for r in rows if r['policy']==p] for p in recipes}
    summary=[]
    for p,rs in groups.items():
        assert len(rs)==len(cases) and len({r['case'] for r in rs})==len(cases)
        good=all(r['passed'] for r in rs)
        s=dict(policy=p,number=recipes[p]['number'],title=recipes[p]['title'],cases=len(rs),
               full_clear=sum(r['clearance_rate']==1 for r in rs),passed=sum(r['passed'] for r in rs),eligible=good,
               stop_reasons=dict(Counter(r['stop_reason'] for r in rs)),
               failures=[dict(case=r['case'],stop_reason=r['stop_reason'],cleared_count=r['cleared_count']) for r in rs if not r['passed']],
               max_inclusion_violation_m=max(r['max_inclusion_violation_m'] for r in rs),
               optimization_errors=sum(r.get('optimization_errors') or 0 for r in rs),
               mean_policy_wall_s=float(np.mean([r['policy_wall_s'] for r in rs])))
        if good:
            times=[r['average_time_s'] for r in rs]
            s.update(mean_s=float(np.mean(times)),median_s=float(np.median(times)),p95_s=float(np.percentile(times,95)),
                     worst_s=max(times),std_s=float(np.std(times)),mean_total_s=float(np.mean([r['virtual_time_s'] for r in rs])),
                     mean_last_clear_s=float(np.mean([r['last_clear_time_s'] for r in rs])),
                     mean_confirmation_s=float(np.mean([r['post_last_clear_s'] for r in rs])),
                     mean_cost_seconds={k:float(np.mean([r['cost_seconds'][k] for r in rs])) for k in rs[0]['cost_seconds']},
                     mean_measure_count=float(np.mean([r['measure_count'] for r in rs])),mean_scan_count=float(np.mean([r['scan_count'] for r in rs])),
                     mean_failed_clear_count=float(np.mean([r['failed_clear_count'] for r in rs])))
            if base and all(r['passed'] for r in base.values()):s.update(paired(rs,base))
        summary.append(s)
    summary.sort(key=lambda r:(not r['eligible'],r.get('mean_s',float('inf')),r['number']))
    rank=0
    for s in summary:
        if s['eligible']:rank+=1;s['rank']=rank
        else:s['rank']=None
    out=suite/'report';out.mkdir(exist_ok=True)
    report=dict(count=spec['count'],cases_per_policy=len(cases),policies=len(recipes),runs=len(rows),
                backend='user_v2_directional',source='synthetic_not_official',audit=audit,summary=summary,
                failed_episodes=sum(not r['passed'] for r in rows),max_truth_exclusion_m=max(r['max_inclusion_violation_m'] for r in rows))
    write_json(out/'leaderboard.json',report)
    lines=[f'# 第四问：{spec["count"]} 个目标的 41 Policy 榜单','',
           f'每策略 {len(cases)} 场，合计 {len(rows):,} 局。使用用户自建 v2 模拟器及原有第四问定向接收层；各策略使用相同场景文件。', '',
           '**单位：完整虚拟秒/个，越低越好。** 只有全部场景完整清除、合法退出、计时和动作重放通过的策略有排名。确认无遗漏的尾段已计入完整耗时。', '',
           '编号与第三问独立。01 为当前锁定主策略；02=A、03=仅成对排序、04=仅共享筛选、05=仅正观测评分、06=B覆盖优化、07=AB；08～40 为去重后的历史配置，41 为代码默认配置。', '',
           '| 排名 | 编号 | Policy | 均值 秒/个 | P95 | 最坏 | 合格局数 | 相对01差值 | 差值95%区间 |',
           '|---:|---:|---|---:|---:|---:|---:|---:|---|']
    for s in summary:
        if s['eligible']:
            delta=f"{s['paired_delta_s']:+.2f}" if 'paired_delta_s' in s else '—'
            ci='[{:+.2f}, {:+.2f}]'.format(*s['ci95_delta_s']) if 'ci95_delta_s' in s else '—'
            lines.append(f"| {s['rank']} | {s['number']:02d} | {s['title']} | {s['mean_s']:.2f} | {s['p95_s']:.2f} | {s['worst_s']:.2f} | {s['passed']}/{s['cases']} | {delta} | {ci} |")
        else:lines.append(f"| 不合格 | {s['number']:02d} | {s['title']} | — | — | — | {s['passed']}/{s['cases']} | — | — |")
    lines += ['', '差值=该策略−01；负数表示更快。区间按种子场景族配对 bootstrap，五种误差场整块保留。41 候选为探索性比较，未作多重比较校正；均值第一不代表稳定或普遍最优。', '',
              '## 主要策略的成本拆解', '',
              '| 编号 | 整局均值 秒 | 最后清除时间 秒 | 确认尾段 秒 | 移动 秒 | 检测 秒 | 切频 秒 | 光学+激光 秒 | 程序均值 秒 |',
              '|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    shortlist={s['number'] for s in summary[:5]}|{1,2,6,7}
    for s in summary:
        if s['number'] not in shortlist or not s['eligible']:continue
        c=s['mean_cost_seconds']
        lines.append(f"| {s['number']:02d} | {s['mean_total_s']:.2f} | {s['mean_last_clear_s']:.2f} | {s['mean_confirmation_s']:.2f} | {c['move']:.2f} | {c['measure']:.2f} | {c['switch']:.2f} | {c['optical']+c['laser']:.2f} | {s['mean_policy_wall_s']:.3f} |")
    lines += ['', f"核验：{audit['passed']:,}/{audit['runs']:,} 局重放通过，{audit['actions_replayed']:,} 个接受动作逐条一致，{audit['coverage_mutations_rebuilt']:,} 次覆盖变更独立重建通过。", '',
              '本批为 4 布局×4 朝向模式×5 误差场，共16个独立种子场景族、80场。10～16个为嵌套子场景，已有目标条件保持固定，策略不知道真实数量。布局分布不是官方分布，不能直接与官方189等单场成绩相比。', '',
              '完整指标与失败原因：[leaderboard.json](leaderboard.json)；逐场汇总：[rows.json](../rows.json)；配方与环境：[manifest.json](../manifest.json)。', '']
    (out/'Benchmark.md').write_text('\n'.join(lines))
    print('REPORT',spec['count'],[(s['number'],round(s['mean_s'],2)) for s in summary[:5] if s['eligible']],flush=True)
    return report

def combined(root):
    reports=[json.loads((root/f'n{n}/report/leaderboard.json').read_text()) for n in range(10,17)]
    assert all(r['policies']==41 and r['cases_per_policy']==80 for r in reports)
    matrix=defaultdict(dict)
    for r in reports:
        for s in r['summary']:matrix[s['number']][r['count']]=s
    macro=[]
    for number,items in matrix.items():
        eligible=all(s['eligible'] for s in items.values())
        row=dict(number=number,title=items[10]['title'],policy=items[10]['policy'],eligible=eligible,
                 mean_s_by_count={n:s.get('mean_s') for n,s in items.items()},rank_by_count={n:s['rank'] for n,s in items.items()})
        if eligible:
            row.update(macro_mean_s=float(np.mean([s['mean_s'] for s in items.values()])),
                       worst_count_delta_s=max(s['paired_delta_s'] for s in items.values()))
        macro.append(row)
    macro.sort(key=lambda r:(not r['eligible'],r.get('macro_mean_s',float('inf'))))
    out=root/'report';out.mkdir(exist_ok=True)
    write_json(out/'comparison.json',dict(counts=reports,macro=macro))
    lines=['# 第四问 v2：10～16 个目标分数量 Benchmark', '',
           '**已运行41个候选，每数量80场，合计22,960局。** 使用用户原有自建v2和第四问定向接收层。所有策略读取相同的配对场景，参数保持冻结。', '',
           '单位均为**完整虚拟秒/个，越低越好**；包括最后清除之后的确认搜索。数量是评估器分组条件，不作为策略输入。以下是本批均值名次，不是跨场景的最优保证。', '',
           '| 目标数 | 第1名 | 第2名 | 第3名 | 当前01基线 | 冠军相对01变化 |', '|---:|---|---|---|---:|---:|']
    for r in reports:
        best=[s for s in r['summary'] if s['eligible']][:3];base=next(s for s in r['summary'] if s['number']==1)
        assert len(best)==3 and base['eligible']
        fields=[f"{s['number']:02d}：{s['mean_s']:.2f}" for s in best]
        lines.append('| '+str(r['count'])+' | '+' | '.join(fields)+f" | {base['mean_s']:.2f} | {100*best[0]['paired_delta_s']/base['mean_s']:+.2f}% |")
    lines += ['', '## 冠军配方', '']
    winner_numbers=sorted({r['summary'][0]['number'] for r in reports})
    manifest=json.loads((root/'n10/manifest.json').read_text())
    recipes={r['number']:r for r in manifest['spec']['recipes']};base_cfg=recipes[1]['config']
    for n in winner_numbers:
        r=recipes[n];delta={k:v for k,v in r['config'].items() if base_cfg[k]!=v}
        lines.append(f"- **{n:02d} {r['title']}**：相对01参数变化 `{json.dumps(delta,ensure_ascii=False,sort_keys=True)}`；原型 `{r.get('variant','baseline controller')}`。")
    lines += ['', '## 每个数量的完整41策略榜单', '']
    for n in range(10,17):lines.append(f'- [{n}个目标：完整榜单、P95、置信区间和成本拆解](../n{n}/report/Benchmark.md)')
    lines += ['', '## 全部策略均值矩阵', '',
              '按10～16七组等权宏平均排序；括号内为该数量的名次。不合格策略保留但不计算宏平均名次。', '',
              '| 编号 | Policy | N=10 | N=11 | N=12 | N=13 | N=14 | N=15 | N=16 | 等权宏均值 |',
              '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for m in macro:
        cells=[f"{m['mean_s_by_count'][n]:.2f} ({m['rank_by_count'][n]})" if m['mean_s_by_count'][n] is not None else '不合格' for n in range(10,17)]
        score=f"{m['macro_mean_s']:.2f}" if m['eligible'] else '—'
        lines.append(f"| {m['number']:02d} | {m['title']} | "+' | '.join(cells)+f' | {score} |')
    runs=sum(r['runs'] for r in reports);passed=sum(r['audit']['passed'] for r in reports);failed=sum(r['failed_episodes'] for r in reports)
    lines += ['', '## 口径与核验', '',
              f'- {runs:,} 局全部保留；策略不合格局数 {failed}；动作重放核验 {passed:,}/{runs:,} 通过。',
              f"- 重放 {sum(r['audit']['actions_replayed'] for r in reports):,} 个接受动作，独立重建 {sum(r['audit']['coverage_mutations_rebuilt'] for r in reports):,} 次覆盖节点变更。",
              '- 每数量80场是16个种子场景族×5种误差场，不能视为80个独立种子。配对区间按场景族计算；41路探索性筛选没有做多重比较校正，应通过新的独立样本确认最终推荐。',
              '- 10～16共用嵌套目标几何、频道、半径、朝向及误差场；每个场景都有全向与定向目标。16个清满上界可提前结束确认；其余数量仍须完成覆盖条件。',
              '- 历史训练榜和此前4策略轻量后端成绩未混入本批，也不与官方189或220～250等单场观测直接比较。',
              '- 第三问41号主动感知B与本表编号及第四问覆盖优化B无关。本批没有实现方案中尚未开发的10个新方向。', '',
              '机器可读汇总：[comparison.json](comparison.json)。源码、环境、配方和场景哈希见每组 manifest；压缩逐动作日志保留在服务器原运行目录。', '',
              '![主要策略随目标数量的完整耗时](comparison.png)', '']
    (out/'Benchmark总览.md').write_text('\n'.join(lines))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(9,5),layout='constrained')
    selected=sorted(set(winner_numbers)|{1,2,6,7})
    for number in selected:
        ax.plot(range(10,17),[matrix[number][n]['mean_s'] for n in range(10,17)],marker='o',label=f'Policy {number:02d}')
    ax.set(title='Q4 / user v2: 80 paired scenes per count',xlabel='Hidden target count',ylabel='Complete virtual seconds per target')
    ax.grid(alpha=.2);ax.legend();fig.savefig(out/'comparison.png',dpi=180)
    print('COMBINED_COMPLETE',runs,failed,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('path',type=Path);p.add_argument('--combined',action='store_true');a=p.parse_args()
    if a.combined:combined(a.path)
    else:build(a.path)
