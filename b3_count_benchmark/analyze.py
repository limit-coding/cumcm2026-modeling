"""Build seven auditable count-specific rankings without changing any policy."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def label(p):
    return f"{p['number']:02d} `{p['policy']}`"


def table(result):
    lines = ['| 均值排名 | 编号 / 策略 | 完成 | 均值 | P95 | P95排名 | 最坏 | 标准差 | 相对01改善 | 胜 / 负01 |',
             '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for p in result['policies']:
        m, v = p['metrics']['average_time_s'], p['vs_frozen']
        lines.append(f"| {p.get('mean_rank', '不合格')} | {label(p)} | {p['passed']}/{p['runs']} | {m['mean']:.2f} | {m['p95']:.2f} | {p.get('p95_rank', '不合格')} | {m['worst']:.2f} | {m['std']:.2f} | {v['improvement_pct']:.2f}% | {v['wins']} / {v['losses']} |")
    return lines


def extra_metrics(rows):
    result = {}
    for policy in sorted({r['policy'] for r in rows}):
        subset = [r for r in rows if r['policy'] == policy]
        passed = [r for r in subset if r['passed']]
        n = len(passed)
        result[policy] = {
            'passed': n, 'runs': len(subset),
            'minimum_s_per_target': min((r['average_time_s'] for r in passed), default=None),
            'fraction_runs_at_most_seconds_per_target': {
                str(t): sum(r['average_time_s'] <= t for r in passed) / len(subset)
                for t in (189, 200, 220, 250, 280)
            },
            'mean_cost_s_per_target': {
                k: sum(r['cost_seconds'][k] / r['total_targets'] for r in passed) / n if n else None
                for k in ('move', 'measure', 'switch', 'optical', 'laser')
            },
        }
    return result


def count_page(n, result, extras, mode):
    by_id = {p['policy']: p for p in result['policies']}
    winner = by_id[result['winners']['mean']]
    p95 = by_id[result['winners']['p95']]
    lines = [f'# {n}个烟雾弹：43种策略榜单', '',
             f"{mode}；每种策略{result['case_count']}局、{result['seed_clusters']}个种子簇。",
             '', '耗时单位：秒/目标，越低越好。主指标为每局总虚拟耗时÷清除目标数，再跨场景等权平均。', '',
             f'均值第一：{label(winner)}；P95第一：{label(p95)}。', '']
    lines += table(result)
    lines += ['', '## 重点策略：区间与前后半复现', '',
              '| 策略 | 改善95%区间 | 前半排名 / 均值 | 后半排名 / 均值 | 整局平均虚拟秒 | 程序平均秒 |',
              '|---|---|---|---|---:|---:|']
    for p in result['policies']:
        if p['number'] not in (1, 2, 3, 41, 42, 43):
            continue
        a, b = p['halves']
        lo, hi = p['vs_frozen']['improvement_ci95_pct']
        lines.append(f"| {label(p)} | [{lo:.2f}%, {hi:.2f}%] | {a.get('mean_rank', '—')} / {a['mean']:.2f} | {b.get('mean_rank', '—')} / {b['mean']:.2f} | {p['metrics']['virtual_time_s']['mean']:.2f} | {p['metrics']['policy_wall_s']['mean']:.2f} |")
    lines += ['', '区间为按种子簇配对bootstrap 10000次；43种候选探索性比较，未作多重比较校正。P95和最坏值只描述本批样本。程序耗时受服务器并发负载影响。', '',
              '## 01与41的成本拆分', '',
              '| 策略 | 移动 | 检测 | 切频 | 光学 | 激光 | ≤189秒/目标的局数占比 |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for name in ('frozen', 'active_b_cost'):
        x = extras[name]
        c = x['mean_cost_s_per_target']
        lines.append(f"| {label(by_id[name])} | " + ' | '.join(f'{c[k]:.2f}' for k in ('move', 'measure', 'switch', 'optical', 'laser')) + f" | {100*x['fraction_runs_at_most_seconds_per_target']['189']:.1f}% |")
    lines += ['', '成本单位均为秒/目标。≤189这一列只描述合成场景中的成绩分布，不能当作官网达到189秒的概率。失败clear尝试已计入成本；完成率表示整局最终是否清除全部目标。', '',
              '27与28若数值相同，应结合轨迹指纹视为并列；自动生成的顺序不代表可区分的优劣。', '']
    return '\n'.join(lines)


def plots(out, results, extras, version):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    counts = list(range(10, 17))
    by_n = {n: {p['number']: p for p in results[n]['policies']} for n in counts}
    with plt.rc_context({'font.family': 'DejaVu Sans', 'font.size': 10}):
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), layout='constrained')
        for number, color, style in ((1, '#737373', '--'), (3, '#e08d22', '-.'), (41, '#16796d', '-')):
            for ax, metric in zip(axes, ('mean', 'p95')):
                ax.plot(counts, [by_n[n][number]['metrics']['average_time_s'][metric] for n in counts],
                        marker='o', label=f"{number:02d} {by_n[10][number]['policy']}", color=color, linestyle=style)
        for ax, title in zip(axes, ('Mean efficiency', 'P95: slower-scenario tail')):
            ax.set(title=title, xlabel='Number of targets', ylabel='Virtual seconds / target', xticks=counts)
            ax.grid(alpha=.2)
            ax.spines[['top', 'right']].set_visible(False)
        axes[0].legend(fontsize=8)
        fig.suptitle(f'Target-count benchmark | 200 paired cases per count | 41-43: {version}\nSynthetic simulator; target geometry is not held fixed across counts', fontsize=12)
        fig.savefig(out/'count_trend.png', dpi=180)
        plt.close(fig)
        order = sorted(by_n[10], key=lambda k: sum(by_n[n][k].get('mean_rank',44) for n in counts))
        ranks = np.array([[by_n[n][k].get('mean_rank',44) for n in counts] for k in order])
        fig, ax = plt.subplots(figsize=(10, 14.5), layout='constrained')
        ax.imshow(ranks, cmap='viridis_r', vmin=1, vmax=43, aspect='auto')
        ax.set(xticks=range(7), xticklabels=counts, yticks=range(43),
               yticklabels=[f"{k:02d} {by_n[10][k]['policy']}" for k in order],
               xlabel='Number of targets', title=f'Mean-rank matrix | 41-43: {version}\nLower is better; equal scores may receive adjacent ranks')
        for i in range(43):
            for j in range(7):
                ax.text(j,i,str(ranks[i,j]),ha='center',va='center',fontsize=8,color='white' if ranks[i,j]>23 else '#202020')
        ax.tick_params(axis='y',labelsize=8)
        fig.savefig(out/'rank_matrix.png',dpi=160)
        plt.close(fig)
        fig, axes = plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
        bottom = np.zeros(7)
        for key, color in (('move','#4788b0'), ('measure','#6aae98'), ('switch','#eab66a'), ('optical','#a797be'), ('laser','#ce7878')):
            vals = np.array([extras[n]['active_b_cost']['mean_cost_s_per_target'][key] for n in counts])
            axes[0].bar(counts,vals,bottom=bottom,label=key,color=color)
            bottom += vals
        axes[0].set(title='41: cost per target',ylabel='Virtual seconds / target',xlabel='Number of targets',xticks=counts)
        axes[0].legend(ncol=3,fontsize=8)
        for number in (1,41):
            axes[1].plot(counts,[by_n[n][number]['metrics']['virtual_time_s']['mean'] for n in counts],marker='o',label=f'Policy {number:02d}')
        axes[1].set(title='Total episode time before division by target count',ylabel='Total virtual seconds / episode',xlabel='Number of targets',xticks=counts)
        axes[1].legend()
        for ax in axes:
            ax.grid(axis='y',alpha=.2); ax.spines[['top','right']].set_visible(False)
        fig.suptitle(f'Synthetic cost decomposition | 41: {version}',fontsize=12)
        fig.savefig(out/'count_costs.png',dpi=180)
        plt.close(fig)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--retrospective',action='store_true')
    parser.add_argument('--current-source',type=Path)
    args=parser.parse_args()
    # Import the reporting implementation captured with these experiments.
    # The shared workspace may advance while the server batch is running.
    frozen_source=(args.source/'source' if args.retrospective else args.source/'n10/source').resolve()
    sys.path.insert(0,str(frozen_source))
    from b3_benchmark.report import summarize
    out=args.out;out.mkdir(parents=True,exist_ok=True)
    results, extras, evidence = {}, {}, {}
    shared_source = None
    shared_recipes = None
    shared_current_source = None
    version_comparison = {}
    if args.retrospective:
        all_rows=read(args.source/'rows.json');manifest=read(args.source/'manifest.json')
        audit=read(args.source/'audit.json')
        assert audit['runs']==audit['passed']==43000 and not audit['failures']
        for name in ('rows.json','manifest.json','audit.json'):
            evidence[name]=hashlib.sha256((args.source/name).read_bytes()).hexdigest()
    for n in range(10,17):
        if args.retrospective:
            rows=[r for r in all_rows if r['total_targets']==n]
            expected=len(rows)//43
            result=summarize(rows,manifest['spec']['recipes'],expected)
        else:
            suite=args.source/f'n{n}'
            manifest=read(suite/'manifest.json'); rows=read(suite/'rows.json')
            audit=read(suite/'audit.json')
            assert audit['runs']==audit['passed']==8600 and not audit['failures']
            assert manifest['spec']['target_count']==n
            assert manifest['spec']['seed_start']==732001 and manifest['spec']['seed_count']==10
            assert len(rows)==8600 and all(r['total_targets']==n for r in rows)
            assert {r['seed'] for r in rows}==set(range(732001,732011))
            assert {r['layout'] for r in rows}=={'uniform','boundary','clustered','minimum_radius'}
            assert {r['error_model'] for r in rows}=={'zero','constant_positive','constant_negative','hashed','smooth'}
            assert set(Counter((r['policy'],r['layout'],r['error_model']) for r in rows).values())=={10}
            if shared_source is None:
                shared_source=manifest['spec']['source_sha256']
                shared_recipes=manifest['spec']['recipes']
            assert manifest['spec']['source_sha256']==shared_source, 'Source changed between count groups'
            assert manifest['spec']['recipes']==shared_recipes, 'Recipes changed between count groups'
            result=summarize(rows,manifest['spec']['recipes'],200)
            assert result==read(suite/'report/leaderboard.json'),'Fresh summary differs from server report'
            for path in (suite/'rows.json',suite/'manifest.json',suite/'audit.json',suite/'case_manifest.json'):
                evidence[str(path.relative_to(args.source))]=hashlib.sha256(path.read_bytes()).hexdigest()
            if args.current_source:
                current_suite=args.current_source/f'n{n}'
                cm=read(current_suite/'manifest.json')
                cr=read(current_suite/'rows.json')
                ca=read(current_suite/'audit.json')
                assert ca['runs']==ca['passed']==800 and not ca['failures']
                assert len(cr)==800 and all(r['total_targets']==n for r in cr)
                for key in ('seed_start','seed_count','layouts','errors','target_count','backend','limits'):
                    assert cm['spec'][key]==manifest['spec'][key], key
                if shared_current_source is None:
                    shared_current_source=cm['spec']['source_sha256']
                assert cm['spec']['source_sha256']==shared_current_source
                assert shared_current_source['b3_policy_lab/active_snapshot.py']=='2f275bdde4e6e6699841658873f19f38336602cecac84e4facd25616bccec333'
                permitted_changes={'b3_policy_lab/active_snapshot.py','b3_policy_lab/catalog.json',
                    'b3_policy_lab/build_bundle.py','b3_policy_lab/build_catalog.py',
                    'b3_policy_lab/run.py','b3_policy_lab/verify.py'}
                assert set(shared_source)==set(shared_current_source)
                assert all(shared_source[k]==shared_current_source[k] for k in shared_source if k not in permitted_changes)
                old_base={r['case']:r for r in rows if r['policy']=='frozen'}
                new_base={r['case']:r for r in cr if r['policy']=='frozen'}
                assert set(old_base)==set(new_base) and len(new_base)==200
                for case, r in new_base.items():
                    for key in ('scenario_sha256','recipe_sha256','trace_sha256','passed','complete',
                                'total_targets','cleared_count','average_time_s','virtual_time_s',
                                'cost_seconds','move_m','measure_count','switch_count','failed_clear_count'):
                        assert r[key]==old_base[case][key], (n,case,key)
                current_recipes={p['id']:p for p in cm['spec']['recipes']}
                assert read(current_suite/'source/b3_policy_lab/catalog.json')[:40]==manifest['spec']['recipes'][:40]
                assert set(current_recipes)=={'frozen','active_b_cost','active_b_balanced','active_b_information'}
                assert current_recipes['frozen']==next(p for p in manifest['spec']['recipes'] if p['id']=='frozen')
                assert summarize(cr,cm['spec']['recipes'],200)==read(current_suite/'report/leaderboard.json')
                old_result=result
                recipes=[current_recipes.get(p['id'],p) for p in manifest['spec']['recipes']]
                rows=[r for r in rows if r['number']<=40]+[r for r in cr if r['number']>=41]
                result=summarize(rows,recipes,200)
                version_comparison[n]={
                    'baseline_repeated_cases':200, 'baseline_identical_traces':200,
                    'old_source_sha256':shared_source['b3_policy_lab/active_snapshot.py'],
                    'current_source_sha256':shared_current_source['b3_policy_lab/active_snapshot.py'],
                    'policies':[
                        dict(number=p['number'],policy=p['policy'],
                             old_mean=next(o for o in old_result['policies'] if o['policy']==p['policy'])['metrics']['average_time_s']['mean'],
                             current_mean=p['metrics']['average_time_s']['mean'],
                             old_p95=next(o for o in old_result['policies'] if o['policy']==p['policy'])['metrics']['average_time_s']['p95'],
                             current_p95=p['metrics']['average_time_s']['p95'])
                        for p in result['policies'] if p['number']>=41]
                }
                for path in (current_suite/'rows.json',current_suite/'manifest.json',current_suite/'audit.json',current_suite/'case_manifest.json'):
                    evidence['current/'+str(path.relative_to(args.current_source))]=hashlib.sha256(path.read_bytes()).hexdigest()
        results[n]=result;extras[n]=extra_metrics(rows)
        save(out/f'n{n}.json',result)
        mode='旧1000局事后按数量分层（各数量样本量不等）' if args.retrospective else ('当前版本：01–40沿用未变算法，41–43使用locked_b_v2，固定数量均衡测评' if args.current_source else '更新前冻结版本：固定数量、均衡布局与误差模型的测评')
        (out/f'N{n}.md').write_text(count_page(n,result,extras[n],mode),encoding='utf-8')
    save(out/'extra_metrics.json',extras)
    save(out/'evidence_sha256.json',evidence)
    if version_comparison:save(out/'version_comparison.json',version_comparison)
    verdict=[]
    if not args.retrospective:
        focus={n:next(p for p in r['policies'] if p['policy']=='active_b_cost') for n,r in results.items()}
        firsts=[n for n,p in focus.items() if p.get('mean_rank')==1]
        p95_firsts=[n for n,p in focus.items() if p.get('p95_rank')==1]
        improvements=[p['vs_frozen']['improvement_pct'] for p in focus.values()]
        a,b=focus[10],focus[16]
        verdict=[f"**41号在{len(firsts)}/7个数量分组均值第一，P95在{len(p95_firsts)}/7组第一。** 各数量相对01的平均改善范围为{min(improvements):.2f}%～{max(improvements):.2f}%。完整排名和稳定性指标见下面七份榜单。", '',
                 f"同一41号，10个目标时平均{a['metrics']['average_time_s']['mean']:.2f}秒/目标，16个时为{b['metrics']['average_time_s']['mean']:.2f}秒/目标；对应整局总虚拟耗时分别是{a['metrics']['virtual_time_s']['mean']:.2f}秒和{b['metrics']['virtual_time_s']['mean']:.2f}秒。数量改变了总成本的分摊，混合不同数量的单局成绩很容易掩盖策略间的差别。", '']
        changing=[f"{n}个目标（前半第{p['halves'][0].get('mean_rank','—')}，后半第{p['halves'][1].get('mean_rank','—')}）"
                  for n,p in focus.items() if p['halves'][0].get('mean_rank')!=p['halves'][1].get('mean_rank')]
        if changing:
            verdict += ['41号的前后半排名在以下组发生变化：'+'、'.join(changing)+'。因此，它与接近候选的小差距不能理解为每一批场景都稳定胜出。', '']
    lines=['# 10～16个烟雾弹分组测评', '',
           '旧批次的事后分组结果；各数量样本量不等，与新均衡测评分开解读。' if args.retrospective else '**43种策略 × 7个数量 × 每数量200局 = 60200局**。每数量使用10个新种子×四布局×五误差模型。所有策略在同一数量下读取完全相同的场景。', '',
           ('**版本：41–43为 `locked_b_v2`（提交 `ba0d9233`），01–40算法未变。** 含新版补测与重复基线，实际累计65800局；本页主榜为60200个配对策略结果。' if args.current_source else '版本：上一轮更新前的冻结快照；与新版结果分开保存。'), '',
           *verdict,
           '| 数量 | 每策略局数 | 平均第一 | 第一的均值 | 第一的P95 | 01均值 | 第一相对01改善 | P95第一 | 最坏值最低 |',
           '|---:|---:|---|---:|---:|---:|---:|---|---|']
    for n, r in results.items():
        by_id={p['policy']:p for p in r['policies']}
        p=by_id[r['winners']['mean']]; m=p['metrics']['average_time_s']
        lines.append(f"| [{n}个完整榜单](N{n}.md) | {r['case_count']} | {label(p)} | {m['mean']:.2f} | {m['p95']:.2f} | {by_id['frozen']['metrics']['average_time_s']['mean']:.2f} | {p['vs_frozen']['improvement_pct']:.2f}% | {label(by_id[r['winners']['p95']])} | {label(by_id[r['winners']['worst']])} |")
    lines += ['', '单位均为秒/目标，越低越好。', '', '## 各数量前六名', '',
              '| 数量 | 第1 | 第2 | 第3 | 第4 | 第5 | 第6 |', '|---:|---|---|---|---|---|---|']
    for n,r in results.items():
        lines.append(f'| {n} | '+' | '.join(f"{p['number']:02d}：{p['metrics']['average_time_s']['mean']:.2f}" for p in r['policies'][:6])+' |')
    lines += ['', '## 01号baseline何时出现约189秒的水平', '',
              '| 数量 | 01本批最低 | 01中位数 | 01 ≤189秒比例 | 41 ≤189秒比例 |',
              '|---:|---:|---:|---:|---:|']
    for n,r in results.items():
        base=next(p for p in r['policies'] if p['policy']=='frozen')
        a=extras[n]['frozen']; b=extras[n]['active_b_cost']
        lines.append(f"| {n} | {a['minimum_s_per_target']:.2f} | {base['metrics']['average_time_s']['median']:.2f} | {100*a['fraction_runs_at_most_seconds_per_target']['189']:.1f}% | {100*b['fraction_runs_at_most_seconds_per_target']['189']:.1f}% |")
    lines += ['', '最低值不是典型表现，比例只描述本批合成场景；0%不表示该数量不可能达到189秒，也不能用本表倒推用户那一局的数量。不同数量下的布局与误差组合权重相同，但官方分布未知。']
    lines += ['', '## 解读与适用范围', '',
              '- 每局总虚拟时间除以目标数才是这里的平均成绩；目标较少时，共享搜索和移动开销可能分摊到更少目标，导致每目标耗时更高。成本拆分与整局总耗时另列，不把除数效应当作全部机制。',
              '- 旧1000场里各数量占比不同，新批次每个数量都是200场。两批混合均值的差异可能来自数量构成变化，应优先比较同数量下的策略成绩。',
              '- 新批次相同种子在不同数量下会改变频道抽样及后续随机数，位置并非严格保持不变；旧批次则由不同种子随机产生不同数量。这是布局、误差权重一致的数量分组比较，不能声称所有差异都由数量单独造成。',
              '- 用户确认官方189秒来自01号baseline，但那局数量未知。它与另一次200～250秒来自不同隐藏场景；除数量外，位置、误差和半径也会影响成绩。应按相同数量、尽可能相同案例进行策略对照。',
              '- 新批次每数量只有10个种子簇，200个组合场景不是200个独立种子。置信区间按种子簇计算，跨策略与数量的排名是探索性比较，没有多重比较校正。少量均值差异和P95差异不代表已证明的显著优劣。',
              '- 按种子簇分前后两半报告，新批次每半100局，旧分组的两半样本量见各数量详情；同一批没有调参或淘汰弱策略。旧数据单独报告，不与新批次混合排名。',
              '- 完成率以整局清除全部目标、正常退出和核账通过为准。网格策略允许出现计入成本的失败clear尝试，失败尝试不等于整局未完成。',
              ('- 01–40使用原冻结算法，41–43使用补测冻结的locked_b_v2；原v2模拟器和计费规则未变。' if args.current_source else '- 运行使用之前冻结的43个配方与原v2模拟器。')+'完整策略动作日志留在服务器；证据包包含逐场指标、场景、源码及核验结果。', '']
    if not args.retrospective:
        lines += ['', '## 版本与复测核对', '']
        if args.current_source:
            lines += ['本页对应提交 `ba0d9233` 中的 `locked_b_v2`（41–43源码SHA-256：`2f275bdde4e6e6699841658873f19f38336602cecac84e4facd25616bccec333`）。最初60200局锁定的是上一轮旧版；仓库在执行期间更新后，另外补跑新版41–43与01，共5600局。所有65800局都单独保留并完成动作重放核验。', '',
                      '01–40的配方与实际算法未变；重复运行的1400局01号，其场景哈希、逐动作轨迹、清除结果和虚拟计账全部与旧批次一致。当前43策略榜取原01–40与实测新版41–43，仍是每数量200个完全配对的场景，没有将旧41–43成绩当作新版成绩。', '',
                      '[更新前版本的均衡榜单](旧版对照/README.md)；[新旧41–43的逐数量指标对照](version_comparison.json)。实际程序墙钟耗时受两批不同并发工作负载影响，仅作观测记录。']
            lines += ['', '## 下载与复核', '',
                      '[核验汇总](validation.json)；[逐场指标、场景、冻结源码与复现工具下载包](https://github.com/limit-coding/cumcm2026-modeling/raw/refs/heads/main/第三问Policy体验/Benchmark按数量/Benchmark_10到16个_每组200局.zip)。包内 `reproduce/` 可重新生成榜单。', '',
                      '完整批量动作日志留在3090服务器，未装入下载包：旧版位于 `/mnt/sdg/lc/home/b3-policy-benchmark-yisjGw/runs/count_balanced_200/n<数量>/runs/`；新版位于 `/mnt/sdg/lc/home/b3-count-current-oVeGCu/runs/n<数量>/runs/`。按策略ID和案例名可定位 `trace.json.gz`。189秒示例的两局完整日志已随包附带。']
        else:
            lines += ['本页使用上一轮旧版快照 `8fb4db89627bb74f69e0c15d6760a1d754c3a318010978de420e669637058d36`。41–43随后在提交 `ba0d9233` 更新；本页不能冒充新版成绩。']
        ref_prefix='' if args.current_source else '../'
        lines += ['', '![均值和P95随数量变化](count_trend.png)', '', '![41号成本拆分与整局耗时](count_costs.png)', '',
                  '[全部43种策略的排名矩阵](rank_matrix.png)', '', f'[旧1000局的分组结果]({ref_prefix}previous/README.md)', '',
                  f'[01号接近189秒的独立复现实例]({ref_prefix}189秒复现实例/README.md)：13个目标的合成场景；01号189.09秒/目标，旧41号165.14秒/目标。场景与两局完整日志另存，不进入新榜单。', '']
        plots(out,results,extras,'locked_b_v2' if args.current_source else 'previous snapshot')
    (out/'README.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({n:r['winners'] for n,r in results.items()}))


if __name__=='__main__':
    main()
