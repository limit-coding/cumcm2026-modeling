# Policy 候选对比

已整理你指定的 **8 个候选：第三问4版、第四问4版**。本目录带独立源码快照，可以整体复制到其他位置运行。原项目文件与策略参数均未修改。

Mac 直接双击根目录的 **同图跑第三问4版.command** 或 **同图跑第四问4版.command**，输入相同的种子和目标数量，即可集中比较。只体验一个策略时，进入 `第三问` 或 `第四问`，双击对应 `.command`；结束后自动打开轨迹回放。

Windows 使用同名 `.cmd`。**本目录的两平台入口都跑本地 v2 模拟器**，因此可以控制共同场景；Windows 启动脚本尚未在原生 Windows 实测。

| 问题 | 你说的版本 | 本次固定版本 | 命令参数 |
|---|---|---|---|
| 3 | baseline 01 | `frozen` / 原 Policy A | `q3_01` |
| 3 | 改进41号 | `active_b_cost` / `locked_b_v2`，λ=0 | `q3_41` |
| 3 | 学长优化的融合版 | 72号对应的 `guarded_all`，原独立单文件 | `q3_fusion` |
| 3 | 新融合版 | `compact_near`，近程扫描改进 | `q3_fusion_new` |
| 4 | 原版baseline | 原锁定 Controller 与 Config | `q4_01` |
| 4 | 07A | 原启动器实际是 **07 AB**，A评分+B覆盖优化 | `q4_07ab` |
| 4 | 学长combo | `Research4(research_variant='q4_combo')` | `q4_combo` |
| 4 | 优化combo+ | 当前 **Combo35**，`refinement='fraction35'` | `q4_combo_plus` |

第三问41使用已验证的新快照，未误用旧41。第四问 Baseline 的配置字段 `policy` 原本是 `adaptive`，完整保留；Combo+也没有换成其他试验分支。

## 首次配置

建议 Python 3.12。本机验证环境：Python 3.12.5、NumPy 2.4.4、SciPy 1.17.1、Shapely 2.1.2。Python 环境不包含在目录中。

在本目录打开终端，Mac 执行：

```sh
python3 -m venv .venv
.venv/bin/python3 -m pip install -r requirements.txt
.venv/bin/python3 run.py --check
```

Windows 执行：

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py --check
```

已有可用 Python 和三项依赖时可以直接双击运行。Mac 若复制后丢失执行权限，在本目录执行 `chmod +x *.command 第三问/*.command 第四问/*.command`。

## 怎么比

默认种子42、13个目标，uniform布局、hashed误差；第四问额外使用mixed方向。每批先生成场景文件，再让每问的4版读取同一个文件，并核对实际运行场景一致。策略在独立进程中运行，目标真值只交给模拟器和评估器，控制器只接收公开动作响应。

```sh
# 第三问4版同图
python3 run.py --all --question 3 --seed 42 --count 13

# 第四问4版同图
python3 run.py --all --question 4 --seed 42 --count 13

# 单独运行41号，自动打开回放
python3 run.py --policy q3_41 --seed 43 --count 16

# 8版都跑；两问分别生成场景、分别比较
python3 run.py --all --seed 44 --count 10 --layout boundary --error smooth --no-open
```

先观察13目标下几张相同种子的轨迹，再用10、16目标检查数量差异；之后可加入boundary、clustered、minimum_radius布局。比较顺序是：全清与核验通过 → 完整虚拟秒/目标 → 多图的平均、尾部和最坏退化。单场快不等于整体更好，程序实际运行时间与虚拟成绩分开看。

每次运行新建 `测试结果/时间戳/`，其中有 `对比结果.md`、`对比结果.json`、场景文件、批次设置和各策略的日志、摘要、回放。配方、源码与入口指纹也有记录；历史结果不覆盖。本轮只做运行核验，没有替你跑大规模新排名。

默认强制13目标与旧融合入口只输入seed42、自动生成目标数量的场景可能不同，不能直接与旧seed42的单局数字对照。应以本批保存的场景文件为准。

## 候选取舍与补充建议

**第三问重点看41号。** 已有uniform/hashed的700场配对测试中，41在10～16每个数量组的平均耗时都低于01和原融合版。新融合在另一个400场留出集上比原融合平均快约0.98%，但有77场变慢，最坏退化7.13%；这两批数据不能拼成四版统一排名。先把目前4版比扎实，暂不扩展第三问候选。[01/41/融合的依据](历史依据/第三问01和41依据.md)；[新融合的依据](历史依据/第三问新融合依据.md)。

**第四问保留原Combo与Combo+并列。** 历史700场/策略的结果支持原Combo优于Baseline和07 AB；Combo35在另一组350张均匀留出图平均再快约0.55%，但16目标组和压力集平均退化，不预先认定它是冠军。[依据](历史依据/第四问Combo优化依据.md)。

若后面只补一个第四问候选，推荐 **03 `A_pair`（仅成对测点排序）**：已有41策略分数量榜单中宏均值466.45秒/目标，接近07 AB的466.33；值得检查更少机制是否足够。也可把06 `B`作为覆盖优化的消融对照，但不急于扩充主候选。本次只为你指定的8版提供主入口，03/06未混入本轮结果。[历史榜单](历史依据/第四问历史候选榜单.md)。

上述依据都是本地合成场景结果，不是官方成绩；本轮未联网核对学长上游的新提交。

## 源码与核验

- [第三问策略对应](第三问/策略对应.md)、[第四问策略对应](第四问/策略对应.md)：直接定位实现与配方。
- `源码快照/`：187个原始代码与配置文件，逐字节复制；`源码指纹.json`记录全部SHA-256。只需整体保留，无需从里面挑启动程序。
- `run.py`：选择候选、共同场景、进程隔离、结果汇总；每次运行前核对冻结文件。
- `adapters/run_q4.py`：基于原`run_b4_policy.py`，只改源码根路径、场景文件读取和结果目录；策略选择、构造及审计逻辑保持原样。
- `adapters/cases_q4.py`：逐字复制原benchmark的`make_case`函数，避免Windows入口导入只用于批量调度的`fcntl`。
- 两个第三问融合单文件的内嵌场景生成器、v2引擎已与共享快照核对，逐字节一致。
- [本轮入口核验](入口核验.md)：8版构造检查及同场景单局运行结果。
