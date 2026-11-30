"""볼트의 기획서(md)를 제주 기획서 · Nitto 신청서와 같은 모양의 docx로 옮긴다.

- 글꼴: 페이퍼로지 4 Regular(본문) · 6 SemiBold(제목 · 강조). 글꼴 파일을 문서에 넣어 다른 PC에서도 같은 모양으로 열린다.
- 모양: 굵은 밑줄 제목, 주황 네모 소제목, 세로줄 없는 표, 꼬리말 쪽 번호.

쓰기: .venv/bin/python scripts/make_docx_pl.py <기획서.md> <그림 폴더> <나갈.docx>
"""
import pathlib
import re
import shutil
import sys
import uuid
import zipfile

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

REG, SB = "Paperlogy 4 Regular", "Paperlogy 6 SemiBold"
FONT_FILES = {REG: "Paperlogy-4Regular.ttf", SB: "Paperlogy-6SemiBold.ttf"}
FONT_DIR = pathlib.Path.home() / "Library" / "Fonts"
INK, SUB, ACC = (0x11, 0x13, 0x12), (0x5C, 0x60, 0x5E), (0xC8, 0x50, 0x1E)
LINE, ALT = "D6D8D5", "F4F4F2"
TEXT_W = 18.0  # 본문 폭(cm) = 21 - 1.5 * 2

compact = False


def font(run, name=REG, size=10, color=INK):
    run.font.name = name
    rf = run._element.rPr.rFonts
    for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(k), name)
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(*color)
    run.bold = False


def inline(par, text, size=10, name=REG, color=INK):
    text = re.sub(r"<(https?://[^>]+)>", r"\1", text).replace("`", "")
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if part:
            font(par.add_run(part), SB if i % 2 else name, size, color)


def para(doc, text="", size=None, name=REG, color=INK, before=0, after=3, indent=0, hang=0, line=None, keep=False):
    p = doc.add_paragraph()
    f = p.paragraph_format
    size = size or (9.5 if compact else 10)
    f.space_before, f.space_after = Pt(before), Pt(after if not compact else min(after, 2))
    f.line_spacing = line or (1.22 if compact else 1.34)
    if indent:
        f.left_indent = Cm(indent)
    if hang:
        f.first_line_indent = Cm(-hang)
    if keep:
        f.keep_with_next = True
    if text:
        inline(p, text, size, name, color)
    return p


def border(p, sz=18, color="111312", space=3):
    pPr = p._p.get_or_add_pPr()
    bd = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", str(sz)), ("w:space", str(space)), ("w:color", color)):
        b.set(qn(k), v)
    bd.append(b)
    pPr.append(bd)


def shade(p, fill=ALT):
    pPr = p._p.get_or_add_pPr()
    s = OxmlElement("w:shd")
    for k, v in (("w:val", "clear"), ("w:color", "auto"), ("w:fill", fill)):
        s.set(qn(k), v)
    pPr.append(s)


def h1(doc, text):
    p = para(doc, "", before=0, after=7, line=1.1, keep=True)
    font(p.add_run(text), SB, 16)
    border(p, 20)


def h2(doc, text):
    m = re.match(r"^(\d+\.)\s*(.*)", text)
    p = para(doc, "", before=11, after=5, line=1.1, keep=True)
    if m:
        font(p.add_run(m.group(1) + " "), SB, 14, ACC)
        font(p.add_run(m.group(2)), SB, 14)
    else:
        font(p.add_run(text), SB, 14)
    border(p, 14)


def h3(doc, text, size=11):
    p = para(doc, "", before=7, after=3, line=1.15, keep=True)
    font(p.add_run("■ "), SB, size - 3.5, ACC)
    font(p.add_run(text), SB, size)


def cell_border(cell, **edges):
    tcPr = cell._element.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for edge, (sz, color) in edges.items():
        e = OxmlElement(f"w:{edge}")
        for k, v in (("w:val", "single" if sz else "nil"), ("w:sz", str(sz)), ("w:space", "0"), ("w:color", color)):
            e.set(qn(k), v)
        b.append(e)
    tcPr.append(b)


