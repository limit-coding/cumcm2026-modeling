"""Supplementary paired-data diagnostics; never removes observations or changes gates."""
from pathlib import Path
import argparse,hashlib,importlib.util,json
import numpy as np
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/续策计算复用实验';OUT=HERE/'results'

def main():
    ap=argparse.ArgumentParser()
    bundled=ROOT/'.agents/skills/statistical-analysis/scripts/assumption_checks.py'
    ap.add_argument('--skill-helper',type=Path,default=bundled if bundled.exists() else Path.home()/'.codex/skills/statistical-analysis/scripts/assumption_checks.py')
    a=ap.parse_args()
    spec=importlib.util.spec_from_file_location('assumption_checks',a.skill_helper)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    rows=[json.loads(s) for s in (OUT/'cpu.jsonl').read_text(encoding='utf-8').splitlines()]
    selected=json.loads((OUT/'selected.json').read_text())['selected']
    seeds=sorted({r['seed'] for r in rows});values={};desc={};repeats={}
    for variant in ('original',selected):
        data=np.array([[next(r['program_time_s'] for r in rows if r['seed']==s and r['repeat']==rep and r['variant']==variant) for rep in (0,1)] for s in seeds])
        assert np.isfinite(data).all() and np.all(data>0)
        values[variant]=data.mean(axis=1)
        x=values[variant]
        desc[variant]=dict(n=len(x),mean=float(x.mean()),sd=float(x.std(ddof=1)),median=float(np.median(x)),minimum=float(x.min()),maximum=float(x.max()))
        repeats[variant]=dict(median_absolute_repeat_gap_s=float(np.median(abs(data[:,0]-data[:,1]))),max_absolute_repeat_gap_s=float(np.max(abs(data[:,0]-data[:,1]))))
    difference=values['original']-values[selected]
    results=dict(missing=0,excluded=0,descriptives=desc,repeats=repeats,
        helper_sha256=hashlib.sha256(a.skill_helper.read_bytes()).hexdigest(),
        normality_diagnostic=helper.check_normality(difference,name='paired program-time difference',plot=False),
        outlier_diagnostic=helper.detect_outliers(difference,name='paired program-time difference',plot=False),
        interpretation='Diagnostics only. The prespecified stratified paired bootstrap is unchanged. All scenes including outliers remain. Hardware-specific wall-clock results; five independent scenes per count.')
    def encode(x):
        if isinstance(x,np.ndarray):return x.tolist()
        if isinstance(x,np.generic):return x.item()
        raise TypeError(type(x))
    (OUT/'statistical_diagnostics.json').write_text(json.dumps(results,indent=2,default=encode),encoding='utf-8')
    print(json.dumps(dict(descriptives=desc,repeats=repeats),indent=2))

if __name__=='__main__':main()
