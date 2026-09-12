# 第四问：六层决策 RL 数值修复版

<!-- expanded-q4-result -->
## 完成结果

2240张独立主测试和224张压力图中，扩展模型全部有效。主测试平均 454.932 秒/源，Combo+ 为 462.239 秒/源，平均节省 **+1.581%**；相对上一轮局部RL节省 +1.192%。对Combo+的配对差值为 +7.307 秒/源，Bonferroni校正区间 +5.797～+8.879 秒/源。压力均值节省 +2.683%。

全部八项预设门槛通过，第四问默认启动入口采用扩展模型。 主测试单图最大退步 121.821%，平均改善不保证每局更快。全部结果来自合成模拟器。

扩展模型 `rl6` 选择第三轮、配置3，启用覆盖计划、路线调度、局部探测、共享观测、连续完成和现场扫描；预计节省门槛3秒、树间离散惩罚0.5。树间离散不是校准置信区间。权重 SHA-256：`3be29647713997fc6661653e6d1168bf57a75d6a9820241959d07d11e4ff21a2`。模型离线冻结，只用公开观测，重复演练不会自动训练。

原版与修复版共 68,991 次已完成运行，其中 68,990 次有效；全部 19,348,160 个公开动作通过独立重放。原版一次几何异常与350个中止计划保留。第一轮继承完整成功回报，后两轮继续采样，共33个修复版开发候选；加原版11项，共44项自适应开发比较。

[交互报告](../第四问六层RL评测报告.html) · [启动器](../learned_policy_runner/README.md) · [网页](../jammer-simulator-web/README.md)
<!-- /expanded-q4-result -->
本轮继续优化覆盖朝向、路线调度、局部探测、共享观测、连续完成和现场扫描。第一版在开发地图上发现一次GEOS覆盖片段合并异常，现保留全部原始记录，并在任何最终测试之前另立修复版。

修复采用保守回滚：失败的覆盖更新不扣除剩余区域，失败的交集判断不能用于剪枝或结束搜索。不会通过坐标舍入或扩大覆盖区域掩盖异常。原故障地图已恢复为13源全部清除，226个公共动作独立重放通过；另外14个常规配对案例、28次完整运行的动作、响应与计费一致，覆盖回滚和交集故障注入通过。

第一轮原版350张训练图、350次完整基线和13553个完整分支全部有效，继承其2446个状态的完整回报并锁定原始来源。重新拟合需精确还原第一轮权重哈希，然后重新跑开发比较，继续两轮各350张训练图。原280张开发图被反复使用，属于自适应开发；原版11个比较与修复版33个比较全部保留。2240张确认图和224张压力图均在最终候选冻结后运行。

具体设计、数值边界和统计门槛见[DESIGN.md](DESIGN.md)。推理只读取公开观测，不读取真实源、种子或总数，也不进行在线训练。

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m q4_decision_safe.run prepare --study q4_decision_safe/runs/new_study --origin q4_decision_rl/runs/study_20260912
python -m q4_decision_safe.run train --study q4_decision_safe/runs/new_study --workers 20
python -m q4_decision_safe.run final --study q4_decision_safe/runs/new_study --workers 20
python -m q4_decision_safe.audit --study q4_decision_safe/runs/new_study --workers 20
python -m q4_decision_safe.analyze --study q4_decision_safe/runs/new_study
```

研究阶段使用同一Python和依赖环境；模型拟合与模拟采样使用CPU。原版中止计划、所有已完成轨迹、修复版完整矩阵、源码与设计、模型、场景、公开请求响应和微秒费用均单独校验。最终结果与完整审计均已完成，详见上方结论与报告。
