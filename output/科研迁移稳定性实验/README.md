# 文献借鉴、每源数100组稳定性与第四问迁移

**最终选择：第三问保留 `guarded_all`，第四问采用本轮总体更快的 `q4_combo`。** 第三问新候选仅节省0.037%，95%区间[-0.224%,0.303%]，没有确认改善，且串行程序均值从0.679s增至1.598s。第四问总时间从5923.30s降至5776.56s，节省2.477%，95%区间[2.110%,2.815%]；各源数层均值和P95均下降。它不是逐场最优：700场胜率77.9%，其中一局退化218.46%，详见下方反例。

本轮4949次本地实验运行均通过完整清除、位置包含性和计时审计；最终工厂另做6次回放，动作和耗时与记录一致。题面规定的光学试探可以失败并收费，所谓“全部通过”指整场完整清除及审计，不表示每次光学尝试必成功。

本轮研究与实现基于现有第三问融合版和第四问定向源控制器。每问分别按10—16个源，每种数量100个全新场景测试；所有方案使用相同场景、半径、误差，第四问还固定同一朝向字典。

- [最终分层数据、区间、P95与可视化](稳定性结果.md)
- [文献检索、用户要求与冻结实验计划](ANALYSIS_PLAN.md)
- [候选方法及第四问迁移的详细说明](METHOD_SPEC.md)
- [第二轮技术复核](REVIEW_LOG.md)
- 最终采用决定：`results/final_decision.json`；完整交付校验：`results/delivery_verification.json`。

## 第四问收益与反例

迁移采用了分步定位后重新调度、已检出数达到题目上限时停止搜索未知频道，以及保留原方向覆盖证据的裁剪。平均移动耗时从4317.48s降至4186.41s，减少131.07s；测量耗时减少14.24s，换频和光学成本也略有下降。单工作进程测得程序均值从0.239s增至0.327s，P95从0.286s增至0.454s；这些CPU数据来自另21个固定场景，不与机器人虚拟任务耗时混算。

额外84个极端方向压力场景中，原版与迁移版共168次全部完成；迁移版平均总时间6345.62s，原版6452.67s。这些压力场景不包含在每源数100个正常混合场景之内。

最差相对退化案例为seed=426013：16源、4个定向源、聚集布局、固定hashed空间误差。原版1587.79s、3次批扫，迁移版5056.54s、20次批扫；两者都完整清除，几何审计通过，复跑动作哈希一致。分步调度改变了后续观测位置，迁移版最后一个源到4626.97s才检出，触发了额外搜索。原版最后一个源1120.30s已检出。此案例说明，在少数聚集环境中，先完成附近目标的完整追踪可以更快发现其余源；总体均值与P95优势不能升级为逐场保证。

![第四问最差相对退化路线](figures/q4_worst_case.png)

反例只用于审查和报告，没有把最终700场反向用于调整参数。若后续继续研究聚集场景的调度保护，应另设开发集及新的确认集；当前结果不声称解决全局最优问题。

## 使用最终推荐版本

在仓库根目录，使用已安装 `requirements-b3-fusion.txt` 的Python环境：

```text
python run_research_model.py --mode 3 --seed 42 --count 13
python run_research_model.py --mode 4 --seed 42 --count 13
python run_research_model.py --mode 4 --seed 42 --count 13 --baseline
```

Windows也可以将 `python` 替换成 `.venv/Scripts/python.exe`。每组对比保持mode、seed、count、layout、error、profile完全一致。

这是本地复现入口，复用原有评价引擎，不连接官方服务。`count` 和 `profile` 仅供评价器构建场景，控制器并不接收真实源数或朝向。公开策略入口是 `released_research.create_controller(mode, transport, decision_log)`，可接受现有HTTP适配器的公开响应接口；正式HTTP联调不包含在本轮本地稳定性验证中。

## 复现全部实验

```text
python output/科研迁移稳定性实验/run_stability.py --mode 3 --stage dev --workers 6
python output/科研迁移稳定性实验/run_stability.py --mode 4 --stage dev --workers 6
python output/科研迁移稳定性实验/run_stability.py --mode 3 --stage test --workers 6
python output/科研迁移稳定性实验/run_stability.py --mode 4 --stage test --workers 6
python output/科研迁移稳定性实验/run_stability.py --mode 3 --stage stress --workers 6
python output/科研迁移稳定性实验/run_stability.py --mode 4 --stage stress --workers 6
python output/科研迁移稳定性实验/run_stability.py --mode 3 --stage cpu --workers 1
python output/科研迁移稳定性实验/run_stability.py --mode 4 --stage cpu --workers 1
python output/科研迁移稳定性实验/verify_rules.py
python output/科研迁移稳定性实验/analyze_stability.py
python output/科研迁移稳定性实验/verify_release.py
```

首次或干净目录复现还须分别执行 `--stage smoke`；CPU测试时不要同时运行其他实验。为保留已有证据，建议复制项目到新目录再复现；历史结果是输入证据，不应手工修改。

## 数据说明

`q3_cases.csv` / `q4_cases.csv` 是逐场数据；`q3_stability_by_count.csv` / `q4_stability_by_count.csv` 包含均值、标准差、CV、中位数、P90、P95、最差、成本与CPU统计。`q*_paired_gain.csv` 保存逐源数配对胜率、区间和最差退化种子。`q*_test_design.json` 保存完整场景参数、运行顺序、控制器版本哈希。`q*_selected.json` 是读取最终测试结果之前生成的开发选择记录。

正常第四问测试始终同时包含全向和定向源；0%/100%定向场景放在独立压力集。全部结果为合成场景，不是官方演练或正式成绩。此目录只有方案、代码、数据、图表和Markdown，没有生成完整论文、PDF或Word。
