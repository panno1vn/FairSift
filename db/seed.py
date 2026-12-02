#!/usr/bin/env python3
"""Nạp dữ liệu khởi tạo và dữ liệu mẫu bằng chính các model SQLAlchemy.

    python3 db/seed.py                    # chỉ danh mục bắt buộc
    python3 db/seed.py --co-du-lieu-mau   # thêm dữ liệu mẫu để chạy thử

Hai phần tách rời nhau:
  * ``nap_danh_muc()`` — vai trò, quyền, phòng ban, kỹ năng, ngoại ngữ, bậc học,
    tham số hệ thống, phiên bản mô hình. BẮT BUỘC phải có khi triển khai thật.
  * ``nap_du_lieu_mau()`` — tài khoản, vị trí, CV, điểm. Chỉ để chạy thử và để
    kiểm thử phân quyền; triển khai thật thì bỏ.

Script chạy bằng role ``dis_owner``, giống hệt cách db/install.sh gọi psql.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
import sys
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy.orm import Session

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models import (  # noqa: E402
    BacHocVan,
    ChiTietDiemKyNang,
    CvKyNang,
    DonUngTuyen,
    HocVan,
    HoSoCV,
    KetQuaChamDiem,
    KinhNghiem,
    KyNang,
    NgoaiNguCV,
    NgonNgu,
    NguoiDung,
    NguoiDungVaiTro,
    NhomKyNang,
    PhienBanMoHinh,
    PhongBan,
    Quyen,
    QuyDoiNgoaiNgu,
    ThamSoHeThong,
    ThongTinTrichXuat,
    TieuChiSangLoc,
    TuDongNghia,
    UngVien,
    VaiTro,
    VaiTroQuyen,
    ViTriTuyenDung,
)

#: Mật khẩu của mọi tài khoản mẫu đều là "MatKhau@123" (băm bcrypt, cost 12). Chuỗi cũ ở đây
#: là chuỗi giả, không khớp mật khẩu nào — phát hiện khi viết backend (đăng nhập không được).
BAM_MAT_KHAU_MAU = "$2b$12$dBusFW/G2Qw9.w4mToIirepV5POWT2kxhgID84Ep56CBeE43PVteK"


def ket_noi() -> sa.Engine:
    """Engine đọc thông số từ biến môi trường của libpq (PGHOST, PGUSER…)."""
    db = os.environ.get("DB", "sang_loc_cv")
    return sa.create_engine(f"postgresql+psycopg:///{db}", future=True)


# =====================================================================
# 1 – 6. Dữ liệu bắt buộc
# =====================================================================
VAI_TRO = [
    ("ung_vien", "Ứng viên", "dis_ung_vien",
     "Tạo hồ sơ, nộp CV, theo dõi kết quả ứng tuyển"),
    ("tuyen_dung", "Chuyên viên tuyển dụng", "dis_tuyen_dung",
     "Đăng tin, khai báo tiêu chí, sàng lọc hồ sơ, mời phỏng vấn"),
    ("truong_bo_phan", "Trưởng bộ phận", "dis_truong_bo_phan",
     "Duyệt tin tuyển dụng, phỏng vấn, ra quyết định tuyển"),
    ("quan_tri", "Quản trị viên hệ thống", "dis_quan_tri",
     "Quản lý tài khoản, phân quyền, danh mục và cấu hình"),
    ("dich_vu_ai", "Dịch vụ AI sàng lọc CV", "dis_dich_vu_ai",
     "Tác nhân tự động: bóc tách, trích xuất, chấm điểm, xếp hạng, gửi thông báo"),
]

QUYEN = [
    ("vi_tri.xem", "Xem tin tuyển dụng"),
    ("vi_tri.tao", "Tạo tin tuyển dụng mới"),
    ("vi_tri.sua", "Sửa nội dung tin tuyển dụng"),
    ("vi_tri.duyet", "Duyệt hoặc từ chối tin tuyển dụng"),
    ("vi_tri.dong", "Đóng tin tuyển dụng"),
    ("tieu_chi.xem", "Xem tiêu chí sàng lọc"),
    ("tieu_chi.khai_bao", "Khai báo tiêu chí và trọng số"),
    ("cv.tai_len", "Tải CV lên hệ thống"),
    ("cv.xem", "Xem tệp CV gốc"),
    ("cv.sua_trich_xuat", "Sửa thông tin AI trích xuất từ CV"),
    ("don.nop", "Nộp hồ sơ ứng tuyển"),
    ("don.xem", "Xem hồ sơ ứng tuyển"),
    ("don.doi_trang_thai", "Cập nhật trạng thái hồ sơ"),
    ("don.rut", "Rút hồ sơ đã nộp"),
    ("cham_diem.xem", "Xem bảng xếp hạng và điểm số"),
    ("cham_diem.chay", "Chạy chấm điểm và xếp hạng"),
    ("cham_diem.giai_thich", "Xem giải thích chi tiết điểm"),
    ("cham_diem.bao_sai", "Báo sai kết quả chấm điểm"),
    ("cham_diem.kiem_tra_tay", "Xử lý hồ sơ cần kiểm tra tay"),
    ("phong_van.dat_lich", "Đặt lịch và gửi thư mời phỏng vấn"),
    ("phong_van.xac_nhan", "Xác nhận hoặc xin đổi lịch phỏng vấn"),
    ("phong_van.danh_gia", "Nhập phiếu đánh giá phỏng vấn"),
    ("quyet_dinh.ra", "Ra quyết định tuyển hoặc không tuyển"),
    ("quyet_dinh.xem", "Xem quyết định tuyển dụng"),
    ("tai_khoan.quan_ly", "Tạo, khoá, mở khoá tài khoản"),
    ("phan_quyen.gan", "Gán và thu hồi vai trò của người dùng"),
    ("danh_muc.quan_ly", "Quản lý danh mục kỹ năng và từ đồng nghĩa"),
    ("cau_hinh.sua", "Cấu hình tham số và ngưỡng của hệ thống"),
    ("mo_hinh.chon", "Chọn phiên bản mô hình AI đang dùng"),
    ("nhat_ky.xem", "Xem nhật ký hoạt động"),
    ("bao_cao.xem", "Xem báo cáo và thống kê"),
    ("ai.trich_xuat", "Bóc tách và trích xuất thông tin từ CV"),
    ("ai.gui_thong_bao", "Gửi email và thông báo tự động"),
]

QUYEN_CUA_VAI_TRO = {
    "ung_vien": [
        "vi_tri.xem", "tieu_chi.xem", "cv.tai_len", "cv.xem", "cv.sua_trich_xuat",
        "don.nop", "don.xem", "don.rut", "cham_diem.xem", "cham_diem.giai_thich",
        "phong_van.xac_nhan", "quyet_dinh.xem",
    ],
    "tuyen_dung": [
        "vi_tri.xem", "vi_tri.tao", "vi_tri.sua", "vi_tri.dong",
        "tieu_chi.xem", "tieu_chi.khai_bao", "cv.xem", "cv.sua_trich_xuat",
        "don.xem", "don.doi_trang_thai", "cham_diem.xem", "cham_diem.giai_thich",
        "cham_diem.bao_sai", "cham_diem.kiem_tra_tay", "cham_diem.chay",
        "phong_van.dat_lich", "phong_van.danh_gia", "quyet_dinh.xem", "bao_cao.xem",
    ],
    "truong_bo_phan": [
        "vi_tri.xem", "vi_tri.duyet", "tieu_chi.xem", "cv.xem",
        "don.xem", "cham_diem.xem", "cham_diem.giai_thich",
        "phong_van.danh_gia", "quyet_dinh.ra", "quyet_dinh.xem", "bao_cao.xem",
    ],
    "quan_tri": [
        "tai_khoan.quan_ly", "phan_quyen.gan", "danh_muc.quan_ly", "cau_hinh.sua",
        "mo_hinh.chon", "nhat_ky.xem", "bao_cao.xem", "vi_tri.xem", "don.xem",
        "cham_diem.xem",
    ],
    "dich_vu_ai": [
        "ai.trich_xuat", "cham_diem.chay", "ai.gui_thong_bao", "vi_tri.xem",
        "tieu_chi.xem", "don.doi_trang_thai",
    ],
}

PHONG_BAN = [
    ("NHAN_SU", "Phòng Nhân sự"),
    ("CNTT", "Phòng Công nghệ thông tin"),
    ("KINH_DOANH", "Phòng Kinh doanh"),
    ("KE_TOAN", "Phòng Kế toán"),
]

NHOM_KY_NANG = [
    ("ngon_ngu_lt", "Ngôn ngữ lập trình", 1),
    ("framework", "Framework và thư viện", 2),
    ("csdl", "Cơ sở dữ liệu", 3),
    ("devops", "DevOps và hạ tầng", 4),
    ("kiem_thu", "Kiểm thử phần mềm", 5),
    ("du_lieu_bi", "Phân tích dữ liệu và BI", 6),
    # Tách khỏi du_lieu_bi: tin tuyển AI đòi LLM, RAG, NLP — khác hẳn Power BI, ETL.
    ("ai_hoc_may", "AI và học máy", 7),
    ("thiet_ke", "Thiết kế đồ họa và UI/UX", 8),
    ("ke_toan_tai_chinh", "Kế toán, tài chính và thuế", 9),
    ("kinh_doanh", "Kinh doanh và chăm sóc khách hàng", 10),
    ("nhan_su", "Nhân sự", 11),
    # Phần mềm dùng chung nhiều nghề (MISA, SAP, CRM) tách khỏi nghiệp vụ, để
    # "kế toán thuế" và "MISA" không bị gộp thành một thứ khi so khớp.
    ("phan_mem_nghiep_vu", "Phần mềm nghiệp vụ", 12),
    ("tin_hoc_van_phong", "Tin học văn phòng", 13),
    ("ky_nang_mem", "Kỹ năng mềm", 14),
    # Vòng 2: tin của nhóm nghề marketing và xuất nhập khẩu (b1_tin_tuyen_dung.NHOM_NGHE).
    ("marketing", "Marketing và truyền thông", 15),
    ("logistics", "Logistics, xuất nhập khẩu và mua hàng", 16),
]
# Không có nhóm ngoại ngữ: ngoại ngữ đi bảng ``ngon_ngu`` / ``quy_doi_ngoai_ngu``
# vì cần quy đổi chứng chỉ ra điểm, không chấm như một kỹ năng.

#: Mẫu đầu của từ điển ~200 kỹ năng nêu ở mục 9 của báo cáo.
KY_NANG = [
    ("Java", "ngon_ngu_lt"), ("Python", "ngon_ngu_lt"),
    ("JavaScript", "ngon_ngu_lt"), ("TypeScript", "ngon_ngu_lt"),
    ("C#", "ngon_ngu_lt"), ("Go", "ngon_ngu_lt"),
    ("PHP", "ngon_ngu_lt"), ("SQL", "ngon_ngu_lt"),
    ("ReactJS", "framework"), ("Vue.js", "framework"),
    ("Angular", "framework"), ("Spring Boot", "framework"),
    ("Django", "framework"), ("Node.js", "framework"),
    ("Laravel", "framework"), (".NET Core", "framework"),
    ("PostgreSQL", "csdl"), ("MySQL", "csdl"),
    ("MongoDB", "csdl"), ("Redis", "csdl"),
    ("Quản trị cơ sở dữ liệu", "csdl"),
    ("Docker", "devops"), ("Kubernetes", "devops"),
    ("CI/CD", "devops"), ("Linux", "devops"),
    ("AWS", "devops"), ("Git", "devops"),
    ("Kiểm thử API", "kiem_thu"), ("Selenium", "kiem_thu"),
    ("Thiết kế test case", "kiem_thu"),
    ("Power BI", "du_lieu_bi"), ("ETL", "du_lieu_bi"),
    ("Mô hình ngôn ngữ lớn", "ai_hoc_may"), ("RAG", "ai_hoc_may"),
    ("NLP", "ai_hoc_may"),
    ("Figma", "thiet_ke"), ("Adobe Photoshop", "thiet_ke"),
    ("Kế toán tổng hợp", "ke_toan_tai_chinh"),
    ("Báo cáo tài chính", "ke_toan_tai_chinh"),
    ("Kê khai thuế", "ke_toan_tai_chinh"),
    ("Telesales", "kinh_doanh"), ("Chăm sóc khách hàng", "kinh_doanh"),
    ("Đàm phán", "kinh_doanh"),
    ("Tuyển dụng", "nhan_su"), ("Tính lương và bảo hiểm", "nhan_su"),
    ("MISA", "phan_mem_nghiep_vu"), ("SAP", "phan_mem_nghiep_vu"),
    ("Excel", "tin_hoc_van_phong"), ("Word", "tin_hoc_van_phong"),
    ("Làm việc nhóm", "ky_nang_mem"), ("Giao tiếp", "ky_nang_mem"),
    ("Giải quyết vấn đề", "ky_nang_mem"), ("Quản lý thời gian", "ky_nang_mem"),
]

#: Đây chính là thứ giúp "ReactJS" và "React.js" được coi là một.
TU_DONG_NGHIA = [
    ("ReactJS", "React"), ("ReactJS", "React.js"), ("ReactJS", "React JS"),
    ("Vue.js", "VueJS"), ("Vue.js", "Vue"),
    ("Node.js", "NodeJS"), ("Node.js", "Node"),
    ("JavaScript", "JS"), ("JavaScript", "ECMAScript"),
    ("TypeScript", "TS"),
    ("PostgreSQL", "Postgres"), ("PostgreSQL", "psql"),
    ("C#", "CSharp"), ("C#", "C Sharp"),
    (".NET Core", "dotnet core"), (".NET Core", "ASP.NET Core"),
    ("Quản trị cơ sở dữ liệu", "database administration"),
    ("Quản trị cơ sở dữ liệu", "DBA"),
    ("Quản trị cơ sở dữ liệu", "quản trị CSDL"),
    ("CI/CD", "continuous integration"), ("Kubernetes", "K8s"),
    ("Làm việc nhóm", "teamwork"), ("Giao tiếp", "communication"),
    ("Excel", "MS Excel"), ("Power BI", "PowerBI"),
    ("Kiểm thử API", "API testing"), ("Chăm sóc khách hàng", "CSKH"),
    ("Tính lương và bảo hiểm", "C&B"), ("MISA", "phần mềm MISA"),
    ("Mô hình ngôn ngữ lớn", "LLM"), ("Adobe Photoshop", "Photoshop"),
]

NGON_NGU = [
    ("en", "Tiếng Anh"), ("ja", "Tiếng Nhật"), ("ko", "Tiếng Hàn"),
    ("zh", "Tiếng Trung"), ("fr", "Tiếng Pháp"),
]

BAC_HOC_VAN = [
    ("trung_hoc", "Trung học phổ thông", 1, 20),
    ("trung_cap", "Trung cấp", 2, 40),
    ("cao_dang", "Cao đẳng", 3, 60),
    ("dai_hoc", "Đại học", 4, 80),
    ("thac_si", "Thạc sĩ", 5, 95),
    ("tien_si", "Tiến sĩ", 6, 100),
]

QUY_DOI_NGOAI_NGU = [
    ("en", "IELTS", 4.0, 5.0, 2, 40.0), ("en", "IELTS", 5.5, 6.0, 3, 60.0),
    ("en", "IELTS", 6.5, 7.0, 4, 80.0), ("en", "IELTS", 7.5, 9.0, 5, 95.0),
    ("en", "TOEIC", 400, 550, 2, 40.0), ("en", "TOEIC", 550, 700, 3, 60.0),
    ("en", "TOEIC", 700, 850, 4, 80.0), ("en", "TOEIC", 850, 990, 5, 95.0),
    ("ja", "JLPT N3", None, None, 3, 60.0), ("ja", "JLPT N2", None, None, 4, 80.0),
    ("ja", "JLPT N1", None, None, 5, 95.0),
]

THAM_SO = [
    ("tep.dinh_dang_cho_phep", ["pdf", "docx", "doc", "jpg", "png"], "danh_sach", "tep",
     "Định dạng tệp CV được chấp nhận"),
    ("tep.dung_luong_toi_da_mb", 5, "so", "tep",
     "Dung lượng tối đa của một tệp CV (MB)"),
    ("ai.nguong_do_tin_cay", 0.75, "so", "ai",
     "Dưới ngưỡng này thì hồ sơ bị gắn cờ cần kiểm tra tay, KHÔNG bị loại"),
    ("ai.nguong_tuong_dong_ngu_nghia", 0.70, "so", "ai",
     "Ngưỡng cosine để coi hai kỹ năng là tương đồng ngữ nghĩa"),
    ("ai.so_lan_thu_lai_toi_da", 3, "so", "ai",
     "Số lần thử lại khi gọi mô hình bị lỗi"),
    ("cham_diem.trong_so_mac_dinh",
     {"ky_nang": 0.40, "kinh_nghiem": 0.30, "hoc_van": 0.20, "ngoai_ngu": 0.10},
     "doi_tuong", "cham_diem",
     "Trọng số mặc định của 4 thành phần điểm; mỗi vị trí có thể khai lại"),
    ("cham_diem.ty_le_ky_nang_bat_buoc", 0.70, "so", "cham_diem",
     "Kỹ năng bắt buộc chiếm 70% trọng số của thành phần kỹ năng"),
    ("cham_diem.nguong_hien_thi", {"rat_phu_hop": 80, "phu_hop": 60},
     "doi_tuong", "cham_diem",
     "Ngưỡng tô màu trên giao diện. KHÔNG dùng để tự động loại hồ sơ"),
    ("luu_tru.so_thang_luu_ho_so", 24, "so", "bao_mat",
     "Thời hạn lưu hồ sơ ứng viên theo Luật Bảo vệ dữ liệu cá nhân 2025"),
    ("luu_tru.so_ngay_giu_nhat_ky", 730, "so", "bao_mat",
     "Thời hạn giữ nhật ký hoạt động trước khi xoá phân mảnh cũ"),
    ("tep.thoi_han_duong_dan_phut", 15, "so", "bao_mat",
     "Thời hạn hiệu lực của đường dẫn tải tệp CV"),
]

# Toàn bộ mô hình chạy TẠI CHỖ. Lúc hệ thống vận hành không gọi API bên ngoài;
# mô hình ngôn ngữ lớn chỉ dùng ở khâu dựng dữ liệu huấn luyện (mục 6.12).
PHIEN_BAN_MO_HINH = [
    ("trich-xuat-v1", "trich_xuat", "Nội bộ", "tu-dien-regex-v1", None, True),
    ("embed-v1", "embedding", "Nội bộ", "multilingual-e5-base", 768, True),
    ("ocr-v1", "ocr", "Nội bộ", "tesseract-5-vie", None, True),
    ("giai-thich-v1", "giai_thich", "Nội bộ", "mau-cau-shap-v1", None, True),
    ("cham-diem-v1", "cham_diem", "Nội bộ", "lightgbm-lambdarank-v1", None, True),
]


def nap_danh_muc(s: Session) -> None:
    """Phần 1 – 6: dữ liệu bắt buộc phải có khi triển khai thật."""
    vai_tro = {
        ma: VaiTro(ma_vai_tro=ma, ten_vai_tro=ten, role_database=role,
                   la_vai_tro_he_thong=True, mo_ta=mo_ta)
        for ma, ten, role, mo_ta in VAI_TRO
    }
    quyen = {
        ma: Quyen(ma_quyen=ma, doi_tuong=ma.split(".")[0],
                  hanh_dong=ma.split(".")[1], mo_ta=mo_ta)
        for ma, mo_ta in QUYEN
    }
    s.add_all([*vai_tro.values(), *quyen.values()])
    s.flush()

    s.add_all([
        VaiTroQuyen(vai_tro_id=vai_tro[ma_vt].vai_tro_id,
                    quyen_id=quyen[ma_q].quyen_id)
        for ma_vt, danh_sach in QUYEN_CUA_VAI_TRO.items()
        for ma_q in danh_sach
    ])

    s.add_all([PhongBan(ma_phong_ban=ma, ten_phong_ban=ten)
               for ma, ten in PHONG_BAN])

    nhom = {ma: NhomKyNang(ma_nhom=ma, ten_nhom=ten, thu_tu_hien_thi=thu_tu)
            for ma, ten, thu_tu in NHOM_KY_NANG}
    s.add_all(nhom.values())
    s.flush()

    ky_nang = {ten: KyNang(ten_chuan=ten, nhom_id=nhom[ma_nhom].nhom_id)
               for ten, ma_nhom in KY_NANG}
    s.add_all(ky_nang.values())
    s.flush()

    s.add_all([
        TuDongNghia(ky_nang_id=ky_nang[ten_chuan].ky_nang_id, tu_dong_nghia=tu)
        for ten_chuan, tu in TU_DONG_NGHIA
    ])

    ngon_ngu = {ma: NgonNgu(ma_ngon_ngu=ma, ten_ngon_ngu=ten)
                for ma, ten in NGON_NGU}
    s.add_all(ngon_ngu.values())
    s.add_all([
        BacHocVan(ma_bac=ma, ten_bac=ten, thu_bac=thu, diem_quy_doi=Decimal(str(diem)))
        for ma, ten, thu, diem in BAC_HOC_VAN
    ])
    s.flush()

    s.add_all([
        QuyDoiNgoaiNgu(
            ngon_ngu_id=ngon_ngu[ma_nn].ngon_ngu_id, ten_chung_chi=chung_chi,
            diem_tu=None if tu is None else Decimal(str(tu)),
            diem_den=None if den is None else Decimal(str(den)),
            bac_quy_doi=bac, diem_thang_100=Decimal(str(diem)),
        )
        for ma_nn, chung_chi, tu, den, bac, diem in QUY_DOI_NGOAI_NGU
    ])
    s.add_all([
        ThamSoHeThong(ma_tham_so=ma, gia_tri=gia_tri, kieu_du_lieu=kieu,
                      nhom_tham_so=nhom_ts, mo_ta=mo_ta)
        for ma, gia_tri, kieu, nhom_ts, mo_ta in THAM_SO
    ])
    s.add_all([
        PhienBanMoHinh(ma_phien_ban=ma, loai_mo_hinh=loai, nha_cung_cap=ncc,
                       ten_mo_hinh=ten, so_chieu_vector=chieu, dang_su_dung=dung)
        for ma, loai, ncc, ten, chieu, dung in PHIEN_BAN_MO_HINH
    ])
    s.flush()


# =====================================================================
# 7. Dữ liệu mẫu — BỎ phần này khi triển khai thật
# =====================================================================
NGUOI_DUNG_MAU = [
    ("Nguyễn Văn Quản", "quantri@congty.vn", "NHAN_SU", "quan_tri", None),
    ("Trần Thị Tuyển", "cvtuyendung@congty.vn", "NHAN_SU", "tuyen_dung", "CNTT"),
    ("Lê Minh Trưởng", "truongbp.cntt@congty.vn", "CNTT", "truong_bo_phan", "CNTT"),
    ("Phạm Thu Hà", "ha.pham@email.vn", None, "ung_vien", None),
    ("Đỗ Quang Nam", "nam.do@email.vn", None, "ung_vien", None),
]

UNG_VIEN_MAU = [
    ("ha.pham@email.vn", dt.date(1998, 4, 12), "Hà Nội", Decimal("4.5")),
    ("nam.do@email.vn", dt.date(1996, 9, 30), "TP. Hồ Chí Minh", Decimal("6.0")),
]

TIEU_CHI_MAU = [
    # 4 tiêu chí kỹ năng cộng lại đúng 40%, khớp trọng số mặc định.
    ("ky_nang", "Java", None, None, None, True, "0.2000", "Thành thạo Java 11 trở lên"),
    ("ky_nang", "Spring Boot", None, None, None, True, "0.1200", "Kinh nghiệm Spring Boot"),
    ("ky_nang", "PostgreSQL", None, None, None, False, "0.0400", "Ưu tiên biết PostgreSQL"),
    ("ky_nang", "Docker", None, None, None, False, "0.0400", "Ưu tiên biết Docker"),
    ("kinh_nghiem", None, None, None, "3.0", True, "0.3000", "Tối thiểu 3 năm kinh nghiệm"),
    ("hoc_van", None, None, "dai_hoc", None, True, "0.2000", "Tốt nghiệp đại học trở lên"),
    ("ngoai_ngu", None, "en", None, "3.0", False, "0.1000", "Tiếng Anh đọc hiểu tài liệu"),
]

CV_KY_NANG_MAU = [
    ("Java", "Java", "thanh_thao", "4.5", "1.0000"),
    ("Spring Boot", "SpringBoot", "thanh_thao", "4.0", "0.9000"),
    ("PostgreSQL", "Postgres", "trung_binh", "2.0", "0.9000"),
    ("Git", "Git", "thanh_thao", "4.5", "1.0000"),
]

CHI_TIET_DIEM_MAU = [
    ("Java", "ten_chuan", "1.0000", "20.00", "Khớp đúng tên chuẩn"),
    ("Spring Boot", "ten_chuan", "1.0000", "12.00", "Khớp đúng tên chuẩn"),
    ("PostgreSQL", "tu_dong_nghia", "0.9000", "3.60", 'CV ghi "Postgres"'),
    ("Docker", "khong_khop", "0.0000", "0.00", "Không tìm thấy trong CV"),
]

GIAI_THICH_MAU = (
    'Khớp 2/2 kỹ năng bắt buộc (Java, Spring Boot) và 1/2 kỹ năng ưu tiên '
    '(PostgreSQL qua từ đồng nghĩa "Postgres"). Thiếu Docker. '
    "Kinh nghiệm 4,5 năm vượt yêu cầu 3 năm. Học vấn đại học đúng chuyên ngành. "
    "TOEIC 720 tương đương bậc 4."
)


def nap_du_lieu_mau(s: Session) -> None:
    """Phần 7: tài khoản, vị trí, CV và điểm để chạy thử."""
    phong_ban = {p.ma_phong_ban: p for p in s.scalars(sa.select(PhongBan))}
    vai_tro = {v.ma_vai_tro: v for v in s.scalars(sa.select(VaiTro))}
    ky_nang = {k.ten_chuan: k for k in s.scalars(sa.select(KyNang))}
    ngon_ngu = {n.ma_ngon_ngu: n for n in s.scalars(sa.select(NgonNgu))}
    bac_hoc = {b.ma_bac: b for b in s.scalars(sa.select(BacHocVan))}
    mo_hinh = {m.ma_phien_ban: m for m in s.scalars(sa.select(PhienBanMoHinh))}

    nguoi_dung: dict[str, NguoiDung] = {}
    for ho_ten, email, ma_pb, ma_vt, _ in NGUOI_DUNG_MAU:
        nd = NguoiDung(
            ho_ten=ho_ten, email=email, mat_khau_hash=BAM_MAT_KHAU_MAU,
            phong_ban_id=phong_ban[ma_pb].phong_ban_id if ma_pb else None,
            trang_thai="dang_hoat_dong",
            nguon_tai_khoan="tu_dang_ky" if ma_vt == "ung_vien" else "quan_tri_tao",
            dong_y_xu_ly_dlcn=True, ngay_dong_y_dlcn=sa.func.now(),
        )
        nguoi_dung[email] = nd
        s.add(nd)
    s.flush()

    # Chú ý phạm vi: chuyên viên tuyển dụng và trưởng bộ phận CNTT chỉ được gán
    # phạm vi phòng CNTT, nên không đụng được vào vị trí của phòng khác.
    s.add_all([
        NguoiDungVaiTro(
            nguoi_dung_id=nguoi_dung[email].nguoi_dung_id,
            vai_tro_id=vai_tro[ma_vt].vai_tro_id,
            pham_vi_phong_ban_id=phong_ban[ma_pv].phong_ban_id if ma_pv else None,
        )
        for _, email, _, ma_vt, ma_pv in NGUOI_DUNG_MAU
    ])

    het_han = dt.date.today() + dt.timedelta(days=730)
    ung_vien = {
        email: UngVien(nguoi_dung_id=nguoi_dung[email].nguoi_dung_id,
                       ngay_sinh=ngay_sinh, tinh_thanh=tinh,
                       tong_nam_kinh_nghiem=so_nam, ngay_het_han_luu=het_han)
        for email, ngay_sinh, tinh, so_nam in UNG_VIEN_MAU
    }
    s.add_all(ung_vien.values())
    s.flush()

    # Một vị trí tuyển dụng đã được duyệt và đang đăng.
    vi_tri = ViTriTuyenDung(
        ma_vi_tri="CNTT-2026-001",
        tieu_de="Lập trình viên Backend (Java/Spring Boot)",
        phong_ban_id=phong_ban["CNTT"].phong_ban_id,
        mo_ta_cong_viec="Phát triển và bảo trì các dịch vụ backend cho hệ thống nội bộ.",
        so_luong_can_tuyen=2, muc_luong_tu=20_000_000, muc_luong_den=35_000_000,
        dia_diem="Hà Nội",
        nguoi_tao_id=nguoi_dung["cvtuyendung@congty.vn"].nguoi_dung_id,
        nguoi_duyet_id=nguoi_dung["truongbp.cntt@congty.vn"].nguoi_dung_id,
        trang_thai="dang_dang",
        han_nop_ho_so=dt.date.today() + dt.timedelta(days=45),
        ngay_duyet=sa.func.now(), ngay_dang=sa.func.now(),
    )
    s.add(vi_tri)
    s.flush()

    # Tiêu chí sàng lọc: tổng trọng số đúng 100%. Constraint trigger
    # tuyen_dung.kiem_tra_tong_trong_so() kiểm tra lại ở cuối transaction.
    s.add_all([
        TieuChiSangLoc(
            vi_tri_id=vi_tri.vi_tri_id, loai_tieu_chi=loai,
            ky_nang_id=ky_nang[ten_kn].ky_nang_id if ten_kn else None,
            ngon_ngu_id=ngon_ngu[ma_nn].ngon_ngu_id if ma_nn else None,
            bac_id=bac_hoc[ma_bac].bac_id if ma_bac else None,
            muc_yeu_cau=Decimal(muc) if muc else None,
            bat_buoc=bat_buoc, trong_so=Decimal(trong_so), mo_ta=mo_ta,
        )
        for loai, ten_kn, ma_nn, ma_bac, muc, bat_buoc, trong_so, mo_ta in TIEU_CHI_MAU
    ])
    s.flush()

    def _cv(email: str, ten_tep: str, kich_thuoc: int, trang_thai: str) -> HoSoCV:
        uv = ung_vien[email]
        return HoSoCV(
            ung_vien_id=uv.ung_vien_id, ten_tep=ten_tep,
            khoa_luu_tru=f"cv/2026/09/{uv.ung_vien_id}/v1.pdf",
            dinh_dang="pdf", kich_thuoc_byte=kich_thuoc,
            ma_bam_tep=hashlib.sha256(f"{ten_tep}-v1".encode()).digest(),
            trang_thai_boc_tach=trang_thai,
        )

    cv_ha = _cv("ha.pham@email.vn", "CV_PhamThuHa.pdf", 284_512, "thanh_cong")
    # CV thứ hai vừa tải lên, CHƯA bóc tách — để hàng đợi của dịch vụ AI
    # (view ho_so.v_hang_doi_boc_tach) có việc, tiện xem khi chạy thử.
    cv_nam = _cv("nam.do@email.vn", "CV_DoQuangNam.pdf", 341_907, "cho_xu_ly")
    s.add_all([cv_ha, cv_nam])
    s.flush()

    trich_xuat = ThongTinTrichXuat(
        cv_id=cv_ha.cv_id,
        phien_ban_mo_hinh_id=mo_hinh["trich-xuat-v1"].phien_ban_id,
        ho_ten_tren_cv="Phạm Thu Hà", email_lien_he="ha.pham@email.vn",
        dien_thoai="0912345678",
        tom_tat="Lập trình viên backend 4 năm kinh nghiệm với Java và Spring Boot.",
        do_tin_cay=Decimal("0.930"), du_lieu_tho={"nguon": "du_lieu_mau"},
    )
    s.add(trich_xuat)
    s.flush()

    s.add(HocVan(
        trich_xuat_id=trich_xuat.trich_xuat_id,
        truong="Học viện Công nghệ Bưu chính Viễn thông",
        bac_id=bac_hoc["dai_hoc"].bac_id, bang_cap="Kỹ sư",
        chuyen_nganh="Công nghệ thông tin", nam_tot_nghiep=2020,
        diem_trung_binh=Decimal("3.40"),
    ))
    s.add_all([
        KinhNghiem(trich_xuat_id=trich_xuat.trich_xuat_id, cong_ty=cong_ty,
                   chuc_danh=chuc_danh, tu_thang=tu, den_thang=den, mo_ta_cong_viec=mo_ta)
        for cong_ty, chuc_danh, tu, den, mo_ta in [
            ("Công ty ABC", "Lập trình viên Java",
             dt.date(2020, 7, 1), dt.date(2022, 12, 31),
             "Phát triển dịch vụ backend bằng Spring Boot"),
            ("Công ty XYZ", "Kỹ sư phần mềm", dt.date(2023, 1, 1), None,
             "Thiết kế API và tối ưu truy vấn PostgreSQL"),
        ]
    ])
    s.add_all([
        CvKyNang(trich_xuat_id=trich_xuat.trich_xuat_id,
                 ky_nang_id=ky_nang[ten_chuan].ky_nang_id, ten_tho=ten_tho,
                 muc_do=muc_do, so_nam_su_dung=Decimal(so_nam),
                 do_khop_danh_muc=Decimal(do_khop))
        for ten_chuan, ten_tho, muc_do, so_nam, do_khop in CV_KY_NANG_MAU
    ])
    s.add(NgoaiNguCV(
        trich_xuat_id=trich_xuat.trich_xuat_id,
        ngon_ngu_id=ngon_ngu["en"].ngon_ngu_id,
        ten_chung_chi="TOEIC", diem_chung_chi=Decimal("720"), muc_tu_khai=4,
    ))

    don = DonUngTuyen(
        vi_tri_id=vi_tri.vi_tri_id, ung_vien_id=cv_ha.ung_vien_id, cv_id=cv_ha.cv_id,
        trang_thai="da_cham_diem",
        nguoi_phu_trach_id=nguoi_dung["cvtuyendung@congty.vn"].nguoi_dung_id,
    )
    s.add(don)
    s.flush()

    cham_diem = KetQuaChamDiem(
        don_id=don.don_id, trich_xuat_id=trich_xuat.trich_xuat_id,
        dat_tieu_chi_bat_buoc=True,
        # Điểm kỹ năng: (20,00 + 12,00 + 3,60) / 40 x 100 = 89,00
        diem_ky_nang=Decimal("89.00"), diem_kinh_nghiem=Decimal("100.00"),
        diem_hoc_van=Decimal("80.00"), diem_ngoai_ngu=Decimal("80.00"),
        # Điểm tổng: 0,40x89 + 0,30x100 + 0,20x80 + 0,10x80 = 89,60
        diem_tong=Decimal("89.60"),
        trong_so_da_dung={"ky_nang": 0.40, "kinh_nghiem": 0.30,
                          "hoc_van": 0.20, "ngoai_ngu": 0.10},
        giai_thich=GIAI_THICH_MAU,
        nguon_cham="cong_thuc",
        phien_ban_mo_hinh_id=mo_hinh["giai-thich-v1"].phien_ban_id,
        thoi_gian_xu_ly_ms=8420,
    )
    s.add(cham_diem)
    s.flush()

    tieu_chi_theo_ky_nang = {
        tc.ky_nang_id: tc
        for tc in s.scalars(
            sa.select(TieuChiSangLoc).where(
                TieuChiSangLoc.vi_tri_id == vi_tri.vi_tri_id,
                TieuChiSangLoc.loai_tieu_chi == "ky_nang",
            )
        )
    }
    s.add_all([
        ChiTietDiemKyNang(
            cham_diem_id=cham_diem.cham_diem_id,
            tieu_chi_id=tieu_chi_theo_ky_nang[ky_nang[ten].ky_nang_id].tieu_chi_id,
            ky_nang_id=ky_nang[ten].ky_nang_id, cach_khop=cach,
            muc_khop=Decimal(muc), diem_dong_gop=Decimal(diem), ghi_chu=ghi_chu,
        )
        for ten, cach, muc, diem, ghi_chu in CHI_TIET_DIEM_MAU
    ])
    s.flush()

    # Bản chấm thứ hai của CÙNG một đơn, do mô hình xếp hạng đề xuất.
    # Hai bản nằm cạnh nhau để so sánh — xem tuyen_dung.v_doi_chung_xep_hang
    # và cổng thăng cấp ở mục 6.5 của báo cáo.
    cham_diem_mh = KetQuaChamDiem(
        don_id=don.don_id, trich_xuat_id=trich_xuat.trich_xuat_id,
        dat_tieu_chi_bat_buoc=True,
        diem_ky_nang=Decimal("86.50"), diem_kinh_nghiem=Decimal("100.00"),
        diem_hoc_van=Decimal("82.00"), diem_ngoai_ngu=Decimal("78.00"),
        # Mô hình cho điểm hơi khác công thức — đúng như kỳ vọng.
        diem_tong=Decimal("87.30"),
        trong_so_da_dung={"ky_nang": 0.40, "kinh_nghiem": 0.30,
                          "hoc_van": 0.20, "ngoai_ngu": 0.10},
        giai_thich=GIAI_THICH_MAU,
        nguon_cham="mo_hinh",
        phien_ban_mo_hinh_id=mo_hinh["cham-diem-v1"].phien_ban_id,
        thoi_gian_xu_ly_ms=3,
    )
    s.add(cham_diem_mh)
    s.flush()

    # Chi tiết điểm của bản mô hình: diem_dong_gop lấy từ đóng góp đặc trưng
    # (SHAP), nên lệch chút so với bản công thức — xem mục 6.5 của báo cáo.
    s.add_all([
        ChiTietDiemKyNang(
            cham_diem_id=cham_diem_mh.cham_diem_id,
            tieu_chi_id=tieu_chi_theo_ky_nang[ky_nang[ten].ky_nang_id].tieu_chi_id,
            ky_nang_id=ky_nang[ten].ky_nang_id, cach_khop=cach,
            muc_khop=Decimal(muc),
            diem_dong_gop=(Decimal(diem) * Decimal("0.97")).quantize(Decimal("0.01")),
            ghi_chu=ghi_chu,
        )
        for ten, cach, muc, diem, ghi_chu in CHI_TIET_DIEM_MAU
    ])
    s.flush()

    # Tính thứ hạng — hàm SQL, không có bản ORM tương đương.
    s.execute(sa.select(sa.func.tuyen_dung.xep_hang_vi_tri(vi_tri.vi_tri_id)))


def main() -> None:
    bo_phan_tich = argparse.ArgumentParser(description=__doc__)
    bo_phan_tich.add_argument("--co-du-lieu-mau", action="store_true",
                              help="nạp thêm dữ liệu mẫu để chạy thử")
    tham_so = bo_phan_tich.parse_args()

    with Session(ket_noi()) as s:
        s.execute(sa.text("SET ROLE dis_owner"))
        nap_danh_muc(s)
        print(f"  ✓ danh mục: {len(VAI_TRO)} vai trò, {len(QUYEN)} quyền, "
              f"{len(KY_NANG)} kỹ năng, {len(TU_DONG_NGHIA)} từ đồng nghĩa, "
              f"{len(THAM_SO)} tham số")
        if tham_so.co_du_lieu_mau:
            nap_du_lieu_mau(s)
            print(f"  ✓ dữ liệu mẫu: {len(NGUOI_DUNG_MAU)} tài khoản, "
                  "1 vị trí, 2 CV, 1 kết quả chấm điểm")
        s.commit()


if __name__ == "__main__":
    main()
