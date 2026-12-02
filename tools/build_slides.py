#!/usr/bin/env python3
"""Sinh docs/Slide_GioiThieu_DrawIO.pptx — bài trình bày 10 trang về công cụ draw.io.

Không phụ thuộc thư viện ngoài: tự dựng gói OOXML (PresentationML) bằng zipfile,
cùng cách làm với tools/build_docx.py. Khổ slide 16:9.

Hệ toạ độ nội bộ dùng "px" trên khung ảo 960x540; 1 px = 12700 EMU.
"""
import os, struct, zipfile
from xml.sax.saxutils import escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "docs", "Slide_GioiThieu_DrawIO.pptx")
IMG_DIR = os.path.join(ROOT, "assets", "exports")

PX = 12700              # EMU trên mỗi px của khung ảo
W, H = 960, 540         # khung ảo 16:9
MARGIN = 56
FONT = "Segoe UI"

# Bảng màu bám theo tools/drawio_lib.py để slide và sơ đồ nhìn cùng một hệ
P = {
    "navy": "1F3864", "blue": "2F5496",
    "actor_f": "DAE8FC", "actor_s": "6C8EBF",
    "proc_f":  "D5E8D4", "proc_s":  "82B366",
    "ai_f":    "E1D5E7", "ai_s":    "9673A6",
    "data_f":  "FFE6CC", "data_s":  "D79B00",
    "dec_f":   "FFF2CC", "dec_s":   "D6B656",
    "ext_f":   "F8CECC", "ext_s":   "B85450",
    "note_f":  "F7F7F9", "note_s":  "D8D8DE",
    "text": "333333", "muted": "6B7280", "white": "FFFFFF",
}

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')


def esc(s):
    return escape(str(s), {'"': "&quot;"})


def emu(v):
    return int(round(v * PX))


# ---------------------------------------------------------------- văn bản ----
def para(text, sz=1400, b=0, color=None, align="l", font=FONT, after=0,
         line=None, bullet=False, italic=0):
    """Một đoạn văn bản. text có thể chứa \n để tách thành nhiều đoạn."""
    color = color or P["text"]
    out = []
    for chunk in str(text).split("\n"):
        ppr = []
        if line:
            ppr.append(f'<a:lnSpc><a:spcPct val="{line}"/></a:lnSpc>')
        if after:
            ppr.append(f'<a:spcAft><a:spcPts val="{after}"/></a:spcAft>')
        attrs = f' algn="{align}"'
        if bullet:
            attrs += ' marL="152400" indent="-152400"'
            ppr.append('<a:buFont typeface="Arial"/><a:buChar char="•"/>')
        else:
            ppr.append("<a:buNone/>")
        ppr_xml = f'<a:pPr{attrs}>{"".join(ppr)}</a:pPr>'
        if chunk == "":
            out.append(f"<a:p>{ppr_xml}</a:p>")
            continue
        rpr = (f'<a:rPr lang="vi-VN" sz="{sz}" b="{b}" i="{italic}" dirty="0">'
               f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
               f'<a:latin typeface="{font}"/><a:cs typeface="{font}"/></a:rPr>')
        out.append(f"<a:p>{ppr_xml}<a:r>{rpr}<a:t>{esc(chunk)}</a:t></a:r></a:p>")
    return "".join(out)


def sp(sid, x, y, w, h, paras="", fill=None, line=None, lw=1.0, prst="rect",
       adj=None, anchor="ctr", ins=(10, 6, 10, 6), name=None):
    """Một hình chữ nhật / bo góc / hình học khác kèm chữ bên trong."""
    fill_xml = f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else "<a:noFill/>"
    if line:
        ln_xml = (f'<a:ln w="{int(lw * 12700)}" cap="flat">'
                  f'<a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>')
    else:
        ln_xml = "<a:ln><a:noFill/></a:ln>"
    av = f'<a:gd name="adj" fmla="val {adj}"/>' if adj is not None else ""
    l, t, r, bm = ins
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{esc(name or ("sp" + str(sid)))}"/>'
        f'<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/>'
        f'<a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>'
        f'<a:prstGeom prst="{prst}"><a:avLst>{av}</a:avLst></a:prstGeom>'
        f'{fill_xml}{ln_xml}</p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" anchor="{anchor}" '
        f'lIns="{emu(l)}" tIns="{emu(t)}" rIns="{emu(r)}" bIns="{emu(bm)}">'
        f'<a:noAutofit/></a:bodyPr><a:lstStyle/>{paras or para("", sz=100)}</p:txBody></p:sp>')


