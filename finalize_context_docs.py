"""Write source-count comparisons and honest adoption limits from saved evidence."""
from analyze_context import ROOT,HERE,OUT,load,paired
import json,csv

def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))

def main():
    d=read('decision.json');audit=read('public_log_audit.json');kernel=read('kernel.json')
    assert audit['valid']
    rows=[]
    for stage in d['stage_runs']:rows+=load(stage)[0]
    extra=[]
    for directory in ('q4_identity','q4_worst_replay'):
        extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in (OUT/directory).glob('*/summary.json'))
    extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in OUT.glob('q4_manual_*/*/summary.json'))
    assert len(rows)==3655 and len(extra)==20 and all(r['valid'] for r in rows+extra)
    inv=dict(protocol_runs=len(rows),identity_runs=14,worst_replays=3,cli_runs=3,total_policy_runs=len(rows+extra),all_valid=True,
        inclusion_checks=sum(r['inclusion_checks'] for r in rows+extra),max_inclusion_violation_m=max(r['max_inclusion_violation_m'] for r in rows+extra),
        full_log_files=audit['files'],kernel=kernel,note='Replays are not additional independent cases; geometry/route tests are not policy runs.')
    (OUT/'delivery_inventory.json').write_text(json.dumps(inv,indent=2),encoding='utf-8')
    rr,_=load('test');_,a,b,n=paired(rr,d['selected']);c=paired(rr,'prior')[2]
    failed=[k for k,v in d['gates'].items() if not v]
    verdict='未通过预设门槛，研究实现留存，日常默认仍bounded/exact。' if not d['adopt'] else '统计门槛通过；默认整合状态需另行核对，不凭本报告自动更改。'
    table='|源数|现版exact秒/源|上轮prior秒/源|候选秒/源|相对现版节省|相对prior节省|\n|---:|---:|---:|---:|---:|---:|\n'
    for r in csv.DictReader((OUT/'paired_by_count.csv').open(encoding='utf-8-sig')):
        table+=f'|{r["n"]}|{float(r["baseline_s"]):.4f}|{float(r["prior_control_s"]):.4f}|{float(r["candidate_s"]):.4f}|{float(r["gain_pct"]):+.4f}%|{float(r["gain_vs_prior_control_pct"]):+.4f}%|\n'
    report=f'''# 第四问全程续行探针实验

八方案累计{inv['total_policy_runs']}次策略运行全部有效。六候选将剩余路线代价和下一扫描点承诺交叉组合，使用新种子与原exact、上轮joint_travel（本轮prior）同场景比较。全部是现有本地合成引擎结果，不是官方成绩。

锁定`{d['selected']}`后，10—16源各100场独立三方确认：exact {a.mean():.6f}、prior {c.mean():.6f}、候选{b.mean():.6f}秒/源。相对exact平均节省**{d['gain_pct']:.6f}%**，名义95%区间[{d['ci95_pct'][0]:.6f}%, {d['ci95_pct'][1]:.6f}%]，胜{d['wins']}、平{d['ties']}、负{d['losses']}。相对prior节省{d['gain_vs_prior_control_pct']:.6f}%。

**{verdict}**

{table}

## 方法与证据

- [冻结实验设计](PLAN.md)、[续行评分及安全边界](PROOF.md)、[完整结果](RESULTS.md)、[取舍与后续](REVIEW.md)。
- [原始阅读依据](SOURCES.md)、[次模性反例与进一步核读](READING.md)、[参考条目](references.bib)。
- [逐场数据](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[开发承诺因素对比](results/development_commit_effect.csv)、[运行清单](results/delivery_inventory.json)。

![方案与尾部对比](figures/comparison.png)

![历史搜索和清除进度](figures/historical_progress.png)

## 本地复现

在仓库根目录使用已有Python环境：

```sh
python run_context_model.py --check
python run_context_model.py --strategy recommended --seed 42 --count 13
python run_context_model.py --strategy prior --seed 42 --count 13
python run_context_model.py --strategy {d['selected']} --seed 42 --count 13
```

固定seed/count/layout/error/profile以配对；场景设置不传入控制器。阶段文件拒绝覆盖；新探索需新目录和新种子。几何与路径验证不计入策略运行数。

本轮14次对照动作身份通过，{kernel['path_comparisons']}项路径比较、{kernel['brute_optimal_checks']}项小规模枚举、{kernel['commitment_checks']}项承诺排列验证、{kernel['continuous_true_state_checks']}次连续真值探针检查通过。策略运行{inv['inclusion_checks']}次真源包含检查最大违约{inv['max_inclusion_violation_m']:.3g}m；{audit['files']}份完整日志独立核查{audit['accepted_actions']}个接受动作、{audit['geometry_checks']}项反馈几何，最大成功清除距离{audit['max_clear_distance_m']:.6f}m。

候选串行程序时间均值{d['cpu_mean_s']:.4f}s、P95 {d['cpu_p95_s']:.4f}s；机器与后台记录见results/cpu_environment.json。冻结源码及依赖按原字节保存在source_snapshot.zip，文件清单由delivery_manifest.json校验。

全部本地保存及提交，未上传GitHub、未生成论文、未修改既有v4包。
'''
    (HERE/'README.md').write_text(report,encoding='utf-8')
    historical=read('historical_mechanism.json');x=historical[0];p=historical[1];y=historical[2]
    notes=f'''# 取舍与解释边界

结论：{verdict}
失败门槛：{', '.join(failed) or '无'}。没有通过之后再降低门槛，也没有在确认集上重调权重。

## 本轮回答了什么

批量续行路线在公开候选分支中同时考虑已知目标和剩余扫描节点；扫描承诺在原待办任务中保持一个下一扫描点。二者都已落地并进行同场景测试。开发2×3组合及因素差值见development_commit_effect.csv，负值表示承诺平均省时；这些只是开发探索，不代替独立确认。

这里没有完整模拟未来未知源或真实信念更新的POMCP树。路线代理忽略新发现、未来多轮测向、光学失败、16源提前终止和未来覆盖剪枝；即使能准确计算点路线，也不代表能准确预测完整任务。所有后验名称、最优性或每场不退化保证均不成立。上轮prior本身未通过历史稳定门槛，不能因优于prior就忽略exact对照。

## 历史反例直接记录

当前候选相对exact最坏的历史场景为{x['seed']}。exact在{x['last_discovery_s']:.3f}s发现最后一源，扫描{x['scan_count']}点；prior为{p['last_discovery_s']:.3f}s、{p['scan_count']}点；本轮候选为{y['last_discovery_s']:.3f}s、{y['scan_count']}点。相对exact多走{y['move_m']-x['move_m']:.3f}m，多测{y['measure_count']-x['measure_count']}次。三者均完成全部清除。另一份独立确认最坏场景原样回放保存在worst_replay.json，不用历史场景冒充独立测试。

## 独立确认中的新反例

独立确认最坏种子为{d['worst_seed']}，候选比exact慢{d['worst_regression_pct']:.6f}%。三方原样回放均完成全部清除；该场源数16、clustered布局、constant_positive误差、profile=0。exact总时间1196.590516s、移动3287.952581m、测量76次；prior为2679.750222s、9728.751114m、112次；候选为2682.692161s、9743.460813m、112次。轨迹显示两个研究方案均增加了较大的外围绕行；这只是该场路径层面的直接证据，不能仅凭图断言具体反馈触发的因果机制。仅三次探针选择也可伴随后续全程路线明显改变，局部评分与完整任务费用仍有偏差。

## 理论甄别是单独保留的成果

三点证书面积的反例证明该具体函数不满足次模收益递减：加同一个点的边际收益可由0增加到212176.224m²。因此文献的次模近似比不能直接用于本题证书。保留有限自适应与感知/移动共同计费思路，不移植不适用的定理。

![三点证书次模性反例](figures/submodularity.png)

## 验证与限制

统计单位是完整场景；源数分层6000次bootstrap估计本轮名义区间。保留全部极端差值，诊断先于主分析，分误差/布局结果仅探索解释。长期多轮策略搜索的选择效应与未知真实场景分布仍限制外推。全部模拟有效只证明所测集合中的表现，不能称全局最优或普遍稳定。

本地公共函数包装以finally恢复，对照身份已测。当前采用进程隔离、每进程顺序执行的实验方式；同解释器多线程不是已验证支持方式。

![差值与程序耗时](figures/diagnostics.png)

![最坏确认轨迹](figures/worst_routes.png)

下一轮应根据实际失配决定是否建立未知源搜索/终止的显式情景模型，或对路线代理增加真实反馈续策；不得直接用本轮确认数据重新筛选后仍称独立确认。
'''
    (HERE/'REVIEW.md').write_text(notes,encoding='utf-8')
    print(json.dumps(inv,indent=2))

if __name__=='__main__':main()
