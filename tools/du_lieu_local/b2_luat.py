"""Luật lọc và chuẩn hoá tên kỹ năng cho bước 2b (``b2_tu_dien.py``).

Lấy từ lượt duyệt sơ bộ 605 kỹ năng của 50 tin (2026-10-10). Đặt ở code thay vì
lời dặn: thử thêm các danh sách này vào lời dặn thì ``qwen3:8b`` bỏ qua phần cấm,
lại còn viết lại ``nguyen_van`` ("Kỹ năng sử dụng Excel") nên mất kỹ năng thật.

Mọi so khớp đều theo ``khoa()`` — bỏ dấu, chữ thường — nên "Cẩn thận" và
"cẩn thận" là một. Thêm luật thì sửa ở đây rồi chạy ``b2_tu_dien.py --chi-tong-hop``.
"""

from __future__ import annotations

from typing import Callable


def _ds(s: str) -> list[str]:
    return [t.strip() for t in s.split("|") if t.strip()]


#: Lý do loại → các tên chuẩn bị loại.
LOAI = {
    "tính cách, không kiểm được qua CV": _ds("""Trung thực|Cẩn thận|Trách nhiệm|Năng động|
        Chịu khó|Chủ động|Định hướng chi tiết|Nhanh nhẹn|Tự chủ|Cầu thị|Cầu tiến|Chính xác|
        Chú ý đến chi tiết|Chuyên nghiệp|Đam mê công nghệ|Đam mê kinh doanh|Kiên trì|Nhạy bén|
        Nhiệt tình|Quyết đoán|Siêng năng|Thân thiện|Tháo vát|Thật thà|Tự giác|Tỉ mỉ|Trách nhiệm cao|
        Ham học hỏi|Đam mê|Chịu áp lực|Đạo đức kinh doanh|Cập nhật công nghệ|Tư duy full-stack|
        Bảo mật thông tin"""),
    "phúc lợi / điều kiện làm việc": _ds("""Bảo hiểm|Chăm sóc sức khỏe|CLB thể thao|
        Công tác phí|Đi công tác|Đồng phục|Du lịch|Laptop|Nghỉ phép năm|Phụ cấp|
        Phụ cấp thâm niên|Tăng lương|Thưởng|Môi trường áp lực cao|Môi trường hợp tác"""),
    "nhiệm vụ, không phải kỹ năng": _ds("""Hướng dẫn kỹ thuật|Quy trình vận hành|
        Cải tiến liên tục|Chuẩn hóa tài liệu|Đề xuất giải pháp|Đề xuất giải pháp cải tiến|
        Giải pháp tự động|Hỗ trợ on-call|Hướng dẫn sử dụng hệ thống|Quy trình quản trị|
        Triển khai dự án CNTT|Triển khai hạ tầng|Báo cáo hàng ngày|Tài liệu hướng dẫn|
        Tổng hợp thông tin|SOP|Quyết định vận hành|Báo cáo theo yêu cầu|Thông báo tự động|
        Thông số dashboard|Tóm tắt trực quan|Định nghĩa dữ liệu|Gói dữ liệu|Nguồn dữ liệu|
        Dữ liệu vận hành|Chuẩn bị hồ sơ|Xử lý sai sót|Đổi trả hàng|Thanh tra thuế|
        Cập nhật báo cáo|Phản hồi chính sách|Giám sát hàng giả|
        Báo cáo định kỳ cho Ban Giám đốc|Lập kế hoạch hoạt động phòng|
        Theo dõi hợp đồng dịch vụ|Kiểm soát chi phí hành chính|Kiểm tra hạn sử dụng|
        Sắp xếp hàng lên kệ|Phối hợp với Business Analyst|Báo cáo kết quả|Theo dõi công việc|
        Sửa lỗi lặp lại|Demand Support|Hoạt động bán hàng|Insights kinh doanh|
        Phát triển sản phẩm"""),
    "quá chung, không dùng để so khớp được": _ds("""Lập trình|API|Automation|
        Kiến thức kỹ thuật|Chuyên gia kỹ thuật|Nghiên cứu|Chuyển đổi số|
        Tính ổn định hệ thống|Đảm bảo tính liên tục|Phát triển back-end|Phát triển frontend|
        Thành phần UI|UI Libraries|AI|Kinh doanh|Cross-function|XML|Memory System|
        Planning System|Multi-step Reasoning|Quản trị AI|Văn hóa DevOps|Hệ thống giao dịch|
        Quy trình giao dịch|Portfolio"""),
    "tên vị trí / chức danh": _ds("""Game Designer|Product Owner|RSM|Test Engineer|
        Kế toán viên|Data Analyst"""),
    "tên hãng, không phải kỹ năng": _ds("Dell|HPE|IBM"),
    "thuật ngữ ngành bán lẻ / tên lĩnh vực": _ds("""Actual|Assortment|Monthly Sales|OOS|
        SKU|SKU Mix|SKU Productivity|Slow-moving|Area|CVS|Minimart|Thị trường thực phẩm|
        Ngân hàng|BHYT"""),
    "không thuộc nghề nào trong đề tài": _ds("Bảo vệ môi trường"),
    # Tin 35C862A0 là kiểm thử phần cứng.
    "tên thiết bị": _ds("Thiết bị kiểm soát|Thiết bị kiểm thử"),
}

