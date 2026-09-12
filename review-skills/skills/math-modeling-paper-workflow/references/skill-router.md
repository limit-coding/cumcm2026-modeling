# 技能路由与角色归属

本表把已安装技能按“谁执行、谁审核、何时调用”编排。技能只是能力模块，不自动获得修改数据、对外提交或替代官方规则的权限。

## BZD 仓库的 16 个唯一技能

| 技能 | 主角色 | 使用阶段 | 保留用途 | 使用边界 |
|---|---|---|---|---|
| `bzd-modeling-workflow` | R0 总控 | 0–14 | 逐句任务台账、全题依赖图、闭环推进 | 赛事规则须另查官方来源 |
| `bzd-problem-translator` | R1 题意官 | 1 | 题面原句→输入/输出/约束/验收 | 不擅自补充题面没有的目标 |
| `bzd-modeling-ideas` | R3 建模者 | 4–7 | 候选模型、适配卡、备选路线 | 模型名不能替代机制与验证 |
| `bzd-problem-restatement` | R6 写作者 | 10 | 忠实、去解法化的题目重述 | 不提前夹带结论 |
| `bzd-ai-usage-disclosure` | R8 合规官 | 13 | 如实记录 AI 工具、用途、人工复核 | 只服从当届官方格式，不虚构记录 |
| `bzd-paper-format-checker` | R8 合规官 | 13 | 版式检查清单 | 固定阈值不是官方规则，不能机械扣分 |
| `bzd-abstract-checker` | R7/R9 | 10–11 | 摘要的任务、方法、结果、验证闭环 | 结果必须来自结果台账 |
| `bzd-problem-analysis-checker` | R7 审稿人 | 11 | 题意—分析—模型路线一致性 | 只报告问题，不静默改写证据 |
| `bzd-model-assumption-checker` | R5/R7 | 5/11 | 假设必要性、可检验性、影响面 | 假设不能伪装成观测事实 |
| `bzd-symbol-notation-checker` | R6/R7 | 9–11 | 符号、单位、上下标与全文一致性 | 以统一符号表为真值源 |
| `bzd-model-solution-checker` | R5/R7 | 7–11 | 公式、算法、实现、结果与验证的对账 | 不能以文字通顺代替数值复核 |
| `bzd-reference-appendix-checker` | R2/R8 | 10–13 | 引用、附录、代码清单与匿名化 | 引用必须验证实际支持关系 |
| `bzd-paper-aigc-auditor` | R6/R7 | 10–11 | 仅用于发现空泛、模板化、术语漂移和异常一致性 | 禁止输出“AI 概率”或以阈值证明作者身份 |
| `bzd-model-dictionary` | R3/R5 | 4–8 | 方法定义、适用条件、常见检验的速查 | 只作索引，关键方法仍查原始文献/文档 |
| `bzd-review-paper` | R7 独立审稿人 | 11 | 多视角缺陷清单与修复闭环 | 禁用学校、地区、导师等非论文质量加减分 |
| `bzd-cumcm-school-awards` | R0（隔离区） | 不进入质量链 | 仅作历史赛事信息线索 | 禁止据此预测获奖或评价论文质量 |

## 补充安装的 6 个科研技能

| 技能 | 主角色 | 使用阶段 | 引入的精华 |
|---|---|---|---|
| `hypothesis-generation` | R3/R5 | 4–5 | 观察、问题、假设、机制、预测、证据分离；竞争解释与可证伪预测 |
| `experimental-design` | R3/R5 | 5 | 先于数据/仿真冻结处理、对照、随机化、区组、重复和分析计划 |
| `exploratory-data-analysis` | R2/R5 | 2–3 | 缺失、异常、泄漏、分布、变换敏感性和数据适用性审计 |
| `statistical-analysis` | R4/R5 | 6–8 | 估计、诊断、不确定性、效应量与统计结论边界 |
| `scientific-writing` | R6/R9 | 9–10 | 论断—证据登记、结果/方法一致、负结果与局限、作者责任 |
| `peer-review` | R7 | 11 | 中性任务图、论断—证据矩阵、方法/统计/复现/伦理分通道审稿 |

这 6 个技能用于补足科学研究规范，不替代数模主流程。其本地脚本按离线、无凭证、无网络的边界使用；任何新依赖安装仍需另行评估。

## 核心技能与按需技能

- 默认核心：本技能 + `bzd-modeling-workflow` + `bzd-problem-translator` + `exploratory-data-analysis` + `bzd-modeling-ideas` + `statistical-analysis` + `scientific-writing` + `peer-review`。
- 研究/实验题追加：`hypothesis-generation`、`experimental-design`。
- 交卷前追加：全部 BZD 专项 checker，但其输出作为问题清单，不直接采用自定义分数。
- 隔离：`bzd-cumcm-school-awards` 的学校/地区/导师维度；`bzd-paper-aigc-auditor` 的作者身份概率；任何历史固定页数、比例或评分上限。

## 调用原则

1. 先由 R0 根据当前闸门选择最少必要技能，避免所有技能同时给出相互矛盾的模板。
2. 执行技能产出文件；审核技能只读取冻结产物并输出问题单。
3. 同一技能的经验阈值若与题面、数据、学科惯例或官方规则冲突，立即失效。
4. 所有自动检查必须提供定位证据；无法证明的问题标为“待人工复核”，不能当成事实。
