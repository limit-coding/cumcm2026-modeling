# B题论文：Bounded / Combo+

本项目是按现有代码与实验记录完成的整篇论文工作稿。第三问选用 Bounded，第四问选用 Combo+（fraction35）。官方演练和正式测试结果依约保留“待同步”，AI使用详情中的历史记录及人工核验须在提交前补全。

## 在 Overleaf 查看

1. 新建项目 → 上传项目，选择整个 ZIP。
2. 主文件选 `main.tex`，编译器选 **XeLaTeX**，建议 TeX Live 2025。
3. 点击重新编译。项目已附所有论文图形、LaTeX类文件与需要的代码字体；无需上传本机字体，无需运行 Python。

`main.tex` 是完整论文，含完整源程序附录。代码附录较长，用于保留复现链路；正文页数单独计数。若只想编辑阅读正文，可临时在 `sections/10_appendix.tex` 中注释最后一行 `\input{sections/11_source_listings}`，正式整理时恢复。

`ai_usage.tex` 是独立 AI 详情的可编辑稿，编译结果对应 `AI工具使用详情.pdf`；其中“待补充”明确表示尚未完成团队人工确认，不可直接作为最终披露材料提交。

## 补入官方结果

- 官方演练汇总：`tables/official_practice.tex`。
- 第三问三次正式测试：`tables/formal_q3.tex`。
- 第四问三次正式测试：`tables/formal_q4.tex`。
- 逐案例整理表头：`data/official_practice_template.csv`、`data/formal_results_template.csv`。

“待同步”不等于“尚未测试”。正式案例编号、清除数、平均时间、程序运行时间必须与对应正式记录一致；日志保留原始导出文件名。本地统计不能替代官方演练或正式成绩。同步后也要修改摘要与第八、九节中有关记录状态的句子。

## 本地重建与核验

环境：Python 3.12；NumPy、SciPy、Shapely 2、Matplotlib。论文编译只需要 TeX，不需要这些 Python 依赖。

```bash
python -m pip install -r requirements.txt
python scripts/rebuild_tables_figures.py
python scripts/check_reproduction.py
latexmk -xelatex main.tex
```

第二问程序首次导入时会调用 C++17 编译器构建 `sweep.cpp` 的平台动态库。Linux/macOS 可直接使用 `c++`；Windows 需可用的相应 C++ 工具链。预编译的本机动态库未打包。

- `rebuild_tables_figures.py` 从保存的逐案例数据重建两张主表和两张新增图，并校验原统计；它不会运行模拟器。
- `check_reproduction.py` 在独立进程中运行每问一个确定性算例。它检查第三、四问案例完成状态及完整耗时与保存值相同，不声称重跑所有大规模实验。
- 第三问抽取案例的路径／频道顺序与历史记录相同；坐标的最大差异约 8.46e-11 m，故原始浮点 JSON 哈希可不同，微秒计费结果一致。
- 完整模拟器源码与策略依赖保留在 `source/`。`data/source_files.json` 是交付源码清单；`data/listed_programs.json` 是正文附录中的完整模块映射。字节相同的重复模块在附录只打印一次，并列出别名。

第三问冻结实验驱动：在 `source/` 下执行 `python output/01_41机制迁移实验/experiment.py --stage test --workers 4`。实验驱动拒绝覆盖已有结果；测试、开发与压力场景的配置和种子已保留。若要从原始驱动重新生成某阶段，应在独立副本中运行。

第四问单案例入口：在 `source/` 下执行：

```bash
python run_b4_policy.py --policy github_plus --seed 942000 --count 10 --no-open
```

大规模第四问实验可查看 `source/q4_combo_refinement/experiment.py --help` 与 `design.json`。原归档中的报告构建等历史辅助文件为保留版本校验而附带；本项目论文图表以 `scripts/` 为准。不会自动连接或启动官方正式测试。

## 证据与检查边界

- 第三问：700个冻结配对场景、4策略；分层配对区间按源数重抽样。
- 第四问：350个留出场景、50个种子族；135个压力场景、9个种子块。区间按种子块重抽样，未把嵌套场景视为完全独立。
- 新稿阶段已重汇总全部主表，重算两个关键几何例，抽取两个策略案例运行；未重新执行原有所有大规模实验。
- 第一、二问及连续覆盖记录中的历史验证数字保留其原范围，不充作新策略测试。
- 稿件不宣称全球最优、逐案例更快或官方测评已经完成。Combo+在压力集上没有稳定平均优势。

格式核对依据：2026年全国大学生数学建模竞赛官方论文格式规范及AI使用规定。正文无目录、无身份页，页码自摘要起连续；完整源程序列于附录。正式提交还须补齐测评记录、原名日志、完整AI使用及人工核验材料，并核对赛区具体要求。

## 字体及模板

中文使用 TeX Live 自带 Fandol 字体，正文拉丁字体使用 TeX Gyre Termes，代码使用随包的 DejaVu Sans Mono。DejaVu 许可见 `fonts/LICENSE_DEJAVU.txt`。`cumcmthesis.cls` 在原模板基础上修改为可移植字体配置；原有许可证保留在文件内。
