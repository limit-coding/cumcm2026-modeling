"""Local delivery helpers; frozen controller evidence is untouched."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/全程续行探针实验'

def main():
    if (HERE/'delivery_manifest.json').exists():raise RuntimeError('Already archived')
    t=(ROOT/'verify_probe_delivery.py').read_text(encoding='utf-8').replace('分支预测探针实验','全程续行探针实验').replace('run_probe_model.py','run_context_model.py')
    (ROOT/'verify_context_delivery.py').write_text(t,encoding='utf-8')
    t=(ROOT/'archive_probe.py').read_text(encoding='utf-8').replace('分支预测探针实验','全程续行探针实验')
    a=t.index('HELPERS=');b=t.index('\n\ndef main',a)
    t=t[:a]+'''HELPERS=('analyze_context.py','audit_context.py','verify_context_kernel.py','verify_context_identity.py',
         'run_context_model.py','diagnose_context.py','review_context_mechanism.py','archive_context.py',
         'finalize_context_docs.py','prepare_context_experiment.py','prepare_context_delivery.py','verify_context_delivery.py',
         'verify_context_submodularity.py','analyze_q4_transfer.py')
'''+t[b:]
    (ROOT/'archive_context.py').write_text(t,encoding='utf-8')
    t=(ROOT/'review_probe_mechanism.py').read_text(encoding='utf-8').replace('analyze_probe','analyze_context').replace("'joint'","'prior'")
    a=t.index('    print(json.dumps(')
    t=t[:a]+'''    dev,_=load('dev');effects=[];mechanisms=[]
    base={r['seed']:r for r in dev if r['variant']=='base'}
    for variant in sorted({r['variant'] for r in dev}):
        group=[r for r in dev if r['variant']==variant]
        mechanisms.append(dict(variant=variant,**{k:sum(r['context_stats'][k] for r in group) for k in group[0]['context_stats']}))
    for weight in (25,50,100):
        off={r['seed']:r for r in dev if r['variant']==f'c0_w{weight}'}
        on={r['seed']:r for r in dev if r['variant']==f'c1_w{weight}'}
        delta=[(on[s]['virtual_time_s']-off[s]['virtual_time_s'])/off[s]['n'] for s in sorted(off)]
        effects.append(dict(weight=weight,commit_minus_no_commit_s_per_source=float(np.mean(delta)),cases=len(delta)))
    write_csv(OUT/'development_commit_effect.csv',effects);write_csv(OUT/'context_mechanisms.csv',mechanisms)
    print(json.dumps(dict(historical=summary,prediction_records=len(calibration),commit_effects=effects,mechanisms=mechanisms),indent=2))

if __name__=='__main__':main()
'''
    (ROOT/'review_context_mechanism.py').write_text(t,encoding='utf-8')
    print('Prepared context evidence helpers')

if __name__=='__main__':main()
