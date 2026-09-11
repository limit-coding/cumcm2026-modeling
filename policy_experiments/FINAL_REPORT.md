# B3 独立 Policy 实验结论

本轮已建立 **Frozen Baseline + 11 个独立实验 Policy + 可扩展配对跑分框架**。主 Policy 未修改，任何实验均未合并。

完整阅读四页技术规格后，先运行原 baseline 留样，再完成几何/状态测试、最终 smoke、HTTP 等价验证和正式批量。正式批量为 seed 9101–9110 × 4 种布局 × 5 种误差场，即 **200 个相同场景 × 12 个 Policy = 2,400 局**。每个 Policy 清除了 2,840 个目标，清除率均为 **100%**，clear 失败均为 **0**。这些是自建 v2 合成场景结果，不是官方场景成绩。

## 主要结果

表中均为每局总虚拟时间/已清目标数，再对场景等权汇总。正改善表示更快。

| Policy | mean 秒/目标 | median | P90 | P95 | worst | 相对冻结 baseline 改善 |
|---|---:|---:|---:|---:|---:|---:|
| Frozen baseline | 229.45 | 237.57 | 285.26 | 306.50 | 320.87 | 0% |
| 冻结调度 + gain localizer | 226.11 | 234.35 | 286.97 | 307.85 | 323.20 | +1.45% |
| 冻结调度 + rollout localizer | **226.00** | 235.98 | 286.31 | 307.10 | 321.25 | **+1.50%** |
| PDF Immediate + 原 localizer | 1000.44 | 1009.86 | 1372.37 | 1496.09 | 1619.39 | -336.03% |
| PDF Immediate + gain | 999.68 | 1014.44 | 1375.34 | 1503.27 | 1626.17 | -335.69% |
| PDF Immediate + rollout | 1000.88 | 1009.09 | 1376.01 | 1497.20 | 1617.20 | -336.21% |
| PDF Deferred + 原 localizer | 1101.78 | 1143.04 | 1510.02 | 1622.09 | 1786.55 | -380.19% |
| PDF Deferred + gain | 1103.08 | 1148.98 | 1518.90 | 1628.74 | 1791.69 | -380.76% |
| PDF Deferred + rollout | 1103.27 | 1140.20 | 1517.29 | 1615.25 | 1779.97 | -380.84% |
| PDF Hybrid + 原 localizer | 1059.01 | 1099.99 | 1431.76 | 1556.99 | 1736.30 | -361.55% |
| PDF Hybrid + gain | 1025.30 | 1043.88 | 1379.56 | 1503.40 | 1626.17 | -346.86% |
| PDF Hybrid + rollout | 1063.05 | 1081.20 | 1444.81 | 1570.48 | 1753.28 | -363.31% |

- **平均最好：冻结调度 + rollout。** 平均节省 3.44 秒/目标，126 胜、74 负。按 seed 分组的配对 bootstrap 95% 改善区间为 +0.74% 至 +2.30%。
- **最稳定：原 frozen baseline。** 标准差 52.70 秒，低于 gain 的 55.10、rollout 的 55.28；P90/P95 也最低。
- **worst-case 最好：原 frozen baseline。** 320.87 秒/目标，略好于 rollout 的321.25和gain的323.20。
- **gain 也有小幅平均正收益。** 平均节省3.33秒/目标，111胜、89负；改善区间+0.63%至+2.29%。这不意味着每局更快或尾部更稳。

区间来自10个seed簇、10000次重采样，保留同seed下布局和误差模型之间的相关性；多候选比较属于探索性分析，没有多重比较校正。统计证据仅覆盖本批合成场景。

## 收益与损失来自哪里

**主 Policy 保留跨频道的搜索/定位调度，是它的关键优势。** PDF 逐频道框架平均搜索移动耗时约10600秒/局，frozen约967秒/局。以 Immediate+gain 为例，平均每局移动65514.85米，frozen为12368.18米；切频虽然从102.92次降到18.90次，但省下的约84秒不足以抵消重复搜索的跨图移动。全部PDF方案在200个场景中均未打败frozen。

**单独更换 localizer 的收益主要来自减少移动，代价是检测稍多。** gain 每局减少约65.23秒移动，但增加20.68秒检测；rollout 每局减少约55.60秒移动，增加9.08秒检测。两者clear固定动作耗时均与baseline完全相同。

**Deferred 相对 Immediate 没有正收益。** 在三个固定localizer下，它平均分别慢10.13%、10.34%、10.23%。以gain为例，clear阶段移动从72.28秒/局增加到1442.62秒/局；许多目标达到ready时机器狗已经离目标很近，延迟清除会增加一次回访。这里使用的是精确Held-Karp开放TSP，未添加返航边，不能把劣势归因于随意的清除访问顺序。

