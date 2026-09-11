"""Build a portable, curated Windows handoff without modifying source results."""
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
DELIVERY = Path(__file__).resolve().parent
DEST = DELIVERY / "CUMCM2026B-Workspace"
DEST.mkdir(exist_ok=True)


def put(name, content):
    p = DEST / name
    p.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8")
    if p.suffix == ".cmd":
        data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    p.write_bytes(data)


def copy_file(relative):
    source = ROOT / relative
    target = DEST / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


for relative in [
    "CUMCM2026Problems/B题/B题.pdf",
    "CUMCM2026Problems/B题/附件/附件1.docx",
    "CUMCM2026Problems/B题/附件/附件2.docx",
    "CUMCM2026Problems/B题/CUMCM2026B/先读下载说明.pdf",
]:
    copy_file(relative)

for folder in ["output/B题第一问", "output/B题第二问", "output/B题第三问", "output/Windows环境配置"]:
    for p in sorted((ROOT / folder).rglob("*")):
        if not p.is_file():
            continue
        if any(part in {"__pycache__", "qa", ".venv", ".git"} for part in p.relative_to(ROOT / folder).parts):
            continue
        if p.name == ".DS_Store" or p.suffix in {".pyc", ".so", ".dylib"}:
            continue
        copy_file(p.relative_to(ROOT))

stock = DEST / "simulator-stock/jammers-simulator.exe"
stock.parent.mkdir(exist_ok=True)
shutil.copy2(ROOT / "CUMCM2026Problems/B题/CUMCM2026B/Jammers-simulator/jammers-simulator.exe", stock)

put("START_HERE.md", r'''# B 题 Windows 接手说明

这是前两问成果与第三问模拟器研究的完整交接工作区。建议解压到 `D:\CUMCM2026B-Workspace`，在 Windows 的 Codex 中打开这一文件夹，再把 `NEXT_PROMPT.md` 的内容发给它。已有成果通过文件交接，原 Mac 对话不会因复制文件自动变成 Windows 中的同一个任务。

## 先做这三步

1. 打开本文件和 `NEXT_PROMPT.md`，确认当前成果及待完成工作。
2. 双击根目录 `check_environment.cmd`，检查交接文件校验和、Python 依赖与原模拟器位置。此命令不启动模拟器，不连接接口，不进入测试。
3. 将 `NEXT_PROMPT.md` 的内容粘贴到 Windows Codex，继续第三问。暂时不需要把 Mac 作为运行服务器。

## 已有 Windows 环境

此前任务记录表明已在 `D:\CUMCM2026B` 配置独立 Python 环境及标准版模拟器，并验证过依赖和程序启动。交接时连接暂未成功，当前状态需要在 Windows 上重新检查。

- 原 Python：`D:\CUMCM2026B\.venv\Scripts\python.exe`。
- 原模拟器：`D:\CUMCM2026B\simulator\jammers-simulator.exe`。
- 原桌面入口：`B-Workspace`、`B-Simulator`。
- 接口自检尚无已完成证据，完整第三问算法和官方演练闭环尚未实现。

本工作区的脚本优先使用本目录 `.venv`，其次使用上述已配置环境。不复制 Mac 虚拟环境，也不自动安装或升级依赖。`open_python_terminal.cmd` 可打开现有虚拟环境终端；`start_existing_simulator.cmd` 只启动原 `D:\CUMCM2026B` 内的模拟器，避免默认启用一份新数据目录。

若两个虚拟环境都不存在，可在 Windows 终端切换到本工作区后执行：

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
check_environment.cmd
```

此安装只准备基础算法依赖；第一、二问报告生成程序的附加依赖见各自 requirements.txt。不要在接手时直接重跑全部耗时优化或文档渲染。

## 包里有什么

| 路径 | 内容 |
|---|---|
| `AGENTS.md` | 后续代理需要遵循的项目上下文与运行约定 |
| `NEXT_PROMPT.md` | 可直接粘贴给 Windows Codex 的接手任务 |
| `CUMCM2026Problems/B题/` | 原题、两个官方附件、下载说明 |
| `output/B题第一问/` | 报告、几何代码、数值结果、图和覆盖性补充引理 |
| `output/B题第二问/` | 原 Policy A 和扩展 Policy B 报告、代码、结果、证书日志与图 |
| `output/B题第三问/` | 模拟器闭环、数据可见性、停止条件及后续实施约定 |
| `output/Windows环境配置/` | 原有环境说明与演练接口自检脚本快照 |
| `simulator-stock/` | 原始标准版 exe 备用副本，不包含既有登录或测试数据 |
| `MANIFEST.json` | 随包文件大小和 SHA256 校验清单 |

没有打包重复渲染缓存、Mac 编译动态库、Python 缓存和 679 MB 的完整版 WebView2Runtime；此前标准版已能启动。如果原模拟器需要移动，整体移动原 `simulator` 目录，不能用本包备用 exe 所在的新目录覆盖原数据。

## 后续开发的两个重点

第二问代码在导入 solver.py 时会调用 `c++` 并使用 `-fPIC` 编译共享库。本包保留源码与权威结果，没有宣称其已适配 Windows。请先解决 Windows 编译或将第三问所需几何功能独立出来；不要让接口记录器依赖一导入就执行的昂贵优化。

建立同一策略连接自建和官方两种后端的结构。先实现明文请求响应记录、结果重算和一个有搜全依据的基线，再优化耗时。官方加密日志原样归档，不作为本地调试的前提。登录、开局、界面补录和导出可由操作者完成，局内策略自动执行。

官方演练和正式测试都要求联网。题目规定北京时间 2026 年 9 月 13 日 17:30 后不能开始新测试，并建议 15:30 前完成正式测试。接手时请立即核对剩余时间。
''')

