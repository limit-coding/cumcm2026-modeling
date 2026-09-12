# v5 新算法精简运行版 · 问题4

唯一运行算法：`j1_w100`。直接使用本地原v5包对应新增算法，不提供旧版对照、其他候选菜单或recommended回退。保留必要的基础控制、几何及已有模拟引擎；不包含历史实验合集、研究报告、训练数据或旧ZIP。

这里的“新版”指新增算法实现，不是新增通过稳定性验证的承诺。后续700场独立复核平均节时1.195953%，最坏单场慢88.377057%，未通过完整稳定性条件。本次仅精简交付，算法及参数不重新训练、不重新调优。

## Windows

安装Python 3.12（勾选PATH），完整解压，双击 `Run-Windows.cmd`。首次自动创建本机 `.venv`、安装三项依赖并检查文件；之后直接运行。也可以先双击 `Install-Windows.cmd`。无需复制旧电脑环境。

## macOS

安装Python 3.12，终端进入解压目录，执行 `bash Run-macOS.command`；首次自动安装依赖。也可先执行 `bash Install-macOS.command`。macOS尚未实机验证。

## 自定义与日志

Windows：`.venv/Scripts/python.exe run.py --seed 42 --count 13`；macOS使用 `.venv/bin/python`。

`--count`支持10—16，`--layout`支持uniform/boundary/clustered/minimum_radius，`--error`支持zero/constant_positive/constant_negative/hashed/smooth。问题4另有 `--profile` 0—7。不提供旧算法选择参数。

`run.py --check`只核验文件及锁定入口。运行日志写入本包 `runs/`；模拟场景与真实源仅由本地评估器管理，算法仅接收公开接口响应。这里的引擎复用原项目，是本地合成测试，未新增独立模拟器，也不连接官方服务。

`MANIFEST.json`校验全部交付文件；`SOURCE_MAP.json`记录提取来源哈希。精简涉及移除工作区路径引导、离线批量实验函数和无关比较器；必要继承逻辑保留。没有把本地研究资料上传。本次验证详情在本包的 `VALIDATION.md`，源数分层同图检查验证精简前后动作与计费一致，不代表重新确认算法性能。
