# 当前强基线的增量优化

本目录以当前仓库第三、四问的原始 Controller 和各自 `results/selected_config.json` 为基线。最终采用**原有决策 + 有界几何缓存**；新尝试的行为策略保留为实验候选，不替换锁定策略。

入口：[详细方案与取舍](方案优化说明.md) · [完整实测结果与图表](实测结果.md) · [预先确定的实验计划](实验计划.md)

## 已经落地

|交付|文件|作用|
|---|---|---|
|可运行优化入口|`run_optimized.py`|默认启用缓存，复用原本地引擎运行第三或第四问|
|正式推荐的计算改动|`geometry_acceleration.py`|以原多边形精确字节为键，最多保存1024次包围圆结果|
|待研究的行为候选|`improvements.py`|安全域最近点、中心观测对照、自适应横向探针留距|
|同场景比较|`compare.py`|开发、独立验证、边界压力；真值仅进入评估层|
|动作一致与耗时验证|`benchmark_cache.py`|串行 AB/BA 配对，每场景重复3次|
|独立几何检查|`verify_geometry.py`|与SLSQP对照、安全性、退化情形、缓存生命周期|
|结果复算|`analyze_results.py`|由原始JSON生成CSV、PNG、SVG和Markdown|

计算耗时实测降低：第三问约 **4.98%**，第四问约 **7.17%**。该数值属于本机这批场景，重跑会波动。120对动作序列完全一致；虚拟任务耗时没有改变。

## 运行方法

在项目根目录 `cumcm2026-modeling-main/cumcm2026-modeling-main` 执行。当前可用解释器为 `F:/ProgramData/anaconda3/python.exe`，无需下载新的模拟器。

```powershell
& 'F:/ProgramData/anaconda3/python.exe' 'output/持续优化/run_optimized.py' --problem 3 --seed 64000
& 'F:/ProgramData/anaconda3/python.exe' 'output/持续优化/run_optimized.py' --problem 4 --seed 64000
```

此入口仅作离线运行，不接入官方HTTP会话。每次写入独立的 `results/offline_时间戳...` 文件夹，保存场景、动作、决策和检查结果。使用 `--no-cache` 可直接回到同一原始策略的计算方式。参数 `--layout` 与 `--error` 可以切换原引擎支持的场景。

完整复现顺序：

```powershell
& 'F:/ProgramData/anaconda3/python.exe' 'output/持续优化/verify_geometry.py'
& 'F:/ProgramData/anaconda3/python.exe' 'output/持续优化/compare.py' --stage train --workers 4
& 'F:/ProgramData/anaconda3/python.exe' 'output/持续优化/compare.py' --stage test --workers 4
& 'F:/ProgramData/anaconda3/python.exe' 'output/持续优化/compare.py' --stage stress --workers 4
& 'F:/ProgramData/anaconda3/python.exe' 'output/持续优化/benchmark_cache.py'
& 'F:/ProgramData/anaconda3/python.exe' 'output/持续优化/analyze_results.py'
```

基准计时需要单独串行运行，避免同时启动其他计算任务。本轮曾有一次初步计时与压力实验重叠；其计时已废弃，最终图表只使用重新完成的串行计时。重跑上述命令会更新本目录同名实验结果，不影响原第三、四问交付结果。

`results/selected.json` 只保存**开发集选择**，其中第四问为 pad100；它不是最终推荐。最终结论在 `results/recommended.json`，默认运行入口始终使用原锁定配置。

## 依赖和边界

Python 3.14.6、NumPy 2.4.6、SciPy 1.18.0、Matplotlib 3.11.0；Shapely 2.1.2 仅安装于本目录 `runtime`。该本地二进制依赖匹配Windows CPython 3.14；换解释器时应在对应环境重新安装依赖，不能直接复制二进制目录。

缓存上下文仅用于同进程串行控制器；并行任务采用独立进程。上下文会暂时替换模块中的 `circle` 函数，退出和异常都会恢复；不要让另一个线程在同一进程内并发运行未包装的控制器。其他模块如果提前独立保存了原 `circle` 引用，可能无法获得缓存收益，但不影响结果。

原控制器、原配置、原HTTP入口、原官方记录均保留。第一、二问的数学模型没有在本轮改动。本轮没有生成完整论文、PDF或Word。
