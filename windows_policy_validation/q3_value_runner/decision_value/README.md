# 第三问：反事实动作价值学习

在同一张训练地图、同一公开决策状态下，只替换一次宏动作，再按冻结旧策略完成整局。学习目标为替换动作导致的真实整局费用差；使用 27 个公开状态/动作特征训练可直接导出为 JSON 的树模型。

```bash
python3 -m unittest decision_value.tests -v
python3 -m unittest decision_value.reports.test_exact -v
python3 -m decision_value.collect --study decision_value/runs/study_01 --create --workers 16
python3 decision_value/reports/train_exact.py --study decision_value/runs/study_01 --workers 16
python3 decision_value/reports/audit_value.py --study decision_value/runs/study_01 --workers 16
```

训练 140 张完整地图中的 112 张用于标签采集和拟合，另 28 张用于完整回合闭环调节。候选动作包括每个已发现目标与每个待覆盖区；标签采集每个指定状态最多测试三种替代，候选选择过程不读取真实目标位置。三种树配置各 64 棵，介入阈值为 0、5、15、30 秒。配置、种子、源码、模型、场景及公开动作前缀都有可核对的指纹。

`--diagnostic` 仅采集每个目标数两张训练图，检查数据管线和动作替换空间。诊断中的事后最优分支需要已知仿真结果，不能当作可部署策略成绩。

模型预测的是在固定旧策略续策下的费用差。新策略连续介入后，状态分布和后续动作会变化，所以必须检验完整闭环回合；训练误差和单步标签不证明实际提速。

`train_exact.py` 修复树导出时 float32 比较阈值的舍入问题：保持拟合算法和控制器源码不变，把阈值编码为等价的 float32 网格边界。它验证每个阈值的相邻格点，并要求全部训练样本的导出预测与 scikit-learn 一致。首次导出失败及其模型文件保留在研究记录中。

共同开发选择、最终候选冻结、700 张独立确认地图和 140 张压力地图的比较见 [统一协议](../decision_learning/reports/FINAL_PROTOCOL.md)。执行入口在仓库根目录的 `run_decision_model.py`；最终 `best.json` 只在确认和独立审计完成后生成。

本分支不执行官方正式测试；全部数字均为本地合成场景结果。
