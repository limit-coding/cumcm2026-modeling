"""Create the next frozen experiment scaffold, without modifying prior evidence."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/朝向联合记忆实验'

def main():
    if (HERE/'results/frozen.json').exists():
        raise RuntimeError('Scaffold is already frozen; use the existing replay/analysis entry points')
    text=(ROOT/'output/朝向分区外包实验/experiment.py').read_text(encoding='utf-8')
    text=text.replace('bootstrap_orientation','bootstrap_joint').replace('orientation_policy import Orientation4,VARIANTS,BASELINE','joint_policy import Joint4,VARIANTS,BASELINE').replace('old.Research4=Orientation4','old.Research4=Joint4')
    begin=text.index('    paths=list(');end=text.index("    return {p:",begin)
    text=text[:begin]+'''    paths=list(json.loads((PROJECT/'output/朝向分区外包实验/results/frozen.json').read_text(encoding='utf-8')))
    paths += [(HERE/p).relative_to(PROJECT).as_posix() for p in ('bootstrap_joint.py','joint_geometry.py','joint_policy.py','PROOF.md','SOURCES.md','experiment.py','PLAN.md')]
    paths += ['verify_joint_geometry.py','output/朝向分区外包实验/results/worst_replay.json']
'''+text[end:]
    text=text.replace("return sorted(set(tuple(j[2:7]) for j in design['jobs']))", "cases=set(tuple(j[2:7]) for j in design['jobs'])\n    last=json.loads((PROJECT/'output/朝向分区外包实验/results/worst_replay.json').read_text(encoding='utf-8'))['cases'][0]\n    cases.add(tuple(last[k] for k in ('n','seed','layout','error','profile')))\n    return sorted(cases)")
    text=text.replace("[BASELINE,json.loads", "[BASELINE,'fresh',json.loads").replace('200000000','210000000')
    (HERE/'experiment.py').write_text(text,encoding='utf-8')
    analysis=(ROOT/'analyze_orientation.py').read_text(encoding='utf-8')
    analysis=analysis.replace('朝向分区外包实验','朝向联合记忆实验').replace('orientation_experiment','joint_experiment').replace('orientation_stats','joint_stats').replace('200009121','210009121')
    analysis=analysis.replace("if v!=BASE and metrics[v]['valid']", "if v not in (BASE,'fresh') and metrics[v]['valid']")
    analysis=analysis.replace("cpu_mean_at_most_2s=np.mean(cpu)<=2.","not_worse_than_fresh=b.mean()<=paired(rows,'fresh')[2].mean(),cpu_mean_at_most_2s=np.mean(cpu)<=2.")
    analysis=analysis.replace("confirmed_contractions=sum", "gain_vs_fresh_pct=float(100*(1-b.mean()/paired(rows,'fresh')[2].mean())),confirmed_contractions=sum")
    analysis=analysis.replace("((BASE,'Current exact'),(v,v))", "((BASE,'Current exact'),('fresh','Previous fresh'),(v,v))")
    analysis=analysis.replace('朝向分区外包：连续约束与实际跑分','朝向联合记忆：连续约束与实际跑分')
    analysis=analysis.replace('600个连续朝向案例及边界回退检查','720次连续朝向状态更新及边界回退检查')
    analysis=analysis.replace('另有7次基线回放','另有14次基线身份回放及单列的反例/CLI运行')
    analysis=analysis.replace("for key in (BASE,v):", "for key in (BASE,'fresh',v):")
    (ROOT/'analyze_joint.py').write_text(analysis,encoding='utf-8')
    cli=(ROOT/'run_orientation_model.py').read_text(encoding='utf-8').replace('朝向分区外包实验','朝向联合记忆实验').replace('Orientation experiment recommendation:', 'Joint experiment recommendation:')
    (ROOT/'run_joint_model.py').write_text(cli,encoding='utf-8')
    diag=(ROOT/'diagnose_orientation.py').read_text(encoding='utf-8').replace('analyze_orientation','analyze_joint')
    (ROOT/'diagnose_joint.py').write_text(diag,encoding='utf-8')
    (HERE/'support').mkdir(exist_ok=True)
    (HERE/'support/assumption_checks.py').write_bytes((ROOT/'output/朝向分区外包实验/support/assumption_checks.py').read_bytes())
    audit=(ROOT/'audit_orientation.py').read_text(encoding='utf-8').replace('analyze_orientation','analyze_joint').replace('orientation_stats','joint_stats')
    audit=audit.replace("plt.subplots(1,2,figsize=(12,6)","plt.subplots(1,3,figsize=(18,6)").replace("zip((BASE,v),axes)", "zip((BASE,'fresh',v),axes)").replace('additional_runs=2','additional_runs=3').replace('Worst orientation-projection regression','Worst joint-orientation regression')
    (ROOT/'audit_joint.py').write_text(audit,encoding='utf-8')

if __name__=='__main__':main()