**Hybrid 缓解了 Deferred 的部分回访代价，但仍不如 Immediate。** 相同localizer下，Hybrid比Immediate慢2.56%–6.21%。Hybrid+gain相对Hybrid+原localizer改善3.18%，这是localizer与固定10秒detour阈值的局部交互收益；它整体仍显著慢于frozen。

**PDF框架内更换localizer本身几乎没有稳定收益。** Immediate+gain平均仅快0.08%，其95%区间跨0；Deferred下gain/rollout均略慢。不能将冻结调度内的正收益推广到所有搜索调度。

另外，首次发现到clear完成的平均等待时间：frozen835.68秒、冻结调度+rollout816.79秒、PDF Immediate+gain199.00秒、PDF Deferred+gain8114.13秒。Immediate较短的单目标等待时间不代表每局总耗时更短，因为逐频道搜索拖慢了发现其他目标。

## 实现与验证

实现位置：`policies.py`（状态机和注册接口）、`planners.py`（单环规划、MEC localizer、精确open-TSP）、`runner.py`（独立Session配对执行）、`report.py`和`analyze.py`（统计与归因）。详见[实现/复现说明](README.md)。

- 原baseline直接调用原Controller与原selected_config；冻结调度消融只在实验子类中替换localize的选点，不修改原类。
- PDF三个timing共享完全相同的单环规划、保守几何和localizer。定位采样只用于候选点排名；clear由完整可行域MEC<=19.8米证明。
- 使用原模拟器原Limits与计时舍入；每局动作串行，场景并行。所有判断最终由相同评估器和公开日志独立核账。
- 9项几何/状态/隔离测试通过；补充零清除统计测试通过：零清除策略保存未定义时间且无资格获胜，全失败批次不会产生优胜者。
- 最终smoke：2场景×12策略，全部通过；对应24局HTTP与本地动作/观测/虚拟时间指纹一致。
- 正式批量：**364033条动作、25560个ready证书**核验通过，包括真实目标在保守区域内、清除证书、batch访问顺序/长度、时间分解、场景配对。
- 正式运行源码已按启动时哈希保存于 `results/paired_200/source/`。跑分后只增强了报告及进度日志对零清除失败的处理，正式成功样本的comparison.json字节级不变，见 `postprocessing_revision.json`。

## Baseline保护及文件审计

冻结commit：`bc5b0296bec86d98153bff40dfb117efd053c3bf`。主入口、配置、依赖及SHA-256见[audit/baseline_manifest.json](audit/baseline_manifest.json)。

工作后重新计算了工作前16293个文件的校验值：**冻结baseline文件零变化、零缺失，Git HEAD和Git diff与工作前一致。** 原本已有README.md、DEVELOPMENT.md修改保持原样。

原baseline在最初同一场景复跑：10/10清除、3212.951419秒总虚拟时间、321.2951419秒/目标；完整动作/观测轨迹指纹、移动、检测、切频、clear计数和时间分解全部一致，见[audit/baseline_replay.json](audit/baseline_replay.json)。这场单独留样不纳入正式200场景统计。

本次新增文件完整列表：[audit/added_files.txt](audit/added_files.txt)。本次任务主动修改的已有文件：**0**；本次删除的已有文件：**0**。

**整个工作区不是完全无变化。** 最终审计发现根目录 `.DS_Store` 和 `output/B题第二问/面积代理增量审查/results.json` 的内容在任务期间变化，并新增comparison.svg、comparison.png、审查报告模板.md、build_review.py、B题第二问_面积代理增量审查.md。这些不在本任务写入目录中，本次没有修改或回滚它们。完整差异及前后哈希见[audit/after.json](audit/after.json)；因此该文件如实记录 `baseline_passed=true`、全工作区 `passed=false`。

## 建议与交付索引

继续保留当前主Policy。两个localizer实验值得在新seed/独立场景中继续复验平均收益和尾部回退；本轮没有证据支持把PDF逐频道框架替换进主Policy。所有方案均留在实验目录，由用户决定是否合并。

- [完整统一comparison表](results/paired_200/comparison.md)：含时间分位数、计数、移动距离、每局时间和阶段分解。
- [机器可读comparison.csv](results/paired_200/comparison.csv)、[comparison.json](results/paired_200/comparison.json)：各指标mean/median/P90/P95/worst/std。
- [逐场配对差值](results/paired_200/paired.csv)、[收益区间与来源](results/paired_200/paired_analysis.md)、[分层统计](results/paired_200/strata.json)。
- [全部原始结果](results/paired_200/rows.json)、[清除证书及轨迹验证](results/paired_200/trace_validation.json)。每个Policy/案例的独立日志位于同级对应目录。
- [图表](results/paired_200/comparison.png)、[复现和扩展入口](README.md)。
