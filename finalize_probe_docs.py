"""Evidence-derived report; never promote a candidate that failed any frozen gate."""
from analyze_probe import ROOT,HERE,OUT,load,paired
import json,csv

def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))

def main():
    d=read('decision.json');audit=read('public_log_audit.json');kernel=read('kernel.json')
    assert audit['valid'] and not d['adopt']
    rows=[]
    for stage in d['stage_runs']:rows+=load(stage)[0]
    extra=[]
    for directory in ('q4_identity','q4_worst_replay'):
        extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in (OUT/directory).glob('*/summary.json'))
    extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in OUT.glob('q4_manual_*/*/summary.json'))
    assert len(rows)==3647 and len(extra)==20 and all(r['valid'] for r in rows+extra)
    inv=dict(protocol_runs=len(rows),identity_runs=14,worst_replays=3,cli_runs=3,total_policy_runs=len(rows+extra),all_valid=True,
        inclusion_checks=sum(r['inclusion_checks'] for r in rows+extra),max_inclusion_violation_m=max(r['max_inclusion_violation_m'] for r in rows+extra),
        full_log_files=audit['files'],kernel=kernel,note='Saved replays are not additional independent scenes. Continuous geometry fixtures are not robot runs.')
    (OUT/'delivery_inventory.json').write_text(json.dumps(inv,indent=2),encoding='utf-8')
    rr,_=load('test');_,a,b,n=paired(rr,d['selected']);c=paired(rr,'joint')[2]
    failed=[k for k,v in d['gates'].items() if not v]
    table='|源数|现版exact秒/源|上轮joint秒/源|候选秒/源|相对现版节省|\n|---:|---:|---:|---:|---:|\n'
    for r in csv.DictReader((OUT/'paired_by_count.csv').open(encoding='utf-8-sig')):
        table+=f'|{r["n"]}|{float(r["baseline_s"]):.4f}|{float(r["joint_control_s"]):.4f}|{float(r["candidate_s"]):.4f}|{float(r["gain_pct"]):+.4f}%|\n'
    report=f'''# 第四问分支预测探针实验

本轮八方案，累计{inv['total_policy_runs']}次策略运行全部有效。锁定`{d['selected']}`后，10—16源各100场独立三方比较：exact {a.mean():.6f}、上轮joint {c.mean():.6f}、候选{b.mean():.6f}秒/源。全部为现有本地合成引擎结果，不是官方成绩。

候选相对exact平均节省**{d['gain_pct']:.6f}%**，名义95%区间[{d['ci95_pct'][0]:.6f}%, {d['ci95_pct'][1]:.6f}%]，胜{d['wins']}、平{d['ties']}、负{d['losses']}。但未通过全部预设门槛，**不替换日常默认bounded/exact**。保存代码和研究证据不等于采用策略。

{table}

## 方案与复核入口

- [冻结设计](PLAN.md)、[正确性边界及评分公式](PROOF.md)、[完整统计结果](RESULTS.md)、[取舍及反例](REVIEW.md)。
- [冻结来源](SOURCES.md)、[后续代码核读与来源甄别](READING.md)、[书目](references.bib)。
- [逐场结果](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[历史时间线](results/historical_timeline.csv)、[运行清单](results/delivery_inventory.json)。

在仓库根目录使用已有Python环境：

```sh
python run_probe_model.py --check
python run_probe_model.py --strategy recommended --seed 42 --count 13
python run_probe_model.py --strategy joint --seed 42 --count 13
python run_probe_model.py --strategy {d['selected']} --seed 42 --count 13
```

recommended返回base（实际exact）。同seed/count/layout/error/profile才是同场景对照；这些场景设置不提供给策略。已冻结阶段拒绝覆盖，新增探索需新目录与独立种子。

![独立确认与开发筛选](figures/comparison.png)

![历史反例发现与清除进度](figures/historical_progress.png)

## 验证与保存

14次基线动作身份通过。几何核8000次连续真值检查、72项分支计费对照、两项空样本回退通过；它们不构成浮点数的普遍形式化证明。全部策略运行{inv['inclusion_checks']}次真源包含核查最大违约{inv['max_inclusion_violation_m']:.3g}m；{audit['files']}份完整日志独立核查{audit['accepted_actions']}个接受动作、{audit['geometry_checks']}项物理反馈，成功清除最大距离{audit['max_clear_distance_m']:.6f}m。

串行候选程序时间均值{d['cpu_mean_s']:.4f}s、P95 {d['cpu_p95_s']:.4f}s；机器和背景记录见results/cpu_environment.json。源码与依赖按原字节冻结至source_snapshot.zip，交付清单校验文件哈希。仅本地保存与提交；未上传GitHub，未生成论文，原v4包未修改。
'''
    (HERE/'README.md').write_text(report,encoding='utf-8')
    historical=read('historical_mechanism.json');x=historical[0];y=historical[-1]
    note=f'''# 取舍、稳定性与后续方向

明确决定：本轮候选不采用。失败门槛：{', '.join(failed)}。开发集所有候选都触发历史退化门槛，因此进入独立确认时已经标记release_hold，确认均值变好也不能撤销该门槛。

## 有用部分与不采用部分

保留公开混合假设、检出/静默分支排序、与真实可行域严格分离的实现；它们提供了可检验的平均收益方向。保留legacy对照以说明不是单纯换一个已有探针比例。travel与task的开发比较不支持“再加一个半径代理必然更好”；未把几何精度或论文声誉当全程收益证据。

日常仍使用exact。上轮joint也是研究对照，其收益与本轮确认用同样场景计算，不跨轮混合种子。六个候选只用开发集筛选，独立确认后不换候选、不调整参数。

## 历史反例的直接证据

场景{x['seed']}，现版扫描{x['scan_count']}点、在{x['last_discovery_s']:.3f}s发现最后一源；候选扫描{y['scan_count']}点、到{y['last_discovery_s']:.3f}s才发现最后一源。额外移动{y['move_m']-x['move_m']:.3f}m、多测{y['measure_count']-x['measure_count']}次。两者均最终全部清除。

日志中的首个改动探针使后续扫描点序列分叉，时间线支持“未知源搜索延迟”是该场退化的重要组成部分；这还不是单因素反事实证明。一步接近评分没有考虑后续全域扫描、16源上限提前终止和跨频道路线变化。最坏独立确认场景另有三方原样回放，见results/worst_replay.json及figures/worst_routes.png。

## 统计与限制

采用源数分层整场景配对bootstrap，单位为场景，使用全700个场景且不删除极端差值。统计诊断与分组见results/statistical_diagnostics.json和exploratory_subgroups.csv；分组只作解释。区间是本轮预设确认的名义区间，不能消除此前长期多轮搜索的选择效应，也不能外推为所有地图与误差机制的普遍性能。

预测基于人工类型/朝向/半径先验、有限位置/朝向样本及无误差未来方位，可能与题目的未知分布失配。空样本会退回原探针对。日志中的概率分箱及Brier记录只是保留样本诊断，保存日志不是随机抽取的全部确认场景，不能据此声称校准概率。

下一步优先研究把未知频道搜索成本和最终清除动作价值纳入候选评价，以新协议、新种子验证；不沿用本轮确认集调参。研究任务动作价值也应避免照搬外部项目的已知地标位置初始化。

![差值与分组诊断](figures/diagnostics.png)

![最坏独立确认回放](figures/worst_routes.png)
'''
    (HERE/'REVIEW.md').write_text(note,encoding='utf-8')
    print(json.dumps(inv,indent=2))

if __name__=='__main__':main()
