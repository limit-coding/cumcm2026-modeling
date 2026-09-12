"""Write result-linked research notes after confirmation, audits and CLI replay."""
from analyze_history_prediction import HERE,OUT,load,paired,BASE
import json

def main():
    decision=json.loads((OUT/'decision.json').read_text(encoding='utf-8'));v=decision['selected']
    audit=json.loads((OUT/'public_log_audit.json').read_text(encoding='utf-8'))
    identity=json.loads((OUT/'identity.json').read_text(encoding='utf-8'))
    assert audit['valid'] and identity['valid']
    cli=[json.loads(p.read_text(encoding='utf-8')) for p in OUT.glob('q3_manual_*/*/summary.json')]
    assert len(cli)==2 and all(r['valid'] for r in cli)
    assert not decision['adopt'],'Adoption requires separate release integration and validation before documenting a retained default'
    total=sum(decision['stage_runs'].values())+identity['additional_runs']+2+len(cli)
    rows,_=load('test');_,a,b,_=paired(rows,v)
    fail=[k for k,value in decision['gates'].items() if not value]
    text=f'''# 第三问测向残差预测：保留与剔除

本轮没有确认足够稳定的改进，六候选不接入日常默认。第三问继续bounded，第四问继续exact。
已经发布的GitHub v3压缩包不随本轮研究变动。

## 做了什么

从当前bounded出发，保存公开测向历史，对假设位置计算角度残差，比较常值中位数和邻近测点加权两类代理，分别混合25%、50%、100%。只改候选评分，不改定位区域与清除几何。开发140场、历史7场，各七配置，选择{v}后锁定；独立确认10—16源各100场、压力各12场、独立串行计时各3场。

## 实际证据

确认均值：bounded {a.mean():.6f}、{v} {b.mean():.6f}秒/源，平均节省{decision['gain_pct']:+.6f}%。
分层配对bootstrap名义95%区间[{decision['ci95_pct'][0]:+.6f}%, {decision['ci95_pct'][1]:+.6f}%]。
胜{decision['wins']}、平{decision['ties']}、负{decision['losses']}；最坏单场退化{decision['worst_regression_pct']:.4f}%，种子{decision['worst_seed']}。
串行程序平均{decision['cpu_mean_s']:.4f}秒、P95 {decision['cpu_p95_s']:.4f}秒。程序墙钟与模拟任务时间分别报告，不混为同一种收益。

未通过的预先门槛：{', '.join(fail)}。

全部实际策略运行{total}次：预设{sum(decision['stage_runs'].values())}次，原bounded身份回放7次，最坏场景双策略回放2次，CLI回放2次。
完整日志独立复算{audit['files']}份、{audit['accepted_actions']}个已接受动作、{audit['geometry_checks']}项方向/near/清除几何检查；最大成功清除距离{audit['max_clear_distance_m']:.6f}米。
全量配对由原场景哈希和逐场指标核验；这里的逐动作离线复算只覆盖保存的代表、历史、反例与回放日志，不能说全部700场都有完整离线日志审计。

## 哪些保留，哪些剔除

|部分|处理|依据|
|---|---|---|
|公开测向历史、角度wrap和有界求积实现|作为研究模块保存|7个算术检查、200个精确无历史回退、2994个预测几何检查|
|六种残差代理权重组合|不接入日常默认，原样归档|确认与压力/计时门槛见RESULTS，不依开发微小收益采用|
|完整可行域与整域20m清除判定|继续沿用|本轮不以预测代理收缩安全区域；独立日志几何检查|
|把残差当真实偏置、以两列矩阵证明三未知量可辨识|不采用|独立Jacobian有限差分与两位置/偏置同观测反例，详见READING|
|Codac联合集合、MaxEnt权重分层|作为待测方向，不算已取得改进|只有阅读与设计依据，尚未实施，不计入本轮成功成果|

## 局限与后续

位置样本不是校准后验；0.5°展开是固定启发式，截断会产生重复分支。历史残差同时包含假设位置误差与传感误差，一个测点不能区分二者。附近位置加权也假设了一种尚未被证实的空间相关性。用误差类型/布局分组的探索性数据分析失败原因，不能据此重选本轮候选。后续若调整权重或可观测性条件，应另立设计、新种子、新确认组。

外部来源及其阅读范围、借鉴点和排除原因见READING、source_ledger.json、references.bib。统计诊断保留所有异常场景，主要区间仍是预先登记的分层整场景配对bootstrap；名义区间不自动覆盖长期多轮筛选。全部是既有本地合成引擎数据，非官方成绩；未生成论文、Word或PDF。

配对差值中402场恰为零，四分位距为零，IQR规则把其余298个非零差值都标记为异常。这不是298场数据出错；全部保留。配对差值明显非正态，不用正态独立样本检验替代预定bootstrap。

最坏反例190203078中，两策略均测量99次、换频92次、失败清除0次，但候选移动7982.084m，基线7815.338m，多走166.746m；总模拟时间2215.068→2248.417秒。减少一个额外共享测量并未减少总测量次数，反而改变路线而变慢。该例的完整路径图见figures/worst_routes.png。
'''
    (HERE/'REVIEW.md').write_text(text,encoding='utf-8')
    readme=f'''# 第三问测向历史残差预测实验

**未采用；第三问继续bounded，第四问继续exact。**

两类残差代理×三个混合权重完成实际{total}次策略运行。锁定候选{v}，独立700场确认平均节省{decision['gain_pct']:+.6f}%，95%区间[{decision['ci95_pct'][0]:+.6f}%, {decision['ci95_pct'][1]:+.6f}%]；未通过全部预设门槛。没有用确认数据重新挑候选。

- [详细方法与预先门槛](PLAN.md)
- [方案比较、分源数数据与图表](RESULTS.md)
- [保留、剔除理由与局限](REVIEW.md)
- [来源登记](SOURCES.md)、[补读甄别与后续方向](READING.md)、[来源台账](source_ledger.json)、[BibTeX](references.bib)
- [独立日志审计](results/public_log_audit.json)、[原bounded身份](results/identity.json)、[可观测性反例](results/observability_checks.json)
- [全部确认指标](results/confirmation_cases.csv)、[探索性误差/布局分组](results/exploratory_subgroups.csv)、[统计诊断](results/statistical_diagnostics.json)

## 复现入口

仓库根目录使用已有Python环境，依赖与原项目相同（统计诊断另外需要pandas/seaborn，随现有统计技能使用）。

```sh
python run_history_model.py --check
python run_history_model.py --strategy recommended --seed 42 --count 13
python run_history_model.py --strategy {v} --seed 42 --count 13
```

recommended按本实验全部门槛决定，本轮回退baseline，它与原bounded七场动作身份一致。研究回放复用原引擎，未创建新模拟器。Windows把python替换为已有`.venv/Scripts/python.exe`，macOS为`.venv/bin/python`；本轮仅Windows实测。

`analyze_history_prediction.py analyze`重算主结果；`diagnose_history_prediction.py`生成诊断；`audit_history_prediction.py`复核保存日志，已有最坏回放会复用。统计技能辅助脚本可用`--skill-helper`指定路径，实际SHA256记于诊断JSON。
各阶段jobs、种子、运行顺序与源码哈希保存于results/*_design.json。experiment.py拒绝覆盖已有结果；重跑整轮用独立副本。source_snapshot.zip保存冻结源码原始字节，delivery_manifest.json记录交付文件校验值。

![方案比较](figures/comparison.png)

![配对分布与误差分组](figures/diagnostics.png)

本轮只保留研究证据；不改变已经上传的v3运行包，不生成完整论文。
'''
    (HERE/'README.md').write_text(readme,encoding='utf-8')
    (OUT/'completion_audit.json').write_text(json.dumps(dict(actual_policy_runs=total,protocol_runs=sum(decision['stage_runs'].values()),identity_runs=7,worst_replay_runs=2,cli_runs=2,valid=True,adopt=False,default='Q3 bounded / Q4 exact'),indent=2),encoding='utf-8')
    print('Recorded actual runs:',total)

if __name__=='__main__':main()
