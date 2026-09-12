"""Create new evidence scaffolding without touching earlier frozen experiments."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/跨频道探针实验'

def main():
    if (HERE/'results/frozen.json').exists():raise RuntimeError('Already frozen')
    t=(ROOT/'output/全程续行探针实验/experiment.py').read_text(encoding='utf-8')
    t=t.replace('bootstrap_context','bootstrap_cross').replace('context_policy import Context4','cross_policy import Cross4').replace('old.Research4=Context4','old.Research4=Cross4')
    a=t.index('    paths=list(');b=t.index('    return {p:',a)
    t=t[:a]+'''    paths=list(json.loads((PROJECT/'output/全程续行探针实验/results/frozen.json').read_text(encoding='utf-8')))
    paths += [(HERE/p).relative_to(PROJECT).as_posix() for p in ('bootstrap_cross.py','cross_prediction.py','cross_policy.py','PROOF.md','SOURCES.md','experiment.py','PLAN.md')]
    paths += ['verify_cross_kernel.py','output/全程续行探针实验/results/worst_replay.json']
'''+t[b:]
    t=t.replace('    assert len(cases)==8', "    last=json.loads((PROJECT/'output/全程续行探针实验/results/worst_replay.json').read_text(encoding='utf-8'))['cases'][0]\n    cases.add(tuple(last[k] for k in ('n','seed','layout','error','profile')))\n    assert len(cases)==9")
    t=t.replace('230000000','240000000');(HERE/'experiment.py').write_text(t,encoding='utf-8')
    for name in ('analyze','verify','diagnose','audit','run'):
        source={'verify':'verify_context_identity.py','run':'run_context_model.py'}.get(name,name+'_context.py')
        dest=source.replace('context','cross')
        t=(ROOT/source).read_text(encoding='utf-8').replace('全程续行探针实验','跨频道探针实验').replace('context_experiment','cross_experiment').replace('analyze_context','analyze_cross').replace('Context experiment','Cross-channel experiment').replace('230009121','240009121')
        t=t.replace('全程续行探针：剩余路线与扫描承诺','跨频道探针：同点观测机会与费用').replace('批量续行与独立路径计算、承诺任务保持核验','半径积分、全频道评分及探针对证书核验').replace('context_stats','cross_stats').replace('Worst residual-route regression','Worst cross-channel probe regression')
        (ROOT/dest).write_text(t,encoding='utf-8')
    (HERE/'support').mkdir(exist_ok=True)
    (HERE/'support/assumption_checks.py').write_bytes((ROOT/'output/全程续行探针实验/support/assumption_checks.py').read_bytes())
    print('Created cross-channel scaffolding')

if __name__=='__main__':main()
