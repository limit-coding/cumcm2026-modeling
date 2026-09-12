# 第四问全程续行探针实验

八方案累计3675次策略运行全部有效。六候选将剩余路线代价和下一扫描点承诺交叉组合，使用新种子与原exact、上轮joint_travel（本轮prior）同场景比较。全部是现有本地合成引擎结果，不是官方成绩。

锁定`c0_w25`后，10—16源各100场独立三方确认：exact 458.345997、prior 452.080215、候选451.876806秒/源。相对exact平均节省**1.411421%**，名义95%区间[1.178655%, 1.643576%]，胜528、平6、负166。相对prior节省0.044994%。

**未通过预设门槛，研究实现留存，日常默认仍bounded/exact。**

|源数|现版exact秒/源|上轮prior秒/源|候选秒/源|相对现版节省|相对prior节省|
|---:|---:|---:|---:|---:|---:|
|10|601.0325|593.3366|593.3831|+1.2727%|-0.0078%|
|11|546.2269|537.0156|536.2009|+1.8355%|+0.1517%|
|12|497.9296|492.1960|491.6471|+1.2617%|+0.1115%|
|13|456.3532|450.4332|451.1760|+1.1345%|-0.1649%|
|14|420.7858|416.7941|416.4344|+1.0341%|+0.0863%|
|15|394.9933|388.9761|388.4822|+1.6484%|+0.1270%|
|16|291.1006|285.8098|285.8140|+1.8161%|-0.0015%|


## 方法与证据

- [冻结实验设计](PLAN.md)、[续行评分及安全边界](PROOF.md)、[完整结果](RESULTS.md)、[取舍与后续](REVIEW.md)。
- [原始阅读依据](SOURCES.md)、[次模性反例与进一步核读](READING.md)、[参考条目](references.bib)。
- [逐场数据](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[开发承诺因素对比](results/development_commit_effect.csv)、[运行清单](results/delivery_inventory.json)。

![方案与尾部对比](figures/comparison.png)

![历史搜索和清除进度](figures/historical_progress.png)

## 本地复现

在仓库根目录使用已有Python环境：

```sh
python run_context_model.py --check
python run_context_model.py --strategy recommended --seed 42 --count 13
python run_context_model.py --strategy prior --seed 42 --count 13
python run_context_model.py --strategy c0_w25 --seed 42 --count 13
```

固定seed/count/layout/error/profile以配对；场景设置不传入控制器。阶段文件拒绝覆盖；新探索需新目录和新种子。几何与路径验证不计入策略运行数。

本轮14次对照动作身份通过，1440项路径比较、360项小规模枚举、972项承诺排列验证、1800次连续真值探针检查通过。策略运行270709次真源包含检查最大违约0m；109份完整日志独立核查26213个接受动作、25995项反馈几何，最大成功清除距离19.824639m。

候选串行程序时间均值0.9925s、P95 1.7697s；机器与后台记录见results/cpu_environment.json。冻结源码及依赖按原字节保存在source_snapshot.zip，文件清单由delivery_manifest.json校验。

全部本地保存及提交，未上传GitHub、未生成论文、未修改既有v4包。
