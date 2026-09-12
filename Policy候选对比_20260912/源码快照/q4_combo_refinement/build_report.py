"""Generate a standalone Markdown report and exportable scientific figure."""
import json
import os
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from q4_combo_refinement.analyze import comparison, case

OUT = ROOT / 'output/第四问Combo优化'
stats = json.loads((OUT/'statistics.json').read_text())
audit = json.loads((OUT/'audit.json').read_text())
selection = json.loads((OUT/'selection.json').read_text())
winner = selection['winner']
labels = {'baseline': 'Baseline', 'ab': '07 AB', 'combo': 'GitHub Combo', 'fraction35': 'Combo35'}
rows = json.loads((OUT/'holdout/results.json').read_text())
stress = json.loads((OUT/'stress/results.json').read_text())
h, s = stats['holdout'][winner], stats['stress'][winner]

plt.rcParams.update({'font.family': 'Arial Unicode MS', 'axes.unicode_minus': False,
                     'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.8), gridspec_kw={'width_ratios': [1.25, 1]})
colors = ['#8996a3', '#bf913f', '#277292', '#236c4e']
counts = np.arange(10, 17)
for key, color in zip(labels, colors):
    axes[0].plot(counts, [stats['holdout']['by_count'][str(n)][key]['mean_s'] for n in counts],
                 marker='o', label=labels[key], color=color, lw=2)
axes[0].set(xlabel='目标数量', ylabel='完整虚拟耗时 / 目标数（秒）', title='350 张留出地图 · 四策略配对均值')
axes[0].legend(frameon=False)
axes[0].grid(alpha=.18)
for i, n in enumerate(counts):
    r = stats['holdout']['by_count'][str(n)][winner]
    d, (lo, hi) = r['delta_s'], r['delta_ci95']
    axes[1].errorbar(d, n, xerr=[[d-lo], [hi-d]], fmt='o', capsize=4,
                     color='#236c4e' if d<0 else '#b85242')
axes[1].axvline(0, color='#889099', linestyle='--', lw=1)
axes[1].set(xlabel='Combo35 − 原 Combo（秒/目标）', ylabel='目标数量',
            yticks=counts, title='负值更快 · 每数量 50 张地图 / 95% 区间')
axes[1].grid(axis='x', alpha=.18)
fig.text(.5, .015, '总体配对差 −2.53 秒/目标（95% CI −4.15～−0.88）；16 目标组与压力集均值退化。',
         ha='center', fontsize=10, color='#5b6570')
fig.tight_layout(rect=[0, .05, 1, 1])
for ext in ['png', 'svg']:
    fig.savefig(OUT/f'独立验证对比.{ext}', dpi=180, bbox_inches='tight')
plt.close(fig)

def table(headers, data):
    return '\n'.join(['| '+' | '.join(headers)+' |', '| '+' | '.join(['---']*len(headers))+' |'] +
                     ['| '+' | '.join(map(str, row))+' |' for row in data])

performance = table(['策略', '均值 秒/目标', '全部完成', '相对 Baseline'], [
    [labels[k], f"{stats['holdout'][k]['mean_s']:.2f}", '350/350',
     f"{(1-stats['holdout'][k]['mean_s']/stats['holdout']['baseline']['mean_s'])*100:.2f}%"] for k in labels])
by_count = table(['数量', 'Baseline', '07 AB', '原 Combo', 'Combo35', '优化版−Combo'], [
    [n]+[f"{stats['holdout']['by_count'][str(n)][k]['mean_s']:.2f}" for k in labels]+
    [f"{stats['holdout']['by_count'][str(n)][winner]['delta_s']:+.2f}"] for n in counts])
ablations = table(['移除的机制', '相对完整 Combo 的增量 秒/目标', '解释'], [
    ['一步定位后重新调度', f"{stats['pilot']['blocking']['delta_s']:+.3f}", '保留精确清除点与其他机制，只改回持续定位当前目标'],
    ['发现总数达到16时停止未知源搜索', f"{stats['pilot']['no_count']['delta_s']:+.3f}", '10和13目标组完全无变化；16目标组 +20.568'],
    ['精确最近安全清除点', f"{stats['pilot']['no_exact']['delta_s']:+.3f}", '即时路程最短有局部收益，但不保证全程最短'],
    ['搜索点剪枝', f"{stats['pilot']['no_prune']['delta_s']:+.3f}", '72场逐动作哈希全部不变；本分布未观察到收益']])
candidate_table = table(['开发候选', '增量 秒/目标', '开发集完成'], [
    [c['policy'], f"{c['delta_s']:+.3f}", f"{c['passed']}/{c['cases']}"]
    for c in sorted(selection['candidates'], key=lambda c:c['mean_s'])])
base = {case(r):r for r in stress if r['policy']=='combo'}
worst = max((r for r in stress if r['policy']==winner), key=lambda r:r['per_target_s']-base[case(r)]['per_target_s'])
old = base[case(worst)]
replay_links = []
for key, title in [('github', '原Combo最差案例回放'), ('github_plus', 'Combo35同场景回放')]:
    for folder in sorted((ROOT/'output/第四问Policy体验').glob(f'*_{key}_seed943003_n16'), reverse=True):
        summary = json.loads((folder/'summary.json').read_text())
        expected = old['total_s'] if key == 'github' else worst['total_s']
        if abs(summary['evaluation']['virtual_time_s'] - expected) < 1e-8:
            replay_links.append(f'[{title}]({os.path.relpath(folder/"replay.html", OUT)})')
            break
total = sum(a['cases'] for a in audit.values())
actions = sum(a['actions'] for a in audit.values())

report = f'''# 第四问：Combo 优势解释与 Combo35 优化验证

结论：原 Combo 的有效优势主要是滚动定位调度，以及观察到 16 个源后的未知源搜索停止。
在此基础上，将双探测分割比例从 0.40 调为 0.35，独立均匀地图上的平均耗时再降低 **{h['improvement_pct']:.2f}%**。
这是平均效率优化候选：**16目标组变慢，压力集存在明显坏例，不应宣称全面优于原 Combo**。
原三个入口保留，新增 `启动第四问_Combo35优化版.command`。

## 1. 版本对应与历史证据

本报告将用户所说的“07A”对应到现有启动器的 **07 AB 联合评分与覆盖优化**：代码类 `prototype.AB`，同时含 A 联合状态评分和 B 连续覆盖修改。
Baseline 使用锁定 Config（其 `policy` 字段实际是 `adaptive`），不是把该字段另改为 `baseline`。
GitHub Combo 对应 `Research4(research_variant='q4_combo')`，不等同于已有的 `q4_action`。
本次使用本地已保存的 GitHub 迁移代码，未声称对上游新提交进行了比较。

已有独立历史实验共 2,100 局，每策略 700 局：Baseline 474.000、07 AB 470.622、Combo 463.126 秒/目标；全部完成。
原 Combo 比 Baseline 快约 2.29%，比 07 AB 快约 1.59%。
按每局完整费用分解，Combo 比 Baseline 平均减少移动 131.18 秒、测量 16.17 秒、切换约0.71秒、光学约0.44秒；总节省约148.50秒，移动占约88.3%。
这些“每局秒数”与“每目标秒数”的分母不同，不应混加。

历史代码哈希已核对；本次评测所用冻结 `controller4.py`、`geometry4.py` 与历史实验的活动版本逐字节一致。
这排除了拿改过的 Baseline 作对照的问题。历史结果没有被改写。

## 2. 为什么 Combo 更好：消融而非名称推断

开发集：24个新种子族941200～941223；每种子10、13、16个目标，共72张配对地图。
为了单独考察调度，`blocking` 仍保留 Combo 的精确清除点、计数与剪枝，只把同一目标连续处理至完成。
重构的 `identity` 在72场中与原 Combo **逐动作哈希完全一致**。

{ablations}

**滚动调度**让每次成对探测或光学尝试后重新比较搜索点和已知目标，可以利用新的候选区和当前位置，减少对当前目标的持续追逐。成对探测仍保持原子性；只有两次均静默才作距离裁剪。

**16源上界**属于公开问题条件。只有 `len(known)+len(cleared)==16` 才清空未知频道；真实目标数量从未输入控制器。10～15个目标仍需完整连续覆盖证书来证实没有遗漏。
原控制器只有“已清除16个”的最终停止，而 Combo 可以在“已发现16个、尚未清完”时提前撤掉未知源搜索任务。这解释了16目标组的额外优势。

**精确最近清除点**是在所有候选顶点的19.8米圆交集中选距离当前位置最近的点。它减少当前段移动，但后续路由会变化，不能据此推导整场必然更快。

**剪枝**在这些双环开发地图上是未触发有效行为改变的开关。不能把 Combo 的测得收益归给它，也不能从这72场推断所有布局上都无效。

07 AB 的 A 对接收可行性作启发式评分，B 尝试删除/移动搜索点并重建连续覆盖。
它们解决的是探测排序和搜索网格冗余；Combo 则直接改动反复发生的定位与调度过程。
历史实验每局程序墙钟均值约为 Baseline 0.282秒、07 AB 2.319秒、Combo 0.373秒；AB的评分与几何重建更贵。
这只是同批执行的开销现象，墙钟时间不计入虚拟成绩，也不能将并发环境中的耗时当作通用性能承诺。
消融为逐个移除，各机制存在交互，增量不可简单相加。

## 3. 实际优化：有几何检查的0.35分割

设候选多边形沿最近方位锚点轴的范围为 `[xmin,xmax]`，双探测横截面为
`cut = xmin + fraction * (xmax - xmin)`。
原 Combo 用0.40；Combo35用0.35，使探测截面向锚点靠近候选轴向长度的5%。
若轴向长度约1500米，这相当于约75米的截面变化；实际移动节省仍取决于当前位置和后续路线。
更小的分割在双静默时也会留下更短的近端区域，但可能改变正观测的几何效果与全局调度。

每一步仍调用原 `pair_probes`：必须满足 `cut > 0`，且两个探测点到所有候选顶点的最大距离不超过999.5米。
0.35提案不满足条件时，立即尝试原0.40提案；原提案也失败则按原控制器退出，绝不强行执行。
单次静默不删除距离区间，连续覆盖终止、19.8米安全清除和12步后有限光学覆盖均保留。
本次独立验证与压力集没有触发0.35证书回退；已通过注入拒绝的测试验证回退路径。

开发阶段共比较19个候选，分三轮在同一批开发地图上探索，见下表。第一轮、第二轮完成后追加候选的理由保存在两个 `pilot_amendment*.json` 中。
最终按开发集最低均值且全部通过核验选定 `fraction35`，在读取独立测试集前保存 `selection.json` 和策略源码哈希。
之后没有根据测试结果重新调参，因此开发收益1.40%应由独立结果0.55%替代，不能选较大的数字对外报告。

{candidate_table}

更多顺路扫描增加测量与切换成本；更大的分割比例增加移动；中心测量会增加额外动作。
把下一动作点直接代替目标中心做全局路线代理也在开发集变慢，说明局部动作代价并不完整代表后续定位路径。
这些原因是费用分解与执行结构支持的解释；候选表给出的是开发分布上的经验结果。

## 4. 350张未参与调参的地图

种子942000～942049，50个独立种子族，目标数10～16；相同种子的各数量由16源场景嵌套选取。
固定 uniform / hashed / mixed。四策略同图、同配置基础、同v2定向模拟器；每策略350局，共1400局。
主指标是**包括最终确认尾段的完整虚拟耗时 / 该场目标数**，不是首次或最后一次清除时刻。

{performance}

Combo35相对原 Combo 的配对差为 **{h['delta_s']:.3f}秒/目标**；以种子为整块、块内平均七个数量，再作10,000次配对bootstrap，95%区间 **[{h['delta_ci95'][0]:.3f}, {h['delta_ci95'][1]:.3f}]**。
350场中{h['wins']}场更快、{h['losses']}场更慢；最坏单场退化{h['worst_regression_s']:.2f}秒/目标。
总体均值的改善有该区间支持，但没有逐场优势保证。

{by_count}

![独立验证](独立验证对比.png)

按每局费用平均，优化版少移动34.15秒，增加切换1.65秒、测量3.21秒、光学0.70秒，净减少约28.58秒/局。
所以收益来自更少移动，而不是简单减少测量次数。
15目标组的差值区间跨零；16目标组均值反而增加3.82秒/目标，该组区间也跨零。
分数量区间未经多重比较校正，只作分层诊断，不能据此用评估器真实数量切换策略。

## 5. 压力测试与明确的坏例

另测种子943000～943008：3种布局（boundary/clustered/minimum_radius）×3种波束（outward/inward/tangent）×5种误差×3种数量，共135张配对地图、270局。
每种布局与波束组合只有一个种子，误差与数量重复并非独立样本。
两版均135/135完成；Combo35均值{s['mean_s']:.3f}，原Combo {s['reference_mean_s']:.3f}秒/目标，平均**慢{s['delta_s']:.3f}秒/目标（0.27%）**。
按9个种子整块的95%区间为[{s['delta_ci95'][0]:.3f}, {s['delta_ci95'][1]:.3f}]；压力集不支持平均改进结论。

最差案例：**16目标 / 种子943003 / clustered / hashed / outward**。
原Combo整场{old['total_s']:.2f}秒，Combo35 {worst['total_s']:.2f}秒；扫描点从{old['result']['scan_count']}个变为{worst['result']['scan_count']}个，均最终完成。
定位点变化影响后续调度与共享观测，原版在极少扫描后达到了16源发现上界，而优化版走了更长的搜索路线。
这说明“局部探测更近”会被全局发现顺序放大为极端退化。
从此坏例设计聚集度门控或自适应分割是可研究方向，但本次没有把压力集拿回去调参后再冒充独立验证。

{'；'.join(replay_links)}。

**使用建议：以均匀合成地图的平均效率为目标时，可试用独立入口Combo35；重视未知布局和最差情况时继续保留原Combo。当前证据不足以全面替换。**
目标数对策略仍不可见，不能用测试中的真实16目标标签作在线门控。

## 6. 核验、文件与复现

本次主实验共{total}次运行（开发反复使用同72张地图，不是{total}张独立地图），全部通过完整清除、公开日志费用一致、正常退出、候选区域保留真值检查。
从保存的动作记录独立重建了{actions:,}次动作的移动/切换/测量/光学/激光费用，并核对场景与动作哈希、配对关系和各阶段源码快照。
这是一套合成模拟器核验，不代表官方模拟器成绩或对连续空间全部场景的形式化证明。

- `statistics.json` / `audit.json`：逐批统计与核验。
- `validation.json`：源码快照独立运行、与活动源码逐动作复现、成对探测决策及入口验证。
- `selection.json`：测试前锁定的候选、规则和源码哈希。
- `pilot*/results.json`：完整开发候选，未删除失败方向。
- `holdout/` / `stress/`：逐局摘要、场景、压缩动作日志。
- 各批 `source/`：运行核心源码快照；三个导入引导模块在打包时补齐，补充哈希与依赖版本见 `supplemental_dependencies.json`，与运行前清单明确分开。
- `../../q4_combo_refinement/tests.py`：单静默不裁剪、双静默裁剪、证书拒绝回退测试。
- `../../run_b4_policy.py` 的 `--policy github_plus`：独立体验并生成轨迹回放；原三个策略参数继续可用。

从仓库根目录执行单局：

```sh
python3 -B run_b4_policy.py --policy github_plus --seed 42 --count 13 --no-open
python3 -B q4_combo_refinement/tests.py
```

如需重跑整批，使用对应批次的冻结入口，以免把后续实验代码与历史结果混合。例如：

```sh
python3 -B output/第四问Combo优化/holdout/source/q4_combo_refinement/experiment.py --split holdout --policies baseline,ab,combo,fraction35 --workers 6
```

新结果写入该 `source` 树中的独立 `output/第四问Combo优化/holdout/`，不会覆盖外层的本次正式结果。需要同Python/NumPy/SciPy/Shapely环境；跨平台浮点与哈希误差可能导致动作轨迹不同。
'''
(OUT/'分析与优化报告.md').write_text(report, encoding='utf-8')
print(OUT/'分析与优化报告.md')
