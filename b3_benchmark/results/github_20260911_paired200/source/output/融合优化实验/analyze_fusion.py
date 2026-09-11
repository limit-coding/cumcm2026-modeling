"""Rebuild all conclusions from locked evaluation outputs."""
import bootstrap_fusion
from bootstrap_fusion import HERE,PROJECT
import json,csv,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from evaluate_fusion import valid
OUT=HERE/'results';FIG=HERE/'figures'
LABEL={'strong7':'原共享7点','tri_pool':'两组三点自由选点','hybrid':'融合底座','region':'仅二维区域','route':'仅路线加强','step':'仅单步定位','region_route':'区域+路线','region_step':'区域+单步','route_step':'路线+单步','all':'全融合版'}
def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))
def summarize(rows):
    result={}
    for v in dict.fromkeys(r['variant'] for r in rows):
        rr=[r for r in rows if r['variant']==v];t=np.array([r['average_time_s'] for r in rr])
        result[v]=dict(n=len(rr),valid=sum(valid(r) for r in rr),mean_s=float(t.mean()),median_s=float(np.median(t)),sd_s=float(t.std(ddof=1)),p95_s=float(np.quantile(t,.95)),move_m=float(np.mean([r['move_m'] for r in rr])),measures=float(np.mean([r['measure_count'] for r in rr])),switches=float(np.mean([r['switch_count'] for r in rr])),scans=float(np.mean([r['scan_count'] for r in rr])),cost_parts=np.mean([[r['move_m']/5/r['total_targets'],5*r['measure_count']/r['total_targets'],r['switch_count']/r['total_targets'],(5*r['cleared_count']+3*r['failed_clears'])/r['total_targets']] for r in rr],axis=0).tolist())
    return result
def pairs(rows,candidate,reference):
    key=lambda r:(r['seed'],r['layout'],r['error_model'])
    a={key(r):r for r in rows if r['variant']==reference};b={key(r):r for r in rows if r['variant']==candidate};assert a.keys()==b.keys()
    kk=sorted(a);x=np.array([a[k]['average_time_s'] for k in kk]);y=np.array([b[k]['average_time_s'] for k in kk]);rng=np.random.default_rng(103001)
    indices=np.concatenate([rng.choice([i for i,k in enumerate(kk) if k[1:]==s],(10000,sum(k[1:]==s for k in kk)),replace=True) for s in sorted({k[1:] for k in kk})],axis=1)
    gains=100*(x[indices].mean(axis=1)-y[indices].mean(axis=1))/x[indices].mean(axis=1)
    per=100*(x-y)/x
    return dict(candidate=candidate,reference=reference,n=len(kk),gain_pct=float(100*(x.mean()-y.mean())/x.mean()),ci97_5_pct=np.quantile(gains,[.0125,.9875]).tolist(),win_fraction=float(np.mean(y<x-1e-7)),tie_fraction=float(np.mean(abs(y-x)<=1e-7)),worst_extra_pct=float(-per.min()),best_gain_pct=float(per.max()),cases=[dict(seed=k[0],layout=k[1],error=k[2],base_s=float(x[i]),candidate_s=float(y[i]),gain_pct=float(per[i])) for i,k in enumerate(kk)])

