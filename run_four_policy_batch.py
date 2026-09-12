"""Bounded official practice comparison of compact_near and three Q4 policies."""
import argparse
from dataclasses import asdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys
import time

import run_official_batch as batch

ROOT = Path(__file__).resolve().parent
POLICIES = [(3, 'compact_near'), (4, 'ring_baseline'), (4, 'selected_b4'), (4, 'q4_combo')]
Q4 = {'ring_baseline': 'baseline', 'selected_b4': 'benchmark', 'q4_combo': 'github'}


def frozen_files():
    names = ['b3_fusion_compact.py', 'run_b4_official.py', 'run_four_policy_batch.py',
             'output/B题第四问/code/controller4.py', 'output/B题第四问/code/geometry4.py',
             'output/B题第四问/results/selected_config.json', 'output/B题第三问/code/controller.py',
             'output/B题第三问/code/geometry3.py', 'output/B题第一问/code/geometry.py',
             'output/科研迁移稳定性实验/research_policy4.py', 'output/持续优化/improvements.py',
             'output/B题第三问/simulator/jammer_sim/client.py']
    return {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in names}


def worker(spec_path):
    spec = json.loads(spec_path.read_text(encoding='utf-8'))
    from run_b4_official import create_policy
    sys.path.insert(0, str(ROOT / 'output/B题第三问/simulator'))
    from jammer_sim.client import Robot, HttpTransport, JsonlWriter
    out = Path(spec['out'])
    out.mkdir(parents=True, exist_ok=False)
    events, decisions = JsonlWriter(out/'events.jsonl'), JsonlWriter(out/'decisions.jsonl')
    try:
        robot = Robot(HttpTransport('http://127.0.0.1:2026'), robot_id=spec['team'], log=events)
        controller, variant = create_policy(Q4[spec['policy']], lambda path, fields: robot.action(path, **fields), decisions)
        assert variant == spec['policy']
        batch.save(out/'run.json', dict(policy=variant, config=asdict(controller.config),
                   operator_declared_mode='practice', official_case_code=spec['case'],
                   source='official_windows_practice', started_unix=time.time(), python=sys.executable))
        result = controller.run()
        result.update(policy=variant, source='official_http_pending_verification', operator_declared_mode='practice')
        batch.save(out/'summary.json', result)
        return 0 if result.get('complete') else 1
    finally:
        events.close()
        decisions.close()


