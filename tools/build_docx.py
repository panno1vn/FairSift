#!/usr/bin/env python3
"""Sinh docs/BaoCao_TienDo_DeTai70_v2.docx từ docs/BaoCao_TienDo_DeTai70.md.

Không phụ thuộc thư viện ngoài: tự dựng gói OOXML bằng zipfile.
Nếu trong assets/exports/ có tệp ảnh đặt tên hinh-<n>-*.png thì ảnh được
chèn ngay dưới dòng "Hình <n>." tương ứng; nếu chưa có thì chèn khung
giữ chỗ ghi rõ cần xuất hình nào từ app.diagrams.net.
"""
import os, sys, re, glob, struct, zipfile
from xml.sax.saxutils import escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MD = os.path.join(ROOT, "docs", "BaoCao_TienDo_DeTai70.md")
OUT = os.path.join(ROOT, "docs", "BaoCao_TienDo_DeTai70_v2.docx")
IMG_DIR = os.path.join(ROOT, "assets", "exports")

FONT = "Times New Roman"
EMU_PER_PX = 9525
CONTENT_W_EMU = 6.1 * 914400   # bề rộng vùng chữ trên khổ A4
MAX_H_EMU = 8.2 * 914400       # chiều cao tối đa để hình không tràn sang trang sau


def esc(s):
    return escape(s, {'"': "&quot;"})


def rpr(size=26, bold=False, italic=False, mono=False, color=None):
    f = "Consolas" if mono else FONT
    s = f'<w:rFonts w:ascii="{f}" w:hAnsi="{f}" w:cs="{f}" w:eastAsia="{f}"/>'
    if bold:
        s += '<w:b/><w:bCs/>'
    if italic:
        s += '<w:i/><w:iCs/>'
    if color:
        s += f'<w:color w:val="{color}"/>'
    s += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    return f"<w:rPr>{s}</w:rPr>"


def run(text, **kw):
    parts = []
    for i, chunk in enumerate(text.split("\n")):
        if i:
            parts.append("<w:br/>")
        parts.append(f'<w:t xml:space="preserve">{esc(chunk)}</w:t>')
    return f'<w:r>{rpr(**kw)}{"".join(parts)}</w:r>'


INLINE = re.compile(r"(\*\*.+?\*\*|`.+?`|\*[^*]+?\*)")


