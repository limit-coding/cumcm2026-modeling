# v4 / v5 加入官方评分（2026-09-13）

来源：同仓库 `runtime-v4-v5` 分支，冻结提交 `3351d4f8f27fafec3d9a013f0838fc3d1b8c9f8d`。这里的版本是最新精简算法包，不是旧研究合集的默认 bounded/exact。

| 问题 | 榜单名称 | 实际入口 | 独立成绩键 |
|---|---|---|---|
| 3 | v4 残差预测 / local_50 | History3，research_variant=local_50 | q3_v4_local_50_538f4a19 |
| 4 | v5 跨频道探针 / j1_w100 | Cross4，research_variant=j1_w100 | q4_v5_j1_w100_be40b174 |

原精简包只提供本地测试命令；新增 `runtime_v4_v5_policy.py` 直接构造其冻结控制器，输入仅公开 HTTP 动作响应和决策日志。没有导入本地场景生成器作为官方运行后端，没有改原策略、参数或回退规则。

`register_runtime_v4_v5.py` 从 Git 固定提交读取包文件，校验上游 MANIFEST 后写入本机 `output/官方八策略持续测试/versions/`。公共日志分析器另外冻结，不修改原包文件。版本号由完整运行文件哈希生成，避免与旧默认或后续更新混算。

## 重建与检查

在仓库根目录、新电脑已有官方批处理依赖与其他候选快照的前提下：

```powershell
git fetch origin runtime-v4-v5
.\.venv\Scripts\python.exe -B -X utf8 official_batch/register_runtime_v4_v5.py --ref 3351d4f8f27fafec3d9a013f0838fc3d1b8c9f8d --activate
.\.venv\Scripts\python.exe -B -X utf8 run_eight_official_forever.py --check
```

`--activate` 在现有四个学习/RL候选之后追加两项，不删除其他选择；重复注册不会重复添加。长期运行进程在启动时读取目录与选择，因此更新后需要通过 STOP 等当前局结束，再重启守护程序。所有历史记录保留。抽样调度先补齐少样本候选，再一起轮跑。

本次验证：六项候选均通过 worker 构造检查；官方批处理相关25项测试通过；v4/v5分别在13源均匀与10源聚集场景做适配前后配对，合计4对8次本地运行。动作哈希、虚拟计费和全清结果均一致；另外确认适配器构造不加载模拟引擎且拒绝错误算法标识。这些本地检查不当作官方成绩。

可复查脚本：`verify_runtime_v4_v5.py`。传入含 runtime 绝对路径及注册条目字段的 JSON；每次用独立进程运行，避免两包同名 core 模块交叉污染。默认 seed=42、count=13，可指定 `--seed 61 --count 10 --layout clustered --profile 2`。

官方成绩与原策略采用相同口径：核验清除数、官方结束页总数、完整动作日志和正常退出，通过后才计入耗时。不同官方局是独立地图；新增候选不代表已确认优于现有策略。

首轮官方接入已通过：记录1263为v5，13/13全清，总虚拟时间6409.983309秒、493.075639秒/源；记录1264为v4，15/15全清，总虚拟时间3268.502411秒、217.900161秒/源。均经原有批处理核验。两问、两个独立地图不能互相比较优劣；这些数据仅证明官方接入已实际完成，后续队列继续累计样本。

实时榜从同一成绩工作簿自动识别新名称；离线 `comparison.html` 需重新执行 `live_dashboard/export_snapshot.py` 导出。原始案例日志、数据库和凭据继续保留本地。
