# 第三问冻结决策策略

新候选未通过全部采纳条件，best.json 保留 bounded；proposed.json 保留本轮冻结候选供复现。

从解压后的根目录执行：

```bash
python3 -m pip install -r requirements.txt
python3 run_decision_model.py --check
python3 run_decision_model.py --compare --seed 42 --count 13
```

默认使用本地合成模拟器。算法部署时不训练，价值模型如被选中则使用随包 JSON 树。所有日志写入 decision_learning/manual_runs。

复现冻结候选与两项对照的同图运行：

```bash
python3 run_decision_model.py --release decision_learning/release/proposed.json --compare --seed 42 --count 13
```

源码校验包括公开策略、仿真器与研究代码的冻结依赖。requirements.txt 固定数值库版本；更换平台后应重新进行动作一致性和运行检查。

官方演练由用户手动开启问题 3 后，可显式传入 `--backend official --robot-id <ID> --url <URL>`；本次未运行官方正式测试。

本轮成绩来自冻结 Linux 环境。Mac 抽样复跑均有效，但未达到动作/费用完全一致；坐标浮点差异可能改变合成 hashed 误差场的观测，具体诊断见结果报告。
