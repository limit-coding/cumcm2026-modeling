# 第三问 Policy 完整清单

共 72 种可运行策略。每行都有同编号 Mac `.command` 和 Windows `.cmd`。历史参数按 Config 补全后去重，原名全部保留在 catalog.json。

下表的历史均值来自不同训练集或验证集，**不能跨批次直接排名**。只用于了解既往尝试；实际比较请亲自跑相同场景。

| 编号 | Policy / 脚本名（不含后缀） | 行为 | 已有证据 |
|---|---|---|---|
| 01 | [01_frozen](Mac/01_frozen.command) | 当前主策略 | negative_lookahead_30：48场均值249.15s，成功率100%；另有200场配对实验，详见既有 FINAL_REPORT |
| 02 | [02_frozen_schedule_rollout](Mac/02_frozen_schedule_rollout.command) | 主调度 + 单步前瞻 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 03 | [03_frozen_schedule_gain](Mac/03_frozen_schedule_gain.command) | 主调度 + 单位时间定位收益 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 04 | [04_pdf_immediate_frozen](Mac/04_pdf_immediate_frozen.command) | 逐频道搜索 / 立即清除 / 原定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 05 | [05_pdf_immediate_gain](Mac/05_pdf_immediate_gain.command) | 逐频道搜索 / 立即清除 / 收益定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 06 | [06_pdf_immediate_rollout](Mac/06_pdf_immediate_rollout.command) | 逐频道搜索 / 立即清除 / 前瞻定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 07 | [07_pdf_deferred_frozen](Mac/07_pdf_deferred_frozen.command) | 逐频道搜索 / 最后批量清除 / 原定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 08 | [08_pdf_deferred_gain](Mac/08_pdf_deferred_gain.command) | 逐频道搜索 / 最后批量清除 / 收益定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 09 | [09_pdf_deferred_rollout](Mac/09_pdf_deferred_rollout.command) | 逐频道搜索 / 最后批量清除 / 前瞻定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 10 | [10_pdf_hybrid_frozen](Mac/10_pdf_hybrid_frozen.command) | 逐频道搜索 / 顺路清除 / 原定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 11 | [11_pdf_hybrid_gain](Mac/11_pdf_hybrid_gain.command) | 逐频道搜索 / 顺路清除 / 收益定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 12 | [12_pdf_hybrid_rollout](Mac/12_pdf_hybrid_rollout.command) | 逐频道搜索 / 顺路清除 / 前瞻定位 | 另有200场配对实验，详见既有 FINAL_REPORT |
| 13 | [13_grid_baseline](Mac/13_grid_baseline.command) | 原始九点扫描 + 网格清除 | 旧模拟器基线（有意允许多次试清除） |
| 14 | [14_grid_reverse](Mac/14_grid_reverse.command) | 九点扫描反向访问 | 旧模拟器基线（有意允许多次试清除） |
| 15 | [15_history_r1125_a2400](Mac/15_history_r1125_a2400.command) | 早期交错调度 / 环半径1125m / 补扫面积2.4km² | r1125_a2400：24场均值312.16s，成功率100%；fixed_selected：48场均值302.64s，成功率100% |
| 16 | [16_history_r1125_a1200](Mac/16_history_r1125_a1200.command) | 早期交错调度 / 环半径1125m / 补扫面积1.2km² | r1125_a1200：24场均值314.72s，成功率100% |
| 17 | [17_history_r1250_a2400](Mac/17_history_r1250_a2400.command) | 早期交错调度 / 环半径1250m / 补扫面积2.4km² | r1250_a2400：24场均值316.96s，成功率100% |
| 18 | [18_history_r1400_a1200](Mac/18_history_r1400_a1200.command) | 早期交错调度 / 环半径1400m / 补扫面积1.2km² | r1400_a1200：24场均值317.24s，成功率100% |
| 19 | [19_history_r1250_a1200](Mac/19_history_r1250_a1200.command) | 早期交错调度 / 环半径1250m / 补扫面积1.2km² | r1250_a1200：24场均值317.53s，成功率100% |
| 20 | [20_history_adaptive_no_2opt](Mac/20_history_adaptive_no_2opt.command) | 早期交错调度 / 关闭2-opt | adaptive_no_2opt：24场均值318.13s，成功率100% |
| 21 | [21_history_r1400_a400](Mac/21_history_r1400_a400.command) | 早期交错调度 / 环半径1400m / 补扫面积0.4km² | r1400_a400：24场均值318.94s，成功率100% |
| 22 | [22_history_r1125_a400](Mac/22_history_r1125_a400.command) | 早期交错调度 / 环半径1125m / 补扫面积0.4km² | r1125_a400：24场均值319.64s，成功率100% |
| 23 | [23_history_r1250_a400](Mac/23_history_r1250_a400.command) | 早期交错调度 / 环半径1250m / 补扫面积0.4km² | r1250_a400：24场均值322.16s，成功率100% |
| 24 | [24_history_r1400_a2400](Mac/24_history_r1400_a2400.command) | 早期交错调度 / 环半径1400m / 补扫面积2.4km² | r1400_a2400：24场均值326.67s，成功率100% |
| 25 | [25_history_adaptive_center](Mac/25_history_adaptive_center.command) | 早期交错调度 + 中心定位 | adaptive_center：24场均值334.11s，成功率100% |
| 26 | [26_history_baseline](Mac/26_history_baseline.command) | 七点先搜后清 + 中心定位 | baseline：24场均值392.37s，成功率100%；baseline：48场均值375.65s，成功率100% |
| 27 | [27_history_full_a2400](Mac/27_history_full_a2400.command) | 完整高级调度 / 补扫面积2.4km² | full_a2400：48场均值254.63s，成功率100%；previous_best：48场均值254.63s，成功率100% |
| 28 | [28_history_full_a4000](Mac/28_history_full_a4000.command) | 完整高级调度 / 补扫面积4km² | full_a4000：48场均值254.63s，成功率100% |
| 29 | [29_history_full_a1600](Mac/29_history_full_a1600.command) | 完整高级调度 / 补扫面积1.6km² | full_a1600：48场均值255.09s，成功率100% |
| 30 | [30_history_full_a800](Mac/30_history_full_a800.command) | 完整高级调度 / 补扫面积0.8km² | full_a800：48场均值257.13s，成功率100% |
| 31 | [31_history_share_only](Mac/31_history_share_only.command) | 仅启用共享测向 | share_only：48场均值258.99s，成功率100% |
| 32 | [32_history_full_center](Mac/32_history_full_center.command) | 完整高级调度 + 中心定位 | full_center：48场均值262.55s，成功率100% |
| 33 | [33_history_rotation_only](Mac/33_history_rotation_only.command) | 仅启用环旋转 | rotation_only：48场均值298.88s，成功率100% |
| 34 | [34_history_flexible](Mac/34_history_flexible.command) | 扇区剪枝 + 灵活搜索站 | flexible：48场均值299.95s，成功率100% |
| 35 | [35_history_sector_only](Mac/35_history_sector_only.command) | 仅启用扇区剪枝 | sector_only：48场均值302.64s，成功率100% |
| 36 | [36_history_negative_lookahead_60](Mac/36_history_negative_lookahead_60.command) | 负信息裁剪 / lookahead / 侧移60m | negative_lookahead_60：48场均值252.98s，成功率100% |
| 37 | [37_history_negative_lookahead_100](Mac/37_history_negative_lookahead_100.command) | 负信息裁剪 / lookahead / 侧移100m | negative_lookahead_100：48场均值256.89s，成功率100% |
| 38 | [38_history_negative_lookahead_160](Mac/38_history_negative_lookahead_160.command) | 负信息裁剪 / lookahead / 侧移160m | negative_lookahead_160：48场均值258.06s，成功率100% |
| 39 | [39_history_negative_center_60](Mac/39_history_negative_center_60.command) | 负信息裁剪 / center / 侧移60m | negative_center_60：48场均值260.11s，成功率100% |
| 40 | [40_controller_defaults](Mac/40_controller_defaults.command) | 控制器代码默认参数 | 代码默认配置，不视为独立调优结果 |
| 41 | [41_active_b_cost](Mac/41_active_b_cost.command) | 推荐：已验证 Policy B / λ=0 | 锁定B：原报告400场全清，245.10s/目标，357胜43负；推荐先体验 |
| 42 | [42_active_b_balanced](Mac/42_active_b_balanced.command) | Policy B 权重对照 / λ=2 | 锁定B同源权重对照；λ=2/5来自48场训练，不冒用λ=0的400场成绩 |
| 43 | [43_active_b_information](Mac/43_active_b_information.command) | Policy B 权重对照 / λ=5 | 锁定B同源权重对照；λ=2/5来自48场训练，不冒用λ=0的400场成绩 |
| 44 | [44_github_exact](Mac/44_github_exact.command) | 定位增量 / exact | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 45 | [45_github_center](Mac/45_github_center.command) | 定位增量 / center | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 46 | [46_github_center_exact](Mac/46_github_center_exact.command) | 定位增量 / center_exact | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 47 | [47_github_common8](Mac/47_github_common8.command) | 扫描点密度 / common8 | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 48 | [48_github_common9](Mac/48_github_common9.command) | 扫描点密度 / common9 | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 49 | [49_github_free8](Mac/49_github_free8.command) | 扫描点密度 / free8 | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 50 | [50_github_free9](Mac/50_github_free9.command) | 扫描点密度 / free9 | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 51 | [51_github_p1_fixed](Mac/51_github_p1_fixed.command) | 逐频道双 Policy / p1_fixed | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 52 | [52_github_p2_fixed](Mac/52_github_p2_fixed.command) | 逐频道双 Policy / p2_fixed | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 53 | [53_github_p1_dynamic](Mac/53_github_p1_dynamic.command) | 逐频道双 Policy / p1_dynamic | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 54 | [54_github_p2_dynamic](Mac/54_github_p2_dynamic.command) | 逐频道双 Policy / p2_dynamic | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 55 | [55_github_tri_pool](Mac/55_github_tri_pool.command) | 交替点组 / tri_pool | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 56 | [56_github_tri_stage](Mac/56_github_tri_stage.command) | 交替点组 / tri_stage | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 57 | [57_github_tri_adaptive](Mac/57_github_tri_adaptive.command) | 交替点组 / tri_adaptive | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 58 | [58_github_square_pool](Mac/58_github_square_pool.command) | 交替点组 / square_pool | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 59 | [59_github_square_stage](Mac/59_github_square_stage.command) | 交替点组 / square_stage | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 60 | [60_github_square_adaptive](Mac/60_github_square_adaptive.command) | 交替点组 / square_adaptive | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 61 | [61_github_square_rr](Mac/61_github_square_rr.command) | 交替点组 / square_rr | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 62 | [62_github_hybrid](Mac/62_github_hybrid.command) | 融合优化消融 / hybrid | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 63 | [63_github_region](Mac/63_github_region.command) | 融合优化消融 / region | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 64 | [64_github_route](Mac/64_github_route.command) | 融合优化消融 / route | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 65 | [65_github_step](Mac/65_github_step.command) | 融合优化消融 / step | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 66 | [66_github_region_route](Mac/66_github_region_route.command) | 融合优化消融 / region_route | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 67 | [67_github_region_step](Mac/67_github_region_step.command) | 融合优化消融 / region_step | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 68 | [68_github_route_step](Mac/68_github_route_step.command) | 融合优化消融 / route_step | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 69 | [69_github_all](Mac/69_github_all.command) | 融合优化消融 / all | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 70 | [70_github_bound_original](Mac/70_github_bound_original.command) | 数量上界 / bound_original | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 71 | [71_github_bound_all](Mac/71_github_bound_all.command) | 数量上界 / bound_all | GitHub 新增；v2 配对测评见 Benchmark新增策略 |
| 72 | [72_github_guarded_all](Mac/72_github_guarded_all.command) | 最终融合推荐 / guarded_all | GitHub 新增；v2 配对测评见 Benchmark新增策略 |

