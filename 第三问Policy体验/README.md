# 第三问：自己跑 Policy

便携压缩包 `第三问Policy体验包.zip` 已更新为 72 策略版本，包含新增 44–72 号的完整依赖。解压可获得运行所需代码、两平台入口和说明；不含 Python 环境、官方模拟器及旧实验大日志。解压后在 `B3-Policy-Experience` 根目录安装依赖，再打开其中的 `第三问Policy体验`。

已经整理出 **72 种可运行 Policy，Mac 和 Windows 各有 72 个独立启动脚本**。历史上快的、慢的、简单基线、调参变体都保留；同配置的旧名字合并为别名。完整解释见 [Policy 完整清单](Policy完整清单.md)。

**现在先体验 41 号：已更新为这次验证过的 Policy B（λ=0）。** Mac 双击 [41_active_b_cost.command](Mac/41_active_b_cost.command)，Windows 双击 [41_active_b_cost.cmd](Windows/41_active_b_cost.cmd)。原报告400场中全清，平均245.10秒/目标，A为254.72；01号A继续保留，方便在相同场景对比。

41–43 的旧快照已归档，新版41与正式B源码、参数一致。42、43仍是λ=2/5权重对照。旧 `Benchmark1000` 榜单对应更新前快照，数字没有改写或当成新版成绩。版本说明见 [ACTIVE_B.md](../b3_policy_lab/ACTIVE_B.md)。

按下面顺序体验行为差异，再按兴趣测试其他编号：

| 顺序 | 编号 / Policy | 可以观察什么 |
|---|---|---|
| 1 | 41 `active_b_cost` | 已验证B：主动布站、联合测多个频道、按收益插入信息航点 |
| 2 | 01 `frozen` | 原Policy A，使用相同种子对照41 |
| 3 | 02 `frozen_schedule_rollout` | 换成前瞻定位，路线和检测次数如何变化 |
| 4 | 03 `frozen_schedule_gain` | 单位时间定位收益是否改善移动 |
| 5 | 04 `pdf_immediate_frozen` | 逐频道搜索，找到就清除 |
| 6 | 07 `pdf_deferred_frozen` | 先定位全部目标，再批量清除 |
| 7 | 10 `pdf_hybrid_frozen` | 顺路则清除，否则留到最后 |

13、14 是原始九点扫描/网格尝试基线，可能发生多次失败清除；这些是策略行为，会照实计入耗时。15–40 是历史调参方案。41–43 是独立主动感知 B 的三个信息权重（0、2、5）；它保持保证接收，和第二问主动 no_signal 方案不同。B的400场成绩来自原模拟器；这里Mac体验沿用自建v2，不将两套场景成绩混为一谈。

## GitHub 新增策略（2026-09-11）

新增 44–72 号，01–43 的编号和配方保持原样。包括 3 种定位增量、4 种扫描密度、4 种逐频道双 Policy、7 种交替点组、8 种融合消融和 3 种数量上界/最终融合策略。上游重复出现的 strong7/base7 共用 01 号；tri_pool 只登记一次。

最终融合版为 [72_github_guarded_all.command](Mac/72_github_guarded_all.command)，Windows 对应 [72_github_guarded_all.cmd](Windows/72_github_guarded_all.cmd)。新策略统一使用自建 v2，31 策略 × 200 场景的本次测评见 [新增策略测评](Benchmark新增策略/README.md)。原上游 Windows 成绩保存在各实验目录，不能直接与 v2 本轮分数混排。

```bash
python3 -B run_b3_policy.py --policy github_guarded_all --seed 42 --no-open
```

新增模块也需随项目完整复制；可使用已更新的便携包，或执行 `python3 -B -m b3_policy_lab.build_bundle` 重新生成。

## Mac：双击一局，打开回放

1. 保留完整项目目录，打开本目录的 `Mac` 文件夹。
2. 双击想体验的 `.command`，推荐 `41_active_b_cost.command`。
3. 输入场景种子，直接回车为 `42`。比较不同 Policy 时先都用 `42`。
4. 脚本启动自建 v2 的临时本地 HTTP 服务，运行这一种 Policy，打印清除进度；完成后关闭服务并自动打开 `replay.html`。
5. 回放初始展示最终路线；拖动下方滑块到起点，或点击“播放”观看逐步动作。可以切换真值和接收范围显示。
6. 终端会保留结果，按回车关闭。下一种 Policy 重新双击对应脚本。

如果浏览器没有自动打开，到打印的结果目录中双击 `replay.html`。回放可离线使用。它是运行后的逐动作回放，不是实时控制面板。

首次使用且尚未安装依赖，在项目根目录执行一次（已有可用环境可跳过）：

```bash
python3 -m venv .venv
.venv/bin/python3 -m pip install -r 'output/B题第三问/requirements.txt'
```

脚本优先使用 `.venv/bin/python3`，否则使用 PATH 中的 `python3`。本次在 Python 3.12 验证；依赖文件锁定 NumPy、SciPy、Shapely。如复制文件后执行权限丢失，在项目根目录执行：

```bash
chmod +x 第三问Policy体验/Mac/*.command
```

## Windows：连接官方第三问演练

