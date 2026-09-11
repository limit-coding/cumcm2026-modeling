# 01与41机制迁移实验

用户确认比较01、41（42为笔误）。在既有原生评价器中拆分迁移，不新建模拟器或生成完整论文。

- [设计审查](DESIGN_REVIEW.md)：优势、局限、适配方式。
- [预先实验计划](PLAN.md)：12配置、开发/确认分离、历史反例与采用门槛。
- [来源留存](SOURCES.md)：用户源码、设计方案、论文与项目的实际阅读范围。
- [结果](RESULTS.md)：完成后由根目录analyze_transfer.py生成，未生成表示还在实验。

`reference_b.py`是41锁定原字节副本；transfer_policy.py是观测接口适配与本地融合。experiment.py复用既有run_stability评价器，控制器从不接收场景真值。源码及参数在首次运行时冻结。原始逐场结果为results/*.jsonl，每阶段设计清单保存全部作业；代表场景及所有失败保留完整日志。每次运行都执行几何包含与独立计时检查。

复現顺序（在新的副本/输出目录执行，现存阶段拒绝覆盖）：

```text
python output/01_41机制迁移实验/experiment.py --stage smoke
python verify_transfer.py
python output/01_41机制迁移实验/experiment.py --stage dev
python output/01_41机制迁移实验/experiment.py --stage regression
python analyze_transfer.py select
python output/01_41机制迁移实验/experiment.py --stage test
python output/01_41机制迁移实验/experiment.py --stage stress
# 其它实验停止后再执行CPU阶段
python output/01_41机制迁移实验/experiment.py --stage cpu --workers 1
python analyze_transfer.py analyze
```

CPU以同机串行结果计，不拿并行墙钟时间当模型计算优劣。旧01/41对比、停止实验与网页发布各自保留版本，不混算数据。新方案只有全部门槛通过才纳入推荐。

## 本轮已通过并接入的版本

`bounded`已通过所有预设门槛：700新场景平均234.974秒/源，相对旧本地改善3.585%，95%区间3.296%—3.880%，617/700场更快。根目录run_research_model.py的第三问默认已使用该版；--baseline仍可回放旧本地。新版工厂released_transfer_model.py只接收公开动作接口，每次创建前核对冻结源码/配置哈希。六个工厂回放与确认集动作、时间一致，另用公共日志分析器独立核算费用。

```text
python run_research_model.py --mode 3 --seed 42 --count 13
python run_research_model.py --mode 3 --seed 42 --count 13 --baseline
python run_transfer_model.py --strategy 01 --seed 42 --count 13
python run_transfer_model.py --strategy 41 --seed 42 --count 13
```

上述命令每次创建带时间戳的新日志目录，避免覆盖同种子的旧记录。程序时间使用time.monotonic测得的单进程墙钟耗时，并非操作系统CPU时间计数。网页与第四问仍按各自已验证版本运行，本轮没有把全向保证接收规则直接移到定向源。

源码快照source_snapshot.zip保留测试时101个源码/配置文件的原始字节。Git暂存版本中48个文件只存在CRLF/LF差异，已逐一核对；发布工厂只兼容这种换行差异，其他内容改变仍拒绝。若要跨平台逐字节重建原实验，请在**新建的复现实验副本**中解压该快照覆盖对应源码，然后按原环境运行；不要覆盖当前工作目录的历史记录。数值库/操作系统差异仍可能影响浮点决策，本轮未在Mac复跑700场。归档审核与换行兼容检查由archive_transfer_sources.py和verify_transfer_newlines.py完成。
