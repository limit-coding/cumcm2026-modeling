"""Assess official observations by count; never infer dominance from raw means alone."""
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from official_batch.eight_report import aggregate,atomic_text


def compare(a,b):
    """Welch interval for the difference of equally weighted count means."""
    from scipy.stats import t
    ga,gb=defaultdict(list),defaultdict(list)
    for rows,target in [(a,ga),(b,gb)]:
        for r in rows:
            if r.get('passed'):
                target[r['official_total']].append(r['average_time_s'])
    counts=sorted(n for n in ga.keys()&gb.keys() if min(len(ga[n]),len(gb[n]))>=2)
    if not counts:return dict(counts=[],eligible=False,reason='没有双方至少2局的共同数量组')
    k=len(counts)
    am=statistics.mean(statistics.mean(ga[n]) for n in counts)
    bm=statistics.mean(statistics.mean(gb[n]) for n in counts)
    terms=[(statistics.variance(g[n])/len(g[n])/k**2,len(g[n])-1) for g in (ga,gb) for n in counts]
    variance=sum(v for v,df in terms)
    denominator=sum(v*v/df for v,df in terms)
    df=variance**2/denominator if denominator else 1e9
    margin=float(t.ppf(.975,df))*variance**.5
    minimum=min(min(len(ga[n]),len(gb[n])) for n in counts)
    eligible=bool(len(a)>=50 and len(b)>=50 and len(counts)>=5 and minimum>=5)
    return dict(counts=counts,mean_a=am,mean_b=bm,slowdown_pct=100*(am/bm-1),difference=am-bm,
                ci95=[am-bm-margin,am-bm+margin],minimum_per_count=minimum,
                groups_a_slower=sum(statistics.mean(ga[n])>statistics.mean(gb[n]) for n in counts),eligible=eligible,
                reason='达到样本门槛，仍需核对方向组成与尾部表现' if eligible else '未达到每策略50局、至少5个共同数量组且每组双方各5局')


def main():
    folder=ROOT/'output/官方八策略持续测试'
    db=sqlite3.connect(f'file:{(folder/"observations.sqlite3").as_posix()}?mode=ro',uri=True)
    allrows=[json.loads(r[0]) for r in db.execute('SELECT data FROM runs ORDER BY id')]
    rows=[r for r in allrows if r['status'] not in ('running','starting')]
    candidates=json.loads((ROOT/'Policy候选对比_20260912/候选清单.json').read_text(encoding='utf-8'))
    candidates+=json.loads((ROOT/'official_batch/extra_candidates.json').read_text(encoding='utf-8'))
    groups,overall=aggregate(rows,candidates)
    pairs=[]
    for question,reference in [(3,'q3_41'),(4,'q4_combo_plus')]:
        for c in candidates:
            if c['question']!=question or c['key']==reference:continue
            pair=compare([r for r in rows if r['key']==c['key']],[r for r in rows if r['key']==reference])
            pairs.append(dict(candidate=c['key'],reference=reference,**pair))
    timestamp=datetime.now().astimezone().isoformat(timespec='seconds')
    out=dict(updated=timestamp,completed=len(rows),passed=sum(r['passed'] for r in rows),running=len(allrows)-len(rows),
             overall=overall,comparisons=pairs,retired=[],
             decision='暂无足够官方样本确认稳定特别差；保留旧8种，加入bounded和exact补样本，随后10种轮换。')
    path=folder/'本次更新评估.json'
    atomic_text(path,json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False))
    lines=['# 新策略加入与当前官方成绩', '',f"截至 {timestamp}：完成 {len(rows)} 局，全清核验通过 {out['passed']} 局。",'',
           out['decision'],'','均值是已通过局的平均秒/个；各策略抽到的目标数量和地图不同，不能只用该均值排名。','',
           '| 问题 | 策略 | 完成 | 全清 | 平均秒/个 |','|---|---|---:|---:|---:|']
    for r in overall:
        mean='—' if r['mean'] is None else f"{r['mean']:.2f}"
        lines.append(f"| {r['question']} | {r['label']} | {r['attempts']} | {r['passed']} | {mean} |")
    lines+=['','## 分数量比较','',
            '第三问以41号、第四问以Combo+作参照。仅纳入双方各至少2局的数量组，组均值等权；不是同地图配对。',
            '95%区间是独立样本Welch近似描述区间，未校正多重比较或第四问方向组成，不据此单独淘汰。','',
            '| 策略 | 参照 | 数量组 | 慢百分比 | 慢秒/个的95%区间 | 最少每组样本 |','|---|---|---|---:|---|---:|']
    for p in pairs:
        if not p['counts']:continue
        lines.append(f"| {p['candidate']} | {p['reference']} | {','.join(map(str,p['counts']))} | {p['slowdown_pct']:.2f}% | {p['ci95'][0]:.2f} 至 {p['ci95'][1]:.2f} | {p['minimum_per_count']} |")
    lines+=['','后续考虑降频/替换前，至少要求每策略50局、5个共同数量组且每组双方各5局，再检查全清率、方向组成、尾部与退化幅度。',
            '本次结论为带时间戳的快照；持续更新的全部成绩见同目录汇总.md、CSV和Excel。']
    atomic_text(folder/'本次更新评估.md','\n'.join(lines)+'\n')
    print(json.dumps(out,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
