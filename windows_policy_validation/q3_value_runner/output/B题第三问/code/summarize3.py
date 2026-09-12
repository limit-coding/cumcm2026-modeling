from pathlib import Path
import json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def metrics(rows):
    x=np.array([r['average_time_s'] for r in rows])
    return dict(cases=len(rows),complete=sum(r['complete'] for r in rows),
       total_targets=sum(r['total_targets'] for r in rows),cleared=sum(r['cleared_count'] for r in rows),
       mean_s=float(x.mean()),median_s=float(np.median(x)),p95_s=float(np.percentile(x,95)),max_s=float(x.max()),
       pooled_s=sum(r['virtual_time_s'] for r in rows)/sum(r['cleared_count'] for r in rows),
       mean_total_s=float(np.mean([r['virtual_time_s'] for r in rows])),
       mean_move_m=float(np.mean([r['move_m'] for r in rows])),
       mean_measures=float(np.mean([r['measure_count'] for r in rows])),
       mean_switches=float(np.mean([r['switch_count'] for r in rows])),
       failed_clears=sum(r['failed_clears'] for r in rows),max_runtime_s=max(r['program_time_s'] for r in rows),
       max_time_error_s=max(r['time_accounting_error_s'] for r in rows),
       mean_cost={k:float(np.mean([r['cost_seconds'][k] for r in rows])) for k in rows[0]['cost_seconds']},
       lower_bound_ratio_mean=float(np.mean([r['virtual_time_s']/r['clairvoyant_lower_bound_s'] for r in rows])))


def main():
    rows=json.loads((ROOT/'results/validation.json').read_text())
    a=[r for r in rows if r['config']['policy']=='adaptive']
    b=[r for r in rows if r['config']['policy']=='baseline']
    key=lambda r:(r['seed'],r['layout'],r['error_model'])
    a.sort(key=key);b.sort(key=key)
    assert [key(r) for r in a]==[key(r) for r in b]
    av=np.array([r['average_time_s'] for r in a]);bv=np.array([r['average_time_s'] for r in b])
    seeds=sorted({r['seed'] for r in a})
    blocka=np.array([np.mean([r['average_time_s'] for r in a if r['seed']==s]) for s in seeds])
    blockb=np.array([np.mean([r['average_time_s'] for r in b if r['seed']==s]) for s in seeds])
    rng=np.random.default_rng(20260911)
    idx=rng.integers(0,len(seeds),size=(20000,len(seeds)))
    reduction=1-blocka[idx].mean(axis=1)/blockb[idx].mean(axis=1)
    delta=(blockb[idx]-blocka[idx]).mean(axis=1)
    summary=dict(selected=metrics(a),baseline=metrics(b),
        relative_reduction=1-av.mean()/bv.mean(),mean_paired_saving_s=float((bv-av).mean()),
        relative_reduction_cluster_bootstrap95=list(np.quantile(reduction,[.025,.975])),
        paired_saving_cluster_bootstrap95=list(np.quantile(delta,[.025,.975])),
        seed_clusters=len(seeds),paired_wins=int(sum(av<bv)),paired_losses=int(sum(av>bv)),
        by_layout={k:{'selected':metrics([r for r in a if r['layout']==k]),'baseline':metrics([r for r in b if r['layout']==k])} for k in sorted({r['layout'] for r in a})},
        by_error={k:{'selected':metrics([r for r in a if r['error_model']==k]),'baseline':metrics([r for r in b if r['error_model']==k])} for k in sorted({r['error_model'] for r in a})},
        examples=[r for r in a if r['seed']==200 and r['error_model']=='smooth' and r['layout'] in ('uniform','boundary','clustered')])
    stress=json.loads((ROOT/'results/stress.json').read_text())
    summary['stress']=dict(cases=len(stress),complete=sum(r['complete'] and r['cleared_fraction']==1 for r in stress),
                           cleared=sum(r['cleared_count'] for r in stress),failed_clears=sum(r['failed_clears'] for r in stress),
                           max_runtime_s=max(r['program_time_s'] for r in stress))
    (ROOT/'results/summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    print(json.dumps({k:v for k,v in summary.items() if k not in ['by_layout','by_error','examples']},indent=2))


if __name__=='__main__':main()
