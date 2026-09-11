# 第三、四问主动搜索组合实验

**本轮未提升默认版本：Q3继续使用guarded_all，Q4继续使用q4_combo。** 新候选并非不正确，而是没有同时通过预先固定的收益与稳定性门槛。

用户要求已记录在[运行前计划](PLAN.md)。本轮扩大检索并核验12项一手材料/作者项目，落地31项新候选，连同两问各自基线共33个配置。开发阶段每源数20场；最终两问分别每源数100场，共1400个新确认场景，策略之间逐场配对。按源数分别统计，不混淆源数差异。

## 最终结果

|问题|最终确认候选|相对本轮重跑基线的平均改善|95%配对区间|是否升级|原因|
|---|---|---:|---|---|---|
|第三问|接近完成时再连续定位一步|0.019%|[-0.039%,0.083%]|否|收益过小且区间跨零|
|第四问|自适应有证书探针+共享观测|0.774%|[0.514%,1.023%]|否|最差单场退步50.34%，超过事前50%上限|

Q4候选平均5783.58→5738.82秒，约节省44.76秒；P95下降1.98%，最差5%场景平均耗时下降1.02%，胜率63.7%。压力集平均改善1.86%、P95下降3.01%，且所有场景清除正确。它有研究价值，但本轮不把平均更快等同于高稳定性合格。即使只超过门槛0.34个百分点，也不在看到结果后修改规则。

Q4候选对更早原版q4_original平均改善3.10%，但这个参照不是本轮升级基线。各轮场景不同，不能直接拿上一轮均值与本轮均值相减；本页改善都来自本轮共同场景对比。

本轮8876次预定义实验（smoke、开发、确认、压力、CPU）全部完整清除并通过计时及位置包含性审计；另有6次反例回放和6次推荐工厂回放，分开记数。正确性通过不代表每次试探光学都成功，合法失败会按题意计费。全部为本地合成场景，未调用正式评分服务。

## 第三问迁移到第四问，到底试了什么

不仅迁移路线规划。本轮直接测试了清除/定位地点批扫未知频道、共享历史观测、连续定位两步、接近完成时优先做完，以及方向证书支持的历史负信息。它们分别开关并交叉组合：

- 单独现场批扫：开发集平均退步0.414%。零额外行走不代表零测量成本。
- 共享+现场批扫+连续定位+历史负信息：开发集平均退步0.855%，最差单场退步189.96%。
- 再加主动探针的全组合：开发集平均改善0.259%，最差单场退步197.06%。
- 自适应探针+共享观测：开发门槛通过，再接受全新确认；最终因极端单场退化未获升级。

这些开发结果只能说明本轮具体实现、参数和场景，不证明整类思想永远无效。候选代码和全部失败/无收益结果保留供研究，默认运行工厂只返回通过采纳规则的版本。

## 反例与尚未解决的问题

新反例seed=4026026，16源、边界布局、固定正向误差、50%定向源：q4_combo耗时4385.98秒、12次批扫；候选耗时6593.97秒、21次批扫，最后一个源检出时间从4109.53秒推迟到6409.97秒。复跑动作哈希及耗时完全一致。局部探针改变了后续位置和检出顺序，导致近9公里额外移动。

![新反例路线](figures/q4_worst.png)

上轮已知反例426013也单独回放：更早原版1587.79秒，q4_combo5056.54秒，本轮候选4979.26秒。本轮候选并未解决这个已有问题。因此保留q4_combo只是维持已有默认，不声明它逐场最优或已消除所有长尾。新确认场景和旧回归场景不混算。

## 阅读与使用

- [完整确认统计、分层表、组合排名与图表](RESULTS.md)
- [全部实际机制、公式与跨问差异](METHOD.md)
- [12项研究材料及逐项取舍](RESEARCH.md)
- [第二遍技术审核](REVIEW.md)
- 原始结果、逐场CSV、选择记录、源码哈希：results目录。

现有根目录`run_research_model.py`及启动脚本无需更换。本轮统一推荐工厂为`released_active.create_controller(mode, transport, decision_log)`，仅接收公开接口。可用以下本地入口复跑：

```text
python output/主动搜索组合实验/replay.py --mode 3 --seed 42 --count 13
python output/主动搜索组合实验/replay.py --mode 4 --seed 42 --count 13
```

若明确要复跑未升级的实验候选，在相同命令后加`--candidate`。也可指定layout、error、profile以保持逐场公平比较。

## 完整复现

使用已安装requirements-b3-fusion.txt的Python环境；Windows可用`.venv/Scripts/python.exe`替换python，macOS可用`.venv/bin/python`。本轮实际运行于Windows。先另存本目录results和figures以保护证据，实验脚本遇到已有阶段结果会拒绝覆盖。

```text
python output/主动搜索组合实验/experiment.py --mode 3 --stage smoke
python output/主动搜索组合实验/experiment.py --mode 4 --stage smoke
python output/主动搜索组合实验/experiment.py --mode 3 --stage dev
python output/主动搜索组合实验/experiment.py --mode 4 --stage dev
python output/主动搜索组合实验/experiment.py --mode 3 --stage test
python output/主动搜索组合实验/experiment.py --mode 4 --stage test
python output/主动搜索组合实验/experiment.py --mode 3 --stage stress
python output/主动搜索组合实验/experiment.py --mode 4 --stage stress
python output/主动搜索组合实验/experiment.py --mode 3 --stage cpu --workers 1
python output/主动搜索组合实验/experiment.py --mode 4 --stage cpu --workers 1
python output/主动搜索组合实验/verify_geometry.py
python output/主动搜索组合实验/analyze.py
python output/主动搜索组合实验/audit_cases.py
python output/主动搜索组合实验/verify_delivery.py
```

CPU两个命令依次执行，期间不同时运行其它实验。没有新建独立模拟器，没有生成完整论文、Word或PDF。
