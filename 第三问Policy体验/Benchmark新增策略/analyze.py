"""Summarize the 2026-09-11 imported strategies against both established controls."""
from pathlib import Path
import json
import sys
from collections import Counter
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from b3_benchmark.report import summarize

HERE = Path(__file__).resolve().parent
SUITE = ROOT/'b3_benchmark/results/github_20260911_paired200'


def main():
    rows = json.loads((SUITE/'rows.json').read_text())
    manifest = json.loads((SUITE/'manifest.json').read_text())
    audit = json.loads((SUITE/'audit.json').read_text())
    cases = json.loads((SUITE/'case_manifest.json').read_text())
    assert audit['runs'] == len(rows) == len(cases)*len(manifest['spec']['recipes'])
    assert audit['passed'] == audit['runs'] and not audit['failures']
    result = summarize(rows, manifest['spec']['recipes'], len(cases))
    ps = result['policies']; by_id = {p['policy']:p for p in ps}
    grouped = {p:{r['case']:r for r in rows if r['policy']==p} for p in by_id}
    seed_ids = sorted({r['seed'] for r in rows})
    indices = np.random.default_rng(612739).integers(0,len(seed_ids),(10000,len(seed_ids)))
    def pair(candidate, control):
        aa, bb = grouped[candidate], grouped[control]
        assert set(aa)==set(bb)
        assert all(aa[c]['scenario_sha256']==bb[c]['scenario_sha256'] for c in aa)
        if not all(aa[c]['passed'] and bb[c]['passed'] for c in aa):
            return {'eligible':False}
        means = [np.array([np.mean([r['average_time_s'] for r in g.values() if r['seed']==s])
                           for s in seed_ids]) for g in (aa,bb)]
        a,b = means
        gain = 100*(1-a.mean()/b.mean())
        boots = 100*(1-a[indices].mean(axis=1)/b[indices].mean(axis=1))
        delta = [aa[c]['average_time_s']-bb[c]['average_time_s'] for c in aa]
        return dict(eligible=True,improvement_pct=float(gain),ci95=np.percentile(boots,[2.5,97.5]).tolist(),
                    wins=sum(d < -1e-6 for d in delta),ties=sum(abs(d)<=1e-6 for d in delta),
                    losses=sum(d > 1e-6 for d in delta))
    vs_b = {p:pair(p,'active_b_cost') for p in by_id}
    (HERE/'comparison.json').write_text(json.dumps(dict(result=result,vs_active_b=vs_b,audit=audit),
                                                    ensure_ascii=False,indent=2)+'\n')
    best_new = next(p for p in ps if p['kind']=='github' and p['eligible'])
    focus = list(dict.fromkeys(['frozen','active_b_cost',best_new['policy'],'github_guarded_all']))
    def stats(name):return by_id[name]['metrics']['average_time_s']
    def label(name):return f"{by_id[name]['number']:02d} `{name}`"
    lines = ['# GitHub 新增策略 · v2 配对测评','',
             '同步到 `c12b1b10`，保留本地未提交文档和实验。将 29 个已有第三问实现接入统一体验入口，'
             '编号 44–72；01–43 的原编号与完整配方逐项校验一致。上游算法源码未修改。','',
             f"本轮完成 **{len(rows):,} 局**：29 个新增策略 + 01 号原主策略 + 41 号锁定 Policy B，"
             f"每策略 {len(cases)} 个相同落盘场景。通过 {sum(r['passed'] for r in rows):,}/{len(rows):,} 局，"
             f"失败清除尝试 {sum(r['failed_clear_count'] for r in rows)} 次；"
             f"逐动作重放 {audit['actions_replayed']:,} 次，全部核账通过。",'',
             f"本批平均最快：{label(ps[0]['policy'])}；新增策略中最快：{label(best_new['policy'])}。",'',
             '| 策略 | 平均秒/目标 | P95 | 最坏 | 对01改善 | 对41改善 |',
             '|---|---:|---:|---:|---:|---:|']
    for name in focus:
        s=stats(name);p=by_id[name];b=vs_b[name]
        lines.append(f"| {label(name)} | {s['mean']:.2f} | {s['p95']:.2f} | {s['worst']:.2f} | "
                     f"{p['vs_frozen']['improvement_pct']:.2f}% | {b['improvement_pct']:.2f}% |")
    lines += ['', '正改善表示更快，负数表示更慢。平均值先计算每局完整虚拟时间/目标数，再对场景等权。','',
              '## 最终融合版与现有 B','']
    b=vs_b['github_guarded_all'];a=by_id['github_guarded_all']['vs_frozen']
    lines += [f"72 号 `github_guarded_all` 对原主策略改善 {a['improvement_pct']:.2f}% "
              f"（种子簇配对 95% 区间 [{a['improvement_ci95_pct'][0]:.2f}%, {a['improvement_ci95_pct'][1]:.2f}%]）；"
              f"对 41 号改善 {b['improvement_pct']:.2f}% "
              f"（95% 区间 [{b['ci95'][0]:.2f}%, {b['ci95'][1]:.2f}%]），"
              f"{b['wins']} 胜 / {b['ties']} 平 / {b['losses']} 负。",'',
              '这是新增策略与本地已有 B 在同一 v2 引擎上的比较。上游原报告使用旧引擎、另一批场景和 Windows 环境，'
              '其中相对 strong7 的收益不能解释为相对 41 号 B 的收益。','',
              '## 目标数量分层','',
              '数量由原生成器产生，以下是本批事后分层，未做每数量独立均衡采样；不同数量之间不能作因果比较。','',
              '| 目标数 | 场景数 | '+' | '.join(label(n) for n in focus)+' |',
              '|---|---:|'+'---:|'*len(focus)]
    counts=Counter(r['total_targets'] for r in grouped['frozen'].values())
    for count,n in sorted(counts.items()):
        vals=[by_id[p]['strata']['total_targets'][str(count)]['average_time_s']['mean'] for p in focus]
        lines.append(f'| {count} | {n} | '+' | '.join(f'{x:.2f}' for x in vals)+' |')
    lines += ['', '本批未抽到 11 个目标的场景；该数量没有本轮数据。', '', '## 运行与复现','',
              'GitHub 包含逐场指标、场景、源码快照、汇总图表和已完成的审计记录；原始压缩动作轨迹保留在本次运行电脑。克隆后可重算统计报告；要再次逐动作重放需原始轨迹，或设置新的 `SUITE` 目录重新运行。','',
              '- [完整 31 策略榜单](../../b3_benchmark/results/github_20260911_paired200/report/Benchmark.md)',
              '- [均值与 P95 图](../../b3_benchmark/results/github_20260911_paired200/report/leaderboard.png)',
              '- [逐场指标](../../b3_benchmark/results/github_20260911_paired200/rows.json)',
              '- [审计结果](../../b3_benchmark/results/github_20260911_paired200/audit.json)',
              '- [72 号 Mac 启动入口](../Mac/72_github_guarded_all.command)',
              '- [72 号 Windows 启动入口](../Windows/72_github_guarded_all.cmd)',
              '- [配对比较数据](comparison.json)','',
              '从仓库根目录执行：','', '```bash',
              'bash b3_benchmark/run_github_20260911.sh',
              'python3 -B 第三问Policy体验/Benchmark新增策略/analyze.py',
              'python3 -B run_b3_policy.py --policy github_guarded_all --seed 42 --no-open', '```','',
              '已有完整结果时，批量脚本复核已保存结果；全新运行可设置 `SUITE=b3_benchmark/results/另一个目录`。未完成批次支持中断恢复，拒绝混用变化后的源码/配方/环境。运行时的完整源码快照保存在 suite 的 `source/`。本轮结束后补充打包依赖与手动启动器的失败日志，详见 [源码核验](source_integrity.json)。','',
              '新种子 812000–812009 × 4 布局 × 5 误差模型，共 200 场景、10 个独立种子簇；'
              '按种子簇做 10,000 次配对 bootstrap。属于探索性比较，未做多重比较校正；'
              '本批最快不等于已经独立验证为稳定升级。', '',
              '沿用 v2 原动作费用、1200 秒程序上限与 360000 秒虚拟时间上限；'
              '程序耗时含六进程并发负载，单独记录。所有结果均为本地合成场景，不是官方演练成绩。','']
    (HERE/'README.md').write_text('\n'.join(lines),encoding='utf-8')
    print(json.dumps({p:{'mean':stats(p)['mean'],'vs_b':vs_b[p]} for p in focus},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
