# 第三、四问学习策略运行包

<!-- expanded-q4-result -->
## 第四问扩展决策模型 · 2026-09-12

2240张独立主测试和224张压力图中，扩展模型全部有效。主测试平均 454.932 秒/源，Combo+ 为 462.239 秒/源，平均节省 **+1.581%**；相对上一轮局部RL节省 +1.192%。对Combo+的配对差值为 +7.307 秒/源，Bonferroni校正区间 +5.797～+8.879 秒/源。压力均值节省 +2.683%。

全部八项预设门槛通过，第四问默认启动入口采用扩展模型。 主测试单图最大退步 121.821%，平均改善不保证每局更快。全部结果来自合成模拟器。

扩展模型 `rl6` 选择第三轮、配置3，启用覆盖计划、路线调度、局部探测、共享观测、连续完成和现场扫描；预计节省门槛3秒、树间离散惩罚0.5。树间离散不是校准置信区间。权重 SHA-256：`3be29647713997fc6661653e6d1168bf57a75d6a9820241959d07d11e4ff21a2`。模型离线冻结，只用公开观测，重复演练不会自动训练。

直接使用扩展模型：Mac 双击 `启动第四问扩展RLMac.command`，Windows 双击 `启动第四问扩展RLWindows.cmd`。命令行：

```bash
python launch.py --policy rl6 --check
python launch.py --policy rl6 --backend local --seed 152 --count 10
python launch.py --policy rl6
```

`vendor/rl6_runtime` 保存扩展模型，`rl4_runtime` 保留上一轮局部模型，`--policy combo35` 对应 Combo+ 基准。无需安装PyTorch或scikit-learn。Mac启动检查与本地整局、五策略本地／模拟HTTP对照已通过；Windows原生与真实官方模拟器尚未实测。完整报告在研究仓库的 `第四问六层RL评测报告.html`。
<!-- /expanded-q4-result -->
本目录可单独复制到 Mac / Windows，也可作为独立 GitHub 仓库使用，不依赖上层研究目录或网页仓库。第三问提供固定参数学习版和 bounded；第四问提供扩展决策 RL、上一轮局部 RL 和 Combo+ 基准。连续运行不会自动训练。

第四问 RL 根据公开状态选择路线及探测动作，模型已离线训练并冻结。它不会在运行时读取真实源位置、方向、数量或地图种子。启动脚本名称对应题号，开始演练时应选择相同的问题。

## 官方模拟器

1. 安装 Python **3.12 或更新版本**。Windows 安装时启用 Python Launcher 或将 Python 加入 PATH。
2. 在官方模拟器登录，手动开始对应问题的演练，等接口就绪。
3. 第三问：Mac 双击 `启动Mac.command`，Windows 双击 `启动Windows.cmd`。第四问：Mac 双击 `启动第四问Mac.command`，Windows 双击 `启动第四问Windows.cmd`。
4. 启动器先检查上层项目 `.venv`、启动它的 Python、本目录 `.venv`，复用依赖版本匹配的环境；都不可用时才在本目录建立 `.venv` 并联网安装。输入已登录的队号，确认演练就绪后运行。
5. 完成后核对官方结束页的目标总数；记录位于 `runs/时间戳/`。再次运行需要先手动开始新的一局。

脚本使用现有公开 HTTP 接口，默认 `http://127.0.0.1:2026`。它不启动、登录或自动点击官方模拟器，也不自行选择演练/正式测试。Mac 启动入口能运行 Python 策略，是否可在同一台 Mac 上连接取决于你使用的官方模拟器是否提供接口。经配置也可通过 `--url` 连接可访问的接口地址。

Mac 若因 ZIP 丢失可执行权限，在本目录终端执行 `chmod +x *.command`。启动时会打印实际 Python 路径；也可直接使用已有兼容 Python 执行 `run.py`。若已创建本目录环境，则可用 `.venv/bin/python run.py`（Mac）或 `.venv\Scripts\python.exe run.py`（Windows）。

## 常用命令

在本目录执行；Windows 可将 `python` 换成 `py -3`：

