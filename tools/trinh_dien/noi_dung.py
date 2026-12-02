"""Nội dung bộ dữ liệu trình diễn: tài khoản nội bộ, tin tuyển dụng (JD) của một công ty phần mềm giả định.

Mọi người và công ty trong bộ này là HƯ CẤU. Không đưa CV thật của người thật vào đây (Luật Bảo vệ dữ liệu cá nhân 2025).
Ứng viên và CV ở ``ung_vien.py``; mẫu trình bày CV ở ``mau_cv.py``; nạp vào hệ thống bằng ``nap.py``.
"""
from __future__ import annotations

MAT_KHAU = "MatKhau@123"   # mật khẩu chung của mọi tài khoản trình diễn — KHÔNG dùng ở hệ thống thật

# (họ tên, email, phòng ban của người đó, [(vai trò, phạm vi phòng ban), ...])
NHAN_VIEN = [
    ("Nguyễn Văn Quản", "quantri@congty.vn", "NHAN_SU", [("quan_tri", None)]),
    # Chuyên viên tuyển dụng ở phòng Nhân sự, tuyển cho cả công ty: mỗi vai trò chỉ gán một lần
    # (khoá chính nguoi_dung_id, vai_tro_id), phạm vi NULL = mọi phòng ban (core.pham_vi_mang()).
    ("Trần Thị Tuyển", "cvtuyendung@congty.vn", "NHAN_SU", [("tuyen_dung", None)]),
    ("Lê Minh Trưởng", "truongbp.cntt@congty.vn", "CNTT", [("truong_bo_phan", "CNTT")]),
    ("Vũ Thị Kim Ngân", "truongbp.kinhdoanh@congty.vn", "KINH_DOANH", [("truong_bo_phan", "KINH_DOANH")]),
    ("Đặng Văn Toàn", "truongbp.ketoan@congty.vn", "KE_TOAN", [("truong_bo_phan", "KE_TOAN")]),
]
TRUONG_BO_PHAN = {"CNTT": "truongbp.cntt@congty.vn", "KINH_DOANH": "truongbp.kinhdoanh@congty.vn",
                  "KE_TOAN": "truongbp.ketoan@congty.vn"}

_QUYEN_LOI_CHUNG = """- Lương tháng 13 và thưởng theo kết quả kinh doanh hai lần mỗi năm; xét tăng lương mỗi năm một lần.
- Đóng bảo hiểm xã hội, y tế, thất nghiệp trên toàn bộ lương; thêm gói bảo hiểm sức khoẻ cho bản thân và người thân.
- 15 ngày phép mỗi năm, làm việc từ thứ Hai đến thứ Sáu; làm từ xa 2 ngày mỗi tuần sau thời gian thử việc.
- Ngân sách học tập 10 triệu đồng mỗi năm (khoá học, chứng chỉ, sách); hỗ trợ lệ phí thi chứng chỉ.
- Khám sức khoẻ định kỳ, du lịch công ty hằng năm, câu lạc bộ thể thao."""

