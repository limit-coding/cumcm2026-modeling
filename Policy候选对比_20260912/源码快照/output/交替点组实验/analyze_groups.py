"""Analysis of locked paired experiments. No policy tuning here."""
import bootstrap_groups
from bootstrap_groups import HERE,PROJECT
import csv,json,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from shapely.ops import unary_union
from geometry3 import DOMAIN,cover_disk
from geometry_groups import points
from evaluate_groups import VARIANTS,valid

LABELS={'strong7':'原共享7点','tri_pool':'三点×2 不分组','tri_stage':'三点×2 先A后B','tri_adaptive':'三点×2 动态组','square_pool':'四点×2 不分组','square_stage':'四点×2 先A后B','square_adaptive':'四点×2 动态组','square_rr':'四点×2 逐频道轮换'}
OUT=HERE/'results'
FIG=HERE/'figures'
def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))
def mean(rows,key):return float(np.mean([r[key] for r in rows]))
def summarize(rows):
    result={}
    for v in VARIANTS:
        rr=[r for r in rows if r['variant']==v]
        tt=np.array([r['average_time_s'] for r in rr])
        costs=np.array([[r['move_m']/5,5*r['measure_count'],r['switch_count'],5*r['cleared_count']+3*r['failed_clears']] for r in rr])/np.array([r['total_targets'] for r in rr])[:,None]
        item=dict(n=len(rr),valid=sum(valid(r) for r in rr),mean_s=float(tt.mean()),sd_s=float(tt.std(ddof=1)),median_s=float(np.median(tt)),p95_s=float(np.quantile(tt,.95)),move_m=mean(rr,'move_m'),measures=mean(rr,'measure_count'),switches=mean(rr,'switch_count'),scans=mean(rr,'scan_count'),cost_s_per_source=costs.mean(axis=0).tolist())
        if v!='strong7':
            item.update(group_scans=np.mean([r['group_scans'] for r in rr],axis=0).tolist(),group_measures=np.mean([r['group_measures'] for r in rr],axis=0).tolist(),phase_move_m={k:float(np.mean([r['phase_move_m'][k] for r in rr])) for k in ('scan','localize','share')},b_used_cases=sum(r['group_scans'][1]>0 for r in rr),negative_fallbacks=sum(r['negative_overlay_fallbacks'] for r in rr),discovered_at_center_A_B=np.mean([[sum(g==a for g in r['discovery_group'].values()) for a in (None,0,1)] for r in rr],axis=0).tolist())
            item['b_used_without_B_discovery_cases']=sum(r['group_scans'][1]>0 and 1 not in r['discovery_group'].values() for r in rr)
        result[v]=item
    return result

def paired(rows,candidate,reference):
    key=lambda r:(r['seed'],r['layout'],r['error_model'])
    c={key(r):r for r in rows if r['variant']==candidate}
    b={key(r):r for r in rows if r['variant']==reference}
    assert c.keys()==b.keys()
    keys=sorted(b)
    x=np.array([b[k]['average_time_s'] for k in keys]);y=np.array([c[k]['average_time_s'] for k in keys])
    strata={k[1:] for k in keys};rng=np.random.default_rng(93001)
    indices=np.concatenate([rng.choice([i for i,k in enumerate(keys) if k[1:]==s],(10000,sum(k[1:]==s for k in keys)),replace=True) for s in sorted(strata)],axis=1)
    bootstrap_gain=100*(x[indices].mean(axis=1)-y[indices].mean(axis=1))/x[indices].mean(axis=1)
    return dict(candidate=candidate,reference=reference,n=len(keys),gain_pct=float(100*(x.mean()-y.mean())/x.mean()),gain_ci97_5_pct=np.quantile(bootstrap_gain,[.0125,.9875]).tolist(),mean_extra_s=float(np.mean(y-x)),win_fraction=float(np.mean(y<x)))

def draw_geom(ax,geom,color,alpha=1):
    if geom.is_empty:return
    if geom.geom_type=='Polygon':
        x,y=geom.exterior.xy;ax.fill(x,y,color=color,alpha=alpha)
        for hole in geom.interiors:
            x,y=hole.xy;ax.fill(x,y,color='white')
    elif hasattr(geom,'geoms'):
        for g in geom.geoms:draw_geom(ax,g,color,alpha)

