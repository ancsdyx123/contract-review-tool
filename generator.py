import datetime
import os
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

COLOR_MAP = {
    "red":    RGBColor(0xC0, 0x00, 0x00),
    "yellow": RGBColor(0xB8, 0x86, 0x00),
    "blue":   RGBColor(0x00, 0x00, 0xCC),
}
GREEN = RGBColor(0x00, 0x70, 0x00)
BLACK = RGBColor(0x00, 0x00, 0x00)
SEVERITY_COLOR = {
    "高风险": RGBColor(0xC0, 0x00, 0x00),
    "中风险": RGBColor(0xB8, 0x86, 0x00),
    "低风险": RGBColor(0x00, 0x70, 0x00),
}


def generate_all(analysis: dict, original_text: str, job_id: str, out_dir: str) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    paths = {
        "report":    os.path.join(out_dir, f"{job_id}_report.docx"),
        "annotated": os.path.join(out_dir, f"{job_id}_annotated.docx"),
        "revised":   os.path.join(out_dir, f"{job_id}_revised.docx"),
    }
    _gen_report(analysis, paths["report"])
    _gen_annotated(analysis, original_text, paths["annotated"])
    _gen_revised(analysis, original_text, paths["revised"])
    return paths


# ── helpers ──────────────────────────────────────────────────────────────────

def _setup(doc: Document):
    sec = doc.sections[0]
    sec.page_width  = Cm(21)
    sec.page_height = Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(3.18)
    sec.top_margin  = sec.bottom_margin = Cm(2.54)


def _set_font(run, size=12, bold=False, color=None, font="仿宋"):
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rf = OxmlElement("w:rFonts")
    rf.set(qn("w:eastAsia"), font)
    rf.set(qn("w:ascii"), font)
    rf.set(qn("w:hint"), "eastAsia")
    existing = rPr.find(qn("w:rFonts"))
    if existing is not None:
        rPr.remove(existing)
    rPr.insert(0, rf)


def _para(doc, sb=0, sa=4, align=WD_ALIGN_PARAGRAPH.LEFT):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(sb)
    p.paragraph_format.space_after  = Pt(sa)
    return p


def _run(p, text, size=12, bold=False, color=None, font="仿宋"):
    r = p.add_run(text)
    _set_font(r, size=size, bold=bold, color=color, font=font)
    return r


def _heading(doc, text, level=1):
    p = _para(doc, sb=6, sa=4)
    size = 14 if level == 1 else 12
    _run(p, text, size=size, bold=True, font="黑体")
    return p


def _set_cell_shading(cell, fill_hex):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


# ── Report ────────────────────────────────────────────────────────────────────

def _gen_report(analysis: dict, path: str):
    doc = Document()
    _setup(doc)

    # Title
    t = _para(doc, sa=6, align=WD_ALIGN_PARAGRAPH.CENTER)
    _run(t, "合同法律审查报告", size=18, bold=True, font="黑体")

    # Meta table
    table = doc.add_table(rows=4, cols=2)
    table.style = "Table Grid"
    meta = [
        ("审查日期", str(datetime.date.today())),
        ("审查立场", analysis.get("party_role", "")),
        ("整体风险等级", analysis.get("overall_risk", "")),
        ("发现问题数", str(len(analysis.get("issues", [])))),
    ]
    risk_colors = {"高": RGBColor(0xC0,0x00,0x00), "中": RGBColor(0xB8,0x86,0x00), "低": GREEN}
    for i, (k, v) in enumerate(meta):
        row = table.rows[i]
        row.cells[0].paragraphs[0].clear()
        row.cells[1].paragraphs[0].clear()
        _set_cell_shading(row.cells[0], "D9D9D9")
        rk = row.cells[0].paragraphs[0].add_run(k)
        _set_font(rk, size=10, bold=True)
        rv = row.cells[1].paragraphs[0].add_run(v)
        color = risk_colors.get(v) if k == "整体风险等级" else None
        _set_font(rv, size=10, color=color)

    doc.add_paragraph()
    _heading(doc, "一、合同概述", 1)
    p = _para(doc)
    _run(p, analysis.get("contract_summary", ""), size=12)

    _heading(doc, "二、风险问题详述", 1)
    for issue in analysis.get("issues", []):
        sev = issue.get("severity", "")
        sev_color = SEVERITY_COLOR.get(sev, BLACK)

        ph = _para(doc, sb=6, sa=2)
        _run(ph, f"{issue['id']}. [{sev}] {issue.get('category','')}", size=12, bold=True, color=sev_color, font="黑体")

        for label, key, color in [
            ("原文条款：", "original_clause", None),
            ("问题说明：", "issue_description", None),
            ("法律依据：", "legal_basis", RGBColor(0x40,0x40,0x80)),
            ("修改建议：", "suggested_revision", GREEN),
        ]:
            pp = _para(doc, sa=3)
            _run(pp, label, size=11, bold=True)
            _run(pp, issue.get(key, ""), size=11, color=color)

    _heading(doc, "三、总体建议", 1)
    p = _para(doc)
    _run(p, analysis.get("summary_advice", ""), size=12)

    doc.save(path)


