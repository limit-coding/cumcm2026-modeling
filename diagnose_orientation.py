"""Paired descriptive diagnostics; retain every scene and all frozen decision gates."""
from analyze_orientation import ROOT,HERE,OUT,BASE,load,paired,write_csv
import argparse,hashlib,importlib.util,json
import numpy as np

def encode(x):
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    raise TypeError(type(x))

def main():
    ap=argparse.ArgumentParser()
    bundled=HERE/'support/assumption_checks.py'
    ap.add_argument('--skill-helper',type=__import__('pathlib').Path,default=bundled if bundled.exists() else __import__('pathlib').Path.home()/'.codex/skills/statistical-analysis/scripts/assumption_checks.py')
    a=ap.parse_args();spec=importlib.util.spec_from_file_location('assumption_checks',a.skill_helper)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    rows,_=load('test');cpu,_=load('cpu');v=json.loads((OUT/'selected.json').read_text())['selected']
    seeds,x,y,counts=paired(rows,v);d=x-y
    assert np.isfinite(x).all() and np.isfinite(y).all()
    descriptive={}
    for label,z in ((BASE,x),(v,y),('paired_saved_seconds',d)):
        descriptive[label]=dict(n=len(z),mean=float(z.mean()),sd=float(z.std(ddof=1)),median=float(np.median(z)),minimum=float(z.min()),maximum=float(z.max()))
    report=dict(missing=0,excluded=0,descriptives=descriptive,paired_difference_iqr=float(np.quantile(d,.75)-np.quantile(d,.25)),
        outlier_caution='Many exact ties can collapse the IQR to zero; flagged nonzero differences are not data errors and must not be deleted.',
        helper_sha256=hashlib.sha256(a.skill_helper.read_bytes()).hexdigest(),
        normality=helper.check_normality(d,name='Paired saved seconds per source',plot=False),
        outliers=helper.detect_outliers(d,name='Paired saved seconds per source',plot=False),
        interpretation='Supplementary diagnosis. Paired scenes are the unit. No observations excluded. Prespecified stratified bootstrap remains the primary uncertainty estimate; subgroup results are exploratory, not new adoption gates.')
    (OUT/'statistical_diagnostics.json').write_text(json.dumps(report,indent=2,default=encode),encoding='utf-8')
    groups=[];base={r['seed']:r for r in rows if r['variant']==BASE};candidate={r['seed']:r for r in rows if r['variant']==v}
    for factor in ('error','layout','profile'):
        for value in sorted({r[factor] for r in rows}):
            ss=[s for s in seeds if base[s][factor]==value]
            aa=np.array([base[s]['virtual_time_s']/base[s]['n'] for s in ss]);bb=np.array([candidate[s]['virtual_time_s']/candidate[s]['n'] for s in ss])
            groups.append(dict(factor=factor,value=value,cases=len(ss),baseline_s=float(aa.mean()),candidate_s=float(bb.mean()),gain_pct=float(100*(1-bb.mean()/aa.mean())),wins=int(sum(bb<aa-1e-7)),ties=int(sum(abs(bb-aa)<=1e-7)),losses=int(sum(bb>aa+1e-7))))
    write_csv(OUT/'exploratory_subgroups.csv',groups)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(13,8),layout='constrained')
    axes[0,0].hist(d,bins=45,color='#3878a6');axes[0,0].axvline(0,c='black',ls='--');axes[0,0].set(title='All 700 paired differences',xlabel='Saved seconds / source',ylabel='Scenes')
    points=axes[0,1].scatter(x,d,s=12,c=counts,cmap='viridis',alpha=.65);fig.colorbar(points,ax=axes[0,1],label='Source count');axes[0,1].axhline(0,c='black',ls='--');axes[0,1].set(title='No outliers removed',xlabel='Baseline seconds / source',ylabel='Saved seconds / source')
    er=[g for g in groups if g['factor']=='error'];axes[1,0].barh([g['value'] for g in er],[g['gain_pct'] for g in er]);axes[1,0].axvline(0,c='black');axes[1,0].set(title='Error-model subgroups (exploratory)',xlabel='Saved time (%)')
    for variant in (BASE,v):
        axes[1,1].plot(range(10,17),[np.mean([r['program_time_s'] for r in cpu if r['variant']==variant and r['n']==n]) for n in range(10,17)],'o-',label=variant)
    axes[1,1].set(title='Serial controller wall-clock, 3 scenes/count',xlabel='Source count',ylabel='Mean program seconds');axes[1,1].legend()
    fig.savefig(HERE/'figures/diagnostics.png',dpi=160);plt.close(fig)
    print(json.dumps(dict(descriptives=descriptive,subgroups=groups),indent=2))

if __name__=='__main__':main()