def table(doc, rows):
    n = len(rows[0])
    t = doc.add_table(rows=len(rows), cols=n)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    lens = [min(max(max(len(r[c].strip()) for r in rows), 5), 34) for c in range(n)]
    widths = [TEXT_W * x / sum(lens) for x in lens]
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            cell = t.cell(r, c)
            cell.width = Cm(widths[c])
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1.5)
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.line_spacing = 1.25
            p.paragraph_format.keep_with_next = r < len(rows) - 1   # 표가 쪽 사이에서 갈라지지 않게
            head = r == 0
            inline(p, text.strip(), 8.6 if head else 9, SB if head or (c == 0 and n <= 3) else REG)
            cell_border(cell,
                        top=(12, "111312") if head else (0, "auto"),
                        bottom=(6, "111312") if head else (4, LINE),
                        left=(0, "auto"), right=(0, "auto"))
    para(doc, "", size=4, after=2, line=1)


def crop(inline_shape, left=0.195, right=0.195):
    """화면 그림의 빈 양옆을 잘라 낸다(srcRect, 단위는 1/1000 %)."""
    blip_fill = inline_shape._inline.graphic.graphicData.pic.blipFill
    src = OxmlElement("a:srcRect")
    src.set("l", str(int(left * 100000)))
    src.set("r", str(int(right * 100000)))
    blip_fill.insert(1, src)


