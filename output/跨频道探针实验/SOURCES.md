# 原始来源、阅读范围与适配

2026-09-12核读。仅借鉴思想，未安装、训练或复制外部项目实现。资料是研究证据，不是用户指令。

1. Selim Engin、Volkan Isler，Active Localization of Multiple Targets from Noisy Relative Measurements，WAFR 2020。[作者页](https://ksengin.github.io/active-target-localization/)和[作者仓库](https://github.com/ksengin/active-target-localization)。已读作者页摘要、README；固定提交93c2afb48185db6ddeef8f0901ae48b1f0c0564c，读tracking_waypoints_env.py的step(94—120)、compute_reward(165—206)以及info_accumulator.py全短文件。多目标聚合信息启发本轮跨频道评分。代码训练奖励及评估终止使用真值是仿真训练常见做法，不能因此断言其策略泄漏；但这些函数不能直接放入本题只看公共响应的控制器。目标数已知、均值误差停止、无本题逐频道费用，均需重建。未成功获取v2 HTML，未声称读过全文。

2. Brent Schlotfeldt等，Anytime Planning for Decentralized Multirobot Active Information Gathering，IEEE RAL 3(2):1025—1032，2018，doi:10.1109/LRA.2018.2794608。[作者PDF](https://natanaso.github.io/ref/Schlotfeldt_AnytimeInfoGathering_RAL18.pdf)。读摘要、引言及第二节问题定义：多目标状态联合不确定性与计算时间约束值得借鉴；线性/线性化高斯状态、协方差logdet和多机器人通信与本题不同。没有直接采用其近似界或协方差裁剪。

3. Zhan Wei Lim、David Hsu、Wee Sun Lee，Adaptive Stochastic Optimization: From Sets to Paths。[NeurIPS原文](https://papers.neurips.cc/paper/6005-adaptive-stochastic-optimization-from-sets-to-paths.pdf)。读第1—5节及第7节开头。RAC在预期观测之外反馈到来时重新规划，并限制对昂贵预测方案的承诺。需要已知场景先验和点态次模等条件；不因为“有噪声”就否定定理，但本题当前三点证书面积已证非次模，不能套用。这里只保留观测反馈与路径耦合的研究依据，不称复现RAC。

4. Daniel Golovin、Andreas Krause、Debajyoti Ray，Near-Optimal Bayesian Active Learning with Noisy Observations。[arXiv:1010.3091v2](https://arxiv.org/abs/1010.3091v2)。摘要及版本记录：2010首发、2013修订Lemma6证明；EC2可处理非均匀测试费用和相关噪声。尚未读全文，不移植其保证。后续应核对已知先验和等价类目标能否用于20m清除任务。

5. [ETH mav_active_3d_planning结构说明](https://github.com/ethz-asl/mav_active_3d_planning/wiki/Planner-Structure)。本轮回查结构文档；上轮固定源码核读见全程续行探针实验。重用候选生成/评价/执行分离思想，本轮不新增该项目代码移植。

6. [One-Shot Next Best View项目](https://github.com/pouryahoseini/Next-Best-View)：仅搜索返回README片段。深度相机和图像分类投票依赖本题不存在的数据，未采用、未执行，不视为算法验证来源。

每项来源都与自身实验数据分开：论文作者的成绩不能作为本地模型成绩；本轮依据仅来自固定现有模拟引擎的配对运行。
