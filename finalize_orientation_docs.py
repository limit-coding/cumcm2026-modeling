"""Derive local delivery notes and inventory from completed, paired evidence."""
from analyze_orientation import ROOT,HERE,OUT,BASE,load,paired
import json
import numpy as np

def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))

def main():
    decision=read('decision.json');audit=read('public_log_audit.json');diagnostic=read('statistical_diagnostics.json')
    assert not decision['adopt'] and audit['valid']
    rows=[]
    for stage in decision['stage_runs']:
        rr,_=load(stage);rows+=rr
    extra=[]
    for directory in ('q4_identity','q4_worst_replay'):
        extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in (OUT/directory).glob('*/summary.json'))
    extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in OUT.glob('q4_manual_*/*/summary.json'))
    assert len(rows)==2674 and len(extra)==11 and all(r['valid'] for r in rows+extra)
    inventory=dict(protocol_runs=len(rows),identity_runs=7,worst_replays=2,cli_runs=2,total_policy_runs=len(rows+extra),
        all_valid=True,inclusion_checks=sum(r.get('inclusion_checks',0) for r in rows+extra),
        max_inclusion_violation_m=max(r.get('max_inclusion_violation_m',0) for r in rows+extra),
        full_log_audit_files=audit['files'],geometry_kernel_cases=600,boundary_cases=12,fallback_cases=2,
        offline_illustrations=3,notes='Geometry fixtures and illustration calls are not additional simulator runs. Replays are not independent scenes.')
    (OUT/'delivery_inventory.json').write_text(json.dumps(inventory,indent=2),encoding='utf-8')
    rr,_=load('test');_,a,b,_=paired(rr,decision['selected'])
    influence=100*(1-(b.sum()-b)/(a.sum()-a))
    (OUT/'single_scene_influence.json').write_text(json.dumps(dict(
        exploratory=True,remaining_scene_mean_gain_pct_min=float(influence.min()),remaining_scene_mean_gain_pct_max=float(influence.max()),
        excluded_from_primary=0,meaning='Leave one scene out for influence diagnosis only; all 700 scenes retained in primary stratified bootstrap.'),indent=2),encoding='utf-8')
    worst=read('worst_replay.json')['cases'];x,y=worst
    failed=[k for k,v in decision['gates'].items() if not v]
    readme=f'''# 第四问朝向分区外包实验

本轮实现六个连续朝向约束候选，共完成 **{inventory['total_policy_runs']} 次策略运行**。开发锁定`eager_128`后，10—16源各100场独立配对，平均节省 **{decision['gain_pct']:.6f}%**，名义95%区间 **[{decision['ci95_pct'][0]:.6f}%, {decision['ci95_pct'][1]:.6f}%]**。

有小幅正收益证据，但未达到预先规定的0.5%幅度和55%胜场门槛；**保留数学模块与研究候选，日常第四问继续exact，第三问继续bounded**。未在查看确认集后调参或放宽门槛。

本轮全部结果存储在本地，没有推送GitHub，已有v4压缩包保持原样。

## 内容与入口

- [预先设计](PLAN.md)：delayed/eager × 32/64/128分区，分源数配对及采用门槛。
- [详细推导](PROOF.md)：资格负测点、完整连续朝向覆盖与位置外包证明。
- [结果与图表](RESULTS.md)：六候选开发比较、每源数100场确认、压力与CPU门槛。
- [取舍与限制](REVIEW.md)：为什么小幅收益还不足以采用、最坏反例和后续方向。
- [来源甄别](READING.md)、[冻结来源](SOURCES.md)、[书目](references.bib)。
- [逐场确认数据](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[原始阶段与完整日志](results/)、[实验计数](results/delivery_inventory.json)。

在仓库根目录使用已有Python环境：

```sh
python run_orientation_model.py --check
python run_orientation_model.py --strategy recommended --seed 42 --count 13
python run_orientation_model.py --strategy eager_128 --seed 42 --count 13
```

`recommended`对应本实验`base`，它是当前exact。指定同样的seed/count/layout/error/profile进行对照；profile为本地定向源测试剖面，不是算法可见输入。日志写入本实验results目录。模拟器复用原DirectionalSession，不是官方成绩。

复核统计：`python diagnose_orientation.py`、`python analyze_orientation.py analyze`；重放审计：`python audit_orientation.py`。已完成阶段拒绝覆写；重新开展实验应新建目录与独立种子，不修改冻结数据。

![完整比较](figures/comparison.png)

![方法与计算工作量](figures/geometry_and_work.png)

## 复现与审计边界

源码冻结共{len(read('frozen.json'))}项，原始字节保存在source_snapshot.zip，canonical_source_hashes.json仅为跨平台换行识别；delivery_manifest.json记录交付文件哈希。
{len(rows)}次预设运行外，7次基线身份、2次最坏反例、2次CLI检查，共{len(rows+extra)}次；全部有效。整轮真源包含检查{inventory['inclusion_checks']}次，最大违约距离{inventory['max_inclusion_violation_m']:.3g}m。
另对{audit['files']}份保留的完整日志独立核对{audit['accepted_actions']}个接受动作的微秒计费和{audit['geometry_checks']}项物理反馈；最大成功清除距离{audit['max_clear_distance_m']:.6f}m。完整日志审计覆盖代表场景、历史反例与额外回放，不能表述为逐动作重放全部700对。
600个连续朝向几何例、12个边界例和2项回退通过；浮点实现没有严格区间舍入证明。

未生成完整论文、Word或PDF。
'''
    (HERE/'README.md').write_text(readme,encoding='utf-8')
    review=f'''# 取舍与证据解释

## 保留什么

保留连续朝向分区的保守外包推导和实现，用于后续研究；保留每次测量后更新比仅定位前后更新更有潜力这一开发集线索。六候选本轮均通过已测试场景正确性，不能据此声称任意配置、任意噪声模型都正确。

确认集`eager_128`做了{decision['confirmed_contractions']}次有效区域收缩，平均每场{decision['confirmed_contractions']/700:.2f}次。700对中{decision['wins']}胜、{decision['ties']}平、{decision['losses']}负。各源数均值都改善，但实际变化集中于部分场景；统计正收益不能替代实际幅度与逐场稳定性要求。未通过门槛为：{', '.join(failed)}。

## 为什么不替换默认

原exact平均{a.mean():.6f}、候选{b.mean():.6f}秒/源。平均省{(a-b).mean():.6f}秒/源，低于预先规定的0.5%收益。胜场占比{100*decision['wins']/700:.2f}%，未达55%，不能事后把平局去掉以宣称胜率达标。CPU均值{decision['cpu_mean_s']:.4f}s、P95 {decision['cpu_p95_s']:.4f}s虽合格，但也不能补偿其他未通过项。

这是本轮名义区间，不是整个长期自适应科研过程的同时置信保证；未做跨轮多重比较修正，不得扩大为长期最优性证明。

## 独立反例

种子{x['seed']}、{x['n']}源、{x['layout']}布局、{x['error']}误差、profile={x['profile']}。原总时{x['virtual_time_s']:.6f}s，候选{y['virtual_time_s']:.6f}s，慢{decision['worst_regression_pct']:.4f}%。测量同为{x['measure_count']}次；少一次换频和一次失败清除，但多走{y['move_m']-x['move_m']:.3f}m。仅移动多耗约{(y['move_m']-x['move_m'])/5:.3f}s，抵消了4s固定费用节省。区域更小改变后续几何测点和访问次序，不能保证全程移动更短。

![最坏路线](figures/worst_routes.png)

## 统计诊断与适用范围

700场无缺失，无剔除。配对差值不服从正态：Shapiro–Wilk p={diagnostic['normality']['p_value']:.3g}。IQR仅{diagnostic['paired_difference_iqr']:.6f}s，IQR规则标记{diagnostic['outliers']['n_outliers']}场不代表数据错误，全部保留。仍采用预设源数分层bootstrap。逐一移除一场的探索性均值收益范围为[{influence.min():.6f}%, {influence.max():.6f}%]，只用于检查单点影响，不用于改变主分析。
误差、布局及定向剖面分组见results/exploratory_subgroups.csv，均为探索性描述。CPU为独立串行墙钟，运行前其他策略任务已终止，普通系统后台活动未禁用；观察到一个无关证据打包进程，详见cpu_environment.json。

![诊断](figures/diagnostics.png)

## 下一步假设

现方法每次取凸包会丢弃位置与朝向之间的相关性；只用最近8条历史和24次投影预算也可能舍弃有效信息。可下一轮研究持久联合分区、自适应细分、完整超距或背向析取。必须新冻结方案、独立种子和完整正确性验证，不能在本轮数据上继续挑参数再复用本轮区间。
现有安全推导和研究代码留存；默认仍exact，不把尚未验证的下一步当成已完成改进。
'''
    (HERE/'REVIEW.md').write_text(review,encoding='utf-8')
    print(json.dumps(inventory,indent=2))

if __name__=='__main__':main()
