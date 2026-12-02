#!/usr/bin/env python3
"""Sinh docs/Slide_GioiThieu_VisualParadigm.pptx — bài trình bày 10 trang
về công cụ Visual Paradigm (visual-paradigm.com).

Dùng lại toàn bộ hạ tầng dựng OOXML của tools/build_slides.py (không phụ thuộc
thư viện ngoài), chỉ thay phần nội dung 10 slide và đường dẫn file kết quả.
"""
import os, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from build_slides import (  # noqa: E402
    P, W, H, MARGIN, FONT, NS, emu, para, sp, txt, pic, png_size,
    Slide, card, row, rels, THEME, SLIDE_MASTER, SLIDE_LAYOUT,
)

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "docs", "Slide_GioiThieu_VisualParadigm.pptx")
IMG_DIR = os.path.join(ROOT, "assets", "exports")
HERO = os.path.join(IMG_DIR, "hinh-4-use-case.png")
FOOT = "visual-paradigm.com"


# ------------------------------------------------------------ 10 slide -------
def slide_01():
    s = Slide(1)
    s.add(sp(s.nid(), 0, 0, W, 10, fill=P["blue"]))
    s.add(sp(s.nid(), 0, 530, W, 10, fill=P["data_s"]))
    s.add(txt(s.nid(), MARGIN, 112, W - 2 * MARGIN, 24,
              para("PHÂN TÍCH & THIẾT KẾ HỆ THỐNG THÔNG TIN", sz=1250, b=1, color=P["actor_s"])))
    s.add(txt(s.nid(), MARGIN, 146, W - 2 * MARGIN, 80,
              para("Công cụ Visual Paradigm", sz=5000, b=1, color=P["navy"])))
    s.add(sp(s.nid(), MARGIN, 244, 110, 5, fill=P["data_s"]))
    s.add(txt(s.nid(), MARGIN, 268, 660, 70,
              para("Bộ công cụ mô hình hoá UML, BPMN, ERD và kỹ nghệ phần mềm\n"
                   "visual-paradigm.com — bản Community miễn phí cho việc học",
                   sz=1700, color="4A4A4A", line="118000")))
    tags = [("UML 2.x", "actor"), ("BPMN", "proc"), ("ERD", "data"),
            ("ArchiMate", "ai"), ("SysML", "dec"), ("Sinh mã", "ext")]
    x = MARGIN
    for lb, key in tags:
        s.add(sp(s.nid(), x, 372, 132, 34,
                 paras=para(lb, sz=1000, color="3A3A3A", align="ctr"),
                 fill=P[key + "_f"], line=P[key + "_s"], prst="roundRect", adj=18000))
        x += 140
    s.add(txt(s.nid(), MARGIN, 444, W - 2 * MARGIN, 22,
              para("Đề tài 70 — Hệ thống sàng lọc hồ sơ ứng viên  ·  10 slide",
                   sz=1150, color=P["muted"])))
    return s


def slide_02():
    s = Slide(2, "Visual Paradigm là gì?", "Tổng quan")
    s.add(txt(s.nid(), MARGIN, 138, W - 2 * MARGIN, 46,
              para("Phần mềm của hãng Visual Paradigm International (Hồng Kông), phục vụ "
                   "phân tích – thiết kế hệ thống theo các chuẩn UML, BPMN, ERD, ArchiMate. "
                   "Được dùng trong doanh nghiệp lẫn giảng dạy đại học.",
                   sz=1400, color="454545", line="115000")))
    w, gap, y = 282, 22, 206
    card(s, MARGIN, y, w, 244, "Không chỉ để vẽ",
         "Sơ đồ gắn với một mô hình chung: sửa tên một lớp thì mọi sơ đồ dùng lớp đó "
         "cùng đổi theo. Công cụ hiểu ý nghĩa phần tử, không chỉ hiểu hình khối.",
         P["actor_f"], P["actor_s"], icon="01")
    card(s, MARGIN + w + gap, y, w, 244, "Desktop và Online",
         "Bản cài cho Windows, macOS, Linux; kèm bản chạy trên trình duyệt. "
         "Một giấy phép dùng được cả hai hình thái.",
         P["proc_f"], P["proc_s"], icon="02")
    card(s, MARGIN + 2 * (w + gap), y, w, 244, "Miễn phí cho việc học",
         "Bản Community dùng vĩnh viễn cho mục đích phi thương mại: học tập, đồ án, "
         "nghiên cứu — đủ 13 sơ đồ UML 2.x.",
         P["data_f"], P["data_s"], icon="03")
    s.footer(FOOT)
    return s


