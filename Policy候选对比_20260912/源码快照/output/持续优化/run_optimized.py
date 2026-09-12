"""Offline execution of the locked controller with bounded geometry caching.

Reuses the supplied in-process evaluation engine. No server or official session.
For integration with existing controllers: with cached_geometry(): ctl.run().
"""
import bootstrap
from bootstrap import HERE
import argparse,json,time
from compare import execute,valid,LAYOUTS,ERRORS
from geometry_acceleration import cached_geometry


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--problem',type=int,choices=[3,4],required=True)
    parser.add_argument('--seed',type=int,default=64000)
    parser.add_argument('--layout',choices=LAYOUTS,default='uniform')
    parser.add_argument('--error',choices=ERRORS,default='hashed')
    parser.add_argument('--no-cache',action='store_true')
    args=parser.parse_args()
    label='offline_'+time.strftime('%Y%m%d_%H%M%S')+'_'+str(time.time_ns()%1_000_000_000)
    job=(args.problem,args.seed,args.layout,args.error,'baseline',None,label)
    if args.no_cache:result=execute(job);cache_info=None
    else:
        with cached_geometry() as info:
            result=execute(job);cache_info=info()._asdict()
    result.update(geometry_cache=not args.no_cache,cache_info=cache_info,validation_passed=bool(valid(result)))
    destination=HERE/'results'/label/f'q{args.problem}_{args.seed}_baseline'/'summary.json'
    destination.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print('Saved:',destination)
    if not valid(result):raise SystemExit(1)

if __name__=='__main__':main()
