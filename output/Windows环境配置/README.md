# B 题 Windows 运行环境

Windows 工作目录为 `D:\CUMCM2026B`。

- `start_simulator.cmd`：启动附件中的标准版模拟器。
- `open_python_terminal.cmd`：打开并激活本作业的 Python 虚拟环境。
- `check_environment.cmd`：检查 Python、NumPy、SciPy、Requests 和模拟器文件；不会启动或进入测试。
- `code`：放置算法程序。
- `logs`：保存算法自行记录的请求与响应。
- `docs`：题目和两个官方附件。

模拟器是免安装软件，其目录中会保存运行数据，移动时应整体移动 `simulator` 文件夹。启动后需联网登录；首次注册信息和密码由参赛队员本人填写。

接口固定使用 Windows 本机回环地址 `http://127.0.0.1:2026`（若在模拟器中修改了端口，以实际配置为准）。算法程序也应在这台 Windows 上运行。非测试期间及开始前的 5 秒倒计时期间，接口不可连接属于正常情况。

如使用 Requests 调用本机接口，建议为专用会话设置 `session.trust_env = False`，防止环境代理转发本机接口请求。每个动作使用新的 `request_id`；重试同一动作时复用同一个 ID 和请求体；逐次等待响应，不并发发送动作。

问题 3 和问题 4 正式测试各有 3 次机会。环境配置完成不等于正式测试完成。正式测试日志应从模拟器导出并保留原文件名。

## 演练接口自检

`check_practice_api.py` 只用于验证四个接口，不是搜索定位算法。先在模拟器选择“问题3演练测试”，等界面提示接口就绪，再在作业终端运行：

```bat
python check_practice_api.py --practice --robot-id <当前登录参赛队号>
```

程序按顺序执行 `/enter`、原点频道 1 的 `/measure`、原点频道 1 的 `/clear`、`/exit`。它不会主动打开任何测试模块；必须由操作者确认模拟器正在运行演练测试。不能在正式测试中运行这个脚本。

只有四个接口都接受请求才打印 `PASS`。请求和响应写入 `logs/interface-check-*.jsonl`，其中队号被占位符替代。任何连接故障重试都会复用原请求及原请求 ID。
