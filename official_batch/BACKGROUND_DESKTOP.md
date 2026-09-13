# 官方演练后台桌面（2026-09-13）

`start_eight.ps1` 默认让模拟器、看守进程和 UI 自动化一起运行在独立的 Windows 桌面 `CUMCMOfficialPractice`，不切换用户当前桌面。成绩继续写入原来的数据库、Excel 和 HTML。窗口仍在后台桌面渲染，不是无界面模拟器。

在已经配置本机加密凭据的 Windows 环境运行：

```powershell
& .\official_batch\start_eight.ps1
```

启动前结束并关闭当前桌面已有的模拟器；入口有单实例锁，发现已有模拟器时会拒绝再开第二个并写入 `isolated.log`。启动校验 `desktop_verified.json` 记录实际桌面名称，名称不匹配时不会启动演练。源码中调用 Win32 `CreateProcessW` 显式设置桌面；不要给 Python `subprocess.STARTUPINFO` 临时添加 `lpDesktop` 属性，该属性不由 Python 的包装层传入。

停止时创建 `output/官方八策略持续测试/STOP`，本局结束保存成绩后退出，再关闭本后台桌面的模拟器。重新运行入口会删除 STOP 并启动。不要同时运行普通桌面批次。换电脑需要重新安装官方模拟器、建立 Python 环境和当前 Windows 用户的加密凭据；默认模拟器路径可通过 `start_isolated.py --simulator 路径` 指定。

结果截图改为 `PrintWindow` 读取指定模拟器窗口，不调用 `SetForegroundWindow` 或桌面屏幕截图。官方界面计数、公共动作日志、全清、正常退出和原始加密日志核验继续保留。内部 Wails 隐藏窗口被排除，避免误取为主窗口。辅助 PowerShell/Python 进程隐藏启动。

为减少非算法开销，保留持久 UI 桥接、就绪状态复用、独立 Excel 导出，并把关闭完成提示后的界面读取与截图合并，减少一次重复读取；5 秒等待和重试间隔不缩短。运行速度由实际时间测量，包含局间等待。独立桌面仍消耗 CPU 和内存，不能保证所有前台应用在任何负载下都无性能影响。

本机验证：独立桌面自检通过；60.05 秒监测 1191 次，模拟器进入用户前台次数 0；已检查后台官方结束页截图有效。第 1514—1521 局共 8 局全部通过，含等待实测 188.24 局/小时，其中第一局含冷启动开销。这是阶段性数据，不是保证速度；最新追加结果见 `BACKGROUND_VALIDATION.json`。此前普通桌面的高速记录不能代替独立桌面的稳定性验证。

查看状态：`status.json`、`isolated.log`、`后台运行.log` 均在成绩目录。网页每轮 Excel 导出后更新。分享或换电脑查看，用 `live_dashboard/comparison.html`，无需复制账户、案例截图或原始日志。
