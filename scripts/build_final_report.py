"""Build the public project report from sealed records and committed audit data."""
import json
import os
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from mathbranch.journal import read, verify_files

ROOT=Path(__file__).resolve().parents[1]
audit=json.loads((ROOT/'output/independent-audit.json').read_text(encoding='utf-8'))
advanced=ROOT/'runs/galois-advanced'
verify_files(advanced)
events=read(advanced)
assert len(events)==11 and events[-1]['review']=='proof_draft'
assert audit['irreducible_checked']==221 and not audit['mismatches']
assert all(r['agree'] for r in audit['family_checks'])
for run in ('galois-initial','galois-final','galois-final-synthesis','general-sums','general-linear'):
    verify_files(ROOT/'runs'/run)

pdfmetrics.registerFont(TTFont('Hei',os.environ.get('MATHBRANCH_CJK_FONT','C:/Windows/Fonts/simhei.ttf')))
green=colors.HexColor('#185f4e'); ink=colors.HexColor('#202e2b'); gray=colors.HexColor('#63736c')
styles={
 'title':ParagraphStyle('title',fontName='Hei',fontSize=30,leading=43,textColor=ink,spaceAfter=22),
 'h1':ParagraphStyle('h1',fontName='Hei',fontSize=21,leading=30,textColor=green,spaceAfter=17),
 'h2':ParagraphStyle('h2',fontName='Hei',fontSize=12,leading=20,textColor=green,spaceBefore=12,spaceAfter=7,keepWithNext=True),
 'body':ParagraphStyle('body',fontName='Hei',fontSize=10,leading=18,textColor=ink,spaceAfter=11,wordWrap='CJK'),
 'small':ParagraphStyle('small',fontName='Hei',fontSize=8,leading=13,textColor=gray,spaceAfter=7,wordWrap='CJK'),
 'cell':ParagraphStyle('cell',fontName='Hei',fontSize=9,leading=15,textColor=ink,wordWrap='CJK'),
}
story=[]
def p(text,style='body'):
 return Paragraph(escape(str(text)).replace('\n','<br/>'),styles[style])
def add(text,style='body'):
 story.append(p(text,style))
def table(rows,ratios):
 widths=[r/sum(ratios)*160*mm for r in ratios]
 t=Table([[p(c,'cell') for c in row] for row in rows],colWidths=widths,repeatRows=1,hAlign='LEFT')
 t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e6edda')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,-1),.4,colors.HexColor('#d9ded4'))]))
 story.extend([t,Spacer(1,10)])
def page(title):
 if story: story.append(PageBreak())
 add(title,'h1')

add('MATHBRANCH / FINAL PROJECT REPORT / 2026.12.16','small')
story.append(Spacer(1,35))
add('MathBranch\n数学探索智能体','title')
add('Galois 群实现：从四次实例到无限扩张构造','h1')
add('项目将语言模型规划与精确计算组织成可核查的研究循环。以有理数域上的 Galois 反问题为案例，逐步完成四次传递群实例、独立群判别、参数族分类，以及分裂域两两不同的无限 C4 子族构造。')
table([['研究产物','完成内容'],['四次群实现','C4、V4、D4、A4、S4 五类传递群的具体见证'],['一般参数分类','非平方整数 n≥2 下，x^4-2nx^2+n 的不可约性与群分类'],['无限构造','n=m^2+1 的 C4 多项式族及不同分裂域的递归子族'],['最新真实研究','11次模型调用，10次工具执行，正常生成总结'],['有限核验','221个不可约实例的路线比较；43个参数实例']], [100,350])
add('成果性质','h2')
add('这是经典数学的构造、推导、算法实现与复现。一般论证经过人工核查，尚未由形式证明器认证；项目没有解决一般有限群的 Galois 反问题。','small')

page('01 / 问题范围与系统方法')
add('一般问题询问每个有限群能否成为 Q 上某个有限 Galois 扩张的群。本项目选择具有明确计算接口的子问题：四次不可约多项式的群实现与一个参数族的精确分类。')
add('研究循环','h2')
add('问题与预算 → 模型选择分支和行动 → 宿主验证结构 → 工具执行精确计算 → 记录实际结果 → 反馈给模型 → 修正、转向或总结。')
table([['组成','职责'],['模型规划器','选择工具与分支、引用已有证据、提交下一轮目标和证明草稿'],['受限执行层','校验行动字段；限制步数和工具耗时；阻止任意生成代码执行'],['数学内核','有理多项式、预解式、扩域因式分解、有限检验、恒等式、归纳和矩阵'],['证据层','公开请求和响应、实际工具结果、分支关系、事件哈希与文件清单'],['展示层','本地工作台、时间轴回放、结构化报告']], [95,355])
add('通用性与能力边界','h2')
add('输入与规划入口接受一般数学问题，另有求和及矩阵运行记录。可调用工具具有明确的表达式与次数限制；对超出工具范围的问题可以给出待审查论证或停止。有限案例不能证明系统可解决任意数学问题。')
add('发布的真实模型研究使用 Codex CLI。兼容 API 后端支持配置 DeepSeek；该适配器在本地模拟服务上测试。保存记录回放不产生新的模型调用。','small')

