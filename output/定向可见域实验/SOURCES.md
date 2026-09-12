# 本轮科研与开源来源审查（2026-09-12）

以下来源均实际联网核验，阅读深度逐项区分。没有下载运行外部仿真、训练模型或复制GPL代码。检索范围覆盖视场约束、角覆盖、区间集合推断、强化学习、协方差主动定位与重加权设计；只把适合本题且经本地验证的部分作为结果。证明见PROOF.md，本地性能见后续RESULTS.md。

|来源|实际阅读范围|借鉴/取舍|
|---|---|---|
|Arman Karimian, Roberto Tron. Bearing-Only Navigation with Field of View Constraints. arXiv:2009.07308v2, 2020；DOI 10.1109/LCSYS.2020.3048802. [摘要](https://arxiv.org/abs/2009.07308) · [HTML](https://arxiv.org/html/2009.07308v2)|摘要、引言、问题定义及视场约束式(4)–(6)、结论|借鉴把可见性写成合法测点约束。本题是未知源发射半圆，论文是移动相机看静态地标；不移植其流场或几乎全局稳定结论。|
|Ioana O. Bercea, Volkan Isler, Samir Khuller. Minimizing Uncertainty through Sensor Placement with Angle Constraints. arXiv:1607.05791v1, 2016. [原文](https://arxiv.org/html/1607.05791v1)|摘要、§1.1模型、§2.2可见性集合和相关推导段落|借鉴角几何与可见性分离。原目标集合是离散已知点，不拿其近似比证明本题未知连续源的搜索最优。|
|Lianjie Guo, Zaitian Gongye, Ziyi Xu, Yingjian Wang, Xin Zhou, Jinni Zhou, Fei Gao. Preserving Relative Localization of FoV-Limited Drone Swarm via Active Mutual Observation. IROS 2024, arXiv:2407.01292. [论文摘要](https://arxiv.org/abs/2407.01292) · [项目](https://github.com/ZJU-FAST-Lab/Active-Relative-Localization)|论文摘要和元数据、GitHub README的系统说明、active_obs开关与依赖说明|学习主动维持观测的系统分层，以及开启/关闭机制的消融方式。相机偏航控制、Kalman滤波和无人机编队不直接适用；未读全代码，未运行ROS。README显示GPL-3.0；未复制代码。|
|Selim Engin, Volkan Isler. Active Localization of Multiple Targets from Noisy Relative Measurements. WAFR 2020, arXiv:2002.09850. [作者项目页](https://ksengin.github.io/active-target-localization/) · [代码仓库](https://github.com/ksengin/active-target-localization)|作者页摘要、引用元数据、演示说明；仓库README和训练/评估入口|其信念状态聚合与长期定位目标可作后续研究。当前不引入需训练的策略，不将直方图信念当几何完备性证据；没有复现其性能。|
|IBEX team. Contractors, IBEX documentation. [文档](https://ibex-team.github.io/ibex-lib/contractor.html)|组合、传播、polytope hull、CtcExist/CtcForAll与自适应精度段落|借鉴全称约束和“不要漏可行解”的思路；本轮用特定凸几何公式消去连续未知位置，没有调用IBEX或声称Shapely提供区间算术保证。|
|Codac team. Catalog Of Domains And Contractors. [仓库](https://github.com/codac-team/codac) · [教程索引](https://codac.io/v1/toctree.html)|仓库介绍、应用和文档入口；检索到静态range-bearing定位教程入口，未逐段读该教程|列为未来区间位置/朝向联合推断工具候选；本轮不增加运行依赖、不声称已经实现Codac求解器。|
|Stephen Boyd, Lieven Vandenberghe. Convex Optimization. [作者网站](https://web.stanford.edu/~boyd/cvxbook/)|作者网站、书目信息及检索返回的第2章凸包/凸集片段；书PDF和独立slides直开失败|基本凸性概念的参考。PROOF.md的可见域有限顶点引理是本项目自行推导，不冒称在书中读到该定理，不引用未实际核对的页码。|
|Beniamino Pozzan, Giulia Michieletto, Mehran Mesbahi, Angelo Cenedese. An Active-Sensing Approach for Bearing-based Target Localization. arXiv:2311.10221, 2023. [摘要](https://arxiv.org/abs/2311.10221)|摘要与作者元数据|其加权最小二乘、Gaussian噪声、协方差优化是另一类路线；本题明确有界误差及方向静默，故不以协方差替代可行域安全边界。|
|Raktim Bhattacharya. Improving D-Optimal Sensor Placement for Bearing-Only Localization via Maximum-Entropy Reweighting. arXiv:2605.11116v1, 2026. [摘要](https://arxiv.org/abs/2605.11116)|摘要和元数据|来源分布重加权与Fisher设计解耦，可用于未来第三问分布敏感性研究；尚未测试，不改变本轮已冻结策略或把摘要收益当本地证据。|

## 从来源到实现的证据链

视场合法性（Karimian/Tron，Guo等）→将候选测点限制为保证可见域；角约束（Bercea等）→另以角收缩/成本排名，不用可见性替代信息量；全称可行性（IBEX）→针对任意源位置而非五点假设；基本凸性→本项目PROOF.md的解析内可见域；已有01/41代码→仅cost变体复用有限分支费用评分，明确其采样代理性质。

保留K的数学结论不等于采纳其控制策略。是否发布必须由本轮配对数据决定。日后论文分别引用概念启发、数学参考、项目来源；新引理写清本项目推导，不给引用“挂名”。

工作流继续沿用已读取的实验设计/统计技能，工具出处：Kassis等，Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents (2026), [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065)。这是工作流工具，不是本轮可见性定理来源。
