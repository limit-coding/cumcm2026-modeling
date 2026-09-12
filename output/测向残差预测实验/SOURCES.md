# 来源、借鉴与不适用条件（2026-09-12）

1. Taghavi等，Multisensor--Multitarget Bearing--Only Sensor Registration。
https://arxiv.org/abs/1603.03450
本轮核对摘要与2016期刊元数据：偏置建模与多传感器融合。借鉴“明确建模偏置”问题意识，
没有移植其最大似然估计、多传感器条件或CRLB。此处是假设位置条件下的残差代理。

2. Shi、De Persis、Tesi、Monshizadeh，Bias estimation in sensor networks。
https://arxiv.org/abs/1905.08998
已读摘要及其可辨识条件表述。该文的网络拓扑条件不适用单机器人测向，作为不要宣称
偏置必然可辨识的反证提醒，不作本方法的理论保证。

3. Trajectory Optimization to Enhance Observability for Bearing-Only Target Localization and Sensor Bias Calibration。
https://www.mdpi.com/2313-7673/9/9/510
本轮检索摘要涉及位置与偏置联合建模和可观测性；正式页面返回429，未读完整正文。
只能作后续检索线索，不声称复现CBF或定理。

4. Trajectory Optimization for Target Localization and Sensor Bias Calibration with Bearing-Only Information。
https://koasas.kaist.ac.kr/handle/10203/318569
检索摘要明确提到常值加性偏置和可观测条件，入口要求JavaScript；没有把摘要当作实现细节。

5. 项目内reference_b.py有限角误差预测、transfer_policy.py的公开接口融合控制器；
本轮保留它们的真实几何与费用约束，只重新实现评分中的假设误差节点。原作者/项目来源
沿用output/01_41机制迁移实验/SOURCES.md，完整源清单由frozen.json给出。

不下载执行外部代码，不修改实际误差上界，不将有限分支称为已校准概率分布。
后续补充阅读与可读项目来源另记READING.md，不在冻结后更改策略。
