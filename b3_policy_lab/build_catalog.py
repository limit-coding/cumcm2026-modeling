"""Regenerate recipes and launchers from saved historical configurations."""
from dataclasses import asdict
import json
import hashlib
from pathlib import Path
from . import ROOT, B3, HERE
from controller import Config


def main():
    items, by_config = [], {}
    def key(config):
        return json.dumps(config, sort_keys=True)
    def add(name, title, description, kind='controller', config=None, **extra):
        row = dict(number=len(items)+1, id=name, title=title, description=description,
                   kind=kind, aliases=[], evidence=[], **extra)
        if config is not None:
            row['config'] = asdict(Config(**config))
        items.append(row)
        if kind == 'controller':
            by_config[key(row['config'])] = row
        return row
    frozen = json.loads((B3/'results/selected_config.json').read_text(encoding='utf-8'))
    add('frozen', '当前主策略', '跨频道搜索与定位交错，共享测向、负信息裁剪、灵活搜索站和路径优化。', config=frozen)
    for mode, title in [('rollout','单步前瞻'), ('gain','单位时间定位收益')]:
        add('frozen_schedule_'+mode, '主调度 + '+title, '保留主策略调度，仅替换定位选点；观察定位移动与检测次数。', 'experiment', frozen)
    for timing, timing_title in [('immediate','立即清除'),('deferred','最后批量清除'),('hybrid','顺路清除')]:
        for mode, local_title in [('frozen','原定位'),('gain','收益定位'),('rollout','前瞻定位')]:
            add(f'pdf_{timing}_{mode}', f'逐频道搜索 / {timing_title} / {local_title}',
                '每个频道独立走单环搜索；' + {'immediate':'定位完成就清除。','deferred':'全部频道处理完，精确开放TSP排序清除。','hybrid':'绕行不超过10秒就清除，其余最后批量清除。'}[timing],
                'experiment', frozen)
    add('grid_baseline', '原始九点扫描 + 网格清除', '先扫描九宫格站点；两次测向后逐格尝试清除，可能出现失败清除尝试，照实计时。', 'grid', reverse=False)
    add('grid_reverse', '九点扫描反向访问', '反转原点之后的九宫格访问顺序，定位和网格清除方式不变。', 'grid', reverse=True)
    labels = {
        'baseline':'七点先搜后清 + 中心定位', 'adaptive_center':'早期交错调度 + 中心定位',
        'adaptive_no_2opt':'早期交错调度 / 关闭2-opt', 'sector_only':'仅启用扇区剪枝',
        'flexible':'扇区剪枝 + 灵活搜索站', 'share_only':'仅启用共享测向',
        'rotation_only':'仅启用环旋转', 'full_center':'完整高级调度 + 中心定位',
    }
    for filename in ['ranking.json','ranking_advanced.json','ranking_final.json']:
        source = 'output/B题第三问/results/'+filename
        for original in json.loads((ROOT/source).read_text(encoding='utf-8')):
            config = asdict(Config(**original['config']))
            row = by_config.get(key(config))
            name = original['name']
            if row is None:
                title = labels.get(name, name)
                if name.startswith('r') and '_a' in name:
                    title = f"早期交错调度 / 环半径{config['rho']:g}m / 补扫面积{config['opportunistic_area']/1e6:g}km²"
                elif name.startswith('full_a'):
                    title = f"完整高级调度 / 补扫面积{config['opportunistic_area']/1e6:g}km²"
                elif name.startswith('negative_'):
                    title = f"负信息裁剪 / {config['local']} / 侧移{config['lateral']:g}m"
                row = add('history_'+name, title, '按历史排名文件恢复完整参数；可与主策略使用同一个自建场景对照。', config=config)
            row['aliases'].append(source+'#'+name)
            row['evidence'].append(dict(source=source, name=name, cases=original['cases'],
                                        mean_s=original['mean_s'], success_rate=original['success_rate']))
    default = asdict(Config())
    if key(default) not in by_config:
        add('controller_defaults', '控制器代码默认参数', '直接使用 Config()；代码默认值与已锁定的主策略参数不同，此项供对照。', config=default)
    provenance = json.loads((HERE/'active_snapshot_source.json').read_text(encoding='utf-8'))
    assert hashlib.sha256((HERE/'active_snapshot.py').read_bytes()).hexdigest() == provenance['sha256'], 'B snapshot fingerprint mismatch'
    for name, weight in [('cost', 0.0), ('balanced', 2.0), ('information', 5.0)]:
        title = '推荐：已验证 Policy B / λ=0' if name == 'cost' else f'Policy B 权重对照 / λ={weight:g}'
        description = ('原报告400场配对全清，平均245.10秒/目标，对照A为254.72；此入口使用相同锁定代码和参数。' if name == 'cost' else
                       '与41号共用锁定B代码，仅改变额外信息奖励权重；用于体验对照，不是400场正式胜者配置。')
        add('active_b_'+name, title, description+'动态测向、多目标测量包和有界信息航点；本地体验仍使用自建v2，单局成绩不等于400场均值。',
            'active', frozen, options={**provenance['selected_options'], 'lambda_info': weight},
            version=provenance['version'], source_sha256=provenance['sha256'])
    from .github_strategies import add_recipes
    add_recipes(add, frozen)
    (HERE/'catalog.json').write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    dest = ROOT/'第三问Policy体验'
    rows = ['# 第三问 Policy 完整清单', '',
            f'共 {len(items)} 种可运行策略。每行都有同编号 Mac `.command` 和 Windows `.cmd`。历史参数按 Config 补全后去重，原名全部保留在 catalog.json。', '',
            '下表的历史均值来自不同训练集或验证集，**不能跨批次直接排名**。只用于了解既往尝试；实际比较请亲自跑相同场景。', '',
            '| 编号 | Policy / 脚本名（不含后缀） | 行为 | 已有证据 |', '|---|---|---|---|']
    for row in items:
        stem=f"{row['number']:02d}_{row['id']}"
        mac=dest/'Mac'/(stem+'.command')
        mac.write_text('#!/bin/bash\nHERE="$(cd "$(dirname "$0")" && pwd)"\nexec /bin/bash "$HERE/_run.sh" --policy '+row['id']+' "$@"\n',encoding='utf-8')
        mac.chmod(0o755)
        win=dest/'Windows'/(stem+'.cmd')
        win.write_bytes(('@echo off\r\ncall "%~dp0_run.cmd" --policy '+row['id']+' %*\r\nexit /b %errorlevel%\r\n').encode('ascii'))
        evidence='；'.join(f"{x['name']}：{x['cases']}场均值{x['mean_s']:.2f}s，成功率{x['success_rate']:.0%}" for x in row['evidence'])
        if row['kind']=='experiment' or row['id']=='frozen':
            evidence += ('；' if evidence else '')+'另有200场配对实验，详见既有 FINAL_REPORT'
        if row['kind']=='active':
            evidence=('锁定B：原报告400场全清，245.10s/目标，357胜43负；推荐先体验' if row['id']=='active_b_cost' else
                      '锁定B同源权重对照；λ=2/5来自48场训练，不冒用λ=0的400场成绩')
        if not evidence:
            evidence=('GitHub 新增；v2 配对测评见 Benchmark新增策略' if row['kind']=='github' else
                      '旧模拟器基线（有意允许多次试清除）' if row['kind']=='grid' else '代码默认配置，不视为独立调优结果')
        rows.append(f"| {row['number']:02d} | [{stem}](Mac/{stem}.command) | {row['title']} | {evidence} |")
    rows += ['', '## 去重与命名说明', '',
             '- 第一批 `r1125_a2400` = 第二批 `fixed_selected`。',
             '- 两批的 `baseline` 参数相同，均指七点扫描控制器；不是原始九点网格基线。',
             '- 第二批 `full_a2400` = 第三批 `previous_best`。',
             '- 第三批 `negative_lookahead_30` = 当前 `frozen`。',
             '- 41 是本轮400场验证过的锁定B（λ=0），42–43保留λ=2/5权重对照；源码和完整参数指纹见 `b3_policy_lab/active_snapshot_source.json`。保持保证接收，与第二问允许 no_signal 的 Policy B 不同。',
             '- 历史 Benchmark1000 对应更新前快照，不是新版本的重新测评；旧实现和配方保存在 `b3_policy_lab/archive/pre_locked_b/`。',
             '- `controller_defaults` 只代表当前代码默认值，不冒充已跑过的历史配置。',
             '- 环搜索半径、补扫阈值、侧移长度等参数变体也逐个提供脚本，方便完整体验。', '',
             '## 已讨论、但尚不能作为完整第三问 Policy 运行', '',
             '| 方向 | 当前证据与缺口 |', '|---|---|',
             '| 第二问 Policy A（保证接收） | 第二問已有固定第二点优化；第三问主策略包含保证接收的定位思路，但不能把第二问最优第二点等同于整局最短时间。 |',
             '| 第二问 Policy B（主动允许 no_signal） | `output/B题第二问/code/active_policy.py` 有联合状态和首次扇形选点；对应报告第7节明确尚未完成第三问控制器。需要后续非凸/联合状态更新、连续清除证书和搜索调度。 |',
             '| Policy C / 主动感知后续改进 | B 已完成400场配对及1600次消融。动态布站和航点有总体收益；C尚未实现，41号仍为已验证B。 |',
             '| 面积代理 / 第二问 FIM固定选点迁移 | 第二问相关几何目标尚未独立接入整局；主动感知 B 已将 FIM 用作候选位置排序，见41–43，不能混称为同一实现。 |', '',
             '这些方向保留供体验后讨论，不放置会悄悄退回主策略的假入口。本次范围是整理并打通已有实现；未联网扩展文献，也未声称穷尽所有可能策略。', '',
             '## 证据入口', '',
             '- [锁定B版本说明与成绩口径](../b3_policy_lab/ACTIVE_B.md)',
             '- [12策略既有配对报告](../policy_experiments/FINAL_REPORT.md)',
             '- [三批原优化脚本](../output/B题第三问/code/optimize3.py)（不要为体验运行优化脚本，它们会重写选定配置）',
             '- [完整参数、别名和成绩来源](../b3_policy_lab/catalog.json)',
             '- [第二问 Policy B 扩展报告](../output/B题第二问/B题第二问_PolicyB无信号扩展报告.md)',
             '- [第二问文献迁移依据](../output/B题第二问/文献驱动增量优化/文献精读与迁移依据.md)',
             '- [原始九点网格基线说明](../output/B题第三问/simulator_v2/BASELINE.md)', '']
    (dest/'Policy完整清单.md').write_text('\n'.join(rows),encoding='utf-8')
    print(f'Generated {len(items)} policies and {2*len(items)} launchers.')


if __name__=='__main__':
    main()
