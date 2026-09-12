# 已验证优化版独立运行包（2026-09-12）

[下载 Windows / macOS 通用 ZIP](B3-B4-Verified-20260912.zip?raw=true) · [SHA-256 校验值](B3-B4-Verified-20260912.sha256)

第三问默认 **bounded**，第四问默认 **exact**。这是当前已通过筛选的本地研究运行包，
包含现有模拟引擎、推荐与旧本地策略、方法说明、分源数数据和图表。
后续未通过稳定性筛选的候选未设为默认。本轮只打包发布，没有改变算法。

完整解压后：

- **Windows**：安装 Python 3.12 并勾选 PATH，先双击 `Install-Windows.cmd`，再双击 `Run-Q3-Windows.cmd` 或 `Run-Q4-Windows.cmd`。
- **macOS**：安装 Python 3.12，终端进入解压目录，执行 `bash Install-macOS.command`，再执行 `bash Run-Q3-macOS.command` 或 `bash Run-Q4-macOS.command`。

安装脚本自动建立 `.venv` 并安装依赖，首次需要联网；压缩包不包含平台绑定的 Python 环境。
详细同种子对比命令在包内 README 中。日志写入解压目录。

源码基于合并提交 `df772f8574372dc7d540cfb6150bb2aba5e632df`，保留远端既有更新。
可通过 `python packaging/build_verified_bundle.py` 从当前提交重新打包。
包内 `MANIFEST.json` 检查文件 SHA-256，两问策略工厂另外核验审计过的源码。

已完成 Windows 解压包完整性及两问策略校验；同种子 42、13 源试跑结果如下。
这是交付检查，稳定性结论仍以历史各 700 场配对实验为依据。

| 问题 | 策略 | 清除 | 总模拟时间 / 秒 | 独立审计 |
|---|---|---:|---:|---|
| 第三问 | 旧本地 h000 | 13/13 | 3254.888432 | 通过 |
| 第三问 | 推荐 bounded | 13/13 | 3056.564063 | 通过 |
| 第四问 | 旧本地 base（q4_combo） | 13/13 | 6016.752159 | 通过 |
| 第四问 | 推荐 exact | 13/13 | 6016.752159 | 通过 |

macOS 启动脚本已提供，尚未进行 macOS 实机测试；本地模拟成绩不是官方成绩。
此次未生成论文、Word 或 PDF。
