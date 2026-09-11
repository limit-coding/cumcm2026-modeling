# 来源、阅读范围与迁移边界

检索日期2026-09-12。本轮首先学习用户项目，外部论文用于检查机制与推论，不把相关题目自动视作复现。

## 用户项目的直接实现来源

- 01：`output/B题第三问/code/controller.py`与`selected_config.json`。读取完整控制循环、localize/share/scan及clear_point调用。主要借鉴轻量规则、收缩不佳回退和连续完成局部任务。
- 41：冻结项目的`b3_policy_lab/active_snapshot.py`、`ACTIVE_B.md`、`catalog.json`与`active_snapshot_source.json`。已读取完整约300行源码，原字节副本为reference_b.py；准确锁定λ=0，其余Options见PLAN。移植sensor_candidates、predict、extra_bundle、information_step，主动动作仍通过本地接口，不复制评估器真值。
- 设计方案：Git提交f7bd06b中的`active_policy_b/PROTOCOL.md`。原400场是固定旧测试场景，不能称完全未见的盲测；当前新实验用互斥种子。其引用FINAL_REPORT.md未在当前Git树找到，原摘要中的性能数字按来源声明处理。
- 本地：GuardedFusion的覆盖区域、等待时间惩罚与逐步重规划保留。已有`01_41与本地三方对比_20260912/三方对比分析报告.md`用于定位优势和最坏反例，不直接套用其历史均值作为本轮结果。

## 外部核对

|来源|实际读取范围|本题可以借鉴什么／不能声称什么|
|---|---|---|
|Bishop等，[Optimality analysis of sensor-target localization geometries](https://www.sciencedirect.com/science/article/pii/S0005109809005500)|搜索返回的出版方摘要和bearing-only/discussion片段；直接页面403，未读全文|局部信息几何与相对距离/角度都有关；不把Fisher/CRLB最优当作有界角误差可行域覆盖证明。没有从未读取的公式推导本题数值。|
|Tan、Ghuge、Nagarajan (2024)，[Informative Path Planning with Limited Adaptivity](https://proceedings.mlr.press/v238/tan24a.html)|正式摘要、出版信息与搜索提供的引言片段|有代价的信息收集应联合路线考虑，分段适应与每次重规划可比较。本轮有界插点不是该文的子模覆盖算法，也无其近似比保证。|
|同作者2026扩展版，[INFORMS Journal on Computing](https://doi.org/10.1287/ijoc.2024.0893)，[配套代码与数据](https://github.com/INFORMSJoC/2024.0893)|出版方摘要/版本说明和GitHub README的复现流程|核对2024会议版与2026扩展版关系；参考问题编号/适应轮数与结果分析分离的记录方式。未运行其Gurobi/路径实验，未复制外部代码。|
|Laroche、Trichelair、Tachet des Combes (2019)，[Safe Policy Improvement with Baseline Bootstrapping](https://proceedings.mlr.press/v97/laroche19a.html)，[作者代码](https://github.com/RomainLaroche/SPIBB)|正式摘要、出版信息、作者仓库README|在不确定时保留基线的视角支持审查单场退化；本题不是离线有限MDP，当前约束预算不继承SPIBB概率保证。没有训练或实现SPIBB。|

有限绕路的数学含义只有每次插点的路长增量上限；后续目标顺序、测量次数和信息误差仍会变化，所以“限制30m即可保证整场不退化”是不成立的推断，必须配对验证。

流程使用experimental-design与statistical-analysis技能；引用工具来源：[Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026), Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065)。本轮重新核对arXiv当前作者与年份（v2），不是将流程技能作为算法有效性证据。
