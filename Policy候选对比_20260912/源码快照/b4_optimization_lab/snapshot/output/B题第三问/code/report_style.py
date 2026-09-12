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
        rr._element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'Arial Unicode MS')
    d.add_paragraph().paragraph_format.space_after=Pt(0)


# Native editable OMML structures: subscripts, superscripts, fractions, roots.
def mr(text):
    rr=OxmlElement('m:r')
    if any('\u3400'<=c<='\u9fff' for c in str(text)):
        rp=OxmlElement('w:rPr');fonts=OxmlElement('w:rFonts')
        for key in ['ascii','hAnsi','eastAsia','cs']:fonts.set(qn('w:'+key),'Arial Unicode MS')
        rp.append(fonts);rr.append(rp)
    tt=OxmlElement('m:t');tt.text=str(text)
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
    q.paragraph_format.space_before=Pt(3);q.paragraph_format.space_after=Pt(8)
    q.paragraph_format.line_spacing=1.05
    mp=OxmlElement('m:oMathPara');mathnode=OxmlElement('m:oMath');addto(mathnode,list(items));mp.append(mathnode);q._p.append(mp)
    return q
