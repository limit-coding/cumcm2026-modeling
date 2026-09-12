# 来源核验与迁移边界

检索日期2026-09-12。以下均为第一方论文、作者仓库或作者课程；未运行外部项目。
实现为本项目独立编写，没有复制其规划器源码。

|材料|实际阅读范围|本轮借鉴|不适用或尚未实现|
|---|---|---|---|
|Freundlich, Mordohai, Zavlanos, ACC2015, DOI 10.1109/ACC.2015.7171807，[Duke作者机构记录](https://scholars.duke.edu/publication/1095119)|机构摘要及书目信息；未取得作者站点全文|把单源定位的局部费用放入多源切换费用中考虑|论文以Kalman协方差、局部/全局DP建模；本题有界多边形不能直接替换为协方差，未复现其DP|
|Garrett等，[Online Replanning in Belief Space](https://arxiv.org/html/1911.04577v2)，ICRA2020|摘要、VI节Reuse-Enforced Replanning及相邻算法说明|复用尚未执行计划的结构作为当前观测评价上下文|机器人操作、混合belief与PDDL任务不同；本轮没有实现其任务规划器或整体成功保证|
|作者项目[SS-Replan](https://github.com/caelan/SS-Replan)|README、依赖及src目录索引；未运行、未完成代码级审计|核验上一项确有可访问实现，避免把二手算法介绍当成实际开源复现|PyBullet、PDDLStream、机器人运动学工具链不引入本项目；不能声称复现该项目|
|Tan, Ghuge, Nagarajan，[Informative Path Planning with Limited Adaptivity](https://proceedings.mlr.press/v238/tan24a.html)，AISTATS2024，238:4006–4014|出版页摘要及软件链接|将重规划限制在宏动作边界，提示评价计算开销|其保证针对次模覆盖与特定随机模型；本题未证明次模性，不借用其近似比|
|作者项目[Informative-Path-Planning](https://github.com/rayen-t/Informative-Path-Planning)|出版方链接及仓库索引；未运行|保存对应实现入口供后续深入核查|没有从该项目提取或移植代码|
|Bertsekas，[2021 Rollout课程第5讲](https://stuff.mit.edu/~dimitrib/RLTopics_2021_Lect5.pdf)|Sequential improvement/consistency条件、相应单调性及缺失条件时反例|要求观测前后使用相同续策自由度，明确当前代理不具备rollout改进保证|没有计算全部后验分支下完整基策略，不能把候选称为有保证rollout|

本轮公式“固定待办路径的插入增量”和“观测前后对称插入”是自行提出的适配，
不是上述文章的原式。实验若失败，仅说明当前代理和候选在本题测试分布上失败。
资料中性能结论不作为本题证据；本题结论只由冻结代码和配对实测产生。
