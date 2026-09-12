# 开发与同步

这是数学建模工作目录的 Git 仓库，包含赛题资料、B 题各问代码、实验结果、图表与报告。

## 目录

Windows 双击运行与安装说明见 [Windows一键运行说明.md](Windows一键运行说明.md)。根目录四个 `启动*.cmd` 分别运行第三、第四问官方演练和自建 v2；官方入口共用 `run_b3_practice.py`，自建入口共用 `run_b3_local.py`，第四问小入口负责选择对应模块。

- `CUMCM2026Problems/`：赛题及原始附件。
- `output/B题第一问/`、`output/B题第二问/`：各问代码、结果及报告。
- `output/B题第三问/`：第三问算法和 `simulator/`、`simulator_v2/` Python 模拟器。
- `output/B题第四问/`：第四问算法、结果及服务器验证代码。
- `output/Windows环境配置/`：Windows 环境说明和辅助脚本。
- `资料/`：去重后的备赛参考资料。
- `参考文献/`：本项目使用的两篇参考文献 PDF。

请从仓库根目录执行命令。各模块按对应的 `requirements.txt` 和 README 配置环境；第三问模拟器说明见 `output/B题第三问/simulator_v2/README.md`。

## 获取项目

```bash
git clone https://github.com/limit-coding/cumcm2026-modeling.git
cd cumcm2026-modeling
```

仓库为私有，克隆和推送需使用有访问权限的 GitHub 账号。

## 日常同步

```bash
git pull --ff-only
# 修改文件后检查并提交
git status
git add <需要提交的文件或目录>
git commit -m "描述本次修改"
git push
```

当前工作目录已直接连接远程仓库，无需再次克隆。现有 README 保留原始备赛资料的说明。

## 仅保留在本地的内容

`.gitignore` 排除了本机代理配置 `new.yaml`、凭据、Python 缓存、`tmp/` 临时目录、压缩包、视频、下载中间文件、Windows 模拟器及其浏览器运行库，以及重复生成的交付包目录。这些文件仍保留在原工作目录中，不会随克隆下载。需要官方 Windows 模拟器时，按赛题目录中的下载说明单独安装；交付包可通过对应构建脚本重新生成。

## 仓库清理

2026-09-12 清理了断点缓存、排版渲染副本、重复资料和 ZIP，保留有效实验结果。范围、复现与恢复方法见 [仓库清理说明](仓库清理说明.md)。
