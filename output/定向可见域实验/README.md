# 第四问：从保证可见性重新改进，未确认稳定收益

在重新比较01与41、保留小幅费用优化之后，本轮进一步检索了视场约束、角覆盖、区间推断与主动定位资料，推导并实现“历史正观测保证可见域”。比较六个新组合后，**不将它们加入默认策略，继续使用exact**。

开发集选择的cost_pair，在10–16源各100个全新配对场景中，当前版458.8921、候选458.8835秒/源，平均节省0.001879%；95%区间[-0.006583%, 0.011660%]。这个差异不足以证明稳定进步。最坏确认场景慢0.974%，最慢5%均值也略有增加。

- [方案、触发条件与预先门槛](PLAN.md)
- [分源数结果、开发消融与可视化](RESULTS.md)
- [为何不采用，以及与01/41的关系](REVIEW.md)
- [连续保证可见域的证明](PROOF.md) · [9项来源及实际阅读范围](SOURCES.md)
- [逐场确认数据](results/confirmation_cases.csv) · [配对分源数置信区间](results/paired_by_count.csv)

## 新机制是什么

过去收到信号的点、真实源都在同一个凸接收区域内。利用这个性质，从包含真实源的完整位置多边形推导一个下一检测点区域，使区域内任意点都能保证满足未知朝向和接收距离。这个绿色区域是**检测点的候选集合**，不能拿来替代橙色的源位置可行域。

![几何示意，不是性能样本](figures/visible_region.png)

在该区域里分别尝试：靠近定位中心、按41的有限分支费用代理选点、仅接受路程不增且预测收缩明显的点；再分别搭配最近两次/全部历史正观测，共六个组合。所有新测量正常计费，失败与静默保留，原双探针和完整覆盖兜底仍在。

## 使用与复现

当前推荐入口没有更换：

```sh
python run_research_model.py --mode 4 --count 13 --seed 42
```

本轮研究入口支持同场回放。下面复现最坏确认反例，第一条是当前exact，第二条是未采用的cost_pair：

```sh
python run_visibility_model.py --strategy local --count 11 --seed 140201074 --layout clustered --error smooth --profile 3
python run_visibility_model.py --strategy candidate --count 11 --seed 140201074 --layout clustered --error smooth --profile 3
```

结果分别为5795.326516和5851.768353秒，两者均清除11/11。省略strategy或使用recommended仍运行当前exact。研究入口检查冻结源码，并允许Git换行差异；每次手动运行生成独立时间戳日志目录。本轮实际在Windows运行，未声称已在Mac实测。

本轮完成2674次预设策略运行，另有7次基线身份回放、2次最坏反例完整回放和2次CLI回放，共2685次实际策略运行。还进行了400组几何属性检查。57份代表性和历史公开动作日志共13127项动作独立核验计费；不是把少量完整日志审计说成全700对逐动作重放。所有预设场景均由原评测包装检查完整清除、真实源包含和独立微秒计时。

全量复现请建立新的研究工作副本、恢复source_snapshot.zip的冻结源码并保留原证据，再使用新的结果目录。按PLAN顺序执行experiment.py的smoke/dev/regression，analyze_visibility.py select，test/stress/cpu(workers=1)，再analyze与audit。已有阶段文件会拒绝覆盖。selected.json在确认前锁定，没有看完确认集再换候选。源码字节、换行兼容哈希和交付清单分别保存在source_snapshot.zip、canonical_source_hashes.json、delivery_manifest.json。

本轮对照使用新的种子，不能将本表均值和上一轮458.116756直接相减当作版本收益。所有性能来自现有本地合成引擎；保留研究模块与负结果，不等于把它接入默认策略。未生成完整论文、Word或PDF。
