# 第三问测向历史残差预测实验

**未采用；第三问继续bounded，第四问继续exact。**

两类残差代理×三个混合权重完成实际2699次策略运行。锁定候选local_50，独立700场确认平均节省+0.013048%，95%区间[-0.003757%, +0.032496%]；未通过全部预设门槛。没有用确认数据重新挑候选。

- [详细方法与预先门槛](PLAN.md)
- [方案比较、分源数数据与图表](RESULTS.md)
- [保留、剔除理由与局限](REVIEW.md)
- [来源登记](SOURCES.md)、[补读甄别与后续方向](READING.md)、[来源台账](source_ledger.json)、[BibTeX](references.bib)
- [独立日志审计](results/public_log_audit.json)、[原bounded身份](results/identity.json)、[可观测性反例](results/observability_checks.json)
- [全部确认指标](results/confirmation_cases.csv)、[探索性误差/布局分组](results/exploratory_subgroups.csv)、[统计诊断](results/statistical_diagnostics.json)

## 复现入口

仓库根目录使用已有Python环境，依赖与原项目相同（统计诊断另外需要pandas/seaborn，随现有统计技能使用）。

```sh
python run_history_model.py --check
python run_history_model.py --strategy recommended --seed 42 --count 13
python run_history_model.py --strategy local_50 --seed 42 --count 13
```

recommended按本实验全部门槛决定，本轮回退baseline，它与原bounded七场动作身份一致。研究回放复用原引擎，未创建新模拟器。Windows把python替换为已有`.venv/Scripts/python.exe`，macOS为`.venv/bin/python`；本轮仅Windows实测。

`analyze_history_prediction.py analyze`重算主结果；`diagnose_history_prediction.py`生成诊断；`audit_history_prediction.py`复核保存日志，已有最坏回放会复用。统计技能辅助脚本可用`--skill-helper`指定路径，实际SHA256记于诊断JSON。
各阶段jobs、种子、运行顺序与源码哈希保存于results/*_design.json。experiment.py拒绝覆盖已有结果；重跑整轮用独立副本。source_snapshot.zip保存冻结源码原始字节，delivery_manifest.json记录交付文件校验值。

![方案比较](figures/comparison.png)

![配对分布与误差分组](figures/diagnostics.png)

本轮只保留研究证据；不改变已经上传的v3运行包，不生成完整论文。
