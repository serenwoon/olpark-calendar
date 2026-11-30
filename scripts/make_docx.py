"""볼트의 기획서 초안(md)을 제출용 docx로 옮긴다.

쓰기: .venv/bin/python scripts/make_docx.py <초안.md> <그림 폴더> <나갈.docx>
그림 폴더에 01_*.jpg, 02_*.jpg … 가 있으면 「(여기에 화면 그림」 줄 자리에 차례로 넣는다.
"""
import pathlib
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONT = "맑은 고딕"


def set_font(run, size=None, bold=None, color=None):
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def add_inline(par, text, size=10.5, bold=False):
    text = re.sub(r"<(https?://[^>]+)>", r"\1", text).replace("`", "")
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            set_font(par.add_run(part), size=size, bold=bold or i % 2 == 1)


COMPACT = False  # 요약서는 한 장에 들어가야 해서 조금 촘촘하게 짠다


def para(doc, text="", size=10.5, bold=False, indent=0, before=0, after=3):
    p = doc.add_paragraph()
    if not COMPACT and size == 10.5:
        size = 10
    if COMPACT:
        size, before, after = (9.5 if size == 10.5 else size - 1), before * 0.5, min(after, 1.5)
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.08 if COMPACT else 1.18
    if indent:
        p.paragraph_format.left_indent = Cm(indent)
    add_inline(p, text, size, bold)
    return p


def table(doc, rows):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            cl = t.cell(r, c)
            p = cl.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            add_inline(p, cell.strip(), 9.5, bold=(r == 0))
            if r == 0:
                tcPr = cl._element.get_or_add_tcPr()
                shd = tcPr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto", qn("w:fill"): "E8EFE9"})
                tcPr.append(shd)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def main(src, imgdir, out):
    text = pathlib.Path(src).read_text(encoding="utf-8")
    body = text.split("\n---\n", 2)[-1]          # 프론트매터와 머리 콜아웃 뒤부터
    lines = body.strip().split("\n")
    imgs = sorted(pathlib.Path(imgdir).glob("0*.jpg")) + sorted(pathlib.Path(imgdir).glob("0*.png"))
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    para(doc, "2026년도 공공데이터 활용 경진대회 기획서", 15, True, after=6)
    global COMPACT
    first_h1 = True
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("# "):
            if not first_h1:
                doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
            COMPACT = first_h1
            first_h1 = False
            head = {"기획 요약서 (1장)": "○ 기획 요약서 (1장 이내)", "상세 기획서 (10장 이내)": "○ 상세 기획서 (10장 이내)"}.get(ln[2:].strip(), ln[2:])
            para(doc, head, 14, True, before=2, after=8)
        elif ln.startswith("## "):
            para(doc, ln[3:], 13.5, True, before=10, after=4)
        elif ln.startswith("### "):
            para(doc, ln[4:], 11.5, True, before=6, after=3)
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c for c in lines[i].strip().strip("|").split("|")]
                if not re.fullmatch(r"[\s:\-|]+", lines[i]):
                    rows.append(cells)
                i += 1
            table(doc, rows)
            continue
        elif ln.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                p = para(doc, "", after=0, indent=0.4)
                set_font(p.add_run(lines[i]), size=9)
                i += 1
        elif ln.startswith("(여기에 화면 그림"):
            for im in imgs:
                doc.add_picture(str(im), width=Cm(12.5))
                cap = im.stem.split("_", 1)[-1].replace("_", " ")
                p = para(doc, "", after=6)
                set_font(p.add_run(f"그림. {cap}"), size=9, color=(0x55, 0x60, 0x58))
        elif re.match(r"^\s*([-*]|\d+\.) ", ln):
            depth = (len(ln) - len(ln.lstrip())) // 2
            m = re.match(r"^\s*([-*]|\d+\.) (.*)", ln)
            mark = "·" if m.group(1) in "-*" else m.group(1)
            if depth:
                mark = "-"
            para(doc, f"{mark} {m.group(2)}", indent=0.4 + 0.6 * depth, after=2)
        elif ln.strip() == "---" or not ln.strip():
            pass
        else:
            para(doc, ln)
        i += 1
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    print("저장:", out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