```bash
# 自动准备环境，只检查依赖、源码和策略构造，不接触模拟器
python launch.py --check
# 默认学习版；不传队号时会交互询问
python launch.py
# 学习前 bounded
python launch.py --policy bounded
# 第四问学习策略；无需安装 PyTorch 或 scikit-learn
python launch.py --policy rl4
# 第四问 Combo35 基准
python launch.py --policy combo35
# 只检查第四问依赖、源码与模型构造
python launch.py --policy rl4 --check
# 本地合成测试，无需官方模拟器
python launch.py --backend local --seed 42 --count 13
# 第四问本地合成场景
python launch.py --policy rl4 --backend local --seed 42 --count 13
# 已准备好演练时，显式指定队号即可直接开始；不会再询问
python launch.py --robot-id YOUR_TEAM_ID --url http://127.0.0.1:2026
```

Mac / Windows 启动脚本也接受上述相同参数。`--seed` / `--count` 只适用于本地模式，不能设置官方场景。

`events.jsonl` 保存公共请求及响应，`decisions.jsonl` 保存策略决策，`summary.json` 保存状态、参数、环境和计时。异常、中断也保留日志；不自动重开整局。官方总数未知时保持未核验，不用算法自己的停止判断冒充官方全清。日志含队号，`runs/` 默认不进入 Git。

## 来源与验证

`vendor/` 保留原网页运行包并加入第四问推理模块，`source_manifest.json` 保存所有源码和模型哈希；启动时验证，Git 属性禁止转换这些文件的换行。第三问学习版参数为 `max_detour_m=30`、`min_saving_s=2`、`future_weight=0.5`；bounded 的权重为 1。第四问模型位于 `vendor/rl4_runtime/weights.json`，内含训练方法、开发集选择和原 checkpoint 哈希；几何执行器按字节复制冻结源码。

依赖固定为 NumPy 2.4.4 / SciPy 1.17.1 / Shapely 2.1.2，以便比较同一环境结果。不同系统或 Python 版本仍可能在浮点边界上分支不同，不能假定跨环境逐位一致。

本机验证见 `VALIDATION.md`。运行 `python -m unittest discover -s tests -v` 可检查本地/模拟 HTTP 接口轨迹一致、失败日志保留及错误输入处理。模拟 HTTP 测试不是实际官方成绩，也不是 Windows 原生实机验证。

## 同步到 GitHub

同步本目录全部源码、六个启动脚本、说明、依赖清单、`vendor/` 和哈希清单即可；`.gitignore` 排除本机环境和运行日志。不要只复制启动脚本。

如果同步主项目，路径为 `learned_policy_runner/`；如果新建独立仓库，把本目录内容放在仓库根目录。网页模拟器在独立的 `jammer-simulator-web` 仓库，需要在该仓库另行同步。此任务没有替你提交或推送 GitHub。

## 第四问 RL 模型说明

上一轮 `rl4` 是离线分叉回放训练的动作价值模型，由公开状态动态选择局部探测动作，路线与覆盖终止保留 Combo35。配置为第二轮树模型、拟合种子91、局部模式、门槛1秒、风险惩罚0；权重 SHA-256 为 `ed341d47e2509611dfe2060e7e2d0a3d8e7c9341a00aa0bb41a15e120e24d313`。运行时模型冻结，重复官方演练不会自动训练。

测试报告与全部实验记录在主研究仓库 `第四问RL评测报告.html` 和 `q4_value_selection/runs`；便携包只包含推理所需的程序和模型。

## 上一轮局部RL独立测试结果

700张主测试与140张压力图全部有效。主测试相对 Combo35 平均节省 0.256%（1.169秒/源；Bonferroni校正95%区间 0.371～1.922秒/源），相对原Combo节省 0.963%。压力图平均节省 0.237%，区间包含0。

未通过全部预设升级门槛：改善不足0.5%，P95从611.467升至612.110秒/源；单图最大退步25.915%。因此提供实验选项，保留原默认策略。三个实验合计43,658次运行全部有效，11,987,557个公共动作均通过独立重放和计费审计；不是43,658张独立测试地图。
