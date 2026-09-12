"""Scene-paired identity audit, locked selection and independent timing analysis."""
from pathlib import Path
import csv,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/续策计算复用实验';OUT=HERE/'results'
sys.path.insert(0,str(HERE))
import experiment as ex
KEYS=('scenario_sha256','action_trace_sha256','virtual_time_s','move_m','measure_count','switch_count','clear_count','failed_clears','cleared_count')

def load(stage):
    rows=[json.loads(s) for s in (OUT/f'{stage}.jsonl').read_text(encoding='utf-8').splitlines()]
    design=json.loads((OUT/f'{stage}_design.json').read_text(encoding='utf-8'))
    assert design['hashes']==ex.hashes()
    expected={(j[3],j[7],j[9]) for j in design['jobs']}
    assert len(rows)==len(expected)==len(design['jobs'])
    assert {(r['seed'],r['variant'],r['repeat']) for r in rows}==expected
    assert all(r['valid'] for r in rows)
    return rows

def identities(rows):
    base={(r['seed'],r['repeat']):r for r in rows if r['variant']=='original'}
    results=[]
    for r in rows:
        if r['variant'] in ('original','bounded'):continue
        b=base[r['seed'],r['repeat']]
        results.append(dict(seed=r['seed'],variant=r['variant'],repeat=r['repeat'],
            mismatch=[k for k in KEYS if r[k]!=b[k]]))
    return results

