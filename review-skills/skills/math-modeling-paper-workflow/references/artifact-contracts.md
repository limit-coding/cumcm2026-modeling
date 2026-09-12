# 产物与证据合同

## 推荐目录

```text
project/
├─ problem/                 # 赛题与官方规则快照，只读
├─ data/raw/                # 原始附件与哈希，只读
├─ data/interim/            # 可重建的解包/转码/连接中间产物
├─ data/processed/          # 模型输入、数据字典与清洗日志
├─ planning/                # 规则、要求、事实、分析计划、依赖图
├─ research/                # 检索日志、筛选表、来源提取与许可记录
├─ src/                     # config + problem_1..N + 公共工具
├─ results/                 # 机器可读结果、运行元数据、验证报告
├─ figures/                 # 图片、图源数据、可编辑/矢量源
├─ paper/sections/          # 分章源文件
├─ paper/references/        # 文献库与检索核验记录
├─ review/                  # 验证、独立问题单、修复记录、质量报告
└─ release/                 # 最终 PDF/DOCX 与提交包
```

现有项目不必强制改目录，但必须建立同等清晰的映射。不要复制同一事实到多个“权威”文件；指定唯一真值源。

## 十六份核心合同

| 合同 | 何时建立 | 核心字段 | 作用 |
|---|---|---|---|
| `RULE_SNAPSHOT` | 开局 | 当届规则链接/文件、查询日期、适用范围、模板/页数/AI/匿名/提交要求 | 让历史经验让位于当前官方规则 |
| `PROJECT_BRIEF` | 开局 | 赛事、年份、语言、截止、轨道、负责人、版本、风险 | 防止任务和规则串台 |
| `REQUIREMENTS` | 读题后 | id、原文锚点、要求、输入、输出、约束、验收、责任人、状态 | 防漏问和任务降维 |
| `DATA_CATALOG` | 数据摄入 | 文件/表/字段、哈希、许可、原始/中间/处理层、生成脚本 | 确保全附件与可追溯性 |
| `DATA_FACTS` | 数据画像后 | id、值/范围、单位、来源、角色、版本、处理 | 分离 observed/fact/assumption |
| `SEARCH_LOG` | 检索时 | 问题、数据库、查询式、日期、命中、纳入/排除、全文状态 | 防选择性引用和不可复查检索 |
| `ANALYSIS_PLAN` | 完整求解前 | 假设/竞争解释、切分、指标、检验、敏感范围、停止规则、偏离记录 | 区分预先计划与事后探索 |
| `PROJECT_STATE` | 总体方案后 | 参数、符号、单位、种子、前问结论、风险、版本 | 防跨问漂移 |
| `MODEL_SPEC` | 每问建模前 | requirement_ids、假设、目标、约束、方法、算法、验证、备选 | 让编码忠实于模型 |
| `METHOD_CLAIMS` | 建模/写作同步 | claim_id、论文声称、实现证据、禁止替代、状态 | 防“说一套做一套” |
| `RUN_MANIFEST` | 每次正式运行 | 数据/代码/配置/环境版本、命令、种子、状态、产物、哈希 | 形成计算溯源 |
| `all_results` | 每次运行 | 指标、单位、参数快照、数据版本、运行时间、证据等级 | 全文数字唯一真值源 |
| `CLAIM_EVIDENCE` | 解释/写作时 | 论断、范围、来源定位、强度、限制、审核状态 | 防过度结论和引用错配 |
| `FIGURE_MANIFEST` | 规划到写作 | fig_id、要回答的问题、数据键、图型、脚本、文件、章节、状态 | 防漏图、游离图和图型降级 |
| `REVIEW_LOG` | 每次审核 | issue_id、视角、严重度、证据、影响、修法、负责人、状态 | 形成闭环而非口头挑错 |
| `QUALITY_REPORT` | 交卷前 | 各闸结果、未决风险、规则核对、构建信息、发布结论 | 最终放行依据 |

## 要求矩阵最小示例

```yaml
- id: P2-C3
  source_anchor: "题面第2问第3句"
  requirement: "在容量约束下给出调度方案"
  input: [demand, capacity, travel_time]
  output: [schedule, total_cost]
  constraints: [capacity]
  acceptance: "全部任务被分配且每车载荷不超容量"
  owner: modeler
  evidence: [model_spec_p2, src/problem_2.py, results.p2.constraint_audit]
  status: planned
```

## 结果台账最小示例

```json
{
  "problem_2": {
    "data_version": "sha256:...",
    "method": "MILP",
    "parameters": {"seed": 42},
    "metrics": {
      "total_cost": {"value": 1234.5, "unit": "CNY", "evidence": "run_2026..."}
    },
    "checks": {"feasible": true, "capacity_max_violation": 0.0},
    "claim_level": "supported"
  }
}
```

## 真值层级

1. 题面、官方规则和原始附件是一级真值；保留原文锚点与文件哈希。
2. 经脚本生成的数据画像和清洗日志是二级真值；任何人工修订必须留痕。
3. 运行得到的结果台账是论文数字的唯一权威源。
4. 图表、正文、摘要和答辩材料是结果台账的下游表达，不能反向修改结果。

## 跨阶段交接格式

```text
阶段：
输入及版本：
采用方法与关键参数：
输出文件：
必须复用的关键数字/符号：
验证状态：
风险与待定：
下一责任人：
```

## 修改影响链

- 改题意解释：重新核对要求矩阵，通常影响所有下游。
- 改数据清洗：重跑所有依赖该数据的模型、图、检验和文字。
- 改模型/参数：重跑代码→结果→图→结论→章节→摘要→检验。
- 只改论文表述：数字和方法不变；若冲突，以真实结果为准并升级为技术问题。
- 补图：先更新 manifest 与图源数据，再生成并引用。
- 改格式：只改模板/样式层，不触碰计算结果。
