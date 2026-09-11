"""Re-run the complete affected arm, retaining the original failed results."""
import bootstrap_batch
from bootstrap_batch import HERE
import json, hashlib
from concurrent.futures import ProcessPoolExecutor
from run_comparison import execute, valid


def main():
    out=HERE/'results'
    original=json.loads((out/'before_state_fix/main.json').read_text(encoding='utf-8'))
    affected=[r for r in original if r['variant']=='erase_chain_guard']
    jobs=[('main',r['n'],r['seed'],r['layout'],r['error_model'],r['variant'],True) for r in affected]
    with ProcessPoolExecutor(max_workers=6) as pool:
        corrected=list(pool.map(execute,jobs))
    assert len(corrected)==140 and all(valid(r) for r in corrected)
    fixed={(r['variant'],r['seed']):r for r in corrected}
    merged=[fixed.get((r['variant'],r['seed']),r) for r in original]
    assert len(merged)==5040 and all(valid(r) for r in merged)
    # No other implementation branch changed; compare successful action hashes.
    unchanged=sum(r['action_trace_sha256']==fixed[r['variant'],r['seed']]['action_trace_sha256']
                  for r in affected if valid(r))
    assert unchanged==sum(valid(r) for r in affected)
    (out/'main.json').write_text(json.dumps(merged,indent=2),encoding='utf-8')
    record=dict(original_valid=sum(valid(r) for r in original),original_runs=len(original),
                original_failure_seeds=[r['seed'] for r in affected if not valid(r)],
                rerun_count=140,corrected_valid=140,unchanged_successful_action_traces=unchanged,
                fix='Ignore channel-list snapshot entries eliminated by a preceding source-count-bound observation',
                corrected_batch_policy_sha256=hashlib.sha256((HERE/'batch_policy.py').read_bytes()).hexdigest())
    (out/'state_fix_regression.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record,indent=2))


if __name__=='__main__':main()
