# 第四问 RL：冻结的局部动作价值策略

本目录是最终交付候选，基于 `q4_rollout_rl` 两轮完整分叉回放训练出的动作价值模型。先用140张开发图选定树模型，再比较12个预设执行配置；结果选择第二轮、拟合种子91、局部动作模式、预计节省门槛1秒、树间离散惩罚0。模型 SHA-256：`ed341d47e2509611dfe2060e7e2d0a3d8e7c9341a00aa0bb41a15e120e24d313`。

模型根据公开观测和候选动作预测后续费用差，动态选择局部探测动作；路线调度、覆盖终止和几何证书沿用 Combo35。不是只挑一个全局固定参数。训练可以在合成模拟器中复位做分叉回放，部署只读取公开接口，不访问真实位置、方向、数量或场景种子，也不会自动更新。

开发集在方法调整中被重复使用，因此如实标记为自适应开发。三条实验路线和主候选均在任何700张最终图、140张压力图测试之前冻结。不得根据这批最终测试重新选择参数或模型。三个拟合种子共享同一份回放数据，只检验拟合随机性。

## 运行与复现

日常运行使用 `learned_policy_runner/启动第四问Mac.command` 或 `启动第四问Windows.cmd`；网页通过 `jammer-simulator-web` 的启动网页脚本进入第四问选择RL。部署不需要 PyTorch、GPU 或 scikit-learn。

研究环境与版本见 `q4_rollout_rl/requirements.txt`，原始环境保存在各研究目录的 `environment.json`。在新的源码副本中复现，且不要携带已完成的 `runs/study_20260912`（开发入口会检查该原始保留集是否已打开）。从未打开最终分区的新研究目录运行：

```bash
python -m q4_value_selection.run develop --study q4_value_selection/runs/new_study --parent q4_rollout_rl/runs/new_study --workers 24
python -m q4_value_selection.run final --study q4_value_selection/runs/new_study --workers 24
python -m q4_value_selection.audit --study q4_value_selection/runs/new_study --workers 24
python -m q4_value_selection.analyze --study q4_value_selection/runs/new_study
```

准备父研究时遵循 `q4_rollout_rl/README.md`，但须先完成本阶段开发冻结，再启动所有最终评估。实际实验通过 `releases/run_q4_final.py` 将三个候选一起封存。源码和依赖变化时必须新建实验，不能复用原缓存。

完整可打开报告位于仓库根目录 `第四问RL评测报告.html`；每条研究的原始数据、动作、轨迹、模型及审计在 `runs/study_20260912`。这些大文件保留在本地和服务器，不进入便携ZIP；ZIP仅含独立推理程序与冻结模型。`releases/q4_evidence` 保存冻结日志、下载完整性和共同基线核验。

## 本轮独立测试结果

700张主测试与140张压力图全部有效。主测试相对 Combo35 平均节省 0.256%（1.169秒/源；Bonferroni校正95%区间 0.371～1.922秒/源），相对原Combo节省 0.963%。压力图平均节省 0.237%，区间包含0。

未通过全部预设升级门槛：改善不足0.5%，P95从611.467升至612.110秒/源；单图最大退步25.915%。因此提供实验选项，保留原默认策略。三个实验合计43,658次运行全部有效，11,987,557个公共动作均通过独立重放和计费审计；不是43,658张独立测试地图。
