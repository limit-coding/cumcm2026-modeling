"""Package runnable code and short provenance docs; no virtualenv or user logs."""
from pathlib import Path
import zipfile
from . import ROOT, B3, HERE


def main():
    paths={ROOT/'run_b3_policy.py'}
    for directory in [HERE, ROOT/'policy_experiments', B3/'code', B3/'simulator_v2/jammer_sim']:
        paths.update(directory.glob('*.py'))
    paths.update(HERE.glob('*.json'))
    paths.add(ROOT/'output/B题第一问/code/geometry.py')
    for filename in ['requirements.txt','results/selected_config.json','results/ranking.json',
                     'results/ranking_advanced.json','results/ranking_final.json','simulator_v2/BASELINE.md']:
        paths.add(B3/filename)
    for filename in ['policy_experiments/README.md','policy_experiments/FINAL_REPORT.md',
                     'output/B题第二问/B题第二问_PolicyB无信号扩展报告.md',
                     'output/B题第二问/文献驱动增量优化/文献精读与迁移依据.md',
                     'active_policy_b/PROTOCOL.md','active_policy_b/train_options.json']:
        paths.add(ROOT/filename)
    experience=ROOT/'第三问Policy体验'
    paths.update(experience.glob('*.md'))
    paths.add(experience/'.gitignore')
    for sub in ['Mac','Windows','验证']:
        paths.update(p for p in (experience/sub).iterdir() if p.is_file())
    target=experience/'第三问Policy体验包.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(paths):
            bundle.write(path,Path('B3-Policy-Experience')/path.relative_to(ROOT))
    print(f'{target}: {len(paths)} files, {target.stat().st_size / 1024:.1f} KiB')


if __name__=='__main__':
    main()