def csv_write(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def select():
    stages={s:load(s) for s in ('smoke','dev','regression','serial_dev')}
    checks=[c for rows in stages.values() for c in identities(rows)]
    eligible=[v for v in ('lazy','memo','both') if all(not c['mismatch'] for c in checks if c['variant']==v)]
    timing=stages['serial_dev'];metrics={}
    for v in ('original','lazy','memo','both'):
        rr=[r for r in timing if r['variant']==v]
        metrics[v]=dict(mean_s=float(np.mean([r['program_time_s'] for r in rr])),
                        p95_s=float(np.quantile([r['program_time_s'] for r in rr],.95)),
                        mean_skips=float(np.mean([r['reuse_stats'].get('primary_skips',0) for r in rr])),
                        mean_hits=float(np.mean([r['reuse_stats'].get('cache_hits',0) for r in rr])))
    selected=min(eligible or ['original'],key=lambda v:metrics[v]['mean_s'])
    record=dict(selected=selected,eligible=eligible,metrics=metrics,identity_comparisons=len(checks),
                identity_failures=[c for c in checks if c['mismatch']],scope='research implementation only')
    target=OUT/'selected.json';assert not target.exists(),'Selection is locked'
    target.write_text(json.dumps(record,indent=2),encoding='utf-8')
    csv_write('screening.csv',[dict(variant=v,**m) for v,m in metrics.items()])
    print(json.dumps(record,indent=2))

def bootstrap(a,b,counts,seed=180888001):
    rng=np.random.default_rng(seed);parts=[]
    for n in sorted(set(counts)):
        idx=np.where(counts==n)[0];parts.append(rng.choice(idx,size=(6000,len(idx)),replace=True))
    ix=np.concatenate(parts,axis=1)
    return list(map(float,np.quantile(100*(1-b[ix].mean(axis=1)/a[ix].mean(axis=1)),[.025,.975])))

def finish():
    stages={s:load(s) for s in ('smoke','dev','regression','serial_dev','test','stress','cpu')}
    checks=[dict(stage=s,**c) for s,rs in stages.items() for c in identities(rs)]
    selected=json.loads((OUT/'selected.json').read_text())['selected']
    cpu=stages['cpu'];seeds=sorted({r['seed'] for r in cpu});pairs=[]
    for seed in seeds:
        rr=[r for r in cpu if r['seed']==seed];row=dict(seed=seed,n=rr[0]['n'])
        for v in ('original',selected):
            values=[r['program_time_s'] for r in rr if r['variant']==v]
            assert len(values)==2
            row[v]=float(np.mean(values))
        pairs.append(row)
    a=np.array([r['original'] for r in pairs]);b=np.array([r[selected] for r in pairs]);counts=np.array([r['n'] for r in pairs])
    gain=float(100*(1-b.mean()/a.mean()));interval=bootstrap(a,b,counts)
    by_count=[dict(n=n,original_s=float(a[counts==n].mean()),candidate_s=float(b[counts==n].mean()),
                   gain_pct=float(100*(1-b[counts==n].mean()/a[counts==n].mean()))) for n in range(10,17)]
    failures=[c for c in checks if c['mismatch']]
    gates=dict(all_correct=True,all_action_identities=not failures,mean_speedup_at_least_15pct=gain>=15,
               speedup_ci_positive=interval[0]>0,every_count_no_slower=all(r['gain_pct']>=0 for r in by_count),
               p95_no_slower=float(np.quantile(b,.95))<=float(np.quantile(a,.95)))
    test=stages['test'];sim=[]
    for n in range(10,17):
        row=dict(n=n,scenes=100)
        for v in ('bounded','original',selected):row[v]=float(np.mean([r['average_time_s'] for r in test if r['n']==n and r['variant']==v]))
        row['gain_vs_bounded_pct']=100*(1-row[selected]/row['bounded']);sim.append(row)
    simbase={r['seed']:r for r in test if r['variant']=='bounded'}
    sims=sorted((r for r in test if r['variant']==selected),key=lambda r:r['seed'])
    sa=np.array([simbase[r['seed']]['average_time_s'] for r in sims]);sb=np.array([r['average_time_s'] for r in sims]);sn=np.array([r['n'] for r in sims])
    sim_interval=bootstrap(sa,sb,sn,180888002)
    result=dict(selected=selected,retain_accelerated_research=all(gates.values()),gates=gates,
        original_mean_s=float(a.mean()),candidate_mean_s=float(b.mean()),gain_pct=gain,ci95_pct=interval,
        original_p95_s=float(np.quantile(a,.95)),candidate_p95_s=float(np.quantile(b,.95)),
        independent_cpu_scenes=len(pairs),repeats_per_scene=2,identity_comparisons=len(checks),identity_failures=failures,
        runs=sum(map(len,stages.values())),default_unchanged='Q3 bounded / Q4 exact',
        simulation=dict(bounded_mean_s=float(sa.mean()),candidate_mean_s=float(sb.mean()),gain_pct=float(100*(1-sb.mean()/sa.mean())),ci95_pct=sim_interval,
                        wins=int(sum(sb<sa-1e-7)),ties=int(sum(abs(sb-sa)<=1e-7)),losses=int(sum(sb>sa+1e-7))))
    (OUT/'decision.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    (OUT/'identity_audit.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
    csv_write('cpu_by_count.csv',by_count);csv_write('cpu_paired_scenes.csv',pairs);csv_write('simulation_by_count.csv',sim)
    csv_write('confirmation_cases.csv',[{k:r[k] for k in ('n','seed','variant','virtual_time_s','average_time_s','valid','scenario_sha256','action_trace_sha256')} for r in test])
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    sel=json.loads((OUT/'selected.json').read_text());variants=list(sel['metrics'])
    ax[0,0].bar(variants,[sel['metrics'][v]['mean_s'] for v in variants],color=['#777','#4c9','#49c','#c94'])
    ax[0,0].set(title='Serial screening: 14 paired scenes',ylabel='Program time (seconds / scene)')
    for v,label in (('original_s','Original d2_50'),('candidate_s',selected)):
        ax[0,1].plot(range(10,17),[r[v] for r in by_count],'o-',label=label)
    ax[0,1].set(title='Independent serial confirmation',xlabel='Source count',ylabel='Program time (s)');ax[0,1].legend()
    ax[1,0].scatter(a,b,color='#218b87');limit=max(a.max(),b.max())*1.05
    ax[1,0].plot([0,limit],[0,limit],'--',c='gray');ax[1,0].set(xlabel='Original program time (s)',ylabel='Accelerated program time (s)',title=f'35 scenes; speedup {gain:.1f}% [{interval[0]:.1f}, {interval[1]:.1f}]')
    ax[1,1].bar(range(10,17),[r['gain_vs_bounded_pct'] for r in sim],color='#49c');ax[1,1].axhline(0,c='black')
    ax[1,1].set(title='Physical simulation gain vs bounded (100/count)',xlabel='Source count',ylabel='Simulated time saved (%)')
    fig.suptitle('Computation reuse: same actions as d2_50; bounded remains the default')
    (HERE/'figures').mkdir(exist_ok=True);fig.savefig(HERE/'figures/comparison.png',dpi=160);plt.close(fig)
    lines=['# 续策计算复用实验结果','',f'研究候选：{selected}；保留等价加速实现：{result["retain_accelerated_research"]}；默认仍为bounded/exact。',
        '',f'共{result["runs"]}次策略运行；{len(checks)}次配对身份核验，失配{len(failures)}。',
        f'串行计时35个独立场景、每场两次：{a.mean():.4f}→{b.mean():.4f}秒/场；加速{gain:.3f}%，95%区间{interval}。',
        '计时为控制器墙钟耗时，不包含解释器启动；同场两次先取均值后做分层bootstrap。',
        '', '| 源数 | 原续策程序秒 | 候选程序秒 | 加速% |','|---:|---:|---:|---:|']
    lines += [f'|{r["n"]}|{r["original_s"]:.4f}|{r["candidate_s"]:.4f}|{r["gain_pct"]:.3f}|' for r in by_count]
    lines += ['', '相对bounded的模拟费用独立比较（不是相对原续策的改进）：', '', '|源数|bounded秒/源|候选秒/源|节省%|','|---:|---:|---:|---:|']
    lines += [f'|{r["n"]}|{r["bounded"]:.4f}|{r[selected]:.4f}|{r["gain_vs_bounded_pct"]:.4f}|' for r in sim]
    lines += ['', '本轮计算优化没有改变机器狗动作或模拟成本。收益不足0.5%的原问题仍存在，计算加速不是默认策略采用依据。', '', '![对比](figures/comparison.png)']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':select() if sys.argv[1]=='select' else finish()
