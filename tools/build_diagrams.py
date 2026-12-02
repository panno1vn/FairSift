#!/usr/bin/env python3
"""Sinh diagrams/he-thong-sang-loc-cv.drawio (17 trang) cho Đề tài 70."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drawio_lib import (C, BASE, BOX, TERM, DIAMOND, UC, ACTOR, LANE_V,
                        EDGE, EDGE_STRAIGHT, EDGE_ER, node, edge, entity,
                        page, mxfile, esc)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "diagrams", "he-thong-sang-loc-cv.drawio")


# ============================================================
# Trang 1 – Sơ đồ quy trình nghiệp vụ tổng thể (swimlane)
# ============================================================
def p1_quy_trinh():
    c = []
    lanes = [
        ("lane1", "Ứng viên",                   40,  300),
        ("lane2", "Chuyên viên tuyển dụng",    340,  300),
        ("lane3", "Trưởng bộ phận",            640,  300),
        ("lane4", "Hệ thống / Dịch vụ AI",     940,  320),
    ]
    for lid, name, x, w in lanes:
        c.append(node(lid, name, x, 40, w, 1300, LANE_V + C["plain"]))

    X = {"uv": 70, "cv": 370, "tbp": 670, "sys": 980}
    W = 240

    steps = [
        ("n0",  "cv",  100, "Bắt đầu: phát sinh nhu cầu tuyển dụng", TERM + C["actor"], 50),
        ("n1",  "cv",  200, "1. Tạo tin tuyển dụng; khai báo tiêu chí bắt buộc, tiêu chí ưu tiên và trọng số", BASE + C["actor"], 80),
        ("n2",  "tbp", 320, "2. Duyệt tin tuyển dụng?", DIAMOND + C["decide"], 90),
        ("n3",  "sys", 450, "Đăng tin lên cổng tuyển dụng, mở cổng nhận hồ sơ", BASE + C["process"], 60),
        ("n4",  "uv",  550, "3. Ứng viên tìm vị trí, tải CV lên và nộp hồ sơ ứng tuyển", BASE + C["actor"], 70),
        ("n5",  "sys", 660, "4. AI bóc tách CV: OCR/parse, trích xuất và chuẩn hoá thông tin", BASE + C["ai"], 70),
        ("n6",  "sys", 770, "5. Đối sánh với tiêu chí vị trí, chấm điểm, xếp hạng và sinh giải thích", BASE + C["ai"], 80),
        ("n7",  "cv",  890, "6. Xem bảng xếp hạng, xem giải thích, chọn ứng viên và gửi thư mời phỏng vấn", BASE + C["actor"], 80),
        ("n8",  "tbp", 1000, "7. Phỏng vấn và nhập phiếu đánh giá", BASE + C["actor"], 60),
        ("n9",  "tbp", 1090, "Quyết định tuyển?", DIAMOND + C["decide"], 80),
        ("n10", "sys", 1190, "Gửi thư mời nhận việc / thư cảm ơn; cập nhật trạng thái và báo cáo", BASE + C["process"], 70),
        ("n11", "sys", 1280, "Kết thúc", TERM + C["actor"], 45),
    ]
    for nid, lane, y, label, style, h in steps:
        c.append(node(nid, label, X[lane], y, W, h, style))

    flows = [
        ("e1", "n0", "n1", ""),
        ("e2", "n1", "n2", ""),
        ("e3", "n2", "n3", "Duyệt"),
        ("e4", "n3", "n4", ""),
        ("e5", "n4", "n5", "Sự kiện: hồ sơ mới"),
        ("e6", "n5", "n6", ""),
        ("e7", "n6", "n7", ""),
        ("e8", "n7", "n8", "Thư mời phỏng vấn"),
        ("e9", "n8", "n9", ""),
        ("e10", "n9", "n10", "Có / Không"),
        ("e11", "n10", "n11", ""),
    ]
    for eid, s, t, lab in flows:
        c.append(edge(eid, s, t, lab))

    # Luồng ngoại lệ
    c.append(edge("e12", "n2", "n1", "Từ chối – yêu cầu sửa",
                  EDGE + "dashed=1;strokeColor=#B85450;", points=[(920, 365)]))
    c.append(edge("e13", "n5", "n7", "CV không đọc được → gắn cờ “cần kiểm tra tay”",
                  EDGE + "dashed=1;strokeColor=#B85450;exitX=1;exitY=0.5;entryX=1;entryY=0.5;",
                  points=[(1620, 810), (1620, 930)]))
    c.append(edge("e14", "n9", "n7", "Ứng viên từ chối → mời người kế tiếp",
                  EDGE + "dashed=1;strokeColor=#B85450;exitX=0;exitY=0.5;entryX=0.5;entryY=1;",
                  points=[(300, 1130), (300, 1010)]))

    c.append(node("note1",
                  "Điểm do AI sinh ra chỉ mang tính tham khảo. "
                  "Quyết định loại hay chọn ứng viên luôn thuộc về con người "
                  "(chuyên viên tuyển dụng và trưởng bộ phận).",
                  1300, 660, 260, 120, BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=6;fontSize=11;"))
    c.append(edge("e15", "note1", "n6", "", EDGE_STRAIGHT + "dashed=1;endArrow=none;strokeColor=#999999;"))
    return page("1. Quy trình nghiệp vụ tổng thể", "pg-process", c)


# ============================================================
# Trang 2 – Sơ đồ Use Case tổng quát
# ============================================================
def p2_use_case():
    c = []
    c.append(node("bnd", "Hệ thống sàng lọc CV tích hợp AI", 300, 40, 1090, 1110,
                  BOX + "fillColor=none;strokeColor=#333333;verticalAlign=top;"
                  "align=center;spacingTop=6;fontSize=15;fontStyle=1;dashed=0;"))

    actors = [
        ("a_uv",  "Ứng viên",              120, 260),
        ("a_cv",  "Chuyên viên tuyển dụng", 110, 640),
        ("a_tbp", "Trưởng bộ phận",        1500, 220),
        ("a_qtv", "Quản trị viên hệ thống", 1490, 560),
        ("a_ai",  "Dịch vụ AI (tác nhân tự động)", 1480, 880),
    ]
    for aid, name, x, y in actors:
        c.append(node(aid, name, x, y, 40, 80, ACTOR + C["actor"]))

    COLS = {"A": 340, "B": 690, "C": 1040}
    UW, UH = 250, 62

    def row(k):
        return 100 + k * 95

    ucs = [
        # (id, cột, hàng, mã + tên, nhóm màu, actor chính)
        ("u1",  "A", 0, "UC-01 Đăng ký / Đăng nhập", "actor", "a_uv"),
        ("u2",  "A", 1, "UC-02 Tìm và xem tin tuyển dụng", "actor", "a_uv"),
        ("u3",  "A", 2, "UC-03 Tải CV lên hệ thống", "actor", "a_uv"),
        ("u4",  "A", 3, "UC-04 Kiểm tra và sửa thông tin AI trích xuất", "actor", "a_uv"),
        ("u5",  "A", 4, "UC-05 Nộp hồ sơ và theo dõi trạng thái", "actor", "a_uv"),
        ("u6",  "A", 5, "UC-06 Xác nhận / đổi lịch phỏng vấn", "actor", "a_uv"),
        ("u22", "A", 7, "UC-22 Trích xuất thông tin từ CV (AI)", "ai", "a_ai"),
        ("u23", "A", 8, "UC-23 Chấm điểm và xếp hạng ứng viên (AI)", "ai", "a_ai"),
        ("u24", "A", 9, "UC-24 Sinh giải thích kết quả chấm điểm (AI)", "ai", "a_ai"),
        ("u25", "A", 10, "UC-25 Gửi email / thông báo tự động", "ai", "a_ai"),

        ("u7",  "B", 0, "UC-07 Quản lý tin tuyển dụng", "process", "a_cv"),
        ("u8",  "B", 1, "UC-08 Khai báo tiêu chí sàng lọc và trọng số", "process", "a_cv"),
        ("u9",  "B", 2, "UC-09 Xem bảng xếp hạng ứng viên", "process", "a_cv"),
        ("u10", "B", 3, "UC-10 Xem chi tiết hồ sơ và giải thích điểm", "process", "a_cv"),
        ("u11", "B", 4, "UC-11 Chọn ứng viên vào vòng phỏng vấn", "process", "a_cv"),
        ("u12", "B", 5, "UC-12 Đặt lịch và gửi thư mời phỏng vấn", "process", "a_cv"),
        ("u13", "B", 6, "UC-13 Cập nhật trạng thái hồ sơ", "process", "a_cv"),
        ("u14", "B", 7, "UC-14 Xem báo cáo tuyển dụng", "process", "a_cv"),
        ("u26", "B", 8, "UC-26 Đánh dấu hồ sơ “cần kiểm tra tay”", "process", "a_cv"),
        # Kế hoạch cải tiến đợt 2, giai đoạn 1: kênh tuyển dụng ngoài (TopCV, VietnamWorks, LinkedIn, email).
        ("u27", "B", 9, "UC-27 Đăng tin lên kênh khác (link theo nguồn, mã QR)", "process", "a_cv"),
        ("u28", "B", 10, "UC-28 Nhập CV hàng loạt từ kênh ngoài", "process", "a_cv"),

        ("u15", "C", 0, "UC-15 Duyệt / từ chối tin tuyển dụng", "decide", "a_tbp"),
        ("u16", "C", 1, "UC-16 Nhập phiếu đánh giá phỏng vấn", "decide", "a_tbp"),
        ("u17", "C", 2, "UC-17 Ra quyết định tuyển dụng", "decide", "a_tbp"),
        ("u18", "C", 4, "UC-18 Quản lý tài khoản và phân quyền", "data", "a_qtv"),
        ("u19", "C", 5, "UC-19 Quản lý danh mục kỹ năng, ngành nghề", "data", "a_qtv"),
        ("u20", "C", 6, "UC-20 Cấu hình tham số và ngưỡng điểm", "data", "a_qtv"),
        ("u21", "C", 7, "UC-21 Xem nhật ký hoạt động, sao lưu dữ liệu", "data", "a_qtv"),
    ]
    for uid, col, k, label, kind, actor in ucs:
        c.append(node(uid, label, COLS[col], row(k), UW, UH, UC + C[kind]))

    # Ba use case dưới cùng của chuyên viên: đi theo hàng 6 (cột trái trống) rồi xuống khe giữa hai cột, để đường
    # nối không cắt ngang chữ của các use case AI ở cột trái.
    VONG = {uid: [(600, row(6) + 31), (600, row(k) + 31)] for uid, col, k, *_ in ucs
            if col == "B" and k >= 8}
    n = 0
    for uid, col, k, label, kind, actor in ucs:
        n += 1
        st = EDGE_STRAIGHT + "endArrow=none;strokeColor=#888888;"
        if uid in VONG:
            st += "entryX=0;entryY=0.5;"
        c.append(edge(f"ue{n}", actor, uid, "", st, points=VONG.get(uid)))

    # Quan hệ include / extend – đi trong các rãnh trống giữa hai cột use case
    inc = "&lt;&lt;include&gt;&gt;"
    ext = "&lt;&lt;extend&gt;&gt;"
    R, L = "exitX=1;exitY=0.5;", "entryX=1;entryY=0.5;"
    rel = [
        # (id, nguồn, đích, nhãn, style riêng, các điểm gấp khúc)
        ("r1", "u5", "u22", inc, "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None),
        ("r2", "u22", "u23", inc, "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None),
        ("r3", "u23", "u24", inc, "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None),
        ("r8", "u4", "u22", ext, R + L, [(615, row(3) + 31), (615, row(7) + 31)]),
        ("r7", "u26", "u22", ext, "exitX=0;exitY=0.5;" + L, [(645, row(8) + 31), (645, row(7) + 31)]),
        ("r4", "u9", "u23", inc, "exitX=0;exitY=0.5;" + L, [(675, row(2) + 31), (675, row(8) + 31)]),
        ("r5", "u12", "u25", inc, "exitX=0;exitY=0.5;" + L, [(660, row(5) + 31), (660, row(10) + 31)]),
        # Vòng xuống dưới hàng cuối rồi vào UC-25 từ đáy: hàng 10 của cột giữa có UC-28.
        ("r6", "u17", "u25", inc, R + "entryX=0.5;entryY=1;",
         [(1420, row(2) + 31), (1420, row(10) + 82), (465, row(10) + 82)]),
        # CV nhập hộ cũng đi qua bước trích xuất; ra ở 1/4 chiều cao để không chồng lên r5 ở hàng 10.
        ("r9", "u28", "u22", inc, "exitX=0;exitY=0.25;" + L, [(630, row(10) + 15), (630, row(7) + 31)]),
    ]
    st = EDGE + "dashed=1;endArrow=open;endFill=0;strokeColor=#9673A6;fontColor=#7A4E9E;"
    for rid, src, tgt, lab, extra, pts in rel:
        c.append(edge(rid, src, tgt, lab, st + extra, points=pts))

    c.append(node("legend",
                  "<b>Chú giải</b><br>Xanh dương: chức năng của ứng viên<br>"
                  "Xanh lá: chức năng của chuyên viên tuyển dụng<br>"
                  "Vàng: chức năng của trưởng bộ phận<br>"
                  "Cam: chức năng quản trị<br>"
                  "Tím: chức năng do AI thực hiện tự động<br>"
                  "Nét đứt tím: quan hệ &lt;&lt;include&gt;&gt; / &lt;&lt;extend&gt;&gt;",
                  300, 1190, 460, 130,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;fontSize=11;"))
    return page("2. Sơ đồ Use Case tổng quát", "pg-usecase", c)


# ============================================================
# Trang 3 – Kiến trúc hệ thống (kiến trúc phân tầng)
# ============================================================
def p3_kien_truc():
    c = []
    GRP = ("rounded=0;whiteSpace=wrap;html=1;verticalAlign=top;align=left;"
           "spacingLeft=10;spacingTop=6;fontSize=13;fontStyle=1;dashed=1;fillColor=none;")

    # --- Tầng người dùng ---
    c.append(node("g1", "Tầng người dùng", 40, 40, 1040, 130, GRP + "strokeColor=#6C8EBF;"))
    users = [("t1", "Cổng ứng viên<br>(web / mobile)", 70),
             ("t2", "Cổng nhà tuyển dụng<br>(chuyên viên, trưởng bộ phận)", 420),
             ("t3", "Trang quản trị<br>(quản trị viên)", 770)]
    for uid, lab, x in users:
        c.append(node(uid, lab, x, 85, 280, 65, BASE + C["actor"]))

    # --- Tầng trình bày ---
    c.append(node("g2", "Tầng trình bày", 40, 200, 1040, 110, GRP + "strokeColor=#82B366;"))
    c.append(node("spa", "Ứng dụng web SPA (React + TypeScript) – responsive, đa vai trò",
                  70, 240, 980, 55, BASE + C["process"]))

    # --- Tầng API ---
    c.append(node("g3", "Tầng giao tiếp", 40, 340, 1040, 110, GRP + "strokeColor=#82B366;"))
    c.append(node("gw", "API Gateway – REST/JSON, xác thực JWT, phân quyền theo vai trò (RBAC), giới hạn tần suất, ghi nhật ký",
                  70, 380, 980, 55, BASE + C["process"]))

    # --- Tầng nghiệp vụ ---
    c.append(node("g4", "Tầng nghiệp vụ (các dịch vụ ứng dụng)", 40, 480, 1040, 190, GRP + "strokeColor=#82B366;"))
    svcs = [("s1", "Quản lý người dùng<br>&amp; phân quyền", 70, 520),
            ("s2", "Quản lý tin<br>tuyển dụng", 320, 520),
            ("s3", "Quản lý hồ sơ<br>ứng tuyển", 570, 520),
            ("s4", "Điều phối sàng lọc", 820, 600),
            ("s5", "Quản lý phỏng vấn<br>&amp; quyết định", 70, 600),
            ("s6", "Thông báo &amp; email", 320, 600),
            ("s7", "Báo cáo &amp; thống kê", 570, 600),
            ("s8", "Cấu hình &amp; nhật ký", 820, 520)]
    for sid, lab, x, y in svcs:
        c.append(node(sid, lab, x, y, 230, 60, BASE + C["process"]))

    # --- Hàng đợi ---
    c.append(node("mq", "Hàng đợi xử lý bất đồng bộ (Redis Queue / RabbitMQ) – tách việc chấm điểm khỏi luồng nộp hồ sơ",
                  70, 700, 980, 50, BOX + C["data"]))

    # --- Tầng AI ---
    c.append(node("g5", "Tầng trí tuệ nhân tạo – Dịch vụ sàng lọc CV", 40, 780, 1040, 270, GRP + "strokeColor=#9673A6;"))
    ai = [("m1", "1. Bóc tách văn bản<br>PDF / DOCX / ảnh (OCR tại chỗ)", 70, 820),
          ("m2", "2. Trích xuất: chia khối theo tiêu đề<br>+ từ điển + biểu thức chính quy", 320, 820),
          ("m3", "3. Chuẩn hoá kỹ năng<br>theo từ điển dùng chung", 570, 820),
          ("m4", "4. Sinh vector ngữ nghĩa<br>(mô hình embedding tại chỗ)", 820, 820),
          ("m5", "5. Lọc tiêu chí bắt buộc (SQL)<br>+ dựng vector đặc trưng", 70, 910),
          ("m6", "6. Chấm điểm: mô hình xếp hạng<br>+ công thức đối chứng", 320, 910),
          ("m7", "7. Xếp hạng ứng viên<br>(tách theo nguồn chấm)", 570, 910),
          ("m8", "8. Sinh giải thích từ đóng góp<br>đặc trưng, theo mẫu câu", 820, 910),
          ("m9", "9. Khử thiên lệch: che tên, tuổi, giới tính, ảnh trước khi trích đặc trưng", 70, 1000),
          ("m10", "10. Đánh giá độ tin cậy, gắn cờ hồ sơ cần kiểm tra tay", 570, 1000)]
    for mid, lab, x, y in ai:
        w = 230 if y < 1000 else 480
        c.append(node(mid, lab, x, y, w, 70 if y < 1000 else 40, BASE + C["ai"]))

    # --- Tầng dữ liệu ---
    c.append(node("g6", "Tầng dữ liệu", 40, 1080, 1040, 130, GRP + "strokeColor=#D79B00;"))
    data = [("d1", "PostgreSQL<br>dữ liệu nghiệp vụ", 70),
            ("d2", "pgvector<br>vector ngữ nghĩa", 320),
            ("d3", "Object Storage<br>tệp CV gốc (MinIO/S3)", 570),
            ("d4", "Redis<br>cache &amp; hàng đợi", 820)]
    for did, lab, x in data:
        c.append(node(did, lab, x, 1125, 230, 65, BOX + C["data"]))

    # --- Dịch vụ ngoài: xếp thẳng hàng với tầng gọi tới nó ---
    c.append(node("g7", "Dịch vụ bên ngoài", 1120, 480, 300, 290, GRP + "strokeColor=#B85450;"))
    ext = [("x4", "Máy chủ email (SMTP)<br>thư mời, thư kết quả", 512, 54),
           ("x6", "Hộp thư tuyển dụng (IMAP)<br>CV ứng viên gửi về", 576, 54),
           ("x5", "Lịch làm việc<br>(Google/Outlook Calendar)", 640, 54),
           ("x7", "Đăng nhập một lần (OpenID)<br>Google / Microsoft Entra ID", 704, 54)]
    for xid, lab, y, h in ext:
        c.append(node(xid, lab, 1150, y, 240, h, BASE + C["extern"]))

    # Ba mô hình nạp sẵn trong tiến trình của dịch vụ AI — không gọi ra ngoài.
    c.append(node("g8", "Mô hình chạy tại chỗ", 1120, 780, 300, 270,
                  GRP + "strokeColor=#9673A6;"))
    loc = [("y1", "tesseract-5-vie<br><i>OCR cho CV dạng ảnh</i>", 820, 70),
           ("y2", "multilingual-e5-base<br><i>vector ngữ nghĩa, 768 chiều</i>", 910, 70),
           ("y3", "lightgbm-lambdarank-v1<br><i>chấm điểm và xếp hạng</i>", 1000, 70)]
    for yid, lab, y, h in loc:
        c.append(node(yid, lab, 1150, y, 240, h, BASE + C["ai"]))

    c.append(node("n3_note",
                  "<b>Không có dịch vụ AI nào nằm ngoài hệ thống.</b> Cả ba mô hình "
                  "nạp một lần khi dịch vụ khởi động rồi dùng lại cho mọi hồ sơ, nên "
                  "nội dung CV không rời khỏi máy chủ. Mô hình ngôn ngữ lớn chỉ dùng "
                  "một lần ở khâu dựng dữ liệu huấn luyện — xem mục 6.12 của báo cáo.",
                  1120, 1080, 300, 130,
                  BOX + C["note"] + "align=left;verticalAlign=top;"
                  "spacingLeft=10;spacingTop=8;fontSize=11;"))

    # Luồng chính giữa các tầng
    flow = [("k1", "t1", "spa", ""), ("k2", "t2", "spa", ""), ("k3", "t3", "spa", ""),
            ("k4", "spa", "gw", ""), ("k5", "gw", "s3", ""),
            ("k6", "s4", "mq", "đẩy công việc", "exitX=0.5;exitY=1;entryX=0.8;entryY=0;"),
            ("k7", "mq", "m1", "lấy công việc", "exitX=0.12;exitY=1;entryX=0.5;entryY=0;")]
    for kid, a, b, lab, *extra in flow:
        c.append(edge(kid, a, b, lab, EDGE + "strokeColor=#666666;" + (extra[0] if extra else "")))

    # Gọi ra dịch vụ ngoài và xuống tầng dữ liệu (nối ở mức tầng cho gọn)
    out = [("k8", "g4", "x4", "gửi email", "exitX=1;exitY=0.2;entryX=0;entryY=0.5;"),
           ("k10", "g4", "x6", "đọc thư", "exitX=1;exitY=0.45;entryX=0;entryY=0.5;"),
           ("k9", "g4", "x5", "đặt lịch", "exitX=1;exitY=0.7;entryX=0;entryY=0.5;"),
           ("k12", "g4", "x7", "xác thực nhân viên", "exitX=1;exitY=0.95;entryX=0;entryY=0.5;"),
           ("k11", "g5", "g8", "nạp mô hình khi khởi động",
            "exitX=1;exitY=0.5;entryX=0;entryY=0.5;dashed=1;strokeColor=#9673A6;"),
           ("k13", "g5", "g6", "đọc / ghi dữ liệu", "exitX=0.85;exitY=1;entryX=0.85;entryY=0;")]
    for kid, a, b, lab, extra in out:
        c.append(edge(kid, a, b, lab, EDGE + "strokeColor=#666666;" + extra))
    return page("3. Kiến trúc hệ thống", "pg-arch", c)


# ============================================================
# Trang 4 – Sơ đồ thực thể – liên kết (ERD)
# ============================================================
ENTITIES = [
    ("e_nguoidung", "NguoiDung", 40, 40, C["actor"], [
        "PK  nguoi_dung_id", "     ho_ten", "     email (duy nhất)",
        "     mat_khau_hash", "FK  phong_ban_id", "     trang_thai",
        "     nguon_tai_khoan", "     ngay_tao", "     ngay_xoa"]),
    ("e_ungvien", "UngVien", 40, 260, C["actor"], [
        "PK  ung_vien_id", "FK  nguoi_dung_id", "     ngay_sinh", "     dia_chi",
        "     tong_nam_kinh_nghiem", "     ngay_het_han_luu"]),
    ("e_thongbao", "ThongBao", 40, 470, C["plain"], [
        "PK  thong_bao_id", "FK  nguoi_dung_id", "     loai_thong_bao",
        "     tieu_de", "     noi_dung", "     da_doc", "     ngay_gui"]),
    ("e_nhatky", "NhatKyHoatDong", 40, 700, C["plain"], [
        "PK  nhat_ky_id", "FK  nguoi_dung_id", "     hanh_dong", "     doi_tuong",
        "     doi_tuong_id", "     du_lieu_cu", "     du_lieu_moi",
        "     thoi_diem", "     dia_chi_ip"]),

    ("e_cv", "HoSoCV", 360, 40, C["data"], [
        "PK  cv_id", "FK  ung_vien_id", "     ten_tep", "     khoa_luu_tru",
        "     dinh_dang", "     kich_thuoc_byte", "     ma_bam_tep",
        "     phien_ban", "     trang_thai_boc_tach", "     ngay_tai_len",
        "     ngay_xoa", "     ngay_xoa_tep"]),
    ("e_trichxuat", "ThongTinTrichXuat", 360, 330, C["ai"], [
        "PK  trich_xuat_id", "FK  cv_id", "FK  phien_ban_mo_hinh_id",
        "     ho_ten_tren_cv", "     email_lien_he", "     dien_thoai",
        "     do_tin_cay", "     can_kiem_tra_tay", "     la_ban_moi_nhat",
        "     ngay_trich_xuat", "     nguon_trich_xuat", "FK  sua_tu_id"]),
    ("e_hocvan", "HocVan", 360, 620, C["ai"], [
        "PK  hoc_van_id", "FK  trich_xuat_id", "FK  bac_id", "     truong",
        "     bang_cap", "     chuyen_nganh", "     nam_tot_nghiep",
        "     diem_trung_binh"]),
    ("e_kinhnghiem", "KinhNghiem", 360, 860, C["ai"], [
        "PK  kinh_nghiem_id", "FK  trich_xuat_id", "     cong_ty", "     chuc_danh",
        "     tu_thang", "     den_thang", "     so_thang", "     mo_ta_cong_viec"]),

    ("e_cvkynang", "CV_KyNang", 680, 40, C["ai"], [
        "PK  cv_ky_nang_id", "FK  trich_xuat_id", "FK  ky_nang_id",
        "     ten_tho", "     muc_do", "     so_nam_su_dung",
        "     do_khop_danh_muc", "     nguon_trich_xuat"]),
    ("e_kynang", "KyNang", 680, 250, C["data"], [
        "PK  ky_nang_id", "     ten_chuan", "FK  nhom_id",
        "     da_duyet", "     mo_ta"]),
    ("e_don", "DonUngTuyen", 680, 440, C["process"], [
        "PK  don_id", "FK  vi_tri_id", "FK  ung_vien_id", "FK  cv_id",
        "     trang_thai", "     ngay_nop", "     ghi_chu", "     nguon_ung_tuyen", "FK  nguoi_nhap_id"]),
    ("e_chamdiem", "KetQuaChamDiem", 680, 670, C["ai"], [
        "PK  cham_diem_id", "FK  don_id", "FK  trich_xuat_id",
        "     phien_ban_cham", "     dat_tieu_chi_bat_buoc", "     ly_do_khong_dat",
        "     diem_ky_nang", "     diem_kinh_nghiem", "     diem_hoc_van",
        "     diem_ngoai_ngu", "     diem_tong", "     trong_so_da_dung",
        "     thu_hang", "     giai_thich", "FK  phien_ban_mo_hinh_id",
        "     la_ban_moi_nhat", "     ngay_cham"]),

    ("e_vitri", "ViTriTuyenDung", 1000, 40, C["process"], [
        "PK  vi_tri_id", "     ma_vi_tri", "     tieu_de", "FK  phong_ban_id",
        "     mo_ta_cong_viec", "     so_luong_can_tuyen", "     muc_luong_tu",
        "     muc_luong_den", "FK  nguoi_tao_id", "FK  nguoi_duyet_id",
        "     trang_thai", "     han_nop_ho_so", "     ngay_dang"]),
    ("e_tieuchi", "TieuChiSangLoc", 1000, 400, C["process"], [
        "PK  tieu_chi_id", "FK  vi_tri_id", "     loai_tieu_chi", "FK  ky_nang_id",
        "FK  ngon_ngu_id", "FK  bac_id", "     muc_yeu_cau", "     bat_buoc",
        "     trong_so"]),
    ("e_lich", "LichPhongVan", 1000, 620, C["plain"], [
        "PK  lich_id", "FK  don_id", "     vong_phong_van", "     thoi_gian_bat_dau",
        "     thoi_luong_phut", "     hinh_thuc", "     dia_diem_hoac_link",
        "     trang_thai"]),
    ("e_nguoipv", "NguoiPhongVan", 1000, 800, C["plain"], [
        "PK,FK  lich_id", "PK,FK  nguoi_dung_id", "        vai_tro_phong_van"]),

    ("e_danhgia", "DanhGiaPhongVan", 1320, 40, C["decide"], [
        "PK  danh_gia_id", "FK  lich_id", "FK  nguoi_danh_gia_id",
        "     diem_chuyen_mon", "     diem_thai_do", "     nhan_xet", "     de_xuat"]),
    ("e_quyetdinh", "QuyetDinhTuyenDung", 1320, 260, C["decide"], [
        "PK  quyet_dinh_id", "FK  don_id", "FK  nguoi_quyet_dinh_id",
        "     ket_qua", "     ly_do", "     ngay_quyet_dinh"]),

    # --- Phân quyền: thay cho cột vai_tro đơn lẻ của NguoiDung ---
    ("e_phongban", "PhongBan", 40, 900, C["actor"], [
        "PK  phong_ban_id", "     ma_phong_ban", "     ten_phong_ban",
        "FK  phong_ban_cha_id", "     dang_hoat_dong"]),
    # --- Bổ sung ở mức vật lý ---
    ("e_tudongnghia", "TuDongNghia", 680, 1010, C["data"], [
        "PK  tu_dong_nghia_id", "FK  ky_nang_id",
        "     tu_dong_nghia", "     nguon"]),
    ("e_ngoaingu", "NgoaiNguCV", 360, 1080, C["ai"], [
        "PK  ngoai_ngu_cv_id", "FK  trich_xuat_id", "FK  ngon_ngu_id",
        "     ten_chung_chi", "     diem_chung_chi", "     muc_tu_khai"]),
    ("e_chitietdiem", "ChiTietDiemKyNang", 1000, 880, C["ai"], [
        "PK  chi_tiet_id", "FK  cham_diem_id", "FK  tieu_chi_id",
        "     cach_khop", "     muc_khop", "     diem_dong_gop"]),
    # --- Hàng đợi thư (kế hoạch cải tiến đợt 2, giai đoạn 2; migration 0011) ---
    ("e_thu", "ThuChoGui", 40, 1060, C["plain"], [
        "PK  thu_id", "FK  nguoi_dung_id", "     email_nhan", "     loai_thu", "     du_lieu",
        "     trang_thai", "     so_lan_thu", "     ngay_gui"]),
    # --- Nhập CV hàng loạt (kế hoạch cải tiến đợt 2, giai đoạn 1b; migration 0010) ---
    ("e_lonhap", "LoNhapCV", 1320, 980, C["process"], [
        "PK  lo_id", "FK  vi_tri_id", "     nguon_ung_tuyen", "FK  nguoi_nhap_id",
        "     so_tep", "     ghi_chu", "     ngay_tao"]),
    ("e_dongnhap", "DongLoNhap", 1320, 1180, C["process"], [
        "PK  dong_id", "FK  lo_id", "     thu_tu", "     ten_tep", "     ma_bam_tep", "     trang_thai",
        "     ho_ten_doc_duoc", "     email_doc_duoc", "     sdt_doc_duoc", "FK  ung_vien_id", "FK  cv_id",
        "FK  don_id", "FK  nguoi_xac_nhan_id", "     ngay_xoa_tep"]),
]

REL = [
    ("e_nguoidung", "e_ungvien", "1", "N", "là"),
    ("e_nguoidung", "e_thongbao", "1", "N", "nhận"),
    ("e_nguoidung", "e_nhatky", "1", "N", "sinh ra"),
    ("e_nguoidung", "e_vitri", "1", "N", "tạo / duyệt"),
    ("e_nguoidung", "e_nguoipv", "1", "N", "tham gia"),
    ("e_nguoidung", "e_danhgia", "1", "N", "chấm"),
    ("e_nguoidung", "e_quyetdinh", "1", "N", "ra"),
    ("e_ungvien", "e_cv", "1", "N", "tải lên"),
    ("e_ungvien", "e_don", "1", "N", "nộp"),
    ("e_cv", "e_trichxuat", "1", "N", "được bóc tách thành"),
    ("e_cv", "e_don", "1", "N", "dùng cho"),
    ("e_trichxuat", "e_hocvan", "1", "N", "gồm"),
    # 0014: người sửa tạo bản MỚI trỏ về bản AI đọc (sua_tu_id) — bản AI giữ nguyên làm nhãn người.
    ("e_trichxuat", "e_trichxuat", "1", "N", "được sửa thành"),
    ("e_trichxuat", "e_kinhnghiem", "1", "N", "gồm"),
    ("e_trichxuat", "e_cvkynang", "1", "N", "gồm"),
    ("e_kynang", "e_cvkynang", "1", "N", "được chuẩn hoá về"),
    ("e_kynang", "e_tieuchi", "1", "N", "được yêu cầu bởi"),
    ("e_vitri", "e_tieuchi", "1", "N", "có"),
    ("e_vitri", "e_don", "1", "N", "nhận"),
    ("e_don", "e_chamdiem", "1", "N", "được chấm"),
    ("e_don", "e_lich", "1", "N", "có lịch"),
    ("e_don", "e_quyetdinh", "1", "1", "kết thúc bằng"),
    ("e_lich", "e_nguoipv", "1", "N", "phân công"),
    ("e_lich", "e_danhgia", "1", "N", "sinh ra"),
    ("e_phongban", "e_nguoidung", "1", "N", "thuộc"),
    ("e_phongban", "e_vitri", "1", "N", "mở tuyển"),
    ("e_kynang", "e_tudongnghia", "1", "N", "có"),
    ("e_trichxuat", "e_ngoaingu", "1", "N", "gồm"),
    ("e_chamdiem", "e_chitietdiem", "1", "N", "chi tiết theo"),
    # 0..1: tiêu chí bị xoá sau khi chấm thì dòng chi tiết cũ vẫn giữ, tieu_chi_id thành NULL (0007).
    ("e_tieuchi", "e_chitietdiem", "0..1", "N", "được chấm ở"),
    ("e_vitri", "e_lonhap", "1", "N", "nhận lô nhập"),
    ("e_nguoidung", "e_thu", "1", "N", "nhận thư"),
    ("e_lonhap", "e_dongnhap", "1", "N", "gồm"),
    # 0..1: dòng chỉ trỏ tới đơn sau khi chuyên viên xác nhận (da_nhap / da_co_don).
    ("e_don", "e_dongnhap", "0..1", "N", "tạo từ"),
]


def p4_erd():
    c = []
    for eid, name, x, y, color, fields in ENTITIES:
        c.append(entity(eid, name, fields, x, y, w=280, color=color))
    st_1n = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;fontSize=10;jettySize=auto;"
             "startArrow=ERone;startFill=0;endArrow=ERmany;endFill=0;strokeColor=#555555;"
             "labelBackgroundColor=#FFFFFF;")
    st_11 = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;fontSize=10;jettySize=auto;"
             "startArrow=ERone;startFill=0;endArrow=ERone;endFill=0;strokeColor=#555555;"
             "labelBackgroundColor=#FFFFFF;")
    # Vài quan hệ đi đường vòng để không cắt ngang tên thực thể khác
    ROUTE = {
        ("e_ungvien", "e_don"): ("exitX=0.5;exitY=0;entryX=0;entryY=0.15;",
                                 [(180, 270), (660, 270)]),
        # Đi vòng lên trên để nhãn không đè lên tên trường của ViTriTuyenDung
        ("e_nguoidung", "e_vitri"): ("exitX=0.5;exitY=0;entryX=0.5;entryY=0;",
                                     [(180, 0), (1140, 0)]),
        ("e_chamdiem", "e_chitietdiem"): ("exitX=1;exitY=0.95;entryX=0;entryY=0.85;", None),
        # Thư: đi theo lề trái, không cắt ngang các thực thể của cột đầu.
        ("e_nguoidung", "e_thu"): ("exitX=0;exitY=0.8;entryX=0;entryY=0.25;", [(20, 181), (20, 1100)]),
        # Hai quan hệ của lô nhập đi theo khe 40 px giữa các cột, không cắt ngang thực thể nào.
        ("e_vitri", "e_lonhap"): ("exitX=1;exitY=0.5;entryX=0;entryY=0.3;", [(1300, 160), (1300, 1028)]),
        ("e_don", "e_dongnhap"): ("exitX=1;exitY=0.8;entryX=0;entryY=0.3;", [(980, 563), (980, 1240)]),
        # Quan hệ với chính nó: vòng ở góc dưới trái (khe giữa hai cột, trên HocVan) — chỗ không có đường nào khác.
        ("e_trichxuat", "e_trichxuat"): ("exitX=0.15;exitY=1;entryX=0;entryY=0.82;", [(402, 592), (344, 592), (344, 520)]),
    }
    for i, (src, tgt, ls, lt, lab) in enumerate(REL, 1):
        st = st_11 if lt == "1" else st_1n
        if ls == "0..1":
            st = st.replace("startArrow=ERone", "startArrow=ERzeroToOne")
        extra, pts = ROUTE.get((src, tgt), ("", None))
        c.append(edge(f"re{i}", src, tgt, f"{ls} – {lt}", st + extra, points=pts))
    c.append(node("erd_note",
                  "<b>Quy ước</b><br>PK: khoá chính &nbsp;|&nbsp; FK: khoá ngoại<br>"
                  "Ký hiệu chân chim: 1 – 1, 1 – N; 0..1 – N là khoá ngoại được để trống<br><br>"
                  "<b>Ràng buộc nghiệp vụ chính</b><br>"
                  "• Một ứng viên có thể có nhiều phiên bản CV cho cùng một vị trí; "
                  "chỉ phiên bản mới nhất được dùng để chấm điểm.<br>"
                  "• (vi_tri_id, ung_vien_id) là duy nhất trong DonUngTuyen ở trạng thái đang xử lý.<br>"
                  "• Tổng trọng số các tiêu chí của một vị trí phải bằng 100%.<br>"
                  "• KetQuaChamDiem lưu phien_ban_mo_hinh để tái lập lại kết quả khi cần đối chiếu.<br>"
                  "• Khi tiêu chí của vị trí thay đổi, toàn bộ đơn ứng tuyển của vị trí đó được chấm lại.<br>"
                  "• DongLoNhap chỉ thành hồ sơ + đơn khi chuyên viên xác nhận (hàm ho_so.nhap_cv_ho); "
                  "tài khoản nhập hộ chờ kích hoạt, chưa có mật khẩu.<br>"
                  "• Ứng viên / chuyên viên sửa thông tin trích xuất qua hàm ho_so.sua_trich_xuat: tạo bản mới "
                  "trỏ về bản AI (sua_tu_id), bản AI không bị ghi đè.<br><br>"
                  "<b>Phân quyền</b><br>"
                  "• Vai trò của người dùng KHÔNG còn là một cột trong NguoiDung. "
                  "Bốn thực thể VaiTro, Quyen, VaiTro_Quyen, NguoiDung_VaiTro được vẽ riêng "
                  "ở trang 8 để trang này còn đọc được.<br><br>"
                  "<b>Sinh lại được</b><br>"
                  "• HoSoCV – ThongTinTrichXuat và DonUngTuyen – KetQuaChamDiem đều là 1 – N: "
                  "trích xuất lại hoặc chấm lại vẫn giữ được kết quả của lần trước để đối chiếu.",
                  1320, 470, 280, 490,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=8;spacingTop=6;fontSize=10;"))
    return page("4. Sơ đồ thực thể – liên kết (ERD)", "pg-erd", c)


# ============================================================
# Trang 5 – Sơ đồ tuần tự: Nộp CV → sàng lọc → xếp hạng
# ============================================================
def p5_sequence():
    c = []
    LL_H, LL_Y, LL_W = 880, 60, 180
    lifelines = [
        ("l_uv",  "Ứng viên",            40,   C["actor"]),
        ("l_web", "Cổng web (SPA)",      280,  C["process"]),
        ("l_api", "API Sàng lọc",        520,  C["process"]),
        ("l_mq",  "Hàng đợi xử lý",      760,  C["data"]),
        ("l_ai",  "Dịch vụ AI<br>(mô hình chạy tại chỗ)", 1000, C["ai"]),
        ("l_db",  "CSDL &amp; Object Storage", 1240, C["data"]),
        ("l_mail", "Máy chủ email",      1480, C["extern"]),
    ]
    st = ("shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;"
          "container=1;collapsible=0;recursiveResize=0;outlineConnect=0;"
          "size=44;fontSize=12;fontStyle=1;")
    for lid, name, x, color in lifelines:
        c.append(node(lid, name, x, LL_Y, LL_W, LL_H, st + color))

    def yf(px):
        return round(px / LL_H, 4)

    msgs = [
        ("m1",  "l_uv",  "l_web",  90,  "1. Chọn vị trí, tải tệp CV và bấm Nộp hồ sơ", 0),
        ("m2",  "l_web", "l_api",  130, "2. POST /applications (vi_tri_id, tệp CV)", 0),
        ("m3",  "l_api", "l_db",   170, "3. Kiểm tra định dạng, dung lượng; lưu tệp CV và bản ghi DonUngTuyen", 0),
        ("m4",  "l_api", "l_mq",   215, "4. Đẩy công việc “sàng lọc hồ sơ” vào hàng đợi", 0),
        ("m5",  "l_api", "l_web",  255, "5. 202 Accepted – hồ sơ đang được xử lý", 1),
        ("m6",  "l_mq",  "l_ai",   295, "6. Lấy công việc ra xử lý", 0),
        ("m7",  "l_ai",  "l_db",   335, "7. Tải tệp CV gốc", 0),
        ("m10", "l_ai",  "l_db",   535, "11. Lưu ThongTinTrichXuat, HocVan, KinhNghiem, CV_KyNang", 0),
        ("m11", "l_ai",  "l_db",   572, "12. Đọc TieuChiSangLoc và trọng số của vị trí", 0),
        ("m12", "l_ai",  "l_db",   705, "15. Lưu KetQuaChamDiem — hai dòng: nguon_cham = cong_thuc và mo_hinh", 0),
        ("m13", "l_ai",  "l_mail", 742, "16. Yêu cầu gửi email xác nhận đã nhận hồ sơ", 0),
        ("m14", "l_mail", "l_uv",  779, "17. Email xác nhận", 1),
        ("m15", "l_ai",  "l_web",  818, "18. Đẩy thông báo: hồ sơ đã được chấm điểm", 1),
    ]
    for mid, s, t, ypx, lab, dash in msgs:
        f = yf(ypx)
        style = (f"html=1;fontSize=11;rounded=0;exitX=0.5;exitY={f};exitDx=0;exitDy=0;"
                 f"entryX=0.5;entryY={f};entryDx=0;entryDy=0;verticalAlign=bottom;"
                 f"endArrow={'open' if dash else 'block'};endFill={0 if dash else 1};"
                 f"{'dashed=1;' if dash else ''}")
        c.append(edge(mid, s, t, lab, style))

    # Hành động nội bộ của dịch vụ AI: vẽ ngay trên lifeline để không đè lifeline khác
    selfs = [
        ("s1", 372, 46, "8. Bóc tách văn bản:<br>PDF / DOCX, OCR tại chỗ nếu là ảnh"),
        ("s5", 435, 62, "9. Trích xuất: chia khối theo<br>tiêu đề + khớp từ điển +<br>biểu thức chính quy"),
        ("s2", 494, 46, "10. Chuẩn hoá tên kỹ năng<br>theo từ điển dùng chung"),
        ("s3", 625, 62, "13. Lọc tiêu chí bắt buộc;<br>dựng vector đặc trưng qua<br>view đã che danh tính"),
        ("s4", 668, 46, "14. Chấm điểm: mô hình xếp hạng<br>+ công thức đối chứng"),
    ]
    for sid, ypx, hh, lab in selfs:
        c.append(node(sid, lab, 1000, LL_Y + ypx - hh // 2, 180, hh,
                      BOX + C["ai"] + "fontSize=9;spacingLeft=2;spacingRight=2;"))

    c.append(node("alt1",
                  "<b>alt — không bóc tách được CV</b><br>"
                  "Nếu độ tin cậy &lt; ngưỡng cấu hình: đặt can_kiem_tra_tay = true, "
                  "không loại hồ sơ, đưa vào danh sách chờ chuyên viên tuyển dụng kiểm tra thủ công.",
                  600, LL_Y + LL_H + 30, 560, 60,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;fontSize=11;dashed=1;"))
    c.append(node("note5",
                  "Toàn bộ bước 6 – 18 chạy bất đồng bộ. Ứng viên nhận phản hồi ngay ở bước 5, "
                  "không phải chờ AI xử lý xong. Các bước 8 – 14 đều là hành động nội bộ của "
                  "dịch vụ AI: không có lifeline dịch vụ AI bên ngoài nào trong sơ đồ này.",
                  40, LL_Y + LL_H + 30, 520, 60,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;fontSize=11;"))
    return page("5. Sơ đồ tuần tự: Nộp CV và sàng lọc", "pg-seq", c)


# ============================================================
# Trang 6 – Sơ đồ hoạt động: Nộp CV và xác nhận thông tin trích xuất
# ============================================================
def p6_activity():
    c = []
    A = BASE + C["process"]
    D = DIAMOND + C["decide"]
    c.append(node("a0", "", 380, 40, 40, 40, "ellipse;html=1;fillColor=#000000;strokeColor=#000000;"))
    acts = [
        ("a1", "Tìm và xem chi tiết vị trí tuyển dụng", 260, 120, 280, 50, A),
        ("d1", "Đã đăng nhập?", 300, 210, 200, 90, D),
        ("a2", "Đăng ký / đăng nhập tài khoản", 600, 225, 240, 60, A),
        ("a3", "Tải tệp CV lên (PDF, DOCX, ≤ 5 MB)", 260, 330, 280, 50, A),
        ("d2", "Tệp hợp lệ?", 300, 415, 200, 90, D),
        ("a4", "Báo lỗi định dạng / dung lượng và yêu cầu nộp lại", 600, 425, 240, 70, A + C["extern"]),
        ("a5", "AI bóc tách CV và trích xuất thông tin có cấu trúc", 260, 535, 280, 60, BASE + C["ai"]),
        ("d3", "Độ tin cậy đạt ngưỡng?", 300, 630, 200, 100, D),
        ("a6", "Gắn cờ “cần kiểm tra tay”, chuyển chuyên viên tuyển dụng bổ sung", 600, 640, 240, 80, A + C["decide"]),
        ("a7", "Hiển thị thông tin trích xuất cho ứng viên đối chiếu", 260, 765, 280, 60, A),
        ("d4", "Thông tin đúng?", 300, 860, 200, 90, D),
        ("a8", "Ứng viên sửa lại thông tin, hệ thống ghi nhận thay đổi", 600, 865, 240, 80, A),
        ("a9", "Bấm “Nộp hồ sơ ứng tuyển”", 260, 990, 280, 50, A),
        ("d5", "Đã nộp cho vị trí này trước đó?", 300, 1075, 200, 110, D),
        ("a10", "Lưu CV thành phiên bản mới, chấm điểm lại", 600, 1090, 240, 70, A),
        ("a11", "Tạo đơn ứng tuyển mới, đẩy vào hàng đợi sàng lọc", 260, 1220, 280, 70, A),
        ("a12", "Gửi email xác nhận cho ứng viên và cập nhật trạng thái hồ sơ", 260, 1325, 280, 60, A),
    ]
    for aid, lab, x, y, w, h, st in acts:
        c.append(node(aid, lab, x, y, w, h, st))
    c.append(node("a13", "", 380, 1425, 40, 40,
                  "ellipse;html=1;fillColor=#000000;strokeColor=#000000;shape=endState;"))

    flows = [
        ("f1", "a0", "a1", ""), ("f2", "a1", "d1", ""),
        ("f3", "d1", "a3", "Rồi"), ("f4", "d1", "a2", "Chưa"), ("f5", "a2", "a3", ""),
        ("f6", "a3", "d2", ""), ("f7", "d2", "a5", "Hợp lệ"), ("f8", "d2", "a4", "Không hợp lệ"),
        ("f10", "a5", "d3", ""),
        ("f11", "d3", "a7", "Đạt"), ("f12", "d3", "a6", "Không đạt"),
        ("f14", "a7", "d4", ""), ("f15", "d4", "a9", "Đúng"), ("f16", "d4", "a8", "Sai"),
        ("f18", "a9", "d5", ""),
        ("f19", "d5", "a11", "Chưa"), ("f20", "d5", "a10", "Rồi"),
        ("f22", "a11", "a12", ""), ("f23", "a12", "a13", ""),
    ]
    for fid, src, tgt, lab in flows:
        c.append(edge(fid, src, tgt, lab))

    # Đường quay lui: đi vòng qua rãnh bên trái để không chồng lên luồng chính
    back = [
        ("f9",  "a4", "a3", "exitX=0.5;exitY=0;entryX=0;entryY=0.5;", [(720, 400), (170, 400)]),
        ("f13", "a6", "a7", "exitX=0.5;exitY=1;entryX=0;entryY=0.5;", [(720, 745), (170, 745)]),
        ("f17", "a8", "a7", "exitX=0.5;exitY=0;entryX=0;entryY=0.5;", [(720, 845), (170, 845)]),
        ("f21", "a10", "a12", "exitX=0.5;exitY=1;entryX=1;entryY=0.5;", [(720, 1355)]),
    ]
    for fid, src, tgt, extra, pts in back:
        c.append(edge(fid, src, tgt, "", EDGE + extra + "strokeColor=#777777;", points=pts))
    return page("6. Sơ đồ hoạt động: Nộp CV", "pg-activity", c)


# ============================================================
# Trang 7 – Phác thảo giao diện: Bảng xếp hạng ứng viên
# ============================================================
def p7_wireframe():
    c = []
    WF = "rounded=0;whiteSpace=wrap;html=1;fontSize=11;fillColor=#FFFFFF;strokeColor=#B3B3B3;"
    HDR = "rounded=0;whiteSpace=wrap;html=1;fontSize=11;fillColor=#F0F0F0;strokeColor=#B3B3B3;fontStyle=1;"
    BTN = "rounded=1;whiteSpace=wrap;html=1;fontSize=11;fillColor=#DAE8FC;strokeColor=#6C8EBF;arcSize=30;"
    LBL = "text;html=1;fontSize=11;align=left;verticalAlign=middle;"

    c.append(node("frame", "", 40, 40, 1480, 900,
                  "rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#333333;strokeWidth=2;"))
    c.append(node("topbar", "", 40, 40, 1480, 56, HDR + "fillColor=#37474F;strokeColor=#37474F;"))
    c.append(node("logo", "CV Screening AI", 60, 55, 200, 26,
                  "text;html=1;fontSize=14;fontStyle=1;fontColor=#FFFFFF;align=left;verticalAlign=middle;"))
    c.append(node("nav", "Tin tuyển dụng &nbsp;&nbsp;|&nbsp;&nbsp; Ứng viên &nbsp;&nbsp;|&nbsp;&nbsp; Lịch phỏng vấn &nbsp;&nbsp;|&nbsp;&nbsp; Báo cáo",
                  300, 55, 620, 26,
                  "text;html=1;fontSize=12;fontColor=#FFFFFF;align=left;verticalAlign=middle;"))
    c.append(node("user", "Nguyễn Văn A – Chuyên viên TD ▾", 1230, 55, 270, 26,
                  "text;html=1;fontSize=12;fontColor=#FFFFFF;align=right;verticalAlign=middle;"))

    c.append(node("crumb", "Tin tuyển dụng &gt; Lập trình viên Java (JD-2026-014) &gt; Danh sách ứng viên đã xếp hạng",
                  60, 106, 900, 24, LBL + "fontColor=#666666;"))
    c.append(node("h1", "Bảng xếp hạng ứng viên – Lập trình viên Java", 60, 134, 700, 30,
                  "text;html=1;fontSize=17;fontStyle=1;align=left;verticalAlign=middle;"))
    c.append(node("meta", "128 hồ sơ • 96 đã chấm điểm • 24 đang xử lý • 8 cần kiểm tra tay",
                  60, 166, 700, 22, LBL + "fontColor=#666666;"))
    c.append(node("btn_conf", "⚙ Tiêu chí &amp; trọng số", 1010, 140, 170, 34, BTN))
    c.append(node("btn_export", "⭳ Xuất Excel", 1190, 140, 130, 34, BTN))
    c.append(node("btn_rescore", "↻ Chấm điểm lại", 1330, 140, 150, 34, BTN))

    # Thanh bộ lọc
    c.append(node("filterbar", "", 60, 200, 1440, 56, WF + "fillColor=#FAFAFA;"))
    filters = [("f_score", "Điểm tổng ≥ 70 ▾", 76, 180), ("f_skill", "Kỹ năng: Java, Spring ▾", 268, 200),
               ("f_exp", "Kinh nghiệm ≥ 3 năm ▾", 480, 190), ("f_status", "Trạng thái: Tất cả ▾", 682, 180),
               ("f_flag", "☐ Chỉ hồ sơ cần kiểm tra tay", 874, 210)]
    for fid, lab, x, w in filters:
        c.append(node(fid, lab, x, 212, w, 32, WF))
    c.append(node("f_search", "🔍 Tìm theo tên, email, trường…", 1100, 212, 250, 32, WF))
    c.append(node("f_apply", "Lọc", 1364, 212, 120, 32, BTN))

    # Bảng xếp hạng
    cols = [("Hạng", 60, 60), ("Ứng viên", 120, 200), ("Điểm (công thức)", 320, 170),
            ("Gợi ý của<br>mô hình", 490, 90),
            ("Kỹ năng khớp / còn thiếu", 580, 320), ("Kinh nghiệm", 900, 110),
            ("Trạng thái", 1010, 130), ("Thao tác", 1140, 130)]
    for name, x, w in cols:
        c.append(node(f"th_{x}", name, x, 270, w, 36, HDR))
    c.append(node("th_sel", "☐", 1270, 270, 40, 36, HDR))
    c.append(node("panel_hdr", "Giải thích điểm số", 1310, 270, 190, 36, HDR))

    rows = [
        ("1", "Trần Thị B<br><span style='color:#777'>b.tran@email.com</span>", "92",
         "Java, Spring Boot, SQL, Docker<br><span style='color:#B85450'>Thiếu: Kubernetes</span>",
         "5 năm", "Đề xuất phỏng vấn", "#D5E8D4", "2"),
        ("2", "Lê Văn C<br><span style='color:#777'>c.le@email.com</span>", "88",
         "Java, Spring Boot, SQL<br><span style='color:#B85450'>Thiếu: Docker, K8s</span>",
         "4 năm", "Mới", "#D5E8D4", "1"),
        ("3", "Phạm Thị D<br><span style='color:#777'>d.pham@email.com</span>", "81",
         "Java, SQL, Docker<br><span style='color:#B85450'>Thiếu: Spring Boot</span>",
         "3 năm", "Mới", "#FFF2CC", "3"),
        ("4", "Hoàng Văn E<br><span style='color:#777'>e.hoang@email.com</span>", "76",
         "Java, Spring<br><span style='color:#B85450'>Thiếu: SQL nâng cao</span>",
         "3 năm", "⚑ Cần kiểm tra tay", "#FFF2CC", "7"),
        ("5", "Đỗ Thị F<br><span style='color:#777'>f.do@email.com</span>", "71",
         "Java, SQL<br><span style='color:#B85450'>Thiếu: Spring Boot, Docker</span>",
         "2 năm", "Đã loại", "#F5F5F5", "4"),
    ]
    y = 306
    for i, (rank, ten, diem, kn, exp, tt, fill, mh) in enumerate(rows, 1):
        h = 74
        cell = f"rounded=0;whiteSpace=wrap;html=1;fontSize=11;fillColor=#FFFFFF;strokeColor=#DDDDDD;align=left;spacingLeft=6;verticalAlign=middle;"
        c.append(node(f"r{i}c1", rank, 60, y, 60, h, cell + "align=center;fontStyle=1;fontSize=14;"))
        c.append(node(f"r{i}c2", ten, 120, y, 200, h, cell))
        c.append(node(f"r{i}c3", f"<b>{diem}</b> / 100<br><span style='font-size:9px;color:#777'>KN 40 • KNo 30 • HV 20 • NN 10</span>",
                      320, y, 170, h, cell + f"fillColor={fill};"))
        c.append(node(f"r{i}c3b", f"hạng {mh}", 490, y, 90, h,
                      cell + "align=center;fontColor=#999999;fontStyle=2;"))
        c.append(node(f"r{i}c4", kn, 580, y, 320, h, cell))
        c.append(node(f"r{i}c5", exp, 900, y, 110, h, cell))
        c.append(node(f"r{i}c6", tt, 1010, y, 130, h, cell))
        c.append(node(f"r{i}c7", "Xem hồ sơ<br>Mời phỏng vấn", 1140, y, 130, h, cell + "fontColor=#1565C0;"))
        c.append(node(f"r{i}c8", "☐", 1270, y, 40, h, cell + "align=center;"))
        y += h

    # Bảng giải thích bên phải
    c.append(node("panel", "", 1310, 306, 190, 370, WF + "fillColor=#FAFAFA;"))
    c.append(node("panel_txt",
                  "<b>Trần Thị B – 92/100</b><br><br>"
                  "<b>Kỹ năng (40%)</b> 38/40<br>Khớp 4/5 kỹ năng bắt buộc<br><br>"
                  "<b>Kinh nghiệm (30%)</b> 28/30<br>5 năm ≥ yêu cầu 3 năm<br><br>"
                  "<b>Học vấn (20%)</b> 18/20<br>Kỹ sư CNTT, đúng chuyên ngành<br><br>"
                  "<b>Ngoại ngữ (10%)</b> 8/10<br>TOEIC 750<br><br>"
                  "<span style='color:#B85450'>Còn thiếu: Kubernetes</span><br><br>"
                  "<span style='color:#777;font-size:10px'>Nguồn: CV trang 1–2. "
                  "Điểm do AI đề xuất, chỉ dùng để tham khảo.</span>",
                  1320, 316, 172, 350,
                  "text;html=1;fontSize=10;align=left;verticalAlign=top;"
                  "whiteSpace=wrap;overflow=hidden;"))
    c.append(node("panel_btn", "Xem CV gốc", 1320, 686, 172, 30, BTN))
    c.append(node("panel_btn2", "Báo sai kết quả", 1320, 722, 172, 30, BTN + C["extern"]))

    # Thao tác hàng loạt + phân trang
    c.append(node("bulk", "Đã chọn 0 hồ sơ:", 60, 690, 130, 30, LBL))
    c.append(node("b1", "Mời phỏng vấn", 195, 686, 140, 34, BTN))
    c.append(node("b2", "Chuyển trưởng bộ phận", 345, 686, 180, 34, BTN))
    c.append(node("b3", "Loại hồ sơ", 535, 686, 120, 34, BTN + C["extern"]))
    c.append(node("page_nav", "‹ Trước &nbsp; 1 &nbsp; 2 &nbsp; 3 &nbsp; … &nbsp; 10 &nbsp; Sau ›",
                  900, 690, 380, 30,
                  "text;html=1;fontSize=11;align=right;verticalAlign=middle;whiteSpace=wrap;"))

    c.append(node("disclaimer",
                  "⚠ Điểm số và thứ hạng do hệ thống AI đề xuất, chỉ mang tính tham khảo. "
                  "Quyết định chọn hoặc loại ứng viên thuộc về chuyên viên tuyển dụng. "
                  "Hệ thống che thông tin tên, tuổi, giới tính và ảnh trong bước chấm điểm để hạn chế thiên lệch.",
                  60, 760, 1440, 50, BOX + C["note"] + "align=left;verticalAlign=middle;spacingLeft=10;fontSize=11;"))

    c.append(node("wf_note",
                  "<b>Ghi chú thiết kế</b><br>"
                  "• Cột “Điểm tổng” tô màu theo ngưỡng: ≥ 80 xanh, 60 – 79 vàng, &lt; 60 xám.<br>"
                  "• Cột “Kỹ năng khớp / còn thiếu” là phần giải thích rút gọn; bảng bên phải hiển thị chi tiết theo từng tiêu chí.<br>"
                  "• Thứ hạng theo <b>công thức</b> là cột chính (chuyên viên điều khiển bằng trọng số); cột “Gợi ý của mô hình” chữ nhạt, chỉ để đối chiếu.<br>"
                  "• Nút “Báo sai kết quả” thu thập phản hồi của người dùng để cải thiện mô hình.<br>"
                  "• Hồ sơ gắn cờ ⚑ luôn hiển thị, không bị lọc bỏ tự động, để tránh loại nhầm do đọc CV lỗi.",
                  60, 822, 1440, 112,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=6;fontSize=11;"))
    return page("7. Phác thảo giao diện: Bảng xếp hạng ứng viên", "pg-wireframe", c)


# ============================================================
# Trang 8 – Sơ đồ phân quyền: RBAC ứng dụng + role database
# ============================================================
RBAC_ENTITIES = [
    ("r_phongban", "PhongBan", 40, 40, C["actor"], [
        "PK  phong_ban_id", "     ma_phong_ban", "     ten_phong_ban",
        "FK  phong_ban_cha_id"]),
    ("r_nguoidung", "NguoiDung", 40, 230, C["actor"], [
        "PK  nguoi_dung_id", "     ho_ten", "     email (duy nhất)",
        "     mat_khau_hash", "FK  phong_ban_id", "     trang_thai"]),
    ("r_phien", "PhienDangNhap", 40, 480, C["plain"], [
        "PK  phien_id", "FK  nguoi_dung_id", "     token_hash (chỉ mã băm)",
        "     dia_chi_ip", "     het_han_luc", "     thu_hoi_luc"]),
    ("r_ndvaitro", "NguoiDung_VaiTro", 450, 230, C["process"], [
        "PK,FK  nguoi_dung_id", "PK,FK  vai_tro_id",
        "FK     pham_vi_phong_ban_id", "        hieu_luc_tu",
        "        hieu_luc_den", "FK     nguoi_gan_id"]),
    ("r_vaitro", "VaiTro", 850, 60, C["actor"], [
        "PK  vai_tro_id", "     ma_vai_tro", "     ten_vai_tro",
        "     role_database", "     la_vai_tro_he_thong"]),
    ("r_vaitroquyen", "VaiTro_Quyen", 850, 290, C["process"], [
        "PK,FK  vai_tro_id", "PK,FK  quyen_id", "        ngay_gan"]),
    ("r_quyen", "Quyen", 850, 440, C["actor"], [
        "PK  quyen_id", "     ma_quyen  (vi_tri.duyet)", "     doi_tuong",
        "     hanh_dong", "     mo_ta"]),
    # Mã dùng một lần trong đường dẫn gửi qua email (0011): như PhienDangNhap, chỉ lưu mã băm.
    ("r_ma", "MaXacThuc", 450, 480, C["plain"], [
        "PK  ma_id", "FK  nguoi_dung_id", "     muc_dich", "     ma_bam (chỉ mã băm)",
        "     het_han", "     da_dung_luc"]),
]

RBAC_REL = [
    ("r_phongban", "r_nguoidung", "thuộc"),
    ("r_phongban", "r_ndvaitro", "giới hạn phạm vi"),
    ("r_nguoidung", "r_phien", "mở"),
    # Ra từ đáy NguoiDung, vòng dưới NguoiDung_VaiTro rồi vào MaXacThuc từ trên — không cắt ngang thực thể nào.
    ("r_nguoidung", "r_ma", "nhận qua email", "exitX=0.85;exitY=1;entryX=0.5;entryY=0;", [(295, 420), (600, 420)]),
    ("r_nguoidung", "r_ndvaitro", "được gán"),
    ("r_vaitro", "r_ndvaitro", "gán cho"),
    ("r_vaitro", "r_vaitroquyen", "có"),
    ("r_quyen", "r_vaitroquyen", "thuộc về"),
]

ROLES_DB = [
    ("dis_ung_vien", "Ứng viên"),
    ("dis_tuyen_dung", "Chuyên viên<br>tuyển dụng"),
    ("dis_truong_bo_phan", "Trưởng<br>bộ phận"),
    ("dis_quan_tri", "Quản trị<br>viên"),
    ("dis_dich_vu_ai", "Dịch vụ AI"),
    ("dis_khach", "Khách<br>(chưa đăng nhập)"),
    ("dis_gui_thu", "Tiến trình<br>gửi thư"),
]


def p8_phan_quyen():
    c = []
    c.append(node("r_tieu_de_1", "TẦNG ỨNG DỤNG — ai được thấy menu, nút bấm nào",
                  40, 0, 1050, 30,
                  "text;html=1;fontSize=14;fontStyle=1;align=left;verticalAlign=middle;"))
    for eid, name, x, y, color, fields in RBAC_ENTITIES:
        c.append(entity(eid, name, fields, x, y, w=300, color=color))
    st = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;fontSize=10;jettySize=auto;"
          "startArrow=ERone;startFill=0;endArrow=ERmany;endFill=0;strokeColor=#555555;"
          "labelBackgroundColor=#FFFFFF;")
    for i, (a, b, lab, *rieng) in enumerate(RBAC_REL, 1):
        c.append(edge(f"rr{i}", a, b, f"1 – N  {lab}", st + (rieng[0] if rieng else ""),
                      points=rieng[1] if len(rieng) > 1 else None))

    # ---- cột phải: tầng database ----
    X = 1180
    W = 700
    c.append(node("r_tieu_de_2", "TẦNG DATABASE — hàng rào cuối cùng, ứng dụng lỗi cũng không vượt qua",
                  X, 0, W, 30,
                  "text;html=1;fontSize=14;fontStyle=1;align=left;verticalAlign=middle;"))
    c.append(node("r_app", "<b>dis_app</b> — pool kết nối của backend<br>"
                           "<i>tự nó chỉ gọi được các hàm xác thực (đăng nhập, đăng ký, phiên, đường dẫn trong thư, "
                           "ứng tuyển nhanh) — mọi việc khác phải SET ROLE</i>",
                  X, 45, W, 60, BASE + C["plain"] + "fontSize=12;"))
    c.append(node("r_setrole",
                  "Mỗi request mở một transaction rồi đặt:<br>"
                  "<b>SET LOCAL ROLE</b> &lt;role theo vai trò của người đăng nhập&gt;<br>"
                  "<b>SET LOCAL app.nguoi_dung_id</b> = '&lt;uuid&gt;'<br>"
                  "<i>Hết transaction là tự hết hiệu lực, không rò sang request sau.</i>",
                  X, 135, W, 90, BOX + C["decide"] + "align=left;spacingLeft=10;fontSize=11;"))
    w_role = (W - (len(ROLES_DB) - 1) * 10) // len(ROLES_DB)
    for i, (ma, ten) in enumerate(ROLES_DB):
        col = C["ai"] if ma == "dis_dich_vu_ai" else C["actor"]
        c.append(node(f"r_role{i}", f"<b>{ma}</b><br>{ten}",
                      X + i * (w_role + 10), 255, w_role, 70,
                      BASE + col + "fontSize=10;"))
    c.append(node("r_grant",
                  "<b>GRANT</b> — được đụng vào BẢNG nào, CỘT nào<br>"
                  "ví dụ: dis_dich_vu_ai chỉ đọc được vài cột kỹ thuật của ThongTinTrichXuat, "
                  "không đọc được họ tên / email / điện thoại",
                  X, 360, W, 70, BOX + C["process"] + "align=left;spacingLeft=10;fontSize=11;"))
    c.append(node("r_rls",
                  "<b>ROW LEVEL SECURITY</b> — trong bảng đó, thấy được những DÒNG nào<br>"
                  "ví dụ: ứng viên chỉ thấy đơn của chính mình; chuyên viên tuyển dụng "
                  "chỉ thấy vị trí thuộc phạm vi phòng ban được gán",
                  X, 450, W, 70, BOX + C["decide"] + "align=left;spacingLeft=10;fontSize=11;"))
    c.append(node("r_data", "<b>Dữ liệu thật</b> — 42 bảng trong 5 schema: "
                            "core, danh_muc, ho_so, tuyen_dung, audit",
                  X, 540, W, 50, BOX + C["data"] + "align=left;spacingLeft=10;fontSize=11;"))

    ar = "edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=blockThin;endFill=1;strokeColor=#666666;fontSize=10;"
    c.append(edge("r_e1", "r_app", "r_setrole", "", ar))
    for i in range(len(ROLES_DB)):
        c.append(edge(f"r_e2_{i}", "r_setrole", f"r_role{i}", "", ar))
        c.append(edge(f"r_e3_{i}", f"r_role{i}", "r_grant", "", ar))
    c.append(edge("r_e4", "r_grant", "r_rls", "", ar))
    c.append(edge("r_e5", "r_rls", "r_data", "", ar))

    # Nối hai tầng: cột role_database của VaiTro trỏ sang role của PostgreSQL
    c.append(edge("r_e6", "r_vaitro", "r_role0",
                  "VaiTro.role_database nối hai tầng",
                  "edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;fontSize=11;dashed=1;"
                  "endArrow=blockThin;endFill=1;strokeColor=#9673a6;labelBackgroundColor=#FFFFFF;"))

    c.append(node("r_note",
                  "<b>Bốn điểm siết chặt nhất</b><br><br>"
                  "1. <b>Dịch vụ AI không biết ứng viên là ai.</b> Role dis_dich_vu_ai không có quyền "
                  "SELECT trên NguoiDung; muốn chấm điểm thì đọc qua view ho_so.v_ho_so_khuyet_danh — "
                  "view đã bỏ tên, tuổi, giới tính, ảnh, tên công ty cũ.<br><br>"
                  "2. <b>Không ai sửa được điểm do AI chấm.</b> Ngoài dis_dich_vu_ai, không role nào có "
                  "UPDATE trên KetQuaChamDiem. Muốn đổi kết quả thì phải đổi tiêu chí rồi chấm lại, "
                  "và việc đổi tiêu chí có ghi nhật ký.<br><br>"
                  "3. <b>Nhật ký chỉ ghi thêm.</b> Không role nào có UPDATE/DELETE trên "
                  "NhatKyHoatDong, kể cả quản trị viên. Bản ghi vào bảng qua trigger chạy "
                  "SECURITY DEFINER nên ứng dụng không bỏ qua được một dòng nào.<br><br>"
                  "4. <b>Phạm vi phòng ban.</b> Chuyên viên tuyển dụng phòng CNTT không thấy hồ sơ "
                  "phòng Kinh doanh — không phải do giao diện lọc, mà do RLS lọc ngay trong CSDL.",
                  40, 700, 1840, 230,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=8;fontSize=11;"))
    return page("8. Sơ đồ phân quyền: vai trò và Row Level Security", "pg-rbac", c)


# ============================================================
# Trang 9 – Luồng chạy một lần nộp hồ sơ, đi qua đủ các tầng
# ============================================================
def p9_luong_chay():
    c = []
    lanes = [
        ("l9_1", "Người dùng (trình duyệt)",            40, 300, C["actor"]),
        ("l9_2", "Backend — API và dịch vụ nghiệp vụ", 340, 340, C["process"]),
        ("l9_3", "Hàng đợi và Dịch vụ AI (chạy nền)",  680, 340, C["ai"]),
        ("l9_4", "PostgreSQL — role, GRANT, RLS",     1020, 460, C["data"]),
    ]
    for lid, name, x, w, col in lanes:
        c.append(node(lid, name, x, 40, w, 1280, LANE_V + col))

    X = {"ui": 65, "be": 365, "ai": 705, "db": 1045}
    W = {"ui": 250, "be": 290, "ai": 290, "db": 410}

    steps = [
        # id, lane, y, h, nhãn, kiểu
        ("s1", "ui", 130, 60,
         "<b>①</b> Ứng viên chọn tệp CV và bấm <b>Nộp hồ sơ</b>", BASE + C["actor"]),
        ("s2", "be", 210, 70,
         "<b>②</b> Kiểm tra định dạng và dung lượng<br>"
         "<i>pdf / docx / ảnh, tối đa 5 MB</i>", BASE + C["process"]),
        ("s3", "be", 300, 90,
         "<b>③</b> Mở transaction và đặt danh tính:<br>"
         "<b>SET LOCAL ROLE</b> dis_ung_vien<br>"
         "<b>SET LOCAL</b> app.nguoi_dung_id = '…'", BOX + C["decide"]),
        ("s4", "db", 300, 90,
         "<b>dis_ung_vien</b><br>"
         "INSERT ho_so.ho_so_cv<br>INSERT tuyen_dung.don_ung_tuyen<br>"
         "<i>RLS: chỉ ghi được dòng mang ung_vien_id của chính mình</i>",
         BOX + C["data"]),
        ("s5", "be", 410, 70,
         "<b>④</b> Đẩy việc vào hàng đợi rồi trả lời ngay<br>"
         "<i>không chờ mô hình chạy xong</i>", BASE + C["process"]),
        ("s6", "ui", 410, 70,
         "Ứng viên nhận ngay <b>“Đã nhận hồ sơ”</b><br>"
         "<i>và email xác nhận</i>", BASE + C["actor"]),
        ("s7", "ai", 500, 70,
         "<b>⑤</b> Worker AI nhận việc<br><b>SET ROLE</b> dis_dich_vu_ai",
         BOX + C["decide"]),
        ("s8", "db", 500, 70,
         "<b>dis_dich_vu_ai</b><br>SELECT ho_so.v_hang_doi_boc_tach<br>"
         "<i>quá 3 lần thử thì rơi khỏi hàng đợi</i>", BOX + C["data"]),
        ("s9", "ai", 590, 90,
         "<b>⑥</b> Bóc tách văn bản (PDF / DOCX / OCR tại chỗ)<br>"
         "rồi trích xuất bằng chia khối theo tiêu đề,<br>"
         "từ điển kỹ năng và biểu thức chính quy",
         BASE + C["ai"]),
        ("s10", "db", 590, 90,
         "INSERT ho_so.thong_tin_trich_xuat<br>"
         "+ hoc_van, kinh_nghiem, cv_ky_nang, ngoai_ngu_cv<br>"
         "<i>bản cũ tự chuyển la_ban_moi_nhat = false</i>", BOX + C["data"]),
        ("s11", "ai", 690, 70,
         "<b>⑦</b> Chuẩn hoá tên kỹ năng về danh mục:<br>"
         "tên chuẩn → từ đồng nghĩa → ngữ nghĩa", BASE + C["ai"]),
        ("s12", "db", 690, 70,
         "SELECT danh_muc.ky_nang<br>+ danh_muc.tu_dong_nghia<br>"
         "<i>UPDATE cv_ky_nang.ky_nang_id, do_khop_danh_muc</i>", BOX + C["data"]),
        ("s11b", "ai", 770, 75,
         "<b>⑦b</b> Dựng vector đặc trưng<br>"
         "<i>~40 số thực, đầu vào của mô hình chấm điểm</i>", BASE + C["ai"]),
        ("s12b", "db", 770, 75,
         "<b>SELECT tuyen_dung.dac_trung_xep_hang()</b><br>"
         "<i>hàm chỉ đọc qua view ho_so.v_ho_so_khuyet_danh<br>"
         "(phép thử 14), nếu không mô hình học được tuổi, giới tính</i>",
         BOX + "fillColor=#fff2cc;strokeColor=#B85450;strokeWidth=2;"),
        ("s13", "ai", 855, 95,
         "<b>⑧</b> Chấm điểm hai giai đoạn:<br>"
         "lọc tiêu chí bắt buộc bằng SQL (đánh dấu, <b>không loại</b>)<br>"
         "→ mô hình xếp hạng + công thức đối chứng", BASE + C["ai"]),
        ("s14", "db", 855, 95,
         "<b>SELECT ho_so.v_ho_so_khuyet_danh</b><br>"
         "SELECT tuyen_dung.tieu_chi_sang_loc<br>"
         "INSERT ket_qua_cham_diem <b>hai dòng</b><br>"
         "<i>nguon_cham = cong_thuc và mo_hinh</i>",
         BOX + "fillColor=#fff2cc;strokeColor=#B85450;strokeWidth=2;"),
        ("s15", "ai", 960, 55,
         "<b>⑨</b> Xếp hạng lại hồ sơ của vị trí", BASE + C["ai"]),
        ("s16", "db", 960, 55,
         "SELECT tuyen_dung.xep_hang_vi_tri(vi_tri_id)<br>"
         "<i>tính riêng cho từng nguon_cham</i>", BOX + C["data"]),
        ("s17", "ai", 1025, 55,
         "<b>⑩</b> Gửi email và thông báo trong ứng dụng", BASE + C["ai"]),
        ("s18", "db", 1025, 55,
         "INSERT core.thong_bao", BOX + C["data"]),
        ("s19", "ui", 1090, 80,
         "<b>⑪</b> Chuyên viên tuyển dụng mở màn hình<br><b>Bảng xếp hạng ứng viên</b>",
         BASE + C["actor"]),
        ("s20", "be", 1090, 80,
         "<b>SET LOCAL ROLE</b> dis_tuyen_dung<br>"
         "<b>SET LOCAL</b> app.nguoi_dung_id = '…'", BOX + C["decide"]),
        ("s21", "db", 1090, 80,
         "SELECT tuyen_dung.v_bang_xep_hang<br>"
         "<i>RLS lọc: chỉ vị trí thuộc phạm vi phòng ban được gán</i>", BOX + C["data"]),
        ("s22", "ui", 1180, 80,
         "<b>⑫</b> Chọn ứng viên vào vòng phỏng vấn,<br>cập nhật trạng thái hồ sơ",
         BASE + C["actor"]),
        ("s23", "db", 1180, 80,
         "UPDATE tuyen_dung.don_ung_tuyen<br>"
         "→ trigger ghi audit.nhat_ky_hoat_dong<br>"
         "<i>nhật ký chỉ ghi thêm, không ai sửa hay xoá được</i>", BOX + C["data"]),
    ]
    for sid, lane, y, h, label, style in steps:
        c.append(node(sid, label, X[lane], y, W[lane], h, style + "fontSize=11;"))

    chain = [("s1", "s2", ""), ("s2", "s3", ""), ("s3", "s5", ""),
             ("s7", "s9", ""), ("s9", "s11", ""), ("s11", "s11b", ""),
             ("s11b", "s13", ""), ("s13", "s15", ""), ("s15", "s17", ""),
             ("s19", "s20", ""), ("s20", "s22", "")]
    for i, (a, b, lab) in enumerate(chain, 1):
        c.append(edge(f"f9_{i}", a, b, lab))

    # Trả lời ngay cho người dùng, trước khi AI chạy xong
    c.append(edge("f9_r", "s5", "s6", "trả lời ~1 giây",
                  EDGE + "exitX=0;exitY=0.5;entryX=1;entryY=0.5;strokeColor=#82B366;"))
    # Hàng đợi: ranh giới bất đồng bộ
    c.append(edge("f9_q", "s5", "s7", "qua hàng đợi — bất đồng bộ",
                  EDGE + "dashed=1;strokeColor=#9673A6;exitX=1;exitY=0.5;entryX=0;entryY=0.5;"))
    # Người dùng mở màn hình xếp hạng sau khi có thông báo
    c.append(edge("f9_n", "s17", "s19", "thông báo “hồ sơ đã được chấm điểm”",
                  EDGE + "dashed=1;strokeColor=#6C8EBF;exitX=0;exitY=0.5;entryX=1;entryY=0.3;",
                  points=[(500, 1030)]))

    # Mũi tên sang tầng cơ sở dữ liệu
    db_calls = [("s3", "s4"), ("s7", "s8"), ("s9", "s10"), ("s11", "s12"),
                ("s11b", "s12b"), ("s13", "s14"), ("s15", "s16"), ("s17", "s18"),
                ("s20", "s21"), ("s22", "s23")]
    st_db = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;fontSize=10;"
             "endArrow=blockThin;endFill=1;strokeColor=#D79B00;"
             "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    for i, (a, b) in enumerate(db_calls, 1):
        c.append(edge(f"d9_{i}", a, b, "", st_db))

    c.append(node("n9_chan",
                  "<b>Cùng một luồng này, những việc sau bị CƠ SỞ DỮ LIỆU từ chối, "
                  "không phụ thuộc vào mã nguồn ứng dụng</b><br><br>"
                  "• Ở bước ③ ④ — ứng viên ghi hoặc đọc hồ sơ của người khác: RLS trả về 0 dòng.<br>"
                  "• Ở bước ⑦b ⑧ — dịch vụ AI đọc họ tên, ngày sinh, giới tính của ứng viên: "
                  "không có quyền, chỉ đi qua được view khuyết danh.<br>"
                  "• Ở bước ⑪ ⑫ — chuyên viên tuyển dụng sửa điểm do AI chấm, hoặc xem hồ sơ "
                  "của phòng ban khác: không có quyền UPDATE, và RLS lọc mất các dòng ngoài phạm vi.<br>"
                  "• Ở mọi bước — xoá hoặc sửa một dòng nhật ký đã ghi: không role nào được cấp quyền đó.",
                  40, 1340, 1440, 140,
                  BOX + C["extern"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=8;fontSize=11;"))

    c.append(node("n9_ghi_chu",
                  "<b>Đọc sơ đồ</b><br><br>"
                  "Mỗi mũi tên cam là một lần ứng dụng chạm vào cơ sở dữ liệu. "
                  "Ở mỗi lần như vậy, cơ sở dữ liệu biết đang làm việc với "
                  "<b>role nào</b> và <b>người dùng nào</b>, nên tự lọc được dữ liệu "
                  "thay vì tin vào câu lệnh mà ứng dụng gửi xuống.<br><br>"
                  "Hai khung nét đỏ ở bước ⑦b và ⑧ là chỗ quan trọng nhất của đề tài: "
                  "cả bước dựng vector đặc trưng lẫn bước chấm điểm đều chạy trên hồ sơ "
                  "đã bị che tên, tuổi, giới tính và ảnh. Việc che này do quyền của cơ sở "
                  "dữ liệu bảo đảm, không phải do một dòng lệnh <i>if</i> trong mã nguồn.<br><br>"
                  "Bước ⑦b nằm trong khung vì nếu đặc trưng được trích từ bảng gốc thì "
                  "mô hình học được nhân khẩu học ngay cả khi bước ⑧ vẫn sạch.<br><br>"
                  "Bước ⑧ ghi <b>hai dòng</b> cho mỗi hồ sơ: một của công thức trọng số, "
                  "một của mô hình xếp hạng, để so sánh và làm số liệu cho cổng thăng cấp.<br><br>"
                  "Vạch nét tím giữa bước ④ và ⑤ là ranh giới bất đồng bộ: "
                  "ứng viên đã nhận phản hồi xong từ trước đó, "
                  "phần việc nặng của AI chạy tiếp ở nền.<br><br>"
                  "<b>Không bước nào gọi ra dịch vụ AI bên ngoài.</b> Ba mô hình nạp sẵn "
                  "trong tiến trình của dịch vụ AI.",
                  1500, 130, 320, 620,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=8;fontSize=11;"))
    return page("9. Luồng chạy: từ lúc nộp CV đến lúc xem bảng xếp hạng", "pg-luong-chay", c)


# ============================================================
# Trang 10 – Sơ đồ trạng thái: Đơn ứng tuyển
# ============================================================
ST = "rounded=1;whiteSpace=wrap;html=1;fontSize=12;arcSize=30;"
INIT = "ellipse;html=1;fillColor=#000000;strokeColor=#000000;"
FINAL = "ellipse;html=1;fillColor=#000000;strokeColor=#000000;shape=endState;"
E_ST = ("edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;fontSize=10;jettySize=auto;"
        "endArrow=blockThin;endFill=1;labelBackgroundColor=#FFFFFF;")


def p10_trang_thai_don():
    c = []
    states = [
        ("t_moi",   "<b>Mới nộp</b><br>moi_nop",                          760, 120, C["process"]),
        ("t_dang",  "<b>Đang sàng lọc</b><br>dang_sang_loc",              760, 240, C["ai"]),
        ("t_ktt",   "<b>Cần kiểm tra tay</b><br>can_kiem_tra_tay",       1180, 360, C["decide"]),
        ("t_cham",  "<b>Đã chấm điểm</b><br>da_cham_diem",                760, 480, C["process"]),
        ("t_pv",    "<b>Vào vòng phỏng vấn</b><br>vao_vong_phong_van",    760, 620, C["process"]),
        ("t_khph",  "<b>Không phản hồi</b><br>khong_phan_hoi",           1320, 620, C["extern"]),
        ("t_dpv",   "<b>Đã phỏng vấn</b><br>da_phong_van",                760, 760, C["process"]),
        ("t_khtr",  "<b>Không trúng tuyển</b><br>khong_trung_tuyen",      400, 760, C["extern"]),
        ("t_trung", "<b>Trúng tuyển</b><br>trung_tuyen",                  760, 900, C["process"]),
        ("t_rut",   "<b>Rút hồ sơ</b><br>rut_ho_so",                       40, 900, C["extern"]),
        ("t_tc",    "<b>Ứng viên từ chối</b><br>ung_vien_tu_choi",        760,1030, C["extern"]),
    ]
    for sid, lab, x, y, col in states:
        c.append(node(sid, lab, x, y, 280, 60, ST + col))
    c.append(node("t_start", "", 880, 40, 40, 40, INIT))
    c.append(node("t_end", "", 880, 1150, 40, 40, FINAL))

    simple = [
        ("ts1",  "t_start", "t_moi",  "ứng viên bấm “Nộp hồ sơ ứng tuyển”"),
        ("ts2",  "t_moi",   "t_dang", "hàng đợi lấy công việc ra xử lý"),
        ("ts3",  "t_dang",  "t_cham", "AI chấm xong, độ tin cậy ≥ ngưỡng"),
        ("ts4",  "t_cham",  "t_pv",   "chuyên viên chọn vào vòng phỏng vấn"),
        ("ts5",  "t_pv",    "t_dpv",  "đã phỏng vấn xong, có phiếu đánh giá"),
        ("ts6",  "t_dpv",   "t_trung","trưởng bộ phận ra quyết định: trúng tuyển"),
        ("ts7",  "t_trung", "t_tc",   "ứng viên từ chối thư mời nhận việc"),
        ("ts8",  "t_tc",    "t_end",  ""),
        ("ts9",  "t_pv",    "t_khph", "quá hạn xác nhận / vắng mặt không lý do"),
        ("ts10", "t_dpv",   "t_khtr", "quyết định<br>không trúng tuyển"),
    ]
    for eid, s, t, lab in simple:
        c.append(edge(eid, s, t, lab, E_ST))

    routed = [
        ("tr1", "t_dang", "t_ktt",
         "bóc tách lỗi hoặc độ tin cậy &lt; ngưỡng",
         "exitX=1;exitY=0.5;entryX=0.5;entryY=0;", [(1320, 270)]),
        ("tr2", "t_ktt", "t_cham",
         "chuyên viên bổ sung thông tin thiếu, chấm lại",
         "exitX=0.5;exitY=1;entryX=1;entryY=0.5;", [(1320, 510)]),
        ("tr3", "t_cham", "t_dang",
         "tiêu chí của vị trí thay đổi → chấm lại toàn bộ đơn",
         "exitX=1;exitY=0.25;entryX=1;entryY=0.75;", [(1110, 495), (1110, 285)]),
        ("tr4", "t_ktt", "t_dang",
         "tiêu chí thay đổi",
         "exitX=1;exitY=0.5;entryX=1;entryY=0.25;", [(1530, 395), (1530, 255)]),
        ("tr5", "t_cham", "t_khtr",
         "chuyên viên loại sau khi xem điểm và phần giải thích",
         "exitX=0;exitY=0.5;entryX=0.5;entryY=0;", [(540, 510)]),
        ("tr6", "t_trung", "t_end", "",
         "exitX=1;exitY=0.5;entryX=1;entryY=0.5;", [(1110, 930), (1110, 1170)]),
        ("tr7", "t_khtr", "t_end", "",
         "exitX=0.5;exitY=1;entryX=0;entryY=0.5;", [(540, 1170)]),
        ("tr8", "t_khph", "t_end", "",
         "exitX=0.5;exitY=1;entryX=1;entryY=0.25;", [(1460, 1160)]),
        ("tr9", "t_rut", "t_end", "",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=1;", [(180, 1250), (900, 1250)]),
    ]
    for eid, s, t, lab, extra, pts in routed:
        c.append(edge(eid, s, t, lab, E_ST + extra, points=pts))

    c.append(edge("tr10", "t_dang", "t_rut",
                  "ứng viên tự rút hồ sơ — áp dụng cho mọi trạng thái đang xử lý",
                  E_ST + "exitX=0;exitY=0.5;entryX=0.5;entryY=0;dashed=1;strokeColor=#B85450;",
                  points=[(180, 270)]))

    c.append(node("t_note",
                  "<b>Cách đọc</b><br>"
                  "Tên in đậm là tên hiển thị trên giao diện, dòng dưới là giá trị thật của kiểu "
                  "<i>tuyen_dung.e_trang_thai_don</i> khai báo ở <i>db/models/kieu.py</i>.<br><br>"
                  "<b>Nguyên tắc xuyên suốt của đề tài</b><br>"
                  "AI chỉ đưa đơn từ <i>dang_sang_loc</i> sang <i>da_cham_diem</i> hoặc "
                  "<i>can_kiem_tra_tay</i>. Hai mũi tên rời khỏi <i>da_cham_diem</i> — vào vòng "
                  "phỏng vấn hay không trúng tuyển — đều do con người bấm, không có đường nào "
                  "để AI tự loại ứng viên.<br><br>"
                  "<b>Quay lại được</b><br>"
                  "Trigger <i>tuyen_dung.danh_dau_cham_lai()</i> (db/ddl/10_ham_trigger.sql) đẩy mọi đơn "
                  "đang ở <i>da_cham_diem</i> hoặc <i>can_kiem_tra_tay</i> về lại "
                  "<i>dang_sang_loc</i> mỗi khi tiêu chí của vị trí đổi, nên bảng xếp hạng không bao "
                  "giờ trộn điểm của hai bộ tiêu chí khác nhau.<br><br>"
                  "<b>Trạng thái kết thúc</b><br>"
                  "Bốn trạng thái nền đỏ cùng với <i>trung_tuyen</i> là trạng thái cuối. Chỉ mục duy "
                  "nhất từng phần trên <i>(vi_tri_id, ung_vien_id)</i> bỏ qua "
                  "<i>khong_trung_tuyen</i>, <i>ung_vien_tu_choi</i>, <i>rut_ho_so</i> và "
                  "<i>khong_phan_hoi</i>, nên ứng viên bị loại vẫn nộp lại được cho chính vị trí đó.",
                  1740, 120, 320, 620,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=8;fontSize=10;"))
    return page("10. Sơ đồ trạng thái: Đơn ứng tuyển", "pg-state-don", c)


# ============================================================
# Trang 11 – Sơ đồ trạng thái: Hồ sơ CV, Vị trí tuyển dụng, Lịch phỏng vấn
# ============================================================
def p11_trang_thai_phu():
    c = []
    TITLE = ("text;html=1;fontSize=14;fontStyle=1;align=center;verticalAlign=middle;")

    def st(sid, lab, x, y, col):
        c.append(node(sid, lab, x, y, 220, 54, ST + col + "fontSize=11;"))

    # ---------- Máy trạng thái 1: bóc tách hồ sơ CV ----------
    c.append(node("m1t", "Hồ sơ CV — trạng thái bóc tách<br>"
                         "<font style='font-size:10px'>ho_so.e_trang_thai_boc_tach</font>",
                  40, 50, 660, 50, TITLE))
    c.append(node("m1s", "", 160, 120, 36, 36, INIT))
    st("b_cho",  "<b>Chờ xử lý</b><br>cho_xu_ly",           70, 190, C["data"])
    st("b_dang", "<b>Đang xử lý</b><br>dang_xu_ly",         70, 290, C["ai"])
    st("b_tc",   "<b>Thành công</b><br>thanh_cong",         70, 400, C["process"])
    st("b_tb",   "<b>Thất bại</b><br>that_bai",            400, 400, C["extern"])
    st("b_lai",  "<b>Chờ xử lý lại</b><br>cho_xu_ly_lai",  400, 510, C["decide"])
    c.append(node("m1e", "", 70, 600, 36, 36, FINAL))
    for eid, s, t, lab in [
        ("b1", "m1s", "b_cho", "ứng viên tải tệp CV lên"),
        ("b2", "b_cho", "b_dang", "worker lấy việc khỏi hàng đợi"),
        ("b3", "b_dang", "b_tc", "đọc xong, ghi<br>ThongTinTrichXuat"),
        ("b4", "b_tb", "b_lai", "chuyên viên yêu cầu<br>xử lý lại"),
    ]:
        c.append(edge(eid, s, t, lab, E_ST))
    c.append(edge("b5", "b_dang", "b_tb", "lỗi đọc tệp hoặc<br>quá 3 lần thử<br>(loi_gan_nhat bắt buộc)",
                  E_ST + "exitX=1;exitY=0.5;entryX=0.5;entryY=0;", points=[(510, 317)]))
    c.append(edge("b6", "b_tc", "b_lai", "đổi phiên bản mô hình<br>→ trích xuất lại",
                  E_ST + "exitX=0.5;exitY=1;entryX=0;entryY=0.5;", points=[(180, 537)]))
    c.append(edge("b7", "b_lai", "b_dang", "đưa lại vào hàng đợi",
                  E_ST + "exitX=1;exitY=0.5;entryX=1;entryY=0.5;", points=[(660, 537), (660, 317)]))
    c.append(edge("b8", "b_tc", "m1e", "",
                  E_ST + "exitX=0.1;exitY=1;entryX=0.5;entryY=0;"))

    # ---------- Máy trạng thái 2: vị trí tuyển dụng ----------
    c.append(node("m2t", "Vị trí tuyển dụng<br>"
                         "<font style='font-size:10px'>tuyen_dung.e_trang_thai_vi_tri</font>",
                  760, 50, 660, 50, TITLE))
    c.append(node("m2s", "", 880, 120, 36, 36, INIT))
    st("v_nhap", "<b>Nháp</b><br>nhap",              790, 190, C["plain"])
    st("v_cho",  "<b>Chờ duyệt</b><br>cho_duyet",    790, 290, C["decide"])
    st("v_tu",   "<b>Bị từ chối</b><br>bi_tu_choi", 1120, 290, C["extern"])
    st("v_dang", "<b>Đang đăng</b><br>dang_dang",    790, 400, C["process"])
    st("v_tam",  "<b>Tạm dừng</b><br>tam_dung",     1120, 400, C["decide"])
    st("v_dong", "<b>Đã đóng</b><br>da_dong",        790, 510, C["extern"])
    c.append(node("m2e", "", 880, 600, 36, 36, FINAL))
    for eid, s, t, lab in [
        ("v1", "m2s", "v_nhap", "chuyên viên tạo tin mới"),
        ("v2", "v_nhap", "v_cho", "gửi duyệt — tổng trọng số<br>tiêu chí phải bằng 100%"),
        ("v3", "v_cho", "v_tu", "quản lý<br>từ chối<br>(ly_do_tu_choi<br>bắt buộc)"),
        ("v4", "v_cho", "v_dang", "quản lý duyệt — ghi<br>nguoi_duyet_id, ngay_duyet"),
        ("v5", "v_dang", "v_dong", "hết hạn hoặc<br>đã tuyển đủ"),
        ("v6", "v_dong", "m2e", ""),
    ]:
        c.append(edge(eid, s, t, lab, E_ST))
    c.append(edge("v7", "v_tu", "v_nhap", "sửa lại rồi gửi duyệt lại",
                  E_ST + "exitX=0.5;exitY=0;entryX=1;entryY=0.25;", points=[(1230, 160)]))
    c.append(edge("v8", "v_dang", "v_tam", "tạm dừng<br>nhận hồ sơ",
                  E_ST + "exitX=1;exitY=0.25;entryX=0;entryY=0.25;"))
    c.append(edge("v9", "v_tam", "v_dang", "mở nhận<br>hồ sơ lại",
                  E_ST + "exitX=0;exitY=0.8;entryX=1;entryY=0.8;"))
    c.append(edge("v10", "v_tam", "v_dong", "đóng tin",
                  E_ST + "exitX=0.5;exitY=1;entryX=1;entryY=0.5;", points=[(1230, 537)]))

    # ---------- Máy trạng thái 3: lịch phỏng vấn ----------
    c.append(node("m3t", "Lịch phỏng vấn<br>"
                         "<font style='font-size:10px'>tuyen_dung.e_trang_thai_lich</font>",
                  1480, 50, 700, 50, TITLE))
    c.append(node("m3s", "", 1602, 120, 36, 36, INIT))
    st("l_len",  "<b>Đã lên lịch</b><br>da_len_lich",     1510, 190, C["process"])
    st("l_cho",  "<b>Chờ xác nhận</b><br>cho_xac_nhan",   1510, 290, C["decide"])
    st("l_doi",  "<b>Đổi lịch</b><br>doi_lich",           1840, 290, C["decide"])
    st("l_xn",   "<b>Đã xác nhận</b><br>da_xac_nhan",     1510, 400, C["process"])
    st("l_vang", "<b>Ứng viên vắng</b><br>ung_vien_vang", 1840, 400, C["extern"])
    st("l_ht",   "<b>Hoàn thành</b><br>hoan_thanh",       1510, 510, C["process"])
    st("l_huy",  "<b>Đã huỷ</b><br>da_huy",               1840, 620, C["extern"])
    c.append(node("m3e", "", 1602, 720, 36, 36, FINAL))
    for eid, s, t, lab in [
        ("l1", "m3s", "l_len", "chuyên viên đặt lịch"),
        ("l2", "l_len", "l_cho", "chuyên viên gửi thư mời (kèm .ics)"),
        ("l3", "l_cho", "l_xn", "ứng viên xác nhận tham dự<br>(hoặc chuyên viên ghi nhận)"),
        ("l4", "l_cho", "l_doi", "ứng viên xin đổi /<br>chuyên viên mở lại"),
        ("l5", "l_xn", "l_ht", "phỏng vấn xong,<br>đã có phiếu đánh giá"),
        ("l6", "l_xn", "l_vang", "đến giờ mà<br>ứng viên không đến"),
        ("l7", "l_ht", "m3e", ""),
    ]:
        c.append(edge(eid, s, t, lab, E_ST))
    c.append(edge("l12", "l_xn", "l_doi", "xin đổi / dời lịch",
                  E_ST + "exitX=0.85;exitY=0;entryX=0.15;entryY=1;", points=[(1697, 372), (1873, 372)]))
    c.append(edge("l8", "l_doi", "l_len", "chuyên viên xếp lịch mới",
                  E_ST + "exitX=0.5;exitY=0;entryX=1;entryY=0.25;", points=[(1950, 160)]))
    c.append(edge("l9", "l_cho", "l_huy",
                  "huỷ buổi phỏng vấn — áp dụng cho mọi trạng thái<br>trước khi buổi phỏng vấn diễn ra",
                  E_ST + "exitX=0;exitY=0.8;entryX=0;entryY=0.5;dashed=1;strokeColor=#B85450;",
                  points=[(1460, 333), (1460, 647)]))
    c.append(edge("l10", "l_huy", "m3e", "",
                  E_ST + "exitX=0.5;exitY=1;entryX=1;entryY=0.5;", points=[(1950, 738)]))
    c.append(edge("l11", "l_vang", "m3e", "",
                  E_ST + "exitX=1;exitY=0.5;entryX=0.5;entryY=1;",
                  points=[(2110, 427), (2110, 790), (1620, 790)]))

    c.append(node("m_note",
                  "<b>Ba máy trạng thái này chạy độc lập với máy trạng thái của đơn ứng tuyển ở Hình 10.</b> "
                  "Một đơn ứng tuyển trỏ tới đúng một hồ sơ CV, nhưng trạng thái bóc tách của hồ sơ CV "
                  "không phải là trạng thái của đơn: hồ sơ CV có thể ở <i>that_bai</i> trong khi đơn vẫn "
                  "nằm ở <i>can_kiem_tra_tay</i> chờ chuyên viên nhập tay.<br><br>"
                  "Mỗi giá trị trạng thái ghi trên sơ đồ là một nhãn có thật của kiểu ENUM tương ứng trong "
                  "<i>db/models/kieu.py</i>; các ràng buộc ghi kèm mũi tên (ví dụ <i>that_bai</i> bắt "
                  "buộc phải có <i>loi_gan_nhat</i>, <i>dang_dang</i> bắt buộc phải có người duyệt) là các "
                  "mệnh đề CHECK viết thật trong <i>db/models/ho_so.py</i> và <i>db/models/tuyen_dung.py</i>, "
                  "nên một chuyển trạng thái sai sẽ bị cơ sở dữ liệu chặn chứ không chỉ bị chặn ở tầng ứng dụng. "
                  "Mũi tên của lịch phỏng vấn được kiểm theo vai trò (trigger <i>kiem_tra_trang_thai_lich</i>): ứng "
                  "viên chỉ xác nhận hoặc xin đổi; <i>hoan_thanh</i> cần ít nhất một phiếu đánh giá và phải qua giờ "
                  "phỏng vấn; đã gửi thư mời thì giờ / địa điểm chỉ đổi được qua <i>doi_lich</i>.",
                  40, 840, 2140, 130,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=8;fontSize=11;"))
    return page("11. Sơ đồ trạng thái: Hồ sơ CV, Vị trí tuyển dụng, Lịch phỏng vấn", "pg-state-phu", c)


# ============================================================
# Trang 12 – Sơ đồ luồng dữ liệu mức 0 (sơ đồ ngữ cảnh)
# ============================================================
EXT = "rounded=0;whiteSpace=wrap;html=1;fontSize=12;fontStyle=1;"
PROC = "rounded=1;whiteSpace=wrap;html=1;fontSize=12;arcSize=20;"
DS = ("shape=partialRectangle;whiteSpace=wrap;html=1;fontSize=10;align=left;"
      "verticalAlign=middle;spacingLeft=8;right=0;")
E_DF = ("edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;fontSize=10;jettySize=auto;"
        "endArrow=blockThin;endFill=1;labelBackgroundColor=#FFFFFF;")


def p12_dfd_muc0():
    c = []
    c.append(node("d0", "<b>0</b><br><br><b>HỆ THỐNG SÀNG LỌC HỒ SƠ<br>ỨNG VIÊN BẰNG AI</b>",
                  520, 340, 380, 160, PROC + C["process"] + "fontSize=14;"))
    ents = [
        ("x_uv",   "Ứng viên",                    80,  100),
        ("x_cv",   "Chuyên viên tuyển dụng",      80,  340),
        ("x_ql",   "Quản lý tuyển dụng /<br>Trưởng phòng ban",  80,  600),
        ("x_qt",   "Quản trị hệ thống",          1100,  100),
        ("x_pv",   "Người phỏng vấn",            1100,  600),
    ]
    for eid, lab, x, y in ents:
        c.append(node(eid, lab, x, y, 240, 80, EXT + C["actor"]))
    c.append(node("x_cal", "Dịch vụ lịch làm việc<br>(Google / Outlook Calendar)", 1100, 340, 240, 80,
                  EXT + C["extern"]))
    c.append(node("x_mail", "Máy chủ email", 600, 700, 220, 70, EXT + C["extern"]))

    flows = [
        # (id, nguồn, đích, nhãn, style thêm)
        ("g1", "x_uv", "d0",
         "tệp CV, thông tin cá nhân,<br>đơn ứng tuyển, xác nhận lịch",
         "exitX=1;exitY=0.3;entryX=0;entryY=0.15;"),
        ("g2", "d0", "x_uv",
         "thông tin AI trích xuất để đối chiếu,<br>trạng thái hồ sơ, thư mời phỏng vấn",
         "exitX=0;exitY=0.05;entryX=1;entryY=0.7;"),
        ("g3", "x_cv", "d0",
         "tin tuyển dụng, tiêu chí và trọng số,<br>quyết định vòng loại, lịch phỏng vấn",
         "exitX=1;exitY=0.3;entryX=0;entryY=0.4;"),
        ("g4", "d0", "x_cv",
         "bảng xếp hạng ứng viên, phần giải thích điểm,<br>danh sách hồ sơ cần kiểm tra tay",
         "exitX=0;exitY=0.7;entryX=1;entryY=0.75;"),
        ("g5", "x_ql", "d0",
         "duyệt / từ chối tin tuyển dụng,<br>quyết định tuyển dụng cuối cùng",
         "exitX=1;exitY=0.3;entryX=0.25;entryY=1;"),
        ("g6", "d0", "x_ql",
         "báo cáo tuyển dụng,<br>thống kê thiên lệch",
         "exitX=0.1;exitY=1;entryX=1;entryY=0.75;"),
        ("g7", "x_qt", "d0",
         "tài khoản, vai trò, quyền,<br>tham số hệ thống",
         "exitX=0;exitY=0.3;entryX=1;entryY=0.15;"),
        ("g8", "d0", "x_qt",
         "nhật ký hoạt động,<br>nhật ký truy cập CV",
         "exitX=1;exitY=0.05;entryX=0;entryY=0.7;"),
        ("g9", "d0", "x_cal",
         "lời mời lịch: thời gian, thời lượng,<br>địa điểm hoặc đường dẫn họp",
         "exitX=1;exitY=0.4;entryX=0;entryY=0.3;"),
        ("g10", "x_cal", "d0",
         "trạng thái lời mời:<br>đã nhận / đã nhận lời / từ chối",
         "exitX=0;exitY=0.7;entryX=1;entryY=0.7;"),
        ("g11", "d0", "x_pv",
         "lịch phỏng vấn, hồ sơ ứng viên,<br>phiếu đánh giá trống",
         "exitX=0.75;exitY=1;entryX=0;entryY=0.3;"),
        ("g12", "x_pv", "d0",
         "kết quả đánh giá, đề xuất tuyển",
         "exitX=0;exitY=0.7;entryX=0.9;entryY=1;"),
        ("g13", "d0", "x_mail",
         "nội dung thư xác nhận,<br>thư mời phỏng vấn",
         "exitX=0.4;exitY=1;entryX=0.3;entryY=0;"),
        ("g14", "x_mail", "d0",
         "trạng thái gửi thư",
         "exitX=0.7;exitY=0;entryX=0.6;entryY=1;"),
    ]
    LPOS = {"g1": -0.6, "g2": -0.6, "g7": -0.6, "g8": -0.6,
            "g9": -0.5, "g10": -0.5, "g13": 0.6, "g14": 0.6}
    LOFF = {"g9": (0, -30), "g10": (0, 30)}
    for eid, s, t, lab, extra in flows:
        c.append(edge(eid, s, t, lab, E_DF + extra,
                      lpos=LPOS.get(eid), loff=LOFF.get(eid)))

    c.append(node("d0_note",
                  "<b>Sơ đồ luồng dữ liệu mức 0 (sơ đồ ngữ cảnh)</b><br><br>"
                  "Mức 0 coi toàn bộ hệ thống là một tiến trình duy nhất và chỉ trả lời một câu hỏi: "
                  "ranh giới của phần mềm nằm ở đâu, dữ liệu nào đi vào và dữ liệu nào đi ra.<br><br>"
                  "<b>Ký hiệu</b><br>"
                  "• Hình chữ nhật xanh dương: tác nhân ngoài, là người dùng của hệ thống.<br>"
                  "• Hình chữ nhật đỏ: hệ thống ngoài mà đề tài gọi tới nhưng không tự xây dựng.<br>"
                  "• Hình bo góc xanh lá: tiến trình.<br>"
                  "• Mũi tên: một luồng dữ liệu, nhãn ghi rõ dữ liệu gì chứ không ghi động từ.<br><br>"
                  "<b>Hai điểm cần chú ý</b><br>"
                  "• <b>Không có luồng nào mang nội dung CV ra khỏi ranh giới hệ thống.</b> Mọi mô hình "
                  "chạy bên trong tiến trình 0. Hai luồng đi ra duy nhất là thư điện tử và lời mời "
                  "lịch, cả hai chỉ chứa thông tin liên hệ và thời gian hẹn. Đây là ranh giới bảo mật "
                  "quan trọng nhất của đề tài, và nó khép kín ngay ở mức 0.<br>"
                  "• Không có luồng nào mang nghĩa “loại / không loại” đi vào từ phía AI. Mô hình chấm "
                  "điểm chỉ đề xuất điểm và thứ hạng kèm đóng góp từng tiêu chí; việc loại ứng viên do "
                  "con người quyết định.<br>"
                  "• Mô hình ngôn ngữ lớn <b>không xuất hiện trên sơ đồ này</b> vì nó chỉ được dùng một "
                  "lần ở khâu dựng dữ liệu huấn luyện, ngoài luồng vận hành — xem mục 6.12 của báo cáo.<br><br>"
                  "Chi tiết bên trong tiến trình 0 được mở ra ở Hình 13 (mức 1).",
                  1440, 100, 320, 560,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=8;fontSize=10;"))
    return page("12. Sơ đồ luồng dữ liệu mức 0 (ngữ cảnh)", "pg-dfd0", c)


# ============================================================
# Trang 13 – Sơ đồ luồng dữ liệu mức 1
# ============================================================
def p13_dfd_muc1():
    c = []
    procs = [
        ("q3", "<b>3.0</b><br>Tiếp nhận hồ sơ ứng tuyển<br>(tự nộp hoặc nhập hộ)", 400, 190, C["process"]),
        ("q4", "<b>4.0</b><br>Bóc tách và trích xuất<br>thông tin CV",    820, 190, C["ai"]),
        ("q5", "<b>5.0</b><br>Chấm điểm và<br>xếp hạng ứng viên",        1240, 190, C["ai"]),
        ("q2", "<b>2.0</b><br>Quản lý vị trí và<br>tiêu chí sàng lọc",    400, 550, C["process"]),
        ("q6", "<b>6.0</b><br>Rà soát và quyết định<br>vòng loại",        820, 550, C["process"]),
        ("q7", "<b>7.0</b><br>Quản lý phỏng vấn và<br>quyết định tuyển", 1240, 550, C["process"]),
        ("q1", "<b>1.0</b><br>Quản lý tài khoản<br>và phân quyền",        400, 950, C["process"]),
        ("q8", "<b>8.0</b><br>Thông báo, báo cáo<br>và ghi nhật ký",     1240, 950, C["process"]),
    ]
    for pid, lab, x, y, col in procs:
        c.append(node(pid, lab, x, y, 260, 90, PROC + col))

    stores = [
        ("s3", "<b>D3</b> &nbsp; ho_so.ho_so_cv<br>+ tệp CV gốc trong kho tệp",            400, 340),
        ("s4", "<b>D4</b> &nbsp; ho_so.thong_tin_trich_xuat,<br>hoc_van, kinh_nghiem, cv_ky_nang", 820, 340),
        ("s6", "<b>D6</b> &nbsp; tuyen_dung.ket_qua_cham_diem,<br>chi_tiet_diem_ky_nang",  1240, 340),
        ("s2", "<b>D2</b> &nbsp; tuyen_dung.vi_tri_tuyen_dung,<br>tieu_chi_sang_loc",       400, 700),
        ("s5", "<b>D5</b> &nbsp; tuyen_dung.don_ung_tuyen",                                 820, 700),
        ("s7", "<b>D7</b> &nbsp; lich_phong_van, danh_gia_phong_van,<br>quyet_dinh_tuyen_dung", 1240, 700),
        ("s1", "<b>D1</b> &nbsp; core.nguoi_dung, vai_tro, quyen,<br>ung_vien, ma_xac_thuc",  400, 1100),
        ("s9", "<b>D9</b> &nbsp; danh_muc.ky_nang, tu_dong_nghia,<br>"
               "tham_so_he_thong, phien_ban_mo_hinh",                                       820, 950),
        ("s8", "<b>D8</b> &nbsp; audit.nhat_ky_hoat_dong, lan_xem_xep_hang,<br>"
               "dong_xem_xep_hang; core.thong_bao, thu_cho_gui",                          1240, 1100),
        ("s10", "<b>D10</b> &nbsp; tuyen_dung.lo_nhap_cv,<br>dong_lo_nhap",               400,   60),
    ]
    for sid, lab, x, y in stores:
        c.append(node(sid, lab, x, y, 260, 60, DS + C["data"]))

    for eid, lab, x, y, col in [
        ("y_uv",   "Ứng viên",                      40,  200, C["actor"]),
        ("y_cv",   "Chuyên viên<br>tuyển dụng",     40,  560, C["actor"]),
        ("y_ql",   "Quản lý<br>tuyển dụng",         40,  800, C["actor"]),
        ("y_qt",   "Quản trị hệ thống",             40, 1000, C["actor"]),
        ("y_pv",   "Người phỏng vấn",             1660,  560, C["actor"]),
        ("y_mail", "Máy chủ email",               1660,  950, C["extern"]),
    ]:
        w = 200
        c.append(node(eid, lab, x, y, w, 70, EXT + col))

    # (id, nguồn, đích, nhãn, style thêm, điểm gãy, vị trí nhãn, dịch nhãn)
    flows = [
        ("h1",  "y_uv", "q3",  "tệp CV, đơn ứng tuyển",
         "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", None, None, None),
        ("h2",  "q3", "s3",    "tệp CV + siêu dữ liệu",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h3",  "q3", "s5",    "bản ghi đơn ứng tuyển",
         "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", [(700, 235), (700, 730)], -0.6, None),
        ("h4",  "s3", "q4",    "tệp CV cần bóc tách",
         "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", [(745, 370)], -0.4, (0, -12)),
        ("h5",  "s9", "q5",    "phiên bản mô hình đang dùng",
         "exitX=1;exitY=0.5;entryX=1;entryY=0.8;",
         [(1145, 980), (1145, 880), (1610, 880), (1610, 262)], 0.55, (0, -12)),
        ("h7",  "q4", "s4",    "học vấn, kinh nghiệm, kỹ năng",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h8",  "s9", "q4",    "từ điển kỹ năng,<br>từ đồng nghĩa",
         "exitX=0;exitY=0.5;entryX=0;entryY=0.75;", [(795, 980), (795, 257)], 0.55, None),
        ("h9",  "s4", "q5",    "hồ sơ đã chuẩn hoá,<br>đọc qua view đã che thông tin cá nhân",
         "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", [(1160, 370)], -0.45, (-30, -26)),
        ("h10", "s2", "q5",    "tiêu chí và trọng số của vị trí",
         "exitX=1;exitY=0.25;entryX=0.5;entryY=0;", [(770, 715), (770, 150), (1370, 150)], -0.75, None),
        ("h11", "q5", "s6",    "điểm thành phần, điểm tổng,<br>thứ hạng, phần giải thích",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h12", "s6", "q6",    "bảng xếp hạng + phần giải thích",
         "exitX=0.5;exitY=1;entryX=0.75;entryY=0;", [(1370, 480), (1015, 480)], None, None),
        ("h13", "y_cv", "q6",  "thao tác rà soát, chọn ứng viên",
         "exitX=0.5;exitY=0;entryX=0.25;entryY=0;", [(140, 500), (885, 500)], 0.35, None),
        ("h14", "q6", "s5",    "cập nhật trạng thái đơn",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h15", "q6", "q7",    "danh sách ứng viên<br>vào vòng phỏng vấn",
         "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", None, None, None),
        ("h16", "q7", "s7",    "lịch, phiếu đánh giá, quyết định",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h17", "y_pv", "q7",  "kết quả đánh giá, đề xuất tuyển",
         "exitX=0;exitY=0.5;entryX=1;entryY=0.5;", None, None, None),
        ("h18", "y_cv", "q2",  "tin tuyển dụng, tiêu chí, trọng số",
         "exitX=1;exitY=0.5;entryX=0;entryY=0.3;", None, None, None),
        ("h19", "q2", "s2",    "vị trí và bộ tiêu chí",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h20", "y_ql", "q2",  "duyệt / từ chối tin tuyển dụng",
         "exitX=1;exitY=0.3;entryX=0;entryY=0.8;", None, -0.5, None),
        ("h21", "y_qt", "q1",  "tài khoản, vai trò, quyền",
         "exitX=1;exitY=0.3;entryX=0;entryY=0.7;", None, None, None),
        ("h22", "q1", "s1",    "người dùng và phân quyền",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h23", "s1", "q3",    "danh tính ứng viên<br>đã xác thực",
         "exitX=0;exitY=0.5;entryX=0;entryY=0.8;", [(355, 1130), (355, 262)], 0.55, None),
        ("h24", "q7", "q8",    "sự kiện cần thông báo",
         "exitX=0;exitY=0.8;entryX=0;entryY=0.4;", [(1200, 622), (1200, 986)], -0.5, None),
        ("h25", "q6", "q8",    "sự kiện đổi trạng thái hồ sơ,<br>bản chụp bảng xếp hạng đã xem",
         "exitX=1;exitY=0.8;entryX=0;entryY=0.8;", [(1160, 622), (1160, 1022)], 0.55, None),
        ("h26", "q8", "s8",    "thông báo và bản ghi nhật ký",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h27", "q8", "y_mail", "nội dung thư cần gửi",
         "exitX=1;exitY=0.5;entryX=0;entryY=0.5;", None, None, None),
        ("h28", "q8", "y_uv",  "trạng thái hồ sơ,<br>thư mời phỏng vấn",
         "exitX=0.25;exitY=1;entryX=1;entryY=0.75;",
         [(1305, 1300), (300, 1300), (300, 252)], 0.75, None),
        ("h29", "s8", "y_qt",  "nhật ký hoạt động, nhật ký truy cập CV",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=1;", [(1370, 1220), (140, 1220)], None, None),
        ("h30", "s7", "q8",    "dữ liệu lập báo cáo<br>(phễu, thời gian tuyển)",
         "exitX=0.5;exitY=1;entryX=0.5;entryY=0;", None, None, None),
        ("h31", "s5", "q5",    "đơn cần chấm điểm",
         "exitX=0.5;exitY=1;entryX=1;entryY=0.5;",
         [(950, 800), (1560, 800), (1560, 235)], -0.55, None),
        ("h32", "y_ql", "q7",  "quyết định tuyển dụng cuối cùng",
         "exitX=1;exitY=0.8;entryX=1;entryY=0.75;", [(1600, 856), (1600, 617)], -0.7, None),
        # Nhập CV hàng loạt (giai đoạn 1b): chuyên viên đưa CV tải từ kênh ngoài vào 3.0; 4.0 chỉ đọc họ tên / email /
        # SĐT của từng tệp; chuyên viên xác nhận thì 3.0 tạo tài khoản chờ kích hoạt (D1) và đơn (D5) như mọi đơn.
        ("h33", "y_cv", "q3",  "CV tải từ TopCV, VietnamWorks,<br>email; xác nhận họ tên / email",
         "exitX=1;exitY=0.15;entryX=0;entryY=0.2;", [(330, 570), (330, 208)], 0.26, None),
        ("h34", "q3", "s10",   "lô nhập, kết quả xác nhận",
         "exitX=0.5;exitY=0;entryX=0.5;entryY=1;", None, None, None),
        ("h35", "s10", "q4",   "tệp của lô nhập",
         "exitX=1;exitY=0.3;entryX=0.4;entryY=0;", [(924, 78)], -0.5, (0, -10)),
        ("h36", "q4", "s10",   "họ tên, email, SĐT đọc được",
         "exitX=0.2;exitY=0;entryX=1;entryY=0.7;", [(872, 102)], 0.3, (0, 10)),
        ("h37", "q3", "s1",    "tài khoản nhập hộ<br>(chờ kích hoạt)",
         "exitX=0;exitY=0.95;entryX=0;entryY=0.17;", [(372, 275), (372, 1110)], 0.51, None),
    ]
    for eid, s, t, lab, extra, pts, lpos, loff in flows:
        c.append(edge(eid, s, t, lab, E_DF + extra, points=pts, lpos=lpos, loff=loff))

    c.append(node("d1_note",
                  "<b>Sơ đồ luồng dữ liệu mức 1</b><br><br>"
                  "Mức 1 mở tiến trình 0 của Hình 12 thành tám tiến trình con và mười kho dữ liệu. "
                  "Mỗi kho dữ liệu ghi thẳng tên bảng thật trong thư mục <i>db/</i>, không phải tên "
                  "tượng trưng, nên đọc sơ đồ này là biết ngay tiến trình nào đọc ghi vào bảng nào.<br><br>"
                  "<b>Ký hiệu</b><br>"
                  "• Hình bo góc: tiến trình, đánh số theo mức (3.0, 4.0 …).<br>"
                  "• Hình mở một cạnh phải, màu cam: kho dữ liệu, đánh số D1 … D10.<br>"
                  "• Hình chữ nhật xanh dương / đỏ: tác nhân ngoài.<br>"
                  "• Tiến trình 4.0 và 5.0 màu tím là hai tiến trình có dùng AI.<br><br>"
                  "<b>Ba chỗ đáng chú ý</b><br>"
                  "• Tiến trình 5.0 không đọc thẳng bảng D4 mà đọc qua view đã che tên, tuổi, giới "
                  "tính, ảnh và tên công ty cũ. Việc che do quyền của cơ sở dữ liệu bảo đảm.<br>"
                  "• Không có luồng nào đi thẳng từ 5.0 (chấm điểm) sang 7.0 (phỏng vấn). Mọi hồ sơ "
                  "đều phải qua tiến trình 6.0, nơi con người rà soát và bấm quyết định — đúng với "
                  "nguyên tắc AI chỉ đề xuất, không tự loại ứng viên.<br>"
                  "• Kho D8 chỉ nhận ghi từ tiến trình 8.0 và chỉ cho quản trị hệ thống đọc; không "
                  "tiến trình nghiệp vụ nào sửa được nhật ký.",
                  1660, 1080, 320, 420,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=8;fontSize=10;"))
    return page("13. Sơ đồ luồng dữ liệu mức 1", "pg-dfd1", c)


# ============================================================
# Khung chung cho các trang phác thảo giao diện (trang 14, 15)
# ============================================================
WF = "rounded=0;whiteSpace=wrap;html=1;fontSize=11;fillColor=#FFFFFF;strokeColor=#B3B3B3;"
WF_HDR = "rounded=0;whiteSpace=wrap;html=1;fontSize=11;fillColor=#F0F0F0;strokeColor=#B3B3B3;fontStyle=1;"
WF_BTN = "rounded=1;whiteSpace=wrap;html=1;fontSize=11;fillColor=#DAE8FC;strokeColor=#6C8EBF;arcSize=30;"
WF_LBL = "text;html=1;fontSize=11;align=left;verticalAlign=middle;whiteSpace=wrap;"
WF_CELL = ("rounded=0;whiteSpace=wrap;html=1;fontSize=11;fillColor=#FFFFFF;strokeColor=#DDDDDD;"
           "align=left;spacingLeft=6;verticalAlign=middle;")


NAV_CV = ("Tin tuyển dụng &nbsp;&nbsp;|&nbsp;&nbsp; Ứng viên &nbsp;&nbsp;|&nbsp;&nbsp; "
          "Lịch phỏng vấn &nbsp;&nbsp;|&nbsp;&nbsp; Báo cáo")
NAV_UV = "Việc làm &nbsp;&nbsp;|&nbsp;&nbsp; Hồ sơ của tôi &nbsp;&nbsp;|&nbsp;&nbsp; Lịch phỏng vấn"


def wf_khung(c, crumb, tieu_de, mo_ta, h=900, nav=NAV_CV, nguoi="Nguyễn Văn A – Chuyên viên TD ▾"):
    c.append(node("frame", "", 40, 40, 1480, h,
                  "rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#333333;strokeWidth=2;"))
    c.append(node("topbar", "", 40, 40, 1480, 56, WF_HDR + "fillColor=#37474F;strokeColor=#37474F;"))
    c.append(node("logo", "CV Screening AI", 60, 55, 200, 26,
                  "text;html=1;fontSize=14;fontStyle=1;fontColor=#FFFFFF;align=left;verticalAlign=middle;"))
    c.append(node("nav", nav, 300, 55, 620, 26,
                  "text;html=1;fontSize=12;fontColor=#FFFFFF;align=left;verticalAlign=middle;"))
    c.append(node("user", nguoi, 1230, 55, 270, 26,
                  "text;html=1;fontSize=12;fontColor=#FFFFFF;align=right;verticalAlign=middle;"))
    c.append(node("crumb", crumb, 60, 106, 1000, 24, WF_LBL + "fontColor=#666666;"))
    c.append(node("h1", tieu_de, 60, 134, 900, 30,
                  "text;html=1;fontSize=17;fontStyle=1;align=left;verticalAlign=middle;"))
    c.append(node("meta", mo_ta, 60, 166, 900, 22, WF_LBL + "fontColor=#666666;"))


# ============================================================
# Trang 14 – Phác thảo giao diện: Khai báo tiêu chí và trọng số (UC-08)
# ============================================================
def p14_wf_tieu_chi():
    c = []
    wf_khung(c, "Tin tuyển dụng &gt; Lập trình viên Java (CNTT-2026-001) &gt; Tiêu chí sàng lọc",
             "Tiêu chí sàng lọc và trọng số – Lập trình viên Java",
             "Phòng CNTT • Đang đăng • 128 hồ sơ đã nộp")
    # Thẻ chuyển trang
    for i, (lab, on) in enumerate([("Thông tin tin", False), ("Tiêu chí", True), ("Ứng viên (128)", False)]):
        c.append(node(f"tab{i}", lab, 60 + i * 150, 200, 145, 34,
                      WF_HDR + ("fillColor=#FFFFFF;strokeColor=#6C8EBF;fontColor=#1565C0;" if on else "fontStyle=0;")))

    # Cảnh báo chấm lại
    c.append(node("canh_bao",
                  "⚠ Vị trí đã có 128 hồ sơ. Lưu thay đổi sẽ <b>chấm lại toàn bộ</b> hồ sơ theo bộ tiêu chí "
                  "mới; kết quả chấm cũ vẫn được giữ để tra lại.",
                  60, 248, 980, 40, BOX + C["decide"] + "align=left;spacingLeft=10;fontSize=11;"))

    # Bảng tiêu chí
    cols = [("Loại", 60, 120), ("Nội dung", 180, 330), ("Mức yêu cầu", 510, 170),
            ("Bắt buộc", 680, 90), ("Ghi chú", 770, 210), ("", 980, 60)]
    for name, x, w in cols:
        c.append(node(f"th{x}", name, x, 300, w, 34, WF_HDR))
    rows = [
        ("Kỹ năng", "Java", "—", "☑", "khớp cả “J2EE”, “Java SE”"),
        ("Kỹ năng", "Spring Boot", "—", "☑", ""),
        ("Kỹ năng", "Docker", "—", "☐", "ưu tiên"),
        ("Kỹ năng", "Kubernetes", "—", "☐", "ưu tiên"),
        ("Kinh nghiệm", "Số năm kinh nghiệm", "≥ 3 năm", "☑", ""),
        ("Học vấn", "Bậc học", "Đại học", "☑", ""),
        ("Ngoại ngữ", "Tiếng Anh", "Bậc 3 (≈ TOEIC 550)", "☐", "quy đổi theo bảng chứng chỉ"),
    ]
    mau = {"Kỹ năng": "#E8F0FE", "Kinh nghiệm": "#E8F5E9", "Học vấn": "#FFF8E1", "Ngoại ngữ": "#F3E5F5"}
    y = 334
    for i, (loai, nd, muc, bb, gc) in enumerate(rows):
        c.append(node(f"r{i}a", loai, 60, y, 120, 36, WF_CELL + f"fillColor={mau[loai]};"))
        c.append(node(f"r{i}b", nd, 180, y, 330, 36, WF_CELL))
        c.append(node(f"r{i}c", muc, 510, y, 170, 36, WF_CELL))
        c.append(node(f"r{i}d", bb, 680, y, 90, 36, WF_CELL + "align=center;fontSize=13;"))
        c.append(node(f"r{i}e", gc, 770, y, 210, 36, WF_CELL + "fontColor=#777777;"))
        c.append(node(f"r{i}f", "✕", 980, y, 60, 36, WF_CELL + "align=center;fontColor=#B85450;"))
        y += 36
    # Thêm tiêu chí
    c.append(node("them_loai", "Kỹ năng ▾", 60, y + 14, 120, 32, WF))
    c.append(node("them_tim", "🔍 Gõ tên kỹ năng… (tra danh mục + từ đồng nghĩa)", 190, y + 14, 420, 32, WF))
    c.append(node("them_btn", "+ Thêm tiêu chí", 620, y + 14, 140, 32, WF_BTN))
    c.append(node("goi_y",
                  "<b>Gợi ý khi gõ “golang”:</b> Go (tên chuẩn) • Gin (framework) — "
                  "không thấy kỹ năng cần tìm? <u>Đề xuất kỹ năng mới</u> (chờ quản trị viên duyệt, UC-19)",
                  60, y + 54, 980, 30, WF_LBL + "fontColor=#555555;"))

    # Bảng trọng số bên phải
    c.append(node("ts_khung", "", 1070, 248, 430, 420, WF + "fillColor=#FAFAFA;"))
    c.append(node("ts_tieu_de", "<b>Trọng số bốn thành phần</b>", 1085, 258, 400, 26, WF_LBL + "fontSize=13;"))
    thanh = [("Kỹ năng", 40, "#6C8EBF"), ("Kinh nghiệm", 30, "#82B366"),
             ("Học vấn", 20, "#D6B656"), ("Ngoại ngữ", 10, "#9673A6")]
    yy = 298
    for i, (ten, pt, mau_t) in enumerate(thanh):
        c.append(node(f"ts{i}l", ten, 1085, yy, 110, 28, WF_LBL))
        c.append(node(f"ts{i}r", "", 1195, yy + 10, 220, 8, "rounded=1;html=1;fillColor=#E0E0E0;strokeColor=none;"))
        c.append(node(f"ts{i}v", "", 1195, yy + 10, int(220 * pt / 50), 8,
                      f"rounded=1;html=1;fillColor={mau_t};strokeColor=none;"))
        c.append(node(f"ts{i}k", "", 1195 + int(220 * pt / 50) - 7, yy + 7, 14, 14,
                      f"ellipse;html=1;fillColor=#FFFFFF;strokeColor={mau_t};strokeWidth=2;"))
        c.append(node(f"ts{i}p", f"<b>{pt}%</b>", 1425, yy, 60, 28, WF_LBL + "align=right;"))
        yy += 44
    c.append(node("ts_tong", "Tổng: <b>100%</b> ✓", 1085, yy + 4, 400, 28,
                  WF_LBL + "fontColor=#2E7D32;fontSize=12;"))
    c.append(node("ts_loi",
                  "Khi tổng ≠ 100%: dòng này chuyển đỏ “Tổng 95% – cần đúng 100%” và nút Lưu bị khoá. "
                  "Cơ sở dữ liệu cũng kiểm lại bằng constraint trigger.",
                  1085, yy + 36, 400, 46, WF_LBL + "fontColor=#B85450;fontSize=10;"))
    c.append(node("ts_chia",
                  "Trong nhóm Kỹ năng: bắt buộc 70%, ưu tiên 30% (Bảng 9). Trọng số của nhóm chia đều cho "
                  "các tiêu chí trong nhóm khi lưu xuống <i>tieu_chi_sang_loc.trong_so</i>.",
                  1085, yy + 86, 400, 58, WF_LBL + "fontColor=#555555;fontSize=10;"))
    c.append(node("btn_luu", "Lưu và chấm lại", 1085, 610, 190, 36, WF_BTN + "fontStyle=1;"))
    c.append(node("btn_huy", "Huỷ thay đổi", 1290, 610, 150, 36, WF_BTN + C["plain"]))

    c.append(node("wf_note",
                  "<b>Ghi chú thiết kế (UC-08, Bảng 4b)</b><br>"
                  "• Ô tìm kỹ năng chỉ cho chọn từ danh mục, nên tiêu chí luôn trỏ đúng <i>ky_nang_id</i>; "
                  "khai trùng một kỹ năng bị chỉ mục duy nhất chặn.<br>"
                  "• Thanh trượt hiện tổng theo thời gian thực; tổng phải đúng 100% mới lưu được.<br>"
                  "• Cảnh báo chấm lại hiện trước khi lưu: trigger đưa mọi đơn đã chấm về “đang sàng lọc”, "
                  "kết quả cũ vẫn tra lại được.<br>"
                  "• Trọng số cũng là đặc trưng của mô hình xếp hạng, nên đổi trọng số thì cả cột công thức "
                  "lẫn cột gợi ý của mô hình đều xếp lại.",
                  60, 760, 1440, 110,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=6;fontSize=11;"))
    return page("14. Phác thảo giao diện: Khai báo tiêu chí và trọng số", "pg-wf-tieu-chi", c)


# ============================================================
# Trang 15 – Phác thảo giao diện: Chi tiết hồ sơ ứng viên (UC-10)
# ============================================================
def p15_wf_chi_tiet():
    c = []
    wf_khung(c, "Tin tuyển dụng &gt; Lập trình viên Java &gt; Bảng xếp hạng &gt; Vũ Thị G",
             "Vũ Thị G – Lập trình viên Java",
             "Nộp 08/10/2026 • Trạng thái: ⚑ Cần kiểm tra tay — không đọc được một mốc thời gian ở mục Kinh nghiệm")
    c.append(node("btn_cv", "Xem CV gốc", 1010, 140, 130, 34, WF_BTN))
    c.append(node("btn_moi", "Mời phỏng vấn", 1150, 140, 150, 34, WF_BTN + "fontStyle=1;"))
    c.append(node("btn_tbp", "Chuyển trưởng bộ phận", 1310, 140, 190, 34, WF_BTN))

    # Hai cách chấm đặt cạnh nhau
    c.append(node("ct_khung",
                  "<span style='font-size:11px;color:#555'>ĐIỂM THEO CÔNG THỨC (cột chính)</span><br>"
                  "<span style='font-size:30px'><b>73</b></span> / 100 &nbsp;&nbsp; hạng <b>6</b> / 96<br>"
                  "<span style='font-size:11px;color:#2E7D32'>Đạt mọi tiêu chí bắt buộc</span>",
                  60, 205, 460, 100, BOX + "fillColor=#FFF2CC;strokeColor=#D6B656;align=left;spacingLeft=14;fontSize=13;"))
    c.append(node("mh_khung",
                  "<span style='font-size:11px;color:#777'>GỢI Ý CỦA MÔ HÌNH XẾP HẠNG</span><br>"
                  "<span style='font-size:22px;color:#777'>hạng <b>9</b> / 96</span><br>"
                  "<span style='font-size:11px;color:#777'>Chỉ để đối chiếu — chuyên viên điều khiển cột công thức bằng trọng số</span>",
                  540, 205, 460, 100, BOX + "fillColor=#FAFAFA;strokeColor=#CCCCCC;align=left;spacingLeft=14;fontSize=12;"))

    # Bốn thành phần
    tp = [("Kỹ năng (40%)", 26.6, 40, "Khớp 2/2 kỹ năng bắt buộc, 0/2 ưu tiên. Thiếu: Docker, Kubernetes."),
          ("Kinh nghiệm (30%)", 30, 30, "3 năm, đạt yêu cầu 3 năm."),
          ("Học vấn (20%)", 16, 20, "Đại học, đạt yêu cầu."),
          ("Ngoại ngữ (10%)", 0, 10, "Không tìm thấy chứng chỉ trong CV.")]
    y = 325
    for i, (ten, d, tran, cau) in enumerate(tp):
        c.append(node(f"tp{i}t", f"<b>{ten}</b>", 60, y, 160, 26, WF_LBL))
        c.append(node(f"tp{i}r", "", 225, y + 9, 300, 10, "rounded=1;html=1;fillColor=#E0E0E0;strokeColor=none;"))
        if d:
            c.append(node(f"tp{i}v", "", 225, y + 9, int(300 * d / tran), 10,
                          "rounded=1;html=1;fillColor=#6C8EBF;strokeColor=none;"))
        c.append(node(f"tp{i}d", f"{d:g}".replace(".", ",") + f" / {tran}", 535, y, 70, 26, WF_LBL + "align=right;"))
        c.append(node(f"tp{i}c", cau, 620, y, 380, 26, WF_LBL + "fontColor=#555555;"))
        y += 34

    # Bảng kỹ năng chi tiết
    cols = [("Kỹ năng yêu cầu", 60, 200), ("Loại", 260, 100), ("Tìm thấy trong CV", 360, 230),
            ("Cách khớp", 590, 250), ("Mức khớp", 840, 80), ("Đóng góp", 920, 80)]
    for name, x, w in cols:
        c.append(node(f"kh{x}", name, x, 470, w, 32, WF_HDR))
    kn = [("Java", "Bắt buộc", "“Java 8, J2EE”", "Từ đồng nghĩa (J2EE → Java)", "0,9", "+12,6"),
          ("Spring Boot", "Bắt buộc", "“Spring Boot”", "Tên chuẩn", "1,0", "+14,0"),
          ("Docker", "Ưu tiên", "—", "<span style='color:#B85450'>Không có</span>", "0", "0"),
          ("Kubernetes", "Ưu tiên", "“OpenShift”", "Gần nghĩa nhưng cos 0,90 &lt; ngưỡng 0,921 → không tính",
           "0", "0")]
    y = 502
    for i, r in enumerate(kn):
        for j, (val, (_, x, w)) in enumerate(zip(r, cols)):
            c.append(node(f"k{i}_{j}", val, x, y, w, 34, WF_CELL + ("align=center;" if j >= 4 else "")))
        y += 34

    # Cột phải: thông tin trích xuất
    c.append(node("tx_khung", "", 1030, 205, 470, 470, WF + "fillColor=#FAFAFA;"))
    c.append(node("tx_txt",
                  "<b>Thông tin AI trích xuất</b> "
                  "<span style='color:#777;font-size:10px'>(độ tin cậy 0,62 – dưới ngưỡng 0,70)</span><br><br>"
                  "<b>Kỹ năng:</b> Java, J2EE, Spring Boot, SQL, Git, OpenShift<br>"
                  "<b>Kinh nghiệm:</b> 3 năm <span style='color:#B85450'>⚑ một mốc thời gian không đọc được</span><br>"
                  "<b>Học vấn:</b> Đại học – Công nghệ thông tin<br>"
                  "<b>Ngoại ngữ:</b> (không có)<br><br>"
                  "<span style='color:#555'>Nguồn: AI trích xuất, ứng viên đã xác nhận khi nộp.</span><br><br>"
                  "<b>Bổ sung / sửa</b> (lưu thành bản trích xuất mới, nguồn "
                  "<i>chuyen_vien_bo_sung</i>; hồ sơ được chấm lại):",
                  1045, 215, 440, 260,
                  "text;html=1;fontSize=11;align=left;verticalAlign=top;whiteSpace=wrap;"))
    c.append(node("tx_sua1", "Kinh nghiệm: 3 năm ▾", 1045, 490, 210, 30, WF))
    c.append(node("tx_sua2", "+ Thêm chứng chỉ", 1265, 490, 220, 30, WF))
    c.append(node("tx_luu", "Lưu bổ sung", 1045, 530, 140, 32, WF_BTN))
    c.append(node("tx_bao", "Báo sai kết quả", 1195, 530, 150, 32, WF_BTN + C["extern"]))
    c.append(node("tx_ghi",
                  "Bấm “Xem CV gốc” được ghi vào <i>audit.nhat_ky_truy_cap_cv</i> (ai xem, lúc nào).",
                  1045, 575, 440, 40, WF_LBL + "fontColor=#777777;fontSize=10;"))

    c.append(node("disclaimer",
                  "⚠ Điểm số và thứ hạng do hệ thống đề xuất, chỉ để tham khảo. Hệ thống không tự loại hồ sơ; "
                  "quyết định mời phỏng vấn hay không thuộc về chuyên viên tuyển dụng.",
                  60, 700, 1440, 40, BOX + C["note"] + "align=left;verticalAlign=middle;spacingLeft=10;fontSize=11;"))
    c.append(node("wf_note",
                  "<b>Ghi chú thiết kế (UC-10)</b><br>"
                  "• Mỗi con số trên màn hình đọc thẳng từ <i>ket_qua_cham_diem</i> và <i>chi_tiet_diem_ky_nang</i>; "
                  "câu giải thích ghép theo mẫu nên không lệch với điểm.<br>"
                  "• Cột “Cách khớp” cho thấy vì sao một kỹ năng được tính (tên chuẩn 1,0 • từ đồng nghĩa 0,9 • "
                  "ngữ nghĩa = cosine khi vượt ngưỡng 0,921) — chỗ dễ bị hỏi nhất khi chuyên viên không đồng ý với điểm.<br>"
                  "• Hồ sơ cần kiểm tra tay cho sửa ngay tại chỗ; bản sửa là bản trích xuất mới chứ không ghi đè bản của AI.<br>"
                  "• Điểm công thức đứng trước và nổi hơn gợi ý của mô hình, đúng quyết định ở mục 6.5.",
                  60, 755, 1440, 110,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=6;fontSize=11;"))
    return page("15. Phác thảo giao diện: Chi tiết hồ sơ ứng viên", "pg-wf-chi-tiet", c)


# ============================================================
# Trang 16 – Phác thảo giao diện: Kiểm tra thông tin trước khi nộp (UC-04, UC-05)
# ============================================================
def p16_wf_kiem_tra():
    c = []
    wf_khung(c, "Việc làm &gt; Lập trình viên Backend (Java/Spring Boot) &gt; Ứng tuyển",
             "Kiểm tra thông tin trước khi nộp – Lập trình viên Backend",
             "Hệ thống đã đọc CV của bạn. Hãy kiểm tra và sửa nếu có chỗ sai trước khi nộp.",
             nav=NAV_UV, nguoi="Phạm Thu Hà – Ứng viên ▾")
    # Các bước
    buoc = [("① Chọn CV ✓", "#D5E8D4"), ("② Kiểm tra thông tin", "#DAE8FC"), ("③ Nộp hồ sơ", "#F5F5F5")]
    for i, (lab, mau) in enumerate(buoc):
        c.append(node(f"b{i}", lab, 60 + i * 250, 200, 200, 32,
                      f"rounded=1;whiteSpace=wrap;html=1;fontSize=11;arcSize=40;fillColor={mau};strokeColor=#999999;"))
        if i < 2:
            c.append(node(f"bm{i}", "›", 265 + i * 250, 200, 40, 32,
                          "text;html=1;fontSize=18;align=center;verticalAlign=middle;fontColor=#999999;"))

    # Trái: CV gốc
    c.append(node("cv_khung", "", 60, 250, 420, 480, WF + "fillColor=#FAFAFA;"))
    c.append(node("cv_tieu_de", "<b>CV của bạn</b> &nbsp;<span style='color:#777'>cv_pham_thu_ha.pdf • 2 trang</span>",
                  75, 258, 390, 26, WF_LBL))
    for i in range(14):
        w = [360, 300, 340, 220, 360, 330, 280, 360, 310, 200, 350, 300, 340, 260][i]
        mau = "#FFF2CC" if i in (3, 7) else "#E0E0E0"
        c.append(node(f"cv_dong{i}", "", 80, 300 + i * 28, w, 10,
                      f"rounded=1;html=1;fillColor={mau};strokeColor=none;"))
    c.append(node("cv_chu", "Vùng tô vàng = chỗ hệ thống đọc ra thông tin bên phải. "
                  "Bấm một trường bên phải để xem nó lấy từ đâu trong CV.",
                  75, 690, 390, 34, WF_LBL + "fontColor=#777777;fontSize=10;"))

    # Phải: thông tin trích xuất
    X = 500
    c.append(node("tt_khung", "", X, 250, 600, 480, WF))
    c.append(node("tt_kn_t", "<b>Kỹ năng</b> <span style='color:#777;font-size:10px'>(chọn từ danh mục)</span>",
                  X + 15, 260, 400, 24, WF_LBL))
    chip = "rounded=1;whiteSpace=wrap;html=1;fontSize=11;arcSize=50;"
    kns = [("Java ✕", "#DAE8FC"), ("Spring Boot ✕", "#DAE8FC"), ("PostgreSQL ✕", "#DAE8FC"),
           ("Git ✕", "#DAE8FC"), ("Redis ✕  <i>bạn thêm</i>", "#D5E8D4"), ("+ Thêm kỹ năng", "#FFFFFF")]
    xx = X + 15
    for i, (lab, mau) in enumerate(kns):
        w = 22 + 6 * len(lab.replace("<i>", "").replace("</i>", ""))
        c.append(node(f"chip{i}", lab, xx, 290, w, 28, chip + f"fillColor={mau};strokeColor=#6C8EBF;"))
        xx += w + 8
    c.append(node("tt_kng_t", "<b>Kinh nghiệm</b>", X + 15, 332, 300, 24, WF_LBL))
    c.append(node("kng1", "Lập trình viên Java • Công ty phần mềm (đã che khi chấm) • 03/2022 – nay",
                  X + 15, 360, 570, 30, WF + "align=left;spacingLeft=8;"))
    c.append(node("kng2", "⚠ Thực tập sinh • 06/2021 – <b>?</b> &nbsp; <span style='color:#B85450'>"
                  "Không đọc được ngày kết thúc — bạn nhập giúp:</span> [ __ / ____ ]",
                  X + 15, 396, 570, 30, WF + "align=left;spacingLeft=8;fillColor=#FFF2CC;strokeColor=#D6B656;"))
    c.append(node("tt_hv_t", "<b>Học vấn</b>", X + 15, 438, 300, 24, WF_LBL))
    c.append(node("hv1", "Đại học • Công nghệ thông tin • 2021", X + 15, 466, 570, 30,
                  WF + "align=left;spacingLeft=8;"))
    c.append(node("tt_nn_t", "<b>Ngoại ngữ</b>", X + 15, 508, 300, 24, WF_LBL))
    c.append(node("nn1", "Tiếng Anh • TOEIC 720 &nbsp; ▾", X + 15, 536, 280, 30, WF + "align=left;spacingLeft=8;"))
    c.append(node("tt_rieng",
                  "🔒 Họ tên, ngày sinh, giới tính, ảnh và tên công ty cũ <b>không được dùng</b> khi chấm "
                  "hồ sơ. Chuyên viên tuyển dụng chỉ thấy chúng khi mở hồ sơ của bạn.",
                  X + 15, 580, 570, 44, WF_LBL + "fontColor=#555555;fontSize=10;"))
    c.append(node("tt_ban_moi",
                  "Chỗ bạn sửa được lưu thành bản mới (nguồn <i>ung_vien_sua</i>); bản hệ thống đọc vẫn "
                  "được giữ để cải thiện bộ đọc CV.",
                  X + 15, 628, 570, 36, WF_LBL + "fontColor=#555555;fontSize=10;"))
    c.append(node("btn_lai", "‹ Chọn CV khác", X + 15, 680, 150, 36, WF_BTN + C["plain"]))
    c.append(node("btn_nop", "Nộp hồ sơ", X + 435, 680, 150, 36, WF_BTN + "fontStyle=1;"))

    # Phải cùng: tiêu chí công khai
    c.append(node("tc_khung", "", 1120, 250, 380, 480, WF + "fillColor=#FAFAFA;"))
    c.append(node("tc_txt",
                  "<b>Tiêu chí của vị trí</b><br>"
                  "<span style='color:#777;font-size:10px'>Nhà tuyển dụng công bố cho mọi ứng viên</span><br><br>"
                  "<b>Bắt buộc</b><br>• Java &nbsp;• Spring Boot<br>• Từ 3 năm kinh nghiệm<br>• Tốt nghiệp đại học<br><br>"
                  "<b>Ưu tiên</b><br>• Docker &nbsp;• Kubernetes<br>• Tiếng Anh bậc 3<br><br>"
                  "<span style='color:#555;font-size:10px'>Thiếu tiêu chí bắt buộc vẫn nộp được; hồ sơ "
                  "<b>không</b> bị hệ thống tự loại — chuyên viên tuyển dụng xem và quyết định.</span>",
                  1135, 262, 355, 400,
                  "text;html=1;fontSize=11;align=left;verticalAlign=top;whiteSpace=wrap;"))

    c.append(node("wf_note",
                  "<b>Ghi chú thiết kế (UC-04, UC-05 — Bảng 4a)</b><br>"
                  "• Trường đọc không chắc được tô vàng và hỏi thẳng ứng viên, thay vì đoán; bớt được hồ sơ “cần kiểm tra tay”.<br>"
                  "• Kỹ năng chỉ thêm được từ danh mục, nên chỗ ứng viên sửa vẫn khớp được với tiêu chí.<br>"
                  "• Hiện tiêu chí công khai của tin (RLS <i>tc_cong_khai</i>) để ứng viên tự đối chiếu trước khi nộp.<br>"
                  "• Nói rõ thông tin nào không dùng để chấm và rằng hệ thống không tự loại hồ sơ.",
                  60, 750, 1440, 110,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=6;fontSize=11;"))
    return page("16. Phác thảo giao diện: Kiểm tra thông tin trước khi nộp", "pg-wf-kiem-tra", c)


# ============================================================
# Trang 17 – Phác thảo giao diện: Hồ sơ của tôi (UC-05, UC-06)
# ============================================================
def p17_wf_ho_so_cua_toi():
    c = []
    wf_khung(c, "Hồ sơ của tôi", "Hồ sơ của tôi", "3 đơn ứng tuyển • 1 lời mời phỏng vấn đang chờ bạn xác nhận",
             nav=NAV_UV, nguoi="Phạm Thu Hà – Ứng viên ▾")
    cols = [("Vị trí", 60, 330), ("Ngày nộp", 390, 110), ("Trạng thái", 500, 200), ("Thao tác", 700, 160)]
    for name, x, w in cols:
        c.append(node(f"th{x}", name, x, 205, w, 34, WF_HDR))
    rows = [("Lập trình viên Backend (Java/Spring Boot)", "08/10/2026", "● Đang xem xét", "#FFF2CC", "Xem • Rút hồ sơ", True),
            ("Kỹ sư DevOps", "01/10/2026", "● Mời phỏng vấn", "#D5E8D4", "Xác nhận lịch", False),
            ("Lập trình viên Frontend", "15/09/2026", "● Chưa phù hợp lần này", "#F5F5F5", "Xem", False)]
    y = 239
    for i, (vt, ngay, tt, mau, tao, chon) in enumerate(rows):
        nen = "fillColor=#EEF4FF;" if chon else ""
        c.append(node(f"r{i}a", vt, 60, y, 330, 44, WF_CELL + nen + ("fontStyle=1;" if chon else "")))
        c.append(node(f"r{i}b", ngay, 390, y, 110, 44, WF_CELL + nen))
        c.append(node(f"r{i}c", tt, 500, y, 200, 44, WF_CELL + f"fillColor={mau};"))
        c.append(node(f"r{i}d", tao, 700, y, 160, 44, WF_CELL + nen + "fontColor=#1565C0;"))
        y += 44

    # Chi tiết đơn đang chọn
    c.append(node("ct_khung", "", 60, 390, 800, 340, WF + "fillColor=#FAFAFA;"))
    c.append(node("ct_tieu_de", "<b>Lập trình viên Backend (Java/Spring Boot)</b>", 75, 400, 600, 26, WF_LBL + "fontSize=13;"))
    moc = [("Đã nộp", "08/10", True), ("Đang xem xét", "08/10", True), ("Phỏng vấn", "", False),
           ("Kết quả", "", False)]
    for i, (ten, ngay, xong) in enumerate(moc):
        x = 90 + i * 190
        c.append(node(f"m{i}", "✓" if xong else "", x, 440, 28, 28,
                      "ellipse;html=1;fontSize=12;fontColor=#FFFFFF;"
                      + ("fillColor=#82B366;strokeColor=#82B366;" if xong else "fillColor=#FFFFFF;strokeColor=#B3B3B3;")))
        c.append(node(f"ml{i}", f"{ten}<br><span style='color:#777;font-size:10px'>{ngay}</span>",
                      x - 40, 472, 110, 34, "text;html=1;fontSize=11;align=center;verticalAlign=top;"))
        if i < 3:
            c.append(node(f"mn{i}", "", x + 34, 453, 150, 2,
                          "html=1;fillColor=" + ("#82B366" if xong and moc[i + 1][2] else "#CCCCCC") + ";strokeColor=none;"))
    c.append(node("kn_txt",
                  "<b>So khớp kỹ năng với tiêu chí của tin</b><br>"
                  "<span style='color:#2E7D32'>✓ Đã có:</span> Java, PostgreSQL, Spring Boot<br>"
                  "<span style='color:#B85450'>✕ Còn thiếu:</span> Docker<br><br>"
                  "<span style='color:#555;font-size:10px'>Đây là so khớp tự động giữa CV của bạn và tiêu chí công khai, "
                  "<b>không phải điểm đánh giá</b>. Quyết định mời phỏng vấn do chuyên viên tuyển dụng đưa ra. "
                  "Cập nhật CV sẽ được so khớp lại.</span>",
                  75, 515, 770, 120, "text;html=1;fontSize=11;align=left;verticalAlign=top;whiteSpace=wrap;"))
    c.append(node("btn_cv", "Cập nhật CV", 75, 680, 140, 34, WF_BTN))
    c.append(node("btn_rut", "Rút hồ sơ", 225, 680, 120, 34, WF_BTN + C["extern"]))

    # Phải: lời mời phỏng vấn + bảng nhãn trạng thái
    c.append(node("moi", "<b>Lời mời phỏng vấn — Kỹ sư DevOps</b><br><br>"
                  "14:00, Thứ Năm 16/10/2026 • Trực tuyến<br>"
                  "<span style='color:#777;font-size:10px'>Vui lòng xác nhận trước 14/10</span>",
                  880, 205, 620, 100, BOX + C["process"] + "align=left;verticalAlign=top;spacingLeft=12;spacingTop=8;fontSize=11;"))
    c.append(node("moi_ok", "Xác nhận tham gia", 1180, 260, 150, 32, WF_BTN + "fontStyle=1;"))
    c.append(node("moi_doi", "Xin đổi lịch", 1340, 260, 140, 32, WF_BTN + C["plain"]))
    c.append(node("bang_t", "<b>Nhãn trạng thái ứng viên nhìn thấy</b>", 880, 325, 620, 26, WF_LBL))
    anh_xa = [("Đã nộp", "moi_nop"), ("Đang xem xét", "dang_sang_loc, da_cham_diem, can_kiem_tra_tay"),
              ("Mời phỏng vấn", "vao_vong_phong_van"), ("Đã phỏng vấn", "da_phong_van"),
              ("Trúng tuyển", "trung_tuyen"), ("Chưa phù hợp lần này", "khong_trung_tuyen"),
              ("Đã rút / đã từ chối / hết hạn phản hồi", "rut_ho_so, ung_vien_tu_choi, khong_phan_hoi")]
    yy = 355
    c.append(node("ax_h1", "Ứng viên thấy", 880, yy, 240, 28, WF_HDR))
    c.append(node("ax_h2", "Trạng thái trong hệ thống (Hình 10)", 1120, yy, 380, 28, WF_HDR))
    yy += 28
    for i, (a, b) in enumerate(anh_xa):
        c.append(node(f"ax{i}a", a, 880, yy, 240, 30, WF_CELL))
        c.append(node(f"ax{i}b", f"<span style='font-family:monospace;font-size:10px'>{b}</span>", 1120, yy, 380, 30, WF_CELL))
        yy += 30
    c.append(node("ax_note", "Ba trạng thái nội bộ của bước sàng lọc gộp thành “Đang xem xét”: ứng viên không cần biết hồ sơ "
                  "đang chờ máy hay chờ người, và cờ “cần kiểm tra tay” không bị hiểu là bị đánh giá thấp.",
                  880, yy + 6, 620, 46, WF_LBL + "fontColor=#555555;fontSize=10;"))

    c.append(node("wf_note",
                  "<b>Ghi chú thiết kế (UC-05, UC-06)</b><br>"
                  "• Không hiện điểm, thứ hạng hay số người ứng tuyển — chỉ kỹ năng khớp / còn thiếu. Chặn ở CSDL: ứng viên đọc "
                  "<i>v_ket_qua_cua_toi</i>, không đọc được cột điểm (phép thử phân quyền 15).<br>"
                  "• “Chưa phù hợp lần này” chỉ xuất hiện sau khi con người quyết định; hệ thống không có đường nào tự đưa đơn sang trạng thái này.<br>"
                  "• Rút hồ sơ là trạng thái kết thúc nhưng không khoá: ứng viên vẫn nộp lại được vị trí đó sau này.",
                  60, 750, 1440, 100,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=10;spacingTop=6;fontSize=11;"))
    return page("17. Phác thảo giao diện: Hồ sơ của tôi", "pg-wf-ho-so-cua-toi", c)



# ============================================================
# Trang 18 – Sơ đồ lớp (UML) của miền nghiệp vụ
# ============================================================
def lop(nid, ten, thuoc_tinh, thao_tac, x, y, w=300, color=C["plain"], khuon=None):
    """Lớp UML ba ngăn: tên (kèm khuôn mẫu «…» nếu có) / thuộc tính / thao tác."""
    dau = (f"<font style='font-size:10px'>«{khuon}»</font><br>" if khuon else "") + f"<b>{ten}</b>"
    nhan = (f"<div style='text-align:center'>{dau}</div><hr size='1'>" + "<br>".join(thuoc_tinh)
            + "<hr size='1'>" + "<br>".join(thao_tac))
    h = 30 + (14 if khuon else 0) + 15 * (len(thuoc_tinh) + len(thao_tac)) + 22
    return node(nid, nhan, x, y, w, h,
                "rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=8;spacingTop=4;"
                "fontSize=11;" + color)


LOP = [
    ("c_vaitro", "VaiTro", ["- ma_vai_tro: text", "- ten_vai_tro: text"], ["+ quyen_cua(): Quyen[*]"],
     40, 40, C["actor"]),
    ("c_nguoidung", "NguoiDung", ["- nguoi_dung_id: uuid", "- ho_ten: text", "- email: citext",
                                  "- trang_thai: e_trang_thai_tai_khoan", "- nguon_tai_khoan: e_nguon_tai_khoan",
                                  "- ngay_xac_minh_email: timestamptz"],
     ["+ dang_nhap(email, mat_khau)", "+ dat_mat_khau_bang_ma(ma)", "+ xac_minh_email(ma)"], 40, 220, C["actor"]),
    ("c_ungvien", "UngVien", ["- ung_vien_id: uuid", "- ngay_het_han_luu: date"],
     ["+ nop_don(vi_tri, cv, nguon)", "+ rut_ho_so(don)", "+ xac_nhan_lich(lich)", "+ xin_doi_lich(lich, ly_do)",
      "+ nhan_viec(don)", "+ xoa_du_lieu_cua_toi()"], 40, 560, C["actor"]),
    ("c_hosocv", "HoSoCV", ["- cv_id: uuid", "- dinh_dang: e_dinh_dang_cv", "- ma_bam_tep: bytea",
                            "- trang_thai_boc_tach: e_trang_thai_boc_tach", "- phien_ban: int"],
     ["+ boc_tach(): ThongTinTrichXuat"], 40, 860, C["data"]),
    ("c_trichxuat", "ThongTinTrichXuat", ["- do_tin_cay: numeric", "- can_kiem_tra_tay: bool",
                                          "- la_ban_moi_nhat: bool", "- nguon: e_nguon_trich_xuat",
                                          "- sua_tu: ThongTinTrichXuat [0..1]"],
     ["+ danh_dau_kiem_tra_tay(ly_do)", "+ sua(noi_dung, nguoi_sua): ThongTinTrichXuat"], 40, 1130, C["data"]),
    ("c_phongban", "PhongBan", ["- ma_phong_ban: text", "- ten_phong_ban: text"], [], 440, 40, C["plain"]),
    ("c_vitri", "ViTriTuyenDung", ["- ma_vi_tri: text", "- tieu_de: text", "- trang_thai: e_trang_thai_vi_tri",
                                   "- so_luong_can_tuyen: int", "- han_nop_ho_so: date"],
     ["+ khai_tieu_chi(ds: TieuChiSangLoc[1..*])", "+ gui_duyet()", "+ duyet(dong_y, ly_do)", "+ tam_dung()",
      "+ dong()"], 440, 200, C["process"]),
    ("c_don", "DonUngTuyen", ["- don_id: uuid", "- trang_thai: e_trang_thai_don", "- nguon_ung_tuyen: e_nguon_ung_tuyen",
                              "- ngay_nop: timestamptz", "- ngay_vao_phong_van: timestamptz"],
     ["+ chuyen_trang_thai(den, gui_thu)", "+ cham_lai()", "+ dat_lich(lich): LichPhongVan"], 440, 560, C["process"]),
    ("c_ketqua", "KetQuaChamDiem", ["- nguon_cham: cong_thuc | mo_hinh", "- diem_tong: numeric", "- thu_hang: int",
                                    "- dat_tieu_chi_bat_buoc: bool", "- giai_thich: text", "- la_ban_moi_nhat: bool"],
     ["+ bao_sai(loai_loi, mo_ta)"], 440, 880, C["ai"]),
    ("c_tieuchi", "TieuChiSangLoc", ["- loai_tieu_chi: ky_nang | kinh_nghiem | hoc_van | ngoai_ngu",
                                     "- bat_buoc: bool", "- trong_so: numeric", "- muc_yeu_cau: numeric"],
     [], 860, 200, C["process"]),
    ("c_quyetdinh", "QuyetDinhTuyenDung", ["- ket_qua: e_ket_qua_tuyen_dung", "- ly_do: text",
                                           "- diem_ho_so: numeric", "- diem_phong_van: numeric",
                                           "- muc_luong_de_xuat: int", "- ung_vien_phan_hoi: text"],
     ["+ ra_quyet_dinh(ket_qua, ly_do, gui_thu)", "+ chot_du_phong(ket_qua, ly_do)"], 860, 470, C["decide"]),
    ("c_lich", "LichPhongVan", ["- vong_phong_van: int", "- thoi_gian_bat_dau: timestamptz",
                                "- hinh_thuc: e_hinh_thuc_phong_van", "- trang_thai: e_trang_thai_lich",
                                "- lan_moi: int"],
     ["+ gui_thu_moi()", "+ doi_lich(gio, dia_diem)", "+ danh_dau_xong()", "+ huy()"], 860, 760, C["process"]),
    ("c_danhgia", "DanhGiaPhongVan", ["- diem_chuyen_mon: int", "- diem_thai_do: int", "- diem_giao_tiep: int",
                                      "- nhan_xet: text", "- de_xuat: e_de_xuat_phong_van"], [], 860, 1080,
     C["process"]),
]


def p18_so_do_lop():
    c = [lop(nid, ten, tt, ta, x, y, color=col) for nid, ten, tt, ta, x, y, col in LOP]
    c.append(lop("c_ai", "DichVuSangLocCV", ["- mo_hinh_dang_dung: PhienBanMoHinh"],
                 ["+ trich_xuat(cv: HoSoCV): ThongTinTrichXuat", "+ cham_diem(don: DonUngTuyen): KetQuaChamDiem[2]",
                  "+ xep_hang(vi_tri: ViTriTuyenDung)", "+ sinh_giai_thich(ket_qua)"],
                 440, 1150, w=330, color=C["ai"], khuon="control"))
    lk = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;fontSize=10;endArrow=none;strokeColor=#555555;"
          "labelBackgroundColor=#FFFFFF;")
    hop = lk + "startArrow=diamondThin;startFill=1;startSize=14;"        # quan hệ hợp thành (đầu nguồn là tổng thể)
    phu = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;fontSize=10;dashed=1;endArrow=open;endFill=0;"
           "strokeColor=#9673a6;labelBackgroundColor=#FFFFFF;")
    for i, (a, b, nhan, kieu, them, diem) in enumerate([
        ("c_vaitro", "c_nguoidung", "* — *<br>gán (phạm vi phòng ban, hiệu lực)", lk, "", None),
        ("c_nguoidung", "c_ungvien", "1 — 0..1", lk, "", None),
        ("c_ungvien", "c_hosocv", "1 — 0..*", hop, "", None),
        ("c_hosocv", "c_trichxuat", "1 — 1..* (phiên bản)", hop, "", None),
        ("c_phongban", "c_vitri", "1 — 0..*", lk, "", None),
        ("c_vitri", "c_tieuchi", "1 — 1..*<br>(tổng trọng số 100%)", hop, "", None),
        ("c_vitri", "c_don", "1 — 0..*", lk, "", None),
        ("c_ungvien", "c_don", "1 — 0..*", lk, "exitX=1;exitY=0.3;entryX=0;entryY=0.3;", None),
        ("c_don", "c_hosocv", "0..* — 1<br>nộp bằng", lk, "exitX=0;exitY=0.85;entryX=1;entryY=0.3;", None),
        ("c_don", "c_ketqua", "1 — 0..*<br>(mỗi nguồn một bản mới nhất)", hop, "", None),
        ("c_don", "c_quyetdinh", "1 — 0..1", hop, "exitX=1;exitY=0.25;entryX=0;entryY=0.5;", None),
        ("c_don", "c_lich", "1 — 0..5 (vòng)", hop, "exitX=1;exitY=0.85;entryX=0;entryY=0.3;", None),
        ("c_lich", "c_danhgia", "1 — 0..*", hop, "", None),
        # Đi vòng phía trên (khe giữa cột lớp và ô ghi chú) để không cắt ngang lớp nào.
        ("c_lich", "c_nguoidung", "0..* — 1..* người phỏng vấn", lk,
         "exitX=1;exitY=0.5;entryX=0.85;entryY=0;", [(1200, 853), (1200, 175), (295, 175)]),
        ("c_ai", "c_trichxuat", "«tạo»", phu, "exitX=0;exitY=0.5;entryX=1;entryY=0.5;", None),
        ("c_ai", "c_ketqua", "«tạo»", phu, "exitX=0.5;exitY=0;entryX=0.5;entryY=1;", None),
    ], 1):
        c.append(edge(f"cl{i}", a, b, nhan, kieu + them, points=diem))
    c.append(node("cl_note",
                  "<b>Ghi chú</b><br>• Sơ đồ lớp của miền nghiệp vụ, rút từ lược đồ vật lý (<i>db/models</i>): thuộc tính "
                  "là cột thật, kiểu là kiểu PostgreSQL / ENUM thật; thao tác là chức năng thật của API hoặc hàm, "
                  "trigger trong cơ sở dữ liệu.<br>• Kim cương đặc: quan hệ hợp thành — xoá tổng thể thì xoá phần "
                  "(khoá ngoại ON DELETE CASCADE).<br>• Lớp «control» <i>DichVuSangLocCV</i> là worker AI: chỉ tạo "
                  "<i>ThongTinTrichXuat</i> và <i>KetQuaChamDiem</i>, không có thao tác nào đổi đơn sang "
                  "<i>khong_trung_tuyen</i> — AI chỉ đề xuất điểm và thứ hạng.<br>• Bỏ bớt để sơ đồ đọc được: bảng "
                  "danh mục (kỹ năng, bậc học, ngôn ngữ), thư và mã xác thực, lô nhập CV, nhật ký — xem ERD (trang 4).",
                  1240, 40, 330, 330,
                  BOX + C["note"] + "align=left;verticalAlign=top;spacingLeft=8;spacingTop=6;fontSize=11;"))
    return page("18. Sơ đồ lớp", "pg-class", c)

def main():
    pages = [p1_quy_trinh(), p2_use_case(), p3_kien_truc(), p4_erd(),
             p5_sequence(), p6_activity(), p7_wireframe(), p8_phan_quyen(),
             p9_luong_chay(), p10_trang_thai_don(), p11_trang_thai_phu(),
             p12_dfd_muc0(), p13_dfd_muc1(), p14_wf_tieu_chi(), p15_wf_chi_tiet(),
             p16_wf_kiem_tra(), p17_wf_ho_so_cua_toi(), p18_so_do_lop()]
    xml = mxfile(pages)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(xml)
    print(f"Đã ghi {OUT} ({len(xml):,} ký tự, {len(pages)} trang)")


if __name__ == "__main__":
    main()
