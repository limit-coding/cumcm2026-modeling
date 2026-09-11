"""Build the Chinese report with editable native Word math and measured results."""
from pathlib import Path
import json, math
from copy import deepcopy
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

ROOT=Path(__file__).resolve().parents[1]
E=json.loads((ROOT/'results/examples.json').read_text())
V=json.loads((ROOT/'results/verification.json').read_text())
B=json.loads((ROOT/'results/benchmarks.json').read_text())
S=json.loads((ROOT/'results/sensitivity.json').read_text())
d=Document()
sec=d.sections[0]
sec.page_width=Inches(8.5);sec.page_height=Inches(11)
sec.top_margin=Inches(.68);sec.bottom_margin=Inches(.65)
sec.left_margin=sec.right_margin=Inches(.75)
sec.footer_distance=Inches(.27)

for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Caption']:
    st=d.styles[name]
    st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0)
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Songti SC')
    for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:
        st.element.rPr.rFonts.attrib.pop(qn('w:'+attr),None)
    for border in st.element.xpath('.//w:pBdr'):
        border.getparent().remove(border)
    st.paragraph_format.space_after=Pt(5)
    st.paragraph_format.line_spacing=1.16
d.styles['Normal'].font.size=Pt(11)
d.styles['Normal'].paragraph_format.line_spacing=Pt(16.5)
d.styles['Subtitle'].font.italic=False
for name,size in [('Title',22),('Subtitle',12),('Heading 1',15),('Heading 2',12),('Caption',9.5)]:
    d.styles[name].font.size=Pt(size)
for name in ['Heading 1','Heading 2']:
    d.styles[name].font.bold=True
    d.styles[name].element.rPr.rFonts.set(qn('w:eastAsia'),'Heiti SC')
    d.styles[name].paragraph_format.space_before=Pt(7)
    d.styles[name].paragraph_format.space_after=Pt(7)
d.styles['Caption'].paragraph_format.space_after=Pt(6)
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=footer.add_run();r.font.size=Pt(9)
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');r._r.addnext(field)
d.core_properties.title='B题第一问交会定位区域直径与覆盖圆计算报告'
d.core_properties.subject='有界测向误差下的凸多边形求交 旋转卡壳 最小覆盖圆'
d.core_properties.author=''
d.core_properties.keywords='数学建模 交会定位 半平面交 旋转卡壳 最小覆盖圆'


def p(text,bold=False):
    q=d.add_paragraph();rr=q.add_run(text);rr.bold=bold
    return q


def h(text,level=1):return d.add_heading(text,level)


def page(title):
    q=h(title);q.paragraph_format.page_break_before=True


def table(headers,rows,widths=None):
    t=d.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER
    t.autofit=False
    if widths:
        for col,w in zip(t.columns,widths):col.width=Inches(w)
    pr=t._tbl.tblPr
    borders=OxmlElement('w:tblBorders')
    for key in ['top','left','bottom','right','insideH','insideV']:
        x=OxmlElement('w:'+key);x.set(qn('w:val'),'single');x.set(qn('w:sz'),'4');x.set(qn('w:color'),'D9D9D9');borders.append(x)
    pr.append(borders)
    for rownum,row in enumerate([headers]+rows):
        cells=t.rows[0].cells if rownum==0 else t.add_row().cells
        if widths:
            for c,w in zip(cells,widths):c.width=Inches(w)
        for i,(c,value) in enumerate(zip(cells,row)):
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tcpr=c._tc.get_or_add_tcPr()
            margins=OxmlElement('w:tcMar')
            for key,val in [('top','60'),('bottom','60'),('left','90'),('right','90')]:
                e=OxmlElement('w:'+key);e.set(qn('w:w'),val);e.set(qn('w:type'),'dxa');margins.append(e)
            tcpr.append(margins)
            if rownum==0:
                sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8EEF2');tcpr.append(sh)
            q=c.paragraphs[0];q.paragraph_format.space_after=Pt(0);q.paragraph_format.line_spacing=Pt(14)
            q.alignment=WD_ALIGN_PARAGRAPH.CENTER if len(str(value))<30 else WD_ALIGN_PARAGRAPH.LEFT
            rr=q.add_run(str(value));rr.font.size=Pt(9.5);rr.bold=rownum==0
        trpr=t.rows[rownum]._tr.get_or_add_trPr()
        no=OxmlElement('w:cantSplit');trpr.append(no)
        if rownum==0:
            rep=OxmlElement('w:tblHeader');trpr.append(rep)
    gap=d.add_paragraph();gap.paragraph_format.space_after=Pt(2)
    gap.paragraph_format.line_spacing=Pt(2)
    gap.add_run().font.size=Pt(1)
    return t