#: Tên đích → các tên gộp vào. Tên gộp vào trở thành từ đồng nghĩa của tên đích.
GOP = {
    "Go": "Golang", "JavaScript": "JavaScript (ES6+)",
    "SQL": "Viết truy vấn SQL|Cơ sở dữ liệu SQL|Phát triển SQL",
    "HTML": "HTML5", "CSS": "CSS3", "Node.js": "NodeJS", "Next.js": "NextJS",
    "Angular": "AngularJS", "Laravel": "PHP/Laravel", "TypeScript": "Typescript",
    "Design Patterns": "Design Pattern|Thiết kế mẫu", "OOP": "Lập trình hướng đối tượng",
    "Agile/Scrum": "Agile|Agile Scrum|Quy trình Agile/Scrum",
    "Event-driven": "Kiến trúc hướng sự kiện",
    "Microservices": "Microservices Architecture|RESTful Microservices",
    "RESTful API": "RESTful|HTTP/REST API",
    "Single Page Application": "Single Page Applications",
    "JWT": "JWT/OAuth2", "Concurrency": "Locking|High-concurrency",
    "Quản lý giao dịch": "Transaction",
    # Tin nhân sự ở nhà máy: "nội quy về An toàn lao động, Vệ sinh lao động".
    "An toàn vệ sinh lao động": "An toàn lao động|Vệ sinh lao động",
    "AI Coding": "Công cụ AI hỗ trợ lập trình|Công cụ lập trình AI|"
                 "Ứng dụng AI trong sản xuất phần mềm",
    "Công cụ AI": "AI tools|Sử dụng AI",
    "Oracle": "Oracle Database", "SQL Server": "MS SQL Server",
    "Quản trị cơ sở dữ liệu": "Quản lý cơ sở dữ liệu và dữ liệu",
    "Indexing": "Định danh cơ sở dữ liệu", "Tối ưu truy vấn": "Execution Plan",
    "Kho dữ liệu": "Hệ quản trị cơ sở dữ liệu|Hệ thống kho dữ liệu",
    "Sao lưu và phục hồi": "Backup|Phục hồi dữ liệu",
    "ELK": "ELK Stack",
    "Xử lý sự cố": "Chẩn đoán và xử lý sự cố|Troubleshooting|Giải quyết sự cố sản xuất",
    "Bảo mật hệ thống": "Bảo mật|Bảo mật và tuân thủ|Giải pháp bảo mật",
    "Caching": "Redis/Caching", "Cloud": "Cơ sở hạ tầng đám mây|Private cloud",
    "Container": "Containerization",
    "Giám sát hệ thống": "Giám sát|Giám sát và quản lý sự cố|Giám sát và quan sát",
    "SAN": "Hệ thống lưu trữ SAN|Mạng SAN",
    "Quản trị máy chủ": "Máy chủ|Hệ thống máy chủ Dell",
    "Hỗ trợ IT": "Hỗ trợ IT cơ bản|Hỗ trợ người dùng|Hỗ trợ Tier 2",
    "Message Queue": "Kafka/RabbitMQ|Message Broker", "Kubernetes": "Kubernetes đa cụm",
    "Lưu trữ": "Storage", "CI/CD": "Pipeline CI/CD|Tự động hóa CI/CD",
    "Git": "Quản lý phiên bản", "Tối ưu hiệu năng": "Tuning",
    "Quản trị hệ thống": "Vận hành hạ tầng CNTT|Vận hành hệ thống",
    "Viết tài liệu kỹ thuật": "Xây dựng tài liệu kỹ thuật",
    "Unit Test": "Kiểm thử đơn vị|Unit/Integration Test",
    "Kiểm thử tự động": "Automation Testing|Tự động hóa UI",
    "Kiểm thử hiệu năng": "Performance Testing",
    "Phân tích nguyên nhân gốc rễ": "Phân tích sự cố",
    "Chất lượng dữ liệu": "Quản lý chất lượng dữ liệu|Độ chính xác dữ liệu|Kiểm tra dữ liệu",
    "Pipeline dữ liệu": "Data Pipelines|Thiết kế pipeline dữ liệu",
    "Data Governance": "Quản trị dữ liệu|Tiêu chuẩn quản trị dữ liệu",
    "Xây dựng dashboard": "Bảng điều khiển tự động|Sales Dashboard",
    "ETL": "Chiết xuất dữ liệu|Trích xuất dữ liệu",
    "DICOM": "DICOM/HL7", "HL7": "HL7/ASTM",
    "Dữ liệu XML BHYT": "XML đẩy cổng BHYT|XML theo quy định",
    "Dự báo doanh số": "Forecast|Sales Forecast",
    "Phân tích khách hàng": "Phân tích hành vi khách hàng",
    "RAG": "Giải pháp RAG|RAG Pipelines",
    "Mô hình ngôn ngữ lớn": "LLM|LLMs",
    "Nghiên cứu thị trường": "Insight thị trường|Thông tin thị trường|"
                             "Nắm bắt tình hình thị trường|Xu hướng tiêu dùng|Khảo sát giá cả",
    "Chăm sóc khách hàng": "Tương tác khách hàng",
    "Hóa đơn": "Hóa đơn điện tử", "Kê khai thuế": "Báo cáo thuế",
    "Báo cáo quản trị": "Báo cáo nội bộ", "Luật thuế": "Chính sách thuế|Thuế",
    "Quản lý công nợ": "Công nợ khách hàng|Thu hồi công nợ",
    "Khóa sổ cuối kỳ": "Điều chỉnh cuối kỳ|Kết chuyển",
    "Kế toán kho": "Theo dõi tồn kho|Tồn kho",
    "VMware": "VMware Certification",
    "Lập kế hoạch kinh doanh": "Lập mục tiêu kinh doanh|Sales Planning",
    "Đào tạo": "Đào tạo hội nhập|Đào tạo và phát triển nhân sự|Quy trình nhận việc",
    "Tuyển dụng": "Lập kế hoạch tuyển dụng",
    "Tính lương và bảo hiểm": "Bảo hiểm thất nghiệp|Bảo hiểm xã hội|Bảo hiểm y tế|Tính lương",
    "Excel": "Pivot Table|SUMIFS|SUMIF|VLOOKUP|XLOOKUP",
    "Word": "Microsoft Word", "Tin học văn phòng": "Microsoft Office",
    "Giao tiếp": "Kỹ năng giao tiếp",
    "Làm việc nhóm": "Hợp tác|Hợp tác nhóm|Phối hợp|Phối hợp nhóm|Hỗ trợ đội nhóm",
    "Giải quyết vấn đề": "Xử lý tình huống", "Tư duy phân tích": "Phân tích",
    "Tự học": "Học hỏi", "Thích nghi": "Linh hoạt",
    "Phân tích sản phẩm": "Product Thinking",
}

