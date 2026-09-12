"""Descriptive paired analysis and static scientific figures; no paper export."""
import bootstrap
from bootstrap import HERE,PROJECT,OUT
import csv,json,hashlib,platform
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import scipy,shapely
from compare import valid

NAMES={'baseline':'原锁定方案','exact':'安全域投影','center':'中心观测',
       'center_exact':'中心观测+投影','pad20':'投影+留距20','pad50':'投影+留距50','pad100':'投影+留距100'}
STAGES={'train':'开发集','test':'独立验证集','stress':'边界压力集'}

def describe(values):
    a=np.asarray(values,dtype=float)
    assert np.isfinite(a).all()
    return dict(n=len(a),mean=float(a.mean()),sd=float(a.std(ddof=1)),
                median=float(np.median(a)),p95=float(np.quantile(a,.95)),maximum=float(a.max()))

def main():
    plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],
                         'axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,
                         'font.size':10,'figure.facecolor':'white','axes.titleweight':'bold'})
    figure_dir=HERE/'figures';figure_dir.mkdir(exist_ok=True)
    data={s:json.loads((HERE/f'results/{s}.json').read_text()) for s in STAGES}
    summaries=[];paired=[];raw=[]
    for stage,rows in data.items():
        assert all(valid(r) for r in rows)
        for mode in (3,4):
            base={(r['seed'],r['error_model']):r for r in rows if r['problem']==mode and r['variant']=='baseline'}
            for variant in dict.fromkeys(r['variant'] for r in rows if r['problem']==mode):
                rr=[r for r in rows if r['problem']==mode and r['variant']==variant]
                stat=describe([r['average_time_s'] for r in rr])
                diffs=[r['average_time_s']-base[(r['seed'],r['error_model'])]['average_time_s'] for r in rr]
                baseline_mean=np.mean([base[(r['seed'],r['error_model'])]['average_time_s'] for r in rr])
                stat.update(stage=stage,problem=mode,variant=variant,complete=len(rr),
                            delta_mean_s=float(np.mean(diffs)),reduction_pct=0. if variant=='baseline' else float(-np.mean(diffs)/baseline_mean*100),
                            improved=sum(d<-1e-7 for d in diffs),worsened=sum(d>1e-7 for d in diffs),
                            mean_virtual_total_s=float(np.mean([r['virtual_time_s'] for r in rr])),
                            mean_failed_clears=float(np.mean([r['failed_clears'] for r in rr])))
                summaries.append(stat)
                for r,d in zip(rr,diffs):
                    paired.append(dict(stage=stage,problem=mode,variant=variant,seed=r['seed'],
                                       layout=r['layout'],error_model=r['error_model'],delta_average_s=d))
        for r in rows:
            raw.append(dict(stage=stage,**{k:r[k] for k in ('problem','seed','layout','error_model','variant',
                'total_targets','cleared_count','average_time_s','virtual_time_s','move_m','measure_count',
                'switch_count','failed_clears','program_time_s','max_inclusion_violation_m',
                'rounded_time_accounting_error_s','action_trace_sha256')}))
    timings=json.loads((HERE/'results/cache_benchmark.json').read_text())
    rng=np.random.default_rng(20260912);cache={}
    for mode in (3,4):
        seeds=sorted({r['seed'] for r in timings if r['problem']==mode})
        off=[];on=[];hit_ratios=[]
        for seed in seeds:
            rr=[r for r in timings if r['problem']==mode and r['seed']==seed]
            off.append(np.mean([r['program_time_s'] for r in rr if not r['cache']]))
            on.append(np.mean([r['program_time_s'] for r in rr if r['cache']]))
            assert len({r['trace_sha256'] for r in rr})==1
            for r in rr:
                if r['cache']:
                    z=r['cache_info'];hit_ratios.append(z['hits']/(z['hits']+z['misses']))
        off=np.array(off);on=np.array(on)
        indices=rng.integers(0,len(seeds),size=(10000,len(seeds)))
        # Exploratory scene-level paired percentile bootstrap; repeats stay together.
        gains=100*(1-on[indices].mean(axis=1)/off[indices].mean(axis=1))
        cache[str(mode)]=dict(original=describe(off),cached=describe(on),
            reduction_pct=float(100*(1-on.mean()/off.mean())),
            exploratory_scene_bootstrap95_pct=np.quantile(gains,[.025,.975]).tolist(),
            improved_scenes=int(np.sum(on<off)),paired_runs=60,unique_scenes=20,
            mean_cache_hit_ratio=float(np.mean(hit_ratios)),all_action_hashes_equal=True,
            seed_order=seeds,original_scene_means_s=off.tolist(),cached_scene_means_s=on.tolist())
    for name,rows in [('metrics',raw),('paired_differences',paired),('summary',summaries)]:
        with (HERE/f'results/{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    (HERE/'results/analysis.json').write_text(json.dumps(dict(behavior=summaries,cache=cache),ensure_ascii=False,indent=2),encoding='utf-8')
    fig,axes=plt.subplots(2,2,figsize=(12.8,9.2),layout='constrained')
    colors=['#465D73','#19A98D']
    for col,mode in enumerate((3,4)):
        st=cache[str(mode)];ax=axes[0,col]
        original=np.array(st['original_scene_means_s'])*1000;cached=np.array(st['cached_scene_means_s'])*1000
        for a,b in zip(original,cached):ax.plot([0,1],[a,b],color='#aeb8c3',alpha=.6,linewidth=.8)
        ax.scatter(np.zeros(20),original,s=18,color=colors[0],zorder=3)
        ax.scatter(np.ones(20),cached,s=18,color=colors[1],zorder=3)
        ax.plot([0,1],[original.mean(),cached.mean()],color='#18334b',lw=3,marker='D',markersize=7,label='场景均值')
        ax.set_xticks([0,1],['原方案','几何缓存']);ax.set_ylabel('程序计算耗时 / ms')
        ax.set_title(f'第{mode}问：平均计算耗时降低 {st["reduction_pct"]:.2f}%')
        ax.set_xlim(-.25,1.25);ax.legend(frameon=False);ax.grid(axis='y',alpha=.15)
        ax=axes[1,col]
        rr=[r for r in summaries if r['problem']==mode and r['stage']=='test']
        labels=[NAMES[r['variant']] for r in rr]
        bars=ax.bar(labels,[r['mean'] for r in rr],color=[colors[0]]+['#EDAD62']*(len(rr)-1),width=.55)
        for bar,r in zip(bars,rr):ax.text(bar.get_x()+bar.get_width()/2,bar.get_height()+4,f'{r["mean"]:.2f}',ha='center')
        ax.set_ylim(0,max(r['mean'] for r in rr)*1.19);ax.set_ylabel('每源虚拟任务耗时 T/N / s')
        ax.set_title(f'第{mode}问：策略候选未改善独立验证均值')
        ax.grid(axis='y',alpha=.15)
    fig.suptitle('基于当前锁定模型的增量优化\n上：20个新场景×3次配对计时，动作完全一致；下：40个独立验证场景',fontsize=15)
    fig.savefig(figure_dir/'优化进展总览.png',dpi=180);fig.savefig(figure_dir/'优化进展总览.svg');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12.8,4.8),layout='constrained')
    for ax,mode in zip(axes,(3,4)):
        variants=['exact'] if mode==3 else ['exact','pad100']
        for j,variant in enumerate(variants):
            vv=[next(r for r in summaries if r['problem']==mode and r['variant']==variant and r['stage']==s)['reduction_pct'] for s in STAGES]
            ax.plot(range(3),vv,marker='o',lw=2,label=NAMES[variant])
            for x,y in enumerate(vv):ax.annotate(f'{y:+.2f}%',(x,y),xytext=(0,10 if j==0 else -15),textcoords='offset points',ha='center')
        ax.axhline(0,color='#465D73',linestyle='--',lw=1)
        ax.margins(y=.2)
        ax.set_xticks(range(3),list(STAGES.values()));ax.set_ylabel('相对原方案的虚拟任务耗时降低 / %')
        ax.set_title(f'第{mode}问：跨数据集收益');ax.legend(frameon=False);ax.grid(alpha=.15)
    fig.suptitle('正值表示更快，负值表示退化；开发集收益不能替代独立验证',fontsize=14)
    fig.savefig(figure_dir/'候选方案泛化对比.png',dpi=180);fig.savefig(figure_dir/'候选方案泛化对比.svg');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12.8,4.8),layout='constrained')
    for ax,mode in zip(axes,(3,4)):
        for variant,color in [('exact','#19A98D'),('pad100','#C67338')]:
            rr=[r for r in paired if r['stage']=='test' and r['problem']==mode and r['variant']==variant]
            if rr:ax.scatter([r['seed']-62000 for r in rr],[r['delta_average_s'] for r in rr],label=NAMES[variant],s=25,color=color,alpha=.8)
        ax.axhline(0,color='#465D73',lw=1);ax.set_xlabel('独立验证场景编号');ax.set_ylabel('新方案 − 原方案 / s每源')
        ax.set_title(f'第{mode}问：逐场景配对差值');ax.legend(frameon=False);ax.grid(alpha=.15)
    fig.suptitle('低于零才表示改进；未删除退化场景或异常值',fontsize=14)
    fig.savefig(figure_dir/'独立验证逐场景差值.png',dpi=180);plt.close(fig)
    # Generated report values have one source: raw experiment records.
    lines=['# 本轮实测结果（由 analyze_results.py 自动生成）','',
           '仅使用当前仓库已有本地合成引擎；不是新增官方演练。主指标为案例内 T/N，再对案例等权平均。',
           '', '## 默认采用的计算优化','',
           '|问题|原计算耗时/ms|缓存后/ms|降低|按场景重采样95%区间|动作一致|',
           '|---|---:|---:|---:|---|---|']
    for mode in (3,4):
        r=cache[str(mode)];ci=r['exploratory_scene_bootstrap95_pct']
        lines.append(f'|{mode}|{r["original"]["mean"]*1000:.2f}|{r["cached"]["mean"]*1000:.2f}|{r["reduction_pct"]:.2f}%|[{ci[0]:.2f}%, {ci[1]:.2f}%]|60/60 配对|')
    lines+=['','每题20个不同场景，每场景3次交替顺序配对。图中点为场景内重复均值。虚拟耗时、行程、观测、切频、失败清除及动作哈希逐对完全相同。',
            '计时范围为预热后的控制器run，包含双方相同的本地执行和验证钩子，不包含Python启动、导入和首次覆盖证书预计算；不是官方平台的计时。',
            '区间为探索性的场景级配对百分位 bootstrap（种子20260912，10000次），仅描述这批合成布局的变异；固定的布局与误差覆盖不等价于官方场景的随机抽样。没有据此宣布总体显著性。',
            '', '## 全部策略对照','',
            '|数据集|问题|方案|案例数|均值/s每源|标准差|中位数|P95|相对原方案降低|完整通过|',
            '|---|---|---|---:|---:|---:|---:|---:|---:|---|']
    for r in summaries:
        lines.append(f'|{STAGES[r["stage"]]}|{r["problem"]}|{NAMES[r["variant"]]}|{r["n"]}|{r["mean"]:.2f}|{r["sd"]:.2f}|{r["median"]:.2f}|{r["p95"]:.2f}|{r["reduction_pct"]:+.2f}%|{r["complete"]}/{r["n"]}|')
    lines+=['','开发144次、独立验证200次、压力150次，共494次行为方案运行，均完成清除且通过包含性、逐动作计时、评价器一致性检查。样本跨方案配对，不能称为494个独立场景。计时对照另有240次运行（120对），不计首次预热。',
            '', '## 逐场景比较','', '|问题|方案|变快/变慢/基本相同|平均差值/s每源|','|---|---|---|---:|']
    for r in summaries:
        if r['stage']=='test' and r['variant']!='baseline':
            lines.append(f'|{r["problem"]}|{NAMES[r["variant"]]}|{r["improved"]}/{r["worsened"]}/{r["n"]-r["improved"]-r["worsened"]}|{r["delta_mean_s"]:+.4f}|')
    for filename in ['优化进展总览.png','候选方案泛化对比.png','独立验证逐场景差值.png']:
        lines+=['',f'![{filename}]({(figure_dir/filename).as_posix()})']
    (HERE/'实测结果.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    recommendation={'problem3':'original locked controller + opt-in exact-key circle cache',
                    'problem4':'original locked controller + opt-in exact-key circle cache',
                    'behavioral_candidates_promoted':[],
                    'selected_json_is_development_selection_only':True,
                    'virtual_score_improvement_demonstrated':False}
    (HERE/'results/recommended.json').write_text(json.dumps(recommendation,indent=2),encoding='utf-8')
    # Original file hashes are checked against execution-time manifests.
    checked={}
    for stage in STAGES:
        manifest=json.loads((HERE/f'results/manifest_{stage}.json').read_text())
        for name,digest in manifest['files'].items():
            path=PROJECT/name
            if HERE not in path.parents:
                assert hashlib.sha256(path.read_bytes()).hexdigest()==digest,name
                checked[name]=digest
    sources=list(HERE.glob('*.py'))+list(HERE.glob('*.md'))
    payload=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                 matplotlib=matplotlib.__version__,shapely=shapely.__version__,
                 original_files_verified_unchanged=checked,
                 new_sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
    (HERE/'results/delivery_manifest.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(cache,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