def pic(name,width=6.6,caption=None):
    q=d.add_paragraph();q.alignment=WD_ALIGN_PARAGRAPH.CENTER
    q.paragraph_format.space_after=Pt(2)
    q.paragraph_format.line_spacing=1.0
    q.paragraph_format.keep_with_next=True
    rr=q.add_run();rr.add_picture(str(ROOT/'figures'/name),width=Inches(width))
    inline=rr._r.xpath('.//wp:docPr')[0]
    inline.set('descr',caption or name)
    if caption:
        cp=d.add_paragraph(caption,style='Caption');cp.alignment=WD_ALIGN_PARAGRAPH.CENTER


def code(text):
    for line in text.strip('\n').splitlines():
        q=d.add_paragraph();q.paragraph_format.space_after=Pt(0);q.paragraph_format.line_spacing=Pt(12.3)
        rr=q.add_run(line or ' ');rr.font.name='Menlo';rr.font.size=Pt(9.2)
        rr._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Heiti SC')
    d.add_paragraph().paragraph_format.space_after=Pt(0)


# Native editable OMML structures: subscripts, superscripts, fractions, roots.
def mr(text):
    rr=OxmlElement('m:r');tt=OxmlElement('m:t');tt.text=str(text)
    tt.set(qn('xml:space'),'preserve');rr.append(tt);return rr


def addto(node,items):
    if not isinstance(items,(list,tuple)):items=[items]
    for x in items:node.append(mr(x) if isinstance(x,(str,int,float)) else deepcopy(x))


def sub(base,index):
    z=OxmlElement('m:sSub');e=OxmlElement('m:e');s=OxmlElement('m:sub')
    addto(e,base);addto(s,index);z.extend([e,s]);return z


def sup(base,index):
    z=OxmlElement('m:sSup');e=OxmlElement('m:e');s=OxmlElement('m:sup')
    addto(e,base);addto(s,index);z.extend([e,s]);return z


def frac(a,b):
    z=OxmlElement('m:f');n=OxmlElement('m:num');de=OxmlElement('m:den')
    addto(n,a);addto(de,b);z.extend([n,de]);return z


def root(a):
    z=OxmlElement('m:rad');pr=OxmlElement('m:radPr');dh=OxmlElement('m:degHide');dh.set(qn('m:val'),'1');pr.append(dh)
    de=OxmlElement('m:deg');e=OxmlElement('m:e');addto(e,a);z.extend([pr,de,e]);return z


def under(a,b):
    z=OxmlElement('m:limLow');e=OxmlElement('m:e');lim=OxmlElement('m:lim');addto(e,a);addto(lim,b);z.extend([e,lim]);return z


def eq(*items):
    q=d.add_paragraph();q.alignment=WD_ALIGN_PARAGRAPH.CENTER
    q.paragraph_format.space_before=Pt(2);q.paragraph_format.space_after=Pt(5)
    q.paragraph_format.line_spacing=1.05
    mp=OxmlElement('m:oMathPara');mathnode=OxmlElement('m:oMath');addto(mathnode,list(items));mp.append(mathnode);q._p.append(mp)
    return q


# Page 1
d.add_paragraph('B题第一问计算与算法报告',style='Title')
d.add_paragraph('交会定位区域直径与最小覆盖圆',style='Subtitle')
p('本报告针对所给 B 题第一问，建立示向度误差约束下的交会定位模型，给出可执行算法、正确性证明和可复算的计算结果。所求对象是附录 2 图 2 定义的多边形定位区域。')
h('主要结论',2)
p('每个检测点产生两个闭半平面。对全部半平面按方向排序并用双端队列求交，再用旋转卡壳计算最远顶点对。对于通常的有界二维定位区域，时间复杂度为 O(n log n)，空间复杂度为 O(n)。')
p('“以定位区域直径为直径的圆能够覆盖区域”一般不成立。本文构造了符合 ±1° 测向条件的等边三角形交会区域：区域直径为 40 米，最小覆盖圆直径为 46.188022 米。')
p('覆盖与否可以精确判定：取任意最远顶点对的中点，检查所有顶点到该中点的距离是否均不超过区域直径的一半。若不满足，计算最小覆盖圆。')
h('计算依据与范围',2)
p('第一问没有给出具体检测点数据表，因此不存在一组由题目唯一确定的数值直径。本文的具体数值来自公开列出的构造数据与固定随机种子的算法验证，不属于第三问或第四问的模拟器正式测试结果。')
table(['符号','含义'],[
    ['n，m = 2n','检测点数与对应半平面数'],['Sᵢ，θᵢ','第 i 个检测点坐标与示向度'],
    ['ε = 1°','题设示向度误差的绝对上界'],['P，v₁…vₕ','交会定位区域与逆时针排列的顶点'],
    ['D，a，b','区域直径及一组最远顶点'],['c*，R*','最小覆盖圆的圆心与半径']],[1.6,5.25])
p('角度自正东方向起逆时针计量；坐标、距离和半径均以米为单位。文中“覆盖圆”指包含内部的闭圆盘。')
meta=p('计算日期：2026 年 9 月 10 日。推导、程序与报告经 AI 辅助完成，数值由随附程序实际计算，并经解析算例和独立算法核验。')
meta.paragraph_format.line_spacing=Pt(14)
for run in meta.runs:run.font.size=Pt(9.5)

