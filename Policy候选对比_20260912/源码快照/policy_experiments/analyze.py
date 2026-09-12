"""Pairwise causal comparisons and seed-cluster bootstrap uncertainty."""
import argparse
import json
from pathlib import Path
import numpy as np
from .runner import save


def compare(rows,control,experiment):
    a={r['case']:r for r in rows if r['policy']==control}
    b={r['case']:r for r in rows if r['policy']==experiment}
    if set(a)!=set(b):
        raise ValueError('Case sets differ')
    keys=sorted(a)
    seeds=sorted({a[k]['seed'] for k in keys})
    # Resample seed clusters, preserving paired layouts and error-field variants.
    ma=np.array([np.mean([a[k]['average_time_s'] for k in keys if a[k]['seed']==s]) for s in seeds])
    mb=np.array([np.mean([b[k]['average_time_s'] for k in keys if b[k]['seed']==s]) for s in seeds])
    rng=np.random.default_rng(20260911)
    indices=rng.integers(0,len(seeds),size=(10000,len(seeds)))
    boot_delta=(mb[indices]-ma[indices]).mean(axis=1)
    boot_improvement=100*(1-mb[indices].mean(axis=1)/ma[indices].mean(axis=1))
    gain=100*(1-mb.mean()/ma.mean())
    delta=mb.mean()-ma.mean()
    wins=sum(b[k]['passed'] and a[k]['passed'] and b[k]['average_time_s'] < a[k]['average_time_s']-1e-6 for k in keys)
    losses=sum(b[k]['passed'] and a[k]['passed'] and b[k]['average_time_s'] > a[k]['average_time_s']+1e-6 for k in keys)
    cost={name:float(np.mean([b[k]['cost_seconds'][name]-a[k]['cost_seconds'][name] for k in keys]))
          for name in ('move','measure','switch','optical','laser')}
    stage={name:float(np.mean([b[k]['stage_cost_seconds'][name]['move']-a[k]['stage_cost_seconds'][name]['move'] for k in keys]))
           for name in ('search','localize','clear')}
    return dict(control=control,experiment=experiment,cases=len(keys),seed_clusters=len(seeds),
                eligible=all(a[k]['passed'] and b[k]['passed'] for k in keys),
                delta_mean_s=float(delta),improvement_pct=float(gain),
                delta_mean_95ci_s=np.percentile(boot_delta,[2.5,97.5]).tolist(),
                improvement_95ci_pct=np.percentile(boot_improvement,[2.5,97.5]).tolist(),
                wins=wins,losses=losses,ties=len(keys)-wins-losses,
                mean_episode_cost_delta_s=cost,mean_episode_movement_stage_delta_s=stage)


def analyze(out):
    out=Path(out);rows=json.loads((out/'rows.json').read_text())
    summary=json.loads((out/'comparison.json').read_text())
    names=summary['policies']
    pairs=[('frozen',p) for p in names if p!='frozen']
    pairs += [(f'pdf_immediate_{loc}',f'pdf_{timing}_{loc}') for loc in ('frozen','gain','rollout') for timing in ('deferred','hybrid')]
    pairs += [(f'pdf_{timing}_frozen',f'pdf_{timing}_{loc}') for timing in ('immediate','deferred','hybrid') for loc in ('gain','rollout')]
    effects=[compare(rows,a,b) for a,b in pairs if a in names and b in names]
    save(out/'paired_inference.json',dict(method='paired seed-cluster percentile bootstrap; 10000 draws, seed 20260911',
        note='Exploratory multiple comparisons, no multiplicity correction; finite synthetic cases do not prove universal dominance.',effects=effects))
    lines=['# 配对收益与来源','',
           '区间采用 seed 为单位的配对 cluster bootstrap（10000次重采样，固定随机种子），保持同 seed 下布局和误差场的相关性。改善为正表示实验更快。区间描述本批合成场景的不确定性；多候选筛选未做多重比较校正，不作为全局最优证明。','',
           '| 实验 | 对照 | 改善 | 改善95%区间 | 胜/负/平 | 全清合格 |','|---|---|---:|---:|---:|---|']
    for e in effects:
        lo,hi=e['improvement_95ci_pct']
        lines.append(f"| {e['experiment']} | {e['control']} | {e['improvement_pct']:+.2f}% | [{lo:+.2f}%, {hi:+.2f}%] | {e['wins']}/{e['losses']}/{e['ties']} | {e['eligible']} |")
    lines+=['','以下为每局成本差（实验 - 对照），负数节省时间。','',
            '| 实验相对 frozen | 搜索移动秒 | 定位移动秒 | clear 移动秒 | measure 秒 | 切频秒 | clear 动作秒 |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for e in effects:
        if e['control']!='frozen':continue
        st=e['mean_episode_movement_stage_delta_s'];c=e['mean_episode_cost_delta_s']
        lines.append(f"| {e['experiment']} | {st['search']:+.2f} | {st['localize']:+.2f} | {st['clear']:+.2f} | {c['measure']:+.2f} | {c['switch']:+.2f} | {c['optical']+c['laser']:+.2f} |")
    (out/'paired_analysis.md').write_text('\n'.join(lines)+'\n')
    return effects


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('suite',type=Path);args=p.parse_args();analyze(args.suite)
