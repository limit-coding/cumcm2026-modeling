# 第三问自建模拟器 v2

2026-09-11 已完成 Windows 原生验证：60 项测试通过，1 项 Unix 专用测试跳过，并修复 Windows 任务锁恢复的进程检查。根目录新增第三、第四问自建与官方演练双击入口，详见 [Windows一键运行说明](../../../Windows一键运行说明.md)。第四问自建入口使用已有定向接收扩展。以下性能数据保留原 Mac/Linux 测试背景。

v2 在 v1 的物理规则和基线上增加多进程批量调度、断点续跑、跨主机静态分片和可选 CUDA 候选点筛选。v1 目录与压缩包独立保留。所有场景和成绩均为自建合成实验；不能据此推断官方测试成绩。

**完整仿真仍在 CPU 上运行。** 多进程同时运行独立场景、策略和种子，不改变单局动作顺序，也不会降低模型中的虚拟移动、测量、清除时间。CUDA 模块供后续粒子/网格定位策略使用，现有基线不调用它。7 张显卡的筛选测试不是完整仿真的 7 卡加速成绩。

## 开始运行

CPU 基线部分仅需 Python 3.10+，没有第三方依赖，Mac、Linux 和 Windows 已实测。根目录优化算法入口另需 NumPy、SciPy 和 Shapely。以下命令都在本目录执行，已有输出目录默认拒绝覆盖。

```bash
python3 run_demo.py
python3 -m jammer_sim hardware
python3 -m jammer_sim parallel --seeds 20 --workers 4 --out runs/my_batch
```

演示会生成可离线查看的 `replay.html`。默认批量任务为 4 种布局 × 5 种误差模型 × 20 个种子 × 2 个基线策略，共 800 次完整仿真。`--workers auto` 最多使用 4 个进程并尽量留一个 CPU；`--workers all` 使用可见 CPU 数，未必最快。先运行下面的性能测试选进程数：

```bash
python3 -m jammer_sim benchmark --seeds 20 --repeats 3 --workers 1 4 8 16 --checkpoint-mode atomic --out runs/my_benchmark
```

`benchmark.json` 给出多次中位数、加速比、硬件信息和物理结果指纹；计时包含进程启动、仿真、公开日志核对、逐任务检查点和进程回收，排除初始实验配置保存与最终汇总导出。共享机器上的其他负载会影响结果。

## 保存方式与恢复

默认 `--checkpoint-mode sync` 对每条检查点执行文件 `fsync`。当前 3090 服务器的数据盘对此较慢，可选择 `--checkpoint-mode atomic`：仍先写临时文件，再原子替换，并核对 SHA-256，但由操作系统异步刷盘。它支持普通进程退出后的恢复，突然断电或系统崩溃时可能丢失尚未落盘的进度。两种模式都不是跨硬件的断电持久性保证。

```bash
python3 -m jammer_sim parallel --seeds 100 --workers 8 --checkpoint-mode atomic --limit 200 --out runs/long_run
python3 -m jammer_sim parallel --seeds 100 --workers 8 --checkpoint-mode atomic --resume --out runs/long_run
```

第二条命令也用于 Ctrl+C 后续跑。恢复时必须保留原来的代码、种子、布局、误差模型、策略参数和分片配置；进程数、检查点保存方式可调整。`--limit` 只限制本次新增任务，汇总会明确标记尚未完成。

- 正常 Ctrl+C / SIGTERM 会停止本次任务、回收子进程并保留完成记录；硬杀父进程时，子进程的父进程监视器会退出。
- 子进程崩溃或单任务超过 `--job-timeout 120` 秒，会重建进程，默认最多重试 1 次，可用 `--max-retries` 调整。策略自身抛异常会保存失败诊断；用 `--resume --retry-failed` 显式重跑失败任务并保留历史。
- 硬崩后若残留锁，用 `--resume --recover-lock`，仅当同一主机的原 PID 已不存在时可恢复。不要在两个调度器之间共享同一输出目录。
- 检查点损坏默认拒绝继续；检查后可加 `--repair-corrupt`，坏文件移入 `corrupt/` 后重跑。
- 默认每局每类日志上限 100000 条，可用 `--max-events` 调整。自定义策略可分配任意内存，程序不提供进程内存硬上限；海量任务列表与汇总仍驻内存，建议分片或分批。