# Page 2
page('1 从示向度构造精确的半平面模型')
p('对同一干扰源，第 i 次检测给出检测位置 Sᵢ 与示向度 θᵢ。令实际源位置为 x，定义两条误差边界的单位方向向量。计算三角函数前统一将角度换算为弧度。')
eq(sup(sub('u','i'),'−'),' = (cos(',sub('θ','i'),' − ε), sin(',sub('θ','i'),' − ε))')
eq(sup(sub('u','i'),'+'),' = (cos(',sub('θ','i'),' + ε), sin(',sub('θ','i'),' + ε))')
p('定义二维叉积 cross(a,b) = aₓbᵧ − aᵧbₓ。由于误差扇区的开角为 2°，小于 180°，源位置应同时位于下边界左侧和上边界右侧，约束恰好是：')
eq('cross(',sup(sub('u','i'),'−'),', x − ',sub('S','i'),') ≥ 0,     cross(',sup(sub('u','i'),'+'),', x − ',sub('S','i'),') ≤ 0')
p('令法向量为下式，即可将扇区写成两个标准线性不等式。法向量长度均为 1，后续的约束残差因此可以解释为到边界直线的有符号距离。')
eq(sup(sub('a','i'),'−'),' = (sin(',sub('θ','i'),' − ε), −cos(',sub('θ','i'),' − ε))')
eq(sup(sub('a','i'),'+'),' = (−sin(',sub('θ','i'),' + ε), cos(',sub('θ','i'),' + ε))')
eq(sup(sub('a','i'),'−'),' · x ≤ ',sup(sub('a','i'),'−'),' · ',sub('S','i'),',     ',sup(sub('a','i'),'+'),' · x ≤ ',sup(sub('a','i'),'+'),' · ',sub('S','i'))
eq('P = {x ∈ ',sup('ℝ','2'),' : Ax ≤ b} = ',under('⋂','i=1,…,n'),sub('W','i'))
h('模型为何这样建立',2)
p('交会区域是闭半平面的交，所以必为凸集；非空、有界且具有内部时，它是至多含 2n 条边的凸多边形。两条中心示向线的交点只是一个点估计，不能代表题目要求的误差定位区域。上述叉积约束还保留了射线方向，不会把测向机背后的点误纳入。')
p('不假定误差为高斯分布、均匀分布或相互独立。题目只保证误差落在给定区间，故应建立确定性集合约束。同一位置的误差固定，重复加入相同测量不会缩小定位区域。')
h('与目标圆域及接收距离的区别',2)
p('第一问明确要求“多边形定位区域”，本报告按误差扇区交集 P 求解。若再与半径 1800 米的目标圆盘、接收距离上界或 5 米近距离排除条件相交，边界可能出现圆弧或空洞，不再是本报告所求的多边形。程序不以任意大矩形代替无界区域，也不把物理先验偷偷混入直径计算。')

# Page 3
page('2 半平面交算法及求解方案选择')
table(['方法','主要计算量','适用性'],[
    ['边界交点枚举','O(n³)','小规模独立核验，易理解'],
    ['逐条裁剪已有凸多边形','最坏 O(n²)','适合在线更新，须有合法初始边界'],
    ['方向排序与双端队列','O(n log n)','本报告的常规求解算法'],
    ['内点与极对偶凸包','内点求解成本 + O(n log n)','作为独立校核与数值回退']],[2.05,1.65,3.15])
p('将标准约束 a·x ≤ β 的边界定向为 d = (−aᵧ,aₓ)，可行侧位于有向直线左侧。按法向角排序与按 d 的方向角排序仅相差统一旋转，循环顺序相同。法向完全相同时，只保留右端值最小的约束。')
p('两条边界分别为 a·x = β、c·x = δ，记 Δ = aₓcᵧ − aᵧcₓ。在 Δ ≠ 0 时，其交点为：')
eq('x = ',frac('βcᵧ − aᵧδ','Δ'),',     y = ',frac('aₓδ − βcₓ','Δ'))
h('算法 1 有界二维区域的半平面交',2)
code('''输入：m 个半平面 H；法向与右端值已归一化
1  合并法向完全相同的约束，只保留最严格的一条
2  按 atan2(a_y, a_x) 排序，令双端队列 Q 为空
3  对排序后的每个半平面 H 依次执行：
4      当 Q 至少有 2 条边界，且队尾相邻交点不在 H 内：
5          删除 Q 的最后一条边界
6      当 Q 至少有 2 条边界，且队首相邻交点不在 H 内：
7          删除 Q 的第一条边界
8      将 H 的边界加入 Q 队尾
9  若尾部相邻交点不满足首条约束，持续删除队尾
10 若首部相邻交点不满足末条约束，持续删除队首
11 按循环顺序计算 Q 中相邻边界的交点
12 清理重复点与共线中间点，得到逆时针顶点序列 V
13 检查顶点可行性，并返回 V
异常：平行冲突、无内部、无界或数值模糊时转入诊断流程''')
p('排序后的约束只可能使当前可行边界链的两端失效，队列中部仍保留正确的相邻关系。删除的约束不会再次成为最终可行多边形的有效边，因此每条边界至多入队一次、出队一次。排序耗时 O(m log m)，队列维护耗时 O(m)。')
p('代码先利用法向角间的最大圆周间隙筛查可能无界的情形，普通有界数据直接进入上述流程；异常输入通过第 7 节的线性规划诊断处理。')

