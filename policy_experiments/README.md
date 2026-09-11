# Frozen Baseline + B3 Policy Experiments

所有新增代码、测试、日志、场景和审计记录均位于本目录。原有入口、控制器、参数和公共模块只读复用，不需要修改项目任何原文件。结果不自动合并、不修改 Git 分支、不提交、不连接官方演练。

## 冻结对象

- 主入口：`output/B题第三问/code/controller.py` 的 `Controller.run`。
- 本地启动：`run_b3_local.py`；官方启动：`run_b3_practice.py` → `output/B题第三问/code/run_http.py`。
- 参数：`output/B题第三问/results/selected_config.json`，不是 `Config` 的默认值。
- 公共几何：`output/B题第三问/code/geometry3.py` → `output/B题第一问/code/geometry.py`。
- 本次跑分接口：原 `output/B题第三问/simulator_v2/jammer_sim/{client,engine,protocol,scenario,analysis,server}.py`。
- 官方入口原本导入旧 `simulator/jammer_sim/client.py`；也保存其校验值。
- Git HEAD：`bc5b0296bec86d98153bff40dfb117efd053c3bf`。
- 主控制器 SHA-256：`e08422765dc54d248dd0c6e8bbe8e548b05bb451002210a9f3f6b79fb1337598`。
- 完整依赖 SHA-256 和选定参数：`audit/baseline_manifest.json`。
- 工作前全目录 16,293 个文件快照：`audit/before.json`；初始 Git diff/status 在同目录。原本已有 `README.md`、`DEVELOPMENT.md` 的修改，不属于本次改动。

每个任务运行前会检查冻结依赖的 SHA-256；不匹配立即停止。使用 `python -B` 和 `sys.dont_write_bytecode` 防止导入公共模块时写入原目录的缓存。

## 实施计划及参考规格

已完整阅读并逐页检查四页 PDF `output/B题第三问/B题问题3_两套Policy_Codex跑分规格.pdf`；提取文本和渲染图保存在 `reference/`。PDF 作为新增实验设计参考，原主 Policy 保持冻结。

1. 保存代码、参数、依赖和全目录文件快照；用原 `Controller` 跑一局，保存复现指纹。
2. 实现逐频道 PDF 状态机、共享单环搜索、模块化 localizer、三种 clear timing；新增冻结调度 localizer 消融对象。
3. 先做几何/状态边界测试与 2 场景 × 12 Policy smoke test；检查 HTTP/本地等价。
4. 使用预先选定的全新 seed `9101..9110`，四类布局、五种误差模型，共 200 个场景 × 12 Policy，开展 paired benchmark。
5. 核验所有日志、clear 证书、配对场景、时间分解；统一生成统计表与消融比较。
6. 使用最初同一场景复跑原 baseline，比较完整动作/观测/虚拟时间指纹；重新计算所有原文件校验值，并列出新增文件及修改列表。

## Policy 与隔离变量

| 注册名 | 搜索/调度 | Localizer | Clear timing |
|---|---|---|---|
| `frozen` | 原 Controller 原样执行 | 原 lookahead | 原行为 |
| `frozen_schedule_gain` | 原 run/scan/measure/share/clear | MEC reduction/time | 原行为 |
| `frozen_schedule_rollout` | 原 run/scan/measure/share/clear | one-step rollout | 原行为 |
| `pdf_immediate_{frozen,gain,rollout}` | PDF 逐频道单环搜索 | 三种独立变量 | 发现后连续定位，ready 后立即 clear |
| `pdf_deferred_{frozen,gain,rollout}` | 同上 | 同上 | 全部频道处理后精确 open-TSP 批量 clear |
| `pdf_hybrid_{frozen,gain,rollout}` | 同上 | 同上 | 固定 detour 阈值，余下目标最后批量 clear |

