# 版本下载：v4、v5与稳定运行包

## 本次v4 / v5精简运行版

[v4：仅第三问local_50及必要依赖](https://github.com/limit-coding/cumcm2026-modeling/blob/runtime-v4-v5/downloads/B3-v4-NewAlgorithm-20260913.zip?raw=true)（34文件，54,825字节） · [v5：仅第四问j1_w100及必要依赖](https://github.com/limit-coding/cumcm2026-modeling/blob/runtime-v4-v5/downloads/B4-v5-NewAlgorithm-20260913.zip?raw=true)（37文件，55,208字节）。

按最新要求，新增算法运行文件放在同仓库 [runtime-v4-v5精简分支](https://github.com/limit-coding/cumcm2026-modeling/tree/runtime-v4-v5)，不上传本地研究目录，不包含旧策略菜单。精简前后33场配对、66次运行的动作和费用一致；ZIP解压试跑通过，远端79个文件逐字节复核通过。此为精简交付，不表示新增稳定性能提升。以下保留历史包说明。

## 最新稳定包 · 2026-09-13

**[下载 Windows / macOS 稳定包](B3-B4-Stable-20260913.zip?raw=true)**（1.33 MB，153个文件，含清单） · [SHA-256](B3-B4-Stable-20260913.sha256) · [Windows解压验证](B3-B4-Stable-20260913.validation.json) · [当前采纳依据](STABLE_REVIEW_20260913.md)。

本次按“先将现在最优版本打包上传至github”要求，重新发布本研究分支已通过完整条件的Q3 `bounded` / Q4 `exact`。算法与上次稳定包一致，补入最新核验说明；后续跨频道复核及增量扫描未达本分支门槛，不升级默认。不声称全局最优或对其他分支学习版／RL的统一排名。

完整解压，Windows先运行 `Install-Windows.cmd`，再运行 `Run-Q3-Windows.cmd` 或 `Run-Q4-Windows.cmd`。macOS先执行 `bash Install-macOS.command`，再执行对应的 `Run-Q3-macOS.command` 或 `Run-Q4-macOS.command`。需Python（推荐3.12），首次安装依赖需要联网；本包不含旧电脑的 `.venv`。

Windows全部文件哈希、采纳条件、两问同种子对照、两问默认试跑和候选选项拒绝共6项检查通过，所有试跑均13/13全清。macOS未实机验证。以下保留其他验证包和历史下载；其中“独立复核尚未运行”等文字描述原发布时的状态，当前结论见上方采纳依据。

## Windows 新策略验证包 · 2026-09-13

[下载完整 ZIP](Windows-Policy-Validation-20260913.zip?raw=true) · [SHA-256](Windows-Policy-Validation-20260913.zip.sha256) · [操作说明](../windows_policy_validation/README.md) · [交付验证](../windows_policy_validation/VALIDATION.md)。

含六个编号入口：Q3 bounded、固定参数学习版、价值树；Q4 Combo+、局部RL、扩展RL。全部解压后先双击 `00_检查全部策略.cmd`，再选择相应策略。实验包独立发布，原v4/v5和稳定包保留。


2026-09-13按用户最新要求，v4、v5均提供下载。原包内容与各自历史校验记录保持一致。

|版本|下载|说明|
|---|---|---|
|v4|[下载 ZIP](B3-B4-Verified-20260912-v4.zip?raw=true)|13.75 MB，含四轮研究资料|
|v5|[下载 ZIP](B3-B4-Verified-20260912-v5.zip?raw=true)|32.16 MB，补充研究资料与跨频道候选入口|
|最新稳定包|[下载 ZIP](B3-B4-Stable-20260913.zip?raw=true)|1.33 MB，已采纳默认bounded/exact，含当前核验说明|

## 历史稳定运行包 · 2026-09-12

**下载：[Windows / macOS 稳定版 ZIP](B3-B4-Stable-20260912.zip?raw=true)**（1.33 MB，152个文件，含清单）。

[SHA-256](B3-B4-Stable-20260912.sha256) · [解压验证记录](B3-B4-Stable-20260912.validation.json) · [版本核验与v5撤回说明](STABLE_REVIEW_20260912.md)

只提供通过完整采纳条件的默认策略：第三问 `bounded`、第四问 `exact`，以及对应旧版配对对照入口。与撤回前的仓库默认算法相同，本次是发布整理，不是新算法性能升级。没有完成稳定性验证的新候选不升为默认。

Windows：先运行 `Install-Windows.cmd`，再运行 `Run-Q3-Windows.cmd` 或 `Run-Q4-Windows.cmd`。
macOS：先运行 `bash Install-macOS.command`，再运行对应的 `Run-Q3-macOS.command` 或 `Run-Q4-macOS.command`。
需要Python（推荐3.12）及首次联网安装依赖。Windows已通过全部文件哈希、两问旧版/推荐版对照、默认直接启动及未采纳候选入口拒绝检查，共6项；macOS尚未实机验证。本地模拟结果不等于官方成绩。

## v5：已恢复上传（2026-09-13）

[下载 v5 ZIP](B3-B4-Verified-20260912-v5.zip?raw=true) · [SHA-256](B3-B4-Verified-20260912-v5.sha256) · [原解压试跑记录](B3-B4-Verified-20260912-v5.validation.json)

v5的打包/启动试跑已完成，但新增跨频道候选 `j1_w100` 的固定候选独立复核未运行，原采纳决定为 `adopt: false`。原700场实验相对exact平均节时1.127535%，但比未发布prior慢0.399759%，未通过当轮全部预设条件；不能将打包校验等同于新算法采纳。

此前按要求暂时撤下v5；2026-09-13按最新要求恢复原ZIP、SHA-256及验证附件，并核验包内4003个文件哈希。恢复下载不代表候选已完成新一轮验证。v5默认仍为bounded/exact，跨频道候选通过单独入口运行。

## v4：继续提供下载

**下载：[Windows / macOS 通用 v4 ZIP](B3-B4-Verified-20260912-v4.zip?raw=true)**（约13.75 MB，1731个文件，含清单）。
[SHA-256](B3-B4-Verified-20260912-v4.sha256) · [解压试跑记录](B3-B4-Verified-20260912-v4.validation.json)

本次按要求另外打包，保留v3及所有旧版。日常默认继续为第三问 `bounded`、第四问 `exact`。
在v3基础上补入已完成的测向残差预测实验：候选代码、2699次策略运行的证据、
原始数据、分源数图表、方法说明、来源甄别和可观测性反例。
该实验独立700场确认平均仅快0.013048%，95%区间跨零且程序耗时未达门槛，
因此只作为研究资料保留，不替换推荐策略。尚未完成验证的朝向分区实验不在本包内。

完整解压后，Windows先运行 `Install-Windows.cmd`，再运行 `Run-Q3-Windows.cmd` 或 `Run-Q4-Windows.cmd`。
macOS执行 `bash Install-macOS.command`，再执行对应的 `Run-Q3-macOS.command` 或 `Run-Q4-macOS.command`。
需安装Python（推荐3.12），首次安装依赖需要联网；macOS尚未实机验证。

研究候选回放：`python run_history_model.py --strategy local_50 --seed 42 --count 13`；
替换为虚拟环境解释器，使用 `--strategy recommended` 则仍为bounded。
源码基于提交 `94b3edfa`。包内提供四轮新增研究及原推荐策略的验证依据；具体交付检查见上面的解压试跑记录。
Windows解压验证已通过：全部文件与四轮研究源码哈希匹配，10项命令检查全部成功，
两问旧版/推荐版及新增研究候选均完成13/13清除；计算复用原版/组合版动作哈希和模拟费用一致。

## v3历史发布记录

**历史下载：[Windows / macOS 通用 v3 ZIP](B3-B4-Verified-20260912-v3.zip?raw=true)**（约10.55 MB，1356个文件，含清单）。
[SHA-256](B3-B4-Verified-20260912-v3.sha256) · [解压试跑记录](B3-B4-Verified-20260912-v3.validation.json)

本次新增已验证的“续策计算复用”代码、原始数据、方案比较、图表与审计记录。
研究候选组合版 `both` 相对原 `d2_50` 的独立串行程序耗时降低 **32.81%**，
700对新场景与84对压力场景的动作和模拟费用一致。这是程序计算加速，
不是机器狗任务时间降低32.81%；日常默认继续为第三问 `bounded`、第四问 `exact`。

完整解压后，Windows 先运行 `Install-Windows.cmd`，再运行 `Run-Q3-Windows.cmd` 或 `Run-Q4-Windows.cmd`。
macOS 在终端执行 `bash Install-macOS.command`，再执行 `bash Run-Q3-macOS.command` 或 `bash Run-Q4-macOS.command`。
需安装 Python（推荐3.12），首次安装依赖需要联网。macOS尚未实机验证。

计算加速研究入口及原实现对照（替换为安装生成的虚拟环境Python）：

```sh
python run_reuse_model.py --strategy recommended --seed 42 --count 13
python run_reuse_model.py --strategy original --seed 42 --count 13
```

包内 `output/续策计算复用实验/README.md` 提供完整方案和验证依据。
源码基于提交 `8646a4fa`；仅纳入已提交并验证的版本，不包含尚未完成验证的残差预测实验。
已在Windows解压验证全部文件与三轮研究源码哈希，完成两问同种子旧版/推荐版试跑、
局部续策候选回放，以及计算复用原版/组合版回放；后两者动作哈希、模拟费用和清除数量一致。
v3使用独立文件名，以下旧包及其历史记录保留。

## v2历史发布记录

**历史下载：[Windows / macOS 通用 v2 ZIP](B3-B4-Verified-20260912-v2.zip?raw=true)**（约 7.40 MB）。
[SHA-256](B3-B4-Verified-20260912-v2.sha256) · [解压试跑记录](B3-B4-Verified-20260912-v2.validation.json)

第三问默认 `bounded`，第四问默认 `exact`。本次另外打包，不覆盖旧版。
新增两轮研究候选的代码、原始统计、方案说明和图表，保留未采用方案及其原因。
局部续策候选虽在独立 700 场确认中平均快 0.096065%，但未达到预设收益与 CPU 门槛，因此默认策略不变。

完整解压后，Windows 先运行 `Install-Windows.cmd`，再运行 `Run-Q3-Windows.cmd` 或 `Run-Q4-Windows.cmd`。
macOS 在终端执行 `bash Install-macOS.command`，再执行 `bash Run-Q3-macOS.command` 或 `bash Run-Q4-macOS.command`。
两平台均需安装 Python（推荐 3.12），首次安装依赖需要联网。

本包基于源码提交 `c4244a087e77385d5191525fb0c4f85685225277`，包含 808 个文件（含清单）。
已核验 ZIP、全部文件与两轮原始源码快照；在 Windows 解压后完成推荐策略校验、两问同种子旧版/新版对比和研究候选回放。
macOS 尚未实机验证。本次只发布模型、证据与启动入口，未生成新论文。

重新构建须使用新名称，以免覆盖历史版本：

```sh
python packaging/build_verified_bundle.py --name B3-B4-Verified-new-version --include-research
python packaging/verify_bundle.py releases/B3-B4-Verified-new-version.zip
```

研究入口直接比较说明见包内 `output/局部续策价值实验/README.md`；日常试跑使用 `launch.py`。

## 旧版及其交付记录（保留）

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