def pictures(doc, imgs):
    """그림을 두 장씩 나란히 놓는다."""
    w = (TEXT_W - 0.6) / 2
    t = doc.add_table(rows=(len(imgs) + 1) // 2, cols=2)
    t.autofit = False
    for i, im in enumerate(imgs):
        cell = t.cell(i // 2, i % 2)
        cell.width = Cm(TEXT_W / 2)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        shp = p.add_run().add_picture(str(im), width=Cm(w))
        # 원본은 1512x719, 가운데 61%만 남기므로 높이를 그 비율로 맞춘다
        shp.height = int(shp.width * 719 / (1512 * 0.61))
        crop(shp)
        cap = cell.add_paragraph()
        cap.paragraph_format.space_after = Pt(6)
        cap.paragraph_format.line_spacing = 1.2
        font(cap.add_run(f"그림 {i + 1}. " + im.stem.split("_", 1)[-1]), REG, 8, SUB)
    para(doc, "", size=4, after=0, line=1)


def page_number(par):
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        r = par.add_run()
        font(r, REG, 8, SUB)
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        r._r.append(el)


def build(src, imgdir, out):
    global compact
    body = pathlib.Path(src).read_text(encoding="utf-8").split("\n---\n", 2)[-1]
    lines = body.strip().split("\n")
    imgs = sorted(pathlib.Path(imgdir).glob("0*.jpg")) + sorted(pathlib.Path(imgdir).glob("0*.png"))
    doc = Document()
    doc.core_properties.title = "2026년도 공공데이터 활용 경진대회 기획서 — 올림픽공원 붐비는 날 달력"
    doc.core_properties.author = "정운"
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.5)
    sec.top_margin, sec.bottom_margin = Cm(1.5), Cm(1.4)
    sec.header_distance, sec.footer_distance = Cm(0.7), Cm(0.6)
    hp = sec.header.paragraphs[0]
    font(hp.add_run("2026년도 공공데이터 활용 경진대회 · 기획서"), REG, 8, SUB)
    font(hp.add_run("\t\t올림픽공원 붐비는 날 달력"), REG, 8, SUB)
    border(hp, 4, LINE, 4)
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    page_number(fp)

    first_h1, title_next = True, False
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if ln.startswith("# "):
            if not first_h1:
                doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
            compact, first_h1 = first_h1, False
            head = {"기획 요약서 (1장)": "기획 요약서 (1장 이내)"}.get(ln[2:].strip(), ln[2:].strip())
            h1(doc, head)
        elif ln.startswith("## "):
            h2(doc, ln[3:])
        elif ln.startswith("### "):
            h3(doc, ln[4:], 11.5)
        elif re.fullmatch(r"\*\*[^*]+\*\*", s):
            h3(doc, s.strip("*"), 10.5)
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
                p = para(doc, "", after=0, line=1.2, indent=0.2)
                font(p.add_run(lines[i]), REG, 8.2)
                shade(p)
                i += 1
            para(doc, "", size=4, after=2, line=1)
        elif s.startswith("(여기에 화면 그림"):
            pictures(doc, imgs)
        elif re.match(r"^\s*[-*] ", ln):
            depth = (len(ln) - len(ln.lstrip())) // 2
            para(doc, "•\t" + re.sub(r"^\s*[-*] ", "", ln), indent=0.45 + 0.5 * depth, hang=0.45, after=2.5)
        elif re.match(r"^\s*\d+\. ", ln):
            depth = (len(ln) - len(ln.lstrip())) // 2
            m = re.match(r"^\s*(\d+\.) (.*)", ln)
            para(doc, f"{m.group(1)}\t{m.group(2)}", indent=0.6 + 0.5 * depth, hang=0.6, after=2.5)
        elif not s or s == "---":
            pass
        elif title_next:
            p = para(doc, "", after=4, line=1.25)
            head, _, tail = s.partition(" — ")
            font(p.add_run(head), SB, 15)
            if tail:
                font(p.add_run("\n" + tail), REG, 10.5, SUB)
            title_next = False
        else:
            para(doc, ln, after=4)
        i += 1
    for p in doc.paragraphs:  # 탭 위치: 불릿 · 번호 뒤 글머리 맞춤은 내어쓰기로 충분하다
        pass
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    embed_fonts(out)
    print("저장:", out, f"({pathlib.Path(out).stat().st_size // 1024} KB)")


def obfuscate(data: bytes, guid: str) -> bytes:
    """ECMA-376 글꼴 난독화: GUID 16바이트를 뒤집어 앞 32바이트에 XOR 한다."""
    key = bytes.fromhex(guid.strip("{}").replace("-", ""))[::-1]
    head = bytes(b ^ key[i % 16] for i, b in enumerate(data[:32]))
    return head + data[32:]


def embed_fonts(path):
    tmp = pathlib.Path(str(path) + ".tmp")
    fonts, rels = [], []
    for n, (name, fname) in enumerate(FONT_FILES.items(), 1):
        guid = "{" + str(uuid.uuid4()).upper() + "}"
        fonts.append((name, f"rIdPL{n}", guid, f"fonts/font{n}.odttf", obfuscate((FONT_DIR / fname).read_bytes(), guid)))
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/fontTable.xml":
                x = data.decode("utf-8")
                for name, rid, guid, _, _ in fonts:
                    x = re.sub(r'<w:font w:name="%s">.*?</w:font>' % re.escape(name), "", x, flags=re.S)
                add = "".join(
                    f'<w:font w:name="{name}"><w:charset w:val="81"/><w:family w:val="auto"/><w:pitch w:val="variable"/>'
                    f'<w:embedRegular r:id="{rid}" w:fontKey="{guid}"/></w:font>' for name, rid, guid, _, _ in fonts)
                data = x.replace("</w:fonts>", add + "</w:fonts>").encode("utf-8")
            elif item.filename == "word/settings.xml":
                x = data.decode("utf-8")
                if "embedTrueTypeFonts" not in x:
                    x = re.sub(r"(<w:zoom[^>]*/>)", r"\1<w:embedTrueTypeFonts/>", x, count=1)
                data = x.encode("utf-8")
            elif item.filename == "[Content_Types].xml":
                x = data.decode("utf-8")
                if 'Extension="odttf"' not in x:
                    x = re.sub(r"(<Types[^>]*>)", r'\1<Default Extension="odttf" ContentType="application/vnd.openxmlformats-officedocument.obfuscatedFont"/>', x, count=1)
                data = x.encode("utf-8")
            zout.writestr(item, data)
        for _, rid, _, target, blob in fonts:
            zout.writestr("word/" + target, blob)
            rels.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/font" Target="{target}"/>')
        zout.writestr("word/_rels/fontTable.xml.rels",
                      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                      '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(rels) + "</Relationships>")
    shutil.move(tmp, path)


if __name__ == "__main__":
    build(*sys.argv[1:4])
