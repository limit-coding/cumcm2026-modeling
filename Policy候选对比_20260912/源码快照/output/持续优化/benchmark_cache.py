"""Serial paired AB/BA timing and exact action-equivalence validation."""
import bootstrap
from bootstrap import HERE
import json,time,hashlib,platform
import numpy as np
from compare import execute,valid,LAYOUTS,ERRORS
from geometry_acceleration import cached_geometry


def main():
    started=time.time()
    rows=[]
    # Discard first-use initialization for both modes; cached ring certificate
    # precomputation must not be charged to only one member of a comparison.
    for mode in (3,4):execute((mode,63000,'uniform','smooth','baseline',None,None))
    for mode in (3,4):
        for i in range(20):
            job=(mode,63000+i,LAYOUTS[i%4],ERRORS[(i//4)%5],'baseline',None,None)
            for repeat in range(3):
                pair={}
                for enabled in ((False,True) if (i+repeat)%2==0 else (True,False)):
                    if enabled:
                        with cached_geometry() as info:
                            r=execute(job);hits=info()._asdict()
                    else:r=execute(job);hits=None
                    assert valid(r)
                    pair[enabled]=r
                    rows.append(dict(problem=mode,seed=63000+i,repeat=repeat,cache=enabled,
                                     program_time_s=r['program_time_s'],average_time_s=r['average_time_s'],
                                     trace_sha256=r['action_trace_sha256'],cache_info=hits))
                for key in ('action_trace_sha256','virtual_time_s','move_m','cleared_count','measure_count','switch_count','failed_clears'):
                    assert pair[False][key]==pair[True][key],(mode,i,repeat,key)
            if (i+1)%5==0:print('cache',mode,i+1,'/20',flush=True)
    (HERE/'results/cache_benchmark.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    summary={}
    for mode in (3,4):
        off=np.array([r['program_time_s'] for r in rows if r['problem']==mode and not r['cache']])
        on=np.array([r['program_time_s'] for r in rows if r['problem']==mode and r['cache']])
        summary[mode]=dict(original_mean_s=float(off.mean()),cached_mean_s=float(on.mean()),
                           reduction_pct=float(100*(1-on.mean()/off.mean())),action_equivalence=True,paired_runs=len(off))
    (HERE/'results/cache_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    manifest=dict(started_unix=started,finished_unix=time.time(),python=platform.python_version(),
                  design='serial AB/BA, 20 distinct scenes per mode, 3 repeats; no other experiment launched concurrently',
                  repeated_runs_are_not_independent_scenes=True,
                  files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                         [HERE/'geometry_acceleration.py',HERE/'benchmark_cache.py',HERE/'compare.py',HERE/'improvements.py']})
    (HERE/'results/manifest_cache.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