def runs(text, size=26, bold=False):
    """Chuyển markdown nội dòng (**đậm**, `mã`, *nghiêng*) thành các w:r."""
    out = []
    for tok in INLINE.split(text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            out.append(run(tok[2:-2], size=size, bold=True))
        elif tok.startswith("`") and tok.endswith("`"):
            out.append(run(tok[1:-1], size=size - 3, mono=True, color="1F4E79"))
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            out.append(run(tok[1:-1], size=size, italic=True))
        else:
            out.append(run(tok, size=size, bold=bold))
    return "".join(out)


def para(content, align="both", before=0, after=120, ind=0, line=300,
         style=None, keep=False, quote=False, hang=True):
    ppr = "<w:pPr>"
    if style:
        ppr += f'<w:pStyle w:val="{style}"/>'
    if keep:
        ppr += "<w:keepNext/>"
    if quote:
        # Khối trích dẫn: vạch xanh bên trái + nền xám nhạt (lời thoại kịch bản).
        ppr += ('<w:pBdr><w:left w:val="single" w:sz="18" w:space="8" w:color="2F5496"/></w:pBdr>'
                '<w:shd w:val="clear" w:color="auto" w:fill="F5F6F8"/>')
    if ind:
        ppr += (f'<w:ind w:left="{ind}" w:hanging="{min(ind, 283)}"/>' if hang
                else f'<w:ind w:left="{ind}" w:right="120"/>')
    ppr += f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>'
    ppr += f'<w:jc w:val="{align}"/></w:pPr>'
    return f"<w:p>{ppr}{content}</w:p>"


# ---------------------------------------------------------------- ảnh
def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    w, h = struct.unpack(">II", head[16:24])
    return w, h


def find_image(n):
    hits = sorted(glob.glob(os.path.join(IMG_DIR, f"hinh-{n}-*.png")) +
                  glob.glob(os.path.join(IMG_DIR, f"hinh-{n}.png")))
    return hits[0] if hits else None


def drawing(rid, cx, cy, name):
    return (
        f'<w:r>{rpr()}<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{rid}" name="{esc(name)}"/>'
        f'<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:nvPicPr><pic:cNvPr id="{rid}" name="{esc(name)}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="rId{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        f'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')


# ---------------------------------------------------------------- bảng
BORDER = ('<w:tblBorders>' + "".join(
    f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="999999"/>'
    for s in ("top", "left", "bottom", "right", "insideH", "insideV")) + '</w:tblBorders>')


def table(rows, widths):
    total = sum(widths)
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    xml = ('<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/>'
           f'<w:tblW w:w="{total}" w:type="dxa"/>{BORDER}'
           '<w:tblLayout w:type="fixed"/>'
           '<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="90" w:type="dxa"/>'
           '<w:bottom w:w="60" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tblCellMar>'
           f'</w:tblPr><w:tblGrid>{grid}</w:tblGrid>')
    for r, cells in enumerate(rows):
        head = (r == 0)
        trpr = '<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' if head else '<w:trPr><w:cantSplit/></w:trPr>'
        xml += f"<w:tr>{trpr}"
        for i, cell in enumerate(cells):
            shd = '<w:shd w:val="clear" w:color="auto" w:fill="EDEDED"/>' if head else ""
            body = "".join(
                para(runs(line, size=22, bold=head),
                     align="center" if head else "left", after=0, line=260)
                for line in cell.split("<br>")) or para("", after=0)
            xml += (f'<w:tc><w:tcPr><w:tcW w:w="{widths[i]}" w:type="dxa"/>{shd}'
                    f'<w:vAlign w:val="center"/></w:tcPr>{body}</w:tc>')
        xml += "</w:tr>"
    return xml + "</w:tbl>"


def col_widths(header, sample_rows, total=9350):
    n = len(header)
    weights = []
    for i in range(n):
        lens = [len(header[i])] + [len(r[i]) for r in sample_rows if i < len(r)]
        weights.append(max(8, sum(lens) / max(1, len(lens))))
    s = sum(weights)
    w = [max(700, int(total * x / s)) for x in weights]
    diff = total - sum(w)
    w[-1] += diff
    return w


# ---------------------------------------------------------------- parse markdown
def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def build_body(md):
    lines = md.split("\n")
    body, images, i = [], [], 0
    rid = 100
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()

        if not s or s == "---":
            i += 1
            continue

        # bảng markdown
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            header = split_row(s)
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i].strip()))
                i += 1
            widths = col_widths(header, rows)
            body.append(table([header] + rows, widths))
            body.append(para("", after=80))
            continue

        # khối mã
        if s.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            for c in code:
                body.append(para(run(c if c.strip() else " ", size=20, mono=True),
                                 align="left", after=0, line=240))
            body.append(para("", after=80))
            continue

        # tiêu đề
        m = re.match(r"^(#{1,3})\s+(.*)$", s)
        if m:
            lvl, txt = len(m.group(1)), m.group(2)
            if lvl == 1:
                body.append(para(runs(txt, size=32, bold=True), align="center",
                                 before=0, after=200, style="Heading1", keep=True))
            elif lvl == 2:
                body.append(para(runs(txt, size=28, bold=True), align="left",
                                 before=280, after=140, style="Heading2", keep=True))
            else:
                body.append(para(runs(txt, size=26, bold=True), align="left",
                                 before=200, after=100, style="Heading3", keep=True))
            i += 1
            continue

        # chú thích bảng / hình: *Bảng n. ...*
        if s.startswith("*") and s.endswith("*") and not s.startswith("**"):
            body.append(para(runs(s[1:-1], size=22, bold=False).replace("<w:rPr>", "<w:rPr><w:i/><w:iCs/>"),
                             align="center", after=200))
            i += 1
            continue

        # tham chiếu hình: **Hình n.** ...
        mh = re.match(r"^\*\*Hình (\d+)\.\*\*\s*(.*)$", s)
        if mh:
            n = int(mh.group(1))
            path = find_image(n)
            body.append(para(runs(s, size=24), align="center", after=100, keep=True))
            if path:
                rid += 1
                w, h = png_size(path)
                cx = min(CONTENT_W_EMU, w * EMU_PER_PX)
                cy = cx * h / w
                if cy > MAX_H_EMU:            # hình dọc: thu theo chiều cao
                    cx, cy = cx * MAX_H_EMU / cy, MAX_H_EMU
                cx, cy = int(cx), int(cy)
                images.append((rid, path))
                body.append(para(drawing(rid, cx, cy, f"Hinh {n}"), align="center", after=200))
            else:
                body.append(para(
                    run(f"[ Chèn ảnh: xuất trang sơ đồ tương ứng từ app.diagrams.net "
                        f"và lưu thành assets/exports/hinh-{n}-<ten>.png, sau đó chạy lại "
                        f"tools/build_docx.py ]", size=20, italic=True, color="808080"),
                    align="center", after=200))
            i += 1
            continue

        # khối trích dẫn "> ..." — lời thoại trong kịch bản thuyết trình
        if s.startswith(">"):
            block = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                block.append(lines[i].strip().lstrip(">").strip())
                i += 1
            doan, gom = [], []
            for c in block:                    # dòng trống trong blockquote = ngắt đoạn
                if c:
                    gom.append(c)
                elif gom:
                    doan.append(" ".join(gom))
                    gom = []
            if gom:
                doan.append(" ".join(gom))
            for k, d in enumerate(doan):
                body.append(para(runs(d, size=25), align="left", ind=340, hang=False,
                                 before=60 if k == 0 else 0,
                                 after=160 if k == len(doan) - 1 else 60,
                                 line=320, quote=True))
            body.append(para("", after=60))
            continue

        # danh sách
        mb = re.match(r"^[-•]\s+(.*)$", s)
        mn = re.match(r"^(\d+)\.\s+(.*)$", s)
        if mb:
            body.append(para(run("• ", size=26) + runs(mb.group(1)),
                             align="both", ind=360, after=60))
            i += 1
            continue
        if mn:
            body.append(para(run(mn.group(1) + ". ", size=26) + runs(mn.group(2)),
                             align="both", ind=360, after=60))
            i += 1
            continue

        # đoạn văn thường
        body.append(para(runs(s), align="both", after=140))
        i += 1
    return "".join(body), images