# Trọng số (kỹ năng, kinh nghiệm, học vấn, ngoại ngữ) theo phần trăm — giao diện chia đều cho từng tiêu chí
# trong nhóm như màn hình khai tiêu chí (Hình 14).
TIN = [
    dict(
        khoa="be", phong_ban="CNTT", trang_thai="dang_dang", dang_truoc=24, han_sau=20,
        tieu_de="Lập trình viên Backend (Java/Spring Boot)",
        so_luong=2, luong=(25, 40), dia_diem="Cầu Giấy, Hà Nội (hybrid, 3 ngày ở văn phòng)",
        mo_ta="""Tham gia đội phát triển nền tảng quản lý bán hàng đa kênh của công ty, phục vụ hơn 3.000 cửa hàng bán lẻ trên cả nước.

- Thiết kế, phát triển và bảo trì các dịch vụ backend bằng Java / Spring Boot theo kiến trúc microservices.
- Xây dựng API cho ứng dụng web, ứng dụng di động và các đối tác tích hợp (thanh toán, vận chuyển, hoá đơn điện tử).
- Tối ưu truy vấn và mô hình dữ liệu trên PostgreSQL; xử lý sự kiện bất đồng bộ bằng Kafka.
- Viết unit test, tham gia review code, cùng đội DevOps đưa dịch vụ lên môi trường Kubernetes.
- Phối hợp với BA, QA và đội sản phẩm để làm rõ yêu cầu, ước lượng và chia nhỏ công việc theo sprint.""",
        yeu_cau="""- Tốt nghiệp đại học chuyên ngành Công nghệ thông tin, Khoa học máy tính hoặc tương đương.
- Từ 3 năm kinh nghiệm phát triển backend bằng Java, nắm chắc Spring Boot, Spring Data JPA.
- Hiểu sâu về thiết kế RESTful API, transaction, xử lý đồng thời; có kinh nghiệm với PostgreSQL hoặc MySQL.
- Ưu tiên ứng viên đã làm việc với Kafka, Redis, Docker và hệ thống microservices quy mô lớn.
- Đọc hiểu tài liệu kỹ thuật tiếng Anh; ưu tiên có TOEIC 600 trở lên hoặc tương đương.""",
        quyen_loi=_QUYEN_LOI_CHUNG,
        tieu_chi=dict(kn_bb=["Java", "Spring Boot"],
                      kn_ut=["PostgreSQL", "Kafka", "Redis", "Docker", "Microservices"],
                      nam=(3, True), hoc=("dai_hoc", True), nn=("en", False, "Đọc hiểu tài liệu kỹ thuật"),
                      ts=(40, 30, 20, 10))),
    dict(
        khoa="fe", phong_ban="CNTT", trang_thai="dang_dang", dang_truoc=19, han_sau=25,
        tieu_de="Lập trình viên Frontend (ReactJS/TypeScript)",
        so_luong=1, luong=(20, 32), dia_diem="Cầu Giấy, Hà Nội (hybrid)",
        mo_ta="""Phát triển giao diện cho bộ sản phẩm quản trị bán hàng và ứng dụng web dành cho khách hàng cuối.

- Xây dựng tính năng mới bằng ReactJS, TypeScript và Next.js, bám sát thiết kế trên Figma.
- Quản lý trạng thái bằng Redux Toolkit / React Query; tối ưu tốc độ tải trang và trải nghiệm trên thiết bị di động.
- Viết unit test, tham gia review code và xây dựng thư viện component dùng chung cho nhiều sản phẩm.
- Làm việc trực tiếp với designer và backend để thống nhất API, xử lý lỗi và hoàn thiện sản phẩm.""",
        yeu_cau="""- Từ 2 năm kinh nghiệm phát triển frontend với ReactJS và TypeScript.
- Thành thạo HTML, CSS, responsive design; hiểu cơ chế render và tối ưu hiệu năng của React.
- Có kinh nghiệm với Next.js, Redux Toolkit hoặc Tailwind CSS là lợi thế.
- Có thói quen viết unit test; biết sử dụng Git và quy trình làm việc theo Agile/Scrum.
- Ưu tiên ứng viên tốt nghiệp đại học chuyên ngành CNTT, đọc hiểu tốt tài liệu tiếng Anh.""",
        quyen_loi=_QUYEN_LOI_CHUNG,
        tieu_chi=dict(kn_bb=["ReactJS", "TypeScript"],
                      kn_ut=["Next.js", "Redux Toolkit", "Tailwind CSS", "Unit Test", "Responsive Design"],
                      nam=(2, True), hoc=("dai_hoc", False), nn=("en", False, "Đọc hiểu tài liệu"),
                      ts=(50, 25, 10, 15))),
    dict(
        khoa="de", phong_ban="CNTT", trang_thai="dang_dang", dang_truoc=16, han_sau=28,
        tieu_de="Kỹ sư dữ liệu (Data Engineer)",
        so_luong=1, luong=(28, 45), dia_diem="Cầu Giấy, Hà Nội (hybrid)",
        mo_ta="""Xây dựng nền tảng dữ liệu tập trung cho toàn công ty, phục vụ báo cáo vận hành, phân tích khách hàng và các mô hình gợi ý sản phẩm.

- Thiết kế và vận hành pipeline dữ liệu (batch và streaming) từ các hệ thống bán hàng, kho, CRM về kho dữ liệu.
- Phát triển ETL bằng Python, SQL và Apache Spark; xử lý luồng sự kiện thời gian thực qua Kafka.
- Thiết kế mô hình dữ liệu (star schema, data mart) cho đội BI; bảo đảm chất lượng và tính kịp thời của dữ liệu.
- Giám sát, tối ưu chi phí và hiệu năng của hệ thống dữ liệu; viết tài liệu và hướng dẫn cho người dùng nội bộ.""",
        yeu_cau="""- Tốt nghiệp đại học chuyên ngành CNTT, Toán – Tin, Hệ thống thông tin hoặc tương đương.
- Từ 2 năm kinh nghiệm ở vị trí Data Engineer hoặc Backend có làm việc nhiều với dữ liệu.
- Thành thạo Python và SQL; hiểu về thiết kế kho dữ liệu, mô hình hoá dữ liệu.
- Ưu tiên ứng viên có kinh nghiệm với Apache Spark, Kafka, Airflow, Docker.
- Tiếng Anh đọc hiểu tốt; ưu tiên IELTS 6.0 hoặc tương đương.""",
        quyen_loi=_QUYEN_LOI_CHUNG,
        tieu_chi=dict(kn_bb=["Python", "SQL"],
                      kn_ut=["Apache Spark", "Kafka", "ETL", "Kho dữ liệu", "Docker"],
                      nam=(2, True), hoc=("dai_hoc", True), nn=("en", False, "IELTS 6.0 hoặc tương đương"),
                      ts=(45, 25, 15, 15))),
    dict(
        khoa="qa", phong_ban="CNTT", trang_thai="dang_dang", dang_truoc=13, han_sau=30,
        tieu_de="Kỹ sư kiểm thử tự động (Automation QA)",
        so_luong=2, luong=(18, 28), dia_diem="Cầu Giấy, Hà Nội",
        mo_ta="""Đảm bảo chất lượng cho các sản phẩm phần mềm của công ty trước mỗi lần phát hành.

- Phân tích yêu cầu, lập kế hoạch kiểm thử, thiết kế test case cho chức năng web, mobile và API.
- Xây dựng và bảo trì bộ kiểm thử tự động bằng Selenium / Playwright, tích hợp vào quy trình CI/CD.
- Kiểm thử API bằng Postman, kiểm thử hiệu năng bằng JMeter cho các tính năng trọng yếu.
- Quản lý lỗi trên Jira, theo dõi đến khi đóng; báo cáo chất lượng sau mỗi sprint.""",
        yeu_cau="""- Từ 2 năm kinh nghiệm kiểm thử phần mềm, trong đó có ít nhất 1 năm làm kiểm thử tự động.
- Thành thạo Selenium WebDriver (Java hoặc Python); biết Playwright hoặc Cypress là lợi thế.
- Có kinh nghiệm kiểm thử API với Postman; hiểu quy trình SDLC/STLC và Agile/Scrum.
- Ưu tiên ứng viên có chứng chỉ ISTQB, đã kiểm thử hiệu năng với JMeter.
- Ưu tiên tốt nghiệp đại học chuyên ngành CNTT; đọc hiểu tài liệu tiếng Anh.""",
        quyen_loi=_QUYEN_LOI_CHUNG,
        tieu_chi=dict(kn_bb=["Kiểm thử tự động", "Selenium"],
                      kn_ut=["Kiểm thử API", "Postman", "Jira", "ISTQB", "Playwright", "JMeter"],
                      nam=(2, True), hoc=("dai_hoc", False), nn=("en", False, "Đọc hiểu tài liệu"),
                      ts=(45, 30, 10, 15))),
    dict(
        khoa="devops", phong_ban="CNTT", trang_thai="tam_dung", dang_truoc=30, han_sau=10,
        tieu_de="Kỹ sư DevOps",
        so_luong=1, luong=(30, 50), dia_diem="Cầu Giấy, Hà Nội",
        mo_ta="""Vận hành và tự động hoá hạ tầng cho hơn 40 dịch vụ đang chạy trên Kubernetes và môi trường cloud.

- Xây dựng, duy trì pipeline CI/CD; chuẩn hoá quy trình build, kiểm thử, triển khai cho các đội phát triển.
- Quản lý hạ tầng bằng Terraform / Ansible; vận hành cụm Kubernetes, Docker registry, cơ sở dữ liệu.
- Thiết lập giám sát và cảnh báo bằng Prometheus, Grafana; tham gia trực sự cố và phân tích nguyên nhân.
- Rà soát bảo mật hạ tầng, sao lưu và phương án khôi phục khi có sự cố.""",
        yeu_cau="""- Từ 3 năm kinh nghiệm DevOps / SRE hoặc quản trị hệ thống Linux.
- Thành thạo Docker, Kubernetes, Linux; có kinh nghiệm xây dựng CI/CD (GitLab CI, Jenkins hoặc GitHub Actions).
- Ưu tiên ứng viên biết Terraform, Ansible, AWS; có chứng chỉ AWS hoặc CKA.
- Có khả năng viết script bằng Bash hoặc Python.""",
        quyen_loi=_QUYEN_LOI_CHUNG,
        tieu_chi=dict(kn_bb=["Docker", "Kubernetes", "Linux"],
                      kn_ut=["Terraform", "CI/CD", "AWS", "Prometheus", "Grafana", "Ansible"],
                      nam=(3, True), hoc=("dai_hoc", False), nn=None,
                      ts=(55, 30, 15, 0))),
    dict(
        khoa="kd", phong_ban="KINH_DOANH", trang_thai="dang_dang", dang_truoc=15, han_sau=21,
        tieu_de="Chuyên viên kinh doanh giải pháp phần mềm (B2B)",
        so_luong=3, luong=(12, 20), dia_diem="Hà Nội và TP. Hồ Chí Minh",
        mo_ta="""Phát triển khách hàng doanh nghiệp cho bộ giải pháp quản lý bán hàng và kho của công ty.

- Tìm kiếm, tiếp cận khách hàng doanh nghiệp vừa và lớn trong lĩnh vực bán lẻ, phân phối, chuỗi cửa hàng.
- Tư vấn, trình bày giải pháp, phối hợp với đội kỹ thuật làm demo; lập báo giá và đàm phán hợp đồng.
- Quản lý danh sách khách hàng và cơ hội bán hàng trên CRM; chăm sóc khách hàng sau triển khai để bán thêm.
- Báo cáo doanh số hằng tuần, đề xuất kế hoạch phát triển thị trường theo từng khu vực.""",
        yeu_cau="""- Từ 1 năm kinh nghiệm bán hàng B2B, ưu tiên lĩnh vực phần mềm, giải pháp công nghệ.
- Kỹ năng tìm kiếm khách hàng, trình bày, đàm phán tốt; chủ động, chịu được áp lực doanh số.
- Ưu tiên ứng viên tốt nghiệp đại học khối kinh tế, quản trị kinh doanh hoặc CNTT.
- Tiếng Anh giao tiếp là lợi thế (làm việc với khách hàng có vốn nước ngoài).""",
        quyen_loi="""- Lương cứng 12 – 20 triệu đồng cộng hoa hồng không giới hạn theo doanh số (thu nhập 25 – 50 triệu đồng).
- Thưởng quý theo chỉ tiêu, thưởng nóng cho hợp đồng lớn; phụ cấp đi lại, điện thoại.
- Được đào tạo bài bản về sản phẩm và kỹ năng tư vấn giải pháp.
""" + _QUYEN_LOI_CHUNG.split("\n", 1)[1],
        tieu_chi=dict(kn_bb=["Bán hàng B2B", "Tìm kiếm khách hàng"],
                      kn_ut=["Đàm phán", "Lập báo giá", "Quản lý khách hàng lớn", "Trình bày", "Báo cáo doanh số"],
                      nam=(1, True), hoc=("dai_hoc", False), nn=("en", False, "Giao tiếp"),
                      ts=(45, 30, 10, 15))),
    dict(
        khoa="kt", phong_ban="KE_TOAN", trang_thai="dang_dang", dang_truoc=12, han_sau=18,
        tieu_de="Kế toán tổng hợp",
        so_luong=1, luong=(15, 22), dia_diem="Cầu Giấy, Hà Nội",
        mo_ta="""Phụ trách toàn bộ công tác kế toán của công ty và hai công ty con.

- Kiểm tra, hạch toán chứng từ; theo dõi công nợ phải thu, phải trả, tài sản cố định, chi phí trả trước.
- Kê khai thuế GTGT, TNCN, TNDN hằng tháng / quý; quyết toán thuế cuối năm.
- Lập báo cáo tài chính, báo cáo quản trị theo tháng; làm việc với kiểm toán độc lập và cơ quan thuế.
- Khoá sổ cuối kỳ, đối chiếu số liệu với các bộ phận; hướng dẫn kế toán viên.""",
        yeu_cau="""- Tốt nghiệp đại học chuyên ngành Kế toán, Kiểm toán, Tài chính.
- Từ 3 năm kinh nghiệm ở vị trí kế toán tổng hợp; nắm vững chuẩn mực kế toán Việt Nam và luật thuế.
- Thành thạo phần mềm MISA và Excel; đã từng quyết toán thuế, lập báo cáo tài chính năm.
- Ưu tiên ứng viên có chứng chỉ kế toán trưởng, đã làm trong doanh nghiệp công nghệ hoặc dịch vụ.""",
        quyen_loi=_QUYEN_LOI_CHUNG,
        tieu_chi=dict(kn_bb=["Kế toán tổng hợp", "Kê khai thuế", "MISA"],
                      kn_ut=["Báo cáo tài chính", "Quyết toán thuế", "Excel", "Đối chiếu công nợ"],
                      nam=(3, True), hoc=("dai_hoc", True), nn=None,
                      ts=(50, 35, 15, 0))),
    dict(
        khoa="mobile", phong_ban="CNTT", trang_thai="da_dong", dang_truoc=48, han_sau=-12,
        tieu_de="Lập trình viên Mobile (Flutter)",
        so_luong=1, luong=(20, 32), dia_diem="Cầu Giấy, Hà Nội",
        mo_ta="""Phát triển ứng dụng di động cho nhân viên bán hàng và chủ cửa hàng (Android, iOS) trên một mã nguồn Flutter.

- Xây dựng tính năng mới, tích hợp API, thanh toán và thông báo đẩy.
- Quản lý trạng thái theo BLoC; viết unit test và widget test.
- Tối ưu hiệu năng, kích thước ứng dụng; phát hành lên App Store và Google Play.""",
        yeu_cau="""- Từ 2 năm kinh nghiệm phát triển ứng dụng di động, trong đó có ít nhất 1 năm với Flutter.
- Nắm chắc BLoC hoặc Provider, làm việc với Firebase, push notification.
- Biết Kotlin hoặc Swift để xử lý phần native là lợi thế.""",
        quyen_loi=_QUYEN_LOI_CHUNG,
        tieu_chi=dict(kn_bb=["Flutter"],
                      kn_ut=["BLoC", "Firebase", "Push notification", "Kotlin", "Swift"],
                      nam=(2, True), hoc=("dai_hoc", False), nn=None,
                      ts=(55, 30, 15, 0))),
    dict(
        khoa="intern", phong_ban="CNTT", trang_thai="cho_duyet", dang_truoc=2, han_sau=35,
        tieu_de="Thực tập sinh Lập trình Backend (Python)",
        so_luong=5, luong=(4, 6), dia_diem="Cầu Giấy, Hà Nội",
        mo_ta="""Chương trình thực tập 3 tháng, có lộ trình đào tạo và người hướng dẫn riêng; hoàn thành tốt được nhận làm nhân viên chính thức.

- Tham gia phát triển các dịch vụ nội bộ bằng Python (FastAPI / Django).
- Học quy trình làm việc thực tế: Git, review code, viết test, CI/CD.
- Cuối kỳ thực tập trình bày một sản phẩm nhỏ trước hội đồng kỹ thuật.""",
        yeu_cau="""- Sinh viên năm cuối hoặc mới tốt nghiệp chuyên ngành CNTT.
- Nắm vững lập trình hướng đối tượng, cấu trúc dữ liệu và giải thuật; biết Python và SQL cơ bản.
- Làm việc toàn thời gian tối thiểu 4 ngày mỗi tuần.""",
        quyen_loi="""- Trợ cấp 4 – 6 triệu đồng mỗi tháng tuỳ năng lực.
- Có người hướng dẫn riêng, được tham gia dự án thật.
- Cơ hội trở thành nhân viên chính thức sau thực tập.""",
        tieu_chi=dict(kn_bb=["Python"], kn_ut=["SQL", "Git", "FastAPI", "Django", "OOP"],
                      nam=None, hoc=("dai_hoc", False), nn=None,
                      ts=(80, 0, 20, 0))),
    dict(
        khoa="techlead", phong_ban="CNTT", trang_thai="nhap", dang_truoc=1, han_sau=40,
        tieu_de="Trưởng nhóm kỹ thuật Backend (Tech Lead)",
        so_luong=1, luong=(45, 65), dia_diem="Cầu Giấy, Hà Nội",
        mo_ta="""Dẫn dắt một nhóm 6 – 8 kỹ sư backend, chịu trách nhiệm kỹ thuật cho mảng thanh toán và đối soát.

- Thiết kế kiến trúc, chọn công nghệ, review code và đảm bảo chất lượng của nhóm.
- Cùng Product Owner lập kế hoạch, ước lượng, ưu tiên công việc; kèm cặp các thành viên.""",
        yeu_cau="""- Từ 6 năm kinh nghiệm backend, trong đó ít nhất 2 năm dẫn dắt nhóm.
- Thành thạo Java / Spring Boot, thiết kế hệ thống phân tán, microservices.""",
        quyen_loi=_QUYEN_LOI_CHUNG,
        tieu_chi=dict(kn_bb=["Java", "System Design"], kn_ut=["Microservices", "Kafka", "Mentoring"],
                      nam=(6, True), hoc=("dai_hoc", True), nn=None,
                      ts=(50, 35, 15, 0))),
]