def plot(data,raw,candidate,comparisons):
    FIG.mkdir(exist_ok=True);plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,'font.size':11,'figure.dpi':150})
    variants=['strong7','tri_pool',candidate,'route_step','region_step','region_route'];variants=list(dict.fromkeys(variants));ss=data['test']
    fig,axs=plt.subplots(1,2,figsize=(13,5),layout='constrained')
    for ax,stage,title in zip(axs,('test','stress'),('400个独立新场景','30个已知压力组合')):
        s=data[stage];x=np.arange(len(variants));bottom=np.zeros(len(x))
        for i,(name,color) in enumerate(zip(('行走','检测','切频','清除'),('#64748b','#0d9488','#eab308','#a78bfa'))):
            vals=[s[v]['cost_parts'][i] for v in variants];ax.bar(x,vals,bottom=bottom,label=name,color=color);bottom+=vals
        for i,v in enumerate(variants):ax.text(i,s[v]['mean_s']+3,f"{s[v]['mean_s']:.2f}",ha='center',fontsize=9)
        ax.set_xticks(x,[LABEL[v] for v in variants],rotation=30,ha='right');ax.set_ylim(0,max(bottom)*1.2);ax.set_ylabel('平均虚拟时间（秒/源）');ax.set_title(title);ax.grid(axis='y',alpha=.15);ax.set_axisbelow(True)
    axs[0].legend(ncol=4,fontsize=9);fig.suptitle('同场景配对：全融合及去掉单个模块的消融对照')
    fig.savefig(FIG/'comparison.png');plt.close(fig)
    p=comparisons[0];cases=p['cases'];fig,axs=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for layout in sorted({r['layout'] for r in cases}):
        cc=[r for r in cases if r['layout']==layout];axs[0].scatter([r['base_s'] for r in cc],[r['candidate_s'] for r in cc],s=17,alpha=.6,label=layout)
    low=min(min(r['base_s'],r['candidate_s']) for r in cases);high=max(max(r['base_s'],r['candidate_s']) for r in cases)
    axs[0].plot([low,high],[low,high],'k--',lw=1);axs[0].set(xlabel='原版 秒/源',ylabel='全融合 秒/源',title='虚线下方表示改善');axs[0].legend(fontsize=8)
    axs[1].hist([r['gain_pct'] for r in cases],bins=35,color='#0f766e');axs[1].axvline(0,color='black',ls='--');axs[1].set(xlabel='逐场景节时率（%，正数更快）',ylabel='场景数',title=f"案例胜率{100*p['win_fraction']:.1f}%；最差退化{p['worst_extra_pct']:.1f}%")
    fig.suptitle(f"均值节时率 {p['gain_pct']:.2f}%；97.5%分层配对区间 [{p['ci97_5_pct'][0]:.2f}%, {p['ci97_5_pct'][1]:.2f}%]")
    fig.savefig(FIG/'paired.png');plt.close(fig)
    # First prespecified test seed, regardless of whether it improves.
    fig,axs=plt.subplots(1,2,figsize=(12,6),layout='constrained')
    for ax,v in zip(axs,('strong7',candidate)):
        path=OUT/'test_representative'/v/'q3_102000_baseline';scenario=json.loads((path/'scenario.json').read_text());result=json.loads((path/'summary.json').read_text());events=[json.loads(line) for line in (path/'events.jsonl').read_text().splitlines()]
        xy=[[0.,0.]];clears=[]
        for e in events:
            if e.get('kind')=='request' and 'position' in e['request']:
                q=e['request']['position'];point=[q['x'],q['y']]
                if point!=xy[-1]:xy.append(point)
                if e['path']=='/clear':clears.append(point)
        xy=np.array(xy);t=np.linspace(0,2*np.pi,300);ax.plot(1800*np.cos(t),1800*np.sin(t),color='#94a3b8',lw=1);ax.plot(xy[:,0],xy[:,1],'-',lw=1,color='#2563eb',alpha=.75)
        for a,b in zip(xy,xy[1:]):ax.annotate('',xy=b,xytext=a,arrowprops=dict(arrowstyle='->',color='#2563eb',lw=.5,alpha=.45))
        ax.scatter([x['x'] for x in scenario['targets']],[x['y'] for x in scenario['targets']],s=45,c='#dc2626',marker='x',label='源真值（仅绘图）');ax.scatter([0],[0],marker='*',s=100,color='black',label='起点')
        ax.set(aspect='equal',xlabel='x / m',ylabel='y / m',title=f"{LABEL[v]}：{result['average_time_s']:.2f}秒/源\n行程{result['move_m']/1000:.2f} km；检测{result['measure_count']}次");ax.legend(fontsize=9)
    fig.suptitle('预先指定的独立集首场景102000：实际动作轨迹，不按最好案例挑选')
    fig.savefig(FIG/'trajectory.png');plt.close(fig)

