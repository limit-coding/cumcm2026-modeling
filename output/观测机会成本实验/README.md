# 第三问观测机会成本：完成验证，不替换当前版本

本轮针对观测调度，实际比较三种价值估计×三种停留点预算，共9配置。八个新组合均未胜过开发基线；按提前门槛选出的cautious_all在700个独立配对场景中仍平均慢1.8621%。**不启用这些组合，第三问继续使用bounded，第四问继续使用exact。**

当前基线235.580118秒/源，候选239.966868秒/源；节省的95%区间为[-2.131203%, -1.607405%]，194胜、506负。每种源数各100场，七种源数的均值全部退化。这个结论来自本轮同场比较，不是拿不同种子的历史均值直接相减。

- [详细方案、公式与提前门槛](PLAN.md)
- [分源数数据、九组合比较和图表](RESULTS.md)
- [淘汰原因、具体反例和下一步判断](REVIEW.md)
- [正确性边界与预算不变量](BOUNDARIES.md)
- [来源、实际阅读范围和适用差异](SOURCES.md) · [BibTeX书目](references.bib)
- [逐场确认CSV](results/confirmation_cases.csv) · [原始数据](results/test.jsonl) · [分源数置信区间](results/paired_by_count.csv)

## 本轮学到什么

“少测量”不能直接等同于省时间。一个16源历史场景中，新组合少测10次、少换频12次，省62秒，但多走3111.32米，最终慢560.26秒。已保存的费用分解显示了移动的主导作用。

![九组合历史反例费用](figures/historical_costs.png)

新价值公式虽然加入了单源的剩余行走费用，却仍不能准确代表整条任务路线的机会成本。继续保留联合测量的思路，但不采纳本轮的单源费用替换或固定1/2次额度。数学上更复杂的评分，不等于更好的实际策略。

## 复现与运行

当前正式本地研究入口继续使用此前推荐：

```sh
python run_research_model.py --mode 3 --count 13 --seed 42
```

单独比较本轮最坏确认场景：

```sh
python run_opportunity_model.py --strategy local --count 11 --seed 150201073 --layout clustered --error hashed
python run_opportunity_model.py --strategy candidate --count 11 --seed 150201073 --layout clustered --error hashed
```

第一条使用当前bounded（本实验别名legacy_all），第二条使用未采用的cautious_all。实际总时间分别2321.094458与2746.028464秒，均清除11/11。省略strategy或使用recommended仍回退当前bounded。日志自动进入新的时间戳目录；入口校验冻结源码及换行兼容哈希。实际测试环境为Windows，未声称已在Mac实测。

全量实验复现请在新工作副本恢复source_snapshot.zip的冻结字节，并使用新的结果目录保留这里的证据。顺序为smoke、dev/regression、analyze_opportunity.py select、test/stress、cpu(workers=1)、analyze、audit；verify_opportunity.py identity单独核验基线，budgets核验公开动作的额度。各正式阶段拒绝覆盖已有文件。确认候选已提前锁定，未使用确认结果重新调参。

## 实际验证规模

2969次预设运行：冒烟63、开发1260、历史36、确认1400、压力168、串行耗时42；另有7次基线身份回放、2次最坏反例回放、2次CLI回放，共2980次实际策略运行。全部清除正确，源可行域包含性与独立微秒计时检查通过。

64份保存的代表性、历史、反例及CLI完整日志共7586项公开动作独立核验；其中968项额外测量与真实停留序号、频道、坐标及预算计数对应。全体场景保留汇总、场景哈希及动作哈希，未将64份完整日志审计说成700对全部逐动作重放。

源码快照106个文件，源字节哈希见results/frozen.json，换行兼容哈希见canonical_source_hashes.json，交付哈希见delivery_manifest.json。四张图已实际打开检查。数据来自现有本地合成引擎，不是官方成绩；没有另建模拟器或生成完整论文、Word、PDF。
