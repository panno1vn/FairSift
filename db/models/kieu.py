"""Kiểu liệt kê (ENUM) của lược đồ — nguồn duy nhất của 15 kiểu ENUM.

Mỗi kiểu khai báo hai lần: một lớp ``enum.StrEnum`` để mã Python dùng, và một
đối tượng ``postgresql.ENUM`` để sinh DDL. Cách này cho ta cả gợi ý kiểu ở tầng
ứng dụng lẫn câu ``CREATE TYPE`` đúng thứ tự nhãn ở tầng cơ sở dữ liệu.

Đổi nhãn ở đây thì phải rà lại mục 6.11 của báo cáo cùng trang 10 và trang 11
của tệp .drawio — ba chỗ đó mô tả cùng một máy trạng thái.
"""
from __future__ import annotations

import enum

from sqlalchemy.dialects import postgresql


class TrangThaiTaiKhoan(enum.StrEnum):
    cho_kich_hoat = "cho_kich_hoat"
    dang_hoat_dong = "dang_hoat_dong"
    tam_khoa = "tam_khoa"
    da_khoa = "da_khoa"


class NguonTaiKhoan(enum.StrEnum):
    """Tài khoản sinh ra từ đâu (kế hoạch cải tiến đợt 2, giai đoạn 1b). ``chuyen_vien_nhap``: chuyên viên nhập
    CV tải về từ TopCV, VietnamWorks, email… — tài khoản ``cho_kich_hoat``, chưa có mật khẩu, ứng viên chưa đăng
    nhập được cho tới khi kích hoạt (giai đoạn 2, cần email)."""

    tu_dang_ky = "tu_dang_ky"
    chuyen_vien_nhap = "chuyen_vien_nhap"
    sso = "sso"
    quan_tri_tao = "quan_tri_tao"


class LoaiThu(enum.StrEnum):
    """Loại thư trong hàng đợi ``core.thu_cho_gui`` (kế hoạch cải tiến đợt 2, giai đoạn 2). Thư nào cần đường dẫn có mã
    (xác minh, đặt mật khẩu, kích hoạt, ứng tuyển nhanh) thì mã được sinh LÚC GỬI, database chỉ giữ mã băm."""

    xac_minh_email = "xac_minh_email"
    dat_lai_mat_khau = "dat_lai_mat_khau"
    kich_hoat_nhap_ho = "kich_hoat_nhap_ho"
    ung_tuyen_nhanh = "ung_tuyen_nhanh"
    email_da_co_tai_khoan = "email_da_co_tai_khoan"
    da_nhan_ho_so = "da_nhan_ho_so"
    ket_qua_chua_phu_hop = "ket_qua_chua_phu_hop"
    ket_qua_trung_tuyen = "ket_qua_trung_tuyen"
    # Giai đoạn 3 (0012): lịch phỏng vấn — kèm tệp .ics, xếp thư ngay khi chuyên viên bấm "Gửi thư mời" / huỷ lịch.
    moi_phong_van = "moi_phong_van"
    phan_cong_phong_van = "phan_cong_phong_van"
    huy_phong_van = "huy_phong_van"
    # Giai đoạn 4 (0015): quản trị viên mời nhân viên — đường dẫn đặt mật khẩu (mã kich_hoat, hạn 7 ngày).
    moi_nhan_vien = "moi_nhan_vien"
    # 0016: nhắc lịch phỏng vấn trước giờ (1 – 24 giờ), cho ứng viên và từng người phỏng vấn.
    nhac_phong_van = "nhac_phong_van"


class TrangThaiThu(enum.StrEnum):
    cho_gui = "cho_gui"
    dang_gui = "dang_gui"
    da_gui = "da_gui"
    loi = "loi"


class MucDichMa(enum.StrEnum):
    """Mã dùng một lần trong đường dẫn gửi qua email (``core.ma_xac_thuc``)."""

    xac_minh_email = "xac_minh_email"
    dat_lai_mat_khau = "dat_lai_mat_khau"
    kich_hoat = "kich_hoat"
    ung_tuyen_nhanh = "ung_tuyen_nhanh"


class LoaiThongBao(enum.StrEnum):
    he_thong = "he_thong"
    ho_so = "ho_so"
    moi_phong_van = "moi_phong_van"
    ket_qua = "ket_qua"
    nhac_viec = "nhac_viec"


class DinhDangCV(enum.StrEnum):
    pdf = "pdf"
    docx = "docx"
    doc = "doc"
    jpg = "jpg"
    png = "png"


class TrangThaiBocTach(enum.StrEnum):
    """Vòng đời của một tệp CV — xem Hình 11 của báo cáo."""

    cho_xu_ly = "cho_xu_ly"
    dang_xu_ly = "dang_xu_ly"
    thanh_cong = "thanh_cong"
    that_bai = "that_bai"
    cho_xu_ly_lai = "cho_xu_ly_lai"


