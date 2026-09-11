# 官方模拟器自动批量演练

在项目根目录双击 `自动批量官方演练.cmd`，选择任务即可。

1. 打开官方模拟器并登录，停在「演练测试」选择页或上一局演练结束页。
2. 双击入口，回车默认跑第三问 01 主策略和 41 新版 Policy B，各 3 局。菜单也可选全部 43 种各一局，或第四问连续 3 局。
3. 保持电脑解锁、模拟器运行且联网，期间不要手动切换模拟器页面，也不要同时启动其他算法脚本。
4. 脚本自动开始演练、等接口就绪、运行算法、确认完成弹窗、读取官方总数、保存截图及日志，然后开始下一局。
5. 到 `official_batch/results/时间戳/汇总.md` 查看结果。所有批次独立保存。

队号从已登录的界面读取，无需每局输入。仅按名称操作明确的演练按钮；如果已有测试在运行、界面不匹配、算法失败或核验不通过，保留记录并停止，不自动重发整局。

## 自定义数量和策略

在项目根目录 PowerShell 中运行：

```powershell
# A/B 各10局；偶数轮反转执行顺序
.\.venv\Scripts\python.exe -B -X utf8 run_official_batch.py --rounds 10
# 全部43种，各一局
.\.venv\Scripts\python.exe -B -X utf8 run_official_batch.py --policies all --rounds 1
# 指定策略
.\.venv\Scripts\python.exe -B -X utf8 run_official_batch.py --policies frozen active_b_cost active_b_information --rounds 2
# 第四问连续5局
.\.venv\Scripts\python.exe -B -X utf8 run_official_batch.py --problem 4 --rounds 5
# 仅检查依赖和策略构造
.\.venv\Scripts\python.exe -B -X utf8 run_official_batch.py --policies all --check
```

按 Ctrl+C 立即中断，模拟器可能仍停在当前测试，需要查看界面。希望完成本局再停，可在当前批次文件夹创建一个名为 `STOP`、无扩展名的空文件。失败后不会自动续跑同一案例；处理界面问题后重启会创建新批次。

## 结果含义

`全清核验=通过` 同时要求算法完成、公共日志完整、正常退出、日志清除数等于官方结束页总数。`summary.json` 与 `official_verification.json` 保存核验结果。每局附有动作日志、策略参数和官方结束页截图；能定位本地官方 `.jlog` 时还会原样复制并记录哈希，不解密。

这些演练是官方随机独立案例，无法保证各策略使用同一场景。因此汇总记录实测结果，不将不同案例的耗时差直接解释成策略提升。第三问沿用当前目录中的策略实现，第四问使用已有锁定配置。

结果目录被 Git 忽略，里面的界面截图和原始日志可能含队号，对外提供时使用匿名副本。脚本不保存密码。旧的单局入口仍可用。

## 本机验证

2026-09-11，在同步 `ba0d923` 后的 Windows 官方模拟器 v1.1 上完成连续批量验证：第三问主策略和新版 B 各两局，第四问两局，6局均完成并核对全清。43种策略均通过导入和构造检查，本次未将43种全部实际跑一遍。详见 [验证记录](VALIDATION.md)。
