"""Render the actual sealed journal into a Chinese, page-oriented evidence report."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, KeepTogether

from .journal import read, verify_files

GREEN = colors.HexColor("#185f4e")
INK = colors.HexColor("#202e2b")
GRAY = colors.HexColor("#66756e")
LABELS = {"computed_evidence": "精确计算证据", "finite_support": "有限范围支持", "counterexample": "找到反例",
          "rational_identity": "有理恒等式核验通过", "identity_rejected": "恒等式未通过", "induction_certificate": "归纳证书通过",
          "certificate_rejected": "归纳证书未通过", "tool_error": "工具失败", "proof_draft": "证明与结论草稿"}


def create_pdf(directory, output):
    root, output = Path(directory), Path(output)
    files = verify_files(root)
    records = read(root)
    session = json.loads((root / "session.json").read_text(encoding="utf-8"))
    outcome = json.loads((root / "outcome.json").read_text(encoding="utf-8"))
    font_path = os.environ.get("MATHBRANCH_CJK_FONT", "C:/Windows/Fonts/simhei.ttf")
    if Path(font_path).is_file():
        pdfmetrics.registerFont(TTFont("CJK", font_path))
    else:
        # Built-in CID fallback. For reliable offline reading use an embeddable TTF.
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    font = "CJK" if Path(font_path).is_file() else "STSong-Light"
    styles = {
        "title": ParagraphStyle("title", fontName=font, fontSize=29, leading=43, textColor=INK, spaceAfter=20),
        "h1": ParagraphStyle("h1", fontName=font, fontSize=19, leading=27, textColor=GREEN, spaceAfter=12),
        "h2": ParagraphStyle("h2", fontName=font, fontSize=11, leading=17, textColor=GREEN, spaceBefore=8, spaceAfter=5, keepWithNext=True),
        "body": ParagraphStyle("body", fontName=font, fontSize=9.5, leading=16, textColor=INK, spaceAfter=7, wordWrap="CJK"),
        "small": ParagraphStyle("small", fontName=font, fontSize=8, leading=13, textColor=GRAY, spaceAfter=6, wordWrap="CJK"),
        "table": ParagraphStyle("table", fontName=font, fontSize=8, leading=12, wordWrap="CJK", alignment=TA_LEFT),
    }
    story = []
    styles['finish'] = ParagraphStyle('finish', parent=styles['body'], fontSize=8.5, leading=13)

    def para(text, style="body"):
        # Model output is text, never reportlab markup.
        safe = escape(str(text)).replace("\n", "<br/>")
        return Paragraph(safe, styles[style])

    def add(text, style="body"):
        story.append(para(text, style))

    def table(rows, widths):
        widths = [value * (160 * mm / sum(widths)) for value in widths]
        obj = Table([[para(cell, "table") for cell in row] for row in rows], colWidths=widths, repeatRows=1, hAlign="LEFT")
        obj.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6edda")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                                 ("TOPPADDING", (0, 0), (-1, -1), 4 if final_case else 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 4 if final_case else 7),
                                 ("LINEBELOW", (0, 0), (-1, -1), .4, colors.HexColor("#d9ded4"))]))
        story.append(obj)
        story.append(Spacer(1, 8))

    is_galois = "Galois" in session["problem"] or "伽罗瓦" in session["problem"]
    final_case = any(r.get('action', {}).get('tool', '').startswith('quartic_') for r in records)
    advanced_case = any(r.get('action', {}).get('tool') == 'quartic_independent' for r in records)
    if final_case:
        styles['body'].fontSize = 9
        styles['body'].leading = 14
        styles['body'].spaceAfter = 6
        styles['small'].leading = 12
    iterations = [r for r in records if r["kind"] == "iteration"]
    proposals = list((root / "proposals").glob("*/metadata.json"))
    metadata = [json.loads(p.read_text(encoding="utf-8")) for p in proposals]
    synthesis = None
    synthesis_root = root.parent / 'galois-final-synthesis'
    if root.name == 'galois-final' and synthesis_root.exists():
        verify_files(synthesis_root)
        synthesis = read(synthesis_root)
        metadata.extend(json.loads(p.read_text(encoding='utf-8')) for p in synthesis_root.glob('proposals/*/metadata.json'))
    tools = [r for r in iterations if r["action"]["tool"] != "finish"]
    started = datetime.fromisoformat(session["started_utc"]).astimezone(timezone(timedelta(hours=8)))
    add("MATHBRANCH / INVESTIGATION NOTE 01", "small")
    story.append(Spacer(1, 32))
    add("Galois 反问题\n期末研究进展" if final_case else ("Galois 反问题\n初版迭代过程" if is_galois else "数学问题探索\n迭代过程报告"), "title")
    add("独立群判别与无限参数族" if advanced_case else ("四次传递群的五类实现与证据核查" if final_case else ("从具体实例到群族构造" if is_galois else "从候选命题到可核查证据")), "h1")
    add("本报告根据程序实际保存的模型动作与工具返回生成。它展示公开的决策摘要、实验依据、反例和修订，不是模型内部思维记录。")
    table([["运行标识", root.name], ["模式", session["mode"]], ["开始时间（北京时间）", started.strftime("%Y-%m-%d %H:%M:%S")],
           ["模型调用 / 工具步骤", f"{len(metadata)} 次调用；{len(tools)} 次工具执行"], ["停止状态", outcome["status"]],
           ["完整性检查", f"{files} 个公开文件与哈希清单一致"], ["版本", session["version"]]], [125, 365])
    add("结论边界", "h2")
    add("经典定理的复现与构造，不代表原创解决一般 Galois 反问题。有限参数计算不能推出所有参数成立。自然语言证明保留为待人工审查草稿。" if is_galois else "有限测试、符号证书、自然语言证明分别标注；程序停止或产生总结，不意味着原问题已经解决。")
    story.append(PageBreak())
    add("01 / 任务与证据结构", "h1")
    add("输入任务", "h2")
    add(session["problem"])
    add("系统如何形成下一轮", "h2")
    add("用户问题 → 模型选择分支和测试目标 → 宿主校验结构 → 独立进程运行受限工具 → 记录真实结果与证据级别 → 将结果反馈给模型。分支可以继续、修正，也可以转向另一条构造路线。")
    add("工具使用整数、有理数、符号恒等式、模素数分解、有限反例搜索、求和归纳、精确矩阵和平方类秩。工具不执行模型生成的任意 Python 或 shell。符号进程设有超时；整个研究设有步数上限。")
    add("证据等级", "h2")
    table([["标记", "能说明什么"], ["精确计算证据", "给定实例上的精确运算；其数学解释仍需对应工具适用条件。"],
           ["有限范围支持 / 反例", "只覆盖指定范围；一个有效反例可以推翻相应全称命题。"], ["恒等式 / 归纳证书", "只认证明确输入的有理恒等式或整数域归纳结论。"],
           ["证明与结论草稿", "模型撰写的数学论证，尚未由形式证明器认证。"]], [145, 345])
    story.append(PageBreak())
    add("02 / 路线图与课堂演示", "h1")
    table([["事件", "分支 / 工具", "事件标题"]] + [[str(r["id"]), r["action"]["branch"] + " / " + r["action"]["tool"], r["action"]["title"]] for r in iterations], [40, 170, 280])
    add("建议展示顺序", "h2")
    add("先打开工作台并选择当前研究，逐步移动时间轴。事件卡片中，命题写在计算结果之前，下一步选择来自对实际结果的反馈。点击分支卡片可以回到该路线的第一个事件。")
    if advanced_case:
        add('先展示判别式二次域上C4/D4的因式分解差异，再扫描参数族，检查n=4与n=9的边界，最后核查非平方参数的一般分类及n=m^2+1构造。')
    elif final_case:
        add('先比较D4/S4反例，再展示A4搜索从小范围无见证到扩大范围成功；接着核查C4/V4实例，最后解释D4参数族与限定范围的五类覆盖。原运行最后的协议错误如实保留；另附一次独立模型综合记录。')
    elif is_galois:
        add("第一段展示 S3 的具体实例；第二段查看 t=1、8 的分解，解释为什么外部猜想过强；第三段比较 [2,3,5] 与 [2,3,6] 的平方类秩，说明根式个数不能直接决定扩张次数；最后展示一般 r 的证明草稿与未解决范围。")
    add("再输入新问题开启真实运行，可以验证系统的通用入口。仓库提供求和公式与有理矩阵两个不同主题的独立运行；这些运行的工具计算不依赖 Galois 专题。")
    add("记录在哪里", "h2")
    add("session.json 保存输入与预算；proposals/ 保存每次公开模型请求、响应和可观测用量；journal.jsonl 保存执行结果、分支关联及哈希链；manifest.json 封存这些文件；outcome.json 记录实际停止原因。PDF 是由上述记录生成的阅读版本。")
    for row in records:
        if row["kind"] != "iteration":
            add(f"事件 {row['id']:02d} / 模型调用错误", "h2")
            add(row["error"])
            continue
        story.append(PageBreak())
        a = row["action"]
        add(f"事件 {row['id']:02d} / {a['branch']}", "small")
        add(a["title"], "h1")
        add("公开决策摘要", "h2")
        add(a["summary"])
        add("本轮提交的命题 / 草稿", "h2")
        if a['tool'] == 'finish':
            for paragraph in a['claim'].split('\n\n'):
                add(paragraph, 'finish' if advanced_case else 'body')
        else:
            add(a["claim"])
        if a["tool"] == "finish":
            if advanced_case:
                add('宿主：证明与结论草稿，本轮无新计算。引用事件：' + ', '.join(map(str,a['evidence'])) + '。完整行动及哈希见封存日志。', 'small')
                continue
            story.append(KeepTogether([
                para("宿主标记：证明与结论草稿。本轮没有执行新的数学计算。", "small"),
                para(a["next_step"], "small"),
                para("引用事件：" + ", ".join(map(str, a["evidence"])) + f"；父分支：{a['parent']}。", "small"),
                para("事件 SHA-256：" + row["hash"], "small")]))
            continue
        add("实际执行与返回", "h2")
        add(a["tool"] + " " + json.dumps(row["arguments"], ensure_ascii=False), "small")
        obs = row["observation"]
        d = obs.get("data", {})
        if not obs["ok"]:
            add("工具失败：" + obs["error"])
        elif a["tool"] == "polynomial":
            table([["项目", "精确结果"]] + [[key, d.get(key)] for key in ("polynomial", "irreducible", "factorization", "discriminant", "discriminant_square_in_Q", "group", "order")], [175, 315])
            for entry in d["cycle_evidence"]:
                add("模素数证据：" + json.dumps(entry, ensure_ascii=False), "small")
            add(d["scope"], "small")
        elif a["tool"] == "specialize":
            table([["t", "多项式", "不可约", "判别式", "群（若计算）"]] + [[str(v["t"]), v["polynomial"], str(v["irreducible"]), v["discriminant"], str(v["group"])] for v in d["rows"]], [28, 145, 55, 100, 162])
            for v in d["rows"]:
                if not v["irreducible"]:
                    add(f"t={v['t']}：分解为 {v['factorization']}；当前 Galois 群例程不处理可约输入，None 不是平凡群。", "small")
            add(d["scope"], "small")
        elif a["tool"] == "square_classes":
            table([["项目", "结果"], ["根式 radicands", d["radicands"]], ["素数坐标", d["primes"]], ["模 2 赋值向量", d["valuation_vectors_mod_2"]],
                   ["平方类秩 / 扩张次数", f"{d['rank_F2']} / {d['extension_degree']}"], ["群（使用平方类定理）", d["group"]]], [175, 315])
            add(d["scope"], "small")
        elif a['tool'] == 'quartic_independent':
            table([['项目','结果']] + [[k,d[k]] for k in ('applicable','polynomial','discriminant','resolvent','resolvent_degrees','discriminant_field','extension_factor_degrees','extension_factors','factor_product_verified','group','reason') if k in d], [175,315])
            add(d.get('scope','不可约性前提不满足；不分类其群。'), 'small')
        elif a['tool'] in ('quartic_certificate', 'quartic_search'):
            if a['tool'] == 'quartic_search':
                add('搜索统计：' + json.dumps({k:v for k,v in d.items() if k != 'certificate'}, ensure_ascii=False))
            cert = d.get('certificate', d)
            if 'resolvent' in cert:
                table([['项目','结果']] + [[k,cert.get(k)] for k in ('polynomial','irreducible','discriminant','group','order','resolvent','resolvent_factorization','resolvent_candidates','resolvent_discriminant_matches')], [175,315])
                add(cert['crosscheck_scope'], 'small')
        elif a["tool"] != "finish":
            add(json.dumps(d, ensure_ascii=False, indent=2))
        else:
            add("本轮为模型综合总结，没有执行新的数学计算。")
        add("宿主证据标记：" + LABELS.get(row["review"], row["review"]))
        add("下一步 / 修订方向", "h2")
        add(a["next_step"])
        add("引用事件：" + (", ".join(map(str, a["evidence"])) or "无") + f"；父分支：{a['parent']}。", "small")
        add("事件 SHA-256：" + row["hash"], "small")
    if advanced_case:
        story.append(PageBreak())
        add('附录 A / 一般结果与独立核验', 'h1')
        add('实现者整理的经典论证，区别于前述模型输出；未经过形式证明器认证。')
        add('新判别器不调用galois_group。预解式有唯一有理根且判别式非平方时，在Q(sqrt(Delta))上仍不可约判为D4，分为两个二次因子则判为C4；同时核验因子乘积。仍与原例程共用SymPy的底层代数。')
        add('一般分类：若n>=2为非平方整数，f_n=x^4-2*n*x^2+n在Q上不可约；n-1为平方时群为C4，否则为D4。')
        add('证明不可约：有理根r将同时给出-r，故也产生二次因子。整系数首一分解只能写成(x^2+u*x+v)(x^2-u*x+w)。由u*(w-v)=0，若u非零则v=w，得到n=v^2矛盾。若u=0则(v-w)^2=4n(n-1)，但(n-1)^2<n(n-1)<n^2，仍矛盾。')
        add('经典双二次式准则中，d=n及b^2-4d=4n(n-1)均非平方；d*(b^2-4d)=4n^2(n-1)，其平方性恰由n-1决定，因此得到C4/D4分类。判别式化简为256*n^3*(n-1)^2。')
        add('令n=m^2+1，任意正整数m都使n非平方且n-1为平方。因此x^4-2*(m^2+1)*x^2+(m^2+1)是一族不可约C4多项式，不依赖m^2+1为素数。')
        add('模型第11轮进一步提出不同分裂域的递归子族：从n_1=2出发，令m_(k+1)为之前所有n的乘积，n_(k+1)=m_(k+1)^2+1。这些n两两互素且非平方，故平方类不同。C4域有唯一二次子域Q(sqrt(n))，因此该子族的分裂域两两不同。实现者已人工核查此论证；仍未形式化。宿主仅对前6个递归参数检查互素及非平方性质，未计算巨大系数的群。')
        add('边界：n=4可约，而n=9不可约且为V4。不能去掉n非平方条件；平方参数的完整分类仍留待研究。')
        add('宿主有限审计：343个系数候选中，122个可约而跳过；221个不可约实例两路线完全一致，覆盖S4=182、D4=36、V4=3。该系数盒未出现C4/A4，因此另外加入五类代表及一个非双二次C4实例核验；另核验n=2..50中的43个非平方参数。完整数据在output/independent-audit.json，生产者明确标为确定性宿主实验，不冒充模型研究。')
    elif final_case:
        story.append(PageBreak())
        add('附录 A / 五类覆盖与证明审查', 'h1')
        add('以下为实现者整理的经典论证；模型的原始结论已在前面逐轮保留。')
        add('不可约四次多项式对应S4的传递子群，其阶被4整除并整除24。阶4、8、12、24分别给出C4/V4、D4、A4、S4。因此五类见证覆盖这个限定子问题，尚不覆盖所有有限群。')
        table([['群','经典构造','分裂域次数'],['C4','x^4+x^3+x^2+x+1','4'],['V4','x^4-10*x^2+1','4'],['D4','x^4-2','8'],['A4','x^4+8*x+12','12'],['S4','x^4-x-1','24']], [55,365,70])
        add('C4由第五分圆域的模5乘法群得到。V4例的四个根为±sqrt(2)±sqrt(3)，平方类独立给出次数4及独立变号。')
        add('任意正素数p，x^4-p由Eisenstein不可约。实四次根域添入i后次数为8，故分裂域群为D4。这是同一群的参数族，并未证明分裂域互不相同。')
        add('A4例没有实根，因为f=(x^2-2)^2+4(x+1)^2+4。若分为首一整数二次因子，则常数项v*w=12且v+w=u^2；正因数对的和13、8、7均非平方，负因数对的和为负。故不可约。判别式576^2，三次预解式不可约，得到A4。')
        add('S4例模2不可约；三次预解式y^3+4*y-1由有理根检验不可约，判别式-283非平方，得到S4。预解式分解为一次乘二次时只能缩小为C4/D4，不能独立区分。')
        add('精确核查仍依赖计算代数算法和经典群论准则。有限搜索不证明不存在；文本证明未经过形式证明器认证。受限搜索与输入给定见证必须区别于原创发现。完整论证见仓库 docs/final-progress.md。')
    elif is_galois:
        story.append(PageBreak())
        add("附录 A / 数学论证与边界", "h1")
        add("以下为实现者整理的经典论证，独立于模型最终输出。它用于课堂解释，未经过 Lean/Coq 等形式证明器认证。")
        add("A1. 用一个素数参数族实现同一个群 S3", "h2")
        add("取任意正素数 p。f(x)=x**3-p 由 Eisenstein 判别法在 Q 上不可约，其判别式为 -27*p**2，负数不可能是 Q 中的平方。不可约三次多项式的 Galois 群在三个根上传递，因此只能是 A3 或 S3；判别式非平方排除 A3，故分裂域的群为 S3。这里 p 是任意素数，结论依赖一般论证，不依赖对几个素数的计算。")
        add("取 p=2，Q(实立方根 2) 的次数为 3 且包含于 R，另两个根非实，所以单根域不是分裂域。分裂域次数为 6。t=1 和 t=8 时多项式可约，实际分裂域为 Q(三次单位根)，群为 C2；代码对可约输入返回 group=None，不能把 None 解释为一个群。")
        add("A2. 用多二次扩张实现真正的群族 (C2)^r", "h2")
        add("令 p1,...,pr 为互异正素数，K_r=Q(sqrt(p1),...,sqrt(pr))。先证明次数为 2**r：归纳假设 K_(r-1) 的基由所有平方根单项式构成，且每个独立变号给出自同构。若 sqrt(pr) 已在其中，每个变号自同构必把它送到正负自身，因此它是所有变号的共同特征向量。基单项式具有互异变号特征，故 sqrt(pr)=c*prod(sqrt(pi), i in S)，其中 c 属于 Q。平方后在素数 pr 处比较赋值，左边为 1，右边为偶数，矛盾。")
        add("故每次添入一个平方根，次数都翻倍。平方根各自正负变号的 2**r 个映射保持乘法，是互异的 Q-自同构。K_r 又是 prod(x**2-pi) 的分裂域，特征为 0，因而是 Galois 扩张。群恰为 (C2)^r。这是对任意正整数 r 的群族构造；不同 r 给出不同阶的群。")
        add("[2,3,6] 的三个根式只有两个独立平方类，因 sqrt(6)=sqrt(2)*sqrt(3)。因此该例次数为 4，不能按根式个数机械地记为 8。平方类工具针对具体正整数列表使用上述经典定理；一般 r 的证明仍属于人工可审查论证。")
        add("A3. 尚未解决的部分", "h2")
        add("一般有限群在 Q 上的实现问题没有由本项目解决；程序也不自动认证所有自然语言证明、任意高次 Galois 群或新颖性。S3 参数族不是所有有限群构成的族，也未声称所有这些分裂域彼此不同。本次结果是经典数学的可复现教学演示。")
    story.append(PageBreak())
    add("附录 B / 复现与来源", "h1")
    if synthesis:
        add('独立模型综合记录', 'h2')
        add('原研究最后一步误用保留分支root而被拒绝；以下为新运行galois-final-synthesis根据原记录产生的公开总结，未重新执行工具。报告的模型调用总数含这一次综合。')
        for entry in synthesis:
            if entry.get('action'):
                add(entry['action']['claim'])
        story.append(Spacer(1, 12))
        add('复现与来源（续）', 'h1')
    add("离线重算与过程展示", "h2")
    add(f"python -m mathbranch verify runs/{root.name}\npython -m mathbranch replay runs/{root.name} --interactive\npython -m mathbranch serve\npython -m mathbranch report runs/{root.name}")
    add("verify 会重新执行工具并与日志比较；不再次调用模型。哈希清单覆盖公开请求、响应与事件，能发现相对清单的改动，不能认证作者身份。重算沿用同一数学内核，不等于独立形式证明。PDF 本身是从日志派生的产物，不放在被封存的运行目录内。")
    add("资源与透明度", "h2")
    totals = {"input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0}
    for m in metadata:
        usage = m.get("usage") or {}
        for k in totals:
            totals[k] += usage.get(k, 0) or 0
    add(f"实际后端启动：{len(metadata)}；被后端接受的输出：{sum(bool(m.get('accepted')) for m in metadata)}。CLI 上报用量合计：{json.dumps(totals)}。缓存 token 是输入的一部分，不应重复相加。provider 内部请求次数和实际费用未知。保存公开动作摘要，不保存内部推理事件或登录凭证。", "small")
    add("参考来源", "h2")
    refs = [("J. S. Milne, Fields and Galois Theory, v5.10 (2022), Chapter 4 (Galois group and discriminant); Chapter 5 (cyclotomic and Kummer extensions).", "https://www.jmilne.org/math/CourseNotes/FT.pdf"),
            ("Tim Dokchitser, Inverse Galois Problem, PCMI Graduate Summer School (2021). 问题定义、具体群与参数族的教学背景。", "https://people.maths.bris.ac.uk/~matyd/InvGal/"),
            ("SymPy 1.14.0, Number Fields / Galois Groups. 例程要求 QQ/ZZ 不可约输入，次数至多 6。", "https://docs.sympy.org/latest/modules/polys/numberfields.html")]
    for title, url in refs:
        add(title)
        story.append(Paragraph(f'<link href="{escape(url)}" color="#185f4e">{escape(url)}</link>', styles["small"]))
    if final_case:
        add('Keith Conrad, Galois Groups of Cubics and Quartics: https://kconrad.math.uconn.edu/blurbs/galoistheory/cubicquartic.pdf', 'small')
    add("实现来源说明", "h2")
    add("MathBranch 使用独立的分支图、受限算术工具协议、单规划器反馈循环及本地工作台。参考了用户指定 AI4Math 项目的能力需求，没有复制其研究代码、日志、报告或界面。实现与说明由 AI 辅助完成，课程提交者应能自行运行并解释程序与数学边界。")
    output.parent.mkdir(parents=True, exist_ok=True)

    def page(canvas, doc):
        width, height = doc.pagesize
        canvas.setStrokeColor(colors.HexColor("#d9ded4"))
        canvas.line(25 * mm, height - 20 * mm, width - 25 * mm, height - 20 * mm)
        canvas.setFont(font, 8)
        canvas.setFillColor(GRAY)
        canvas.drawString(25 * mm, height - 16 * mm, "MATHBRANCH / PUBLIC EVIDENCE JOURNAL")
        canvas.drawString(25 * mm, 15 * mm, root.name + " / v0.1")
        canvas.drawRightString(width - 25 * mm, 15 * mm, f"{doc.page:02d}")

    doc = SimpleDocTemplate(str(output), pagesize=(210 * mm, 297 * mm), rightMargin=25 * mm, leftMargin=25 * mm,
                            topMargin=28 * mm, bottomMargin=25 * mm, title="MathBranch 数学迭代过程", author="MathBranch · AI-assisted course prototype")
    doc.build(story, onFirstPage=page, onLaterPages=page)