class NguonTrichXuat(enum.StrEnum):
    ai_trich_xuat = "ai_trich_xuat"
    ung_vien_sua = "ung_vien_sua"
    chuyen_vien_bo_sung = "chuyen_vien_bo_sung"


class MucDoKyNang(enum.StrEnum):
    co_ban = "co_ban"
    trung_binh = "trung_binh"
    thanh_thao = "thanh_thao"
    chuyen_sau = "chuyen_sau"


class TrangThaiViTri(enum.StrEnum):
    """Vòng đời của một tin tuyển dụng — xem Hình 11 của báo cáo."""

    nhap = "nhap"
    cho_duyet = "cho_duyet"
    bi_tu_choi = "bi_tu_choi"
    dang_dang = "dang_dang"
    tam_dung = "tam_dung"
    da_dong = "da_dong"


class LoaiTieuChi(enum.StrEnum):
    ky_nang = "ky_nang"
    kinh_nghiem = "kinh_nghiem"
    hoc_van = "hoc_van"
    ngoai_ngu = "ngoai_ngu"


class TrangThaiDon(enum.StrEnum):
    """Vòng đời của một đơn ứng tuyển — xem Hình 10 của báo cáo.

    AI chỉ được phép chuyển ``dang_sang_loc`` sang ``da_cham_diem`` hoặc
    ``can_kiem_tra_tay``. Mọi chuyển trạng thái còn lại là do con người bấm.
    """

    moi_nop = "moi_nop"
    dang_sang_loc = "dang_sang_loc"
    da_cham_diem = "da_cham_diem"
    can_kiem_tra_tay = "can_kiem_tra_tay"
    vao_vong_phong_van = "vao_vong_phong_van"
    da_phong_van = "da_phong_van"
    trung_tuyen = "trung_tuyen"
    khong_trung_tuyen = "khong_trung_tuyen"
    ung_vien_tu_choi = "ung_vien_tu_choi"
    khong_phan_hoi = "khong_phan_hoi"
    rut_ho_so = "rut_ho_so"


#: Các trạng thái coi là đã khép lại — chỉ mục duy nhất từng phần trên
#: (vi_tri_id, ung_vien_id) bỏ qua đúng bốn trạng thái này.
DON_DA_KHEP = (
    TrangThaiDon.khong_trung_tuyen,
    TrangThaiDon.ung_vien_tu_choi,
    TrangThaiDon.rut_ho_so,
    TrangThaiDon.khong_phan_hoi,
)


class NguonUngTuyen(enum.StrEnum):
    """Đơn đến từ kênh nào — chuyên viên đăng tin lên trang ngoài kèm link ``?nguon=…`` về trang
    tuyển dụng của công ty (kế hoạch cải tiến đợt 2, giai đoạn 1). Dùng cho báo cáo hiệu quả theo kênh."""

    trang_cong_ty = "trang_cong_ty"
    topcv = "topcv"
    vietnamworks = "vietnamworks"
    linkedin = "linkedin"
    facebook = "facebook"
    email = "email"
    gioi_thieu = "gioi_thieu"
    khac = "khac"


class TrangThaiDongNhap(enum.StrEnum):
    """Một tệp trong lô nhập CV hàng loạt. Worker chỉ đọc họ tên / email / SĐT (``cho_doc`` → ``da_doc`` /
    ``loi_doc``); chuyên viên xác nhận thì mới thành hồ sơ và đơn (``da_nhap``), hoặc ứng viên đã có đơn đang
    xử lý ở tin này (``da_co_don``), hoặc bỏ qua kèm lý do (``bo_qua``)."""

    cho_doc = "cho_doc"
    dang_doc = "dang_doc"
    da_doc = "da_doc"
    loi_doc = "loi_doc"
    da_nhap = "da_nhap"
    da_co_don = "da_co_don"
    bo_qua = "bo_qua"


class HinhThucPhongVan(enum.StrEnum):
    truc_tiep = "truc_tiep"
    truc_tuyen = "truc_tuyen"
    dien_thoai = "dien_thoai"


class TrangThaiLich(enum.StrEnum):
    """Vòng đời của một buổi phỏng vấn — xem Hình 11 của báo cáo."""

    da_len_lich = "da_len_lich"
    cho_xac_nhan = "cho_xac_nhan"
    da_xac_nhan = "da_xac_nhan"
    doi_lich = "doi_lich"
    hoan_thanh = "hoan_thanh"
    ung_vien_vang = "ung_vien_vang"
    da_huy = "da_huy"


class DeXuatPhongVan(enum.StrEnum):
    tuyen = "tuyen"
    can_can_nhac = "can_can_nhac"
    khong_tuyen = "khong_tuyen"


