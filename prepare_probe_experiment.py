"""One-time scaffold; refuse to rewrite any frozen experiment."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/分支预测探针实验'

def main():
    if (HERE/'results/frozen.json').exists():raise RuntimeError('Already frozen')
    t=(ROOT/'output/朝向联合记忆实验/experiment.py').read_text(encoding='utf-8')
    t=t.replace('bootstrap_joint','bootstrap_probe').replace('joint_policy import Joint4','probe_policy import Probe4').replace('old.Research4=Joint4','old.Research4=Probe4')
    a=t.index('    paths=list(');b=t.index('    return {p:',a)
    t=t[:a]+'''    paths=list(json.loads((PROJECT/'output/朝向联合记忆实验/results/frozen.json').read_text(encoding='utf-8')))
    paths += [(HERE/p).relative_to(PROJECT).as_posix() for p in ('bootstrap_probe.py','probe_prediction.py','probe_policy.py','PROOF.md','SOURCES.md','experiment.py','PLAN.md')]
    paths += ['verify_probe_kernel.py','output/朝向联合记忆实验/results/worst_replay.json','output/主动搜索组合实验/policies.py']
'''+t[b:]
    t=t.replace("    return sorted(cases)","    last=json.loads((PROJECT/'output/朝向联合记忆实验/results/worst_replay.json').read_text(encoding='utf-8'))['cases'][0]\n    cases.add(tuple(last[k] for k in ('n','seed','layout','error','profile')))\n    assert len(cases)==7\n    return sorted(cases)")
    t=t.replace("'fresh'","'joint'").replace('210000000','220000000')
    (HERE/'experiment.py').write_text(t,encoding='utf-8')
    t=(ROOT/'analyze_joint.py').read_text(encoding='utf-8').replace('朝向联合记忆实验','分支预测探针实验').replace('joint_experiment','probe_experiment').replace('210009121','220009121')
    t=t.replace('joint_stats','probe_stats').replace("'fresh'","'joint'").replace('fresh','joint_control').replace('Previous joint_control','Previous joint').replace('confirmed_contractions','confirmed_fraction_changes')
    t=t.replace("['contractions']","['fraction_changed']").replace("['projection_calls']","['choices']")
    t=t.replace('["contractions"]','["fraction_changed"]').replace('["projection_calls"]','["choices"]')
    t=t.replace('朝向联合记忆：连续约束与实际跑分','分支预测探针：假设反馈与全程代价').replace('有效位置区域收缩','探针比例变化').replace('有效收缩','比例变化').replace('投影调用','选点调用')
    t=t.replace('720次连续朝向状态更新及边界回退检查','连续真值的探针对证书与预测分支核验证')
    t=t.replace('本轮更新源位置外包集合，不以离散朝向代替连续约束。','本轮用离散假设给合法探针排序，样本不参与真实区域裁剪。')
    (ROOT/'analyze_probe.py').write_text(t,encoding='utf-8')
    t=(ROOT/'verify_joint_identity.py').read_text(encoding='utf-8').replace('analyze_joint','analyze_probe').replace('from orientation_policy import Orientation4','from joint_policy import Joint4').replace('Orientation4','Joint4').replace("'fresh'","'joint'").replace("'eager_128'","'joint2_256'")
    (ROOT/'verify_probe_identity.py').write_text(t,encoding='utf-8')
    t=(ROOT/'diagnose_joint.py').read_text(encoding='utf-8').replace('analyze_joint','analyze_probe')
    (ROOT/'diagnose_probe.py').write_text(t,encoding='utf-8')
    t=(ROOT/'audit_joint.py').read_text(encoding='utf-8').replace('analyze_joint','analyze_probe').replace("'fresh'","'joint'").replace('joint_stats','probe_stats').replace('Worst joint-orientation regression','Worst branch-probe regression')
    (ROOT/'audit_probe.py').write_text(t,encoding='utf-8')
    (HERE/'support').mkdir(exist_ok=True)
    (HERE/'support/assumption_checks.py').write_bytes((ROOT/'output/朝向联合记忆实验/support/assumption_checks.py').read_bytes())
    print('Scaffold created')

if __name__=='__main__':main()