def figures(data,coverage):
    plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,'font.size':11,'figure.dpi':150})
    FIG.mkdir(exist_ok=True)
    fig,axs=plt.subplots(2,2,figsize=(11,10),layout='constrained')
    for row,c in enumerate(coverage['selected']):
        aa,bb=points(c['m'],c['rho_m']);center=cover_disk([0,0]);A=unary_union([cover_disk(q) for q in aa]);B=unary_union([cover_disk(q) for q in bb])
        for j,area in enumerate((unary_union([center,A]),unary_union([center,A,B]))):
            ax=axs[row,j];draw_geom(ax,DOMAIN,'#f4b5a9');draw_geom(ax,DOMAIN.intersection(area),'#b8d9ec')
            ax.plot(*DOMAIN.exterior.xy,color='#334155',lw=.8);ax.scatter(aa[:,0],aa[:,1],c='#0369a1',label='A组')
            if j:ax.scatter(bb[:,0],bb[:,1],c='#a21caf',marker='^',label='B组')
            ax.scatter([0],[0],marker='*',s=110,c='#111827',label='中心（额外1站）')
            ax.set_title(f"每组{c['m']}点 / "+('中心+A：'+f"{100*c['center_a_fraction']:.2f}%" if j==0 else f"中心+A+B：完整覆盖；旋转{180/c['m']:.0f}°"))
            ax.set(xlim=(-1950,1950),ylim=(-1950,1950),xlabel='x / m',ylabel='y / m',aspect='equal');ax.legend(fontsize=9,loc='upper right')
    fig.suptitle('最小接收半径1000 m；红色为未覆盖区域\nA组单独：三点79.18%，四点91.49%；覆盖比例不是检出概率',fontsize=13)
    fig.savefig(FIG/'coverage.png');plt.close(fig)
    ss=data['test'];vv=list(VARIANTS)[:-1];xx=np.arange(len(vv));colors=['#64748b','#0f766e','#f59e0b','#a78bfa']
    fig,axs=plt.subplots(1,2,figsize=(14,6),gridspec_kw={'width_ratios':[3,1]},layout='constrained')
    for ax,variants in zip(axs,(vv,['strong7','square_rr'])):
        x=np.arange(len(variants));bottom=np.zeros(len(x))
        for i,name in enumerate(('行走','检测','切频','清除')):
            values=[ss[v]['cost_s_per_source'][i] for v in variants];ax.bar(x,values,bottom=bottom,label=name,color=colors[i]);bottom+=values
        for i,v in enumerate(variants):ax.text(i,ss[v]['mean_s']+max(bottom)*.015,f"{ss[v]['mean_s']:.1f}",ha='center',fontsize=10)
        ax.set_xticks(x,[LABELS[v] for v in variants],rotation=30,ha='right');ax.set_ylabel('平均虚拟时间 / (秒/源)');ax.set_ylim(0,max(bottom)*1.15);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
    axs[0].set_title('共享测量方案：行走增加抵消检测节省');axs[0].legend(ncol=4,loc='upper left')
    axs[1].set_title('逐频道轮换（独立纵轴）')
    fig.suptitle('独立验证：200个相同场景配对；所有方案均完成清除',fontsize=14)
    fig.savefig(FIG/'runtime.png');plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(13,5),layout='constrained')
    for ax,key,title in zip(axs,('move_m','measures'),('每场景平均行程 / km','每场景平均检测次数')):
        values=[ss[v][key]/(1000 if key=='move_m' else 1) for v in vv]
        ax.bar(xx,values,color=['#475569','#059669','#eab308','#f97316','#059669','#eab308','#f97316'])
        ax.set_xticks(xx,[LABELS[v] for v in vv],rotation=35,ha='right');ax.set_title(title);ax.set_ylim(0,max(values)*1.15)
        for i,z in enumerate(values):ax.text(i,z+max(values)*.015,f'{z:.1f}',ha='center')
    fig.suptitle('相同固定点位：不分组 vs 先A后B vs 动态选择活动组')
    fig.savefig(FIG/'movement.png');plt.close(fig)

