# 第三问自建模拟器

这是第三问的本地实验环境，用于调试搜索算法、在同一场景上比较策略，以及分析漏检、定位误差和耗时来源。实现依据项目内 B 题正文和两个官方附件。场景、误差场和实验结果均为自建合成数据。

模拟器只需 **Python 3.10 或以上**，没有第三方依赖。支持本地函数调用和 HTTP 两种后端，策略使用同一套 `enter / measure / clear / exit` 操作。附带一个有连续覆盖依据的保守搜索基线，以及可拖动时间轴的离线回放页面。

## 最快开始

在本目录打开终端：

```bash
python3 run_demo.py
```

Windows 可以运行 `python run_demo.py`、`py -3 run_demo.py`，或双击 `运行演示.cmd`。每次自动创建新的运行目录，终端会打印 `replay.html` 的完整路径；用浏览器打开即可查看路线、逐步动作、各项耗时与目标真值。

本次已生成的演示位于 `runs/demo_seed42/replay.html`。种子 42、均匀布局、平滑误差场，15 个目标全部清除。完整任务虚拟时间为 6923.369435 秒，平均定位清除时间为 461.557962 秒。该耗时包含搜全验证；这是基线示例，并非已优化的第三问答案。

## 固定场景与可重复实验

以下命令均在本目录执行；已有输出目录会被拒绝，避免覆盖实验记录。

```bash
python3 -m jammer_sim generate --seed 42 --out scenarios/seed42.json
python3 -m jammer_sim demo --scenario scenarios/seed42.json --out runs/strategy_a
python3 -m jammer_sim demo --scenario scenarios/seed42.json --policy baseline_reverse --out runs/strategy_b
```

更换场景配置：

```bash
python3 -m jammer_sim demo --seed 71 --count 16 --layout boundary --error-model constant_negative --out runs/boundary71
python3 -m jammer_sim demo --seed 72 --layout minimum_radius --error-model hashed --error-per-channel --out runs/min_radius72
```

| 参数 | 可选值与含义 |
|---|---|
| `--layout` | `uniform` 面积均匀分布；`boundary` 距原点 1750–1800 m；`clustered` 局部聚集；`minimum_radius` 面积均匀分布且接收半径均为 1000 m |
| `--error-model` | `zero` 零误差；`constant_positive` 固定 +1°；`constant_negative` 固定 −1°；`hashed` 空间固定伪随机误差；`smooth` 平滑空间误差场 |
| `--error-scale` | 平滑误差场格点间距，默认 200 m，必须为正数 |
| `--error-per-channel` | 各频道采用不同的固定空间误差场；默认不同频道共享同一空间误差场 |
| `--count` | 10–16；省略时根据种子生成，数量不会暴露给策略 |
| `--scenario` | 加载完整场景，优先于种子、布局、误差等生成参数 |

同一个场景文件保留目标坐标、固定接收半径、频道、误差模型及种子。相同场景、相同代码版本、相同确定性策略产生相同动作和虚拟耗时；现实时间戳、程序实际耗时不要求相同。未指定固定种子的第三方随机策略需要自行记录其随机种子。

所有误差模型在同一坐标重复调用时误差相同，且原始误差位于 [−1°, 1°]。`hashed` 不是每次观测重新抽样。返回示向度保留两位小数，因此策略使用 ±1.005° 的保守角度约束。

## 批量比较

```bash
python3 -m jammer_sim batch --seeds 20 --out runs/my_batch
```

运行 4 种布局 × 5 种误差模型 × 20 个种子，共 400 个场景；每个场景运行 `baseline` 和 `baseline_reverse` 两种顺序，合计 800 次。两个策略使用完全相同的目标与误差场，便于进行成对比较。`--single-policy` 只运行基线；`--start-seed` 指定种子区间起点。

批量输出包括 `scenarios.json`、逐次结果 `results.json` 和汇总 `summary.json`。为控制文件量，通过的批量运行不保存完整动作日志；失败场景自动单独保存场景与三类日志，可用 `demo --scenario ...` 重现。

已交付的批量结果位于 `runs/validation_batch/`。800 次运行均清除全部目标，并通过公共记录与内部账目的核对。这说明实现通过了这些合成场景检查，不能据此推断官方场景的清除率或最优耗时。

## 通过 HTTP 运行

终端 A 启动一局自建场景：

```bash
python3 -m jammer_sim serve --seed 42 --port 2027 --out runs/server_new
```

显示接口就绪后，在终端 B 执行：

```bash
python3 -m jammer_sim remote --url http://127.0.0.1:2027 --robot-id local-robot --out runs/client_new
```

服务只监听 `127.0.0.1`，默认用 2027 端口。四个请求路径和正常业务响应字段与附件 2 对齐。客户端关闭环境代理继承，串行发送动作，网络异常重试复用完全相同的请求与 ID。服务在退出或超时后关闭，一次服务对应一个测试会话；新一局重新启动即可。

