"""Regenerate recipes and launchers from saved historical configurations."""
from dataclasses import asdict
import json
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
    from .active_snapshot import Options
    for name, weight in [('cost', 0.0), ('balanced', 2.0), ('information', 5.0)]:
        add('active_b_'+name, f'主动感知 B / 信息权重{weight:g}',
            '动态测向位置、多目标测量包和有界信息航点；体验快照，尚不代表正式优胜配置。保持保证接收，不是第二问主动no_signal。',
            'active', frozen, options=asdict(Options(lambda_info=weight)))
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
            evidence='新主动感知体验快照；权重来自 active_policy_b/train_options.json，非正式胜者'
        if not evidence:
            evidence='旧模拟器基线（有意允许多次试清除）' if row['kind']=='grid' else '代码默认配置，不视为独立调优结果'
        rows.append(f"| {row['number']:02d} | [{stem}](Mac/{stem}.command) | {row['title']} | {evidence} |")
    rows += ['', '## 去重与命名说明', '',
             '- 第一批 `r1125_a2400` = 第二批 `fixed_selected`。',
             '- 两批的 `baseline` 参数相同，均指七点扫描控制器；不是原始九点网格基线。',
             '- 第二批 `full_a2400` = 第三批 `previous_best`。',
             '- 第三批 `negative_lookahead_30` = 当前 `frozen`。',
             '- 41–43 是 `active_policy_b/policy.py` 的体验快照，指纹见 `b3_policy_lab/active_snapshot_source.json`；不随正在开发的原文件自动变化。它保持保证接收，与第二问允许 no_signal 的 Policy B 不同。',
             '- `controller_defaults` 只代表当前代码默认值，不冒充已跑过的历史配置。',
             '- 环搜索半径、补扫阈值、侧移长度等参数变体也逐个提供脚本，方便完整体验。', '',
             '## 已讨论、但尚不能作为完整第三问 Policy 运行', '',
             '| 方向 | 当前证据与缺口 |', '|---|---|',
             '| 第二问 Policy A（保证接收） | 第二問已有固定第二点优化；第三问主策略包含保证接收的定位思路，但不能把第二问最优第二点等同于整局最短时间。 |',
             '| 第二问 Policy B（主动允许 no_signal） | `output/B题第二问/code/active_policy.py` 有联合状态和首次扇形选点；对应报告第7节明确尚未完成第三问控制器。需要后续非凸/联合状态更新、连续清除证书和搜索调度。 |',
             '| 主动感知 B 后续消融 | 41–43 已接入本次出现的完整实现快照；原 PROTOCOL 还讨论了禁航点、禁动态位置、禁 VOI 消融，尚未作为已完成实验宣称效果。 |',
             '| 面积代理 / 第二问 FIM固定选点迁移 | 第二问相关几何目标尚未独立接入整局；主动感知 B 已将 FIM 用作候选位置排序，见41–43，不能混称为同一实现。 |', '',
             '这些方向保留供体验后讨论，不放置会悄悄退回主策略的假入口。本次范围是整理并打通已有实现；未联网扩展文献，也未声称穷尽所有可能策略。', '',
             '## 证据入口', '',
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
