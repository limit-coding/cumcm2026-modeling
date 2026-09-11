# 扩大检索与取舍记录

检索日期：2026-09-11。检索涵盖主动方位定位、未知但有界误差、信息增益、适应性次模优化、遍历探索、POMDP/MCTS、多传感器模式选择与安全动作过滤。以下为核验后选用的12项一手材料/作者项目；同一框架的文档与示例不是12项独立算法。

只迁移能对应题目观测机制的思想；没有复制外部代码、安装训练框架或声称复现论文全部算法。正文所列是阅读到的摘要、相关章节或项目文档，不声称通读所有长篇论文。

|来源|读到的具体内容|本题提炼与限制|
|---|---|---|
|[Tokekar, 2014博士论文，第4章](https://tokekar.com/thesis/tokekar_dissertation.pdf)|有界方位误差，传感器布设与定位不确定性面积/直径，最坏情况分析|保留集合定位和最坏情况覆盖判据；探针选址可以优化，但不能用统计误差椭圆替代确定性清除证明。只读相关章段，非251页全文。|
|[Vergassola等，Infotaxis，Nature 2007](https://www.nature.com/articles/nature05464)|摘要：稀疏观测下通过期望信息增益选择搜索动作|启发共享测量与新区域扫描价值；本题没有气味浓度、风场模型，未照搬其贝叶斯气味后验。正文访问失败，依据可访问摘要。|
|[Golovin & Krause，自适应次模性](https://arxiv.org/abs/1003.3967)|只有满足自适应次模条件，贪心策略才有相应性能保证|启发减少边际收益很小的重复测量；本题未证明次模性，所以不声称近似比。|
|[Stone Soup传感器管理API](https://stonesoup.readthedocs.io/en/v1.9/stonesoup.sensormanager.html)|UncertaintyRewardFunction、ExpectedKLDivergence等动作评价接口|把观测价值和行动成本分开计算；本题采用半径收缩近似评分，不声称计算了KL散度。|
|[Stone Soup奖励函数源码](https://github.com/dstl/Stone-Soup/blob/main/stonesoup/sensormanager/reward.py)|按候选传感器动作预测不确定性下降|将原共享观测半径收缩阈值做单因素和组合测试，避免单凭距离选测量。|
|[Stone Soup自主源估计MCTS示例](https://github.com/dstl/Stone-Soup/blob/main/docs/examples/sensormanagement/Monte_Carlo_Tree_Search_for_Autonomous_Source_Term_Estimation.py)|选择、扩展、仿真、回传，在计算预算下作非短视决策|启发比较连续定位一步/两步/完成后再调度；这里只做有限动作承诺实验，并未实现MCTS。气体似然和粒子模型不适用。|
|[Adaptive Informative Path Planning with Multimodal Sensing](https://arxiv.org/html/2003.09746)|旅行成本与传感器使用成本分别建模，基于POMCP适应性决策|测量、换频、失败光学试探都计费；测试光学试探阈值和就地批扫，不能把零额外行走误当零成本。|
|[PlanetaryRobotics/ergodic-search](https://github.com/PlanetaryRobotics/ergodic-search)|Python/PyTorch遍历搜索，多个目标函数权重及机器人动力学|借鉴避免遗漏低访问区域的思想；方向覆盖仍用连续证书，未训练或使用其神经/优化轨迹。|
|[Ergodic Exploration Using Binary Sensing for Nonparametric Shape Estimation](https://sense-lab.github.io/pubs/pdf/2017RALAbPrHaMu_1.pdf)|接触/非接触二值反馈可以帮助主动估计形状|提示负观测也有价值；Q4仅迁移已证明安全的历史负信息，单次背向无信号不能当距离负证据。|
|[dmar-bonn/ipp-rl-3d](https://github.com/dmar-bonn/ipp-rl-3d)|RAL 2024动态图强化学习信息路径规划，开放代码与模型|任务状态随观测更新这一思想适用；3D训练分布和观测模型不匹配，因此未采用现成权重。|
|[JuliaPOMDP/POMCPOW.jl](https://github.com/JuliaPOMDP/POMCPOW.jl)|连续状态/动作/观测在线树搜索；需要生成模型和显式观测模型|没有把有限误差界擅自变成已知噪声概率；完整POMCPOW作为后续方向，本轮不引入Julia与树搜索计算负担。|
|[Safe Reinforcement Learning via Shielding](https://arxiv.org/abs/1708.08611)|用可行动作过滤层保证策略满足形式约束|本轮独立生成有证书的探针候选，再用启发式排序；这是结构借鉴，并未实现论文的形式语言合成或强化学习。|

另检索到一般SLAM、气味扩散控制、人体防摔、碰撞导航等材料。由于本题机器人自身坐标已知，且没有这些观测和控制变量，不纳入实现与有效来源计数。搜索结果中的论坛介绍和聚合转载不作为技术结论证据。

## 与第三问的关系

上一轮Q4保留了自己的方向搜索点，迁移了Q3的分步定位重调度、源数上限推断和最近安全清除点，但未开启清除地点的机会批扫。本轮s4_three_transfer更直接组合Q3的三项机制：共享测量、现场批扫、有限连续定位，再叠加方向证书可支持的历史负信息。s4_all另加入主动探针选择，其他候选逐项拆开，辨别究竟哪个机制有效。

Q3“当前区域与一个接收圆盘相减”具有全向接收依据。Q4要改成“被多个方向观测证据联合排除的区域”，这一区别使得同一个批扫动作的价值和可安全删除的区域完全不同。迁移的是决策逻辑，不是原代码中每条几何排除语句。