put("AGENTS.md", r'''# B 题项目接手约定

## 目标与阅读顺序

本工作区用于在 Windows 上继续数学建模 B 题第三问。先读 START_HERE.md、NEXT_PROMPT.md、output/B题第三问/模拟器闭环与运行约定.md，再查原题和附件，随后按需阅读第一、二问成果。不要假定已存在完整第三问求解器或成功的官方演练记录。

## 既有成果

- 第一问：定位区域几何算法及“直径圆不一定覆盖区域”的反例和补充引理。阅读报告、geometry.py 和结果记录。
- 第二问：原方案 Policy A 以及允许 no_signal 的 Policy B。Policy B 完整首次扇形精修点约为 (969.34772, ±497.73577) 米，最坏直径上界约 98.07290 米；其适用条件见原报告。不能不顾裁剪先验、位置、历史和第三问总时间目标直接套用。
- active_policy.py 提供联合状态与示例接口，不是完整第三问控制器。它还会间接导入需 C++ 编译的 solver.py。
- 原成果保持可追溯。第三问新代码和结果放 output/B题第三问 下，新增共享模块可建 code/b3；若修改既有代码，应明确记录兼容性变化。

## 官方运行

- 原 Windows 目录 D:\CUMCM2026B 已在此前任务中配置；当前需重新检查。默认沿用其 simulator 数据目录，不覆盖、重置或删除已有登录与测试记录。
- 采用 Windows 原生 Python 连接 Windows 本机 http://127.0.0.1:2026，端口以模拟器配置为准。不要默认 WSL localhost 等于 Windows localhost。
- 每个动作唯一 request_id，串行请求；网络故障重试复用完整原请求及 ID。动作是否成功执行必须同时检查 HTTP 状态和 accepted；对重试去重。
- 运行时追加保存请求、原始响应、网络异常、算法状态摘要和单调时钟。官方加密日志保持文件名和内容不变。不尝试从加密日志获取隐藏真值。
- /clear 不切换测向机频道；虚拟的检测 5 秒不要求现实 sleep；使用 /enter 的剩余真实时长管理截止时间。
- 脚本 --practice 只是调用者声明，公开接口不能据此验证当前 GUI 模式。启动自检前须确认实际为演练，不能把自检跑进正式测试。
- 当前交接请求只授权整理传输，不授权消耗正式测试。后续第三问开发默认使用自建与演练，正式测试仅在用户明确要求时进行；不要反复询问已授权且无变化的常规操作。

## 模型与诚实报告

- 第三问每频道最多一个全向源，数量 10–16；未发现频道同时可能为空。各源 R 固定未知且在 [1000,1500] 米，同地点的误差固定。
- 保留历史观测及共同 R 的约束，清除后的无信号不能错误约束清除前目标位置。
- 使用连续区域的保守覆盖/排除证据判断搜全。不要仅因清除 10 个、长期无信号或网格采样覆盖率 100% 而认定已清完。
- 不把定位区域直径 <=40 米等同于存在 20 米覆盖圆。清除成功也不意味着获得了真实坐标。
- 演练结束界面可补录总数和案例编码，正式总数不公开。清除比例不可使用猜测分母；时间指标包括搜全验证的实际虚拟耗时。
- 区分自建仿真结果、官方演练结果、正式结果。没有实际执行的检查不得写为通过。
- 不将局部回放视为可重跑同一官方场景，不利用未知真值驱动算法。自建隐藏真值只能由评估器访问。

## 迁移边界

包内文档和数值结果是原成果快照；macOS 动态库和缓存已省略。先检查 Windows C++ 兼容性，避免为跑控制器先重算全部第二问全局优化。不要安装无关插件、复制个人凭据或将模拟器接口暴露到公网。
''')