`frozen_schedule_*` 是实验子类，继承原主 Policy 的调度和动作方法，只在复制到实验目录的 `localize` 方法内替换下一检测点选择；保留原 18 步上限、低收益/第 4 步中心回退、测量共享及 clear 点选择。不对原类打 monkeypatch，不重写原模块。

PDF 同一个 localizer 下的三种 timing 可隔离 clear timing 的效果；同一种 timing 下的三种 localizer 可隔离定位效果。PDF 全方案与 frozen 的比较同时改变了搜索/频道调度，因此不能把总体差值归于某个单一模块。

## 算法与安全边界

`EmptySweepPlanner`：等角单环，当前点的极角作为起始相位，沿相邻环点走开放路径。用 999.5 m 的保守接收半径和包住真实 1800 m 圆域的多边形外半径作解析覆盖证书。对每个 n 取满足边界弧中点覆盖的最小 rho，同时要求 rho <= 999.5 保证覆盖中心。路径长度下界 `|r0-rho| + 2(n-1)rho sin(pi/n)` 可由径向首点和相邻访问达到。该长度随 rho 单调增加，因此无需数值优化 rho。枚举 n 直到检测时间 `5n` 本身已不可能优于当前最优值，不做无证据的固定截断。

`reference/ring_lookup.json` 提供 r0=0..3000、间隔25 m 的离线表；在线使用同一个解析计算得到准确当前半径的选择，避免插值误差。每个频道单独维护覆盖证据，所有 no_signal 后还检查连续剩余几何确实为空。搜索不跨频道复用不存在证据。

`TargetLocalizer`：只接收当前位置与保守可行域，候选点保证整个多边形都在 999.5 m 内。gain 使用固定 seed 的面积加权三角形采样（4个样本加中心），模拟 -1/0/+1° 和 0.01° 量化，按期望 MEC 半径减少/移动及检测时间排名。rollout 每个候选向前模拟一次观测，未 ready 的分支再由紧凑 gain 策略选一步；第二次仍未 ready 时使用公开的半径减半终端时间估计。它是有限样本启发式，不是精确期望或完成时间保证。所有 timing 共享完全相同的 localizer，避免同时改变目标函数。

真实 clear 判断只使用完整可行域 MEC <=19.8 m，不使用采样判断。沿用原几何的 1.0051° 保守误差包络，包含 ±1°、量化与数值余量。near 建立以检测点为中心、半径 5 m 的保守区域；Deferred 仍只登记 ready，不偷偷立即 clear。所有 clear 失败、无信号矛盾、定位超限都退出并标记失败。

Deferred 使用固定 ready MEC 圆心，Held-Karp 精确 DP 求当前点出发、无返回边的开放 TSP（最多16点）。clear 不切测向频道。Hybrid 估计当前点 X 通过 ready 点 C 再去已计划下一搜索首点 N 的额外移动时间 `(d(X,C)+d(C,N)-d(X,N))/5`，不超过10秒则立即 clear；阈值预先固定，没有依据 benchmark 调优。最后一频道没有搜索后继时按立即 clear 处理，再批量处理积压目标。

完成判定严格使用实际成功 clear 16 个，或全部频道已 EMPTY/CLEARED。仅 ready 16 个不会被误算为 clear 16 个。PDF 1 的16目标提前退出可能使它比 Deferred 少做尾部空频道搜索，这是规格允许的 clear timing 后果；报告不将它归为 TSP 收益。

## 公平性与输出口径

所有 Policy 读取同一个落盘场景文件，每个任务有独立 Session、Robot、随机误差场和串行动作日志；模拟器使用原 Limits（1200秒程序时限、360000秒虚拟时限），不修改规则。批量任务可以使用多个本地进程，但每局动作串行。Policy 仅接收动作回调及公开响应；目标真值由独立评估器在运行结束后核验，不传给 Policy。

