# 联合集合研究来源与范围（2026-09-12）

|来源|阅读范围与启发|甄别与适配|
|---|---|---|
|[Codac tile-based localization](https://codac.io/tuto/cp_robotics/lesson_e_tiles.html)|Formalism、E.5/E.6并集约束、E.13固定点传播|借鉴多分支约束和重复传播；没有本题所无的地砖、里程计及朝向传感器，不照抄其动态模型|
|[Codac CtcVisible/CtcNoVisible](https://codac.io/manual/contractors/geometric/ctcvisible.html)|定义：观测点与障碍线段的可见性|是遮挡可见性，不是发射半平面；未直接采用该算子|
|[codac-team/codac](https://github.com/codac-team/codac)|README集合外包与投影示例，前轮已阅读|借鉴联合集合表示，未安装或执行其求解器；本轮浮点代码不是严格区间实现|
|[HyPaSCoRe](https://github.com/AaronEhambram/hypascore_localization)|仓库README中的粗/精定位结构及传感器要求|吸收区分可行集合与最可能姿态；剔除所需相机、LiDAR、GNSS及建筑地图，不引入概率剪枝作为安全判据|
|[Ceccarelli等2006章节](https://doi.org/10.1007/0-8176-4470-9_16)|出版社与作者学校元数据/摘要；作者PDF超时，全文尚未取得|确证书目信息，不能声称复现全文算法；检索所示集合分解仅作进一步阅读线索|
|[前轮负信息文献阅读](../朝向分区外包实验/READING.md)|LeGrand/Ferrari及Hoffmann等负信息分析|继续保留最小接收距离资格判定，未将随机漏检概率模型硬化成确定排除|

本轮改动由PROOF.md给出独立推导。动态里程计误差、未知机器人位姿、匿名数据关联均不属于当前B题模型，相关论文的实验数字不作为本题效果证据。interlatent机械臂平台、ICP地图定位及多机网络定位检索因输入条件不匹配，未选入实现。
