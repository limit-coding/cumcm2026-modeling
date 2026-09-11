import json
import numpy as np
from experiments4 import ROOT


def stats(rows):
    val=np.array([r['average_time_s'] for r in rows])
    return dict(cases=len(rows),complete=sum(r['complete'] for r in rows),
      targets=sum(r['total_targets'] for r in rows),cleared=sum(r['cleared_count'] for r in rows),
      mean_s=float(val.mean()),median_s=float(np.median(val)),p95_s=float(np.quantile(val,.95)),
      weighted_mean_s=sum(r['virtual_time_s'] for r in rows)/sum(r['cleared_count'] for r in rows),
      mean_total_s=float(np.mean([r['virtual_time_s'] for r in rows])),
      mean_move_m=float(np.mean([r['move_m'] for r in rows])),
      mean_measure=float(np.mean([r['measure_count'] for r in rows])),
      mean_scan=float(np.mean([r['scan_count'] for r in rows])),
      max_program_s=max(r['program_time_s'] for r in rows),
      failed_clears=sum(r['failed_clears'] for r in rows),
      pair_negative_cuts=sum(r['pair_negative_cuts'] for r in rows),
      optical_fallbacks=sum(r['optical_fallbacks'] for r in rows),
      cost_means={k:float(np.mean([r['cost_seconds'][k] for r in rows])) for k in rows[0]['cost_seconds']})

if __name__=='__main__':
    rows=json.loads((ROOT/'results/validation.json').read_text())
    selected,ring,mesh=rows[:400],rows[400:800],rows[800:]
    stress=json.loads((ROOT/'results/stress.json').read_text())
    out={name:stats(group) for name,group in [('selected',selected),('ring_baseline',ring),('mesh_baseline',mesh),('stress',stress)]}
    for field in ('layout','error_model','beam'):
        out[field]={v:{name:stats([r for r in group if r[field]==v]) for name,group in [('selected',selected),('ring_baseline',ring)]} for v in sorted(set(r[field] for r in selected))}
    a=np.array([r['average_time_s'] for r in selected]);b=np.array([r['average_time_s'] for r in ring])
    out['relative_improvement_vs_ring']=1-a.mean()/b.mean()
    out['relative_improvement_vs_mesh']=1-a.mean()/out['mesh_baseline']['mean_s']
    out['paired_wins_vs_ring']=int((a<b).sum())
    # Repeated layouts/errors share a seed: resample whole seed blocks.
    aa=a.reshape(20,20).mean(axis=1);bb=b.reshape(20,20).mean(axis=1)
    idx=np.random.default_rng(99173).integers(0,20,(20000,20))
    bootstrap=1-aa[idx].mean(axis=1)/bb[idx].mean(axis=1)
    out['improvement_seed_bootstrap_95']=np.quantile(bootstrap,[.025,.975]).tolist()
    out['max_accounting_error_s']=max(r['time_accounting_error_s'] for r in rows+stress)
    out['max_truth_inclusion_violation_m']=max(r['max_inclusion_violation_m'] for r in rows+stress)
    out['inclusion_checks']=sum(r['inclusion_checks'] for r in rows+stress)
    out['all_evaluator_agrees']=all(r['evaluator_agrees'] for r in rows+stress)
    (ROOT/'results/summary.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