#: Đổi tên mà không gộp với kỹ năng nào.
DOI_TEN = {
    "Aix": "AIX", "Collections": "Java Collections", "Exchange": "Microsoft Exchange",
    "Hệ thống thoại IP": "VoIP", "Network": "Mạng máy tính", "RAC": "Oracle RAC",
    "Chứng từ": "Xử lý chứng từ", "Giá vốn": "Tính giá vốn",
    "Distributor": "Quản lý nhà phân phối", "Key Accounts": "Quản lý khách hàng lớn",
    "Tư vấn": "Tư vấn bán hàng", "Sản phẩm chứng khoán": "Kiến thức chứng khoán",
    "Nhập khẩu": "Nghiệp vụ xuất nhập khẩu", "KPI": "Xây dựng KPI",
    "Soạn thảo hợp đồng": "Hợp đồng lao động",
    "Theo dõi dữ liệu nhân sự": "Quản lý hồ sơ nhân sự",
    "Xử lý kỷ luật lao động": "Kỷ luật lao động", "Phát hành phần mềm": "Quản lý phát hành",
    "Quản lý trạng thái ứng dụng": "State Management", "Chốt đơn": "Chốt sale",
    # Tên trơn dễ nhầm khi so khớp CV: "Provider" (gói Flutter), "Canvas" (HTML).
    "Provider": "Provider (Flutter)", "Canvas": "HTML Canvas",
}

