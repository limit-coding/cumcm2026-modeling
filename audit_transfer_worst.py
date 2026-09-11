"""Replay and visualize the largest candidate regression, retaining all costs."""
from pathlib import Path
import sys,json,importlib.util
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/01_41机制迁移实验'
sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('transfer_experiment',HERE/'experiment.py')
ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)

def main():
    rows=[json.loads(s) for s in (HERE/'results/test.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows)==2800
    v=json.loads((HERE/'results/selected.json').read_text())['selected']
    base={r['seed']:r for r in rows if r['variant']=='h000'}
    chosen=max((r for r in rows if r['variant']==v),key=lambda r:r['virtual_time_s']/base[r['seed']]['virtual_time_s'])
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(11,10),layout='constrained');out=[]
    for strategy,ax in zip(['ref01','ref41','h000',v],axes.flat):
        reference=next(r for r in rows if r['seed']==chosen['seed'] and r['variant']==strategy)
        r=ex.execute((3,'worst_replay',chosen['n'],chosen['seed'],chosen['layout'],chosen['error'],0,strategy,True))
        assert r['valid'] and r['action_trace_sha256']==reference['action_trace_sha256'] and r['virtual_time_s']==reference['virtual_time_s']
        path=HERE/f'results/q3_worst_replay/{chosen["seed"]}_{strategy}'
        events=[json.loads(s) for s in (path/'events.jsonl').read_text(encoding='utf-8').splitlines()]
        points=[[0.,0.]]
        for e in events:
            if e.get('kind')=='request' and e['request'].get('position'):
                q=e['request']['position'];points.append([q['x'],q['y']])
        scenario,_=ex.old.case(3,chosen['n'],chosen['seed'],chosen['layout'],chosen['error'],0)
        ax.plot([p[0] for p in points],[p[1] for p in points],'-',lw=.9,color='#3878a6',alpha=.8)
        ax.scatter([t.x for t in scenario.targets],[t.y for t in scenario.targets],c='#c54f35',s=20,label='True sources (display only)')
        ax.scatter([0],[0],marker='*',s=80,c='black',label='Start')
        ax.add_patch(plt.Circle((0,0),1800,fill=False,ls='--',color='gray'))
        ax.set(xlim=(-1900,1900),ylim=(-1900,1900),aspect='equal',xlabel='x (m)',ylabel='y (m)',
            title=f'{strategy}: {r["virtual_time_s"]:.1f}s, {r["measure_count"]} measurements')
        out.append(dict(variant=strategy,seed=r['seed'],valid=True,virtual_time_s=r['virtual_time_s'],move_m=r['move_m'],measure_count=r['measure_count'],action_trace_sha256=r['action_trace_sha256']))
    axes[0,0].legend(fontsize=8)
    fig.suptitle(f'Largest transfer regression: seed {chosen["seed"]}, n={chosen["n"]}, {chosen["layout"]}/{chosen["error"]}')
    (HERE/'figures').mkdir(exist_ok=True);fig.savefig(HERE/'figures/worst_routes.png',dpi=160);plt.close(fig)
    (HERE/'results/worst_replay.json').write_text(json.dumps(dict(valid=True,additional_runs=4,cases=out),indent=2))
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
