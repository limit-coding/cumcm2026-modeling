# 01号baseline接近189秒的可重复案例

用户确认此前官方189秒来自01号baseline，但目标数与案例信息未知。因此无法复现当时的官方场景；这里复跑的是自建模拟器中一个接近189秒的已保存案例。

从旧1000场01号结果中，按“距189秒/目标最近”选中 `731026_clustered_zero`：**13个目标、聚集布局、零测向误差**。使用同一冻结源码在服务器通过HTTP接口重新运行01与旧41，两者均完整清除并通过全部218个动作的独立重放核验，场景、逐动作轨迹与总虚拟耗时均与旧记录一致。

| 策略 | 目标数 | 总虚拟秒 | 秒/目标 |
|---|---:|---:|---:|
| 01 frozen | 13 | 2458.107425 | 189.085187 |
| 旧41 active_b_cost | 13 | 2146.871582 | 165.143968 |

这说明baseline出现约189秒的成绩是可以复现的，而且不一定需要16个目标；布局与误差条件也会影响成绩。它不能说明用户那一局是13个目标，也不能据此认定官网会取得表中成绩。这个例子是事后选择的示范，不进入新60200局榜单，不用于估计平均提升。

[01号189秒案例的离线回放](01_baseline_189_离线回放.html)：下载后用浏览器打开，可播放110个动作、查看目标布局与耗时拆分，Windows也可直接查看，不需要启动模拟器。

使用本目录附带的冻结 `source/`，在已安装原模拟器与策略依赖的Python环境中运行（此批量工具面向macOS/Linux）。从仓库根目录开始：

```bash
cd 第三问Policy体验/Benchmark按数量/189秒复现实例/source
python3 -B -m b3_benchmark.benchmark --suite b3_count_benchmark/results/reproduce_189 --seed-start 731026 --seed-count 1 --layouts clustered --errors zero --policies frozen active_b_cost --workers 2 --backend http
python3 -B -m b3_benchmark.audit b3_count_benchmark/results/reproduce_189 --workers 2
```

刻意不传 `--target-count 13`：旧案例采用原生成器先随机抽取数量，再抽取位置；直接固定数量会改变随机数使用顺序，从而产生另一个场景。运行结果应与此处 `cases/` 保存的场景哈希匹配。

`rows.json` 与 `comparison.json` 保存复跑对照，`audit.json` 是重放核验，`runs/` 保存这两局的完整压缩动作日志，`source/` 保存原冻结源码。41号在后来的提交中已更新；本例明确使用旧41，01号算法未变。新版41的分数量成绩见上级当前榜单。