#: Nhóm theo tên **sau** gộp / đổi tên; "" = không nhóm. Kỹ năng đã có trong seed
#: thì lấy nhóm của seed, bảng này chỉ cho kỹ năng mới.
NHOM = {
    **{t: "ai_hoc_may" for t in _ds("""AI tạo nội dung|RAG|Tích hợp LLM|
        Attention Mechanism|Autogen|CNN|Function Calling|GNN|LangChain|RNN|Transformer|
        Lập trình prompt|Mô hình ngôn ngữ lớn|AI Safety|Guardrails|Model Monitoring|
        Computer Vision|LLM Agents|NLP|Speech Processing|Video Understanding""")},
    "Adobe": "thiet_ke", "Figma": "thiet_ke",
    **{t: "devops" for t in _ds("""AIX|Solaris|Windows|Openstack|SQS|Cisco|ISO 27001|
        ITIL framework|Kiến trúc bảo mật|Phản ứng sự cố|Quản lý phát hành|Cloud|Hỗ trợ IT|
        Sao lưu và phục hồi""")},
    **{t: "framework" for t in _ds("""HTML Canvas|Java Collections|WebGL|Chrome DevTools|
        Rendering Pipeline|Game Engine""")},
    **{t: "csdl" for t in _ds("Quản lý giao dịch|Milvus|pgvector|Vector Database")},
    "CSS": "ngon_ngu_lt", "JSON": "framework", "An toàn vệ sinh lao động": "nhan_su", "Playwright": "kiem_thu", "Kho dữ liệu": "du_lieu_bi",
    "Nghiên cứu thị trường": "kinh_doanh", "Nghiệp vụ xuất nhập khẩu": "kinh_doanh",
    "Phân tích sản phẩm": "kinh_doanh", "Quản lý công nợ": "ke_toan_tai_chinh",
    "Nhập dữ liệu": "tin_hoc_van_phong",
    "SharePoint": "phan_mem_nghiep_vu", "CRM": "phan_mem_nghiep_vu",
    "HIPAA": "", "Dữ liệu XML BHYT": "",
    # Dùng ChatGPT, Copilot… trong công việc — kỹ năng số, gần tin học văn phòng nhất.
    "Công cụ AI": "tin_hoc_van_phong",
    # Duyệt 18 dòng "nhiều nhóm" (2026-10-10). Nguyên lý, thực hành lập trình về
    # framework như gợi ý nhóm; HTML theo CSS; kỹ năng gặp ở nhiều nghề về ky_nang_mem.
    **{t: "framework" for t in _ds("""RESTful API|AI Coding|OOP|Concurrency|Tailwind CSS|
        Code Review""")},
    "HTML": "ngon_ngu_lt",
    **{t: "devops" for t in _ds("Kafka|Xử lý sự cố|VMware")},
    "Kiểm thử tự động": "kiem_thu", "Pipeline dữ liệu": "du_lieu_bi",
    "Xây dựng quan hệ": "kinh_doanh", "Đào tạo": "nhan_su",
    # RCA gặp ở tin Data Analyst, DevOps và kiểm thử phần cứng — không riêng nghề nào.
    **{t: "ky_nang_mem" for t in _ds("""Phân tích nguyên nhân gốc rễ|Tư duy phân tích|
        Viết tài liệu kỹ thuật""")},
}

