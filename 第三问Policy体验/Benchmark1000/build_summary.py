"""Format existing audited results; no policy reruns or changes to measurements."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
r=json.loads((HERE/'leaderboard.json').read_text(encoding='utf-8'))
ps=r['policies'];by={p['policy']:p for p in ps}

# Combine exactly coincident points and separate close labels without moving data.
groups={}
for p in ps[:12]:
    s=p['metrics']['average_time_s']
    groups.setdefault((s['mean'],s['p95']),[]).append(p['number'])
with plt.rc_context({'font.family':'DejaVu Sans','font.size':11}):
    fig,ax=plt.subplots(figsize=(11,6),layout='constrained')
    for point,nums in groups.items():
        ax.scatter(*point,s=48,color='#299777' if nums[0]>=41 else '#477db1')
        offset={2:(-22,-15),3:(8,9),27:(-65,-12),41:(-8,-18)}.get(nums[0],(6,6))
        ax.annotate(' / '.join(f'{n:02d}' for n in nums),point,xytext=offset,textcoords='offset points')
    ax.set_xlabel('Mean virtual seconds / target');ax.set_ylabel('P95 virtual seconds / target')
    ax.set_title('Top 12: efficiency and tail stability\nLabels are launcher numbers; bottom-left is better',loc='left',pad=12)
    ax.grid(alpha=.18);ax.spines[['top','right']].set_visible(False)
    fig.savefig(HERE/'efficiency_stability.png',dpi=160);plt.close(fig)

lines=['# 第三问：1000场测评结论','',
'**建议先去官方复验41号 `active_b_cost`，保留01号 `frozen` 作对照；03号 `frozen_schedule_gain` 是计算开销较小的备选。**', '',
'本次在你的3090服务器用32个CPU进程，完成了 **43种策略（主策略+42个备选）×1000个相同场景=43000局**。每种策略都清除了13300个目标，共571900个；全部43000局完整通过，6283003个动作经重新重放和计账核验一致。主批量耗时约73.4分钟，另有预检、核验和出报告时间。', '',
'## 效率与尾部稳定性', '',
'单位均为**秒/目标**：先取每局总虚拟时间÷已清除目标数，再跨1000个场景统计。P95衡量较慢场景的尾部耗时，不是单个目标首次发现到清除的等待时间。', '',
'| 均值名次 | 入口编号 / Policy | 平均 | P95 | 最坏 | 相对01改善 | 胜01局数 |',
'|---|---|---:|---:|---:|---:|---:|']
for p in ps[:6]:
    s=p['metrics']['average_time_s'];v=p['vs_frozen']
    lines.append(f"| {p['mean_rank']} | {p['number']:02d} `{p['policy']}` | {s['mean']:.2f} | {s['p95']:.2f} | {s['worst']:.2f} | {v['improvement_pct']:.2f}% | {v['wins']}/1000 |")
lines += ['', '**41号在本批平均、P95和最坏值三个指标都最好。** 平均比01少10.37秒/目标，改善4.28%；50个种子簇配对bootstrap的95%区间为 **3.88%–4.69%**。它在863场更快、137场更慢，没有平局。', '',
'它不是每局必胜：最坏相对退步出现在 `731002_minimum_radius_constant_positive`，41为341.77秒/目标，01为317.72，退步24.05秒/目标；本批最大的相对百分比退步为9.12%（与最大绝对退步未必同一场）。', '',
'41号采用动态测向位置、多个目标的测量组合和受限绕行，按未来行动成本选择；额外的信息奖励权重为0。相对01，每目标平均少花8.17秒移动、2.09秒检测、0.11秒切频，清除固定动作成本相同。', '',
'**“标准差最小”不是同一个答案。** 34号 `history_flexible` 的标准差最低，为37.73秒，但均值292.21秒、P95 353.56秒，比01平均慢约20.6%。它波动较小，却不是本次效率与尾部兼顾的首选。', '',
'## 前后各500场的复现', '',
'| 方案 | 前500改善 | 后500改善 | 前/后均值名次 |',
'|---|---:|---:|---|']
for name in ['active_b_cost','active_b_balanced','active_b_information','frozen_schedule_rollout','frozen_schedule_gain']:
    p=by[name];a,b=p['halves']
    lines.append(f"| {p['number']:02d} `{name}` | {a['improvement_pct']:.2f}% | {b['improvement_pct']:.2f}% | {a['mean_rank']} / {b['mean_rank']} |")
lines += ['', '41号的平均优势在两半都出现，四种布局和五种误差模型下也都平均快于01。这里是固定候选的分半复现检查，没有在500场后换参数。', '',
'## 到官方模拟器怎么选', '',
'1. **先试41和01。** 对照不同案例下的清除完整性、虚拟平均耗时和程序实际耗时。41的虚拟耗时更好，但计算更重：本次服务器平均约8.92秒/局，01约1.19秒/局。它们是并发服务器上的观测，不是Windows运行时间保证。',
'2. **再考虑03作为轻量备选。** 03和02均值只有约0.06秒/目标的差别；本次程序平均耗时分别约0.83秒和10.03秒。03仅换定位选点，平均收益约1.20%，但不是所有布局都改善。',
'3. **42、43可保留作相近候选。** 42只比41平均慢0.58秒/目标，43慢1.46秒；一两局官方体验不足以判断这种小差距。',
'4. **逐频道PDF方案本轮不作为优先升级对象。** 04–12的平均约1118–1221秒/目标，大幅慢于主策略；均可完成清除，主要问题是任务效率。九点网格13/14约436–439秒/目标，也保留作基线而非优先替换。', '',
'每次在官方界面重新开始问题3演练，再双击 `第三问Policy体验/Windows/41_active_b_cost.cmd` 等对应入口。记录案例编码、清除数量/官方总数和耗时。若官方无法复用同一案例，先积累多局，不将两种策略在不同案例的一次时间差直接解释为改善。现有43个脚本的算法和配方不需要改。', '',
'## 结果适用范围', '',
'- 全部候选都1000/1000通过，说明本批没有区分出清除可靠性的差距，不代表所有可能场景零失败。',
'- 场景为50个新种子×四布局×五误差模型；每布局250场、每误差模型200场。置信区间按50个种子簇处理，不把1000场当作1000个独立种子。43候选属于探索性比较，未作多重比较校正。',
'- 这些是自建v2成绩。你官方观察的180–280秒属于不同隐藏案例，不可据此直接校准本榜或保证官网也提高4.28%。',
'- 九点网格13/14分别有37607/37669次失败clear尝试，均计入耗时，最终全部清除；其余41个策略均为零失败clear。这些尝试不等于整局失败。',
'- 27与28虽然参数不同，本批1000场动作轨迹完全相同，应作为并列成绩看待。其余相近成绩的排序也不代表显著优劣。', '',
'## 查看与复核', '',
'- [全部43种效率榜及分层结果](Benchmark.md)',
'- [按P95排序的稳定性榜](稳定性榜.md)',
'- [效率与尾部对比图](efficiency_stability.png)、[全部43种图](leaderboard.png)',
'- [全部指标JSON](leaderboard.json)、[额外成本分析](additional_analysis.json)',
'- [全量核验结果](audit.json)、[运行环境与配方](manifest.json)、[HTTP等价预检](pilot_equivalence.json)',
'- [完整证据包](Benchmark1000_完整证据.zip)：含43000条逐场指标、1000个场景、冻结源码、原报告和完整性记录；解压后完整原始结构在 `runs/paired_1000/`。', '',
'全部压缩动作日志仍保留在服务器 `/mnt/sdg/lc/home/b3-policy-benchmark-yisjGw/runs/paired_1000/runs/`。下载包省去了这些较大的逐动作日志；需要复查具体案例时，按Policy与案例名取对应 `trace.json.gz`。', '',
'展示图只调整重叠标签，没有更改测量值；构建脚本为 `build_summary.py`。`Benchmark.md` 内的 `../` 证据路径以压缩包中原始 `report/` 目录为参照。', '']
(HERE/'README.md').write_text('\n'.join(lines),encoding='utf-8')
stability=['# 按P95排序的稳定性榜', '', '43种策略均1000/1000完整通过。下表按跨场景P95排序；mean、P95、worst、std单位均为秒/目标。标准差单独最小的是34号，但它整体更慢。', '',
'| P95名次 | 编号 / Policy | mean | P95 | worst | std | 对01最大绝对退步 |', '|---|---|---:|---:|---:|---:|---:|']
for p in sorted(ps,key=lambda p:p['metrics']['average_time_s']['p95']):
    s=p['metrics']['average_time_s']
    stability.append(f"| {p['p95_rank']} | {p['number']:02d} `{p['policy']}` | {s['mean']:.2f} | {s['p95']:.2f} | {s['worst']:.2f} | {s['std']:.2f} | {p['vs_frozen']['worst_regression_s']:.2f} |")
stability += ['', '最大绝对退步按同一场景逐场相减后取最大值，不是两个策略worst值相减。27与28本批完全同轨迹，名次相邻但成绩并列；样本排序不等于显著性检验。', '']
(HERE/'稳定性榜.md').write_text('\n'.join(stability),encoding='utf-8')