# Page 4
page('3 用旋转卡壳计算区域直径')
h('直径必由两个顶点取得',2)
p('设 P 是有界凸多边形。任意 x、y ∈ P 均可写为顶点的凸组合，系数非负且分别和为 1。利用三角不等式可得：')
eq('x = ',under('∑','i'),sub('λ','i'),sub('v','i'),',     y = ',under('∑','j'),sub('μ','j'),sub('v','j'))
eq('‖x − y‖ ≤ ',under('∑','i,j'),sub('λ','i'),sub('μ','j'),'‖',sub('v','i'),' − ',sub('v','j'),'‖ ≤ ',under('max','i,j'),'‖',sub('v','i'),' − ',sub('v','j'),'‖')
p('顶点本身又属于 P，故上述上界可以达到。这样便把对连续区域的最大距离优化，严格化为有限顶点对的最大距离问题，不需要网格离散或启发式优化。')
eq('D = ',under('max','x,y∈P'),'‖x − y‖ = ',under('max','i,j'),'‖',sub('v','i'),' − ',sub('v','j'),'‖')
h('卡壳的推进规则',2)
p('对于逆时针边 vᵢvᵢ₊₁，令 Aᵢ(j) 为该边与顶点 vⱼ 构成的两倍三角形面积。沿凸多边形旋转支撑线时，对侧支撑点只会沿一个方向前进；全部对踵点对可在线性时间内扫描。[2]')
eq(sub('A','i'),'(j) = cross(',sub('v','i+1'),' − ',sub('v','i'),', ',sub('v','j'),' − ',sub('v','i'),')')
code('''算法 2 旋转卡壳直径   下标均对 h 取模
输入：逆时针凸多边形顶点 v[0], ..., v[h-1]
1  若 h = 1，返回 0；若 h = 2，返回两端点距离
2  初始化 j = 1，best2 = 0，pair = (0, 0)
3  对 i = 0, ..., h-1：
4      当 A_i(j+1) > A_i(j)，令 j = j+1
5      用 (v[i], v[j]) 和 (v[i+1], v[j]) 更新 best2
6      若 A_i(j+1) = A_i(j)：
7          再检查 (v[i], v[j+1])、(v[i+1], v[j+1])
8  返回 sqrt(best2) 和对应的最远顶点对
注：全过程比较距离平方，最后才开平方''')
p('第 6 至 7 行处理平行对边造成的面积并列，不能省略。经过一次完整旋转，两个指针各前进 O(h) 次，所以直径计算为 O(h)；连同半平面交，常规总复杂度为 O(n log n + h) = O(n log n)。')
p('实现还按法向方向进行支撑点扫描来核验所有约束，避免构造 m×h 的距离矩阵。由此保持 O(n) 工作空间，核验也不改变常规渐近复杂度。')

