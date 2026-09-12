# 外部证据与迁移取舍

检索/核读日期：2026-09-12。以下只支持方法启发，不支持B题效果；本题效果必须由本地配对测试证明。

1. Agarwal, Tamjidi, Chakravorty. Motion Planning for Global Localization in Non-Gaussian Belief Spaces. arXiv:1511.04634v2 (2016). https://arxiv.org/html/1511.04634v2
   已实际阅读摘要、III、IV-A及IV-B1—4相关段落，特别是IV-B3逐模式预测和加权政策评价。借鉴多假设下评价动作及观察反馈后重规划。原文使用机器人位姿GMM、已知地图、Gaussian动态/观测和RRT*；本题是静止源、未知类型/朝向、有界误差，不能照搬其收敛证明或把我们的面积权重称为GMM后验。相关较早版本1506.01780只核读摘要，是同一研究线索，不算第二项独立实证。

2. Yang, Liu, Koga, Asgharivaskasi, Atanasov. Learning Continuous Control Policies for Information-Theoretic Active Perception. ICRA 2023. https://natanaso.github.io/ref/Yang_LearningActivePerception_ICRA23.pdf
   实际阅读引言、II及III-A/B，式(2)—(10)。借鉴状态依赖可见性对未来观测价值的影响。原文基于线性Gaussian观测、Kalman信息矩阵和传感器FoV；本题FoV属于发射源，不能直接使用其logdet概率公式或光滑FoV作确定排除。这里采用明确的检出/静默分支，未训练PPO。

3. 作者项目 https://github.com/JaySparrow/RL-for-active-mapping
   已核读README，确认其对应ICRA 2023论文和PyTorch/Unity工作流；子目录浏览返回错误，尚未核读实现源文件，未安装或运行项目。不把README描述当代码验证，也不复制其环境或模拟器。

本项目已有来源：output/主动搜索组合实验/policies.py 的probe_step中心预测、固定0.35二次移动权重，作为legacy对照；output/朝向联合记忆实验的持久外包作为joint对照与组合。新贡献是适配本题公开历史的混合类型/方向/接收半径假设，以及在合法双探针中按预期实际代价排序，不声称发明主动感知或多假设规划。

未采用：端到端强化学习训练与另建Unity模拟器，原因是与现有确定性安全约束和当前验证范围不匹配；高斯不确定性代替有界区域；根据预测静默直接硬裁剪；用源真朝向优化测点。
