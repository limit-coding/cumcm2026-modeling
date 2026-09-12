"""Supplementary profiling of a historical counterexample; not benchmark timing."""
from pathlib import Path
import cProfile,json,pstats,sys
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/续策计算复用实验'
sys.path.insert(0,str(HERE))
import experiment as ex

def main():
    target=HERE/'results/profile.json'
    if target.exists():raise FileExistsError('Preserve profiling evidence')
    runs=[]
    for variant in ('original','both'):
        profiler=cProfile.Profile()
        row=profiler.runcall(ex.execute,(3,'profile',13,170203084,'uniform','smooth',0,variant,True,0))
        assert row['valid']
        records=[]
        for (file,line,function),(primitive,total,own,cumulative,callers) in pstats.Stats(profiler).stats.items():
            path=Path(file)
            label=path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.name
            records.append(dict(file=label,line=line,function=function,primitive_calls=primitive,total_calls=total,
                                own_seconds=own,cumulative_seconds=cumulative))
        records.sort(key=lambda r:r['own_seconds'],reverse=True)
        runs.append(dict(variant=variant,summary=row,top_60_by_own_time=records[:60],
                         continuation=[r for r in records if r['function'] in ('continuation','circle','rollout','predict','prediction')]))
        print('Profile complete',variant,flush=True)
    assert runs[0]['summary']['action_trace_sha256']==runs[1]['summary']['action_trace_sha256']
    target.write_text(json.dumps(dict(additional_runs=2,note='Instrumented profile; not used for runtime adoption gates',runs=runs),indent=2),encoding='utf-8')

if __name__=='__main__':main()