# Page 5
page('4 同直径圆的覆盖判据与最小覆盖圆')
h('同直径圆不一定存在',2)
p('取任意最远顶点对 a、b，满足 ‖a−b‖ = D。如果半径为 D/2 的圆盘同时包含 a 和 b，三角不等式的两步必须同时取等：')
eq('D = ‖a − b‖ ≤ ‖a − c‖ + ‖c − b‖ ≤ ',frac('D','2'),' + ',frac('D','2'),' = D')
p('所以其圆心只能是 a、b 的中点。圆盘是凸集，因此包含全部顶点等价于包含整个凸多边形。由此得到必要且充分的判据：')
eq('c₀ = ',frac('a + b','2'),',     P ⊆ B(c₀, D/2)  ⇔  ',under('max','j'),'‖',sub('v','j'),' − c₀‖ ≤ ',frac('D','2'))
p('这也证明：若以某一组直径端点的中点为圆心检查失败，另找圆心或改选最远点对也无法得到一个直径为 D 的覆盖圆。检查只需扫描 h 个顶点，耗时 O(h)。')
h('最小覆盖圆及严格界',2)
eq(sup('R','*'),' = ',under('min','c∈ℝ²'),under('max','j'),'‖',sub('v','j'),' − c‖,     ',frac('D','2'),' ≤ ',sup('R','*'),' ≤ ',frac('D',root('3')))
p('左侧下界由最远点对直接给出。最小覆盖圆由两个对径支撑点或三个支撑点决定，且圆心在支撑点的凸包中。若为两点，则 R* = D/2。若为三点，其相邻圆心角之和为 360°，最大者至少为 120°；圆心处于三点凸包内又保证各角不超过 180°，故相应弦长至少为 √3R*。该弦不超过 D，得到右侧上界。等边三角形达到右端等号。')
p('因此最小覆盖圆直径可能比区域直径大，最坏比例为 2/√3 ≈ 1.154701，即增加 15.4701%。D/√3 是存在合适圆心时的半径上界，不表示把该半径放在任意圆心都能覆盖。')
h('算法 3 最小覆盖圆',2)
p('采用随机增量最小覆盖圆算法。[3] 先随机打乱顶点；逐点加入，若新点已在当前圆内则保持不变。若在圆外，则令新点成为边界支撑点并重建此前点集的覆盖圆；若再次遇到外点，则固定两个支撑点；第三个非共线支撑点唯一确定外接圆，共线时使用最远两点。二维支撑点不超过三个，随机排列下期望时间为 O(h)。完整实现保存固定种子以便复现，并在结束时重新计算全部顶点至圆心的最大距离。')
h('与 20 米精确定位条件的联系',2)
p('若机器狗前往最小覆盖圆圆心，一次性保证覆盖整个角度定位区域的准确条件是 R* ≤ 20 米。仅知道 D ≤ 40 米是必要条件，并不充分；仅用 D 构造的统一充分条件是 D ≤ 20√3 ≈ 34.641016 米，并须使用相应覆盖圆圆心。')

# Page 6
page('5 完全符合测向条件的等边三角形反例')
p('取目标三角形顶点 A = (0,0)、B = (40,0)、C = (20,20√3)。沿三条逆时针有向边各向后延长 1000 米设置检测点，示向度分别取该边方向加 1°，角误差半宽仍严格为 1°。')
table(['检测点','x 坐标','y 坐标','示向度'],[
    ['S₁','−1000','0','1°'],['S₂','540','−500√3 ≈ −866.025404','121°'],
    ['S₃','520','520√3 ≈ 900.666420','241°']],[.8,1.1,3.95,1])
p('三个下边界依次给出三角形的三条支撑约束；其交集已经恰好等于三角形 ABC。三个上边界均不会切掉任何三角形顶点，因此不改变交集。')
eq('y ≥ 0,     ',root('3'),'x + y ≤ 40',root('3'),',     y ≤ ',root('3'),'x')
p('以上“不会切掉”的条件可以解析核验：设边长为 s、向后延伸长度为 L，第三顶点相对边方向的最大偏角为 arctan[(√3s/2)/(L+s/2)]。要使该角不超过 2°，只需：')
eq('L ≥ ',frac('s','2'),'(',root('3'),'cot 2° − 1) = 971.988912 米 < 1000 米')
p('可取实际源 G = (20,20√3/3)。其三个真实方位角分别为 0.648595°、120.648595°、240.648595°，与对应示向度相差约 0.351405°。检测距离约 1020.065 米，可选择题设允许的 1200 米有效接收半径，且全部三角形顶点均位于目标圆域内。')
eq('D = 40,     ',sup('c','*'),' = (20, ',frac('20',root('3')), '),     ',sup('R','*'),' = ',frac('40',root('3')),' ≈ 23.094011')
pic('counterexample.png',6.45,'图 1 构造检测点与交会区域  红色虚线圆盘无法覆盖顶点 C')
p('最小覆盖圆直径为 46.188022 米。以 AB 为直径的圆心是 (20,0)，顶点 C 到该圆心为 34.641016 米，明显超过其 20 米半径。结合第 4 节的圆心唯一性，任何其他直径为 40 米的圆盘也不能覆盖此区域。')

# Page 7
page('6 标准双站与三站算例的计算结果')
p('标准双站算例取 S₁ = (−500,0)、S₂ = (500,0)，示向度为 45°、135°，真实源可取 G = (0,500)。首先给出双站交会区域逆时针顶点，保留六位小数。')
vv=E['two_stations']['output']['vertices']
table(['顶点','x / 米','y / 米'],[[str(i+1),f'{0.0 if abs(x)<5e-7 else x:.6f}',f'{y:.6f}'] for i,(x,y) in enumerate(vv)],[.8,2.6,3.45])
p('直径由顶点 2 与顶点 4 取得。此算例可解析求解，因而既能检验半平面求交，也能检验数值直径。对一般误差半宽 ε，有：')
eq(sub('y','min'),' = 500 tan(45° − ε),     ',sub('y','max'),' = 500 tan(45° + ε)')
eq('D = ',sub('y','max'),' − ',sub('y','min'),' = 1000 tan(2ε)')
eq('D = 34.920769,     ',sup('c','*'),' = (0,500.304772),     ',sup('R','*'),' = 17.460385')
p('在此算例中，以区域直径为直径的圆盘确实可以覆盖区域。这说明正确回答是“不一定”，而不是“永远不能”。再加入 S₃ = (500,500)、示向度 180°，区域变为六边形。')
table(['算例','顶点数','D / 米','R* / 米','同直径圆覆盖'],[
    ['双站',4,'34.920769','17.460385','可以'],
    ['加入第三站',6,'34.899497','17.449748','可以'],
    ['等边三角形反例',3,'40.000000','23.094011','不可以']],[1.6,.7,1.4,1.4,1.75])
