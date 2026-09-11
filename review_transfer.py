"""Second evidence path: recompute reported means and saved public event costs."""
from pathlib import Path
from statistics import fmean
import json,hashlib,csv,sys
from analyze_transfer import HERE,OUT,load
from jammer_sim.analysis import summarize_events
ROOT=HERE.parents[1]

def main():
    stages={s:load(s)[0] for s in ['smoke','dev','regression','test','stress','cpu']}
    assert sum(map(len,stages.values()))==5008
    assert all(r['valid'] for rows in stages.values() for r in rows)
    chosen=json.loads((OUT/'selected.json').read_text(encoding='utf-8'))
    assert hashlib.sha256((OUT/'dev.jsonl').read_bytes()).hexdigest()==chosen['dev_sha256']
    assert hashlib.sha256((OUT/'regression.jsonl').read_bytes()).hexdigest()==chosen['regression_sha256']
    decision=json.loads((OUT/'decision.json').read_text(encoding='utf-8'))
    assert decision['adopt'] and all(decision['gates'].values())
    from released_transfer_model import recommendation
    assert recommendation()=='bounded'
    means={v:fmean(r['virtual_time_s']/r['n'] for r in stages['test'] if r['variant']==v) for v in ['h000','ref01','ref41','bounded']}
    gain=100*(1-means['bounded']/means['h000']);assert abs(gain-decision['gain_pct'])<1e-10
    with (OUT/'confirmation_by_count.csv').open(encoding='utf-8-sig',newline='') as f:
        for record in csv.DictReader(f):
            rr=[r for r in stages['test'] if r['variant']==record['variant'] and (record['n']=='macro' or r['n']==int(record['n']))]
            assert len(rr)==int(record['cases']) and abs(fmean(r['virtual_time_s']/r['n'] for r in rr)-float(record['mean_s']))<1e-10
    audits=[]
    for path in sorted(OUT.rglob('events.jsonl')):
        events=[json.loads(s) for s in path.read_text(encoding='utf-8').splitlines()]
        a=summarize_events(events)
        assert a['integrity_ok'] and a['clean_exit'] and not a['rejected_requests'],path
        summary=path.with_name('summary.json')
        if summary.exists():
            row=json.loads(summary.read_text(encoding='utf-8'))
            assert a['virtual_time_s']==row['virtual_time_s'] and a['cleared_count']==row['cleared_count']
        audits.append(dict(path=path.relative_to(HERE).as_posix(),accepted_actions=a['accepted_actions'],cleared_count=a['cleared_count'],valid=True))
    assert json.loads((OUT/'release_verification.json').read_text())['valid']
    assert json.loads((OUT/'worst_replay.json').read_text())['valid']
    assert json.loads((OUT/'archive_audit.json').read_text())['valid']
    assert json.loads((OUT/'newline_verification.json').read_text())['valid']
    result=dict(valid=True,predefined_runs=5008,means_s_per_source=means,gain_pct=gain,
        relative_to_01_pct=100*(1-means['bounded']/means['ref01']),relative_to_41_pct=100*(1-means['bounded']/means['ref41']),
        saved_trace_audits=audits,accepted_actions_audited=sum(r['accepted_actions'] for r in audits),
        note='Every stage row audited by its evaluator; independent public-event replay covers all retained full logs, not every confirmation scene.')
    (OUT/'review.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    roots=['analyze_transfer.py','audit_transfer_worst.py','verify_transfer.py','verify_transfer_release.py','verify_transfer_sampling.py','review_transfer.py','released_transfer_model.py','run_transfer_model.py','run_research_model.py','README.md','.gitattributes','archive_transfer_sources.py','verify_transfer_newlines.py']
    files=[p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='delivery_manifest.json']+[ROOT/p for p in roots]
    manifest={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (HERE/'delivery_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({k:result[k] for k in ['valid','predefined_runs','means_s_per_source','relative_to_01_pct','relative_to_41_pct','accepted_actions_audited']},indent=2))
if __name__=='__main__':main()
