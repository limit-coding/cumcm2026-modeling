"""Run the evidence-selected B3 version with the existing local evaluation engine."""
from pathlib import Path
import sys,argparse,json,time
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'output/融合优化实验'))

def main():
    import bootstrap_fusion
    from bootstrap_fusion import HERE
    from released_policy import recommendation
    from evaluate_bound import execute,valid
    from evaluate_fusion import VARIANTS
    from compare import LAYOUTS,ERRORS
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--variant',choices=['recommended']+VARIANTS+['bound_original','bound_all','guarded_all'],default='recommended')
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--layout',choices=LAYOUTS,default='uniform')
    ap.add_argument('--error',choices=ERRORS,default='hashed')
    args=ap.parse_args();rec=recommendation()
    variant=rec['default_variant'] if args.variant=='recommended' else args.variant
    if args.check:
        print('环境检查通过；推荐版本：'+rec['default_variant']+'。未发送动作。');return 0
    label='offline_'+str(time.time_ns())
    result=execute((args.seed,args.layout,args.error,variant,None,label))
    path=HERE/'results'/label/f'q3_{args.seed}_baseline'
    print(f"版本：{variant}；本地合成场景，不是官方成绩。")
    print(f"清除：{result['cleared_count']}/{result['total_targets']}；审计：{'通过' if valid(result) else '失败'}")
    print(f"平均虚拟耗时：{result['average_time_s']:.2f} 秒/源；程序耗时：{result['program_time_s']:.3f} 秒")
    print('结果与动作日志：'+str(path))
    return 0 if valid(result) else 1

if __name__=='__main__':raise SystemExit(main())