pic('example_regions.png',5.9,'图 2 两个算例的区域与最远顶点对  红线为区域直径')
p('新增合法观测必使可行集缩小或保持不变，故直径不可能增加；但本例直径只下降约 0.061%。新增测量未必显著改善最差方向上的定位不确定性，不能只凭检测点数量判断定位效果。')

# Page 8
page('7 空集 无界 退化与数值稳定性处理')
h('先区分几何状态',2)
table(['状态','程序返回','直径的含义'],[
    ['普通有界凸多边形','polygon','旋转卡壳的有限最大距离'],
    ['约束不相容','empty','未定义，不应输出 0'],
    ['非空但角度约束不足','unbounded','正无穷，不得用大矩形截断后冒充结果'],
    ['退化成线段','segment','两个端点间距离'],
    ['退化成单点','point','0']],[1.8,1.1,3.95])
p('无界仅表示角度多边形 P 无界，不表示结合目标圆域后的真实源位置也能无限远。约束不相容则应检查输入、单位、误差界及观测关联；程序不能自动删除不利观测来制造交点。')
h('线性规划诊断与极对偶回退',2)
p('常规队列流程发现异常时，求一个有上限的最大内点余量。先做坐标变换 x = o + Lz，取 o 为检测点坐标均值、L = 1000 米，并将法向归一化。以下 b 已表示变换后的右端值：')
eq('max t,     ',sub('a','k'),' · z + t ≤ ',sub('b','k'),',     0 ≤ t ≤ 1')
p('若线性规划不可行，则集合为空。若 t > 0，所得内点 z₀可用于极对偶求交，定义对偶点：')
eq(sub('q','k'),' = ',frac(sub('a','k'),[sub('b','k'),' − ',sub('a','k'),' · ',sub('z','0')]))
p('计算这些对偶点的凸包，相邻对偶顶点对应的两条原边界交点就是定位区域顶点。原点严格位于对偶凸包内时，原区域有界。')
p('当内点不存在或对偶判断接近临界时，分别最小化和最大化两个坐标；任一方向无界即返回 unbounded。若四个坐标界收缩为同一点则返回 point；若存在相反的有效法向约束确定一条直线，则在该直线上求可行参数区间，得到 segment。无法可靠判定的近退化输入抛出 NumericalGeometryError，不伪造有限定位区域。')
h('浮点计算的处理原则',2)
p('① 角度统一取模，使用正弦、余弦和叉积，避免 tan 在接近 90° 时发散。② 平移与缩放减轻大坐标消去误差。③ 平行边界不强行求交；近乎平行或极薄区域转入诊断。④ 距离比较使用平方。⑤ 清理重复和共线顶点，卡壳保留面积并列分支。⑥ 输出最远点对、圆心、覆盖超出量及约束残差，便于复核。')
p('代码采用双精度计算，线性规划可行性容差为归一化后的 10⁻⁹；覆盖判定的长度容差为 10⁻⁸·max(1,D)。这些容差只处理数值误差，不是额外的测向误差，也不构成区间算术意义上的严格认证。非常接近判定边界时，应提高精度核验。')
p('题目正文的主计算采用 ε = 1°。附件 2 说明接口返回两位小数；只有在需要把“误差后额外四舍五入”单独计入且该效应未被题设 ±1° 包含时，才采用保守的 ε = 1.005°。该变化在第 9 节单独给出，不混入主答案。')

# Page 9
page('8 独立验证与误差报告')
p('验证使用固定随机种子 20260910。生成 2000 组测向数据：每组检测点数从 2 至 12 均匀抽取；真实源坐标在 [−900,900]² 内均匀生成；检测点至源距离取 100 至 1400 米、方向角取全圆。测向误差取 [−0.994°,0.994°] 后再四舍五入到两位小数，因此最终总偏差严格小于 1°。所有数据均可取全向源及 1500 米接收半径。')
p('其中 1997 组形成有界多边形，3 组角度交集无界；有界组全部由快速队列路径完成。每组有界数据都与两套独立求交实现比较：边界两两求交并检查全部约束的枚举法，以及 SciPy 的 Qhull 半平面求交。直径另与顶点逐对枚举比较，最小覆盖圆另与全部两点、三点支撑圆的枚举结果比较。')
table(['核验指标','本次计算结果'],[
    ['随机测向数据','2000 组，其中有界 1997 组、无界 3 组'],
    ['独立随机凸多边形','1000 组，核验卡壳与最小覆盖圆'],
    ['直径最大绝对差',f"{V['max_diameter_error_m']:.3e} 米"],
    ['顶点集最大 Hausdorff 差',f"{V['max_vertex_hausdorff_error_m']:.3e} 米"],
    ['最小覆盖圆半径最大绝对差',f"{V['max_mec_radius_error_m']:.3e} 米"],
    ['最坏半平面可行性残差',f"{V['max_constraint_violation_m']:.3e} 米"]],[3.6,3.25])
