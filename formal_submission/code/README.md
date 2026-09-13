# 第三问 learned 与第四问 rl6 运行说明

`frozen/` 中的源码、参数、权重和 HTTP 传输层逐字节取自六次正式测试使用的冻结运行包 `b447ed93614e9151`，详见 `../SOURCE_PROVENANCE.json`。`entry.py` 是交付时新增的便捷入口，固定第三问 learned、第四问 rl6；未修改算法、模型权重或参数。原正式调度脚本另在完整备份中保存。

环境：本次正式测试使用 Windows、Python 3.13.1（64 位）、NumPy 2.4.4、SciPy 1.17.1、Shapely 2.1.2。运行中不训练，不需要 GPU。进入本目录后安装：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -X utf8 entry.py --question 3 --check
.\.venv\Scripts\python.exe -B -X utf8 entry.py --question 4 --check
```

离线验证示例（生成新的合成场景，不会连接官方端口，不是复现正式地图）：

```powershell
.\.venv\Scripts\python.exe -B -X utf8 entry.py --question 3 --local --seed 42 --count 13
.\.venv\Scripts\python.exe -B -X utf8 entry.py --question 4 --local --seed 42 --count 13
```

评阅或另行测试时如需连接官方会话，先在官方模拟器手动开局并等待接口就绪，再执行以下对应命令。队号由参数提供，输入 RUN 后才发送动作；此便捷入口不读取 Windows 页面，应人工核对题目和案例。当前六次正式测试均已结束，不能重入这些案例。

```powershell
python -B -X utf8 entry.py --question 3 --official --robot-id YOUR_TEAM_ID
python -B -X utf8 entry.py --question 4 --official --robot-id YOUR_TEAM_ID
```

单次运行记录写入 `frozen/runs/`。完整指令、响应和决策分别见 `events.jsonl`、`decisions.jsonl`。官方场景不可设置 seed/count；正式界面不公布真实总数。本地地图真值仅用于合成测试评价。

冻结依赖中保留原有基类、其他分支代码与本地引擎，以保持源文件及哈希一致；提交入口仅选择 learned / rl6。主要实现：第三问 `frozen/vendor/learned_policy.py` 及其 `transfer_policy.py` 基类；第四问 `frozen/vendor/rl6_runtime/`、`combo35.py` 及 `controller4.py`。