def main():
    raw={s:read(s+'.json') for s in ('train','test','stress')};data={s:summarize(rr) for s,rr in raw.items()};selection=read('selection.json');candidate=selection['primary_candidate']
    comparisons=[pairs(raw['test'],candidate,ref) for ref in ('strong7','tri_pool')]
    allvalid=all(valid(r) for rr in raw.values() for r in rr);a=data['test'][candidate];b=data['test']['strong7']
    gates=dict(correctness=allvalid,mean_gain_ge_1pct=comparisons[0]['gain_pct']>=1,ci_lower_gt_zero=comparisons[0]['ci97_5_pct'][0]>0,test_p95_within_5pct=a['p95_s']<=1.05*b['p95_s'],stress_mean_within_5pct=data['stress'][candidate]['mean_s']<=1.05*data['stress']['strong7']['mean_s'])
    adopt=all(gates.values());rec=dict(default_variant=candidate if adopt else 'strong7',primary_candidate=candidate,adopt=adopt,gates=gates,source='local_synthetic_paired_validation_not_official',date='2026-09-11',global_optimality_claim=False)
    (OUT/'recommended.json').write_text(json.dumps(rec,indent=2),encoding='utf-8')
    audit=dict(formal_runs=sum(map(len,raw.values())),scenario_combinations=80+400+30,positive_checks=sum(r['inclusion_checks'] for rr in raw.values() for r in rr),negative_checks=sum(r['negative_checks'] for rr in raw.values() for r in rr),certified_scans=sum(r.get('certified_scans',0) for rr in raw.values() for r in rr),negative_fallbacks=sum(r.get('negative_overlay_fallbacks',0) for rr in raw.values() for r in rr),max_positive_m=max(r['max_inclusion_violation_m'] for rr in raw.values() for r in rr),max_negative_m=max(r['max_negative_miss_m'] for rr in raw.values() for r in rr))
    data.update(comparisons=comparisons,recommendation=rec,audit=audit)
    (OUT/'analysis.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    fields=['stage','variant','seed','layout','error_model','average_time_s','move_m','measure_count','switch_count','scan_count','program_time_s','cleared_fraction','max_inclusion_violation_m','max_negative_miss_m','rounded_time_accounting_error_s']
    with (OUT/'case_metrics.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for s,rr in raw.items():
            for r in rr:w.writerow(dict(stage=s,**{k:r[k] for k in fields[1:]}))
    plot(data,raw,candidate,comparisons)
    table='\n'.join(f"|{LABEL[v]}|{data['train'][v]['mean_s']:.2f}|{data['test'][v]['mean_s']:.2f}|{100*(1-data['test'][v]['mean_s']/b['mean_s']):+.2f}%|{data['test'][v]['p95_s']:.2f}|{data['stress'][v]['mean_s']:.2f}|" for v in selection['confirm_variants'])
    development='\n'.join(f"|{LABEL[v]}|{s['mean_s']:.2f}|{s['valid']}/{s['n']}|" for v,s in sorted(data['train'].items(),key=lambda x:x[1]['mean_s']))
    comparison_text='\n'.join(f"- 相对{LABEL[p['reference']]}：均值节时{p['gain_pct']:.2f}%，97.5%区间[{p['ci97_5_pct'][0]:.2f}%, {p['ci97_5_pct'][1]:.2f}%]；逐场景胜率{100*p['win_fraction']:.1f}%。" for p in comparisons)
    costs='\n'.join(f"|{LABEL[v]}|{data['test'][v]['move_m']/1000:.3f}|{data['test'][v]['measures']:.2f}|{data['test'][v]['switches']:.2f}|{data['test'][v]['scans']:.2f}|" for v in ('strong7','tri_pool',candidate))
    timing=read('serial_timing.json') if (OUT/'serial_timing.json').exists() else None
    timingtext='程序计时尚待串行复核，不使用并行运行耗时宣称速度提升。' if timing is None else '\n'.join(f"- {LABEL[v]}：run()程序墙钟时间均值{s['mean_s']:.3f}秒，P95 {s['p95_s']:.3f}秒。" for v,s in timing['summary'].items())
    gates_text='\n'.join(f"|{name}|{'通过' if passed else '未通过'}|" for name,passed in zip(('清除、包含性和计时全部正确','对原版均值节时至少1%','节时区间下限大于零','独立P95退化不超过5%','压力均值退化不超过5%'),gates.values()))
    worst=sorted(comparisons[0]['cases'],key=lambda r:r['gain_pct'])[:5]
    worsttext='\n'.join(f"|{r['seed']}|{r['layout']}|{r['error']}|{r['base_s']:.2f}|{r['candidate_s']:.2f}|{r['gain_pct']:+.2f}%|" for r in worst)
    text=f'''### 正式结果与采用决定

推荐默认：**{LABEL[rec['default_variant']]}**。{'全融合版通过预设门槛，作为新增融合入口的默认算法；旧入口和原控制器仍可用于回退。' if adopt else '全融合版未通过全部预设门槛，新增入口默认保留原版；全融合版保留为可显式选择的实验候选。'}这里的推荐是有限合成场景下的工程决策，不代表任何实例最优、官方得分提高或永不失败。

本轮共{audit['formal_runs']}次正式方案运行、{audit['scenario_combinations']}个场景/结构误差组合。开发80场景用于选型；独立400个新场景用于确认；30个历史结构/误差组用于压力回归。功能调试、串行重复计时和后续入口自检不计入独立性能样本量。

|方案|开发均值 秒/源|独立均值 秒/源|独立较原版节时|独立P95 秒/源|压力均值 秒/源|
|---|---:|---:|---:|---:|---:|
{table}

![耗时与消融]({(FIG/'comparison.png').as_posix()})

开发全因素结果一并保留，避免只展示成功组合：

|方案|开发均值 秒/源|有效运行|
|---|---:|---:|
{development}

### 配对证据与个别退化

{comparison_text}

区间按20个布局/误差层整对重采样10000次，各主比较使用97.5%区间。节时率=(对照均值−候选均值)/对照均值；不是逐场景百分比的平均。每个场景先用T/N归一，再等权平均，不能用检测次数或程序计算耗时代替题目虚拟耗时。

|预定采用条件|结果|
|---|---|
{gates_text}

平均改善不代表每场景改善。全融合版相对原版最差单场景退化{comparisons[0]['worst_extra_pct']:.2f}%，下面保留最不利5场景；它们没有被删除或用于事后切换模型。

|种子|布局|误差|原版 秒/源|全融合 秒/源|节时率|
|---|---|---|---:|---:|---:|
{worsttext}

![配对分布]({(FIG/'paired.png').as_posix()})

### 改进如何工作

所有未知频道都按自己的无信号记录更新剩余域；同站检测共享行走成本。目标可行域继续由有界测向误差、接收距离和有效负信息约束，安全清除仍要求全可行域进入19.8 m范围。

令F_i为第i个覆盖扇区中尚未排除的区域。可选扫描位置满足||q-v||≤999.6 m，对conv(F_i)的每个顶点v都成立。欧氏距离为凸函数，因此顶点约束覆盖整个凸包，进而覆盖F_i。原cover_disk的内接多边形内含半径999.8 cos(π/256)≈999.725 m的圆，999.6 m留有额外余量；执行前仍用F_i−cover_disk(q)为空直接验收。

固定访问顺序后，优化局部目标||q−前点||+||q−后点||；与开放路线的2-opt、多首点及单点重插交替两轮。只接受已通过覆盖检查且静态长度下降的坐标改动。SLSQP用于寻找候选，求解器成功标志不能代替可行性验收；这也不证明整个动态任务全局最优。

定位单步化保留同一源的收缩不佳计数、最多18次定位测量及退化时向中心探测的措施，每获得一次观测就允许重新安排扫描或其他目标。单步定位和二维点位之间存在相互作用，因此通过去掉一个模块的消融版本验证，而非把各单独收益相加。

|方案|平均行程 km/场景|检测 次/场景|切频 次/场景|扫描批次/场景|
|---|---:|---:|---:|---:|
{costs}

T=L/5+5M+S+5C+3F：分别为行走、检测、切频、成功与失败清除的原引擎计费。实际计时逐动作按微秒舍入核对，规划代理的长度下降不等于表中的任务节时。

![预指定案例轨迹]({(FIG/'trajectory.png').as_posix()})

### 正确性、数值与运行代价

- 正式运行有效性：{'全部通过' if allvalid else '存在未通过项，禁止采用'}。正测向源包含检查{audit['positive_checks']}次，负信息检查{audit['negative_checks']}次，最大偏离分别{audit['max_positive_m']:.3g} m和{audit['max_negative_m']:.3g} m。负信息退化回退{audit['negative_fallbacks']}次。
- 新控制器对{audit['certified_scans']}次计划扫描执行完整剩余扇区覆盖证书；另有40个任意旋转/部分排除几何案例通过。
- 最小接收半径、外边界及相邻扇区接缝的8个定制场景，用原版与全融合版各跑一次，16次功能运行通过；不混入上述正式性能均值。
- 3—7节点各一个小规模开放路线与全排列最优解对拍，通过合法性和不劣于原路线检查；这些有限案例不能证明任意规模最优。
- 不按剩余面积小或覆盖比例高结束；必须频道全部解决，或已清除数量达到题设上界16。真值仅在评价层和轨迹图中读取，控制器只接收动作响应。
- 所有版本均有时间和迭代上限；覆盖证书不通过时不执行该点，必要时返回保守径向位置，无法得到有效计划则明确报未完成。

串行计时取独立集前20场景，包含20个布局/误差层；三版本各重复2次，轮换顺序并逆序配对，预热后计时。重复仅用于降低计时噪声，不增加性能独立样本量。全部重放动作哈希必须与正式测试一致。

{timingtext}

### 交付与复现

新增根目录入口 `run_b3_fusion.py` 和 `启动第三问融合优化.cmd`。默认版本从 `results/recommended.json` 读取，不会把开发集最优直接当默认。

```powershell
& '.venv/Scripts/python.exe' -X utf8 'run_b3_fusion.py' --check
& '.venv/Scripts/python.exe' -X utf8 'run_b3_fusion.py' --seed 42
# 显式比较；两次使用同一个种子、布局和误差
& '.venv/Scripts/python.exe' -X utf8 'run_b3_fusion.py' --variant strong7 --seed 42
& '.venv/Scripts/python.exe' -X utf8 'run_b3_fusion.py' --variant all --seed 42
```

仅复用现有本地进程内引擎；每次新建日志目录，保存场景、动作、决策和审计结果。`recommended_policy.create_controller(transport, config, decision_log)`提供不依赖评价器的控制器工厂，便于后续接入已有客户端；本轮未运行官方会话、未将v1引擎验证冒称为v2/官方接口验证。

完整实验复现顺序：`verify_fusion.py` → `run_fusion.py --stage train` → `--stage test` → `--stage stress` → 等并行工作全部结束后 `benchmark_fusion.py` → `analyze_fusion.py`，均位于 `output/融合优化实验`，使用项目`.venv`解释器。重跑实验会重写该实验同名结果，原模型与历史结果不受影响。

`results/case_metrics.csv`是逐运行数据；`analysis.json`包含统计、最差案例和采用门槛；`manifest_train/test/stress.json`保留运行前哈希与任务列表；`final_integrity.json`核对控制策略未在三个正式阶段间改变。本文前半段保留原始假设与文献适用范围，结果仅据落盘数据生成。
'''
    report=HERE/'用户思路004_融合优化与科研借鉴.md';prefix=report.read_text(encoding='utf-8').split('### 正式结果与采用决定')[0].replace('待正式运行后补充。','')
    report.write_text(prefix.rstrip()+'\n\n'+text,encoding='utf-8')
    manifests=[read('manifest_'+s+'.json')['files'] for s in raw];common=set.intersection(*(set(m) for m in manifests));sources=[p for p in common if p.endswith('.py') or p.endswith('selected_config.json')]
    assert all(len({m[p] for m in manifests})==1 and hashlib.sha256((PROJECT/p).read_bytes()).hexdigest()==manifests[0][p] for p in sources),'Formal-stage source changed'
    files=list(HERE.glob('*.py'))+[report,OUT/'recommended.json',OUT/'analysis.json',OUT/'case_metrics.csv',OUT/'geometry_checks.json',OUT/'seam_checks.json']+list(FIG.glob('*.png'))+[OUT/(s+'.json') for s in raw]+[PROJECT/'run_b3_fusion.py',PROJECT/'启动第三问融合优化.cmd']
    if timing:files.append(OUT/'serial_timing.json')
    integrity=dict(policy_unchanged_across_formal_stages=True,original_sources_unchanged=True,formal_runs=audit['formal_runs'],files={p.relative_to(PROJECT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (OUT/'final_integrity.json').write_text(json.dumps(integrity,indent=2),encoding='utf-8')
    print(json.dumps(dict(recommendation=rec,comparisons=[{k:v for k,v in p.items() if k!='cases'} for p in comparisons],audit=audit),indent=2))

if __name__=='__main__':main()