客户端目录保存公开观测与策略记录；服务端目录保存场景、真值和回放。服务端不会通过额外 HTTP 接口提供真值。已验证的独立进程运行保存在 `runs/http_server/` 和 `runs/http_client/`。

未来连接官方后端时，仍使用同一客户端与策略，把 URL 和 robot_id 换成实际值，并先在官方界面启动演练。当前仅完成本地自建 HTTP 服务验证，尚未验证官方程序兼容性。连接官方并不会由此获得目标真值；正式结果所需案例编码、演练结束后的总数和原始加密日志仍需另行保存。

## 接入自己的策略

在本目录新增 `my_policy.py`，定义 `run(robot, log)`。运行器负责进入和退出，策略负责选择检测和清除动作。

```python
def run(robot, log):
    observation = robot.measure(0, 0, 1)
    log({"kind": "decision", "channel": 1, "observation": observation})
    if observation["measure_result"] == "near":
        robot.clear(0, 0, 1)
    # 此处继续实现搜索与停止条件；本段仅演示接口。
    return {"reason": "example_only"}
```

```bash
python3 -m jammer_sim demo --scenario scenarios/seed42.json --policy my_policy:run --out runs/custom
```

`robot` 提供当前位置、测向频道、最近已接受动作的虚拟时刻、已确认清除频道和现实截止时间。策略读取不到目标数量、坐标、接收半径或误差真值。新增策略应只依赖该对象和自己的历史记录；不要导入 `Session`、读取 `scenario.json` 或访问评估日志。本地对象分层用于防止实验中的意外真值泄漏，并非针对恶意 Python 代码的安全沙箱；需要进程分隔时使用 HTTP 服务。

基线数学说明见 `BASELINE.md`；各模块职责见下表。

| 文件 | 职责 |
|---|---|
| `jammer_sim/scenario.py` | 场景生成、保存与固定空间误差场 |
| `jammer_sim/engine.py` | 物理行为、微秒计时、会话状态、幂等记录 |
| `jammer_sim/protocol.py` | JSON、字段、标识符、频道与坐标校验 |
| `jammer_sim/server.py` | 本机 HTTP 接口与请求封装 |
| `jammer_sim/client.py` | 统一策略接口、重试、明文追加日志 |
| `jammer_sim/baseline.py` | 有搜全依据的演示策略 |
| `jammer_sim/analysis.py` | 仅依靠公开记录重新计算指标 |
| `jammer_sim/runner.py` | 单局运行、批量比较、元数据和结果保存 |
| `jammer_sim/report.py` | 无外部依赖的离线交互回放 |

## 日志与核验

单局本地运行会保存：

| 文件 | 内容与读者 |
|---|---|
| `run.json` | 版本、代码 SHA-256、场景配置、策略、开始与结束状态 |
| `scenario.json` | 合成场景真值，仅供评估器和重现程序读取 |
| `events.jsonl` | 发送前请求、每次尝试、HTTP 状态、响应、网络异常；不含真值 |
| `decisions.jsonl` | 策略输出的定位区域、清除候选数与停止依据 |
| `truth.jsonl` | 每个已执行唯一动作的真实距离、原始角度误差、分项耗时等，仅供评估 |
| `summary.json` | 公开日志重算指标、真值统计、核对结果及错误状态 |
| `replay.html` | 带真值开关的完整运行回放，离线可用 |

日志逐条追加并 flush。统计按 `request_id` 去重；`accepted=false` 返回的零虚拟时刻不会覆盖当前时钟。丢失响应的请求先记为结果未知，只有取回原响应后才消除不确定性。平均时间使用整局虚拟总时间除以确认清除数；清除数为零时记为 `null`，页面显示“未定义”。

```bash
python3 -m jammer_sim analyze runs/demo_seed42/events.jsonl
python3 -m unittest discover -s tests -v
```

核验涵盖附件中的 199 秒计时示例、5/20/1000 m 边界、目标清除后的状态、频道切换、角度跨零、微秒累计、无效请求不改变状态、丢包重试、并发冲突、晚进入和截止条件，以及本地与 HTTP 路径一致性。详见 `VALIDATION.md`。

## 范围与已知差异

当前实现针对第三问的全向目标。公开的物理和正常协议规则已经实现；场景生成分布、误差空间相关性、各频道误差关系、微秒及角度半数舍入方式，以及幂等记录容量都是自建约定。具体对照见 `RULES.md`。

模拟器不包含账号登录、联网校验、倒计时界面、正式测试次数管理、官方加密日志或上传。默认现实限时从服务就绪时开始计算，无需等待 5 秒倒计时。完整程序仅在当前 macOS 环境实际验证；Windows 启动入口已提供，Windows 原生及官方模拟器联调仍待实测。
