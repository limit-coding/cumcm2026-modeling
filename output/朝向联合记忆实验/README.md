# 第四问朝向联合记忆实验

六个联合候选加现版exact、上轮fresh两对照，共**3659次策略运行**，全部有效。锁定`joint2_256`后，10—16源各100场独立三方比较：现版456.933463、fresh 456.111740、联合候选455.844287秒/源。

相对现版平均节省**0.238366%**，名义95%区间[0.175393%, 0.305046%]。相对fresh平均节省0.058638%，次要比较区间[0.024614%, 0.092934%]。

本轮未通过全部预设门槛，**只保留研究实现与证据，日常仍为第三问bounded、第四问exact**。这是针对完整方案的比较，没有单独识别分区记忆、全历史和预算改变各自的贡献。

## 三方对比

|源数|现版exact秒/源|上轮fresh秒/源|联合候选秒/源|相对现版节省|相对fresh节省|
|---:|---:|---:|---:|---:|---:|
|10|597.9311|597.2457|596.9110|+0.1706%|+0.0560%|
|11|545.2210|544.4617|544.1835|+0.1903%|+0.0511%|
|12|493.0325|491.8649|491.7849|+0.2530%|+0.0163%|
|13|451.4559|451.1696|451.1742|+0.0624%|-0.0010%|
|14|422.2942|421.7561|421.3264|+0.2292%|+0.1019%|
|15|396.1406|395.1609|394.6585|+0.3741%|+0.1271%|
|16|292.4590|291.1232|290.8714|+0.5428%|+0.0865%|


本轮新场景上的fresh成绩与上一轮成绩来自不同种子，不能直接跨轮相减；上表三方使用同一场景。

## 阅读与复现

- [冻结方案](PLAN.md)、[包含推导](PROOF.md)、[详细结果](RESULTS.md)、[取舍与反例](REVIEW.md)。
- [来源甄别](READING.md)、[冻结来源](SOURCES.md)、[参考条目](references.bib)。
- [逐场数据](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[原始阶段数据与日志](results/)、[运行计数](results/delivery_inventory.json)。

在仓库根目录使用已有Python环境：

```sh
python run_joint_model.py --check
python run_joint_model.py --strategy recommended --seed 42 --count 13
python run_joint_model.py --strategy fresh --seed 42 --count 13
python run_joint_model.py --strategy joint2_256 --seed 42 --count 13
```

`recommended`为本实验base，实际算法是exact。固定seed/count/layout/error/profile以对照；profile仅供模拟场景生成，控制器不可见。
重算诊断、主分析与日志审计分别为`diagnose_joint.py`、`analyze_joint.py analyze`、`audit_joint.py`。源码冻结后prepare_joint_experiment.py拒绝重建，防止覆盖证据。新实验需新目录与独立种子。

![方案比较](figures/comparison.png)

![分区记忆示意](figures/joint_geometry.png)

## 核验与留存

122份冻结源码原字节保存在source_snapshot.zip，交付文件由delivery_manifest.json校验。几何核720次状态更新、24项边界、两项回退通过；240个最终集合对照中230个持续记忆更紧。这些是离线几何检查，不是机器人任务跑分。
全部运行共有250137次真源包含检查，最大违约0m。14次对照身份检查通过。另对93份完整日志核对21948个接受动作及21762项反馈几何，最大成功清除距离19.808655m；日志审计覆盖代表、历史与额外回放，非全部700组三方逐动作重放。

结果仅为现有本地合成引擎成绩，浮点多边形没有严格区间舍入证明。全部存本地，未上传GitHub，已有v4包保持原样；未生成论文、Word或PDF。
