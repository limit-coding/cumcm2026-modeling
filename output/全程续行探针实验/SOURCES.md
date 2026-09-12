# 检索、阅读与适配依据

核查日期2026-09-12；外部方法只启发设计，不证明本题收益。

1. Tan, Ghuge, Nagarajan. Informative Path Planning with Limited Adaptivity. AISTATS 2024, PMLR 238:4006—4014. [论文](https://proceedings.mlr.press/v238/tan24a/tan24a.pdf)。实际阅读摘要、1.1定义、1.2示例及第3节开头。借鉴限制自适应重规划频率、比较完整路径成本。原文依赖有限假设、已知先验、无噪声固定观测和单调次模覆盖；本题连续有界误差且先验未知，不能移植近似比。这里一个扫描点承诺不是复现其k轮算法，也不能把理论当本题稳定性保证。

2. [ethz-asl/mav_active_3d_planning](https://github.com/ethz-asl/mav_active_3d_planning)，[Planner Structure](https://github.com/ethz-asl/mav_active_3d_planning/wiki/Planner-Structure)。实际阅读README、结构文档，公开API固定提交11634e8325480ce5da36a78b23b917347c973613，核读三个C++文件：next_selector/subsequent_best.cpp、value_computers/accumulate_value.cpp、cost_computer/segment_time.cpp（均位于active_3d_planning_core/src/module/trajectory_evaluator）。前者递归评价后续分支而非只当前段；后两者支持累计价值/时间。借鉴候选合法性和价值评价分离，以及后续成本入账。未复制代码、未装ROS/Voxblox、未运行三维模拟器；其同分随机选项不用于本实现。

3. [ethz-asl/nbvplanner](https://github.com/ethz-asl/nbvplanner)。只读README，了解走向下一个视点后按新信息重建树；未读实现，不能称验证其代码。相关论文Bircher等ICRA 2016，1462—1468只作书目线索，本轮不引用其性能数字。

4. Choudhury, Gruver, Kochenderfer. Adaptive Informative Path Planning with Multimodal Sensing. ICAPS 2020, 30(1):57—65. [出版页面](https://ojs.aaai.org/index.php/ICAPS/article/view/6645)，doi:10.1609/icaps.v30i1.6645。核读摘要，PDF链接返回下载外层页，尚未核读正文。借鉴共同计入感知和移动代价，记作后续POMCP/任务rollout线索；不声称本轮实现该论文算法。

本地对照：上轮分支预测探针提供位置—朝向—半径公共假设，本轮仍调用该冻结函数。第三问路线边际价值/局部续策实验曾评估邻点与截断单源续策；本轮区别是第四问有信号/静默分支、整个剩余宏观任务路径代理和下一搜索点承诺。仍是启发式迁移，不宣称全局最优。
