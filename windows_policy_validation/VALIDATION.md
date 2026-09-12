# 六策略运行包交付检查 · 2026-09-13

检查环境：macOS、Python 3.12，NumPy 2.4.4 / SciPy 1.17.1 / Shapely 2.1.2。以下是程序交付检查，不是新增官方成绩。

| 检查 | 实际结果 |
|---|---|
| 冻结价值树原发布ZIP | 全部172个文件与原package_manifest中的哈希一致 |
| 新菜单 `--check-all` | bounded、learned、value、combo35、rl4、rl6全部通过；未连接官方模拟器 |
| 原五策略运行器测试 | 3项测试通过，其中本地/模拟HTTP完整动作与费用一致性覆盖5个策略；另检查参数拒绝和网络失败日志保留 |
| 独立ZIP解压后的value整局 | seed42、13源，13/13全清，3132.402375虚拟秒，local_passed |
| 独立ZIP解压后的rl6整局 | seed42、13源，13/13全清，6081.787虚拟秒（CLI显示三位小数），local_passed |
| 解压后的value模拟HTTP | seed42、10源，120个请求动作与本地一致，10/10全清，双方均2921.010072虚拟秒 |
| Windows启动脚本 | 包内9个CMD为CRLF；使用脚本所在目录，传递参数并保留退出码，Python3.12优先 |
| Windows依赖可获得性 | pip以win_amd64 / CPython3.12 / cp312解析并下载三项固定依赖wheel，dry-run成功；无需在用户电脑编译 |
| 包内容 | 环境、运行日志、临时文件和缓存不进入ZIP；模型与推理程序保留 |

测试未修改冻结策略参数，也未根据本次单图结果选择模型。六项策略分别运行在子进程中，价值树入口显式读取proposed.json。

Windows二进制依赖解析通过不等于Windows原生执行通过。本次没有实际启动Windows官方模拟器；请在另一台电脑按README先执行检查，再进行演练并核对结束页。

构建及ZIP校验：在仓库根目录执行 `python packaging/build_windows_policy_validation.py`。已生成的ZIP可用 `python packaging/build_windows_policy_validation.py --verify releases/Windows-Policy-Validation-20260913.zip` 校验全部文件。启动器每次运行也会检查MANIFEST。
