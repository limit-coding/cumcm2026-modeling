"""Build the portable verified Q3/Q4 bundle from committed source bytes."""
from pathlib import Path
import argparse, hashlib, io, json, os, re, shutil, subprocess, zipfile

ROOT = Path(__file__).resolve().parents[1]
GIT = shutil.which('git') or str(Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/native/git/cmd/git.exe')
OUT = ROOT/'releases'
NAME = 'B3-B4-Verified-20260912'
RESEARCH_DIRS = ('output/路线边际价值实验', 'output/局部续策价值实验',
                 'output/续策计算复用实验', 'output/测向残差预测实验',
                 'output/朝向分区外包实验', 'output/朝向联合记忆实验',
                 'output/分支预测探针实验', 'output/全程续行探针实验',
                 'output/跨频道探针实验')

def git(*args):
    return subprocess.check_output([GIT, *args], cwd=ROOT)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--name', default=NAME)
    ap.add_argument('--include-research', action='store_true')
    ap.add_argument('--release-note', help='Committed repository-relative Markdown release note to include')
    args = ap.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', args.name):
        ap.error('--name must be a simple ASCII file name')
    name = args.name
    if (OUT/(name+'.zip')).exists():
        ap.error('Package already exists; choose a new --name to preserve previous releases')
    ref = git('rev-parse', 'HEAD').decode().strip()
    def read(p): return git('show', f'{ref}:{p}')
    dirs = ['output/01_41机制迁移实验', 'output/第四问结构优化实验']
    paths = {'run_research_model.py', 'run_transfer_model.py', 'run_q4_redesign_model.py',
             'released_transfer_model.py', 'released_q4_redesign.py',
             'output/B题第四问/results/selected_config.json',
             'output/科研迁移稳定性实验/results/final_decision.json'}
    if args.release_note:
        note = Path(args.release_note)
        if note.is_absolute() or '..' in note.parts or note.suffix != '.md':
            ap.error('--release-note must be a repository-relative Markdown path')
        args.release_note = note.as_posix()
        paths.add(args.release_note)
    for d in dirs:
        decision = json.loads(read(d+'/results/decision.json'))
        choice = decision['recommended']
        gates = decision.get('gates', decision.get('lanes', {}).get(choice, {}).get('gates', {}))
        if not decision.get('adopt') or not gates or not all(gates.values()):
            raise RuntimeError('Default policy has not passed all adoption gates: '+d)
        paths.update(decision['hashes'])
        paths.update(d+'/'+p for p in ['results/decision.json', 'results/frozen.json', 'results/selected.json',
                                     'canonical_source_hashes.json'])
    tracked = git('ls-tree', '-r', '--name-only', '-z', ref).decode().split('\0')
    for p in tracked:
        if any(p.startswith(d+'/') for d in dirs) and Path(p).suffix in {'.md', '.csv', '.png', '.bib'}:
            paths.add(p)
    if args.include_research:
        for d in RESEARCH_DIRS:
            manifest = json.loads(read(d+'/delivery_manifest.json'))
            paths.update(manifest)
            paths.add(d+'/delivery_manifest.json')
            paths.update(json.loads(read(d+'/results/frozen.json')))
    # Batch immutable blobs instead of spawning git once per saved event log.
    ordered=sorted(paths)
    payload=''.join(f'{ref}:{p}\n' for p in ordered).encode('utf-8')
    data=subprocess.check_output([GIT,'cat-file','--batch'],input=payload,cwd=ROOT)
    files={};offset=0
    for p in ordered:
        end=data.index(b'\n',offset);header=data[offset:end].split()
        if len(header)!=3 or header[1]!=b'blob':raise RuntimeError('Missing committed bundle file: '+p)
        size=int(header[2]);files[p]=data[end+1:end+1+size];offset=end+size+2
    assert offset==len(data)
    if args.include_research:
        # Experimental replay checks exact bytes, including historical CRLF.
        # Recover these from the committed audited snapshots, not checkout filters.
        restored = {}
        for d in RESEARCH_DIRS:
            frozen = json.loads(read(d+'/results/frozen.json'))
            with zipfile.ZipFile(io.BytesIO(read(d+'/source_snapshot.zip'))) as snapshot:
                for p, expected in frozen.items():
                    data = snapshot.read(p)
                    if hashlib.sha256(data).hexdigest() != expected:
                        raise RuntimeError('Invalid frozen source: '+p)
                    if p in restored and restored[p] != data:
                        raise RuntimeError('Conflicting frozen sources: '+p)
                    restored[p] = data
        files.update(restored)
    extras = {
        'requirements.txt': 'numpy>=2.2,<3\nscipy>=1.15,<2\nshapely>=2.1,<3\nmatplotlib>=3.10,<4\npandas>=2.2,<4\nseaborn>=0.13,<1\n',
        'launch.py': '''from pathlib import Path
import argparse, hashlib, json, subprocess, sys
ROOT=Path(__file__).resolve().parent
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--mode', type=int, choices=[3,4], default=3)
    ap.add_argument('--seed', type=int, default=42)
    ap.add_argument('--count', type=int, choices=range(10,17), default=13)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--compare', action='store_true')
    ap.add_argument('--candidate', action='store_true', help='Run the latest Q4 cross-channel research candidate')
    a=ap.parse_args()
    if a.candidate and (a.mode!=4 or a.compare or a.check):
        ap.error('--candidate requires --mode 4 and cannot be combined with --compare or --check')
    manifest=json.loads((ROOT/'MANIFEST.json').read_text(encoding='utf-8'))
    for name, expected in manifest['files'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected:
            raise RuntimeError('Package file changed or missing: '+name)
    if a.check:
        for mod in ('released_transfer_model','released_q4_redesign'):
            subprocess.run([sys.executable,'-X','utf8','-c',
                f'from {mod} import recommendation; print(recommendation())'],cwd=ROOT,check=True)
        print('Package integrity and both policy gates: OK')
        return
    args=['--seed',str(a.seed),'--count',str(a.count)]
    if a.candidate:
        subprocess.run([sys.executable,'-X','utf8',str(ROOT/'run_cross_model.py'),'--strategy','j1_w100',*args],cwd=ROOT,check=True)
    elif a.compare:
        script='run_transfer_model.py' if a.mode==3 else 'run_q4_redesign_model.py'
        for strategy in ('local','recommended'):
            subprocess.run([sys.executable,'-X','utf8',str(ROOT/script),'--strategy',strategy,*args],cwd=ROOT,check=True)
    else:
        subprocess.run([sys.executable,'-X','utf8',str(ROOT/'run_research_model.py'),'--mode',str(a.mode),*args],cwd=ROOT,check=True)
if __name__=='__main__': main()
''',
        'setup_env.py': '''from pathlib import Path
import subprocess, sys, venv
root=Path(__file__).resolve().parent
if sys.version_info < (3,11):
    raise SystemExit('Please install Python 3.11 or newer (recommended: 3.12).')
python=root/'.venv'/('Scripts/python.exe' if sys.platform=='win32' else 'bin/python')
if not python.exists(): venv.EnvBuilder(with_pip=True).create(root/'.venv')
subprocess.run([str(python),'-m','pip','install','-r',str(root/'requirements.txt')],check=True)
subprocess.run([str(python),'-X','utf8',str(root/'launch.py'),'--check'],check=True)
''',
        'Install-Windows.cmd': '@echo off\r\ncd /d "%~dp0"\r\nwhere py >nul 2>nul\r\nif errorlevel 1 (python setup_env.py) else (py -3 setup_env.py)\r\nif errorlevel 1 echo Setup failed. Install Python 3.12 and check the message above.\r\npause\r\n',
        'Install-macOS.command': '#!/bin/bash\ncd "$(dirname "$0")" || exit 1\npython3 setup_env.py\nstatus=$?\nread -r -p "Press Enter to close..."\nexit "$status"\n',
        'README.md': f'''# 第三问 / 第四问已验证优化版

源码提交：`{ref}`。第三问默认 `bounded`，第四问默认 `exact`。
独立运行包复用现有本地模拟引擎；不是官方在线模拟器或官方成绩。

## Windows

先安装 Python 3.12（安装时勾选 Add Python to PATH）。完整解压 ZIP，双击
`Install-Windows.cmd` 安装依赖并检查策略，再双击 `Run-Q3-Windows.cmd` 或
`Run-Q4-Windows.cmd`。首次安装需要联网；无需复制旧电脑的 `.venv`。

## macOS

先安装 Python 3.12。终端进入解压目录，运行 `bash Install-macOS.command`，
再运行 `bash Run-Q3-macOS.command` 或 `bash Run-Q4-macOS.command`。
允许执行后也可双击 `.command`；如无执行权限可运行 `chmod +x *.command`。
已在 Windows 实际验证解压包；未在 macOS 实机验证。

## 同图对比与自定义

Windows 使用 `.venv\\Scripts\\python.exe`，macOS 使用 `.venv/bin/python`。

```sh
python launch.py --mode 3 --seed 42 --count 13 --compare
python launch.py --mode 4 --seed 42 --count 13 --compare
python launch.py --check
```

将上面的 `python` 替换为对应虚拟环境解释器。可选数量 10–16。
`--compare` 使用相同种子、源数与默认场景，对比旧本地与当前推荐。
第三问旧本地为 `h000`，第四问旧本地为 `base`（q4_combo）。
不要将历史入口 `run_research_model.py --mode 4 --baseline` 的 q4_original
当作这次 exact 优化的直接基线。
运行后输出清除数量、模拟时间、正确性及日志路径。所有运行日志留在解压目录内。

## 证据与边界

- 第三问：700 场配对，234.97 对 243.71 秒/源，平均约快 3.59%；存在单场退化。
- 第四问：700 场配对，92 场更快、608 场相同，平均约快 0.020178%；收益很小。
- 后续未通过稳定性门槛的可见域、观测机会成本候选不作为默认策略。
- `output/01_41机制迁移实验/`、`output/第四问结构优化实验/` 内附方法、结果与图表。
- 完整历史实验数据与未采用方案在原 GitHub 仓库；本包聚焦运行与核心证据。
- `MANIFEST.json` 校验文件完整性，策略工厂另外核验已审计源码。
- 本包不含 Python 解释器，不是免安装可执行程序；依赖使用兼容版本范围，
  开发验证环境为 Python 3.14.6 / NumPy 2.4.6 / SciPy 1.18.0 / Shapely 2.1.2 / Matplotlib 3.11.0。
'''
    }
    for mode in (3,4):
        extras[f'Run-Q{mode}-Windows.cmd'] = f'@echo off\r\ncd /d "%~dp0"\r\nif not exist ".venv\\Scripts\\python.exe" (\r\n echo Run Install-Windows.cmd first.\r\n pause\r\n exit /b 1\r\n)\r\n".venv\\Scripts\\python.exe" -X utf8 launch.py --mode {mode} %*\r\npause\r\n'
        extras[f'Run-Q{mode}-macOS.command'] = f'#!/bin/bash\ncd "$(dirname "$0")" || exit 1\nif [ ! -x .venv/bin/python ]; then\n echo "Run bash Install-macOS.command first."\n exit 1\nfi\n.venv/bin/python -X utf8 launch.py --mode {mode} "$@"\nstatus=$?\nread -r -p "Press Enter to close..."\nexit "$status"\n'
    if args.include_research:
        extras['README.md'] += '''
## 本次另包更新

本包另附路线边际价值与局部续策价值两轮实验的候选代码、原始统计、图表和重放入口。
后者独立700场确认名义平均快0.096065%，但未达到预设收益与CPU门槛；仅供研究，
默认仍为已经验证的 bounded / exact。详见 `output/局部续策价值实验/README.md`。
新增续策计算复用实验：组合版 both 相对原 d2_50 的独立串行程序耗时降低32.81%，
700对新场景与84对压力场景动作和模拟费用一致。这个收益是程序计算加速，
不能解释为机器狗任务时间降低32.81%；相对bounded的任务时间收益尚未确认稳定。
研究入口：`python run_reuse_model.py --strategy recommended --seed 42 --count 13`；
原实现对照：`python run_reuse_model.py --strategy original --seed 42 --count 13`。
详见 `output/续策计算复用实验/README.md`，附原始数据、方案、图表与审计记录。
新增已完成的测向残差预测实验：六个候选共2699次策略运行，锁定local_50后，
700场独立确认平均仅快0.013048%，95%区间跨零，程序耗时也未达门槛，未采用。
研究回放：`python run_history_model.py --strategy local_50 --seed 42 --count 13`；
`--strategy recommended`仍运行bounded。完整来源甄别、可观测性反例、原始数据、
分源数图表和日志审计见 `output/测向残差预测实验/README.md`。
本包继续补入已完成的朝向分区、联合记忆、分支探针、全程续行和跨频道探针五轮研究。
最新跨频道候选j1_w100：10—16源各100场配对确认，平均比exact快1.127535%，
501/700场更快，最坏单场慢14.30%；原历史及压力门槛通过。
它比未发布的prior研究版平均慢0.400%，未通过当轮全部预设条件，独立复核尚未进行。
因此默认bounded/exact不变；可单独运行最新候选（这不是官方成绩或全局最优保证）：
`python launch.py --mode 4 --candidate --seed 42 --count 13`。
Windows另有 `Run-Q4-Cross-Candidate-Windows.cmd`，macOS另有
`Run-Q4-Cross-Candidate-macOS.command`，分别使用同一候选。
方法、原始数据、分源数统计及四张图见 `output/跨频道探针实验/README.md`。
各研究文件中的“仅本地保存”描述其归档时状态；用户随后明确授权本次v5打包上传，
这不表示启动后续自动发布。未完成的固定候选复核没有伪造数据或纳入已验证成绩。
旧版运行包仍保留在仓库 releases 目录。此次未新建完整论文、Word或PDF。
'''
        extras['Run-Q4-Cross-Candidate-Windows.cmd'] = extras['Run-Q4-Windows.cmd'].replace('launch.py --mode 4','launch.py --mode 4 --candidate')
        extras['Run-Q4-Cross-Candidate-macOS.command'] = extras['Run-Q4-macOS.command'].replace('launch.py --mode 4','launch.py --mode 4 --candidate')
    if not args.include_research:
        # Stable packages expose only adopted defaults and their original controls.
        extras['launch.py'] = extras['launch.py'].replace(
            "    ap.add_argument('--candidate', action='store_true', help='Run the latest Q4 cross-channel research candidate')\n", '')
        extras['launch.py'] = extras['launch.py'].replace(
            "    if a.candidate and (a.mode!=4 or a.compare or a.check):\n"
            "        ap.error('--candidate requires --mode 4 and cannot be combined with --compare or --check')\n", '')
        extras['launch.py'] = extras['launch.py'].replace(
            "    if a.candidate:\n"
            "        subprocess.run([sys.executable,'-X','utf8',str(ROOT/'run_cross_model.py'),'--strategy','j1_w100',*args],cwd=ROOT,check=True)\n"
            "    elif a.compare:\n", "    if a.compare:\n")
        assert '--candidate' not in extras['launch.py'] and 'a.candidate' not in extras['launch.py']
        extras['README.md'] += '\n本包为 stable 发布：提供已通过本研究分支采纳条件的 bounded/exact 默认及旧版对照入口。默认算法保持不变，本次打包不代表新的性能提升或全局最优；未通过完整采纳条件的研究候选不作为本包入口。\n'
    if args.release_note:
        extras['README.md'] += f'\n本次版本核验与范围说明：[{args.release_note}]({args.release_note})。\n'
    files.update({p:s.encode('utf-8') for p,s in extras.items()})
    manifest = dict(source_commit=ref, channel='research' if args.include_research else 'stable',
                    defaults={'q3':'bounded','q4':'exact'},
                    files={p:hashlib.sha256(b).hexdigest() for p,b in sorted(files.items())})
    files['MANIFEST.json'] = json.dumps(manifest,ensure_ascii=False,indent=2).encode('utf-8')
    OUT.mkdir(exist_ok=True)
    target=OUT/(name+'.zip')
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p,b in sorted(files.items()):
            info=zipfile.ZipInfo(name+'/'+p, date_time=(2026,9,12,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=(0o100755 if p.endswith('.command') else 0o100644)<<16
            z.writestr(info,b)
    digest=hashlib.sha256(target.read_bytes()).hexdigest()
    (OUT/(name+'.sha256')).write_text(digest+'  '+target.name+'\n',encoding='utf-8')
    print(json.dumps(dict(path=str(target),files=len(files),bytes=target.stat().st_size,sha256=digest,source_commit=ref)))

if __name__=='__main__': main()