page('02 / 四次传递群的实例覆盖')
table([['群','一个实现见证','分裂域次数'],['C4','x^4+x^3+x^2+x+1','4'],['V4','x^4-10x^2+1','4'],['D4','x^4-2','8'],['A4','x^4-8x+12','12'],['S4','x^4-x-1','24']], [45,325,80])
add('为什么覆盖五类','h2')
add('不可约四次多项式的群是 S4 的传递子群，阶被4整除且整除24，故阶为4、8、12或24。阶4给出C4/V4；阶8为Sylow 2子群D4；阶12为A4；阶24为S4。上述见证实现了这一限定范围的全部类型。D4在此指阶8的二面体群。')
add('搜索与反例证据','h2')
add('A4 搜索首先检查 a=0、b,c∈[-3,3] 的49个候选，无见证后扩展到 b∈[-10,10]、c∈[-15,15]，在第90个候选找到 x^4-8x+12，并再次核验。该见证判别式为331776=576^2，预解式为 y^3-48y-64，后者在Q上不可约。')
add('x^4-2 的判别式为-2048，群为D4，反驳“不可约且判别式非平方就必为S4”。x^4-x-1 则确为S4，显示需要预解式等附加证据。')
add('部分经典见证与过强候选由输入提供；有约束搜索及其真实成本与这些输入明确区分。','small')

page('03 / 补齐 C4 与 D4 的判别')
add('对首一四次式 x^4+a*x^3+b*x^2+c*x+d，使用三次预解式：')
add('R(y)=y^3-b*y^2+(a*c-4*d)*y+4*b*d-a^2*d-c^2')
add('预解式不可约时，用判别式平方性区分A4/S4；完全分裂时为V4。若预解式只有一个有理根且判别式非平方，只能缩小为C4/D4。')
add('独立于群计算例程的补充步骤','h2')
add('在 K=Q(sqrt(Delta)) 上对原四次式精确分解。仍不可约时为D4；分成两个二次因子时为C4。新工具不调用 galois_group，返回扩域、因子次数、显式因子以及乘积重构结果。依据为经典四次群准则（Conrad，附录A.1）。')
table([['多项式','K上的因子次数','结果'],['x^4-2','[4]','D4'],['x^4-4x^2+2','[2,2]','C4'],['x^4+5x+5','[2,2]；K=Q(sqrt(5))','C4']], [225,165,60])
add('核验含义','h2')
add('这形成两条不同的分类代码路线，但两者共用SymPy的算术和因式分解算法，不是独立CAS。群论准则尚未形式化；原例程与新工具一致是交叉核查证据，不是无限域证明。')

page('04 / 参数族的一般分类')
add('设 n≥2 为非平方整数，f_n(x)=x^4-2nx^2+n。则 f_n 在Q上不可约，且群为C4当且仅当n-1为平方，否则为D4。')
add('不可约性论证','h2')
add('若有有理根r，-r也为根，因此存在二次因子。由Gauss引理，只需排除整系数首一分解 (x^2+u*x+v)(x^2-u*x+w)。比较奇次项得u*(w-v)=0，常数项得v*w=n。')
add('若u非零，则v=w，故n=v^2，与n非平方矛盾。若u=0，则v+w=-2n，故(v-w)^2=4n(n-1)。由于(n-1)^2<n(n-1)<n^2，n(n-1)不是整数平方，也不可能是有理数平方。因此不可约。')
add('群分类论证','h2')
add('不可约双二次式 x^4+b*x^2+d 的经典准则：当d与b^2-4d均非平方时，群为C4当且仅当d*(b^2-4d)为平方，否则为D4。本例d=n，b=-2n，乘积化为4n^2(n-1)，其平方性恰由n-1决定。')
add('判别式化简为 256*n^3*(n-1)^2，并由恒等式工具核验。此一般分类使用经典域论准则；模型在最终输出中还给出基于二次扩张及范数的推导，原文保存在最新研究第11轮。')
add('边界反例','h2')
add('n=4：f_4=(x^2-2x-2)(x^2+2x-2)，可约。n=9：f_9不可约且群为V4。非平方假设不能删除；平方参数的完整分类留待后续研究。')

