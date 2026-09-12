# 来源与迁移边界（2026-09-12）

|来源|阅读范围|借鉴和限制|
|---|---|---|
|Bhattacharya等，2020，[Partitioned Rollout and Policy Iteration](https://arxiv.org/html/2002.04175v1)|摘要、截断rollout与终端估值描述|局部有限步基策略和截断余项；没有实现其神经网络、分布式策略迭代或无限时域模型|
|Sun等，TRO2020，[POMCP++](https://arxiv.org/html/2011.11836v2)，DOI10.1109/TRO.2020.3042129|摘要及部分可观测rollout说明|避免假设未来完全知道源位置；本轮假设位置只生成反馈，没有实现其MCTS或LIDAR模型|
|[JuliaPOMDP/POMCPOW.jl](https://github.com/JuliaPOMDP/POMCPOW.jl)|作者仓库README及配置接口|计算预算和基于belief的估值接口；不引入Julia，不声称执行或复现该项目|
|[AdaCompNUS/despot](https://github.com/AdaCompNUS/despot)，Ye等JAIR2017,58:231–266|README、POMDP模型/黑箱接口、参考书目|区分环境反馈接口和决策器；不引入C++规划器，未借用DESPOT性能保证|
|[Task-Oriented Active Sensing via Action Entropy Minimization](https://pmc.ncbi.nlm.nih.gov/articles/PMC6857841/)|页面首次可见，后续检索被验证码拦截；未完成技术核验|只记录后续研究线索，不计为已实现方法或理论证据|

本轮公式与代码为独立适配。5×3求积不是文献中的准确belief，假设未来常误差也
不同于真实测试的多种误差过程；局部中心策略不同于实际多目标动态测点策略。
这些差异只能靠本题独立配对验证，来源不能代替效果证据。
