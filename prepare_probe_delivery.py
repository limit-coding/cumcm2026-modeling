"""Prepare local analysis/replay helpers, without touching frozen strategy sources."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/分支预测探针实验'

def main():
    if (HERE/'delivery_manifest.json').exists():raise RuntimeError('Delivery already archived')
    t=(ROOT/'run_joint_model.py').read_text(encoding='utf-8').replace('朝向联合记忆实验','分支预测探针实验').replace('Joint experiment recommendation:','Probe experiment recommendation:')
    (ROOT/'run_probe_model.py').write_text(t,encoding='utf-8')
    t=(ROOT/'verify_joint_delivery.py').read_text(encoding='utf-8').replace('朝向联合记忆实验','分支预测探针实验').replace('run_joint_model.py','run_probe_model.py')
    (ROOT/'verify_probe_delivery.py').write_text(t,encoding='utf-8')
    t=(ROOT/'archive_joint.py').read_text(encoding='utf-8').replace('朝向联合记忆实验','分支预测探针实验')
    a=t.index('HELPERS=');b=t.index('\n\ndef main',a)
    t=t[:a]+'''HELPERS=('analyze_probe.py','audit_probe.py','verify_probe_kernel.py','verify_probe_identity.py',
         'run_probe_model.py','diagnose_probe.py','review_probe_mechanism.py','archive_probe.py',
         'finalize_probe_docs.py','prepare_probe_experiment.py','prepare_probe_delivery.py','verify_probe_delivery.py','analyze_q4_transfer.py')
'''+t[b:]
    (ROOT/'archive_probe.py').write_text(t,encoding='utf-8')
    print('Local replay/archive helpers prepared')

if __name__=='__main__':main()
