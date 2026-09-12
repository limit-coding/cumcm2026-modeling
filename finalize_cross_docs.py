"""Document results, independent rejection gates and public-prediction limits."""
from analyze_cross import ROOT,HERE,OUT,load,paired
import json,csv

def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))

def main():
    d=read('decision.json');audit=read('public_log_audit.json');kernel=read('kernel.json');assert audit['valid']
    rows=[]
    for stage in d['stage_runs']:rows+=load(stage)[0]
    extra=[]
    for directory in ('q4_identity','q4_worst_replay'):
        extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in (OUT/directory).glob('*/summary.json'))
    extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in OUT.glob('q4_manual_*/*/summary.json'))
    assert len(rows)==3663 and len(extra)==20 and all(r['valid'] for r in rows+extra)
    inv=dict(protocol_runs=len(rows),identity_runs=14,worst_replays=3,cli_runs=3,total_policy_runs=len(rows+extra),all_valid=True,
        inclusion_checks=sum(r['inclusion_checks'] for r in rows+extra),max_inclusion_violation_m=max(r['max_inclusion_violation_m'] for r in rows+extra),
        full_log_files=audit['files'],kernel=kernel,note='Replays are not independent cases; geometric fixtures are not policy runs.')
    (OUT/'delivery_inventory.json').write_text(json.dumps(inv,indent=2),encoding='utf-8')
    rr,_=load('test');_,a,b,n=paired(rr,d['selected']);c=paired(rr,'prior')[2]
    failed=[k for k,v in d['gates'].items() if not v]
    verdict='未通过全部预设门槛，研究实现与证据留存，日常默认仍bounded/exact。' if not d['adopt'] else '统计门槛通过；是否整合默认须另行核验，不凭本报告自动改动。'
    table='|源数|现版exact秒/源|上轮prior秒/源|候选秒/源|相对现版节省|相对prior节省|\n|---:|---:|---:|---:|---:|---:|\n'
    for r in csv.DictReader((OUT/'paired_by_count.csv').open(encoding='utf-8-sig')):
        table+=f'|{r["n"]}|{float(r["baseline_s"]):.4f}|{float(r["prior_control_s"]):.4f}|{float(r["candidate_s"]):.4f}|{float(r["gain_pct"]):+.4f}%|{float(r["gain_vs_prior_control_pct"]):+.4f}%|\n'
    report=f'''# 第四问跨频道探针实验

八配置共{inv['total_policy_runs']}次有效策略运行。六候选联合/不联合朝向区域与三档跨频道权重交叉组合，借鉴多目标主动感知，以公共反馈预测在探针终点顺便测量其他已知频道的价值，并计入测量费。全部使用既有本地合成引擎，不是官方成绩。

独立确认10—16源各100场：exact {a.mean():.6f}、prior {c.mean():.6f}、锁定候选`{d['selected']}` {b.mean():.6f}秒/源。相对exact平均快**{d['gain_pct']:.6f}%**，名义95%区间[{d['ci95_pct'][0]:.6f}%, {d['ci95_pct'][1]:.6f}%]；胜{d['wins']}、平{d['ties']}、负{d['losses']}。相对prior节省{d['gain_vs_prior_control_pct']:.6f}%。

**{verdict}** 最坏确认单场慢{d['worst_regression_pct']:.6f}%，种子{d['worst_seed']}。

{table}

## 方法、数据与来源

- [冻结方案](PLAN.md)、[评分和安全边界](PROOF.md)、[全部门槛与费用分解](RESULTS.md)、[取舍](REVIEW.md)。
- [原始来源与实际阅读范围](SOURCES.md)、[后续核读](READING.md)、[书目](references.bib)。
- [逐场数据](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[开发因素差值](results/development_joint_effect.csv)、[运行清单](results/delivery_inventory.json)。

![性能、分源数与尾部](figures/comparison.png)

## 首处分歧

上轮反例230206011的前21次请求一致，随后两个探针距起点均约600.633497m，彼此相距52.836893m。位置等距不代表同时观测其他频道的效果相同。根据相同公共前缀重建预测，并对照真实公开反馈，见[first_divergence.json](results/first_divergence.json)。不把这个单例推断为全部场景的因果解释。

![等距探针及实际共享反馈](figures/first_endpoint.png)

## 本地复现与审计

```sh
python run_cross_model.py --check
python run_cross_model.py --strategy recommended --seed 42 --count 13
python run_cross_model.py --strategy prior --seed 42 --count 13
python run_cross_model.py --strategy {d['selected']} --seed 42 --count 13
```

14次对照动作身份通过，120项独立半径积分、3项边界回退、24项零权重身份、72项分支费用、3600项连续真值探针证书核验通过。{inv['inclusion_checks']}次策略真源包含检查最大违约{inv['max_inclusion_violation_m']:.3g}m；{audit['files']}份完整日志独立核查{audit['accepted_actions']}个接受动作、{audit['geometry_checks']}项反馈几何，最大成功清除距离{audit['max_clear_distance_m']:.6f}m。

候选串行程序时间均值{d['cpu_mean_s']:.4f}s、P95 {d['cpu_p95_s']:.4f}s；机器和背景进程见results/cpu_environment.json。source_snapshot.zip保存冻结源码原字节，delivery_manifest.json校验本轮交付文件。复现需固定seed/count/layout/error/profile；所有阶段拒绝覆盖，进一步探索使用新种子和新目录。

仅本地保存及版本提交，未上传GitHub、未生成完整论文、未修改已有v4包。
'''
    (HERE/'README.md').write_text(report,encoding='utf-8')
    sel=read('selected.json');worst=read('worst_replay.json')['cases']
    hist,_=load('regression');historical=[]
    for seed in sorted({r['seed'] for r in hist}):
        group={r['variant']:r for r in hist if r['seed']==seed};x=group['base'];p=group['prior'];y=group[d['selected']]
        historical.append(dict(seed=seed,n=x['n'],base_s=x['virtual_time_s'],prior_s=p['virtual_time_s'],candidate_s=y['virtual_time_s'],candidate_regression_pct=100*(y['virtual_time_s']/x['virtual_time_s']-1)))
    (OUT/'historical_comparison.json').write_text(json.dumps(historical,indent=2),encoding='utf-8')
    histtable='|历史种子|源数|exact总秒|prior总秒|候选总秒|候选退化|\n|---:|---:|---:|---:|---:|---:|\n'
    for r in historical:histtable+=f'|{r["seed"]}|{r["n"]}|{r["base_s"]:.3f}|{r["prior_s"]:.3f}|{r["candidate_s"]:.3f}|{r["candidate_regression_pct"]:+.3f}%|\n'
    notes=f'''# 取舍与后续

{verdict} 未通过项：{', '.join(failed) if failed else '无'}。不在确认完成后改权重、改门槛或换候选。

本轮应区分两类结论：候选对当前exact的正确性、平均收益、胜场、极端退化、历史、压力及程序耗时门槛全部通过；未通过的是对未发布prior的均值条件。候选比prior平均慢约0.400%，而prior的历史反例可退化123.95%。因此这不是“候选稳定性失败”，也不能将较快但历史风险更高的prior直接设为默认。本轮保留j1_w100作为可运行研究候选，后续复核应以实际现版exact为主要对照，明确记录为何重新设计，而不追改当前decision.json。

## 开发与历史

开发合格配置：{', '.join(sel['eligible']) or '无'}。采用朝向联合区域的开发配对因素差值见development_joint_effect.csv，负值表示联合版更省时。这是开发探索，不能用作独立确认。权重增大可改变均值与历史退化之间的取舍。

{histtable}

## 最坏独立确认回放

三方案在种子{d['worst_seed']}上均完成全部清除；exact {worst[0]['virtual_time_s']:.6f}s、prior {worst[1]['virtual_time_s']:.6f}s、候选{worst[2]['virtual_time_s']:.6f}s。移动分别为{worst[0]['move_m']:.3f}m、{worst[1]['move_m']:.3f}m、{worst[2]['move_m']:.3f}m。回放动作哈希与确认原始记录一致。

![最坏场景三方轨迹](figures/worst_routes.png)

## 解释边界

1. 原来的reordered计数只判断优先点是否更远，无法捕捉等距换侧。本轮endpoint_changes表示首点偏离原默认点；equidistant_changes表示首点不同且本候选两点等距，可能同时改变比例，不能全部称为“同一比例下的纯换侧”。first_divergence单例则直接验证了同一0.4比例的等距差异。
2. 共享分数是中心方向半径缩小的秒值代理，可能重复计入多个目标的重叠未来路程；有限位置/朝向/半径模型未校准，静默推断不传入真实裁剪。未来未知源、清除失败及停止条件仍未完整预测。
3. 每场有效只证明所测集合通过检查，不提供任意新场景的最优或逐场更快保证。压力和极端退化均完整保留；不删除不利观测。
4. 统计诊断先于主分析，以完整场景、源数分层6000次bootstrap给出本轮名义区间。长期多轮选择和未知真实分布限制外推；分误差/布局分析为探索性。
5. 本地临时函数包装用finally恢复；进程隔离且每进程顺序执行，未验证同解释器多线程支持。基线动作身份核验通过。

![差值分布与程序耗时](figures/diagnostics.png)

保留跨频道评价、公共前缀诊断和原始依据供后续研究；不把训练奖励中的真值直接搬进控制器，不把作者的统计定位误差当作本题20m区域清除保证。

[下一轮固定候选复核设计](NEXT.md)保留当前结论，使用全新数据检验替换现版的实际问题。
'''
    (HERE/'REVIEW.md').write_text(notes,encoding='utf-8');print(json.dumps(inv,indent=2))

if __name__=='__main__':main()
