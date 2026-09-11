import bootstrap_batch
from bootstrap_batch import HERE, PROJECT
import hashlib, json, platform
from collections import Counter
import numpy, scipy, shapely, matplotlib
from run_comparison import valid, NEW


def main():
    out=HERE/'results'
    main_rows=json.loads((out/'main.json').read_text(encoding='utf-8'))
    confirm=json.loads((out/'confirm.json').read_text(encoding='utf-8'))
    smoke=json.loads((out/'smoke.json').read_text(encoding='utf-8'))
    initial=json.loads((out/'before_state_fix/main.json').read_text(encoding='utf-8'))
    fix=json.loads((out/'state_fix_regression.json').read_text(encoding='utf-8'))
    assert (len(main_rows),len(confirm),len(smoke))==(5040,1120,42)
    assert all(valid(r) for r in main_rows+confirm+smoke)
    assert sum(not valid(r) for r in initial)==10
    assert fix['corrected_valid']==140 and fix['unchanged_successful_action_traces']==130
    for rows, number in ((main_rows,36),(confirm,8)):
        assert len({(r['variant'],r['seed']) for r in rows})==len(rows)
        assert len({r['variant'] for r in rows})==number
        counts=Counter((r['variant'],r['n']) for r in rows)
        assert set(counts.values())=={20}
        by_seed={}
        for r in rows:
            by_seed.setdefault(r['seed'],set()).add(r['scenario_sha256'])
            assert r['n']==r['total_targets']==r['cleared_count']
            assert r['failed_clears']==0
            if r['variant'] in NEW and 'all20' not in r['variant']:
                assert r['ready_remeasures']==0
        assert all(len(s)==1 for s in by_seed.values())
    assert not ({r['seed'] for r in main_rows}&{r['seed'] for r in confirm})
    assert json.loads((out/'geometry_checks.json').read_text())['passed']
    files=list(HERE.glob('*.py'))+list(HERE.glob('*.md'))+list((HERE/'figures').glob('*.png'))
    files += [out/name for name in ('main.json','confirm.json','smoke.json','state_fix_regression.json',
               'main_design.json','confirm_design.json','analysis.json','geometry_checks.json')]
    for directory in ('融合优化实验','交替点组实验','扫描点密度实验','双Policy动态点数实验','持续优化',
                      'B题第一问/code','B题第三问/code','B题第三问/simulator/jammer_sim','B题第四问/code'):
        files+=list((PROJECT/'output'/directory).glob('*.py'))
    files+=[PROJECT/'output/B题第三问/results/selected_config.json']
    result=dict(passed=True,formal_valid_rows=6160,executed_runs_including_smoke_and_repair=6342,
                initial_state_failures_preserved=10,paired_scenario_hashes_equal=True,
                twenty_scenes_per_count_per_strategy=True,ready_remeasurement_default_new_policies=0,
                python=platform.python_version(),dependencies={m.__name__:m.__version__ for m in (numpy,scipy,shapely,matplotlib)},
                source='local synthetic benchmark; no official score',
                files={str(p.relative_to(PROJECT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (out/'delivery_verification.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Delivery verified: 6160 valid final rows; 6342 total executions, 10 initial failures retained.')


if __name__=='__main__':main()
