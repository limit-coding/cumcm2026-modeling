# 43 Policy × 1000 场景配对测评

固定使用已交付体验包的43种策略（主策略 + 42个备选），不跟随其他实验目录后续算法修改。具体规格在 `pre_registration.json`，每轮启动还会保存完整配方、源码哈希和源码副本。

正式批次：seed731001–731050 × 四布局 × 五误差模型 = 每种策略1000场，共43000局。前25个种子簇和后25个种子簇各500场，用来检查排名是否复现；不在中途选择策略或调参。

本批量框架用于 Linux 服务器（Mac也可运行）；Windows单局体验仍使用原来的 `.cmd`。

运行目录位于用户3090服务器 `/mnt/sdg/lc/home/b3-policy-benchmark-yisjGw/`，使用独立 `.venv`。原模拟器、体验脚本、旧实验均不修改。

```bash
cd /mnt/sdg/lc/home/b3-policy-benchmark-yisjGw
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python -B -m b3_benchmark.benchmark --suite runs/paired_1000 --workers 32
```

每个场景先独立保存，43种策略读同一个场景文件，各自拥有新的 Session 与 Robot，策略只能调用公开动作接口。主批量走原模拟器 LocalTransport，pilot单独核验与HTTP的完整动作和观测等价。原1200秒程序时限和360000秒虚拟时限不变。

- `progress.json`：当前完成/失败数、各策略进度。
- `manifest.json`、`case_manifest.json`、`source/`：环境、执行规格、策略配方和源码、全部场景指纹。
- `runs/<policy>/<case>/summary.json`：每局结果；该文件是原子提交标志。
- `runs/<policy>/<case>/trace.json.gz`：该局完整events/truth/decisions/策略结果/独立评估。
- `rows.json`：完成全部任务后生成的统一逐场结果。

断线不终止通过nohup启动的任务。若进程因基础设施故障中断，使用完全相同命令恢复；已有完成记录会检查场景、代码、配方和压缩日志哈希。已完成但策略失败的局不会自动重跑或覆盖。文件锁阻止两个调度器同时运行同一批次。

完整核验及榜单：

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python -B -m b3_benchmark.audit runs/paired_1000 --workers 24
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python -B -m b3_benchmark.report runs/paired_1000
```

核验逐局重算公开账目，并将所有已接受动作送入新的原模拟器Session，比较完整观测和计时，不重跑昂贵的决策器。结果输出 `audit.json`、`report/Benchmark.md`、`report/leaderboard.json` 及两幅PNG图。

评价先看1000场是否全部完整清除、退出和核账通过；合格候选再按平均虚拟秒/目标、P95、最坏值排序。失败策略保留全部失败原因，没有综合排名资格。九点网格策略有意逐点试清除，失败clear尝试全部计时和报告，但如果最终清除全部目标，不等同于整局失败。

置信区间按50个种子簇配对bootstrap，避免把同一seed的20种布局/误差看作完全独立样本；43候选属于探索性比较，区间未做多重比较校正。官方180–280秒仅作用户体验背景，不作为自建校准目标或跨场景提升依据。
