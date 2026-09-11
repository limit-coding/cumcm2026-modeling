# 新一轮文献检索、迁移及证据边界

检索于2026-09-11；前轮12项来源保留在`../主动搜索组合实验/RESEARCH.md`，本表补充核验新方向。仅阅读下列明确标示的部分，不声称完整复现原论文。未复制外部算法代码。

|编号与一手来源|本次实际阅读|提炼、实现或暂不采用的理由|
|---|---|---|
|R1 Tan, Ghuge, Nagarajan (2024), [Informative Path Planning with Limited Adaptivity](https://proceedings.mlr.press/v238/tan24a.html), AISTATS/PMLR 238:4006–4014|出版页摘要与书目信息|少量适应性阶段可兼顾代价与计算；本轮end/late用公开搜索进度限制何时启用局部主动选择。并未实现论文分轮算法，本题未证明次模条件，不继承近似比。|
|R2 Vander Hook, Tokekar, Isler (2014), [Cautious Greedy Strategy for Bearing-only Active Localization](https://tokekar.com/pubs/vanderhook2014cautious.pdf), DOI [10.1002/rob.21499](https://doi.org/10.1002/rob.21499)|作者PDF摘要、问题定义、引言与相关工作，第1–5页|同时计算旅行和测量成本，避免含糊测量拖累整场。robust评分考察多个可能位置与误差，而非只预测中心。原文高斯与方向歧义模型不同，未用其协方差代替本题确定性可行域。|
|R3 Bertsekas (2020), [Constrained Multiagent Rollout and Multidimensional Assignment with the Auction Algorithm](https://arxiv.org/abs/2002.07407)|arXiv摘要与版本记录|保留可行基策略作为比较基准。trust/penalty保留原探针并约束偏离；这是谨慎改进启发式，不是完整rollout，更没有其不劣性保证。实现真实rollout需要对未观测分支及后续成本建模，现阶段不假装能知道未来。|
|R4 [Zhou Lab: Risk-Aware Planning](https://zhourobotics.github.io/projects/riskaware2/)|作者实验室项目页|均值与尾部风险分开衡量；沿用CVaR95和最大退化门槛。本轮没有实现其随机次模CVaR优化器。不是把单个最坏样本等同于总体CVaR。|
|R5 [miccol/ICRA2020Experiments](https://github.com/miccol/ICRA2020Experiments), Act, Perceive, and Plan in Belief Space for Robot Localization|作者仓库README、依赖和实验入口说明|借鉴用信念状态协调感知和行动的结构。它处理机器人自身定位，当前题目机器人位置已知，因此不引入其粒子地图或C++依赖；本轮只保留思想来源，不计为已复现算法。|
|R6 [Adaptive Informative Path Planning with Multimodal Sensing](https://arxiv.org/abs/2003.09746)|本轮重新核验摘要；前轮已有同源|计费传感器使用和旅行代价的联合决策支持共享阈值交叉实验。重复来源不计为新增算法，未照搬POMCP或气体观测模型。|

trust50/trust150与0.5偏移罚项是为本题提出的新启发式，不能写成上述作者给出的公式。其改进是否成立由同场跑分决定。保留与否必须回填实际实验门槛，而不是凭文献存在就采纳。

实验设计使用experimental-design技能协助制定分层、配对和开发/确认隔离。工具来源：[Kassis, Agarwal, He, Patel, Brueckner (2026), Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065)，已核对arXiv作者与年份。该来源只说明研究流程工具，不是本题策略有效性的证据。
