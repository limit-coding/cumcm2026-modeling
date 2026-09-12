# 第四问分支预测探针实验

本轮八方案，累计3667次策略运行全部有效。锁定`joint_travel`后，10—16源各100场独立三方比较：exact 458.771597、上轮joint 457.565791、候选452.333181秒/源。全部为现有本地合成引擎结果，不是官方成绩。

候选相对exact平均节省**1.403403%**，名义95%区间[1.205819%, 1.607013%]，胜531、平4、负165。但未通过全部预设门槛，**不替换日常默认bounded/exact**。保存代码和研究证据不等于采用策略。

|源数|现版exact秒/源|上轮joint秒/源|候选秒/源|相对现版节省|
|---:|---:|---:|---:|---:|
|10|602.3664|601.7401|596.0599|+1.0469%|
|11|543.1439|541.4873|534.7230|+1.5504%|
|12|494.5216|493.3131|486.8508|+1.5511%|
|13|458.5717|457.1918|453.7867|+1.0435%|
|14|421.1904|419.8960|416.1636|+1.1935%|
|15|393.5197|392.4286|387.5983|+1.5047%|
|16|298.0875|296.9037|291.1500|+2.3273%|


## 方案与复核入口

- [冻结设计](PLAN.md)、[正确性边界及评分公式](PROOF.md)、[完整统计结果](RESULTS.md)、[取舍及反例](REVIEW.md)。
- [冻结来源](SOURCES.md)、[后续代码核读与来源甄别](READING.md)、[书目](references.bib)。
- [逐场结果](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[历史时间线](results/historical_timeline.csv)、[运行清单](results/delivery_inventory.json)。

在仓库根目录使用已有Python环境：

```sh
python run_probe_model.py --check
python run_probe_model.py --strategy recommended --seed 42 --count 13
python run_probe_model.py --strategy joint --seed 42 --count 13
python run_probe_model.py --strategy joint_travel --seed 42 --count 13
```

recommended返回base（实际exact）。同seed/count/layout/error/profile才是同场景对照；这些场景设置不提供给策略。已冻结阶段拒绝覆盖，新增探索需新目录与独立种子。

![独立确认与开发筛选](figures/comparison.png)

![历史反例发现与清除进度](figures/historical_progress.png)

## 验证与保存

14次基线动作身份通过。几何核8000次连续真值检查、72项分支计费对照、两项空样本回退通过；它们不构成浮点数的普遍形式化证明。全部策略运行255708次真源包含核查最大违约0m；101份完整日志独立核查24681个接受动作、24479项物理反馈，成功清除最大距离19.824639m。

串行候选程序时间均值0.7776s、P95 1.2556s；机器和背景记录见results/cpu_environment.json。源码与依赖按原字节冻结至source_snapshot.zip，交付清单校验文件哈希。仅本地保存与提交；未上传GitHub，未生成论文，原v4包未修改。
