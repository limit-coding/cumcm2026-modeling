# 第四问朝向分区外包实验

本轮实现六个连续朝向约束候选，共完成 **2685 次策略运行**。开发锁定`eager_128`后，10—16源各100场独立配对，平均节省 **0.194871%**，名义95%区间 **[0.134023%, 0.271106%]**。

有小幅正收益证据，但未达到预先规定的0.5%幅度和55%胜场门槛；**保留数学模块与研究候选，日常第四问继续exact，第三问继续bounded**。未在查看确认集后调参或放宽门槛。

本轮全部结果存储在本地，没有推送GitHub，已有v4压缩包保持原样。

## 内容与入口

- [预先设计](PLAN.md)：delayed/eager × 32/64/128分区，分源数配对及采用门槛。
- [详细推导](PROOF.md)：资格负测点、完整连续朝向覆盖与位置外包证明。
- [结果与图表](RESULTS.md)：六候选开发比较、每源数100场确认、压力与CPU门槛。
- [取舍与限制](REVIEW.md)：为什么小幅收益还不足以采用、最坏反例和后续方向。
- [来源甄别](READING.md)、[冻结来源](SOURCES.md)、[书目](references.bib)。
- [逐场确认数据](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[原始阶段与完整日志](results/)、[实验计数](results/delivery_inventory.json)。

在仓库根目录使用已有Python环境：

```sh
python run_orientation_model.py --check
python run_orientation_model.py --strategy recommended --seed 42 --count 13
python run_orientation_model.py --strategy eager_128 --seed 42 --count 13
```

`recommended`对应本实验`base`，它是当前exact。指定同样的seed/count/layout/error/profile进行对照；profile为本地定向源测试剖面，不是算法可见输入。日志写入本实验results目录。模拟器复用原DirectionalSession，不是官方成绩。

复核统计：`python diagnose_orientation.py`、`python analyze_orientation.py analyze`；重放审计：`python audit_orientation.py`。已完成阶段拒绝覆写；重新开展实验应新建目录与独立种子，不修改冻结数据。

![完整比较](figures/comparison.png)

![方法与计算工作量](figures/geometry_and_work.png)

## 复现与审计边界

源码冻结共113项，原始字节保存在source_snapshot.zip，canonical_source_hashes.json仅为跨平台换行识别；delivery_manifest.json记录交付文件哈希。
2674次预设运行外，7次基线身份、2次最坏反例、2次CLI检查，共2685次；全部有效。整轮真源包含检查176412次，最大违约距离0m。
另对66份保留的完整日志独立核对14965个接受动作的微秒计费和14833项物理反馈；最大成功清除距离19.793359m。完整日志审计覆盖代表场景、历史反例与额外回放，不能表述为逐动作重放全部700对。
600个连续朝向几何例、12个边界例和2项回退通过；浮点实现没有严格区间舍入证明。

未生成完整论文、Word或PDF。
