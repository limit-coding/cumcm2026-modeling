# 风险约束探针实验

长期目标仍是持续检索、实现和验证第三/四问策略，只保留有证据支持的改进。本轮聚焦第四问上轮主动探针候选的尾部退化，第三问保持guarded_all。

- [运行前计划与采纳门槛](PLAN.md)
- [文献、项目来源与实现边界](RESEARCH.md)
- [实际结果及图表](RESULTS.md)
- [评分公式与方法解释](METHOD.md)
- [发布复核与暂缓原因](REVIEW.md)
- `risk_policy.py`：12项新候选；同一原始几何证书与公开观测接口。
- `results/*_design.json`：种子、配置、源码哈希、执行顺序。
- `results/*.jsonl`：逐场原始摘要；`q4_*`子目录保留代表场景与失败的动作日志。
- `results/geometry_audit.json`：独立构造的成对负观测与连续覆盖复核。
- `results/baseline_audit.json`：本轮包装基线与原研究控制器动作一致性核对。

阶段文件存在时实验脚本拒绝覆盖。恢复工作时先核对实际运行进程是否仍存活、阶段行数是否等于设计行数；不能仅因为暂时没输出就重新启动并覆盖数据。

完整重现应在新的实验副本中顺序执行（工作目录为仓库根目录）：

```text
python output/风险约束探针实验/experiment.py --stage smoke --workers 4
python output/风险约束探针实验/experiment.py --stage dev --workers 4
python output/风险约束探针实验/experiment.py --stage test --workers 4
python output/风险约束探针实验/experiment.py --stage stress --workers 4
python output/风险约束探针实验/experiment.py --stage cpu --workers 1
python output/风险约束探针实验/experiment.py --stage regression --workers 1
python run_risk_analysis.py
```

CPU阶段应等待其它实验停止后单独运行。分析脚本位于仓库根目录，以便在不改动已冻结策略树的前提下维护统计输出。先有开发选择，再使用全新确认种子；不得根据确认结果调整候选并沿用原确认数据。

目前是否采纳以`results/decision.json`和对应结果报告为准，缺失时代表尚未完成最终审查。即使全部工程门槛通过，也不构成全局最优或真实失败概率为零的证明。

本轮已完成4473次新场景阶段运行、6次历史反例复跑、3次新最坏场景复跑，全部完整清除且审计通过。另有4次基线一致性运行。新样本统计门槛通过，但旧严重退化未解决，最终不升级；第三问仍为guarded_all，第四问仍为q4_combo。
