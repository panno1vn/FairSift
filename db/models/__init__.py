"""Lược đồ vật lý của hệ thống sàng lọc CV, viết bằng SQLAlchemy 2.0.

Đây là **nguồn duy nhất** của phần bảng / cột / kiểu / ràng buộc / chỉ mục.
Các tệp trong ``db/sql/`` là kết quả sinh ra từ đây, không sửa trực tiếp.

Phần PostgreSQL thuần mà SQLAlchemy không mô tả được — role, GRANT, Row Level
Security, hàm, trigger, view, phân mảnh, pgvector — nằm ở ``db/ddl/*.sql`` và
được ``tools/build_sql.py`` ghép vào đúng thứ tự.

    from models import Base, NguoiDung, DonUngTuyen
    Base.metadata  # MetaData của cả 5 schema
"""
from __future__ import annotations

from .audit import (
    DongXemXepHang,
    LanXemXepHang,
    NhatKyHoatDong,
    NhatKyTruyCapCV,
    ThongKeThienLech,
)
from .base import (
    D_DIEM,
    D_DIEN_THOAI,
    D_EMAIL,
    D_TY_LE,
    SCHEMAS,
    SEARCH_PATH,
    TAT_CA_DOMAIN,
    Base,
    ExtCitext,
    PgName,
)
from .core import (
    MaXacThuc,
    NguoiDung,
    NguoiDungVaiTro,
    PhienDangNhap,
    PhongBan,
    Quyen,
    ThongBao,
    ThuChoGui,
    UngVien,
    VaiTro,
    VaiTroQuyen,
)
from .danh_muc import (
    BacHocVan,
    KyNang,
    NgonNgu,
    NhomKyNang,
    PhienBanMoHinh,
    QuyDoiNgoaiNgu,
    ThamSoHeThong,
    TuDongNghia,
)
from .ho_so import (
    KICH_THUOC_TOI_DA,
    CvKyNang,
    HocVan,
    HoSoCV,
    KinhNghiem,
    NgoaiNguCV,
    ThongTinTrichXuat,
)
from .kieu import (
    DON_DA_KHEP,
    TAT_CA_ENUM,
    DeXuatPhongVan,
    DinhDangCV,
    HanhDong,
    HinhThucPhongVan,
    KetQuaTuyenDung,
    LoaiThongBao,
    LoaiTieuChi,
    MucDoKyNang,
    NguonTrichXuat,
    TrangThaiBocTach,
    TrangThaiDon,
    TrangThaiLich,
    TrangThaiTaiKhoan,
    TrangThaiViTri,
)
from .tuyen_dung import (
    ChiTietDiemKyNang,
    DanhGiaPhongVan,
    DongLoNhap,
    DonUngTuyen,
    KetQuaChamDiem,
    LichPhongVan,
    LoNhapCV,
    NguoiPhongVan,
    PhanHoiKetQua,
    QuyetDinhTuyenDung,
    TieuChiSangLoc,
    ViTriTuyenDung,
)

#: Thứ tự sinh tệp SQL, khớp với thứ tự chạy trong db/install.sh.
THU_TU_SCHEMA = ("core", "danh_muc", "ho_so", "tuyen_dung", "audit")

metadata = Base.metadata

__all__ = [
    "Base",
    "metadata",
    "SCHEMAS",
    "SEARCH_PATH",
    "THU_TU_SCHEMA",
    "ExtCitext",
    "PgName",
    "D_EMAIL",
    "D_DIEN_THOAI",
    "D_DIEM",
    "D_TY_LE",
    "TAT_CA_ENUM",
    "TAT_CA_DOMAIN",
    "DON_DA_KHEP",
    "KICH_THUOC_TOI_DA",
    # core
    "PhongBan", "NguoiDung", "VaiTro", "Quyen", "VaiTroQuyen", "NguoiDungVaiTro",
    "UngVien", "PhienDangNhap", "ThongBao", "ThuChoGui", "MaXacThuc",
    # danh_muc
    "NhomKyNang", "KyNang", "TuDongNghia", "NgonNgu", "QuyDoiNgoaiNgu",
    "BacHocVan", "ThamSoHeThong", "PhienBanMoHinh",
    # ho_so
    "HoSoCV", "ThongTinTrichXuat", "HocVan", "KinhNghiem", "CvKyNang", "NgoaiNguCV",
    # tuyen_dung
    "ViTriTuyenDung", "TieuChiSangLoc", "DonUngTuyen", "LoNhapCV", "DongLoNhap", "KetQuaChamDiem",
    "ChiTietDiemKyNang", "PhanHoiKetQua", "LichPhongVan", "NguoiPhongVan",
    "DanhGiaPhongVan", "QuyetDinhTuyenDung",
    # audit
    "NhatKyHoatDong", "NhatKyTruyCapCV", "ThongKeThienLech", "LanXemXepHang", "DongXemXepHang",
    # enum
    "TrangThaiTaiKhoan", "LoaiThongBao", "DinhDangCV", "TrangThaiBocTach",
    "NguonTrichXuat", "MucDoKyNang", "TrangThaiViTri", "LoaiTieuChi",
    "TrangThaiDon", "HinhThucPhongVan", "TrangThaiLich", "DeXuatPhongVan",
    "KetQuaTuyenDung", "HanhDong",
]