put("NEXT_PROMPT.md", r'''请在这个 Windows 工作区接手 B 题第三问。

先读 AGENTS.md、START_HERE.md 和 output/B题第三问/模拟器闭环与运行约定.md，再核对原题及两个附件。第一、二问的报告、代码、数值结果已经随包提供，请继承已有成果，但不要把第二问单目标直径最优策略直接当成第三问总耗时最优策略。

先检查交接文件与 Windows 现有 Python 环境。优先沿用 D:\CUMCM2026B\simulator 的官方模拟器及其数据，勿覆盖或重置。第二问代码有 C++ 编译兼容性问题，请按需要适配或提取独立几何功能，不必重新执行全部耗时优化。

然后完成第三问：设计有搜全依据的搜索、定位与清除算法；实现同一策略可切换的自建后端和官方 HTTP 后端；实现从请求发送前开始追加落盘的明文记录器、每频道状态记录、结果汇总和复盘图。先跑通可靠的完整基线，再优化总时间。

先进行自建验证与官方演练，不运行正式测试。需要界面登录、选择演练、补录演练总数或导出日志时给我简短操作指引，其余可执行的开发、调试、统计和整理自主推进。不要把解密官方日志或完全自动控制界面当成开始工作的前提。

验收闭环：能自动完成一局进入、搜索、清除和退出；保留完整请求响应记录；关联案例编码和演练结束的总数；独立重算清除比例、完整任务虚拟耗时、平均定位清除时间和程序运行时间；据此分析漏检、路径和清除失败，并迭代改进。若出现无法确认执行状态的动作，明确标记不确定，不编造成功。

请先汇报接手检查结果，然后持续推进。当前没有已完成的官方演练闭环；不要把已有环境配置或几何验证误报为正式成绩。注意题目规定北京时间 2026 年 9 月 13 日 17:30 后不能开始新演练或正式测试。
''')