p('这些数值衡量算法实现之间的浮点一致性，不能解释为真实源位置达到同等级的精度。实际定位不确定性仍由示向度 ±1° 及检测几何决定，通常在米至数十米量级。随机验证也不能替代理论正确性证明。')
h('专门构造的边界情形',2)
table(['输入或检查','预期与实测结果'],[
    ['单个检测点','角度区域无界'],
    ['(0,0) 测 0° 与 (0,10) 测 180°','交集为空'],
    ['同一点分别测 0° 与 180°','闭扇区交为单点，D = 0'],
    ['(0,0) 测 1° 与 (100,0) 测 181°','交为线段，D = 100 米'],
    ['359.9° 与 90.1° 的跨零度数据','正常四边形，D = 49.355642 米'],
    ['40×30 米矩形的平行对边','卡壳得到 D = 50 米'],
    ['重复加入同一批约束 20 次','直径不变'],
    ['缩放 10⁻³ 至 10³ 并平移到大坐标','直径按比例变化，平移不改变直径'],
    ['为每组有界数据增加一条合法观测','可行集与直径均不扩大']],[3.5,3.35])
p('单点、线段及互相矛盾的观测专用于测试几何异常分支，不宣称这些输入一定能由题设“正常返回示向度”的物理检测过程产生。')

# Page 10
page('9 检测几何与误差界的敏感性')
h('交会角对定位直径的影响',2)
p('令真实源为原点，两检测点均距源 1000 米，方位关于 x 轴对称，使用无偏中心示向度及 ±1° 误差扇区。改变两条中心示向线的夹角，仅计算第一问的角度多边形。以下结果用于检查模型对几何条件的响应。')
angrows=S['crossing_angle']
sel=[r for r in angrows if r['crossing_angle_deg'] in [3,10,30,60,90,120,150,177]]
table(['夹角 / 度','D / 米','夹角 / 度','D / 米'],[
    [sel[i]['crossing_angle_deg'],f"{sel[i]['D']:.6f}",sel[i+4]['crossing_angle_deg'],f"{sel[i+4]['D']:.6f}"] for i in range(4)
],[1.1,2.3,1.1,2.35])
pic('sensitivity.png',6.6,'图 3 交会几何与角误差半宽对区域直径的影响')
p('在所列角度中，90° 对应最小直径 49.385426 米；接近平行或反向共线时，区域明显拉长。夹角 3° 时直径增至 2400.030484 米，约为 90° 情形的 48.60 倍。该趋势检验通过，但此实验不构成第二问在全部可选检测点与距离条件下的最优性结论。')
h('角误差半宽的影响',2)
p('对第 6 节的标准双站数据，直径解析式 D = 1000 tan(2ε) 表明：在小角度范围，误差界增大近似等比例放大直径；主结果必须使用题设明确给出的 1°。')
er=S['error_bound']
table(['ε / 度','D / 米','ε / 度','D / 米'],[
    ['0.25',f"{er[0]['D']:.6f}",'1',f"{er[3]['D']:.6f}"],
    ['0.5',f"{er[1]['D']:.6f}",'1.005',f"{er[4]['D']:.6f}"],
    ['0.75',f"{er[2]['D']:.6f}",'2',f"{er[7]['D']:.6f}"]
],[1.1,2.3,1.1,2.35])
p('把半宽由 1° 改为 1.005°，本例直径由 34.920769 米增至 35.095516 米，增加约 0.5004%。这是接口量化的条件性敏感性结果，不能据此自行修改题设误差上界。')