def slide_03():
    s = Slide(3, "Hệ sinh thái sản phẩm", "Các thành phần")
    items = [
        ("VP Desktop", "Ứng dụng cài trên máy, đầy đủ nhất: mô hình hoá, sinh mã, "
         "thiết kế CSDL, xuất tài liệu.", "actor"),
        ("VP Online", "Chạy trên trình duyệt, thiên về vẽ nhanh và cộng tác; kèm kho "
         "mẫu biểu đồ, infographic.", "proc"),
        ("VPasCode", "Mô tả sơ đồ bằng văn bản, hệ thống dựng ra hình tương ứng — "
         "hợp với người quen viết mã.", "ai"),
        ("QueryBase", "Truy vấn và trích xuất dữ liệu từ mô hình đã dựng để phân tích, "
         "đối chiếu.", "data"),
        ("VP Notes", "Ghi chú và quản lý tri thức có hỗ trợ AI, gắn kèm tài liệu dự án.", "dec"),
    ]
    w, gap, y = 160, 12, 168
    x = MARGIN
    for t, b, key in items:
        ps = para(t, sz=1200, b=1, color=P["navy"], after=240)
        ps += para(b, sz=950, color="454545", line="110000")
        s.add(sp(s.nid(), x, y, w, 240, paras=ps, fill=P[key + "_f"], line=P[key + "_s"],
                 prst="roundRect", adj=7000, anchor="t", ins=(13, 13, 13, 11)))
        x += w + gap
    s.add(sp(s.nid(), MARGIN, 434, W - 2 * MARGIN, 46,
             paras=para("Với một đồ án môn học chỉ cần hai thành phần đầu: Desktop để dựng "
                        "mô hình đầy đủ, Online khi muốn mở nhanh trên máy khác.",
                        sz=1150, color="454545", align="ctr"),
             fill=P["note_f"], line=P["note_s"], prst="roundRect", adj=12000))
    s.footer(FOOT)
    return s


