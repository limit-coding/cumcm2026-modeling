"""Export a self-contained HTML and allowlisted data for GitHub comparison."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from server import DEFAULT_SOURCE, HERE, Snapshot, TZ


def export(source=DEFAULT_SOURCE, output=HERE / 'comparison.html'):
    current = Snapshot(source).get()
    if current['warning']:
        raise RuntimeError(current['warning'])
    # Deliberately exclude case IDs, team IDs, evidence paths and error traces.
    run_fields = ('index', 'question', 'name', 'version', 'count', 'omni', 'directional',
                  'cleared', 'total_seconds', 'mean', 'wall', 'program_seconds', 'passed', 'status', 'started', 'finished')
    overview_fields = ('question', 'name', 'attempts', 'passed', 'failed', 'pass_rate',
                       'mean', 'median', 'p90', 'matched_mean', 'common_counts', 'min_group_runs')
    data = {key: current[key] for key in ('source', 'source_updated', 'workbook_note', 'hourly', 'rate_sample', 'short_hourly', 'short_rate_sample')}
    data.update(runs=[{k: r.get(k) for k in run_fields} for r in current['runs']],
                overview=[{k: r.get(k) for k in overview_fields} for r in current['overview']],
                status={'state': 'snapshot', 'active_labels': current['status'].get('active_labels'),
                        'archived_failed_runs': current['status'].get('archived_failed_runs'),
                        'active_candidates': current['status'].get('active_candidates')},
                warning=None, checked_at=datetime.now(TZ).isoformat())
    template = (HERE/'index.html').read_text(encoding='utf-8')
    template = template.replace('<title>官方演练 · 实时策略榜</title>', '<title>官方演练 · 成绩对比快照</title>')
    template = template.replace('本机 Excel · 自动同步', '成绩快照 · 可离线对比')
    template = template.replace('<link rel="stylesheet" href="/style.css">',
                                '<style>'+(HERE/'style.css').read_text(encoding='utf-8')+'</style>')
    template = template.replace('<script src="/app.js" defer></script>', '')
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    safe_payload = payload.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    script = '<script>globalThis.DASHBOARD_SNAPSHOT='+safe_payload+';</script>\n<script>'
    script += (HERE/'app.js').read_text(encoding='utf-8')+'</script>'
    html = template.replace('</body>', script+'</body>')
    output = Path(output)
    output.write_text(html, encoding='utf-8')
    output.with_suffix('.json').write_text(payload+'\n', encoding='utf-8')
    print(f'Exported {len(data["runs"])} runs, {len(data["overview"])} policies to {output.name}')
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--output', type=Path, default=HERE/'comparison.html')
    args = parser.parse_args()
    export(args.source, args.output)