# ── Annotated ─────────────────────────────────────────────────────────────────

def _gen_annotated(analysis: dict, original_text: str, path: str):
    doc = Document()
    _setup(doc)

    t = _para(doc, sa=4, align=WD_ALIGN_PARAGRAPH.CENTER)
    _run(t, "合同标注修订版", size=16, bold=True, font="黑体")

    # Legend
    leg = _para(doc, sa=8)
    _run(leg, "标注说明：", size=10, bold=True, font="黑体")
    _run(leg, " ■ 红色=高风险  ", size=10, color=COLOR_MAP["red"])
    _run(leg, " ■ 黄色=歧义/中风险  ", size=10, color=COLOR_MAP["yellow"])
    _run(leg, " ■ 蓝色=缺失条款  ", size=10, color=COLOR_MAP["blue"])
    _run(leg, " ■ 绿色=修改建议", size=10, color=GREEN)

    # Build lookup: first 40 chars of original_clause → (color, suggestion)
    lookup = {}
    for issue in analysis.get("issues", []):
        key = issue.get("original_clause", "")[:40].strip()
        if key:
            lookup[key] = (
                COLOR_MAP.get(issue.get("annotation_color", "yellow"), COLOR_MAP["yellow"]),
                issue.get("suggested_revision", ""),
                issue.get("severity", ""),
            )

    for line in original_text.split("\n"):
        if not line.strip():
            continue
        matched_color, suggestion, severity = None, "", ""
        for key, (col, sug, sev) in lookup.items():
            if key and key in line:
                matched_color, suggestion, severity = col, sug, sev
                break

        pp = _para(doc, sa=4)
        _run(pp, line, size=12, color=matched_color)
        if suggestion:
            ps = _para(doc, sa=6)
            _run(ps, f"    → 修改建议：{suggestion}", size=10, color=GREEN)

    doc.save(path)


# ── Revised ───────────────────────────────────────────────────────────────────

def _gen_revised(analysis: dict, original_text: str, path: str):
    doc = Document()
    _setup(doc)

    party = analysis.get("party_role", "乙方")
    t = _para(doc, sa=4, align=WD_ALIGN_PARAGRAPH.CENTER)
    _run(t, f"修改版合同（{party}版本）", size=16, bold=True, font="黑体")

    revised = original_text
    for issue in analysis.get("issues", []):
        orig = issue.get("original_clause", "").strip()
        new  = issue.get("suggested_revision", "").strip()
        if orig and new and orig in revised:
            revised = revised.replace(orig, new)

    for line in revised.split("\n"):
        if line.strip():
            pp = _para(doc, sa=4)
            _run(pp, line, size=12)

    doc.save(path)