page('05 / 无限 C4 族与不同分裂域')
add('先构造无限多个多项式','h2')
add('令 n=m^2+1，m为正整数。由m^2<n<(m+1)^2知n非平方，且n-1=m^2，所以 F_m(x)=x^4-2(m^2+1)x^2+(m^2+1) 不可约，分裂域群为C4。该构造不要求m^2+1为素数。')
add('再抽取分裂域两两不同的子族','h2')
add('取n_1=2，递归定义 m_(k+1)=prod(n_i,i≤k)，n_(k+1)=m_(k+1)^2+1。新n对每个旧n余1，因此n_i两两互素；每个n_i又为非平方。')
add('正非平方整数至少有一个素因子具有奇数指数，而两两互素的另一整数不含这个素因子。因此这些n_i的平方类不同，Q(sqrt(n_i))两两不同。每个C4扩张只有一个二次子域，且恰为判别式二次域Q(sqrt(n_i))；若两个分裂域相同，其唯一二次子域必须相同，矛盾。')
table([['递归参数','前四项'],['n_i','2，5，101，1020101'],['性质','两两互素，均非平方；对应C4分裂域两两不同']], [100,350])
add('论证与计算的分工','h2')
add('递归子族论证由最新研究第11轮模型输出提出，后经人工核查，保留为未形式化的证明草稿。宿主精确检查了前6个递归参数的非平方性与互素性，未对巨大系数逐个求Galois群。一般结论依赖递归证明及唯一二次子域定理。')

page('06 / 实际迭代与贡献归属')
table([['最新事件','行动与所得证据'],['1–3','比较D4、C4及非双二次C4实例，核查扩域因子次数'],['4–6','扫描n=1..12；检验n=4可约反例与n=9的V4边界'],['7','核验参数族判别式恒等式'],['8–10','结合不可约性推导，核查n=3、5及扩域分类证据'],['11','提交一般分类与不同分裂域递归构造的证明草稿']], [80,370])
add('真实调用与工具执行','h2')
add('最新研究galois-advanced包含11次模型调用和10次工具执行，正常生成总结。所有公开动作、参数和实际结果保存在封存日志中。模型未自主开发新增工具；工具实现、有限审计和数学人工核查分别记录。')
add('失败记录保留','h2')
add('前一轮galois-final在完成11次工具执行后，最终行动误用保留分支root而被拒绝。原始响应与错误未被修改。galois-final-synthesis是另一次基于封存证据的综合，不标为原运行的无缝续跑。')
add('证据等级','h2')
add('工具成功仅表示产生了相应范围的计算结果。有限支持、反例、有理恒等式、归纳证书与自然语言证明草稿分别标记。研究结束或生成总结不等于原问题已被证明。')

page('07 / 有限核验、复现与边界')
table([['核验对象','结果'],['系数盒 a,b,c∈[-3,3]','343个候选；122个可约，221个不可约'],['不可约实例比较','S4=182、D4=36、V4=3；两路线差异为0'],['盒外检查','另核验五类代表和一个非双二次C4实例'],['参数与递归','43个非平方参数通过；前6个递归参数的整数性质通过'],['本地测试基线','37项测试通过']], [170,280])
add('小系数盒不包含C4/A4实例，故其统计不单独证明五类覆盖。审计是确定性宿主实验，模型研究另有日志。哈希检测相对清单的变化，不认证作者身份；工具重算沿用同一内核，不代替形式证明。','small')
add('复现入口','h2')
add('python -m mathbranch verify runs/galois-advanced\npython scripts/audit_independent.py\npython -m mathbranch serve --backend api','small')
add('来源与实现归属','h2')
add('Conrad, Galois Groups of Cubics and Quartics：四次群准则及附录A.1。\nhttps://kconrad.math.uconn.edu/blurbs/galoistheory/cubicquartic.pdf\nMilne, Fields and Galois Theory：域扩张与Galois理论。\nhttps://www.jmilne.org/math/CourseNotes/FT.pdf\nSymPy Number Fields：计算例程和适用范围。\nhttps://docs.sympy.org/latest/modules/polys/numberfields.html','small')
add('实现和技术文档由AI辅助完成。以AI4Math的能力描述为设计参考，研究源码、日志、报告与界面素材独立构建。原始证据及逐轮报告见仓库；本报告是面向项目成果的整理，不构成新的模型运行。','small')

def footer(canvas,doc):
 w,h=doc.pagesize
 canvas.setStrokeColor(colors.HexColor('#d9ded4'));canvas.line(25*mm,h-20*mm,w-25*mm,h-20*mm)
 canvas.setFont('Hei',8);canvas.setFillColor(gray)
 canvas.drawString(25*mm,h-16*mm,'MATHBRANCH / GALOIS GROUP REALIZATION')
 canvas.drawString(25*mm,15*mm,'Final project report / 2026.12.16')
 canvas.drawRightString(w-25*mm,15*mm,f'{doc.page:02d}')

out=ROOT/'output/pdf/MathBranch_Final_Report.pdf'
doc=SimpleDocTemplate(str(out),pagesize=(210*mm,297*mm),leftMargin=25*mm,rightMargin=25*mm,topMargin=28*mm,bottomMargin=25*mm,
 title='MathBranch：Galois群实现与无限扩张构造',author='MathBranch · AI-assisted project')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(out)