输出含 `experiment.json`、`checkpoints/`、`summary.json`、`results.json`；失败时另有 `failures/`。成功批量任务不保留完整逐动作日志，以控制磁盘用量。想看完整回放，用相同种子、布局和策略运行 `demo`。

## 多台主机分片

在每台机器放置完全相同的 v2 源码与策略代码，使用相同实验参数，仅改变分片编号和输出目录。例如两台主机：

```bash
# 第一台
python3 -m jammer_sim parallel --seeds 100 --workers 8 --shard-count 2 --shard-index 0 --checkpoint-mode atomic --out runs/shard0
# 第二台
python3 -m jammer_sim parallel --seeds 100 --workers 8 --shard-count 2 --shard-index 1 --checkpoint-mode atomic --out runs/shard1
# 复制两份完整结果目录到同一台机器后
python3 -m jammer_sim merge --inputs runs/shard0 runs/shard1 --out runs/merged
```

按任务编号取模分配，合并时核对实验配置、检查点内容和重复任务。缺分片会标记 incomplete 并返回非零退出码。跨平台数学库差异会影响按坐标位模式取哈希的 `hashed` 误差场；严格成对比较应固定相同 Python 和平台，不能要求 Mac/Linux 逐位一致（实测差异见 VALIDATION.md）。分片数量按主机/任务划分，不必等于显卡数量；这是显式静态调度，不是自动发现机器的集群服务。自定义策略入口为 `my_policy:run`，定义 `run(robot, log, **params)`，通过 `--policies my_policy:run --policy-params '{"name": "value"}'` 传入 JSON 参数。入口文件会参与指纹核对；自定义策略的传递依赖、数据文件和随机种子应由实验者保持一致。

## CUDA 候选点筛选

详见 [GPU.md](GPU.md)。可在独立环境安装经 3090 实测的最小依赖：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-gpu.txt
.venv/bin/python -m jammer_sim gpu-bench --devices 0 1 2 3 4 5 6 --points 1000000 --repeats 7 --out runs/gpu_test
```

这只测试公开观测约束下的候选位置筛选。每张卡一个独立进程，并发比较 CPU NumPy、数据常驻 GPU 和包含来回传输的 GPU 时间；CUDA 初始化及验证另列。初始化失败会报错，不会偷偷回退并声称 GPU 成功。Mac 的 CPU 仿真不需要安装 CUDA。

## 单局、HTTP 与规则

```bash
python3 -m jammer_sim demo --seed 42 --layout uniform --error-model smooth --out runs/demo42
python3 -m jammer_sim generate --seed 42 --out scenarios/seed42.json
python3 -m jammer_sim demo --scenario scenarios/seed42.json --policy baseline_reverse --out runs/reverse42
python3 -m unittest discover -s tests -v
```

布局：`uniform / boundary / clustered / minimum_radius`。误差：`zero / constant_positive / constant_negative / hashed / smooth`。同一位置的误差空间固定；`--error-per-channel` 可为各频道生成不同固定误差场。

HTTP 单局接口保持 v1 行为：终端 A 运行 `python3 -m jammer_sim serve --seed 42 --port 2027 --out runs/server`，终端 B 运行 `python3 -m jammer_sim remote --url http://127.0.0.1:2027 --robot-id local-robot --out runs/client`。多进程调度仅作用于独立的本地合成场景，未对单个官方会话并发发送动作。

[规则对照](RULES.md) 与 [基线数学依据](BASELINE.md) 沿用 v1；[验证与实测](VALIDATION.md) 记录 v2 的测试证据。根目录第三、第四问优化策略已完成官方演练联调；v2 自带旧基线没有据此取得官方成绩。本机 CUDA/4090 实测尚未进行。