def txt(sid, x, y, w, h, paras, anchor="t", align=None):
    return sp(sid, x, y, w, h, paras=paras, anchor=anchor, ins=(0, 0, 0, 0))


def pic(sid, rid, x, y, w, h, name="hinh"):
    return (
        f'<p:pic><p:nvPicPr><p:cNvPr id="{sid}" name="{esc(name)}"/>'
        f'<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
        f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
        f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/>'
        f'<a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(26)
    return struct.unpack(">II", head[16:24])


# ------------------------------------------------------------- bộ khung ------
class Slide:
    def __init__(self, num, title=None, eyebrow=None):
        self.num = num
        self.body = []
        self.rels = []
        self._id = 1
        if title is not None:
            self.chrome(title, eyebrow)

    def nid(self):
        self._id += 1
        return self._id

    def add(self, xml):
        self.body.append(xml)

    def chrome(self, title, eyebrow=None):
        """Thanh tiêu đề chuẩn cho các slide nội dung."""
        self.add(sp(self.nid(), 0, 0, W, 6, fill=P["blue"]))
        y = 34
        if eyebrow:
            self.add(txt(self.nid(), MARGIN, y, W - 2 * MARGIN, 20,
                         para(eyebrow.upper(), sz=1050, b=1, color=P["actor_s"])))
            y += 22
        self.add(txt(self.nid(), MARGIN, y, W - 2 * MARGIN, 40,
                     para(title, sz=2600, b=1, color=P["navy"])))
        self.add(sp(self.nid(), MARGIN, y + 44, 64, 4, fill=P["data_s"]))

    def footer(self, note=""):
        self.add(sp(self.nid(), MARGIN, 496, W - 2 * MARGIN, 1, fill="E5E5EA"))
        self.add(txt(self.nid(), MARGIN, 504, 640, 18,
                     para(note or "draw.io / diagrams.net", sz=900, color=P["muted"])))
        self.add(txt(self.nid(), W - MARGIN - 120, 504, 120, 18,
                     para(f"{self.num} / 10", sz=900, color=P["muted"], align="r")))

    def xml(self):
        return (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<p:sld {NS}><p:cSld><p:spTree>'
            f'<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            f'<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
            f'<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
            f'{"".join(self.body)}</p:spTree></p:cSld>'
            f'<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def card(s, x, y, w, h, title, body, fill, stroke, tsz=1350, bsz=1050, icon=None):
    ps = ""
    if icon:
        ps += para(icon, sz=1600, b=1, color=stroke, after=200)
    ps += para(title, sz=tsz, b=1, color=P["navy"], after=300)
    if body:
        ps += para(body, sz=bsz, color="454545", line="108000")
    s.add(sp(s.nid(), x, y, w, h, paras=ps, fill=fill, line=stroke,
             prst="roundRect", adj=7000, anchor="t", ins=(14, 12, 14, 12)))


def row(s, y, cells, widths, h, fill, stroke, bold=0, sz=1050, color=None):
    x = MARGIN
    for text, wd in zip(cells, widths):
        s.add(sp(s.nid(), x, y, wd, h,
                 paras=para(text, sz=sz, b=bold, color=color or P["text"], line="100000"),
                 fill=fill, line=stroke, ins=(10, 6, 8, 6)))
        x += wd


# ------------------------------------------------------------ 10 slide -------
def slide_01():
    s = Slide(1)
    s.add(sp(s.nid(), 0, 0, W, 10, fill=P["blue"]))
    s.add(sp(s.nid(), 0, 530, W, 10, fill=P["data_s"]))
    s.add(txt(s.nid(), MARGIN, 118, W - 2 * MARGIN, 24,
              para("PHÂN TÍCH & THIẾT KẾ HỆ THỐNG THÔNG TIN", sz=1250, b=1, color=P["actor_s"])))
    s.add(txt(s.nid(), MARGIN, 152, W - 2 * MARGIN, 80,
              para("Công cụ vẽ sơ đồ draw.io", sz=5000, b=1, color=P["navy"])))
    s.add(sp(s.nid(), MARGIN, 250, 110, 5, fill=P["data_s"]))
    s.add(txt(s.nid(), MARGIN, 274, 620, 70,
              para("diagrams.net — vẽ lưu đồ, UML, ERD và kiến trúc hệ thống\n"
                   "miễn phí, mã nguồn mở, chạy được trên mọi nền tảng",
                   sz=1700, color="4A4A4A", line="118000")))
    # dải màu quy ước, nhắc lại bảng màu dùng trong sơ đồ của đề tài
    labels = [("Người dùng", "actor"), ("Nghiệp vụ", "proc"), ("AI", "ai"),
              ("Dữ liệu", "data"), ("Quyết định", "dec"), ("Ngoại lệ", "ext")]
    x = MARGIN
    for lb, key in labels:
        s.add(sp(s.nid(), x, 380, 132, 34,
                 paras=para(lb, sz=1000, color="3A3A3A", align="ctr"),
                 fill=P[key + "_f"], line=P[key + "_s"], prst="roundRect", adj=18000))
        x += 140
    s.add(txt(s.nid(), MARGIN, 452, W - 2 * MARGIN, 22,
              para("Đề tài 70 — Hệ thống sàng lọc hồ sơ ứng viên  ·  10 slide",
                   sz=1150, color=P["muted"])))
    return s


def slide_02():
    s = Slide(2, "draw.io là gì?", "Tổng quan")
    s.add(txt(s.nid(), MARGIN, 138, W - 2 * MARGIN, 44,
              para("Ứng dụng vẽ sơ đồ miễn phí, mã nguồn mở (giấy phép Apache 2.0), "
                   "chạy trực tiếp trên trình duyệt hoặc cài về máy.",
                   sz=1450, color="454545", line="115000")))
    w, gap = 282, 22
    y = 200
    card(s, MARGIN, y, w, 250, "Miễn phí, không cần tài khoản",
         "Mở app.diagrams.net là vẽ được ngay. Không giới hạn số sơ đồ, "
         "không watermark, không bản dùng thử hết hạn.",
         P["actor_f"], P["actor_s"], icon="01")
    card(s, MARGIN + w + gap, y, w, 250, "Hai tên gọi, một sản phẩm",
         "draw.io là tên gốc; diagrams.net là tên miền chính thức từ năm 2020. "
         "Cùng một công cụ, cùng một định dạng file .drawio.",
         P["proc_f"], P["proc_s"], icon="02")
    card(s, MARGIN + 2 * (w + gap), y, w, 250, "Dữ liệu thuộc về bạn",
         "File lưu trên máy hoặc trên Drive / OneDrive của chính bạn. "
         "Không bắt buộc gửi sơ đồ lên máy chủ của nhà cung cấp.",
         P["data_f"], P["data_s"], icon="03")
    s.footer("Mã nguồn: github.com/jgraph/drawio")
    return s


def slide_03():
    s = Slide(3, "Vì sao chọn draw.io?", "So sánh")
    widths = [212, 212, 212, 212]
    y = 156
    row(s, y, ["Tiêu chí", "draw.io", "Microsoft Visio", "Lucidchart"], widths, 40,
        P["blue"], P["blue"], bold=1, sz=1200, color=P["white"])
    data = [
        ("Chi phí", "Miễn phí hoàn toàn", "Trả phí bản quyền", "Miễn phí có giới hạn"),
        ("Nền tảng", "Web, Windows, macOS, Linux", "Chủ yếu Windows", "Chỉ trên web"),
        ("Làm việc offline", "Có — bản Desktop", "Có", "Hạn chế"),
        ("Định dạng file", "XML mở (.drawio)", ".vsdx đóng", "Độc quyền, trên đám mây"),
        ("Quản lý bằng Git", "Tốt — file văn bản", "Kém — file nhị phân", "Không áp dụng"),
        ("Sinh sơ đồ tự động", "Được, bằng script", "Cần lập trình VBA", "Qua API trả phí"),
    ]
    y += 40
    for i, r in enumerate(data):
        fill = P["white"] if i % 2 == 0 else P["note_f"]
        row(s, y, list(r), widths, 40, fill, P["note_s"], sz=1050)
        y += 40
    s.add(txt(s.nid(), MARGIN, y + 14, W - 2 * MARGIN, 24,
              para("Với một đồ án môn học, draw.io đáp ứng đủ mà không tốn chi phí bản quyền.",
                   sz=1150, italic=1, color=P["muted"])))
    s.footer()
    return s


def slide_04():
    s = Slide(4, "Bốn cách sử dụng", "Cài đặt & truy cập")
    w, gap = 208, 20
    y = 178
    items = [
        ("Trình duyệt", "app.diagrams.net", "Không cần cài đặt. Mở link là dùng được ngay "
         "trên bất kỳ máy nào.", "actor"),
        ("Ứng dụng máy tính", "draw.io Desktop", "Bản cài cho Windows, macOS, Linux. "
         "Chạy offline hoàn toàn, không cần mạng.", "proc"),
        ("Tiện ích VS Code", "Draw.io Integration", "Mở và sửa file .drawio ngay trong "
         "trình soạn thảo mã, cạnh source code.", "ai"),
        ("Tích hợp sẵn", "Confluence, Drive…", "Nhúng vào Confluence, Jira, Google Drive, "
         "OneDrive, Notion, Nextcloud.", "data"),
    ]
    x = MARGIN
    for title, sub, body, key in items:
        ps = para(title, sz=1400, b=1, color=P["navy"], after=200)
        ps += para(sub, sz=1000, b=1, color=P[key + "_s"], after=400)
        ps += para(body, sz=1050, color="454545", line="110000")
        s.add(sp(s.nid(), x, y, w, 236, paras=ps, fill=P[key + "_f"], line=P[key + "_s"],
                 prst="roundRect", adj=7000, anchor="t", ins=(14, 14, 14, 12)))
        x += w + gap
    s.add(sp(s.nid(), MARGIN, 440, W - 2 * MARGIN, 44,
             paras=para("Cả bốn cách đều đọc chung một định dạng .drawio — mở ở đâu cũng ra "
                        "đúng sơ đồ đó, không cần chuyển đổi.",
                        sz=1150, color="454545", align="ctr"),
             fill=P["note_f"], line=P["note_s"], prst="roundRect", adj=12000))
    s.footer()
    return s


def slide_05():
    s = Slide(5, "Giao diện làm việc", "Làm quen")
    top, left = 172, MARGIN
    cw = W - 2 * MARGIN
    # thanh menu
    s.add(sp(s.nid(), left, top, cw, 34,
             paras=para("Thanh menu & công cụ  —  File · Edit · View · Arrange · Extras",
                        sz=1050, b=1, color=P["navy"]),
             fill=P["dec_f"], line=P["dec_s"], ins=(14, 4, 14, 4)))
    body_y, body_h = top + 34, 190
    s.add(sp(s.nid(), left, body_y, 190, body_h,
             paras=para("Thư viện hình\n(Shapes)", sz=1250, b=1, color=P["navy"], align="ctr"),
             fill=P["actor_f"], line=P["actor_s"]))
    s.add(sp(s.nid(), left + 190, body_y, cw - 190 - 200, body_h,
             paras=para("Khung vẽ\n(Canvas)", sz=1400, b=1, color=P["navy"], align="ctr"),
             fill=P["white"], line=P["note_s"]))
    s.add(sp(s.nid(), left + cw - 200, body_y, 200, body_h,
             paras=para("Bảng định dạng\n(Format)", sz=1250, b=1, color=P["navy"], align="ctr"),
             fill=P["ai_f"], line=P["ai_s"]))
    tabs_y = body_y + body_h
    s.add(sp(s.nid(), left, tabs_y, cw, 30,
             paras=para("Các tab trang ở đáy — mỗi sơ đồ một trang trong cùng một file",
                        sz=1000, color="454545"),
             fill=P["note_f"], line=P["note_s"], ins=(14, 4, 14, 4)))
    notes = [
        ("Thư viện hình", "Tìm hình theo từ khoá; bật thêm bộ UML, ERD, BPMN, AWS "
         "ở nút “More Shapes”.", "actor"),
        ("Khung vẽ", "Rê chuột vào cạnh hình, kéo mũi tên xanh để tạo hình mới đã nối sẵn.", "proc"),
        ("Bảng định dạng", "Chỉnh màu, đường viền, kiểu mũi tên; tab Arrange để canh vị trí "
         "và kích thước chính xác.", "ai"),
    ]
    x, w = MARGIN, 282
    for t, b, key in notes:
        ps = para(t, sz=1200, b=1, color=P[key + "_s"], after=200)
        ps += para(b, sz=1000, color="454545", line="110000")
        s.add(txt(s.nid(), x, 452, w, 60, ps))
        x += w + 22
    s.footer()
    return s


def slide_06():
    s = Slide(6, "Các loại sơ đồ hỗ trợ", "Phạm vi sử dụng")
    w, hgt, gx, gy = 282, 132, 22, 20
    y0 = 168
    items = [
        ("Lưu đồ (Flowchart)", "Quy trình nghiệp vụ, sơ đồ hoạt động, luồng xử lý.", "proc"),
        ("UML", "Use case, lớp, tuần tự, trạng thái, thành phần, triển khai.", "actor"),
        ("ERD", "Sơ đồ thực thể – liên kết, mô hình hoá cơ sở dữ liệu.", "data"),
        ("Kiến trúc & mạng", "Sơ đồ hệ thống, hạ tầng, bộ hình AWS / Azure / GCP.", "ai"),
        ("Wireframe / Mockup", "Phác thảo bố cục màn hình trước khi lập trình giao diện.", "dec"),
        ("BPMN, Mindmap, Gantt", "Sơ đồ nghiệp vụ chuẩn, sơ đồ tư duy, tiến độ dự án.", "ext"),
    ]
    for i, (t, b, key) in enumerate(items):
        x = MARGIN + (i % 3) * (w + gx)
        y = y0 + (i // 3) * (hgt + gy)
        card(s, x, y, w, hgt, t, b, P[key + "_f"], P[key + "_s"], tsz=1300, bsz=1050)
    s.add(txt(s.nid(), MARGIN, 462, W - 2 * MARGIN, 26,
              para("Đề tài 70 dùng 5 trong số này: quy trình nghiệp vụ, use case, kiến trúc, "
                   "ERD, tuần tự — cộng thêm một trang phác thảo giao diện.",
                   sz=1150, italic=1, color=P["muted"])))
    s.footer()
    return s


def slide_07():
    s = Slide(7, "Định dạng file .drawio", "Điểm mạnh kỹ thuật")
    code = ('<mxCell id="n1" value="Nộp CV"\n'
            '  style="rounded=1;fillColor=#d5e8d4;"\n'
            '  vertex="1" parent="1">\n'
            '  <mxGeometry x="80" y="40"\n'
            '    width="160" height="40"\n'
            '    as="geometry"/>\n'
            '</mxCell>')
    s.add(txt(s.nid(), MARGIN, 148, 420, 20,
              para("Bên trong file chỉ là XML:", sz=1150, b=1, color=P["navy"])))
    s.add(sp(s.nid(), MARGIN, 174, 420, 190,
             paras=para(code, sz=900, color="2B3A4A", font="Consolas", line="115000"),
             fill="F4F6F8", line=P["note_s"], anchor="t", ins=(14, 12, 12, 12)))
    s.add(txt(s.nid(), MARGIN, 376, 420, 60,
              para("Một hình = một thẻ <mxCell>. Đọc được, sửa được bằng tay, "
                   "và quan trọng nhất: máy sinh ra được.",
                   sz=1050, color="454545", line="112000")))
    bullets = [
        ("So sánh phiên bản dễ dàng", "Là văn bản thuần nên Git chỉ ra đúng dòng nào đã đổi — "
         "khác hẳn file nhị phân của Visio."),
        ("Sinh sơ đồ bằng script", "Viết Python/Node để dựng hàng trăm hình theo quy tắc, "
         "thay vì kéo thả từng cái."),
        ("Xuất nhiều định dạng", "PNG, SVG, PDF, HTML, VSDX. PNG và SVG còn nhúng được "
         "XML gốc để mở lại chỉnh sửa."),
        ("Không khoá nhà cung cấp", "Định dạng công khai, đọc được kể cả khi không còn "
         "dùng draw.io nữa."),
    ]
    x0, w = 520, W - MARGIN - 520
    y = 152
    for t, b in bullets:
        ps = para(t, sz=1250, b=1, color=P["navy"], after=200)
        ps += para(b, sz=1050, color="454545", line="110000")
        s.add(sp(s.nid(), x0, y, w, 76, paras=ps, fill=P["note_f"], line=P["note_s"],
                 prst="roundRect", adj=9000, anchor="ctr", ins=(14, 8, 14, 8)))
        y += 84
    s.footer()
    return s


def slide_08():
    s = Slide(8, "Áp dụng trong Đề tài 70", "Quy trình thực tế")
    steps = [
        ("1. Sinh sơ đồ", "tools/build_diagrams.py\ndựng XML bằng Python", "proc"),
        ("2. File nguồn", "he-thong-sang-loc-cv.drawio\n7 trang sơ đồ", "actor"),
        ("3. Xuất ảnh", "render_diagrams.py\nra 7 file PNG", "data"),
        ("4. Ghép báo cáo", "build_docx.py\nchèn hình vào Word", "ai"),
    ]
    bw, gap = 200, 16
    x, y = MARGIN, 152
    for i, (t, b, key) in enumerate(steps):
        ps = para(t, sz=1250, b=1, color=P["navy"], after=200)
        ps += para(b, sz=950, color="454545", line="110000")
        s.add(sp(s.nid(), x, y, bw, 80, paras=ps, fill=P[key + "_f"], line=P[key + "_s"],
                 prst="roundRect", adj=9000, anchor="ctr", ins=(12, 8, 12, 8)))
        if i < len(steps) - 1:
            s.add(sp(s.nid(), x + bw + 1, y + 32, gap - 2, 16,
                     fill=P["muted"], prst="rightArrow"))
        x += bw + gap
    s.add(txt(s.nid(), MARGIN, 244, W - 2 * MARGIN, 20,
              para("Sơ đồ là kết quả biên dịch từ mã nguồn, không phải file vẽ tay — "
                   "sửa một lần, cả báo cáo cập nhật theo.",
                   sz=1050, italic=1, color=P["muted"])))
    # ảnh minh hoạ: hình 1 của đề tài
    img = os.path.join(IMG_DIR, "hinh-1-quy-trinh.png")
    box_x, box_y, box_w, box_h = MARGIN, 272, W - 2 * MARGIN, 196
    if os.path.exists(img):
        iw, ih = png_size(img)
        scale = min(box_w / iw, box_h / ih)
        dw, dh = iw * scale, ih * scale
        dx = box_x + (box_w - dw) / 2
        dy = box_y + (box_h - dh) / 2
        s.rels.append(("rId1", "image", "../media/image1.png"))
        s.add(sp(s.nid(), dx - 6, dy - 6, dw + 12, dh + 12,
                 fill=P["white"], line=P["note_s"]))
        s.add(pic(s.nid(), "rId1", dx, dy, dw, dh, "Hình 1 — Quy trình nghiệp vụ"))
    s.add(txt(s.nid(), MARGIN, 472, W - 2 * MARGIN, 18,
              para("Kết quả bước 3: Hình 1 — Quy trình nghiệp vụ tổng thể",
                   sz=1000, color=P["muted"], align="ctr")))
    s.footer()
    return s


def slide_09():
    s = Slide(9, "Mẹo dùng và phím tắt", "Thực hành")
    s.add(txt(s.nid(), MARGIN, 148, 430, 20,
              para("Phím tắt hay dùng", sz=1300, b=1, color=P["navy"])))
    keys = [
        ("Ctrl + Shift + H", "Thu sơ đồ vừa khít khung nhìn"),
        ("Ctrl + D", "Nhân bản hình đang chọn"),
        ("Ctrl + E", "Sửa style của hình bằng văn bản"),
        ("Ctrl + Alt + C / V", "Sao chép / dán định dạng"),
        ("Ctrl + G  /  Ctrl + Shift + U", "Nhóm / bỏ nhóm"),
        ("Ctrl + Shift + F / B", "Đưa hình lên trên / xuống dưới"),
        ("F2", "Sửa nhãn của hình đang chọn"),
    ]
    y = 178
    for i, (k, d) in enumerate(keys):
        fill = P["white"] if i % 2 == 0 else P["note_f"]
        s.add(sp(s.nid(), MARGIN, y, 180, 38,
                 paras=para(k, sz=1000, b=1, color=P["blue"], font="Consolas"),
                 fill=fill, line=P["note_s"], ins=(10, 4, 6, 4)))
        s.add(sp(s.nid(), MARGIN + 180, y, 250, 38,
                 paras=para(d, sz=1000, color="454545"),
                 fill=fill, line=P["note_s"], ins=(10, 4, 6, 4)))
        y += 38
    s.add(txt(s.nid(), 520, 148, W - MARGIN - 520, 20,
              para("Kinh nghiệm khi vẽ", sz=1300, b=1, color=P["navy"])))
    tips = [
        ("Thống nhất bảng màu từ đầu", "Mỗi màu mang một ý nghĩa cố định xuyên suốt "
         "tất cả sơ đồ — người đọc nhìn màu là hiểu vai trò."),
        ("Mỗi sơ đồ một trang", "Dùng tab ở đáy thay vì tách thành nhiều file rời, "
         "tránh lệch phiên bản."),
        ("Sửa nhanh bằng XML", "Extras → Edit Diagram cho phép sửa thẳng XML của cả trang, "
         "nhanh hơn kéo thả khi đổi hàng loạt."),
        ("Xuất ảnh để in", "Khi xuất PNG chọn Zoom 200–300% và bật Transparent Background "
         "để hình nét khi in báo cáo."),
    ]
    y = 178
    for t, b in tips:
        ps = para(t, sz=1150, b=1, color=P["navy"], after=180)
        ps += para(b, sz=1000, color="454545", line="110000")
        s.add(sp(s.nid(), 520, y, W - MARGIN - 520, 62, paras=ps,
                 fill=P["dec_f"], line=P["dec_s"], prst="roundRect", adj=9000,
                 anchor="ctr", ins=(14, 8, 14, 8)))
        y += 70
    s.footer()
    return s


def slide_10():
    s = Slide(10, "Kết luận", "Tóm lại")
    points = [
        ("Đủ dùng cho một đồ án hệ thống thông tin",
         "Miễn phí, đa nền tảng, hỗ trợ đầy đủ lưu đồ, UML, ERD, kiến trúc và wireframe.", "proc"),
        ("Định dạng mở là điểm ăn tiền",
         "File XML cho phép sinh tự động bằng script và quản lý phiên bản bằng Git — "
         "điều các công cụ đóng không làm được.", "actor"),
        ("Sơ đồ tốt là sơ đồ nhất quán",
         "Một bảng màu, một bộ ký hiệu, một nguồn duy nhất cho mỗi sơ đồ.", "ai"),
    ]
    y = 158
    for t, b, key in points:
        ps = para(t, sz=1400, b=1, color=P["navy"], after=220)
        ps += para(b, sz=1100, color="454545", line="112000")
        s.add(sp(s.nid(), MARGIN, y, 540, 88, paras=ps, fill=P[key + "_f"],
                 line=P[key + "_s"], prst="roundRect", adj=8000, anchor="ctr",
                 ins=(16, 10, 16, 10)))
        y += 98
    ps = para("Tài nguyên", sz=1300, b=1, color=P["navy"], after=300)
    for line_ in ["app.diagrams.net", "  Dùng ngay trên trình duyệt",
                  "github.com/jgraph/drawio-desktop", "  Bản cài đặt cho máy tính",
                  "drawio-app.com/blog", "  Hướng dẫn và mẹo chính thức"]:
        is_link = not line_.startswith(" ")
        ps += para(line_, sz=1000, b=1 if is_link else 0,
                   color=P["blue"] if is_link else "555555",
                   after=100 if is_link else 260)
    s.add(sp(s.nid(), 628, 158, W - MARGIN - 628, 286, paras=ps,
             fill=P["note_f"], line=P["note_s"], prst="roundRect", adj=6000,
             anchor="t", ins=(18, 16, 16, 14)))
    s.add(txt(s.nid(), MARGIN, 458, W - 2 * MARGIN, 24,
              para("Cảm ơn đã theo dõi.", sz=1400, b=1, color=P["navy"])))
    s.footer()
    return s


SLIDES = [slide_01, slide_02, slide_03, slide_04, slide_05,
          slide_06, slide_07, slide_08, slide_09, slide_10]

# ------------------------------------------------------- các part cố định ----
THEME = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="DrawIO">
<a:themeElements>
<a:clrScheme name="DrawIO"><a:dk1><a:srgbClr val="000000"/></a:dk1>
<a:lt1><a:srgbClr val="FFFFFF"/></a:lt1><a:dk2><a:srgbClr val="1F3864"/></a:dk2>
<a:lt2><a:srgbClr val="F7F7F9"/></a:lt2>
<a:accent1><a:srgbClr val="6C8EBF"/></a:accent1><a:accent2><a:srgbClr val="82B366"/></a:accent2>
<a:accent3><a:srgbClr val="9673A6"/></a:accent3><a:accent4><a:srgbClr val="D79B00"/></a:accent4>
<a:accent5><a:srgbClr val="D6B656"/></a:accent5><a:accent6><a:srgbClr val="B85450"/></a:accent6>
<a:hlink><a:srgbClr val="2F5496"/></a:hlink><a:folHlink><a:srgbClr val="9673A6"/></a:folHlink>
</a:clrScheme>
<a:fontScheme name="DrawIO">
<a:majorFont><a:latin typeface="{FONT}"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>
<a:minorFont><a:latin typeface="{FONT}"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>
</a:fontScheme>
<a:fmtScheme name="DrawIO">
<a:fillStyleLst>
<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
</a:fillStyleLst>
<a:lnStyleLst>
<a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln>
<a:ln w="12700"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln>
<a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:prstDash val="solid"/></a:ln>
</a:lnStyleLst>
<a:effectStyleLst>
<a:effectStyle><a:effectLst/></a:effectStyle>
<a:effectStyle><a:effectLst/></a:effectStyle>
<a:effectStyle><a:effectLst/></a:effectStyle>
</a:effectStyleLst>
<a:bgFillStyleLst>
<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
</a:bgFillStyleLst>
</a:fmtScheme>
</a:themeElements></a:theme>'''

EMPTY_TREE = ('<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/>'
              '</p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
              '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree>')

SLIDE_MASTER = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<p:sldMaster {NS}><p:cSld><p:bg><p:bgPr>'
                f'<a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/>'
                f'</p:bgPr></p:bg>{EMPTY_TREE}</p:cSld>'
                f'<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" '
                f'accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" '
                f'accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
                f'<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/>'
                f'</p:sldLayoutIdLst></p:sldMaster>')

SLIDE_LAYOUT = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<p:sldLayout {NS} type="blank" preserve="1">'
                f'<p:cSld name="Trong">{EMPTY_TREE}</p:cSld>'
                f'<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')

RT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
REL_TYPE = {
    "officeDocument": RT + "officeDocument",
    "slideMaster": RT + "slideMaster",
    "slideLayout": RT + "slideLayout",
    "slide": RT + "slide",
    "theme": RT + "theme",
    "image": RT + "image",
}


def rels(items):
    body = "".join(
        f'<Relationship Id="{rid}" Type="{REL_TYPE[typ]}" Target="{tgt}"/>'
        for rid, typ, tgt in items)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
            f'relationships">{body}</Relationships>')


def build():
    slides = [fn() for fn in SLIDES]
    n = len(slides)

    ct = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
          '<Default Extension="xml" ContentType="application/xml"/>',
          '<Default Extension="png" ContentType="image/png"/>',
          '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>',
          '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>',
          '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>',
          '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>']
    for i in range(1, n + 1):
        ct.append(f'<Override PartName="/ppt/slides/slide{i}.xml" '
                  f'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>')
    ct.append("</Types>")

    sld_ids = "".join(f'<p:sldId id="{255 + i}" r:id="rId{i + 1}"/>' for i in range(1, n + 1))
    presentation = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<p:presentation {NS} saveSubsetFonts="1">'
        f'<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f'<p:sldIdLst>{sld_ids}</p:sldIdLst>'
        f'<p:sldSz cx="{emu(W)}" cy="{emu(H)}"/><p:notesSz cx="6858000" cy="9144000"/>'
        f'</p:presentation>')

    pres_rels = [("rId1", "slideMaster", "slideMasters/slideMaster1.xml")]
    for i in range(1, n + 1):
        pres_rels.append((f"rId{i + 1}", "slide", f"slides/slide{i}.xml"))
    pres_rels.append((f"rId{n + 2}", "theme", "theme/theme1.xml"))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "".join(ct))
        z.writestr("_rels/.rels", rels([("rId1", "officeDocument", "ppt/presentation.xml")]))
        z.writestr("ppt/presentation.xml", presentation)
        z.writestr("ppt/_rels/presentation.xml.rels", rels(pres_rels))
        z.writestr("ppt/slideMasters/slideMaster1.xml", SLIDE_MASTER)
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", rels([
            ("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"),
            ("rId2", "theme", "../theme/theme1.xml")]))
        z.writestr("ppt/slideLayouts/slideLayout1.xml", SLIDE_LAYOUT)
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", rels([
            ("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")]))
        z.writestr("ppt/theme/theme1.xml", THEME)
        for i, s in enumerate(slides, 1):
            z.writestr(f"ppt/slides/slide{i}.xml", s.xml())
            r = [("rId99", "slideLayout", "../slideLayouts/slideLayout1.xml")]
            r = [(rid, typ, tgt) for rid, typ, tgt in s.rels] + r
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", rels(r))
        img = os.path.join(IMG_DIR, "hinh-1-quy-trinh.png")
        if os.path.exists(img):
            z.write(img, "ppt/media/image1.png")
    print(f"Đã ghi {OUT} ({os.path.getsize(OUT):,} byte, {n} slide)")


if __name__ == "__main__":
    build()