def main():
    raw={s:read(s+'.json') for s in ('train','test','stress')}
    assert all(valid(r) for rows in raw.values() for r in rows)
    data={s:summarize(rows) for s,rows in raw.items()};selection=read('selection.json');candidate=selection['primary_candidate']
    comparisons=[paired(raw['test'],candidate,v) for v in ('strong7',selection['same_geometry_control'])]
    gates=dict(all_valid=True,mean_gain_ge_1pct=comparisons[0]['gain_pct']>=1,ci_lower_gt_zero=comparisons[0]['gain_ci97_5_pct'][0]>0,test_p95_within_5pct=data['test'][candidate]['p95_s']<=1.05*data['test']['strong7']['p95_s'],stress_mean_within_5pct=data['stress'][candidate]['mean_s']<=1.05*data['stress']['strong7']['mean_s'])
    data.update(comparisons=comparisons,adoption_gates=gates,adopt=all(gates.values()))
    (OUT/'analysis.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    fields=['stage','variant','seed','layout','error_model','average_time_s','move_m','measure_count','switch_count','scan_count','cleared_fraction','max_inclusion_violation_m','max_negative_miss_m','rounded_time_accounting_error_s']
    with (OUT/'case_metrics.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for stage,rows in raw.items():
            for r in rows:writer.writerow(dict(stage=stage,**{k:r[k] for k in fields[1:]}))
    figures(data,read('coverage.json'))
    ss=data['test'];base=ss['strong7']['mean_s']
    table='\n'.join(f"|{LABELS[v]}|{ss[v]['mean_s']:.2f}|{100*(ss[v]['mean_s']/base-1):+.2f}%|{ss[v]['move_m']/1000:.2f}|{ss[v]['measures']:.2f}|{ss[v]['p95_s']:.2f}|{data['stress'][v]['mean_s']:.2f}|" for v in VARIANTS)
    pairs='\n'.join(f"- 主候选对{LABELS[p['reference']]}：节时率{p['gain_pct']:.2f}%，97.5%分层配对区间[{p['gain_ci97_5_pct'][0]:.2f}%, {p['gain_ci97_5_pct'][1]:.2f}%]；逐场景胜率{100*p['win_fraction']:.1f}%。" for p in comparisons)
    discoveries='\n'.join(f"|{LABELS[v]}|{ss[v]['discovered_at_center_A_B'][0]:.2f}|{ss[v]['discovered_at_center_A_B'][1]:.2f}|{ss[v]['discovered_at_center_A_B'][2]:.2f}|{ss[v]['b_used_cases']}/200|{ss[v]['group_scans'][0]:.2f}/{ss[v]['group_scans'][1]:.2f}|" for v in VARIANTS if v!='strong7')
    details='\n'.join(f"- {LABELS[v]}比同点位不分组：平均时间增加{100*(ss[v]['mean_s']/ss[v.split('_')[0]+'_pool']['mean_s']-1):.2f}%，行程增加{100*(ss[v]['move_m']/ss[v.split('_')[0]+'_pool']['move_m']-1):.2f}%，检测次数变化{ss[v]['measures']-ss[v.split('_')[0]+'_pool']['measures']:+.2f}次/场景。" for v in ('tri_stage','tri_adaptive','square_stage','square_adaptive'))
    audit=dict(formal_runs=sum(map(len,raw.values())),positive_checks=sum(r['inclusion_checks'] for rows in raw.values() for r in rows),negative_checks=sum(r['negative_checks'] for rows in raw.values() for r in rows),fallbacks=sum(r.get('negative_overlay_fallbacks',0) for rows in raw.values() for r in rows),max_positive_m=max(r['max_inclusion_violation_m'] for rows in raw.values() for r in rows),max_negative_m=max(r['max_negative_miss_m'] for rows in raw.values() for r in rows))
    data['audit']=audit
    (OUT/'analysis.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    report=f'''## 过程与结论

### 本轮结论与适用范围

四点覆盖约九成面积的几何构想成立；三点应旋转60°而非45°。但本轮实现的“限定一个活动组”和“逐频道轮换”都没有缩短任务时间，不替换当前默认模型。结论限于本轮布局、调度代理与本地合成场景，不是对所有交替点组算法的否定。

原控制器仍允许全局选下一个点、径向滑动、自动旋转和机会扫描。固定点位版本与其有多个差异，因此通过同点位pool对照单独检查分组限制。四点部分覆盖优先设计最大化的是覆盖面积，没有证明能最小化任务总时间。

### 实现中的检查与修正

1. 功能测试阶段发现：仅按闭集交集非空判断“有用点位”，可能在几何边界上重复访问同一点。增加每频道已测固定节点集合，避免无信息的重复观测；这项修正在开发、独立、压力集运行之前完成。
2. 每频道负信息独立维护。A组无信号后仍保留A组空缺，不能认定空频道；同频道补完中心+A+B才可用覆盖证据排空。
3. 另设两个对抗场景：将10个不同频道、接收半径1000 m的源都放进A组外边界空隙。五个分组版本全部通过，10个源都首次在B组发现。这是功能反例，不混入正式性能均值。
4. 几何负信息裁剪若退化为非多边形或空结果，保守回退到正测向域，不丢弃潜在源。本轮正式运行共回退{audit['fallbacks']}次，并保留计数。

### 独立验证与压力结果

开发集40场景只用于选择主候选，锁定的是**三点×2先A后B**，其开发均值314.01秒/源。下面是随后未调参的200场景结果；压力列单列30结构/误差组合。每场景8种策略配对，正式总计2160次方案运行、270个场景或结构/误差组合，不把2160当独立样本量。

|策略|独立均值 秒/源|较原策略耗时变化|平均行程 km/场景|检测 次/场景|独立P95 秒/源|压力均值 秒/源|
|---|---:|---:|---:|---:|---:|---:|
{table}

以上均为原本地合成引擎产生的虚拟时间，不是程序CPU耗时或官方成绩。全部2160次清除比例为1，并通过原评价器、正测向包含性、逐频道负信息与逐动作微秒计时核对。正信息审计{audit['positive_checks']}次、负信息审计{audit['negative_checks']}次，最大几何偏离分别为{audit['max_positive_m']:.3g} m、{audit['max_negative_m']:.3g} m。

时间按原引擎规则拆分：T=L/5+5M+S+5C+3F，其中L为总行程，M检测次数，S切频次数，C成功清除数，F失败清除数。逐动作按微秒舍入再与评价器核对；用T/N做案例等权平均。因此“多走100米”的20秒代价，需要约4次检测节省才能抵消，尚未计入切频。

![虚拟时间拆分]({(FIG/'runtime.png').as_posix()})

### 配对统计与是否采用

节时率为(对照均值−候选均值)/对照均值，正数才是改善。按20个布局/误差层分层，层内整对重采样10000次；两个预定主比较各取97.5%区间。

{pairs}

完整清除与正确性门槛通过；均值节时至少1%、区间下限大于零、独立P95退化不超过5%、压力均值退化不超过5%这四项性能门槛均未通过。其他候选的排名作为描述结果，不能在看完独立集后改称预先选中的主候选。

### 主要代价来自哪里

{details}

![行程与检测对照]({(FIG/'movement.png').as_posix()})

分组版本仍会在组内穿插已知源定位清除，并非必须测完整组才清除。但清除后即使另一组的扫描点更近，只允许当前组候选时仍可能折返。动态版每次重新计算整组增量面积/路线代价，仍限制了下一步候选；它不能充分代表未来定位绕行成本。在这些场景中，这种限制省下的检测不足以补偿增加的行走。

逐频道轮换把原本能同站完成的多频道工作拆开，频繁重复走图，即使初次按距离选组、回访强制换组，也远慢于共享扫描。因此保留“未检出频道补另一组证据”，不采用“每频道单独走一组”的默认执行方式。

### 两组实际使用量

|策略|中心首次发现 源/场景|A点首次发现 源/场景|B点首次发现 源/场景|使用过B组的场景|A/B扫描到站批次均值|
|---|---:|---:|---:|---:|---:|
{discoveries}

这里“A点首次发现”指发现位置属于A，不保证发生在第一次访问B之前；动态版可能先B后A。扫描到站批次不是不同坐标数量，逐频道轮换可能多次回到同坐标。发现计数是已清除源的首次发现位置，不包含空频道排空证据。

四点先A后B在200场景中仍有{ss['square_stage']['b_used_cases']}场景使用B组，其中{ss['square_stage']['b_used_without_B_discovery_cases']}场景没有在B组首次发现任何新源。这体现“找到大部分甚至全部实际存在的源”和“有证据证明不存在遗漏”的差别：算法不知道真值总数，未达到16个清除上界时，仍需对尚未解决的频道补足空缺证据。

只用一组提前结束，必须已解决全部频道，或已经清除题设数量上界16个源；覆盖九成面积本身不能构成终止条件。不同频道间不能转借无信号结论。

![两组几何覆盖]({(FIG/'coverage.png').as_posix()})

### 保留的思路与后续可检验方向

保留部分覆盖布局、按频道记录未覆盖域、无信号时补缺、跨频道共享到站检测。后续可把A/B当作软优先级，允许全局候选点随时竞争，按“到点行走+检测切频+预期定位绕行”选择下一步，并保留完整覆盖兜底。本轮未测试这个后续版本，不能宣称它会提高得分。自由pool对照显示解除分组限制有价值，但尚未超过当前强基线。

### 文件与复现

- `geometry_groups.py`：覆盖计算和只使用几何的半径选择。
- `group_policy.py`：分组、动态组、逐频道轮换及频道独立负信息。
- `evaluate_groups.py`：复用原引擎，真值仅在评价器中审计。
- `verify_groups.py`、`verify_holes.py`：功能检查和A组空隙反例。
- `run_experiment.py`：开发、锁定选择、独立及压力运行。
- `analyze_groups.py`：配对区间、数据导出、图表和本文结果段。
- `results/train.json`、`test.json`、`stress.json`、`case_metrics.csv`：逐运行数据；`selection.json`为开发锁定选择。
- `results/manifest_*.json`：各阶段开始前的代码/原协议哈希；`final_integrity.json`检查原代码与实验策略跨阶段不变并登记交付物。

在项目根目录的PowerShell中执行（无需独立模拟器或HTTP服务）：

```powershell
& '.venv/Scripts/python.exe' -X utf8 'output/交替点组实验/geometry_groups.py'
& '.venv/Scripts/python.exe' -X utf8 'output/交替点组实验/verify_groups.py'
& '.venv/Scripts/python.exe' -X utf8 'output/交替点组实验/verify_holes.py'
& '.venv/Scripts/python.exe' -X utf8 'output/交替点组实验/run_experiment.py' --stage train
& '.venv/Scripts/python.exe' -X utf8 'output/交替点组实验/run_experiment.py' --stage test
& '.venv/Scripts/python.exe' -X utf8 'output/交替点组实验/run_experiment.py' --stage stress
& '.venv/Scripts/python.exe' -X utf8 'output/交替点组实验/analyze_groups.py'
```

2026-09-11完成。本轮交付为方案说明、实现、原始数据与PNG可视化；未生成完整论文、PDF或Word。
'''
    path=HERE/'用户思路003与交替点组测试记录.md'
    before=path.read_text(encoding='utf-8').split('## 过程与结论')[0]
    path.write_text(before+report,encoding='utf-8')
    manifests=[read('manifest_'+s+'.json')['files'] for s in raw]
    original={p:h for p,h in manifests[0].items() if not p.replace('\\','/').startswith('output/交替点组实验/')}
    assert all(hashlib.sha256((PROJECT/p).read_bytes()).hexdigest()==h for p,h in original.items())
    common=set.intersection(*(set(m) for m in manifests))
    policy=[p for p in common if p.endswith('.py') or p.endswith('selected_config.json')]
    assert all(len({m[p] for m in manifests})==1 and hashlib.sha256((PROJECT/p).read_bytes()).hexdigest()==manifests[0][p] for p in policy)
    files=list(HERE.glob('*.py'))+[path]+list(FIG.glob('*.png'))+[OUT/(s+'.json') for s in raw]+[OUT/'selection.json',OUT/'coverage.json',OUT/'hole_checks.json',OUT/'analysis.json',OUT/'case_metrics.csv']
    integrity=dict(original_sources_unchanged=True,policy_unchanged_across_stages=True,formal_runs=audit['formal_runs'],files={str(p.relative_to(PROJECT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (OUT/'final_integrity.json').write_text(json.dumps(integrity,indent=2),encoding='utf-8')
    print(json.dumps(dict(comparisons=comparisons,gates=gates,audit=audit,test=data['test']),indent=2))

if __name__=='__main__':main()
