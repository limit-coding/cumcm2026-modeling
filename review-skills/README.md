# 数学建模论文评审技能与工作流

本目录打包用于数学建模论文评审的本地技能与配套工作流，快照日期 **2026-09-12**。
包含 **23 个建模/评审技能 + 2 个宿主工具技能**，以及评分参考、原子检查表、脚本、模板和数据资源。
没有打包待评论文、用户实验数据、正式测试日志、账号凭证或本机运行时。

## 从哪里开始

- 全流程及审查路线：[`math-modeling-paper-workflow`](skills/math-modeling-paper-workflow/SKILL.md)。
- BZD 原版严格打分：[`bzd-review-paper`](skills/bzd-review-paper/SKILL.md)，配合 [`bzd-paper-format-checker`](skills/bzd-paper-format-checker/SKILL.md)。
- 此次整理的评审操作流程：[`docs/REVIEW_WORKFLOW.md`](docs/REVIEW_WORKFLOW.md)。
- 两套流程的差异与适用边界：[`docs/SCORING_MODES.md`](docs/SCORING_MODES.md)。
- 技能清单：[`CATALOG.md`](CATALOG.md)；来源及改动：[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。

## 安装

需要 Python 3.10+。安装脚本只复制文件，不执行技能中的脚本、不安装软件或依赖。

```sh
python scripts/verify_bundle.py
python scripts/install_skills.py --dry-run
python scripts/install_skills.py
```

默认安装 `skills/` 内的 23 个技能到当前用户的 `~/.codex/skills`，已有同名技能会跳过。
可以使用 `--destination /path/to/skills` 指定位置。只有显式传入 `--overwrite` 才会备份并替换已有同名技能。
每次实际安装前校验 SHA-256 清单；修改包后需重新归档，不应跳过校验。

`runtime-skills/` 中的 PDF 和 Tabbit 是原宿主能力的说明快照，**默认不安装**。
确认目标宿主拥有相应 API、CLI 和运行时后，才使用 `--include-runtime`；复制 SKILL.md 本身不会安装这些能力。
依赖说明见 [`docs/DEPENDENCIES.md`](docs/DEPENDENCIES.md)。

## 直接调用示例

```text
使用 $math-modeling-paper-workflow，轨道为 repair/review。
这是我有权评审的完整赛题、附件、论文和支撑材料。
先冻结逐问要求和证据台账，再检查模型、计算、实验、写作、格式及复现性。
输出逐项问题、页码证据和优先修改建议。
```

```text
使用 $bzd-review-paper 和 $bzd-paper-format-checker。
这是高教社杯全国大学生数学建模竞赛论文，启用严格格式审查。
按原版评分方法评审；将官方规定与技能经验阈值分开说明。
```

原版 BZD 的资格闸门、格式系数和 90% 封顶会影响甚至暂停评分；详见评分模式说明。
技能是辅助方法，不能代替当届官方规则或实际评委结论。

## 打包与校验

[`manifest.json`](manifest.json) 记录所有包内文件（清单自身除外）的 SHA-256、大小及来源快照。
GitHub 仓库的 `review-skills-bundles/` 提供完整 ZIP 和 SHA-256 校验文件。