class KetQuaTuyenDung(enum.StrEnum):
    trung_tuyen = "trung_tuyen"
    khong_trung_tuyen = "khong_trung_tuyen"
    du_phong = "du_phong"


class HanhDong(enum.StrEnum):
    them = "them"
    sua = "sua"
    xoa = "xoa"
    dang_nhap = "dang_nhap"
    dang_nhap_that_bai = "dang_nhap_that_bai"
    dang_xuat = "dang_xuat"
    xem_ho_so = "xem_ho_so"
    tai_tep_cv = "tai_tep_cv"
    doi_quyen = "doi_quyen"
    xuat_du_lieu = "xuat_du_lieu"


def _enum(lop: type[enum.StrEnum], ten: str, schema: str) -> postgresql.ENUM:
    """Dựng kiểu ENUM của PostgreSQL từ một lớp StrEnum.

    ``values_callable`` bắt SQLAlchemy dùng *giá trị* của nhãn chứ không dùng
    tên thuộc tính; ở đây hai thứ trùng nhau nhưng khai báo rõ vẫn hơn.
    """
    return postgresql.ENUM(
        lop,
        name=ten,
        schema=schema,
        values_callable=lambda l: [e.value for e in l],
    )


E_TRANG_THAI_TAI_KHOAN = _enum(TrangThaiTaiKhoan, "e_trang_thai_tai_khoan", "core")
E_NGUON_TAI_KHOAN = _enum(NguonTaiKhoan, "e_nguon_tai_khoan", "core")
E_LOAI_THONG_BAO = _enum(LoaiThongBao, "e_loai_thong_bao", "core")
E_LOAI_THU = _enum(LoaiThu, "e_loai_thu", "core")
E_TRANG_THAI_THU = _enum(TrangThaiThu, "e_trang_thai_thu", "core")
E_MUC_DICH_MA = _enum(MucDichMa, "e_muc_dich_ma", "core")
E_DINH_DANG_CV = _enum(DinhDangCV, "e_dinh_dang_cv", "ho_so")
E_TRANG_THAI_BOC_TACH = _enum(TrangThaiBocTach, "e_trang_thai_boc_tach", "ho_so")
E_NGUON_TRICH_XUAT = _enum(NguonTrichXuat, "e_nguon_trich_xuat", "ho_so")
E_MUC_DO_KY_NANG = _enum(MucDoKyNang, "e_muc_do_ky_nang", "ho_so")
E_TRANG_THAI_VI_TRI = _enum(TrangThaiViTri, "e_trang_thai_vi_tri", "tuyen_dung")
E_LOAI_TIEU_CHI = _enum(LoaiTieuChi, "e_loai_tieu_chi", "tuyen_dung")
E_TRANG_THAI_DON = _enum(TrangThaiDon, "e_trang_thai_don", "tuyen_dung")
E_NGUON_UNG_TUYEN = _enum(NguonUngTuyen, "e_nguon_ung_tuyen", "tuyen_dung")
E_TRANG_THAI_DONG_NHAP = _enum(TrangThaiDongNhap, "e_trang_thai_dong_nhap", "tuyen_dung")
E_HINH_THUC_PHONG_VAN = _enum(HinhThucPhongVan, "e_hinh_thuc_phong_van", "tuyen_dung")
E_TRANG_THAI_LICH = _enum(TrangThaiLich, "e_trang_thai_lich", "tuyen_dung")
E_DE_XUAT_PHONG_VAN = _enum(DeXuatPhongVan, "e_de_xuat_phong_van", "tuyen_dung")
E_KET_QUA_TUYEN_DUNG = _enum(KetQuaTuyenDung, "e_ket_qua_tuyen_dung", "tuyen_dung")
E_HANH_DONG = _enum(HanhDong, "e_hanh_dong", "audit")

#: Đúng thứ tự khai báo trong 03_kieu_du_lieu.sql, dùng khi sinh lại tệp SQL.
TAT_CA_ENUM = (
    E_TRANG_THAI_TAI_KHOAN,
    E_NGUON_TAI_KHOAN,
    E_LOAI_THONG_BAO,
    E_LOAI_THU,
    E_TRANG_THAI_THU,
    E_MUC_DICH_MA,
    E_DINH_DANG_CV,
    E_TRANG_THAI_BOC_TACH,
    E_NGUON_TRICH_XUAT,
    E_MUC_DO_KY_NANG,
    E_TRANG_THAI_VI_TRI,
    E_LOAI_TIEU_CHI,
    E_TRANG_THAI_DON,
    E_NGUON_UNG_TUYEN,
    E_TRANG_THAI_DONG_NHAP,
    E_HINH_THUC_PHONG_VAN,
    E_TRANG_THAI_LICH,
    E_DE_XUAT_PHONG_VAN,
    E_KET_QUA_TUYEN_DUNG,
    E_HANH_DONG,
)
