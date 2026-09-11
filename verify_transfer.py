"""Verify source identity and same-scene baseline behavior of the transfer harness."""
from pathlib import Path
import sys,json,hashlib,importlib.util
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/01_41机制迁移实验'
sys.path.insert(0,str(HERE))
spec=importlib.util.spec_from_file_location('transfer_experiment',HERE/'experiment.py')
ex=importlib.util.module_from_spec(spec);spec.loader.exec_module(ex)

def main():
    prior=ROOT/'output/41与本地配对对比_20260911'
    catalog=json.loads((HERE/'reference_recipes.json').read_text(encoding='utf-8'))
    refs={r['number']:r for r in catalog}
    cfg=json.loads((ROOT/'output/B题第三问/results/selected_config.json').read_text())
    assert refs[1]['config']==refs[41]['config']==cfg
    assert hashlib.sha256((HERE/'reference_b.py').read_bytes()).hexdigest()==refs[41]['source_sha256']
    matched=[]
    source_hashes=json.loads((HERE/'reference_hashes.json').read_text(encoding='utf-8'))
    for rel,expected in source_hashes.items():
        assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==expected,rel
        if (prior/'source'/rel).exists():assert (ROOT/rel).read_bytes()==(prior/'source'/rel).read_bytes(),rel
        matched.append(rel)
    smoke=[json.loads(s) for s in (HERE/'results/smoke.jsonl').read_text(encoding='utf-8').splitlines()]
    cases=[]
    for r in smoke:
        if r['variant']!='h000':continue
        b=ex.old.execute((3,'identity',r['n'],r['seed'],r['layout'],r['error'],0,'guarded_all',False))
        assert b['valid'] and r['valid'] and b['scenario_sha256']==r['scenario_sha256']
        assert b['action_trace_sha256']==r['action_trace_sha256'] and b['virtual_time_s']==r['virtual_time_s']
        cases.append(dict(n=r['n'],seed=r['seed'],valid=True,action_trace_sha256=b['action_trace_sha256']))
    assert len(cases)==7
    result=dict(valid=True,matched_files=matched,source_hashes=source_hashes,reference41_sha256=refs[41]['source_sha256'],
                recipe01=refs[1],recipe41=refs[41],baseline_identity=cases,additional_runs=7)
    (HERE/'results/identity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Source/config verified; h000 matches guarded_all in 7/7 replayed scenes')
if __name__=='__main__':main()
