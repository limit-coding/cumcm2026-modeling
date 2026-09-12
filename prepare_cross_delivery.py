"""Archive helpers, source hashes and local-only delivery checks."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent;HERE=ROOT/'output/跨频道探针实验'

def main():
    if (HERE/'delivery_manifest.json').exists():raise RuntimeError('Already archived')
    t=(ROOT/'verify_context_delivery.py').read_text(encoding='utf-8').replace('全程续行探针实验','跨频道探针实验').replace('run_context_model.py','run_cross_model.py')
    (ROOT/'verify_cross_delivery.py').write_text(t,encoding='utf-8')
    t=(ROOT/'archive_context.py').read_text(encoding='utf-8').replace('全程续行探针实验','跨频道探针实验')
    a=t.index('HELPERS=');b=t.index('\n\ndef main',a)
    t=t[:a]+'''HELPERS=('analyze_cross.py','audit_cross.py','verify_cross_kernel.py','verify_cross_identity.py',
         'run_cross_model.py','diagnose_cross.py','review_cross_mechanism.py','archive_cross.py',
         'finalize_cross_docs.py','prepare_cross_experiment.py','prepare_cross_delivery.py','verify_cross_delivery.py',
         'analyze_q4_transfer.py')
'''+t[b:]
    (ROOT/'archive_cross.py').write_text(t,encoding='utf-8');print('Cross-channel delivery helpers created')

if __name__=='__main__':main()
