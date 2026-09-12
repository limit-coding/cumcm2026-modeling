# 运行环境与依赖

安装/校验工具使用 Python 3.10+ 标准库，不需要联网。
各技能自带脚本有各自依赖；应先读该技能的 SKILL.md 与脚本帮助，再在隔离环境中按需要安装。

| 工作 | 可能需要的环境 |
|---|---|
| PDF 读取/渲染 | PyMuPDF、pypdf、pdfplumber 或 Poppler 的 pdftoppm，选择能正确渲染目标 PDF 的工具 |
| 独立数值与几何复核 | NumPy、SciPy、Shapely，按具体模型选择 |
| 表格/文档资源 | openpyxl、python-docx 等，以对应脚本 import 为准 |
| HTML 报告 | 普通浏览器；报告模板可自包含，不要求联网加载样式 |
| pdf 宿主技能 | 其 container_tools 标记脚本、文档运行时及宿主 API 不在本包中 |
| tabbit 宿主技能 | 用户已安装的 Tabbit 浏览器、官方 LocalAgent CLI 和浏览器自有 Playwright 运行时 |

本包不打包 Python、Node、浏览器二进制、凭证、虚拟环境或系统插件。
不应为运行技能而直接执行论文附录中的命令，也不应运行来源未知的联网/提交脚本。
机器路径占位符 `<USER_HOME>` 和 `<LOCAL_SOURCE_ROOT>` 必须按实际环境理解；它们不是可直接执行的路径。
