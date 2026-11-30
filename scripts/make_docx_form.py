"""기획서(md)를 주최 측 hwp 양식과 같은 모양(남색 띠 제목, 맑은 고딕, 선 있는 표)의 docx로 옮긴다.

이 docx를 한글 프로그램에서 열어 hwp로 저장해 제출한다.
쓰기: .venv/bin/python scripts/make_docx_form.py <기획서.md> <그림 폴더> <나갈.docx>
"""
import pathlib
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

F = "맑은 고딕"
NAVY, INK, SUB, WHITE = "1F3864", (0, 0, 0), (0x59, 0x59, 0x59), (0xFF, 0xFF, 0xFF)
HEAD_FILL = "DCE3F0"
TEXT_W = 17.0  # 21 - 2.0 * 2

compact = False


def font(run, size=10, bold=False, color=INK):
    run.font.name = F
    rf = run._element.rPr.rFonts
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(k), F)
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(*color)
    run.bold = bold


def inline(par, text, size=10, bold=False, color=INK):
    text = re.sub(r"<(https?://[^>]+)>", r"\1", text).replace("`", "")
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            font(par.add_run(part), size, bold or i % 2 == 1, color)


def para(doc, text="", size=None, bold=False, color=INK, before=0, after=3, indent=0, hang=0, line=None, keep=False):
    p = doc.add_paragraph()
    f = p.paragraph_format
    size = size or (9.5 if compact else 10)
    f.space_before, f.space_after = Pt(before), Pt(min(after, 2) if compact else after)
    f.line_spacing = line or (1.1 if compact else 1.2)
    if indent:
        f.left_indent = Cm(indent)
    if hang:
        f.first_line_indent = Cm(-hang)
    f.keep_with_next = keep
    if text:
        inline(p, text, size, bold, color)
    return p


def shade(p, fill):
    pPr = p._p.get_or_add_pPr()
    s = OxmlElement("w:shd")
    for k, v in (("w:val", "clear"), ("w:color", "auto"), ("w:fill", fill)):
        s.set(qn(k), v)
    pPr.append(s)


def box(p, sides=("top", "left", "bottom", "right"), sz=6, color="000000"):
    pPr = p._p.get_or_add_pPr()
    bd = OxmlElement("w:pBdr")
    for side in sides:
        b = OxmlElement(f"w:{side}")
        for k, v in (("w:val", "single"), ("w:sz", str(sz)), ("w:space", "3"), ("w:color", color)):
            b.set(qn(k), v)
        bd.append(b)
    pPr.append(bd)


def bar(doc, text, size=12, center=False, before=8):
    """양식의 남색 띠 제목."""
    p = para(doc, "", before=before, after=4, line=1.25, keep=True)
    font(p.add_run(" " + text), size, True, WHITE)
    shade(p, NAVY)
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return p


def table(doc, rows):
    n = len(rows[0])
    t = doc.add_table(rows=len(rows), cols=n)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    lens = [min(max(max(len(r[c].strip()) for r in rows), 5), 34) for c in range(n)]
    widths = [TEXT_W * x / sum(lens) for x in lens]
    for c in range(n):
        t.columns[c].width = Cm(widths[c])
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            cell = t.cell(r, c)
            cell.width = Cm(widths[c])
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = p.paragraph_format.space_before = Pt(0.5)
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.keep_with_next = r < len(rows) - 1
            inline(p, text.strip(), 8.8, bold=(r == 0))
            if r == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                tcPr = cell._element.get_or_add_tcPr()
                s = OxmlElement("w:shd")
                for k, v in (("w:val", "clear"), ("w:color", "auto"), ("w:fill", HEAD_FILL)):
                    s.set(qn(k), v)
                tcPr.append(s)
    para(doc, "", size=3, after=0, line=1)


def crop(shape, left=0.195, right=0.195):
    blip_fill = shape._inline.graphic.graphicData.pic.blipFill
    src = OxmlElement("a:srcRect")
    src.set("l", str(int(left * 100000)))
    src.set("r", str(int(right * 100000)))
    blip_fill.insert(1, src)


