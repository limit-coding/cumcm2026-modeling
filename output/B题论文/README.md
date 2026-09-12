# B 题 LaTeX 论文说明

主文件：`main.tex`。

本目录只提供 LaTeX 源码及其编译所需的类、字体和 PNG 图，没有生成 Word 或交付 PDF。使用 XeLaTeX 编译；建议连续运行两次以更新交叉引用。

```powershell
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

正式提交前必须完成：

1. 用问题三三次正式测试替换表 `tab:q3official` 的红色占位符；
2. 用问题四三次正式测试替换表 `tab:q4official` 的红色占位符；
3. 把六份官方加密日志按原文件名放入支撑材料；
4. 根据队伍真实情况补全 AI 工具使用详情并人工复核全文；
5. 删除所有 `\TODO{}` 标记，再做最终编译与版面检查。

合成测试、服务器复测、官方演练和正式测试在文中采用不同口径，不能相互替代。

