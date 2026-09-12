"""Rebuild live tables from durable official observations, excluding no failures."""
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import statistics


def atomic_text(path, text, encoding='utf-8'):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(text, encoding=encoding)
    try:
        tmp.replace(path)
    except PermissionError:
        # Excel may hold the CSV open. Durable database/JSON remain current.
        tmp.replace(path.with_name(path.stem + '_最新' + path.suffix))


def csv_table(path, header, data):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(header)
    writer.writerows(data)
    atomic_text(path, stream.getvalue(), 'utf-8-sig')


def aggregate(rows, candidates):
    groups = defaultdict(list)
    by_key = defaultdict(list)
    for row in rows:
        by_key[row['key']].append(row)
        if row.get('official_total') is not None:
            groups[(row['key'], row['official_total'])].append(row)
    grouped = []
    for candidate in candidates:
        key = candidate['key']
        for k, count in sorted(groups):
            if k != key:
                continue
            items = groups[(k, count)]
            good = [r for r in items if r.get('passed')]
            values = [r['average_time_s'] for r in good]
            grouped.append(dict(key=key, question=candidate['question'], label=candidate['label'], count=count,
                attempts=len(items), passed=len(good), failed=len(items)-len(good),
                mean=statistics.mean(values) if values else None,
                median=statistics.median(values) if values else None,
                stdev=statistics.stdev(values) if len(values)>1 else None,
                minimum=min(values) if values else None, maximum=max(values) if values else None,
                times=values, total_times=[r['virtual_time_s'] for r in good]))
    # Equal weighting across count strata shared by all four candidates.
    # This is descriptive stratification of independent maps, not paired testing.
    common = {}
    for q in (3, 4):
        sets = [{g['count'] for g in grouped if g['key']==c['key'] and g['passed']>0}
                for c in candidates if c['question']==q]
        common[q] = sorted(set.intersection(*sets)) if sets else []
    overall = []
    for c in candidates:
        items = by_key[c['key']]
        good = [r for r in items if r.get('passed')]
        values = [r['average_time_s'] for r in good]
        matched = [g for g in grouped if g['key']==c['key'] and g['count'] in common[c['question']] and g['passed']]
        overall.append(dict(key=c['key'], question=c['question'], label=c['label'], attempts=len(items),
            passed=len(good), failed=len(items)-len(good), pass_rate=len(good)/len(items) if items else None,
            mean=statistics.mean(values) if values else None,
            median=statistics.median(values) if values else None,
            p90=sorted(values)[max(0, __import__('math').ceil(.9*len(values))-1)] if values else None,
            matched_mean=statistics.mean([g['mean'] for g in matched]) if matched else None,
            common_counts=common[c['question']],
            min_group_runs=min([g['passed'] for g in matched]) if matched else 0))
    return grouped, overall


def export(folder, rows, candidates, status):
    grouped, overall = aggregate(rows, candidates)
    data = dict(status=status, runs=rows, grouped=grouped, overall=overall,
                source='official_windows_practice',
                timing='完整虚拟时间含全部动作和退出。平均秒/个=总虚拟秒/官方目标数，仅全清核验通过局进入耗时统计。',
                design='官方独立随机地图，轮换策略顺序；不能控制同图。按数量分层仍未控制地图布局和定向比例。')
    atomic_text(folder/'results.json', json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))
    group_header = ['问题','策略名称','干扰源数量','测试局数','全清通过','失败局数','平均秒每个','中位秒每个','标准差',
                    '最小秒每个','最大秒每个','各局平均秒每个','各局总虚拟秒']
    group_rows = [[g['question'], g['label'], g['count'], g['attempts'], g['passed'], g['failed'], g['mean'],
                   g['median'], g['stdev'], g['minimum'], g['maximum'],
                   ' / '.join(f'{v:.2f}' for v in g['times']), ' / '.join(f'{v:.2f}' for v in g['total_times'])] for g in grouped]
    csv_table(folder/'按数量汇总.csv', group_header, group_rows)
    detail_header = ['序号','问题','策略名称','版本','干扰源数量','全向数量','定向数量','清除数量','总虚拟秒','平均秒每个',
                     '程序实际秒','全清核验','状态','案例编号','开始时间','结束时间','失败原因','证据目录']
    detail_rows = [[r['index'],r['question'],r['label'],r['version'],r.get('official_total'),r.get('omnidirectional'),r.get('directional'),
                   r.get('cleared_count'),r.get('virtual_time_s'),r.get('average_time_s'),r.get('wall_time_s'),
                   '通过' if r.get('passed') else '未通过',r['status'],r.get('case_code'),r['started'],r.get('finished'),r.get('error'),r.get('directory')] for r in rows]
    csv_table(folder/'逐局明细.csv', detail_header, detail_rows)
    overall_header = ['问题','策略名称','局数','全清','失败','全清率','平均秒每个','中位秒每个','P90秒每个','共同数量组均值','共同数量组','最少组样本数']
    overall_rows = [[g['question'],g['label'],g['attempts'],g['passed'],g['failed'],g['pass_rate'],g['mean'],g['median'],g['p90'],
                    g['matched_mean'],' / '.join(map(str,g['common_counts'])),g['min_group_runs']] for g in overall]
    csv_table(folder/'策略总览.csv', overall_header, overall_rows)
    def fmt(v):
        return '—' if v is None else f'{v:.2f}'
    lines = [f'# {len(candidates)}策略官方持续测试', '',f"更新时间：{status['updated']}；状态：{status['state']}；已记录 {len(rows)} 局。",'',
             data['timing'], '', data['design'], '',
             '先比较全清率，再看共同数量组均值、P90和样本覆盖；样本不足时不确定最终冠军。失败与中断保留在明细中，不记作0秒。', '',
             '| 问题 | 策略 | 局数 | 全清 | 失败 | 均值秒/个 | P90 | 共同数量组均值 |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for g in overall:
        lines.append(f"| {g['question']} | {g['label']} | {g['attempts']} | {g['passed']} | {g['failed']} | {fmt(g['mean'])} | {fmt(g['p90'])} | {fmt(g['matched_mean'])} |")
    lines += ['', '## 按干扰源数量查看各局耗时', '', '| 问题 | 策略 | 数量 | 全清/测试 | 各局平均秒/个 | 平均 |', '|---|---|---:|---:|---|---:|']
    for g in grouped:
        # CSV/JSON retain every observation; keep the live Markdown bounded.
        shown = ' / '.join(f'{v:.2f}' for v in g['times'][-30:])
        if len(g['times'])>30:
            shown = '最近30局：' + shown
        lines.append(f"| {g['question']} | {g['label']} | {g['count']} | {g['passed']}/{g['attempts']} | {shown or '—'} | {fmt(g['mean'])} |")
    lines += ['', '完整时间序列在按数量汇总.csv；每一局的案例编号、方向组成、错误和证据位置在逐局明细.csv。']
    atomic_text(folder/'汇总.md','\n'.join(lines)+'\n')
    atomic_text(folder/'workbook_data.json', json.dumps(dict(status=status, candidate_count=len(candidates), group_header=group_header, group_rows=group_rows,
                detail_header=detail_header, detail_rows=detail_rows, overall_header=overall_header, overall_rows=overall_rows), ensure_ascii=False, allow_nan=False))
    return data
