import bootstrap_active
from bootstrap_active import HERE
import argparse,json
from experiment import execute
from released_active import recommendation

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--mode',type=int,choices=[3,4],default=4)
    ap.add_argument('--seed',type=int,default=42);ap.add_argument('--count',type=int,choices=range(10,17),default=13)
    ap.add_argument('--candidate',action='store_true',help='Explicitly replay the rejected/experimental candidate, not the recommendation')
    ap.add_argument('--layout',choices=['uniform','boundary','clustered','minimum_radius'],default='uniform')
    ap.add_argument('--error',choices=['zero','constant_positive','constant_negative','hashed','smooth'],default='hashed')
    ap.add_argument('--profile',type=int,choices=range(8),default=1);args=ap.parse_args()
    variant=json.loads((HERE/f'results/q{args.mode}_selected.json').read_text())['selected'] if args.candidate else recommendation(args.mode)
    r=execute((args.mode,'manual',args.count,args.seed,args.layout,args.error,args.profile,variant,True))
    print(json.dumps({k:r[k] for k in ['variant','seed','n','valid','virtual_time_s','cleared_count']},indent=2))
    print('Experimental candidate' if args.candidate else 'Recommended policy')
    return 0 if r['valid'] else 1

if __name__=='__main__':raise SystemExit(main())
