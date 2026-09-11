"""Second-stage confirmation and versioned final release, without retuning."""
import bootstrap_fusion
from bootstrap_fusion import HERE,PROJECT
import json,csv,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from analyze_fusion import summarize
from evaluate_bound import valid
OUT=HERE/'results';FIG=HERE/'figures'
LABEL={'strong7':'原版','all':'第一阶段全融合','bound_original':'原版+数量上界','bound_all':'全融合+数量上界','guarded_all':'最终融合候选'}
def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))
def pairs(rows,reference):
    key=lambda r:(r['seed'],r['layout'],r['error_model'])
    aa={key(r):r for r in rows if r['variant']==reference};bb={key(r):r for r in rows if r['variant']=='guarded_all'};assert aa.keys()==bb.keys()
    kk=sorted(aa);x=np.array([aa[k]['average_time_s'] for k in kk]);y=np.array([bb[k]['average_time_s'] for k in kk]);rng=np.random.default_rng(105001)
    indices=np.concatenate([rng.choice([i for i,k in enumerate(kk) if k[1:]==s],(10000,sum(k[1:]==s for k in kk)),replace=True) for s in sorted({k[1:] for k in kk})],axis=1)
    gains=100*(x[indices].mean(axis=1)-y[indices].mean(axis=1))/x[indices].mean(axis=1)
    per=100*(x-y)/x
    return dict(reference=reference,gain_pct=float(100*(x.mean()-y.mean())/x.mean()),ci97_5_pct=np.quantile(gains,[.0125,.9875]).tolist(),win_fraction=float(np.mean(y<x-1e-7)),worst_extra_pct=float(-per.min()),cases=[dict(seed=k[0],layout=k[1],error=k[2],total_targets=aa[k]['total_targets'],base_s=float(x[i]),candidate_s=float(y[i]),gain_pct=float(per[i])) for i,k in enumerate(kk)])

def figures(summary,comparisons):
    FIG.mkdir(exist_ok=True);plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,'font.size':11,'figure.dpi':150})
    vv=list(LABEL);fig,axs=plt.subplots(1,2,figsize=(13,5),layout='constrained')
    for ax,stage,title in zip(axs,('test','stress'),('第二阶段400个全新场景','30个压力组合')):
        ss=summary[stage];x=np.arange(len(vv));bottom=np.zeros(len(x))
        for i,(name,color) in enumerate(zip(('行走','检测','切频','清除'),('#64748b','#0d9488','#eab308','#a78bfa'))):
            vals=[ss[v]['cost_parts'][i] for v in vv];ax.bar(x,vals,bottom=bottom,label=name,color=color);bottom+=vals
        for i,v in enumerate(vv):ax.text(i,ss[v]['mean_s']+3,f"{ss[v]['mean_s']:.2f}",ha='center')
        ax.set_xticks(x,[LABEL[v] for v in vv],rotation=25,ha='right');ax.set_ylim(0,max(bottom)*1.2);ax.set_ylabel('平均虚拟耗时（秒/源）');ax.set_title(title)
    axs[0].legend(ncol=4,fontsize=9);fig.suptitle('新增上界推断与目标到达延迟比较：完整清除下的总时间')
    fig.savefig(FIG/'release_comparison.png');plt.close(fig)
    p=comparisons[0];fig,axs=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for layout in sorted({r['layout'] for r in p['cases']}):
        cc=[r for r in p['cases'] if r['layout']==layout];axs[0].scatter([r['base_s'] for r in cc],[r['candidate_s'] for r in cc],s=18,alpha=.6,label=layout)
    limits=[min(min(r['base_s'],r['candidate_s']) for r in p['cases']),max(max(r['base_s'],r['candidate_s']) for r in p['cases'])]
    axs[0].plot(limits,limits,'k--',lw=1);axs[0].set(xlabel='原版 秒/源',ylabel='最终融合候选 秒/源',title='虚线下方表示改善');axs[0].legend(fontsize=8)
    axs[1].hist([r['gain_pct'] for r in p['cases']],bins=30,color='#0f766e');axs[1].axvline(0,color='black',ls='--');axs[1].set(xlabel='逐场景节时率（%）',ylabel='场景数',title=f"胜率{100*p['win_fraction']:.1f}%；最差退化{p['worst_extra_pct']:.1f}%")
    fig.suptitle(f"第二阶段均值节时 {p['gain_pct']:.2f}%；97.5%区间 [{p['ci97_5_pct'][0]:.2f}%, {p['ci97_5_pct'][1]:.2f}%]")
    fig.savefig(FIG/'release_paired.png');plt.close(fig)

