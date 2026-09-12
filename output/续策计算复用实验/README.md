# 第三问续策计算复用实验

**保留both为加速研究入口；日常推荐仍为bounded / exact。**

相对原d2_50，组合“主目标跳过未使用收益”与“相同输入续策精确缓存”，
串行独立计时平均3.946→2.651秒，耗时减少32.81%（名义95%区间31.65%—34.03%）。
700对新场景与84对压力场景的动作和模拟费用完全一致。四配置开发与串行选择均已冻结。

本轮共2664次实际策略运行：预设2660次、历史性能剖析2次、CLI回放2次。
精确输入变体800例、作用域对比100例、缓存淘汰2200例及5个补充边界用例通过。
程序加速不代表机器狗少走路：与当前bounded相比，700场模拟仅平均快0.0565%，
区间跨零，故不替换日常版本。没有新建模拟器或生成论文、Word、PDF。

## 资料导航

- [完整方案与预设门槛](PLAN.md)
- [分源数结果与数据图](RESULTS.md)
- [方案比较、保留理由及局限](REVIEW.md)
- [文献与项目来源](SOURCES.md)、[补充阅读及等价性依据](READING.md)、[来源台账](source_ledger.json)、[BibTeX](references.bib)
- [后续方向与不能直接照搬的前提](NEXT_RESEARCH.md)
- [原始计时配对数据](results/cpu_paired_scenes.csv)、[全部确认指标](results/confirmation_cases.csv)
- [逐动作日志审计](results/public_log_audit.json)、[配对身份审计](results/identity_audit.json)

## 运行与复核

从仓库根目录使用已有Python环境（依赖与原项目一致）：

```sh
python run_reuse_model.py --check
python run_reuse_model.py --strategy original --seed 42 --count 13
python run_reuse_model.py --strategy recommended --seed 42 --count 13
python run_reuse_model.py --strategy bounded --seed 42 --count 13
```

这里的recommended仅指本实验的研究实现。正常使用仍运行`run_research_model.py`。
Windows可以将python替换为`.venv/Scripts/python.exe`，macOS使用`.venv/bin/python`。

实验各stage的jobs与种子、顺序、源码哈希已保存在results/*_design.json；
experiment.py拒绝覆盖已有结果。若重跑整轮，使用独立工作副本保留旧证据；不要删除原始记录。
`analyze_reuse.py finish`重算汇总和图表，`audit_reuse.py`独立复算完整日志，
`diagnose_reuse_statistics.py`优先使用仓库`.agents/skills/statistical-analysis/scripts/assumption_checks.py`作诊断，
该文件与本轮实际调用的技能辅助模块SHA256完全相同；稀疏检出缺少时使用本机技能，可用
`--skill-helper`指定其路径；主要汇总不依赖这个技能模块。

本地Windows/Python3.14.6实测；本轮未运行官方在线评测，也未重新发布GitHub压缩包。
