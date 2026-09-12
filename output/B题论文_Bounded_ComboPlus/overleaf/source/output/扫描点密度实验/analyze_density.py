import bootstrap_density
from bootstrap_density import HERE,PROJECT
import csv,json,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from density import VARIANTS,safe_bounds,functions
from compare import valid

NAMES={'base7':'原7点','common8':'8点·同区间','common9':'9点·同区间','free8':'8点·扩区间','free9':'9点·扩区间'}
STAGES={'train':'开发集','test':'独立集','stress':'压力集'}

def key(r):return r['seed'],r['error_model']
def average(rows,name):return float(np.mean([r[name] for r in rows]))

def main():
    out=HERE/'results';figdir=HERE/'figures';figdir.mkdir(exist_ok=True)
    data={s:json.loads((out/f'{s}.json').read_text()) for s in STAGES}
    selected=json.loads((out/'selection.json').read_text())['primary_candidate']
    rng=np.random.default_rng(73101);summary=[];pairs=[]
    for stage,rows in data.items():
        base={key(r):r for r in rows if r['variant']=='base7'}
        for variant in VARIANTS:
            rr=sorted([r for r in rows if r['variant']==variant],key=key)
            aa=np.array([r['average_time_s'] for r in rr]);bb=np.array([base[key(r)]['average_time_s'] for r in rr]);diff=aa-bb
            legs=[x for r in rr for x in r['direct_clear_scan_distances_m']]
            st=dict(stage=stage,variant=variant,n=len(rr),valid=sum(valid(r) for r in rr),
              mean_s=float(aa.mean()),sd_s=float(aa.std(ddof=1)),median_s=float(np.median(aa)),p95_s=float(np.quantile(aa,.95)),
              gain_pct=float((1-aa.mean()/bb.mean())*100),delta_s=float(diff.mean()),wins=int(np.sum(diff< -1e-6)),
              losses=int(np.sum(diff>1e-6)),mean_total_s=average(rr,'virtual_time_s'),mean_move_m=average(rr,'move_m'),
              mean_scan_count=average(rr,'scan_count'),mean_measure_count=average(rr,'measure_count'),
              mean_switch_count=average(rr,'switch_count'),mean_failed_clears=average(rr,'failed_clears'),
              direct_clear_scan_leg_count=len(legs),direct_clear_scan_mean_m=float(np.mean(legs)) if legs else None,
              phase_move_m={p:float(np.mean([r['phase_move_m'][p] for r in rr])) for p in ('scan','localize','share','other')},
              costs_per_source={c:float(np.mean([r['cost_seconds'][c]/r['total_targets'] for r in rr])) for c in ('move','measure','switch','optical','laser')})
            for r,d in zip(rr,diff):pairs.append(dict(stage=stage,variant=variant,seed=r['seed'],layout=r['layout'],error_model=r['error_model'],delta_s=float(d)))
            if stage=='test':
                strata={}
                for i,r in enumerate(rr):strata.setdefault((r['layout'],r['error_model']),[]).append(i)
                indices=np.hstack([rng.choice(ids,size=(10000,len(ids)),replace=True) for ids in strata.values()])
                gains=(1-aa[indices].mean(axis=1)/bb[indices].mean(axis=1))*100
                st['gain95_pct']=np.quantile(gains,[.025,.975]).tolist()
            summary.append(st)
    lookup={(s['stage'],s['variant']):s for s in summary}
    primary=lookup['test',selected];stress=lookup['stress',selected]
    checks=dict(all_runs_valid=all(valid(r) for rows in data.values() for r in rows),
       mean_gain_at_least_1pct=primary['gain_pct']>=1,positive_lower95=primary['gain95_pct'][0]>0,
       test_p95_within_5pct=primary['p95_s']<=1.05*lookup['test','base7']['p95_s'],
       stress_mean_within_5pct=stress['mean_s']<=1.05*lookup['stress','base7']['mean_s'])
    # Only primary candidate gates default adoption; other intervals are exploratory.
    adopted=all(checks.values())
    result=dict(primary=selected,adoption_checks=checks,passes_prespecified_gate=adopted,summary=summary)
    (out/'analysis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    for name,rows in [('paired_differences',pairs),('summary',[{k:v for k,v in s.items() if not isinstance(v,(dict,list))} for s in summary])]:
        with (out/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,
                         'axes.spines.top':False,'axes.spines.right':False,'font.size':10})
    colors=['#455F77','#75BFA8','#B6D1A1','#49A0AD','#E9A85F']
    fig,axs=plt.subplots(2,2,figsize=(13.5,9),layout='constrained')
    labels=[NAMES[v] for v in VARIANTS];test=[lookup['test',v] for v in VARIANTS]
    ax=axs[0,0];bars=ax.bar(labels,[r['mean_s'] for r in test],color=colors)
    for b,r in zip(bars,test):ax.text(b.get_x()+b.get_width()/2,b.get_height()+2,f'{r["mean_s"]:.2f}',ha='center')
    ax.set_ylim(0,max(r['mean_s'] for r in test)*1.16);ax.set_ylabel('完整任务 T/N / 秒每源');ax.set_title('独立200场景：整场耗时')
    ax=axs[0,1];bottom=np.zeros(5)
    for c,label,color in [('move','移动','#455F77'),('measure','检测','#E9A85F'),('switch','切频','#49A0AD'),('optical','光学清除','#9DAF8C'),('laser','激光清除','#BF7E72')]:
        values=np.array([s['costs_per_source'][c] for s in test]);ax.bar(labels,values,bottom=bottom,label=label,color=color);bottom+=values
    ax.legend(ncol=3,frameon=False);ax.set_ylim(0,max(bottom)*1.22);ax.set_title('收益必须覆盖新增检测成本');ax.set_ylabel('成本 / 秒每源')
    ax=axs[1,0]
    for v,c in zip(list(VARIANTS)[1:],colors[1:]):
        yy=[lookup[s,v]['gain_pct'] for s in STAGES];ax.plot(list(STAGES.values()),yy,marker='o',color=c,label=NAMES[v])
    ax.axhline(0,c='#455F77',ls='--');ax.set_ylabel('相对7点耗时降低 / %');ax.set_title('正值为改进，负值为退化');ax.legend(frameon=False,ncol=2)
    ax=axs[1,1]
    rows=[r for r in pairs if r['stage']=='test' and r['variant']==selected]
    ax.scatter([r['seed']-72000 for r in rows],[r['delta_s'] for r in rows],s=13,alpha=.7,color=colors[list(VARIANTS).index(selected)])
    ax.axhline(0,c='#455F77',ls='--');ax.set_xlabel('独立场景编号');ax.set_ylabel('候选 − 原7点 / 秒每源');ax.set_title(f'主候选 {NAMES[selected]}：保留全部胜负样本')
    for ax in axs.flat:ax.grid(axis='y',alpha=.15);ax.tick_params(axis='x',labelsize=9)
    fig.suptitle('用户假设001：更多扫描点能否减少慢速行走造成的整场耗时？',fontsize=15)
    fig.savefig(figdir/'扫描点密度对比.png',dpi=180);fig.savefig(figdir/'扫描点密度对比.svg');plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(13.5,4.5),layout='constrained')
    theta=np.linspace(0,2*np.pi,400)
    for ax,v in zip(axs,('base7','free8','free9')):
        n,free=VARIANTS[v];lo,hi=safe_bounds(n) if free else (1125,1725)
        q=functions(n,free)[0](1125,0)
        ax.plot(1800*np.cos(theta),1800*np.sin(theta),c='#455F77',lw=1)
        ax.scatter([0],[0],marker='*',s=90,c='#E9A85F')
        for xy in q:
            e=xy/np.linalg.norm(xy);ax.plot([lo*e[0],hi*e[0]],[lo*e[1],hi*e[1]],lw=5,c='#49A0AD')
            ax.scatter(*xy,s=20,c='#455F77')
        ax.set_title(f'{NAMES[v]}\n安全滑动 {lo:.1f}–{hi:.1f} m');ax.set_aspect('equal');ax.set_xlabel('x / m');ax.set_ylabel('y / m')
    fig.suptitle('候选覆盖框架：线段是允许滑动位置，不是必须走完的路线',fontsize=14)
    fig.savefig(figdir/'安全滑动范围.png',dpi=180);plt.close(fig)
    # Fixed-trajectory sensitivity, not a reoptimized policy under another speed.
    sensitivity=[]
    for speed in (2,3,5,8,10):
        for v in VARIANTS:
            rr=[r for r in data['test'] if r['variant']==v]
            value=float(np.mean([(r['move_m']/speed+sum(t for c,t in r['cost_seconds'].items() if c!='move'))/r['total_targets'] for r in rr]))
            sensitivity.append(dict(speed_m_s=speed,variant=v,fixed_trace_s_per_source=value))
    (out/'fixed_trace_speed_sensitivity.json').write_text(json.dumps(sensitivity,indent=2),encoding='utf-8')
    base=lookup['test','base7']
    lines=['## 测试过程与结论','',
       '正式测试完成。几何端点覆盖检查全部通过；7点适配器与原控制器在6个场景上的动作哈希、虚拟时间完全一致。开发200次、独立1000次、压力150次，共1350次完整任务运行。',
       f'开发集锁定的主候选为 **{NAMES[selected]}**；独立集结果产生后没有改参数。',
       '', '|阶段|方案|完整通过|平均秒/源|标准差|中位数|P95|相对7点降低|',
       '|---|---|---|---:|---:|---:|---:|---:|']
    for s in summary:lines.append(f'|{STAGES[s["stage"]]}|{NAMES[s["variant"]]}|{s["valid"]}/{s["n"]}|{s["mean_s"]:.2f}|{s["sd_s"]:.2f}|{s["median_s"]:.2f}|{s["p95_s"]:.2f}|{s["gain_pct"]:+.2f}%|')
    lines+=['','### 是否应该采用','',
      f'主候选独立集收益 **{primary["gain_pct"]:+.2f}%**，95%分层配对bootstrap区间 **[{primary["gain95_pct"][0]:+.2f}%, {primary["gain95_pct"][1]:+.2f}%]**。',
      f'按预先规定门槛：**{"通过，可作为本地验证通过的新候选" if adopted else "未通过，当前不应替换默认7点策略"}**。这不是任意场景最优性证明，也不是官方演练结果。',
      '', '|检查项|结果|','|---|---|']
    check_labels={'all_runs_valid':'清除、包含性与计时全部通过','mean_gain_at_least_1pct':'独立集平均收益≥1%',
                  'positive_lower95':'95%收益区间下限>0','test_p95_within_5pct':'独立集P95退化≤5%',
                  'stress_mean_within_5pct':'压力均值退化≤5%'}
    for k,v in checks.items():lines.append(f'|{check_labels[k]}|{"通过" if v else "未通过"}|')
    lines+=['','1%和5%是本轮事先制定的工程采用门槛，并非题目规定。即使不采用1%的门槛，收益区间仍跨过零，且压力均值退化，现有证据也不足以宣称稳定优于7点。',
      '这不证明7点全局最优，也不证明更多点永远无效。本次仅比较中心加规则外环的5种具体实现；每场开始确定点数，行进中的点位、顺序和是否访问是动态的。没有实现中途从7点切换到9点，也没有穷尽不规则点位或重新调整所有局部定位参数。']
    lines+=['','### 用户提出的动态机制，实际发生了什么','',
      '|方案|平均总行程/m|平均实际扫描次数|平均检测次数|平均切频次数|直接清除→扫描平均距离/m（段数）|',
      '|---|---:|---:|---:|---:|---|']
    for s in test:
        leg='无该类转移' if s['direct_clear_scan_mean_m'] is None else f'{s["direct_clear_scan_mean_m"]:.2f}（{s["direct_clear_scan_leg_count"]}）'
        lines.append(f'|{NAMES[s["variant"]]}|{s["mean_move_m"]:.2f}|{s["mean_scan_count"]:.2f}|{s["mean_measure_count"]:.2f}|{s["mean_switch_count"]:.2f}|{leg}|')
    lines+=['','直接清除→扫描只统计清除后立即开始扫描的移动；期间若发生共享测量或其他定位，不计入此条件指标。不同方案的转移数量和源发现顺序会变化，因此该平均值只解释机制，不能单独证明策略胜负。',
      '', '|方案|扫描阶段行程/m|定位阶段行程/m|共享阶段行程/m|', '|---|---:|---:|---:|']
    for s in test:lines.append(f'|{NAMES[s["variant"]]}|{s["phase_move_m"]["scan"]:.2f}|{s["phase_move_m"]["localize"]:.2f}|{s["phase_move_m"]["share"]:.2f}|')
    lines+=['','### 时间的实际增减（相对原7点，负数为节省）','',
       '|方案|移动差/秒每源|检测差|切频差|清除差|总差|胜/负/平场景|', '|---|---:|---:|---:|---:|---:|---|']
    for s in test[1:]:
        d={c:s['costs_per_source'][c]-base['costs_per_source'][c] for c in base['costs_per_source']}
        lines.append(f'|{NAMES[s["variant"]]}|{d["move"]:+.3f}|{d["measure"]:+.3f}|{d["switch"]:+.3f}|{d["optical"]+d["laser"]:+.3f}|{s["delta_s"]:+.3f}|{s["wins"]}/{s["losses"]}/{s["n"]-s["wins"]-s["losses"]}|')
    lines+=['','对于主候选，每源移动省10.693秒，新增检测耗7.457秒、切频耗1.422秒，最终只剩1.814秒平均净节省。也就是说，“更密能少走路”的机制成立，但要同时控制多频道检测开销。',
      '下一轮值得独立检验的是：依据当前未知区域与已知源位置动态决定是否增点，或在全局调度评分中显式加入扫描频道成本。它们尚未在本轮实现，不计为已验证改进；若继续，应使用新的开发和验证场景，不能用这里的200个验证场景反复调参。']
    lines+=['','### 布局与误差分层（仅作解释，不据此重新选择策略）','',
       '|分层|原7点均值|主候选均值|降低|','|---|---:|---:|---:|']
    for field in ('layout','error_model'):
        for category in sorted({r[field] for r in data['test']}):
            group=[r for r in data['test'] if r[field]==category]
            a=average([r for r in group if r['variant']=='base7'],'average_time_s');b=average([r for r in group if r['variant']==selected],'average_time_s')
            lines.append(f'|{category}|{a:.2f}|{b:.2f}|{100*(1-b/a):+.2f}%|')
    lines+=['','### 连续覆盖与可滑动区间为何安全','',
      '外环点对应各自角宽2π/(点数−1)的扇区。中心扫描先覆盖内圆。用半径999.6 m至R=1800.000001/cos(π/128)+0.001 m的环形扇区包住剩余多边形域，设半角α。滑动半径ρ必须同时满足 r²+ρ²−2rρcosα≤999.6²，r取内外两个端点，再将允许区间两端各内缩1 m。',
      '固定ρ时距离平方对r凸，最坏半径出现在端点；固定目标时距离对ρ也凸，因此区间两端都安全则中间也安全。另用原保守接收多边形逐扇区验证12种旋转及区间端点，残余区域必须严格为空。7点和同区间对照保留原1125–1725 m。',
      '原旋转候选在6外环时覆盖0至55度；8/9点按外环周期等比例映射，仍只有12个候选。控制器每次动态选择下一目标/扫描点，访问后移除相应节点，机会扫描和提前终止沿用原实现。',
      '', '### 慢速敏感性：仅对已执行路径重新计价','',
      '|速度/m每秒|7点|主候选|降低|','|---|---:|---:|---:|']
    for speed in (2,3,5,8,10):
        a=next(r['fixed_trace_s_per_source'] for r in sensitivity if r['speed_m_s']==speed and r['variant']=='base7')
        b=next(r['fixed_trace_s_per_source'] for r in sensitivity if r['speed_m_s']==speed and r['variant']==selected)
        lines.append(f'|{speed}|{a:.2f}|{b:.2f}|{100*(1-b/a):+.2f}%|')
    lines+=['','该表只固定原5 m/s策略生成的动作轨迹，对移动时间按其他速度重新计价；没有改题设，也不等价于各速度下重新优化策略。5 m/s为本轮主要评价。',
       '', '### 文件与复现','',
       '执行位置为当前项目根目录，全部结果写入本实验目录：','',
       '```powershell',
       "& '.venv/Scripts/python.exe' -X utf8 'output/扫描点密度实验/verify_density.py'",
       "& '.venv/Scripts/python.exe' -X utf8 'output/扫描点密度实验/run_experiment.py' --stage train",
       "& '.venv/Scripts/python.exe' -X utf8 'output/扫描点密度实验/run_experiment.py' --stage test",
       "& '.venv/Scripts/python.exe' -X utf8 'output/扫描点密度实验/run_experiment.py' --stage stress",
       "& '.venv/Scripts/python.exe' -X utf8 'output/扫描点密度实验/analyze_density.py'",'```','',
       '主要文件：density.py实现点数及几何适配；results/train.json、test.json、stress.json为原始逐场景记录；selection.json为开发选择；analysis.json为全部采用条件；paired_differences.csv含逐场景差值；manifest文件保存运行前源码与配置哈希。原第三问控制器及锁定参数未改动。']
    for name in ('扫描点密度对比.png','安全滑动范围.png'):lines+=['',f'![{name}]({(figdir/name).as_posix()})']
    path=HERE/'用户思路与测试记录.md';text=path.read_text(encoding='utf-8')
    before=text.split('## 测试过程与结论')[0];after=text.split('## 流程来源')[1]
    path.write_text(before+'\n'.join(lines)+'\n\n## 流程来源'+after,encoding='utf-8')
    checked={}
    for stage in STAGES:
        manifest=json.loads((out/f'manifest_{stage}.json').read_text())
        for name,digest in manifest['files'].items():
            p=PROJECT/name
            if HERE not in p.parents:
                assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,name
                checked[name]=digest
    (out/'final_integrity.json').write_text(json.dumps(dict(original_files_unchanged=checked,
        final_scripts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.py')},
        report_sha256=hashlib.sha256(path.read_bytes()).hexdigest()),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(primary=selected,checks=checks,adopted=adopted,test_summary=test),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