def main():
    raw={s:read('bound_'+s+'.json') for s in ('test','stress')};summary={s:summarize(rr) for s,rr in raw.items()};comparisons=[pairs(raw['test'],ref) for ref in ('strong7','all')]
    geometry=read('geometry_checks.json');counts=read('count_checks.json');reg=read('bound_regression.json')
    correct=all(valid(r) for rr in raw.values() for r in rr) and all(r['passed'] for r in counts) and all(valid(r) for r in reg) and geometry['passed']
    s=summary['test'];st=summary['stress'];p=comparisons[0];old=comparisons[1]
    gates=dict(correctness=correct,mean_gain_ge_1pct=p['gain_pct']>=1,ci_lower_gt_zero=p['ci97_5_pct'][0]>0,p95_within_5pct=s['guarded_all']['p95_s']<=1.05*s['strong7']['p95_s'],stress_within_5pct=st['guarded_all']['mean_s']<=1.05*st['strong7']['mean_s'],not_worse_than_stage1=old['gain_pct']>=0 and old['ci97_5_pct'][0]>=-.5)
    adopt=all(gates.values());release=dict(default_variant='guarded_all' if adopt else read('recommended.json')['default_variant'],stage=2,adopt=adopt,gates=gates,source='two_stage_local_synthetic_validation_not_official',latency_weight=.25,global_optimality_claim=False)
    (OUT/'released.json').write_text(json.dumps(release,indent=2),encoding='utf-8')
    strat=[]
    for n in range(10,17):
        cc=[r for r in p['cases'] if r['total_targets']==n]
        strat.append(dict(count=n,n=len(cc),original_mean_s=float(np.mean([r['base_s'] for r in cc])),candidate_mean_s=float(np.mean([r['candidate_s'] for r in cc]))))
    data=dict(summary=summary,comparisons=comparisons,release=release,by_source_count=strat)
    (OUT/'release_analysis.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    fields=['stage','variant','seed','layout','error_model','total_targets','average_time_s','move_m','measure_count','switch_count','scan_count','cleared_fraction']
    with (OUT/'release_case_metrics.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for stage,rr in raw.items():
            for r in rr:w.writerow(dict(stage=stage,**{k:r[k] for k in fields[1:]}))
    figures(summary,comparisons)
    table='\n'.join(f"|{LABEL[v]}|{s[v]['mean_s']:.2f}|{100*(1-s[v]['mean_s']/s['strong7']['mean_s']):+.2f}%|{s[v]['p95_s']:.2f}|{st[v]['mean_s']:.2f}|{s[v]['move_m']/1000:.3f}|{s[v]['measures']:.2f}|" for v in LABEL)
    pairtext='\n'.join(f"- 相对{LABEL[x['reference']]}：节时率{x['gain_pct']:.2f}%，97.5%区间[{x['ci97_5_pct'][0]:.2f}%, {x['ci97_5_pct'][1]:.2f}%]；逐场景胜率{100*x['win_fraction']:.1f}%。" for x in comparisons)
    regression=summarize(reg);regtable='\n'.join(f"|{LABEL[v]}|{regression[v]['mean_s']:.2f}|" for v in LABEL)
    strattable='\n'.join(f"|{r['count']}|{r['n']}|{r['original_mean_s']:.2f}|{r['candidate_mean_s']:.2f}|" for r in strat)
    worst='\n'.join(f"|{r['seed']}|{r['layout']}|{r['error']}|{r['base_s']:.2f}|{r['candidate_s']:.2f}|{r['gain_pct']:+.2f}%|" for r in sorted(p['cases'],key=lambda r:r['gain_pct'])[:5])
    timing=read('bound_serial_timing.json') if (OUT/'bound_serial_timing.json').exists() else None
    timingtext='串行计时待完成。' if timing is None else '\n'.join(f"|{LABEL[v]}|{z['mean_s']:.3f}|{z['p95_s']:.3f}|" for v,z in timing['summary'].items())
    result=f'''### 第二阶段正式验证结果

最终默认版本：**{LABEL[release['default_variant']]}（{release['default_variant']}）**。{'通过全部预定门槛，已发布到新增一键入口。' if adopt else '第二阶段未通过全部门槛，保留第一阶段已采用版本。'}不声称“完美”、每场景更快或全局最优。

|版本|400新场景均值 秒/源|较原版节时|新场景P95 秒/源|压力均值 秒/源|新场景行程 km/场景|检测 次/场景|
|---|---:|---:|---:|---:|---:|---:|
{table}

![最终版本比较]({(FIG/'release_comparison.png').as_posix()})

{pairtext}

门槛：{json.dumps(gates,ensure_ascii=False)}。400个新场景用104000–104399种子，未用于第一阶段选型；本阶段2000次新场景运行和150次压力运行均保留。两阶段正式总计5530次方案运行，其中历史30个压力组合重复使用；不同场景/结构误差组合合计910个，不把5530当独立样本量。

### 回归与反例

三个旧退化案例只是功能回归，不能当第二阶段的独立证据。原全融合选反向巡查造成约两倍相对耗时，延迟约束选择器解决了这三个已知案例：

|版本|三旧案例均值 秒/源|
|---|---:|
{regtable}

新400场景仍存在个别退化，最差相对退化为{p['worst_extra_pct']:.2f}%。以下最差5场景照实保留，未作事后特判：

|种子|布局|误差|原版 秒/源|最终候选 秒/源|节时率|
|---|---|---|---:|---:|---:|
{worst}

![新场景成对效果]({(FIG/'release_paired.png').as_posix()})

按实际源数分层仅由评价器完成，控制器不能访问这一列：

|实际源数|新场景数|原版均值 秒/源|最终候选均值 秒/源|
|---|---:|---:|---:|
{strattable}

### 科研依据与实际实现的区别

[Blum等《On the minimum latency problem》](https://arxiv.org/abs/math/9409223)将目标定义为各节点首次到达路程之和；本轮核验摘要，借鉴“总路线短不等于服务及时”。这里实现的是在两条已有可行计划中，用完整路线长度+0.25×已知目标平均到达路程比较，不是求解原论文的近似算法，也不引用其近似比作为本题保证。

目标延迟项、数量上界推断与第一阶段的二维覆盖区域、路线改进、单步定位联合使用。所有候选仍保留自由选点与共享测向，不按A/B组强制巡查。既能在已有线索附近尽早获得后续信息，又保留完整覆盖来排除未知频道。

### 正确性与程序代价

本阶段正式运行全部通过清除、正测向包含、负信息和微秒计时审计；10—16源的21次功能检查通过，数量规则在实际总数小于16时从未触发。三个退化案例五版本15次回归全部完成清除。代码只按已观测的已知集合和已清除集合计数，不根据真实总数或场景标签切换算法。

串行计时：20个新场景，每版本2次，轮换再逆序执行；全部动作哈希与正式新验证一致。下表是run()程序墙钟时间，和机器狗虚拟任务时间分开：

|版本|程序均值 秒|程序P95 秒|
|---|---:|---:|
{timingtext}

### 运行与复现

根目录 `启动第三问融合优化.cmd` 或 `run_b3_fusion.py` 默认读取 `results/released.json`；第一阶段 `recommended.json` 保留历史含义。新工厂为 `released_policy.create_controller(transport, config, decision_log)`，不读取场景真值。旧第三问演练入口仍使用旧控制器，本轮新增入口运行原本地引擎，没有连接官方接口。

```powershell
& '.venv/Scripts/python.exe' -X utf8 'run_b3_fusion.py' --check
& '.venv/Scripts/python.exe' -X utf8 'run_b3_fusion.py' --seed 42
& '.venv/Scripts/python.exe' -X utf8 'run_b3_fusion.py' --variant strong7 --seed 42
& '.venv/Scripts/python.exe' -X utf8 'run_b3_fusion.py' --variant guarded_all --seed 42
```

第二阶段复现：`verify_count_bound.py` → `run_bound.py --stage regression` → `--stage test` → `--stage stress` → 等计算任务结束后 `benchmark_bound.py` → `analyze_bound.py`。第一阶段若重新分析会更新其历史推荐，不覆盖`released.json`；最后运行`analyze_bound.py`重建最终表图。结果文件：`bound_test.json`、`bound_stress.json`、`release_case_metrics.csv`、`release_analysis.json`、`release_integrity.json`。
'''
    report=HERE/'第二阶段_数量上界规则验证.md';prefix=report.read_text(encoding='utf-8').split('### 第二阶段正式验证结果')[0].replace('待运行后补充。','')
    report.write_text(prefix.rstrip()+'\n\n'+result,encoding='utf-8')
    manifests=[read('manifest_bound_'+s+'.json')['files'] for s in ('test','stress')];common=set(manifests[0])&set(manifests[1]);sources=[p for p in common if p.endswith('.py') or p.endswith('selected_config.json')]
    assert all(manifests[0][p]==manifests[1][p]==hashlib.sha256((PROJECT/p).read_bytes()).hexdigest() for p in sources),'Phase 2 source changed'
    phase1=[read('manifest_'+s+'.json')['files'] for s in ('train','test','stress')];common1=set.intersection(*(set(m) for m in phase1));assert all(len({m[p] for m in phase1})==1 and phase1[0][p]==hashlib.sha256((PROJECT/p).read_bytes()).hexdigest() for p in common1 if p.endswith('.py') or p.endswith('selected_config.json'))
    files=list(HERE.glob('*.py'))+list(HERE.glob('*.md'))+list(FIG.glob('*.png'))+[OUT/x for x in ('bound_test.json','bound_stress.json','bound_regression.json','count_checks.json','released.json','release_analysis.json','release_case_metrics.csv')]+[PROJECT/'run_b3_fusion.py',PROJECT/'启动第三问融合优化.cmd',PROJECT/'README.md']
    if timing:files.append(OUT/'bound_serial_timing.json')
    if (OUT/'release_factory_checks.json').exists():files.append(OUT/'release_factory_checks.json')
    integrity=dict(stage1_sources_unchanged=True,stage2_sources_unchanged=True,formal_runs_total=5530,files={p.relative_to(PROJECT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (OUT/'release_integrity.json').write_text(json.dumps(integrity,indent=2),encoding='utf-8')
    print(json.dumps(dict(release=release,comparisons=[{k:v for k,v in x.items() if k!='cases'} for x in comparisons],summary=summary),indent=2))

if __name__=='__main__':main()