def slide_04():
    s = Slide(4, "Các loại sơ đồ hỗ trợ", "Phạm vi sử dụng")
    s.add(txt(s.nid(), MARGIN, 132, W - 2 * MARGIN, 22,
              para("Hơn 50 loại sơ đồ; riêng bản Community đã có đủ 13 sơ đồ UML 2.x.",
                   sz=1250, b=1, color=P["blue"])))
    items = [
        ("UML 2.x", "Use case, lớp, tuần tự, hoạt động, trạng thái, thành phần, triển khai — "
         "đủ 13 loại.", "actor"),
        ("ERD & DFD", "Mô hình dữ liệu mức quan niệm, logic, vật lý; sơ đồ luồng dữ liệu.", "data"),
        ("BPMN & CMMN", "Mô hình hoá quy trình nghiệp vụ và quản lý ca xử lý theo chuẩn OMG.", "proc"),
        ("SysML & C4", "Kỹ thuật hệ thống và mô tả kiến trúc phần mềm theo bốn mức C4.", "ai"),
        ("Kiến trúc doanh nghiệp", "ArchiMate, khung TOGAF ADM, Zachman, DoDAF, NAF.", "dec"),
        ("Phân tích & quản trị", "SWOT, PESTLE, Business Model Canvas, mindmap, Gantt, Kanban.", "ext"),
    ]
    w, hgt, gx, gy, y0 = 282, 132, 22, 20, 166
    for i, (t, b, key) in enumerate(items):
        x = MARGIN + (i % 3) * (w + gx)
        y = y0 + (i // 3) * (hgt + gy)
        card(s, x, y, w, hgt, t, b, P[key + "_f"], P[key + "_s"], tsz=1300, bsz=1000)
    s.add(txt(s.nid(), MARGIN, 462, W - 2 * MARGIN, 26,
              para("Đề tài 70 cần đúng nhóm 1 và nhóm 2: use case, lớp, tuần tự, hoạt động "
                   "và ERD.", sz=1150, italic=1, color=P["muted"])))
    s.footer(FOOT)
    return s


def slide_05():
    s = Slide(5, "Tính năng nổi bật", "Điểm mạnh")
    items = [
        ("Sinh mã & dịch ngược", "Sơ đồ lớp ⇄ mã nguồn Java, C#, C++, PHP, Python… "
         "sửa bên nào cũng đồng bộ được sang bên kia.", "actor"),
        ("Thiết kế cơ sở dữ liệu", "ERD sinh ra script DDL; ngược lại đọc CSDL có sẵn "
         "dựng lại thành ERD.", "data"),
        ("Doc. Composer", "Kéo thả phần tử mô hình vào trình soạn tài liệu, xuất báo cáo "
         "Word/PDF theo mẫu.", "proc"),
        ("Làm việc nhóm", "Kho lưu trữ dùng chung, nhiều người sửa đồng thời, có bình luận "
         "và lịch sử phiên bản.", "ai"),
        ("Wireframe & prototype", "Phác thảo màn hình web, desktop, mobile; nối thành "
         "storyboard và wireflow.", "dec"),
        ("Quản lý dự án Agile", "Gantt, PERT, WBS, user story map, bảng Scrum theo các "
         "khung Scrum, LeSS, Nexus.", "ext"),
        ("Trợ lý AI", "Mô tả bằng câu chữ để sinh sơ đồ, rồi nhờ chatbot chỉnh sửa "
         "tiếp bằng hội thoại.", "ai"),
        ("Tích hợp công cụ khác", "Bổ trợ cho Eclipse, IntelliJ IDEA, Visual Studio; "
         "xuất sang Confluence, Jira.", "proc"),
    ]
    w, hgt, gx, gy, y0 = 200, 140, 16, 20, 158
    for i, (t, b, key) in enumerate(items):
        x = MARGIN + (i % 4) * (w + gx)
        y = y0 + (i // 4) * (hgt + gy)
        card(s, x, y, w, hgt, t, b, P[key + "_f"], P[key + "_s"], tsz=1200, bsz=950)
    s.footer(FOOT)
    return s


def slide_06():
    s = Slide(6, "Các phiên bản và chi phí", "Giấy phép")
    widths = [186, 138, 262, 262]
    y = 150
    row(s, y, ["Phiên bản", "Giá tham khảo", "Phù hợp với", "Điểm cần lưu ý"], widths, 38,
        P["blue"], P["blue"], bold=1, sz=1150, color=P["white"])
    data = [
        ("Community", "Miễn phí", "Sinh viên, đồ án, nghiên cứu phi thương mại",
         "Hình xuất ra có logo Visual Paradigm; cấm dùng cho mục đích thương mại"),
        ("Modeler", "99 USD", "Chỉ cần vẽ mô hình cơ bản",
         "Không có sinh mã và phần lớn công cụ nâng cao"),
        ("Standard", "349 USD", "Nhóm nhỏ, dự án vừa",
         "Thiếu một số tính năng chuyên sâu của bản Professional"),
        ("Professional", "799 USD", "Nhóm phát triển chuyên nghiệp",
         "Đủ sinh mã, CSDL, tài liệu; chưa có đủ bộ kiến trúc doanh nghiệp"),
        ("Enterprise", "1.999 USD", "Doanh nghiệp, kiến trúc tổng thể",
         "Đầy đủ nhất — ArchiMate, TOGAF, DoDAF; giá cao nhất"),
    ]
    y += 38
    for i, r in enumerate(data):
        fill = P["proc_f"] if i == 0 else (P["white"] if i % 2 else P["note_f"])
        row(s, y, list(r), widths, 48, fill, P["note_s"], sz=1000)
        y += 48
    s.add(txt(s.nid(), MARGIN, y + 12, W - 2 * MARGIN, 40,
              para("Giấy phép vĩnh viễn kiểu floating; mua bản Desktop được dùng kèm "
                   "Visual Paradigm Online. Giá tra tại visual-paradigm.com/shop "
                   "(số liệu tháng 9/2026).",
                   sz=1050, italic=1, color=P["muted"], line="110000")))
    s.footer(FOOT)
    return s


def slide_07():
    s = Slide(7, "So với draw.io", "Đối chiếu")
    widths = [216, 316, 316]
    y = 146
    row(s, y, ["Tiêu chí", "Visual Paradigm", "draw.io"], widths, 36,
        P["blue"], P["blue"], bold=1, sz=1150, color=P["white"])
    data = [
        ("Định vị", "Bộ công cụ mô hình hoá và kỹ nghệ phần mềm", "Công cụ vẽ sơ đồ thuần"),
        ("Chi phí", "Community miễn phí (phi thương mại); bản trả phí 99 – 1.999 USD",
         "Miễn phí hoàn toàn, mã nguồn mở"),
        ("Hiểu ngữ nghĩa mô hình", "Có — phần tử dùng lại giữa các sơ đồ, kiểm tra nhất quán",
         "Không — hình vẽ chỉ là hình vẽ"),
        ("Sinh mã / CSDL", "Có, hai chiều với mã nguồn và DDL", "Không hỗ trợ"),
        ("Sinh tài liệu", "Doc. Composer xuất Word/PDF theo mẫu", "Xuất ảnh rồi tự ghép tay"),
        ("Định dạng file", "Định dạng riêng của hãng", "XML mở (.drawio), hợp với Git"),
        ("Độ nặng", "Ứng dụng Java, khởi động chậm, tốn RAM", "Nhẹ, chạy ngay trên trình duyệt"),
    ]
    y += 36
    for i, r in enumerate(data):
        fill = P["white"] if i % 2 == 0 else P["note_f"]
        row(s, y, list(r), widths, 38, fill, P["note_s"], sz=1000)
        y += 38
    s.add(txt(s.nid(), MARGIN, y + 12, W - 2 * MARGIN, 26,
              para("Hai công cụ bù cho nhau: Visual Paradigm mạnh khi cần mô hình chặt chẽ, "
                   "draw.io nhanh khi chỉ cần một hình minh hoạ.",
                   sz=1100, italic=1, color=P["muted"])))
    s.footer(FOOT)
    return s


def slide_08():
    s = Slide(8, "Áp dụng vào Đề tài 70", "Quy trình thực tế")
    steps = [
        ("1. Use case", "Xác định tác nhân\nvà chức năng", "actor"),
        ("2. Sơ đồ lớp", "Mô hình hoá\nnghiệp vụ", "proc"),
        ("3. Tuần tự", "Luồng sàng lọc\nhồ sơ ứng viên", "ai"),
        ("4. ERD → DDL", "Sinh script\ntạo bảng", "data"),
        ("5. Doc. Composer", "Xuất chương\nthiết kế", "dec"),
    ]
    bw, gap = 160, 12
    x, y = MARGIN, 148
    for i, (t, b, key) in enumerate(steps):
        ps = para(t, sz=1200, b=1, color=P["navy"], after=200)
        ps += para(b, sz=950, color="454545", line="108000")
        s.add(sp(s.nid(), x, y, bw, 78, paras=ps, fill=P[key + "_f"], line=P[key + "_s"],
                 prst="roundRect", adj=9000, anchor="ctr", ins=(11, 8, 11, 8)))
        if i < len(steps) - 1:
            s.add(sp(s.nid(), x + bw + 1, y + 31, gap - 2, 16,
                     fill=P["muted"], prst="rightArrow"))
        x += bw + gap
    s.add(txt(s.nid(), MARGIN, 236, W - 2 * MARGIN, 22,
              para("Ưu điểm so với vẽ rời: các bước dùng chung một mô hình, nên đổi tên "
                   "một thực thể là cả năm sơ đồ cùng khớp lại.",
                   sz=1050, italic=1, color=P["muted"])))
    box_x, box_y, box_w, box_h = MARGIN, 266, W - 2 * MARGIN, 200
    if os.path.exists(HERO):
        iw, ih = png_size(HERO)
        scale = min(box_w / iw, box_h / ih)
        dw, dh = iw * scale, ih * scale
        dx = box_x + (box_w - dw) / 2
        dy = box_y + (box_h - dh) / 2
        s.rels.append(("rId1", "image", "../media/image1.png"))
        s.add(sp(s.nid(), dx - 6, dy - 6, dw + 12, dh + 12,
                 fill=P["white"], line=P["note_s"]))
        s.add(pic(s.nid(), "rId1", dx, dy, dw, dh, "Hình 4 — Sơ đồ use case"))
    s.add(txt(s.nid(), MARGIN, 470, W - 2 * MARGIN, 18,
              para("Bước 1 của đề tài: Hình 4 — Sơ đồ use case tổng thể",
                   sz=1000, color=P["muted"], align="ctr")))
    s.footer(FOOT)
    return s


def slide_09():
    s = Slide(9, "Điểm mạnh và điểm cần cân nhắc", "Đánh giá")
    colw = 412
    s.add(txt(s.nid(), MARGIN, 142, colw, 20,
              para("Điểm mạnh", sz=1350, b=1, color=P["proc_s"])))
    s.add(txt(s.nid(), MARGIN + colw + 24, 142, colw, 20,
              para("Điểm cần cân nhắc", sz=1350, b=1, color=P["ext_s"])))
    pros = [
        ("Một mô hình cho mọi sơ đồ", "Phần tử khai báo một lần, dùng lại ở tất cả sơ đồ; "
         "công cụ tự cảnh báo khi mâu thuẫn."),
        ("Bao trọn vòng đời", "Từ thu thập yêu cầu, thiết kế, sinh mã, tới quản lý dự án "
         "trong cùng một phần mềm."),
        ("Xuất tài liệu tự động", "Doc. Composer dựng chương thiết kế từ chính mô hình, "
         "đỡ phải chép hình thủ công."),
        ("Chuẩn hoá ký hiệu", "Bám sát chuẩn OMG nên sơ đồ đúng quy ước — điểm được "
         "chấm kỹ trong đồ án."),
    ]
    cons = [
        ("Bản Community có ràng buộc", "Hình xuất ra bị đóng logo và chỉ được dùng cho "
         "mục đích phi thương mại."),
        ("Nặng máy", "Ứng dụng nền Java, khởi động chậm và tốn RAM hơn công cụ vẽ "
         "trên trình duyệt."),
        ("Khó quản lý bằng Git", "File dự án là định dạng riêng, không so sánh được "
         "từng dòng như .drawio."),
        ("Học mất thời gian", "Giao diện nhiều chức năng; cần vài buổi làm quen trước "
         "khi dùng trơn tru."),
    ]
    for col, (items, key) in enumerate([(pros, "proc"), (cons, "ext")]):
        x = MARGIN + col * (colw + 24)
        y = 168
        for t, b in items:
            ps = para(t, sz=1200, b=1, color=P["navy"], after=180)
            ps += para(b, sz=1000, color="454545", line="110000")
            s.add(sp(s.nid(), x, y, colw, 72, paras=ps, fill=P[key + "_f"],
                     line=P[key + "_s"], prst="roundRect", adj=9000, anchor="ctr",
                     ins=(14, 8, 14, 8)))
            y += 78
    s.footer(FOOT)
    return s


def slide_10():
    s = Slide(10, "Kết luận", "Tóm lại")
    points = [
        ("Chọn Visual Paradigm khi cần mô hình chặt chẽ",
         "Đồ án phân tích – thiết kế đòi hỏi sơ đồ đúng chuẩn và nhất quán với nhau; "
         "đây là việc công cụ vẽ thuần không làm thay được.", "proc"),
        ("Bản Community đủ cho sinh viên",
         "Miễn phí vĩnh viễn, đủ 13 sơ đồ UML 2.x cùng ERD; chỉ cần chấp nhận logo "
         "trên hình xuất ra.", "actor"),
        ("Kết hợp hai công cụ là hợp lý nhất",
         "Visual Paradigm cho mô hình chính thức, draw.io cho các hình minh hoạ nhanh "
         "cần sinh tự động bằng script.", "ai"),
    ]
    y = 158
    for t, b, key in points:
        ps = para(t, sz=1350, b=1, color=P["navy"], after=220)
        ps += para(b, sz=1050, color="454545", line="112000")
        s.add(sp(s.nid(), MARGIN, y, 540, 92, paras=ps, fill=P[key + "_f"],
                 line=P[key + "_s"], prst="roundRect", adj=8000, anchor="ctr",
                 ins=(16, 10, 16, 10)))
        y += 100
    ps = para("Tài nguyên", sz=1300, b=1, color=P["navy"], after=300)
    for line_ in ["visual-paradigm.com/download/community.jsp",
                  "  Tải bản Community miễn phí",
                  "online.visual-paradigm.com", "  Bản chạy trên trình duyệt",
                  "guides.visual-paradigm.com", "  Hướng dẫn và ví dụ theo từng sơ đồ"]:
        is_link = not line_.startswith(" ")
        ps += para(line_, sz=950, b=1 if is_link else 0,
                   color=P["blue"] if is_link else "555555",
                   after=100 if is_link else 260)
    s.add(sp(s.nid(), 628, 158, W - MARGIN - 628, 292, paras=ps,
             fill=P["note_f"], line=P["note_s"], prst="roundRect", adj=6000,
             anchor="t", ins=(18, 16, 14, 14)))
    s.add(txt(s.nid(), MARGIN, 464, W - 2 * MARGIN, 24,
              para("Cảm ơn đã theo dõi.", sz=1400, b=1, color=P["navy"])))
    s.footer(FOOT)
    return s


SLIDES = [slide_01, slide_02, slide_03, slide_04, slide_05,
          slide_06, slide_07, slide_08, slide_09, slide_10]

RT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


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
            r = list(s.rels) + [("rId99", "slideLayout", "../slideLayouts/slideLayout1.xml")]
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", rels(r))
        if os.path.exists(HERO):
            z.write(HERO, "ppt/media/image1.png")
    print(f"Đã ghi {OUT} ({os.path.getsize(OUT):,} byte, {n} slide)")


if __name__ == "__main__":
    build()