put("requirements.txt", "numpy>=2.3,<3\nscipy>=1.16,<2\nrequests>=2.32,<3\n")
put(".gitignore", ".venv/\n__pycache__/\n*.pyc\n*.so\n*.dylib\n.env\n*.key\n")
put("run_python.cmd", r'''@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" goto localenv
if exist "D:\CUMCM2026B\.venv\Scripts\python.exe" goto existingenv
where py >nul 2>nul
if errorlevel 1 goto nopy
py -3 %*
exit /b %errorlevel%
:localenv
"%~dp0.venv\Scripts\python.exe" %*
exit /b %errorlevel%
:existingenv
"D:\CUMCM2026B\.venv\Scripts\python.exe" %*
exit /b %errorlevel%
:nopy
echo No project Python found. Read START_HERE.md to create .venv.
exit /b 1
''')
put("check_environment.cmd", r'''@echo off
call "%~dp0run_python.cmd" "%~dp0tools\verify_handoff.py"
set "handoff_check_exit=%errorlevel%"
pause
exit /b %handoff_check_exit%
''')
put("open_python_terminal.cmd", r'''@echo off
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\activate.bat" goto localenv
if exist "D:\CUMCM2026B\.venv\Scripts\activate.bat" goto existingenv
echo No project environment found. Read START_HERE.md.
pause
exit /b 1
:localenv
cmd /k ""%~dp0.venv\Scripts\activate.bat""
exit /b
:existingenv
cmd /k ""D:\CUMCM2026B\.venv\Scripts\activate.bat""
''')
put("start_existing_simulator.cmd", r'''@echo off
if not exist "D:\CUMCM2026B\simulator\jammers-simulator.exe" goto missing
start "" /D "D:\CUMCM2026B\simulator" "D:\CUMCM2026B\simulator\jammers-simulator.exe"
exit /b
:missing
echo Original simulator not found. Read START_HERE.md before choosing a new data directory.
pause
exit /b 1
''')
put("tools/verify_handoff.py", r'''"""Verify copied files and read-only prerequisites; never contact the simulator."""
import argparse
import hashlib
import importlib
import json
import platform
import sys
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--files-only', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'MANIFEST.json').read_text(encoding='utf-8'))
    failures = []
    for entry in manifest['files']:
        p = root / entry['path']
        if not p.is_file():
            failures.append('Missing: ' + entry['path'])
        elif p.stat().st_size != entry['size'] or hashlib.sha256(p.read_bytes()).hexdigest() != entry['sha256']:
            failures.append('Changed: ' + entry['path'])
    print('Manifest files:', len(manifest['files']))
    print('File integrity:', 'FAIL' if failures else 'PASS')
    for failure in failures:
        print(failure)
    if args.files_only:
        return 1 if failures else 0
    print('System:', platform.platform())
    print('Python:', sys.executable, platform.python_version())
    for name in ('numpy', 'scipy', 'requests'):
        try:
            module = importlib.import_module(name)
            print(name + ':', module.__version__)
        except ImportError as exc:
            failures.append(str(exc))
            print('Missing dependency:', name)
    if sys.platform == 'win32':
        existing = Path(r'D:\CUMCM2026B\simulator\jammers-simulator.exe')
        print('Existing simulator:', existing, 'FOUND' if existing.is_file() else 'NOT FOUND; locate original data directory')
        if not existing.is_file():
            failures.append('Existing simulator location requires setup')
    else:
        print('Windows checks: NOT RUN on this platform')
    print('Second-question C++ compilation: NOT TESTED; see START_HERE.md')
    print('Official API and algorithm performance: NOT TESTED')
    print('No simulator process or test was started.')
    return 1 if failures else 0

if __name__ == '__main__':
    raise SystemExit(main())
''')

entries = []
for p in sorted(DEST.rglob("*")):
    if p.is_file() and p.name != "MANIFEST.json":
        entries.append({"path":p.relative_to(DEST).as_posix(), "size":p.stat().st_size,
                        "sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
manifest = {"created_at":datetime.now(timezone.utc).isoformat(), "kind":"Windows handoff snapshot",
            "official_test_executed_by_this_build":False, "files":entries}
put("MANIFEST.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
archive = DELIVERY / "CUMCM2026B-Workspace.zip"
with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=6) as z:
    for p in sorted(DEST.rglob("*")):
        if p.is_file():
            z.write(p, str(Path(DEST.name) / p.relative_to(DEST)))
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
(DELIVERY / "CUMCM2026B-Workspace.zip.sha256").write_text(digest + "  " + archive.name + "\n")
print(json.dumps({"folder":str(DEST), "archive":str(archive), "files":len(entries)+1,
                  "bytes":archive.stat().st_size, "sha256":digest}, ensure_ascii=False, indent=2))
