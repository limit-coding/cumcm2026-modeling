# 来源、实际阅读与取舍（2026-09-12）

|来源|读取范围|借鉴及不适用部分|
|---|---|---|
|Keith A. LeGrand, Silvia Ferrari. [Split Happens! Imprecise and Negative Information in Gaussian Mixture Random Finite Set Filtering, arXiv:2207.11356v1](https://arxiv.org/html/2207.11356v1)|摘要、I—III建模、IV-G负信息段、V-B检测概率式(53)—(60)|借鉴用视场解释负观测，以及检测概率必须进入推理。未采用GM/RFS滤波；本题是确定性检出、未知源朝向，外包公式由本项目推导，不能声称论文保证本实现正确|
|Codac团队，[Static range-and-bearing localization v1.5.7](https://codac.io/v1/tutorial/03-static-rangebearing/index.html)|Formalism和约束分解段；上一轮已核对[官方仓库](https://github.com/codac-team/codac)README与逆像/不等式示例|学习位置—朝向联合状态与保留全部可行解。本轮未安装Codac，也没有移植其区间算术保证；直接访问猜测的v2 manual子路径失败，不写成已读|
|Codac团队，[Getting started with intervals and contractors](https://codac.io/v1/tutorial/01-basics/index.html)|区间并的外包示例及浮点π提示|明确凸包并不等于精确并集；本轮凸包可以保真但会丢掉孔洞。没有使用教程命令或新模拟器|
|[Tracking Multiple Vehicles Constrained to a Road Network From a UAV with Sparse Visual Measurements](https://pmc.ncbi.nlm.nih.gov/articles/PMC8566948/)|只读取搜索摘要，正文遇到reCAPTCHA|提醒无观测可能是视场外或漏检，不可直接作位置排除。暂作线索，未用其推导|
|[Hypothesis selection with Monte Carlo tree search for feature-based simultaneous localization and mapping in non-static environments](https://journals.sagepub.com/doi/10.1177/02783649231215095)|检索返回第6节及6.1节关于状态相关检出概率的片段|负信息的适用条件参考；没有实现MCTS或非静态SLAM，不借用其成绩|
|项目内第四问exact、Research4和geometry4|当前代码和上一轮结构优化/可见域报告|保留原子成对探针、完整覆盖和费用约束；新增联合历史投影，不能把旧可见域测点集合当成源位置集合|

与既往方案的区别：旧可见域研究限制“去哪里测量”，本轮限制“源还能在哪里”；旧memory只记失败清除圆盘，本轮联合方向有信号/无信号历史；旧orientation-grid概率估值不是本轮连续分区的必要条件外包。控制器没有直接读取评测器真值、朝向、随机种子或源数量。

本轮600个连续朝向随机多边形例、12个半平面/分区边界例与2个超距/全向回退为自建几何核验，不是外部论文复现。任何新增阅读另记READING.md，不修改冻结的模型与门槛。
