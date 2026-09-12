# 第三问决策层学习实验

扩大候选宏动作、主定位测点评分和状态依赖的联合测量价值，按完整回合费用做多起点交叉熵策略搜索。具体目标与预设门槛见 [PLAN.md](PLAN.md)。这不是深度 PPO，也不是原有三参数 GP 调参。

实验代码只依赖冻结的第三问公开观测策略和现有本地仿真引擎。原 bounded 与 0.5 权重学习版分别保留为独立对照。所有实际结论以研究目录的 `validation.json` 为准；尚未得到结果时不能声明提分。

本轮最终比较汇合本目录的策略搜索与 `decision_value` 的反事实价值学习，统一使用另行预留的开发、确认和压力地图，流程见 [最终比较协议](reports/FINAL_PROTOCOL.md)。下面的研究命令单独运行策略搜索分支。

完成后的交付入口：

- [结果报告](results/REPORT.html)、[逐图结果](results/per_map_results.csv)
- [发布说明](release/README.md)、[独立运行包](release/q3_decision_policy.zip)
- 根目录 `run_decision_model.py` 默认加载 `release/best.json`；未通过全部采纳条件时保留原 bounded，冻结实验候选另存为 `release/proposed.json`。

```bash
python3 -m unittest decision_learning.tests -v
python3 -m decision_learning.pipeline --study decision_learning/runs/study_01 --create --workers 40
```

可用 `--stop-after screen|train|development` 分阶段执行；同一命令不带 `--create` 可恢复。完整正式默认预算：140 张训练图（固定 42 张子集用于候选搜索）、140 张开发图、700 张最终确认图、140 张误差结构压力图；目标数 10–16 等权。七个搜索起点，每起点 4 代、每代 12 个候选；另有 48 次 joint 随机搜索控制，与一个 joint CEM 起点的提议预算一致。重复候选缓存，按实际独立运行数报告。

`identity` 复现原固定参数学习版；`sensing`、`local`、`macro`、`joint` 为对应学习层。局内参数固定，但评分随可见状态/候选动作变化。运行时无训练、不读场景真值；真实总数仅用于离线评估归一化。

恢复会核对完整源码、数值环境、场景及策略签名；候选冻结后不能恢复训练。源码变化必须新建研究目录。每场运行保留完整压缩公开动作、候选决策、真值包含与清除几何事后审计、失败状态和微秒计费检查。

这轮只处理本地合成环境中的问题 3，不进行官方正式测试、不改第四问，不声称找到全局最优。

方法参考：

- [Mania, Guy & Recht：无梯度策略搜索](https://arxiv.org/abs/1803.07055)，用于说明策略参数空间搜索可以用于回合式强化学习；本实现没有照搬论文 ARS 算法。
- [Szita & Lőrincz：Noisy Cross-Entropy](https://doi.org/10.1162/neco.2006.18.12.2936)，交叉熵策略搜索的参考；本实现是有方差下限和均值平滑的有界 CEM，不外推文献任务的提升幅度。

只核验了上述文献摘要/出版元数据，性能论断以本仓库实际实验为准。
