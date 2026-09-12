# 本轮来源审查：主动观测价值、预算与后续成本（2026-09-12）

实际检索覆盖传感器调度、主动感知、最优停止、反馈控制的信息价值、稀疏感知、次模优化、科学探测机器人和信息上界。以下是筛选后实际打开阅读的主要资料。检索结果不等于全文读过；未复现外部项目成绩、复制外部代码或引入新依赖。

|来源|实际阅读范围|吸收与边界|
|---|---|---|
|Sheeraz Ahmad, He Huang, Angela J. Yu. Cost-sensitive Bayesian control policy in human active sensing. Frontiers in Human Neuroscience 8:955, 2014. [出版方全文](https://www.frontiersin.org/journals/human-neuroscience/articles/10.3389/fnhum.2014.00955/full)，DOI 10.3389/fnhum.2014.00955|作者、摘要、引言及检索返回的C-DAC费用/Bellman段落；PMC直开遇验证页，出版方返回正文的公式检索未成功|借鉴以时间与切换等任务成本评估继续观测，不以纯信息量为目标。本轮是中心完成策略的费用代理，未求解其贝叶斯动态规划，不迁移人类实验结论。|
|Touraj Soleymani, John S. Baras, Sandra Hirche. Value of Information in Feedback Control: Quantification. arXiv:1812.07534, 2018. [摘要](https://arxiv.org/abs/1812.07534)|摘要、作者和版本元数据|借鉴按后续价值变化减去采样费用的事件触发思路。其Gauss–Markov/反馈通信设定与本题不同；不援引其全局最优或性能保证来认证本地启发式。|
|Daniel Golovin, Andreas Krause. Adaptive Submodularity: Theory and Applications in Active Learning and Stochastic Optimization. arXiv:1003.3967v5, 2017修订. [原始记录](https://arxiv.org/abs/1003.3967v5)|摘要、版本历史及v5对定理13修正的说明|仅作预算下按边际收益选择的概念参考。本题费用代理尚未证明自适应次模，不能声称贪心近似比。明确使用含修正的版本。|
|Brent Schlotfeldt, Nikolay Atanasov, George J. Pappas. Maximum Information Bounds for Planning Active Sensing Trajectories. IROS 2019, DOI 10.1109/IROS40897.2019.8968147. [作者托管PDF](https://natanaso.github.io/ref/Schlotfeldt_InfoBounds_IROS19.pdf)|摘要、引言、问题定义、定理1及可达集约束段落|区分费用启发式与严格可采纳下界；本轮travel代理并不是其A*下界。线性Gaussian可分离性不适用于这里的有界角误差多边形，未移植其最优性定理。实验室旧网页直开404，PDF正常可读。|
|Akash Arora, P. Michael Furlong, Robert Fitch, Salah Sukkarieh, Terrence Fong. Multi-Modal Active Perception for Information Gathering in Science Missions. arXiv:1712.09716, 2017. [摘要](https://arxiv.org/abs/1712.09716)|摘要与书目元数据|研究联合规划与传感器调度的长期目标；其Bayesian网络和MCTS并未在本轮实现，只作为后续方案参考，不以其表现作为本地收益证据。|
|expeditionary-robotics/informative-path-planning，维护者Genevieve Flaspohler、Victoria Preston. [仓库](https://github.com/expeditionary-robotics/informative-path-planning)，[myopic_experiments.py](https://github.com/expeditionary-robotics/informative-path-planning/blob/master/myopic_experiments.py)|README全文、myopic_experiments.py的配置与评测入口；该文件标注MIT|借鉴分离观测奖励、预算、规划时域及记录轨迹/信念/成本。发现该入口默认use_cost=False，不能将它直接叫成本最优算法；环境为Gaussian场，Python2.7兼容与GPy/dubins依赖不同，未运行或复制。|

## 本地机制对应

C-DAC与信息价值文献→travel/cautious两种任务费用代理；预算与边际收益→one/two真实停留点额度；开源项目的奖励/预算分离→3×3消融；41既有模块→预测器、原G_old与频道换频规则；本地bounded→搜索、主测量、安全判据和兜底。新公式是本项目对当前任务的近似适配，明确不由上述文献直接推出性能保证。

若实验不通过，保留来源及负结果不等于采纳其控制策略。归因以本轮开发消融和独立确认结果为依据，不能把“用了科研方法”当收益。