本地与 HTTP 共用同一个原 Session；HTTP smoke 对照动作和观测指纹。主批量使用本地协议传输减少网络开销，正式指标仍来自相同微秒舍入的虚拟计时。程序 wall time 单独保存，不混入虚拟时间。

- 主平均定位清除时间：**每局总虚拟时间 / 已清除目标数**；mean、median、P90、P95、worst、std 以案例等权汇总。
- 另保存每个目标首次 direction/near 返回到 clear 完成的时间，明确展示 Deferred 的等待代价；这个延迟指标不是官方平均计时口径。
- 每局总虚拟时间、移动距离、measure 次数、切频次数、clear 成功/失败数均有全套分位数。
- 移动/measure/切频/光学/激光成本与原模拟器真值、公开日志独立核账；移动再分搜索、定位、clear 三阶段。
- 通过条件：策略正常完成、评估器清除率100%、clean exit、日志完整、全部计时相符、零 clear 失败。漏目标策略无资格排名，即使平均值小。
- `comparison.csv/json/md` 为汇总；`paired.csv` 为逐场差值；`strata.json` 为布局/误差分层；`rows.json` 为全部原始指标。
- 每个 Policy/案例目录独立保存 `events.jsonl`、`decisions.jsonl`、`phases.jsonl`、`truth.jsonl`、`summary.json`。`truth` 只属于评估器。
- `trace_validation.json` 核验 ready 证书、真目标包含、batch 顺序/距离、阶段核账和场景配对。

结果只代表自建合成场景，不能用本次 seed 冒充官方案例，也不能直接与用户在不同场景观察到的180–250秒比较。

## 复现与扩展

在仓库根目录运行。依赖复用当前环境 `numpy`、`shapely`、`scipy`；无需安装或修改原配置。

```bash
python3 -B -m policy_experiments.tests
python3 -B -m policy_experiments.runner --suite my_smoke --seeds 9001 --layouts uniform boundary --errors smooth --workers 4 --policies frozen frozen_schedule_gain frozen_schedule_rollout pdf_immediate_frozen pdf_deferred_frozen pdf_hybrid_frozen pdf_immediate_gain pdf_deferred_gain pdf_hybrid_gain pdf_immediate_rollout pdf_deferred_rollout pdf_hybrid_rollout
python3 -B -m policy_experiments.validate_results policy_experiments/results/my_smoke
python3 -B -m policy_experiments.audit
```

加 `--backend http` 在临时本地端口启动同一模拟器进行接口验证。`--suite` 必须是全新目录，已有结果不会覆盖。大规模运行的确切参数与源码 SHA-256 见对应 `manifest.json`。

增加 Policy 时只修改本实验目录，通过 `policies.register(name, factory)` 注册工厂。工厂签名为 `(transport, frozen_config_dict, decision_log) -> object`，对象提供 `run() -> dict`，至少返回 `complete` 和 `stop_reason`。控制器不应导入模拟器真值模块、读取案例/评估日志或写原项目目录。可选 `phase` 属性取 `search/localize/clear`，用于阶段统计。同场景并行基于 `ProcessPoolExecutor`，每个 worker 独立载入 Policy。扩展后继续执行相同 smoke、paired、完整性审计流程。

## 本轮交付

先读 [FINAL_REPORT.md](FINAL_REPORT.md)。正式结果位于 `results/paired_200/`，最终smoke为 `results/smoke_final/`，HTTP对照为 `results/http_smoke/`；`results/smoke/`保留早期排错记录，不参与正式结论。前后baseline留样为 `results/baseline_before/`、`results/baseline_after/`；最终代码完成后的再次复跑为 `results/baseline_final/`。

注意 `audit` 的退出码反映**整个工作区**是否完全未变化。此次 `baseline_passed=true`，但在根目录 .DS_Store 及其他第二问工作目录检测到外部变化，故全工作区 `passed=false`、命令退出码1。不要为得到绿色状态而还原其他任务文件。具体变更单独见 `audit/after.json`。
