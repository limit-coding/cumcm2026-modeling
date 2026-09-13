# 第三、四问正式测试材料

第三问 learned、第四问 rl6 各三次正式测试已经完成，六份加密日志均确认上传。参测版本为 `b447ed93614e9151`。

- [下载第三、四问支撑材料 ZIP](downloads/Formal-Q3-Q4-Submission-20260913.zip?raw=true)：原名加密日志、参测源码与权重、结果表、匿名化动作记录及使用说明。
- [在线查看提交材料与结果表](formal_submission/README.md)。
- [下载完整原始备份 ZIP](downloads/Formal-Q3-Q4-Complete-Archive-20260913.zip?raw=true)：另含六次原始截图、原始日志与当时的调度源码。该备份含队号等原始身份信息，留作本私有仓库内部核验。

支撑包不包含完整论文及第一、二问材料；结果表需合并到最终论文，GitHub 备份不代替竞赛系统提交。

以下保留此前 v4/v5 下载入口；它们与本次正式参测的 learned/rl6 是不同算法。

## v4 / v5 新算法精简版

这个分支只保留本地v4、v5对应新增算法的运行文件，不包含研究合集、历史策略菜单、实验数据、完整论文或旧发布包。

|版本|唯一算法|直接下载|代码与使用说明|
|---|---|---|---|
|v4 · 第三问|残差预测 local_50|[下载v4精简ZIP](downloads/B3-v4-NewAlgorithm-20260913.zip?raw=true)|[v4](v4/README.md)|
|v5 · 第四问|跨频道探针 j1_w100|[下载v5精简ZIP](downloads/B4-v5-NewAlgorithm-20260913.zip?raw=true)|[v5](v5/README.md)|

完整解压。Windows安装Python 3.12后双击 `Run-Windows.cmd`，首次自动建立环境并安装依赖。macOS执行 `bash Run-macOS.command`。每包只有一种算法，启动后不会退回旧推荐策略。

保留基础控制、计算几何和原有本地模拟引擎，因为新增算法需要这些运行依赖；未新建独立模拟器。本包用于本地合成场景试跑，不连接官方服务。macOS未实机验证。

精简前后共33个场景配对、66次运行全部成功，动作与费用一致；源数10—16均覆盖。v4由1731个文件精简为34个，v5由4004个文件精简为37个。最后ZIP解压检查见 [PACKAGE_CHECK.json](downloads/PACKAGE_CHECK.json)。

“新算法”指原v4/v5的新增实现，本次没有新增性能提升，也没有改变它们未通过全部稳定性条件的研究结论。必要说明见各包README；原始研究记录继续留在本地。