#: Thẻ phúc lợi của CareerViet trùng tên kỹ năng: tin nào cũng có dòng "- Đào tạo"
#: (công ty đào tạo nhân viên). Nguyên văn đúng bằng thẻ và tin không thuộc nghề
#: trong tập thì là phúc lợi; "Kỹ năng đào tạo" hay tin nhân sự thì vẫn là kỹ năng.
THE_PHUC_LOI = {"Đào tạo": {"nhan_su"}}

#: Tiền tố thừa: "Kỹ năng giao tiếp" → "giao tiếp", rồi xét tiếp các luật trên.
TIEN_TO_BO = ("ky nang ",)
#: Tiền tố của tính cách: "Tinh thần cầu tiến", "Tinh thần ownership"…
TIEN_TO_TINH_CACH = ("tinh than ",)


def tao_bo_luat(khoa: Callable[[str], str]):
    """Trả về hàm ``ap_dung(ten) -> (ten_moi, ly_do_loai | None)`` và ``nhom_cho``."""
    loai = {khoa(t): ld for ld, ds in LOAI.items() for t in ds}
    doi = {khoa(t): dich for dich, s in GOP.items() for t in _ds(s)}
    doi.update({khoa(t): moi for t, moi in DOI_TEN.items()})
    nhom = {khoa(t): n for t, n in NHOM.items()}
    the = {khoa(t): nghe for t, nghe in THE_PHUC_LOI.items()}

    def ap_dung(ten: str, nguyen_van: str = "",
                nhom_nghe: str = "") -> tuple[str, str | None]:
        kv = khoa(nguyen_van)
        if kv in the and nhom_nghe not in the[kv]:
            return ten, "phúc lợi / điều kiện làm việc"
        k = khoa(ten)
        for tt in TIEN_TO_BO:
            # Cắt theo từ, không theo số ký tự: chữ có dấu có thể ở dạng NFD.
            so_tu = len(tt.split())
            if k.startswith(tt) and len(ten.split()) > so_tu:
                ten = " ".join(ten.split()[so_tu:])
                ten, k = ten[:1].upper() + ten[1:], khoa(ten)
        if k.startswith(TIEN_TO_TINH_CACH):
            return ten, "tính cách, không kiểm được qua CV"
        if k in loai:
            return ten, loai[k]
        return doi.get(k, ten), None

    def nhom_cho(ten: str) -> str | None:
        """Mã nhóm theo luật, "" = không nhóm, ``None`` = không có luật."""
        return nhom.get(khoa(ten))

    return ap_dung, nhom_cho
