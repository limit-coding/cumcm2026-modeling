# 第四问重新对比 01/41：保留小幅、稳定的费用优化

本轮重新分析 01、41 的机制，实际测试 **13 个方案**，最终只采纳 `exact`：保留 q4_combo 的搜索、定向探针和清除决策，删除已证明不存在频道的剩余扫描，优化同点共享批次的换频顺序。

在 10–16 源各 100 个独立配对场景中，原本地 458.209215 秒/源，exact 458.116756 秒/源，平均节省 **0.020178%**，95% 区间 [0.016992%, 0.023367%]；92 场更快、608 场相同、0 场变慢。收益很小，主要集中在发现第16源后，不能称为算法效率的大幅突破。

- [与 01/41 的重新比较、13 方案及提前门槛](PLAN.md)
- [分源数数据、候选取舍和可视化](RESULTS.md)
- [支配证明、零收益模块与限制](REVIEW.md)
- [逐场动作审计](results/dominance_cases.jsonl) · [审计总表](results/dominance_audit.json)
- [确认 CSV](results/confirmation_cases.csv) · [原始确认数据](results/test.jsonl)

## 使用当前推荐

在仓库根目录、已安装本项目依赖的 Python 环境中：

```sh
python run_research_model.py --mode 4 --seed 42 --count 16 --profile 1
python run_q4_redesign_model.py --strategy local --seed 42 --count 16 --profile 1
```

第一条已接入新推荐 exact；第二条使用本轮旧本地 q4_combo，便于同场比较。seed42/16源/profile1 本地总时间4636.564076秒，新推荐4630.564076秒，节省6秒。源数和朝向类型只交给评测端，策略输入仅有公开运输接口与日志回调。

`--strategy candidate` 回放未采纳的 exact_cover15；`--strategy exact` 明确回放费用优化。旧 `run_research_model.py --mode 4 --baseline` 仍指更早的 q4_original，比较本轮旧本地请使用上述 `--strategy local`，不要混淆基线。Windows/Mac 命令形式相同，Python路径和依赖环境按本机设置；本轮实际执行环境是 Windows。

只更新本地研究入口；在线体验站、官方演练脚本和第三问策略没有随本轮更换。第三问入口做了额外回归，仍为 bounded。

## 运行规模和复现

4391 次预设运行：冒烟91、开发1820、历史65、确认2100、压力252、串行耗时63。另有7次原本地身份检查、1400次完整动作重放、6次实际发布工厂核验、4次CLI检查，共 **5808 次实际策略运行**。

700 场确认的base/exact全都重放：191172项保留动作的同点分块多重集和观测一致；仅删除160次有公开16源证据的无源测量，并核验31次共享重排的相同末频道和1秒换频收益。确认场景的所有路线位置块保持一致。其余阶段也逐场核对不变慢、移动长度不变、完整清除及真源包含。

`results/selected.json` 在确认前固定唯一启发式和exact回退分支；没有根据确认结果换第二名。冻结源码/参数/计划见 `results/frozen.json`，原始字节在 `source_snapshot.zip`，Git换行兼容哈希在 `canonical_source_hashes.json`，交付文件哈希在 `delivery_manifest.json`。

复现请建立新的工作副本、恢复快照并使用新的结果目录，保留这里的证据。顺序为 smoke、dev+regression、select、test、stress、cpu(workers=1)、identity、dominance、analyze；正式阶段发现已存在结果会拒绝覆盖。`audit_q4_redesign.py dominance` 会增加1400次运行，不能当作没有实际执行的“静态检查”。

全部数据来自现有合成引擎，不是官方成绩，也不是时变噪声或未知计费规则下的性能承诺。未生成完整论文、Word 或 PDF。