def pictures(doc, imgs):
    w = (TEXT_W - 0.6) / 2
    t = doc.add_table(rows=(len(imgs) + 1) // 2, cols=2)
    t.autofit = False
    for i, im in enumerate(imgs):
        cell = t.cell(i // 2, i % 2)
        cell.width = Cm(TEXT_W / 2)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(im), width=Cm(w))   # 그림은 미리 잘라 둔 것을 쓴다(한글이 srcRect 자르기를 못 그린다)
        cap = cell.add_paragraph()
        cap.paragraph_format.space_after = Pt(5)
        font(cap.add_run(f"그림 {i + 1}. " + im.stem.split("_", 1)[-1]), 8, False, SUB)
    para(doc, "", size=4, after=0, line=1)


def build(src, imgdir, out):
    global compact
    body = pathlib.Path(src).read_text(encoding="utf-8").split("\n---\n", 2)[-1]
    lines = body.strip().split("\n")
    imgs = sorted(pathlib.Path(imgdir).glob("0*.jpg")) + sorted(pathlib.Path(imgdir).glob("0*.png"))
    doc = Document()
    doc.core_properties.title = "2026년도 공공데이터 활용 경진대회 기획서"
    doc.core_properties.author = "정운"
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin, sec.bottom_margin = Cm(1.8), Cm(1.6)

    bar(doc, "붙임1   2026년도 공공데이터 활용 경진대회", 15, center=True, before=0)
    note = para(doc, "※ 본 기획서는 한글(hwp, hwpx) 이나 Word(doc, docx) 파일로 작성해 주시기 바랍니다.\n"
                     "※ 도표, 이미지, 영상 등을 자유롭게 활용하여 작성하시기 바랍니다.", 9, after=6, line=1.25)
    box(note)

    first_h1, title_next = True, False
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if ln.startswith("# "):
            if not first_h1:
                doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
            compact, first_h1 = first_h1, False
            head = {"기획 요약서 (1장)": "o 기획 요약서 (1장 이내)", "상세 기획서 (10장 이내)": "o 상세 기획서(10장 이내)"}.get(s[2:], s[2:])
            para(doc, head, 13, True, before=4, after=5, keep=True)
        elif ln.startswith("## "):
            bar(doc, ln[3:])
        elif ln.startswith("### "):
            p = para(doc, ln[4:], 11, True, before=6, after=3, keep=True)
            box(p, ("bottom",), 4, "7F7F7F")
        elif re.fullmatch(r"\*\*[^*]+\*\*", s):
            para(doc, ("" if compact else "▪ ") + s.strip("*"), 10.5, True, before=5, after=2, keep=True)
            title_next = s.strip("*").startswith("1. 활용사례명")
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.fullmatch(r"[\s:\-|]+", lines[i]):
                    rows.append(lines[i].strip().strip("|").split("|"))
                i += 1
            table(doc, rows)
            continue
        elif ln.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                p = para(doc, "", after=0, line=1.15, indent=0.2)
                font(p.add_run(lines[i]), 8.2)
                shade(p, "F2F2F2")
                i += 1
            para(doc, "", size=4, after=2, line=1)
        elif s.startswith("(여기에 화면 그림"):
            pictures(doc, imgs)
        elif re.match(r"^\s*[-*] ", ln):
            depth = (len(ln) - len(ln.lstrip())) // 2
            para(doc, "- " + re.sub(r"^\s*[-*] ", "", ln), indent=0.35 + 0.5 * depth, hang=0.35, after=2)
        elif re.match(r"^\s*\d+\. ", ln):
            depth = (len(ln) - len(ln.lstrip())) // 2
            m = re.match(r"^\s*(\d+\.) (.*)", ln)
            para(doc, f"{m.group(1)} {m.group(2)}", indent=0.5 + 0.5 * depth, hang=0.5, after=2)
        elif not s or s == "---":
            pass
        elif title_next:
            head, _, tail = s.partition(" — ")
            p = para(doc, "", after=3, line=1.2)
            font(p.add_run(head), 13, True)
            if tail:
                font(p.add_run("  " + tail), 10, False, SUB)
            title_next = False
        else:
            para(doc, ln, after=3)
        i += 1
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print("저장:", out)


if __name__ == "__main__":
    build(*sys.argv[1:4])
