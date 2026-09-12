# 第四问：从第三问迁移，验证后保留原本地

本轮已经实际实现并比较八种组合。结论：**没有验证出稳定进步，继续推荐 `q4_combo`，不替换现有第四问默认入口。** 第三问已采纳的 `bounded` 不受本轮结论影响。

候选是有界动态双探针 `d1j0i0`。在 10–16 个源各 100 个全新同场场景上，本地 458.851 秒/源，候选 458.934 秒/源，候选平均慢 0.018%；配对节省 95% 区间 [-0.146%, 0.110%]。完整迁移 D+J+I 的开发集则慢 2.135%，未获确认资格。

- [详细迁移方法、实验设计、预先门槛](PLAN.md)
- [七种源数的结果、成本与压力对比](RESULTS.md)
- [为什么淘汰、反例和验证范围](REVIEW.md)
- [对比图](figures/comparison.png) · [最坏场景轨迹](figures/worst_routes.png)
- [逐场原始确认数据](results/test.jsonl) · [易读 CSV](results/confirmation_cases.csv) · [决策记录](results/decision.json)

## 直接试跑

在仓库根目录使用已经安装本项目依赖的 Python 环境，Windows/Mac 命令相同（Python 可执行文件路径按本机环境替换）：

```sh
python run_q4_transfer_model.py --strategy recommended --seed 42 --count 13 --profile 1
python run_q4_transfer_model.py --strategy candidate --seed 42 --count 13 --profile 1
```

`recommended` 和 `local` 都运行已核验等价于 q4_combo 的基线；`candidate` 仅用于研究回放，明确不是推荐替代版。种子、源数、布局、误差和朝向类型只传给评测环境，策略仅通过付费接口接收观测。原 `run_research_model.py --mode 4` 继续使用原本地推荐，不需要换入口。

## 复现与防止上下文丢失

本轮复用原模拟器。阶段：56 次冒烟、1120 次开发、24 次历史回归、1400 次确认、168 次压力、42 次串行耗时，共 2810 次。另有 7 次基线身份核验、2 次最坏场景回放、2 次 CLI 核验，总计 2821 次实际策略运行。基线与候选每场使用同一个场景 SHA；每次都核对清除率、可行域包含和独立逐动作计时。

`results/*_design.json` 保存全部配对与随机顺序。`selected.json` 在确认测试开始前固定候选；`frozen.json` 固定来源代码、题问配置和计划哈希；`source_snapshot.zip` 保存这些文件的原始字节；`canonical_source_hashes.json` 只允许 Git 的 CRLF/LF 差异，其他代码变化会阻止试跑。

完整重跑请先复制到**新的复现实验目录/仓库副本**，在那里恢复源码快照并另设结果目录，按 smoke → dev + regression → select → test → stress → cpu(workers=1) → analyze 顺序运行。阶段脚本发现已有结果会拒绝覆盖。不要删除这里的原始证据来“重跑”。

这是本地合成环境稳定性比较，不是官方成绩；未生成完整论文、Word 或 PDF。方案未获采用，源码和负结果仍保存，后续可以在新的实验中检验改进假设。