## 去重与命名说明

- 第一批 `r1125_a2400` = 第二批 `fixed_selected`。
- 两批的 `baseline` 参数相同，均指七点扫描控制器；不是原始九点网格基线。
- 第二批 `full_a2400` = 第三批 `previous_best`。
- 第三批 `negative_lookahead_30` = 当前 `frozen`。
- 41 是本轮400场验证过的锁定B（λ=0），42–43保留λ=2/5权重对照；源码和完整参数指纹见 `b3_policy_lab/active_snapshot_source.json`。保持保证接收，与第二问允许 no_signal 的 Policy B 不同。
- 历史 Benchmark1000 对应更新前快照，不是新版本的重新测评；旧实现和配方保存在 `b3_policy_lab/archive/pre_locked_b/`。
- `controller_defaults` 只代表当前代码默认值，不冒充已跑过的历史配置。
- 环搜索半径、补扫阈值、侧移长度等参数变体也逐个提供脚本，方便完整体验。

## 已讨论、但尚不能作为完整第三问 Policy 运行

| 方向 | 当前证据与缺口 |
|---|---|
| 第二问 Policy A（保证接收） | 第二問已有固定第二点优化；第三问主策略包含保证接收的定位思路，但不能把第二问最优第二点等同于整局最短时间。 |
| 第二问 Policy B（主动允许 no_signal） | `output/B题第二问/code/active_policy.py` 有联合状态和首次扇形选点；对应报告第7节明确尚未完成第三问控制器。需要后续非凸/联合状态更新、连续清除证书和搜索调度。 |
| Policy C / 主动感知后续改进 | B 已完成400场配对及1600次消融。动态布站和航点有总体收益；C尚未实现，41号仍为已验证B。 |
| 面积代理 / 第二问 FIM固定选点迁移 | 第二问相关几何目标尚未独立接入整局；主动感知 B 已将 FIM 用作候选位置排序，见41–43，不能混称为同一实现。 |

这些方向保留供体验后讨论，不放置会悄悄退回主策略的假入口。本次范围是整理并打通已有实现；未联网扩展文献，也未声称穷尽所有可能策略。

## 证据入口

- [锁定B版本说明与成绩口径](../b3_policy_lab/ACTIVE_B.md)
- [12策略既有配对报告](../policy_experiments/FINAL_REPORT.md)
- [三批原优化脚本](../output/B题第三问/code/optimize3.py)（不要为体验运行优化脚本，它们会重写选定配置）
- [完整参数、别名和成绩来源](../b3_policy_lab/catalog.json)
- [第二问 Policy B 扩展报告](../output/B题第二问/B题第二问_PolicyB无信号扩展报告.md)
- [第二问文献迁移依据](../output/B题第二问/文献驱动增量优化/文献精读与迁移依据.md)
- [原始九点网格基线说明](../output/B题第三问/simulator_v2/BASELINE.md)
