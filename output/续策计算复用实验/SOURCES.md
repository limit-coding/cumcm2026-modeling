# 本轮来源与实际借鉴（2026-09-12）

1. Sztyglic与Indelman，Online POMDP Planning via Simplification (2021)。
https://arxiv.org/abs/2105.05296
已读摘要：用收益界加速树搜索并保持原选择。借鉴“先要求动作一致，再谈加速”的验证目标；
未实现其信息论奖励界或SITH-BSP，不引用其定理为本代码背书。

2. No Compromise in Solution Quality: Speeding Up Belief-dependent Continuous POMDPs via Adaptive Multilevel Simplification。
https://arxiv.org/abs/2310.10274 （v2，2024）
https://arxiv.org/html/2310.10274v2
已读摘要并打开全文，进一步阅读范围另记READING；其通过可收紧上下界保持相同动作。
本轮是精确删冗与缓存，不是该多层简化算法的复现，也不把旧续策的近似消除。

3. Python官方functools文档。
https://docs.python.org/3/library/functools.html
已读cache/lru_cache说明：缓存重复相同输入的返回值、键需可哈希、避免有副作用的函数，
注意生命周期和容量。借鉴为按数组精确字节的控制器私有有界缓存，自行实现以记录命中。

4. JuliaPOMDP/BasicPOMCP.jl，src/rollout.jl。
https://github.com/JuliaPOMDP/BasicPOMCP.jl/blob/master/src/rollout.jl
已读estimate_value及PORollout/FORollout接口，看到部分可观测和完全可观测估计器的明确分离。
用于审查本代码的假设源只能生成反馈，不能进入动作选择；未复制或运行Julia代码。

5. Online Planning Algorithms for POMDPs：
https://arxiv.org/abs/1401.3436
PMC全文入口https://pmc.ncbi.nlm.nih.gov/articles/PMC2748358/本轮遇验证码，不能声称读完正文。
搜索摘要提及重用树节点，此处仅作后续检索线索，不作为已实现方法依据。

本轮不复制外部代码。项目内复用冻结局部续策、原模拟引擎及01/41融合框架；源码清单另存。
