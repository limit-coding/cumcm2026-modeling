import bootstrap_fusion
from bootstrap_fusion import HERE
import json
import compare
from evaluate_bound import execute,valid

def main():
    original=compare.generate;rows=[]
    try:
        for count in range(10,17):
            case=original(seed=100850+count,count=count,layout='clustered',error_model='hashed')
            compare.generate=lambda **kwargs:case
            for variant in ('bound_original','bound_all','guarded_all'):
                r=execute((case.seed,case.layout,case.error_model,variant,None,None))
                assert valid(r)
                assert count==16 or not r['count_bound_eliminated']
                rows.append(dict(count=count,variant=variant,passed=True,eliminated=r['count_bound_eliminated']))
    finally:compare.generate=original
    (HERE/'results/count_checks.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    print('Source-count checks passed:',len(rows))

if __name__=='__main__':main()
