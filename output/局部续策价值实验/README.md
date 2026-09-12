# 第三问局部续策价值实验

**研究候选d2_50出现小幅平均收益，但未通过全部采用门槛，默认仍为bounded。**

六个新候选比较后，独立确认10–16源各100场：候选平均快0.096065%，本轮名义
95%区间[0.024343%,0.169205%]；403胜、21平、276负。P95和最慢5%均值也改善。
但未达到预设0.5%收益幅度，串行计算均值3.870秒、P95 5.154秒超标，暂不采用。

[详细结果](RESULTS.md) · [方法与取舍](REVIEW.md) · [冻结方案](PLAN.md) ·
[来源核验](SOURCES.md) · [补充阅读与边界](READING.md) · [BibTeX](references.bib)

![配对比较](figures/comparison.png)

## 验证范围

|阶段|策略运行数|
|---|---:|
|冒烟：7场×7配置|49|
|开发：140场×7配置|980|
|历史反例：6场×7配置|42|
|独立确认：700场×2版|1400|
|压力：84场×2版|168|
|串行CPU：21场×2版|42|
|额外原版身份回放|7|
|确认最坏重放|2|
|CLI回放|2|
|总计|2692|

全部策略运行通过完整清除、源包含和独立计费检查。73份保留的完整日志中8838项
已接受动作另行核验；这是代表性、历史与额外回放日志，未保存重审全部700对
完整动作文件。600个固定几何反馈用例及near删除单元例不计入策略运行数。
CPU在其他策略任务结束后单进程测量。本轮策略源码及预设方案自首次冒烟后冻结，无失败重启。

- [分源数配对数据](results/paired_by_count.csv)、[确认逐场数据](results/confirmation_cases.csv)。
- [基线身份](results/identity.json)、[反馈核验](results/geometry.json)、[完整动作审计](results/public_log_audit.json)。
- [采用判定](results/decision.json)、[冻结源清单](results/frozen.json)、[源码快照](source_snapshot.zip)。

## 回放

仓库根目录、已有Python环境中执行：

```sh
python -X utf8 run_continuation_model.py --strategy d2_50 --seed 170203084 --count 13 --error smooth
python -X utf8 run_continuation_model.py --strategy baseline --seed 170203084 --count 13 --error smooth
```

已存在的批量阶段拒绝覆盖，重做整轮请先保留原证据并使用独立副本。分析、审计、
绘图和归档脚本在仓库根目录，文件名含continuation。冻结清单校验策略依赖，
delivery_manifest记录交付文件哈希。

全部为现有本地合成模拟数据，非官方成绩。未新建独立模拟器、论文、Word或PDF。
第四问仍为exact，已上传的Windows/macOS包保持原有推荐版。
