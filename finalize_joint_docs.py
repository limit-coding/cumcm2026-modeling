"""Finalize joint-sector comparison from independently checked run evidence."""
from analyze_joint import ROOT,HERE,OUT,BASE,load,paired
import json,csv
import numpy as np

def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))

def main():
    d=read('decision.json');audit=read('public_log_audit.json');fresh=read('fresh_comparison.json');diag=read('statistical_diagnostics.json')
    assert audit['valid'] and not d['adopt']
    rows=[]
    for stage in d['stage_runs']:rows+=load(stage)[0]
    extra=[]
    for directory in ('q4_identity','q4_worst_replay'):
        extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in (OUT/directory).glob('*/summary.json'))
    extra.extend(json.loads(p.read_text(encoding='utf-8')) for p in OUT.glob('q4_manual_*/*/summary.json'))
    assert len(rows)==3639 and len(extra)==20 and all(r['valid'] for r in rows+extra)
    inv=dict(protocol_runs=3639,identity_runs=14,worst_replays=3,cli_runs=3,total_policy_runs=3659,all_valid=True,
        inclusion_checks=sum(r.get('inclusion_checks',0) for r in rows+extra),max_inclusion_violation_m=max(r.get('max_inclusion_violation_m',0) for r in rows+extra),
        full_log_files=audit['files'],kernel_updates=720,boundary_updates=24,fallback_checks=2,
        note='Offline geometry fixtures and illustrations are not policy runs; replays are not independent scenarios.')
    (OUT/'delivery_inventory.json').write_text(json.dumps(inv,indent=2),encoding='utf-8')
    rr,_=load('test');_,a,b,counts=paired(rr,d['selected']);c=paired(rr,'fresh')[2]
    cpu=load('cpu')[0];cpu_base=np.mean([r['program_time_s'] for r in cpu if r['variant']==BASE]);cpu_fresh=np.mean([r['program_time_s'] for r in cpu if r['variant']=='fresh'])
    x,f,y=read('worst_replay.json')['cases'];failed=[key for key,value in d['gates'].items() if not value]
    by_count=list(csv.DictReader((OUT/'paired_by_count.csv').open(encoding='utf-8-sig')))
    table='|源数|现版exact秒/源|上轮fresh秒/源|联合候选秒/源|相对现版节省|相对fresh节省|\n|---:|---:|---:|---:|---:|---:|\n'
    for row in by_count:
        table+=f'|{row["n"]}|{float(row["baseline_s"]):.4f}|{float(row["fresh_s"]):.4f}|{float(row["candidate_s"]):.4f}|{float(row["gain_pct"]):+.4f}%|{float(row["gain_vs_fresh_pct"]):+.4f}%|\n'
    notes=f'''# 第四问朝向联合记忆实验

六个联合候选加现版exact、上轮fresh两对照，共**3659次策略运行**，全部有效。锁定`{d['selected']}`后，10—16源各100场独立三方比较：现版{a.mean():.6f}、fresh {c.mean():.6f}、联合候选{b.mean():.6f}秒/源。

相对现版平均节省**{d['gain_pct']:.6f}%**，名义95%区间[{d['ci95_pct'][0]:.6f}%, {d['ci95_pct'][1]:.6f}%]。相对fresh平均节省{fresh['gain_pct']:.6f}%，次要比较区间[{fresh['ci95_pct'][0]:.6f}%, {fresh['ci95_pct'][1]:.6f}%]。

本轮未通过全部预设门槛，**只保留研究实现与证据，日常仍为第三问bounded、第四问exact**。这是针对完整方案的比较，没有单独识别分区记忆、全历史和预算改变各自的贡献。

## 三方对比

{table}

本轮新场景上的fresh成绩与上一轮成绩来自不同种子，不能直接跨轮相减；上表三方使用同一场景。

## 阅读与复现

- [冻结方案](PLAN.md)、[包含推导](PROOF.md)、[详细结果](RESULTS.md)、[取舍与反例](REVIEW.md)。
- [来源甄别](READING.md)、[冻结来源](SOURCES.md)、[参考条目](references.bib)。
- [逐场数据](results/confirmation_cases.csv)、[分源数统计](results/paired_by_count.csv)、[原始阶段数据与日志](results/)、[运行计数](results/delivery_inventory.json)。

在仓库根目录使用已有Python环境：

```sh
python run_joint_model.py --check
python run_joint_model.py --strategy recommended --seed 42 --count 13
python run_joint_model.py --strategy fresh --seed 42 --count 13
python run_joint_model.py --strategy {d['selected']} --seed 42 --count 13
```

`recommended`为本实验base，实际算法是exact。固定seed/count/layout/error/profile以对照；profile仅供模拟场景生成，控制器不可见。
重算诊断、主分析与日志审计分别为`diagnose_joint.py`、`analyze_joint.py analyze`、`audit_joint.py`。源码冻结后prepare_joint_experiment.py拒绝重建，防止覆盖证据。新实验需新目录与独立种子。

![方案比较](figures/comparison.png)

![分区记忆示意](figures/joint_geometry.png)

## 核验与留存

{len(read('frozen.json'))}份冻结源码原字节保存在source_snapshot.zip，交付文件由delivery_manifest.json校验。几何核720次状态更新、24项边界、两项回退通过；240个最终集合对照中230个持续记忆更紧。这些是离线几何检查，不是机器人任务跑分。
全部运行共有{inv['inclusion_checks']}次真源包含检查，最大违约{inv['max_inclusion_violation_m']:.3g}m。14次对照身份检查通过。另对{audit['files']}份完整日志核对{audit['accepted_actions']}个接受动作及{audit['geometry_checks']}项反馈几何，最大成功清除距离{audit['max_clear_distance_m']:.6f}m；日志审计覆盖代表、历史与额外回放，非全部700组三方逐动作重放。

结果仅为现有本地合成引擎成绩，浮点多边形没有严格区间舍入证明。全部存本地，未上传GitHub，已有v4包保持原样；未生成论文、Word或PDF。
'''
    (HERE/'README.md').write_text(notes,encoding='utf-8')
    review=f'''# 联合朝向记忆：保留与淘汰

## 结论

保留完整分区记忆和分区内资格判定的数学实现供研究；候选`{d['selected']}`不替换默认。未通过的门槛：{', '.join(failed)}。不在确认后调参、删场景或把平局从分母中去掉以达到采用标准。

现版对比：{d['wins']}胜、{d['ties']}平、{d['losses']}负。fresh对比：{fresh['wins']}胜、{fresh['ties']}平、{fresh['losses']}负。相对现版的最大单场退化{d['worst_regression_pct']:.4f}%；即使整体区间为正，也不保证每场更快。区间是单轮名义置信区间，不是长期自适应搜索的同时置信保证。

确认中联合候选发生{d['confirmed_contractions']}次新增位置收缩。开发表中的fresh joint_stats为零仅表示未调用新联合模块；其原orientation_stats仍记录原投影，不能解读为fresh没有进行区域收缩。

## 计算与统计

串行程序墙钟均值：exact {cpu_base:.4f}s、fresh {cpu_fresh:.4f}s、joint {d['cpu_mean_s']:.4f}s；joint P95 {d['cpu_p95_s']:.4f}s。实验自身并行任务均已终止，机器另有资料还原进程；没有干预其他任务，环境记录见cpu_environment.json，不能当作完全隔离机器的微基准。
700场差值无缺失、无排除。Shapiro–Wilk p={diag['normality']['p_value']:.3g}，IQR={diag['paired_difference_iqr']:.6f}s；IQR规则标记{diag['outliers']['n_outliers']}个场景不等于错误，全部保留。主分析仍为预先规定的源数分层bootstrap；误差、布局、profile分组是探索性描述。

![诊断](figures/diagnostics.png)

## 最坏反例

种子{x['seed']}，{x['n']}源，{x['layout']}布局，{x['error']}误差，profile {x['profile']}。

|方案|总时间秒|移动米|测量次数|换频|失败清除|
|---|---:|---:|---:|---:|---:|
|exact|{x['virtual_time_s']:.6f}|{x['move_m']:.3f}|{x['measure_count']}|{x['switch_count']}|{x['failed_clears']}|
|fresh|{f['virtual_time_s']:.6f}|{f['move_m']:.3f}|{f['measure_count']}|{f['switch_count']}|{f['failed_clears']}|
|joint|{y['virtual_time_s']:.6f}|{y['move_m']:.3f}|{y['measure_count']}|{y['switch_count']}|{y['failed_clears']}|

三次重放与原确认场景动作哈希、费用完全相符。新增信息改变后续测点及访问次序，全程成本未必单调改善。

![三方反例路线](figures/worst_routes.png)

## 方法的边界与后续假设

候选将分区记忆、分区内传播、全历史和48次预算一起更新；本轮证明整体方案的测试表现，不能声称单独某机制贡献了全部收益。几何核的持续/重新初始化对照只比较集合大小。若下一轮分解机制贡献，应预先冻结消融并换独立种子。
目前仍要有一个全域合格负观测才能排除全向假设；尚未实现类型联合分支或超距/背向完整析取。当前输出仍是位置凸包，规划器也没有直接使用分区间差异。下一步可研究利用分支信息选择探针，而不是无限提高分区数；需要有界计算成本与完整安全验证，尚未宣称实现。
'''
    (HERE/'REVIEW.md').write_text(review,encoding='utf-8')
    print(json.dumps(inv,indent=2))

if __name__=='__main__':main()