# ---------------------------------------------------------------- gói OOXML
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')

SECT = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1418" w:right="1134" w:bottom="1418" w:left="1701" '
        'w:header="709" w:footer="709" w:gutter="0"/>'
        '<w:footerReference w:type="default" r:id="rIdFooter"/>'
        '<w:cols w:space="708"/><w:docGrid w:linePitch="360"/></w:sectPr>')

STYLES = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles {NS}>
<w:docDefaults><w:rPrDefault><w:rPr>
<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}" w:eastAsia="{FONT}"/>
<w:sz w:val="26"/><w:szCs w:val="26"/><w:lang w:val="vi-VN"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="300" w:lineRule="auto"/></w:pPr></w:pPrDefault>
</w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/>
<w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr>
<w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/>
<w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr>
<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/>
<w:basedOn w:val="Normal"/><w:pPr><w:outlineLvl w:val="2"/></w:pPr>
<w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style>
<w:style w:type="table" w:styleId="TableGrid"><w:name w:val="Table Grid"/>
<w:tblPr>{BORDER}</w:tblPr></w:style>
</w:styles>'''

FOOTER = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr {NS}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>
<w:r><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="20"/></w:rPr>
<w:t xml:space="preserve">Đề tài 70 – Hệ thống sàng lọc CV hỗ trợ nhà tuyển dụng có tích hợp AI | Trang </w:t></w:r>
<w:r><w:fldChar w:fldCharType="begin"/></w:r>
<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>
<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>'''


def main(md_path=None, out_path=None):
    md_path = md_path or MD
    out_path = out_path or OUT
    with open(md_path, encoding="utf-8") as f:
        md = f.read()
    body, images = build_body(md)

    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           f'<w:document {NS}><w:body>{body}{SECT}</w:body></w:document>')

    rels = ['<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
            '<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>']
    for rid, path in images:
        rels.append(f'<Relationship Id="rId{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/hinh{rid}.png"/>')
    rels_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + "".join(rels) + "</Relationships>")

    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
          '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
          '</Types>')

    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                 '</Relationships>')

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", STYLES)
        z.writestr("word/footer1.xml", FOOTER)
        z.writestr("word/_rels/document.xml.rels", rels_xml)
        for rid, path in images:
            z.write(path, f"word/media/hinh{rid}.png")

    n_img = len(images)
    print(f"Đã ghi {out_path}")
    print(f"  - {len(md.split(chr(10))):,} dòng markdown nguồn")
    co_anh = bool(glob.glob(os.path.join(IMG_DIR, "hinh-*.png")))
    print(f"  - {n_img} ảnh được nhúng"
          + ("" if n_img or co_anh else " (chưa có ảnh nào trong assets/exports/)")
          + ("" if n_img else " (tài liệu không tham chiếu hình nào)" if co_anh else ""))


if __name__ == "__main__":
    # Không tham số -> sinh bản báo cáo như cũ.
    # Có tham số     -> build_docx.py <nguon.md> [ketqua.docx]
    a = sys.argv[1:]
    if not a:
        main()
    else:
        nguon = os.path.abspath(a[0])
        ket_qua = os.path.abspath(a[1]) if len(a) > 1 else os.path.splitext(nguon)[0] + ".docx"
        main(nguon, ket_qua)