# Page 11
page('10 算法优化与实测性能')
p(f"运行环境：Python {B['environment']['python']}，NumPy {B['environment']['numpy']}，SciPy {B['environment']['scipy']}，{B['environment']['platform']}。计时使用 perf_counter，每种方法预热一次；优化方法取 5 次运行中位数，枚举基线取 3 次中位数。下表单位均为毫秒。")
br=B['intersection']
table(['检测点 n','顶点 h','队列与卡壳','完整程序','枚举基线'],[
    [r['n'],r['h'],f"{r['core_ms']:.3f}",f"{r['complete_ms']:.3f}",f"{r['brute_ms']:.3f}" if r['brute_ms'] is not None else '未运行'] for r in br
],[1.1,.85,1.6,1.6,1.7])
p('基准点集将检测点均匀布置在半径 1000 米的圆周上，以圆心为真实源，加入 [−0.8°,0.8°] 的固定种子随机偏差。完整程序包含约束构建、异常筛查、求交、直径、覆盖判定及最小覆盖圆；枚举基线只进行交点枚举和直径穷举。计时反映本机的具体实现，不是跨机器性能保证。')
ratio=br[2]['brute_ms']/br[2]['complete_ms']
p(f"100 个检测点时，完整程序用时 {br[2]['complete_ms']:.3f} 毫秒，而枚举基线为 {br[2]['brute_ms']:.3f} 毫秒，相差约 {ratio:.1f} 倍。1 万个检测点完整程序用时约 {br[-1]['complete_ms']/1000:.3f} 秒。")
pic('performance.png',5.65,'图 4 求交及直径算法的实测计算时间  双对数坐标')
dr=B['diameter']
table(['顶点数 h','旋转卡壳 / 毫秒','逐对穷举 / 毫秒'],[
    [r['h'],f"{r['calipers_ms']:.3f}",f"{r['pairwise_ms']:.3f}" if r['pairwise_ms'] is not None else '未运行'] for r in dr
],[1.5,2.65,2.7])
p('独立直径基准使用正多边形，使全部输入点均为凸包顶点，避免以“检测点很多但最终顶点很少”的情况代替最坏顶点规模测试。小到 10 个顶点时，穷举可能因常数开销更小而更快；顶点数增加后，卡壳的线性复杂度优势显现。')
p('优化主要消除 O(n³) 交点检验与 O(h²) 距离穷举，采用精确几何算法，不引入网格或启发式误差。异常输入的通用线性规划回退，其最坏复杂度不等同于常规队列路径的 O(n log n)。')

# Page 12
page('11 复现方法与最终算法接口')
p('报告所在目录同时提供计算程序、原始构造输入、全部验证统计与图表。模型公式、主算法和关键计算结果均已写入本报告；程序用于直接复算及替换实际检测数据。')
table(['文件','用途'],[
    ['code/geometry.py','半平面模型、队列求交、诊断回退、卡壳及覆盖圆'],
    ['code/experiments.py','生成构造算例、独立核验、敏感性及性能数据'],
    ['results/equilateral_counterexample.json','等边三角形反例的原始检测点与示向度'],
    ['results/examples.json','各算例完整顶点、直径端点、圆心及半径'],
    ['results/verification.json','交叉核验计数与数值误差'],
    ['results/benchmarks.json','环境信息和原始计时结果'],
    ['results/sensitivity.json','角度及误差半宽敏感性结果']],[3.1,3.75])
h('最小输入与运行示例',2)
code('''{
  "stations": [[-500, 0], [500, 0]],
  "bearings_deg": [45, 135],
  "epsilon_deg": 1.0
}''')
p('在本报告目录运行以下命令；Python 建议使用 3.12。计算只依赖 NumPy 与 SciPy，其余依赖用于图表及报告重建。')
code('''python -m pip install -r code/requirements.txt
python code/geometry.py results/two_stations.json --out answer.json
python code/experiments.py
python code/make_figures.py
python code/build_report.py''')
p('主要返回字段：status 为几何状态；vertices 为逆时针顶点；diameter_m 与 diameter_pair 为直径及端点下标；diameter_midpoint 为同直径圆唯一候选圆心；diameter_disk_covers 与 diameter_disk_excess_m 为覆盖判定及最大超出量；mec_center 与 mec_radius_m 为最小覆盖圆。端点下标从 0 开始。空集的直径返回 null，无界时 JSON 中返回字符串 "inf"。')
h('参考资料',2)
ref_start=len(d.paragraphs)
p('[1] 本地提供的《2026 年高教社杯全国大学生数学建模竞赛 B 题 无线电干扰源的快速自动定位与清除》，问题 1、附录 1 与附录 2；附件 2《机器狗通信协议》中示向度返回精度说明。')
p('[2] Toussaint G T. Solving Geometric Problems with the Rotating Calipers. Proceedings of IEEE MELECON 1983, Athens. 作者公开论文：https://cgm.cs.mcgill.ca/~godfried/publications/calipers.pdf')
p('[3] Welzl E. Smallest Enclosing Disks (Balls and Ellipsoids). LNCS 555, 1991: 359–370. 作者公开论文：https://people.inf.ethz.ch/emo/PublFiles/SmallEnclDisk_LNCS555_91.pdf')
p('[4] SciPy 官方文档，linprog 与 HalfspaceIntersection。用于线性规划异常诊断及独立求交核验：https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linprog.html')
for paragraph in d.paragraphs[ref_start:]:
    paragraph.paragraph_format.line_spacing=Pt(14)
    paragraph.paragraph_format.space_after=Pt(4)
    for run in paragraph.runs:run.font.size=Pt(9.5)

dest=ROOT/'B题第一问_计算与算法报告.docx'
d.save(dest)
print(dest)
print('paragraphs',len(d.paragraphs),'tables',len(d.tables),'native equations',len(d.element.xpath('//m:oMath')))
