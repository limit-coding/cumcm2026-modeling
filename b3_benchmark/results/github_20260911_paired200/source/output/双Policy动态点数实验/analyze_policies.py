import bootstrap_policy
from bootstrap_policy import HERE,PROJECT
import json,csv,hashlib
from collections import Counter
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from policies import ring_plan
from evaluate import VARIANTS,valid

NAMES={'strong7':'原共享7点','p1_fixed':'P1·固定7点','p2_fixed':'P2·固定7点','p1_dynamic':'P1·动态点数','p2_dynamic':'P2·动态点数'}

def key(r):return r['seed'],r['error_model']
def mean(rr,k):return float(np.mean([r[k] for r in rr]))
def phase_time(r,p):
    c=r.get('phase_cost',{}).get(p,{})
    return c.get('move_m',0)/5+5*c.get('measure',0)+c.get('switch',0)+5*c.get('clear_success',0)+3*c.get('clear_fail',0)

def main():
    out=HERE/'results';figdir=HERE/'figures';figdir.mkdir(exist_ok=True)
    data={s:json.loads((out/f'{s}.json').read_text()) for s in ('test','stress')}
    assert all(valid(r) for rows in data.values() for r in rows)
    before=json.loads((out/'test_before_fix.json').read_text())
    prior={(r['variant'],*key(r)):r for r in before}
    ordinary_equivalent=all(r['action_trace_sha256']==prior[r['variant'],*key(r)]['action_trace_sha256'] for r in data['test'])
    assert ordinary_equivalent,'Document changed ordinary trajectories after the repair'
    summaries=[];raw=[]
    for stage,rows in data.items():
        for v in VARIANTS:
            rr=[r for r in rows if r['variant']==v];a=np.array([r['average_time_s'] for r in rr])
            st=dict(stage=stage,variant=v,n=len(rr),valid=sum(valid(r) for r in rr),mean_s=float(a.mean()),
              sd_s=float(a.std(ddof=1)),median_s=float(np.median(a)),p95_s=float(np.quantile(a,.95)),
              total_mean_s=mean(rr,'virtual_time_s'),move_m=mean(rr,'move_m'),measures=mean(rr,'measure_count'),
              switches=mean(rr,'switch_count'),failed_clears=mean(rr,'failed_clears'),cpu_s=mean(rr,'program_time_s'),
              phases_per_source={p:float(np.mean([phase_time(r,p)/r['total_targets'] for r in rr])) for p in ('search','localize','immediate_clear','batch_clear')},
              costs_per_source={p:float(np.mean([r['cost_seconds'][p]/r['total_targets'] for r in rr])) for p in ('move','measure','switch','optical','laser')},
              selected_n=dict(sorted(Counter(p['n'] for r in rr for p in r.get('sweep_plans',[])).items())),
              fallback_count=sum(r.get('negative_overlay_fallbacks',0) for r in rr))
            summaries.append(st)
        for r in rows:raw.append(dict(stage=stage,**{k:r[k] for k in ('seed','layout','error_model','variant','total_targets','cleared_count','average_time_s','virtual_time_s','move_m','measure_count','switch_count','failed_clears','program_time_s','action_trace_sha256')}))
    lookup={(r['stage'],r['variant']):r for r in summaries}
    paired=[];rng=np.random.default_rng(82001)
    comparisons=[('p2_dynamic','p1_dynamic',True),('p2_dynamic','strong7',True),
                 ('p1_dynamic','p1_fixed',False),('p2_dynamic','p2_fixed',False)]
    for new,base,primary in comparisons:
        aa=sorted([r for r in data['test'] if r['variant']==new],key=key)
        bb={key(r):r for r in data['test'] if r['variant']==base}
        av=np.array([r['average_time_s'] for r in aa]);bv=np.array([bb[key(r)]['average_time_s'] for r in aa]);strata={}
        for i,r in enumerate(aa):strata.setdefault((r['layout'],r['error_model']),[]).append(i)
        indices=np.hstack([rng.choice(ids,size=(10000,len(ids)),replace=True) for ids in strata.values()])
        gain=100*(1-av[indices].mean(axis=1)/bv[indices].mean(axis=1))
        ci=np.quantile(gain,[.0125,.9875] if primary else [.025,.975])
        paired.append(dict(new=new,base=base,primary=primary,gain_pct=float(100*(1-av.mean()/bv.mean())),
             delta_mean_s=float((av-bv).mean()),interval_pct=ci.tolist(),confidence=.975 if primary else .95,
             wins=int(np.sum(av<bv-1e-6)),losses=int(np.sum(av>bv+1e-6))))
    p2_vs_strong=paired[1]
    gates=dict(valid=True,gain_at_least_1pct=p2_vs_strong['gain_pct']>=1,positive_interval=p2_vs_strong['interval_pct'][0]>0,
       p95_within_5pct=lookup['test','p2_dynamic']['p95_s']<=1.05*lookup['test','strong7']['p95_s'],
       stress_within_5pct=lookup['stress','p2_dynamic']['mean_s']<=1.05*lookup['stress','strong7']['mean_s'])
    (out/'analysis.json').write_text(json.dumps(dict(summary=summaries,paired=paired,gates=gates,ordinary_traces_unchanged_after_fix=ordinary_equivalent),ensure_ascii=False,indent=2),encoding='utf-8')
    with (out/'per_case.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=raw[0].keys());writer.writeheader();writer.writerows(raw)
    plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,
                         'axes.spines.top':False,'axes.spines.right':False,'font.size':10})
    labels=[NAMES[v] for v in VARIANTS];ss=[lookup['test',v] for v in VARIANTS]
    colors=['#425C74','#88BFAF','#E4BE91','#29938A','#DC9550']
    fig,axes=plt.subplots(2,2,figsize=(13.5,9),layout='constrained')
    ax=axes[0,0];bars=ax.bar(labels,[s['mean_s'] for s in ss],color=colors)
    for b,s in zip(bars,ss):ax.text(b.get_x()+b.get_width()/2,b.get_height()+12,f'{s["mean_s"]:.2f}',ha='center')
    ax.set_ylabel('完整虚拟任务 T/N / 秒每源');ax.set_ylim(0,max(s['mean_s'] for s in ss)*1.16);ax.set_title('100个独立场景：保留实际强基线')
    ax=axes[0,1];bottom=np.zeros(5)
    for c,label,color in [('move','移动','#425C74'),('measure','检测','#E4BE91'),('switch','切频','#29938A'),('optical','光学清除','#ABA787'),('laser','激光清除','#CB7B73')]:
        vals=np.array([s['costs_per_source'][c] for s in ss]);ax.bar(labels,vals,bottom=bottom,color=color,label=label);bottom+=vals
    ax.legend(frameon=False,ncol=3);ax.set_ylim(0,bottom.max()*1.2);ax.set_title('主要成本来自反复走图');ax.set_ylabel('成本 / 秒每源')
    ax=axes[1,0];vv=['p1_dynamic','p2_dynamic'];bottom=np.zeros(2)
    for p,label,color in [('search','逐频道搜图','#425C74'),('localize','测向定位','#29938A'),('immediate_clear','立即清除','#ABA787'),('batch_clear','最终集中清除','#DC9550')]:
        vals=np.array([lookup['test',v]['phases_per_source'][p] for v in vv]);ax.bar([NAMES[v] for v in vv],vals,bottom=bottom,label=label,color=color);bottom+=vals
    ax.legend(frameon=False,ncol=2);ax.set_ylim(0,bottom.max()*1.2);ax.set_ylabel('阶段耗时 / 秒每源');ax.set_title('集中清除是否省下了整场移动？')
    ax=axes[1,1];p1={key(r):r for r in data['test'] if r['variant']=='p1_dynamic'}
    p2=sorted([r for r in data['test'] if r['variant']=='p2_dynamic'],key=key)
    ax.scatter([r['seed']-81000 for r in p2],[r['average_time_s']-p1[key(r)]['average_time_s'] for r in p2],color='#DC9550',s=20)
    ax.axhline(0,color='#425C74',ls='--');ax.set_xlabel('独立场景编号');ax.set_ylabel('P2 − P1 / 秒每源');ax.set_title('低于零才表示集中清除更快')
    for ax in axes.flat:ax.grid(axis='y',alpha=.15);ax.tick_params(axis='x',labelsize=8)
    fig.suptitle('用户思路002：动态单环 + 立即清除 / 定位后集中清除',fontsize=15)
    fig.savefig(figdir/'双Policy成本对比.png',dpi=180);fig.savefig(figdir/'双Policy成本对比.svg');plt.close(fig)
    radii=np.linspace(0,2500,501);plans=[ring_plan(np.array([r,0.]))[1] for r in radii]
    fixed=[ring_plan(np.array([r,0.]),False)[1] for r in radii]
    fig,axes=plt.subplots(1,2,figsize=(12.5,4.5),layout='constrained')
    axes[0].step(radii,[p['n'] for p in plans],where='mid',color='#29938A');axes[0].set_ylabel('纯单环最优点数 n');axes[0].set_xlabel('进入频道时距原点 / m')
    axes[0].set_yticks(sorted({p['n'] for p in plans}))
    axes[0].set_title('点数随当前半径重新选择')
    axes[1].plot(radii,[p['planned_empty_time_s'] for p in fixed],label='纯7点单环',color='#DC9550')
    axes[1].plot(radii,[p['planned_empty_time_s'] for p in plans],label='动态点数单环',color='#29938A')
    axes[1].set_xlabel('进入频道时距原点 / m');axes[1].set_ylabel('单个空频道排空成本 / s');axes[1].legend(frameon=False)
    for ax in axes:ax.grid(alpha=.15)
    fig.suptitle('仅优化“始终无信号”的等角单环，不代表整场最优',fontsize=14)
    fig.savefig(figdir/'动态点数与空频道成本.png',dpi=180);plt.close(fig)
    lines=['## 过程与结论','',
      '完成100个独立场景×5方案=500次普通运行，以及30个边界组合×5方案=150次压力运行。最终650次均完成清除并通过逐动作计时、可行域及待清点检查。首次压力运行的失败及修复前数据另外保存，未计为成功。',
      '', '### 核心结果','', '|数据集|方案|完整通过|均值/秒每源|标准差|中位数|P95|平均行程/m|平均检测|平均切频|',
      '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for s in summaries:lines.append(f'|{"独立" if s["stage"]=="test" else "压力"}|{NAMES[s["variant"]]}|{s["valid"]}/{s["n"]}|{s["mean_s"]:.2f}|{s["sd_s"]:.2f}|{s["median_s"]:.2f}|{s["p95_s"]:.2f}|{s["move_m"]:.2f}|{s["measures"]:.2f}|{s["switches"]:.2f}|')
    lines+=['','### 配对比较','', '|新方案对参照|均值降低|收益区间|区间水平|胜/负/平场景|', '|---|---:|---|---|---|']
    for p in paired:lines.append(f'|{NAMES[p["new"]]} 对 {NAMES[p["base"]]}|{p["gain_pct"]:+.2f}%|[{p["interval_pct"][0]:+.2f}%, {p["interval_pct"][1]:+.2f}%]|{p["confidence"]*100:.1f}%|{p["wins"]}/{p["losses"]}/{100-p["wins"]-p["losses"]}|')
    lines+=['','正值表示更快，负值表示更慢。两项主要比较使用97.5%区间，对两比较做Bonferroni同时覆盖控制；动态/固定比较仅作机制说明。区间基于此合成分布的分层场景重采样，不是官方案例的概率保证。',
      '', '**可行性结论：两套Policy在规则与实现上均可行；当前实现中，Policy1优于Policy2，但二者都不应替换现有共享扫描策略。集中清除没有表现出更低的整场时间。**',
      '', '### 为什么集中清除反而慢','',
      '|动态方案|逐频道搜索|连续定位|立即清除|批量清除|单位|', '|---|---:|---:|---:|---:|---|']
    for v in ('p1_dynamic','p2_dynamic'):
        s=lookup['test',v];p=s['phases_per_source']
        lines.append(f'|{NAMES[v]}|{p["search"]:.2f}|{p["localize"]:.2f}|{p["immediate_clear"]:.2f}|{p["batch_clear"]:.2f}|秒/源|')
    lines+=['','先把源定位到19.8 m以内，本身就可能走到源附近。此时不清除而离开，最后开放TSP即使精确求解，也可能需要再次访问刚刚经过的区域。原逐频道搜索的重复环线没有因为批量清除而消失。上述阶段分解支持此解释，但不能据此否定所有可能的“定位后集中清除”定位器。',
      '两套Policy共享的原前瞻定位评分包含未来接近清除位置的估计成本；这有利于隔离“何时清除”，但不是专门为延期清除重新优化的定位器。结果只覆盖本次明确实现，不代表该策略族的全局最优比较。',
      '现有强基线在一个站点检测多个未知频道，多个空频道可以共用一套实际行走路线。附件方案按频道分别走图：虽然切频更少，却重复支付长距离行走成本。机器人5 m/s时，这项损失远大于节省的1秒切频。',
      '', '### 动态点数有没有用','', '|方案|实际各点数被选择次数（每次进入频道一次）|','|---|---|']
    for v in ('p1_dynamic','p2_dynamic'):lines.append(f'|{NAMES[v]}|{lookup["test",v]["selected_n"]}|')
    lines+=['','动态单环对两套方案均降低了普通场景平均耗时，但这只是改进逐频道搜图模块，没有解决全局重复搜图的瓶颈。它的点数是纯单环站数，与此前“中心+外环”的总点数不能混读。',
      '因为每一站都要针对当前频道测量，“恰好存在目标时”的提前中断位置会改变实际最优路线；本模块有严格结论的范围仅为全程无信号的等角单环排空问题。',
      '', '### 六点覆盖与邻近点定位的区别','',
      '若没有中心站，圆心要被覆盖要求ρ≤d。对正六边形外环，最坏外边界方向与最近站夹角30°，即使取ρ=d=1000 m，目标半径1800 m时距离也超过1000 m，因此纯六点不能保证覆盖。原中心+6外环的中心站补了中心覆盖，并允许外环移至1125–1725 m，已通过连续覆盖验证，不能称它有空缺。',
      '“邻近检测点看到目标”只说明存在和方向，不自动给出精确位置。所有正测向约束与目标域、接收距离上界共同构成P；只有MEC半径≤19.8 m或near观测证明足够近时才记录待清点。未知频道仍需1000 m下界对应的完整覆盖证书。',
      '', '### 验证、故障和修复记录','',
      '- 438组单环布局与起始位置检查，实际接收多边形并集严格覆盖原目标域；路线长度与解析式一致。n≥61通过路径成本下界排除，不以任意截断假装全整数最优。',
      '- 开放TSP在1至8点随机例上与全部排列暴力对比，最大差1.14×10⁻¹³ m；正式运行支持至16个点。只对冻结的保证清除点精确，不同时优化清除圆域中的点位置。',
      '- 单独检查已有宽可行域时收到near的延期处理，不提前发送clear；批量阶段没有切频动作。',
      '- 首次压力测试 p2_dynamic / kind3 / constant_positive 在频道9触发负信息叠加退化。测向三角形面积约14080.19 m²，输入三角形与剩余区域各自包含源，但直接叠加返回两点。诊断保存在failure_diagnosis.json，原150条压力记录保存在stress_before_fix.json。',
      '- 对两套新Policy同时增加保守回退：叠加结果为空或不是二维多边形时，保留正测向所得完整可行域，放弃此次可选的负信息收缩，并记录计数。这只扩大候选范围，没有忽略正观测、缩小误差或利用真值修补策略。原强基线源码未修改。',
      '- 修复后重跑全部650次；100个普通场景×5方案的动作哈希与修复前全部相同。修复影响压力退化例，不是借验证集调参获取收益。',
      '- 数据汇总对失败方案不计算可误导的“成功局均值”；首轮汇总遇到未清除的None值后，已改为失败方案均值为null并保留失败数。',
      '', '### 每个布局上的主要差异','', '|布局|共享7点|P1动态|P2动态|单位|','|---|---:|---:|---:|---|']
    for layout in sorted({r['layout'] for r in data['test']}):
        vals=[mean([r for r in data['test'] if r['layout']==layout and r['variant']==v],'average_time_s') for v in ('strong7','p1_dynamic','p2_dynamic')]
        lines.append(f'|{layout}|{vals[0]:.2f}|{vals[1]:.2f}|{vals[2]:.2f}|秒/源|')
    lines+=['','### 采用判断与下一步边界','',
      '不替换当前共享7点默认策略。下一步若继续验证用户设想，应该在“多频道共享扫描”的框架内研究待清目标管理与阶段切换，使已定位目标可以择机清除，而不是直接把搜索变为20个频道各走一圈。该方向本轮未实现，不能当作已有收益。',
      '定位与最终清除可同时考虑目标间位置关系，但新增任何评分或阶段切换参数都需新的开发/验证集。不能因为本次Policy2较慢，就预设所有集中清除方案都无效。',
      '', '### 文件与复现','',
      '项目根目录中执行（不连接HTTP）：','', '```powershell',
      "& '.venv/Scripts/python.exe' -X utf8 'output/双Policy动态点数实验/verify_policies.py'",
      "& '.venv/Scripts/python.exe' -X utf8 'output/双Policy动态点数实验/run_experiment.py' --stage test",
      "& '.venv/Scripts/python.exe' -X utf8 'output/双Policy动态点数实验/run_experiment.py' --stage stress",
      "& '.venv/Scripts/python.exe' -X utf8 'output/双Policy动态点数实验/analyze_policies.py'", '```', '',
      'policies.py包含解析动态单环、共用定位状态机与精确开放TSP；evaluate.py复用原引擎与检查器；results/test.json、stress.json为逐场景结果，per_case.csv方便进一步分析，representative/内保存相同代表场景的各方案动作和决策日志。修复前数据作为历史证据保存，复现脚本不会改动原控制器和锁定配置。',
      '程序CPU耗时包含同样审计且在多进程环境测得，仅作诊断，不作为本轮虚拟任务时间结论。',
      '', '### 附件与流程来源','',
      '来源附件：用户给定《B题问题3_两套Policy_Codex跑分规格.pdf》，共4页；已逐页提取并视觉复核。附件中尚未实现的两种新定位器与官方HTTP跑分均未冒充已完成。',
      '实验沿用 experimental-design、statistical-analysis 的配对/分层原则；流程软件来源见 [Scientific Agent Skills](https://arxiv.org/abs/2609.00065)。这不是B题性能证据；全部数值来自本地原引擎实际动作。']
    for name in ('双Policy成本对比.png','动态点数与空频道成本.png'):lines+=['',f'![{name}]({(figdir/name).as_posix()})']
    report=HERE/'用户思路002与双Policy测试记录.md';header=report.read_text(encoding='utf-8').split('## 过程与结论')[0]
    report.write_text(header+'\n'.join(lines)+'\n',encoding='utf-8')
    originals={}
    for stage in data:
        manifest=json.loads((out/f'manifest_{stage}.json').read_text())
        for name,digest in manifest['files'].items():
            p=PROJECT/name
            if HERE not in p.parents:
                assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,name
                originals[name]=digest
    source=bootstrap_policy.Path('D:/Users/Documenters/xwechat_files/wxid_22rd3gtw9d9122_f1b9/msg/file/2026-09/B题问题3_两套Policy_Codex跑分规格.pdf')
    (out/'final_manifest.json').write_text(json.dumps(dict(originals_unchanged=originals,source_pdf_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
       code={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.py')},report_sha256=hashlib.sha256(report.read_bytes()).hexdigest()),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(comparisons=paired,gates=gates,phase_summary={v:lookup['test',v]['phases_per_source'] for v in ('p1_dynamic','p2_dynamic')},n_counts={v:lookup['test',v]['selected_n'] for v in ('p1_dynamic','p2_dynamic')}),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
