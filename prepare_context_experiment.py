"""Create new local context experiment, never overwrite frozen evidence."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/全程续行探针实验'

def main():
    if (HERE/'results/frozen.json').exists():raise RuntimeError('Already frozen')
    t=(ROOT/'output/分支预测探针实验/experiment.py').read_text(encoding='utf-8')
    t=t.replace('bootstrap_probe','bootstrap_context').replace('probe_policy import Probe4','context_policy import Context4').replace('old.Research4=Probe4','old.Research4=Context4')
    a=t.index('    paths=list(');b=t.index('    return {p:',a)
    t=t[:a]+'''    paths=list(json.loads((PROJECT/'output/分支预测探针实验/results/frozen.json').read_text(encoding='utf-8')))
    paths += [(HERE/p).relative_to(PROJECT).as_posix() for p in ('bootstrap_context.py','context_geometry.py','context_policy.py','PROOF.md','SOURCES.md','experiment.py','PLAN.md')]
    paths += ['verify_context_kernel.py','output/分支预测探针实验/results/worst_replay.json']
'''+t[b:]
    t=t.replace("    assert len(cases)==7", "    last=json.loads((PROJECT/'output/分支预测探针实验/results/worst_replay.json').read_text(encoding='utf-8'))['cases'][0]\n    cases.add(tuple(last[k] for k in ('n','seed','layout','error','profile')))\n    assert len(cases)==8")
    t=t.replace("'joint'","'prior'").replace('220000000','230000000')
    (HERE/'experiment.py').write_text(t,encoding='utf-8')
    t=(ROOT/'analyze_probe.py').read_text(encoding='utf-8').replace('分支预测探针实验','全程续行探针实验').replace('probe_experiment','context_experiment').replace('220009121','230009121')
    t=t.replace("'joint'","'prior'").replace('joint_control','prior_control').replace('Previous joint','Previous probe')
    t=t.replace('分支预测探针：假设反馈与全程代价','全程续行探针：剩余路线与扫描承诺').replace('连续真值的探针对证书与预测分支核验证','批量续行与独立路径计算、承诺任务保持核验')
    (ROOT/'analyze_context.py').write_text(t,encoding='utf-8')
    t=(ROOT/'verify_probe_identity.py').read_text(encoding='utf-8').replace('analyze_probe','analyze_context').replace('from joint_policy import Joint4','from probe_policy import Probe4').replace('Joint4','Probe4').replace("'joint'","'prior'").replace("'joint2_256'","'joint_travel'")
    (ROOT/'verify_context_identity.py').write_text(t,encoding='utf-8')
    for src,dst in (('diagnose_probe.py','diagnose_context.py'),('audit_probe.py','audit_context.py')):
        t=(ROOT/src).read_text(encoding='utf-8').replace('analyze_probe','analyze_context').replace("'joint'","'prior'").replace('Worst branch-probe regression','Worst residual-route regression')
        (ROOT/dst).write_text(t,encoding='utf-8')
    t=(ROOT/'run_probe_model.py').read_text(encoding='utf-8').replace('分支预测探针实验','全程续行探针实验').replace('Probe experiment recommendation:','Context experiment recommendation:')
    (ROOT/'run_context_model.py').write_text(t,encoding='utf-8')
    (HERE/'support').mkdir(exist_ok=True)
    (HERE/'support/assumption_checks.py').write_bytes((ROOT/'output/分支预测探针实验/support/assumption_checks.py').read_bytes())
    print('Context scaffold created')

if __name__=='__main__':main()