1. 将便携包拷到 Windows 并解压；也可以同步完整项目，包括新增的 `b3_policy_lab`、`policy_experiments`、`第三问Policy体验` 目录和根目录 `run_b3_policy.py`。只复制 `.cmd` 不够。
2. 打开并登录官方模拟器，点击“开始问题3演练测试”，等待 5 秒倒计时结束。
3. 打开本目录 `Windows` 文件夹，双击对应 `.cmd`，推荐 `41_active_b_cost.cmd`。
4. 输入登录队号（已有本地缓存可回车使用），填写案例编码或留空，接口就绪后回车运行。
5. 看官方界面的实际表现。完成后对照官方结束页目标总数与脚本清除数量，并填写本局的 `体验记录.md`。
6. **换 Policy 前，先在官方界面重新开始第三问演练，再启动另一个脚本。每次只开一个 Policy。**

Windows 脚本只连接 `http://127.0.0.1:2026`；不操作登录、启动下一局或正式测试界面。模式由你在官方界面选择，公开接口无法辨认演练/正式模式。每个脚本每次只运行一局。

已有 Windows `.venv` 可以直接使用；新电脑在根目录执行一次：

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r "output\B题第三问\requirements.txt"
```

启动脚本优先使用 `.venv\Scripts\python.exe`，否则使用 `py -3`。官方模拟器需按项目原说明另行安装。无需把 Mac 的 `.venv` 拷到 Windows。

可以先检查单个 Policy 的导入和依赖，不发送任何请求：

```powershell
.\.venv\Scripts\python.exe -B -X utf8 run_b3_policy.py --policy pdf_deferred_gain --backend official --check
```

**验证边界：这次在 Mac 上验证了共同 Python 入口与模拟的官方 HTTP 连接方式；未在原生 Windows 或真实官方模拟器上替你跑这些入口。** 因此官方效果留给你手动体验，不能把自建结果当成官方成绩。

## 结果在哪里，之后发我什么

每局保存在：

```text
第三问Policy体验/运行结果/local或official/Policy名称/年月日_时分秒_微秒/
```

每次新建目录，不覆盖旧局；原主入口、选定参数和历史实验结果不变。

| 文件 | 用途 |
|---|---|
| `体验记录.md` | 自动填好 Policy、清除数、耗时；你补充观察与官方总数 |
| `summary.json` | 结果、完整性核验、失败清除次数；零清除时平均时间为 null |
| `events.jsonl` / `decisions.jsonl` | 请求响应与决策记录，失败局也保存 |
| `run.json` | 当局完整策略配方、源代码指纹、环境、场景来源和状态 |
| `replay.html` | 仅 Mac 自建：可离线轨迹回放 |
| `scenario.json` / `truth.jsonl` | 仅 Mac 自建：场景及独立评估真值；不提供给 Policy |
| `error.txt` | 入口异常时的报错；控制器自行捕获的异常见 summary 的停止原因 |

`运行结果` 已在本目录 `.gitignore` 中忽略，不会自动上传大量运行日志。你体验完后，发对应的 `体验记录.md` 和 `summary.json`，或者直接告诉我 **编号、种子/官方案例编码、清除数/总数、平均耗时、直观感受**。有异常再补 `events.jsonl`。

自建场景能够核对真实清除率；官方入口默认只报告已清除数，将目标总数和清除率留空，等你核对官方结束页。`passed` 在官方日志中只表示策略完成且公共日志核验通过，`verification_status=pending_official_total` 表示尚未核验是否全部清除。

第一轮可固定 seed42、uniform、smooth；第二轮各用相同的 seed43、44 观察排序是否变化。Mac 同种子比较还需保持布局、误差模型、代码和依赖一致；需要精确复用时使用落盘 `scenario.json`。官方若不能复用同一案例，记录各局案例编码和总数，先把感受与成绩保留下来，不将不同案例的时间差直接解释为算法提升。

## 可选命令

在项目根目录运行：

```bash
# 列出全部策略
python3 -B run_b3_policy.py --list

# 跑某一种策略及场景，不自动开浏览器
python3 -B run_b3_policy.py --policy frozen_schedule_rollout --seed 43 --layout boundary --error-model hashed --no-open

# 使用上一局保存的场景（把路径替换成实际文件）
python3 -B run_b3_policy.py --policy pdf_immediate_gain --scenario '/实际路径/scenario.json'
```

布局可选 `uniform`（均匀）、`boundary`（边界）、`clustered`（聚集）、`minimum_radius`（最小接收半径）；误差可选 `smooth`、`hashed`、`zero`、`constant_positive`、`constant_negative`。这些选项只属于自建模式，官方场景由界面决定。

同一种 Policy 的两平台脚本共用一份实现和冻结配方；窗口脚本只负责找 Python 和选择后端，避免 Mac、Windows 两份算法逐渐不一致。不要直接运行旧 `optimize*.py` 来体验，它们会重新训练并重写主配置。

尚未完成第三问接入的第二问主动 no_signal Policy B、面积等方向，见完整清单的待接入部分；它们没有假装可运行的启动脚本。体验现有方案后，再决定下一步实现哪个方向。