def report(folder, rows, status, error=None):
    batch.report(folder, rows, status, error)
    grouped = []
    lines = ['# 四套策略官方演练实测', '', f'状态：{status}；已核验 {len(rows)} 局。', '',
             '全部为官方独立随机案例，未控制目标数量、布局和定向比例；分组结果不能直接解释为同场景算法提升。', '',
             '单局平均 = 全部动作的虚拟总耗时 / 清除数量。下表均值为各局平均耗时的算术平均。', '',
             '| 问题 | 策略 | 局数 | 全清局数 | 平均秒/个 | 中位数 | 最小—最大 | 全部清除/官方目标 |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for problem, policy in POLICIES:
        items = [r for r in rows if r['policy'] == policy]
        if not items:
            continue
        averages = [r['average_time_s'] for r in items]
        entry = dict(problem=problem, policy=policy, runs=len(items), passed=sum(r['passed'] for r in items),
                     mean=statistics.mean(averages), median=statistics.median(averages),
                     min=min(averages), max=max(averages),
                     stdev=statistics.stdev(averages) if len(items)>1 else None,
                     cleared=sum(r['cleared_count'] for r in items), targets=sum(r['official_total'] for r in items),
                     pooled_seconds_per_target=sum(r['virtual_time_s'] for r in items)/sum(r['official_total'] for r in items))
        grouped.append(entry)
        lines.append(f"| {problem} | {policy} | {len(items)} | {entry['passed']} | {entry['mean']:.2f} | {entry['median']:.2f} | {entry['min']:.2f}—{entry['max']:.2f} | {entry['cleared']}/{entry['targets']} |")
    lines += ['', '## 按目标数量分组', '', '少量观测只用于描述本批结果；某一数量只有一局时不能估计该组波动。', '',
              '| 策略 | 官方目标数 | 局数 | 平均秒/个 | 最小—最大 |', '|---|---:|---:|---:|---:|']
    by_count = []
    for _, policy in POLICIES:
        for count in sorted({r['official_total'] for r in rows if r['policy']==policy}):
            items = [r for r in rows if r['policy']==policy and r['official_total']==count]
            values = [r['average_time_s'] for r in items]
            by_count.append(dict(policy=policy, count=count, runs=len(items), mean=statistics.mean(values), min=min(values), max=max(values)))
            lines.append(f'| {policy} | {count} | {len(items)} | {statistics.mean(values):.2f} | {min(values):.2f}—{max(values):.2f} |')
    lines += ['', '## 逐局记录', '', '| 序号 | 策略 | 清除/总数 | 定向数 | 总虚拟秒 | 秒/个 | 移动公里 | 测量次数 | 核验 | 案例编码 |',
              '|---:|---|---:|---:|---:|---:|---:|---:|---|---|']
    for r in rows:
        lines.append(f"| {r['index']} | {r['policy']} | {r['cleared_count']}/{r['official_total']} | {r['directional']} | {r['virtual_time_s']:.2f} | {r['average_time_s']:.2f} | {r['movement_distance_m']/1000:.2f} | {r['measurement_count']} | {'通过' if r['passed'] else '未通过'} | {r['case_code']} |")
    if error:
        lines += ['', '停止原因：' + error]
    (folder/'实测分析.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    batch.save(folder/'analysis.json', dict(status=status, by_policy=grouped, by_count=by_count))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rounds', type=int, default=5)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if args.worker:
        return worker(args.worker)
    if args.rounds < 1:
        parser.error('rounds must be positive')
    fingerprint = frozen_files()
    subprocess.run([sys.executable, '-B', '-X', 'utf8', str(ROOT/'b3_fusion_compact.py'), '--check'], check=True)
    from run_b4_official import create_policy
    configs = {}
    def no_actions(*args):
        raise AssertionError('No requests during construction')
    for policy, key in Q4.items():
        controller, variant = create_policy(key, no_actions)
        assert variant == policy
        configs[policy] = asdict(controller.config)
    if args.check:
        print(f'四套策略检查通过，计划每套 {args.rounds} 局，共 {4*args.rounds} 局；未操作窗口。')
        return 0
    with batch.batch_lock():
        state = batch.ui()
        teams = {t[3:].strip() for t in batch.names(state) if re.fullmatch(r'队号 \d+', t)}
        if len(teams) != 1:
            raise RuntimeError('请先登录官方模拟器。')
        team = teams.pop()
        folder = ROOT/'official_batch/results'/datetime.now().strftime('four_policies_%Y%m%d_%H%M%S_%f')
        folder.mkdir(parents=True, exist_ok=False)
        schedule = []
        for round_number in range(args.rounds):
            offset = round_number % len(POLICIES)
            schedule += [(round_number+1, *p) for p in POLICIES[offset:]+POLICIES[:offset]]
        batch.save(folder/'plan.json', dict(source='official_windows_practice', rounds=args.rounds,
                   schedule=schedule, code_sha256=fingerprint, q4_configs=configs,
                   design='Independent random cases, rotating policy order, no tuning during batch',
                   commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()))
        rows, used = [], set()
        report(folder, rows, 'running')
        print(f'BATCH {folder}\n计划 {len(schedule)} 局，保持模拟器界面不被手动切换。', flush=True)
        try:
            for round_number, problem, policy in schedule:
                if (folder/'STOP').exists():
                    report(folder, rows, 'stopped_by_user')
                    return 0
                if frozen_files() != fingerprint:
                    raise RuntimeError('策略代码在批次期间改变，已停止。')
                index = len(rows)+1
                print(f'[{index}/{len(schedule)}] 问题{problem} {policy}：开始演练', flush=True)
                case, state = batch.start(problem, team, used)
                used.add(case)
                slot = folder/f'{index:03d}_{policy}'
                console_path = folder/f'{index:03d}_console.log'
                with console_path.open('w', encoding='utf-8') as console:
                    if problem == 3:
                        process = subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'b3_fusion_compact.py'),
                            '--backend','official','--robot-id',team,'--case-code',case,'--output-dir',str(slot),'--no-open'],
                            input='\n',encoding='utf-8',cwd=ROOT,stdout=console,stderr=subprocess.STDOUT,timeout=1200)
                        summaries = list(slot.glob('official/*/summary.json'))
                        if len(summaries)!=1:
                            raise RuntimeError('第三问未生成唯一摘要，查看对应 console.log')
                        out = summaries[0].parent
                    else:
                        spec_path = folder/f'{index:03d}_session.json'
                        batch.save(spec_path,dict(problem=4,policy=policy,team=team,case=case,out=str(slot)))
                        process = subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__)), '--worker',str(spec_path)],
                            cwd=ROOT,stdout=console,stderr=subprocess.STDOUT,timeout=1200)
                        out = slot
                row = batch.verify(out, problem, case)
                from jammer_sim.analysis import read_jsonl, summarize_events
                metrics = summarize_events(read_jsonl(out/'events.jsonl'))
                if abs(metrics['average_clear_time_s']-row['average_time_s'])>1e-8:
                    raise RuntimeError('平均耗时与逐条日志复算不一致')
                summary = json.loads((out/'summary.json').read_text(encoding='utf-8'))
                detail = summary.get('policy_result', summary)
                if summary['policy'] != policy:
                    raise RuntimeError('实际运行策略与计划不一致')
                row.update(index=index,problem=problem,policy=policy,round=round_number,directory=str(out.relative_to(folder)),
                           movement_distance_m=metrics['movement_distance_m'],measurement_count=metrics['measurement_count'],
                           cost_seconds=metrics['cost_seconds'],retry_count=metrics['retry_count'],scan_count=detail.get('scan_count'),
                           program_exit_code=process.returncode,encrypted_log_saved=bool(row.get('encrypted_log')))
                rows.append(row)
                report(folder, rows, 'running')
                print(f"RESULT {index}: {policy} {row['cleared_count']}/{row['official_total']}, 定向 {row['directional']}, "
                      f"总 {row['virtual_time_s']:.2f} 秒, 平均 {row['average_time_s']:.2f} 秒/个, 核验 {row['passed']}", flush=True)
                if process.returncode or not row['passed']:
                    raise RuntimeError('本局未通过完整核验，保留所有证据并停止。')
            report(folder, rows, 'completed')
            print(f'COMPLETE {len(rows)} 局；{folder/"实测分析.md"}',flush=True)
            return 0
        except (Exception, KeyboardInterrupt) as exc:
            report(folder, rows, 'stopped', str(exc) or '用户中断')
            print(f'已停止：{exc}\n证据：{folder}', file=sys.stderr, flush=True)
            return 1


if __name__ == '__main__':
    raise SystemExit(main())
