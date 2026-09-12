# 第三问路线边际观测价值实验

**结论：不采用六个新候选。第三问继续bounded，第四问继续exact。**

基于多源主动定位、计划结构复用、有限次自适应和rollout适用条件的阅读，比较
固定插入/可重插入 × 三档权重。确认候选fixed_25在700个新配对场景中平均仅快
0.040880%，95%区间[-0.010461%,0.094068%]跨零；325胜、159平、216负。
详细门槛及数据见[结果](RESULTS.md)，方法和反例见[评审](REVIEW.md)。

- [预设方案](PLAN.md)：评分公式、六候选、阶段种子和采用门槛。
- [来源核验](SOURCES.md)、[补充阅读](READING.md)、[BibTeX](references.bib)：实际读到哪里、借鉴什么、哪些没有复现。
- [分源数配对数据](results/paired_by_count.csv)、[确认逐场数据](results/confirmation_cases.csv)。
- [几何核验](results/geometry.json)、[基线身份](results/identity.json)、[公共动作审计](results/public_log_audit.json)。
- [最终取舍](results/decision.json)、[冻结源码](results/frozen.json)、[源码快照](source_snapshot.zip)。

![配对性能与全因子开发比较](figures/comparison.png)

## 实际运行范围

|阶段|场景及配置|策略运行数|
|---|---|---:|
|冒烟|7场×7配置|49|
|开发|140场×7配置|980|
|历史反例|5场×7配置|35|
|独立确认|每源数100场，共700场×2版|1400|
|压力|84场×2版|168|
|串行CPU|21场×2版|42|
|额外基线身份|原bounded七场回放|7|
|确认最坏回放|2版|2|
|CLI回放|2版|2|
|合计||2685|

全部实际运行通过清除、源包含和独立计费检查。9180项纯几何检查不计入策略运行。
另外对66份保留的完整日志、7854项已接受动作逐项复核费用；该审计覆盖代表性、
历史与额外回放日志，不声称保存并重审了所有700对的完整动作文件。
CPU阶段在其他策略任务均结束后、单进程测量；不是所有机器通用的耗时保证。
实验文件和参数自首次冒烟后冻结，未失败重启、删去不利场景或重调确认候选。
CLI打印路径的UTF-8显示修正不改变策略；完整动作和场景文件仍保留。

## 回放

在仓库根目录、已有Python环境中：

```sh
python -X utf8 run_routevalue_model.py --strategy fixed_25 --seed 160204099 --count 14 --layout minimum_radius --error smooth
python -X utf8 run_routevalue_model.py --strategy baseline --seed 160204099 --count 14 --layout minimum_radius --error smooth
```

全部实验运行器为`output/路线边际价值实验/experiment.py`；已存在阶段文件会拒绝
覆盖。批量重跑应使用单独副本保存既有证据。分析、绘图、审计与打包脚本在仓库
根目录，名称含`routevalue`。原运行包和当前默认入口不变。

所有数据来自现有本地合成引擎，不是官方成绩。未生成完整论文、Word或PDF。
