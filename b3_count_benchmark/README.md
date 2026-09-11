# 按10～16个目标分开的43策略测评

新实验使用固定目标数，不混合数量排名：每个数量200场，43种策略共60200局。规格在 [pre_registration.json](pre_registration.json)，样本是10个新种子×4布局×5误差模型。原1000场按数量事后分层的结果单独保留。执行期间提交 `ba0d9233` 更新了41–43，因此按 [补测规格](pre_registration_current.json) 另外运行新版41–43与01号，共5600局；当前榜单采用实测新版成绩，原版榜单另存。

算法、模拟器、计账、动作日志和逐动作重放沿用 `b3_benchmark`，没有修改冻结源码。七个数量各为一个可恢复 suite，执行脚本为 [run_server.sh](run_server.sh)。服务器目录：

```
/mnt/sdg/lc/home/b3-policy-benchmark-yisjGw/runs/count_balanced_200
```

`pipeline.log` / `pipeline.pid` 记录后台流水线；`n10`～`n16` 各有完整场景、运行、指标、源码快照与核验。每组8600局完成后，重放全部动作核账，再生成该数量榜单。七组全部完成后输出 `count_results.tar.gz` 和 `package_sha256.txt`；压缩动作日志保留在服务器。

分组报告生成器从实验目录内的冻结源码加载统计程序，额外检查每数量样本量、布局×误差的均衡、完整核验与逐场配对，并与服务器原报告逐字段比较。工作区后续增加的策略或统计改动不会影响本次43策略结果：

```bash
python3 -B b3_count_benchmark/analyze.py --source b3_count_benchmark/results --out 第三问Policy体验/Benchmark按数量/旧版对照
python3 -B b3_count_benchmark/analyze.py --source b3_count_benchmark/results --current-source b3_count_benchmark/results/current --out 第三问Policy体验/Benchmark按数量
python3 -B b3_count_benchmark/analyze.py --source b3_benchmark/results/server_1000/runs/paired_1000 --out 第三问Policy体验/Benchmark按数量/previous --retrospective
```

每个数量单独给出43种策略均值排名、P95、最坏值、标准差、相对01的配对胜负与区间。重点策略另外列前后半结果、整局总耗时、程序实际耗时；01/41列成本分解。

新版补测位于服务器 `/mnt/sdg/lc/home/b3-count-current-oVeGCu/`，使用独立源码目录、与原批次相同的依赖环境；[run_current_server.sh](run_current_server.sh) 使用12进程。01号重复1400场用于跨批次核对，分析器要求其场景、逐动作轨迹、清除结果和虚拟计账逐场完全相同；同时验证01–40配方及模拟器/控制器未变，才合并成当前43策略榜。所有旧、新逐场数据与源码分别保存，不覆写历史41–43结果。

相同种子下，原场景生成器随目标数变化会改变频道抽样及随机数使用顺序，因此不同数量的几何位置没有保持固定。这是均衡的数量分组比较，不能单独识别数量的因果效应。每数量只有10个种子簇，200个场景不是200个独立种子；区间按簇计算。官网189秒与220～250秒等单次观测不能直接跨数量、跨场景归因于策略。
