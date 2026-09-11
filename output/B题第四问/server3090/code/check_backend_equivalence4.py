"""Compare original B4 reception overlay and new v2 overlay in the same runtime."""
import sys,os,json,importlib.util
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import validate_server4 as v
spec=importlib.util.spec_from_file_location('reference_experiments4',v.B4/'code/experiments4.py')
ref=importlib.util.module_from_spec(spec);spec.loader.exec_module(ref)
cfg=json.loads((v.B4/'results/selected_config.json').read_text());rows=[]
for job in v.jobs_for('equivalence',range(200,201),cfg):
    _,seed,layout,error,beam,cfg=job
    a=v.job_run(job);b=ref.run_one((seed,layout,error,beam,cfg,None))
    fields=('virtual_time_s','cleared_channels','measure_count','failed_clears','complete')
    assert all(a[k]==b[k] for k in fields),(layout,error)
    rows.append(dict(seed=seed,layout=layout,error_model=error,exact_physical_result=True))
p=Path(sys.argv[1]);p.write_text(json.dumps(rows,indent=2));print('Equivalent',len(rows))
