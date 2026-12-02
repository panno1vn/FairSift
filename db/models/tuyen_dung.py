"""Schema ``tuyen_dung`` — vị trí, tiêu chí, đơn, chấm điểm, phỏng vấn, quyết định.

Ba khác biệt so với ERD ban đầu:
 1. DonUngTuyen – KetQuaChamDiem đổi từ 1–1 thành 1–N. Báo cáo nói khi tiêu chí
    đổi thì "ghi nhận phiên bản chấm mới" — 1–1 không làm được điều đó.
 2. Hai cột ky_nang_khop / ky_nang_con_thieu tách thành bảng chi tiết
    ``chi_tiet_diem_ky_nang``, vì phần giải thích cần nêu từng kỹ năng khớp bao
    nhiêu và khớp bằng cách nào.
 3. Thêm bảng ``phan_hoi_ket_qua`` cho nút "Báo sai kết quả" ở mục 6.5.
"""
from __future__ import annotations

import datetime as dt
import decimal
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import D_DIEM, D_DIEN_THOAI, D_EMAIL, D_TY_LE, Base, khoa_chinh, ngay_cap_nhat, ngay_tao
from .kieu import (
    DON_DA_KHEP,
    E_DE_XUAT_PHONG_VAN,
    E_DINH_DANG_CV,
    E_HINH_THUC_PHONG_VAN,
    E_KET_QUA_TUYEN_DUNG,
    E_LOAI_TIEU_CHI,
    E_NGUON_UNG_TUYEN,
    E_TRANG_THAI_DON,
    E_TRANG_THAI_DONG_NHAP,
    E_TRANG_THAI_LICH,
    E_TRANG_THAI_VI_TRI,
    DeXuatPhongVan,
    DinhDangCV,
    HinhThucPhongVan,
    KetQuaTuyenDung,
    LoaiTieuChi,
    NguonUngTuyen,
    TrangThaiDon,
    TrangThaiDongNhap,
    TrangThaiLich,
    TrangThaiViTri,
)

#: Điều kiện lọc của chỉ mục "một ứng viên chỉ có một đơn đang xử lý cho mỗi vị trí".
#: Sinh từ DON_DA_KHEP để danh sách trạng thái không bị chép tay hai chỗ.
_DON_DANG_XU_LY = "trang_thai NOT IN ({})".format(
    ", ".join(f"'{t.value}'" for t in DON_DA_KHEP)
)


class ViTriTuyenDung(Base):
    __tablename__ = "vi_tri_tuyen_dung"
    __table_args__ = (
        sa.CheckConstraint("length(btrim(tieu_de)) > 0"),
        sa.CheckConstraint("so_luong_can_tuyen > 0"),
        sa.CheckConstraint("muc_luong_tu >= 0"),
        sa.CheckConstraint("muc_luong_den >= 0"),
        sa.CheckConstraint(
            "muc_luong_tu IS NULL OR muc_luong_den IS NULL OR muc_luong_den >= muc_luong_tu",
            name="vi_tri_luong_ck",
        ),
        # Đã đăng thì bắt buộc phải có người duyệt: không ai tự duyệt tin của
        # mình bằng cách bỏ trống trường này.
        sa.CheckConstraint(
            "trang_thai <> 'dang_dang'"
            " OR (nguoi_duyet_id IS NOT NULL AND ngay_duyet IS NOT NULL"
            " AND ngay_dang IS NOT NULL)",
            name="vi_tri_da_duyet_ck",
        ),
        sa.CheckConstraint(
            "trang_thai <> 'bi_tu_choi' OR ly_do_tu_choi IS NOT NULL",
            name="vi_tri_tu_choi_ck",
        ),
        sa.Index("vi_tri_phong_ban_idx", "phong_ban_id", "trang_thai"),
        sa.Index("vi_tri_nguoi_tao_idx", "nguoi_tao_id"),
        # Cổng ứng viên chỉ liệt kê tin đang đăng, sắp xếp theo ngày đăng.
        sa.Index("vi_tri_dang_dang_idx", sa.text("ngay_dang DESC"),
                 postgresql_where=sa.text("trang_thai = 'dang_dang'")),
        {"schema": "tuyen_dung"},
    )

    vi_tri_id: Mapped[uuid.UUID] = khoa_chinh()
    ma_vi_tri: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    tieu_de: Mapped[str] = mapped_column(sa.Text, nullable=False)
    phong_ban_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.phong_ban.phong_ban_id"), nullable=False
    )
    mo_ta_cong_viec: Mapped[str] = mapped_column(sa.Text, nullable=False)
    yeu_cau: Mapped[str | None] = mapped_column(sa.Text)
    quyen_loi: Mapped[str | None] = mapped_column(sa.Text)
    so_luong_can_tuyen: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("1")
    )
    muc_luong_tu: Mapped[int | None] = mapped_column(sa.Integer)
    muc_luong_den: Mapped[int | None] = mapped_column(sa.Integer)
    dia_diem: Mapped[str | None] = mapped_column(sa.Text)
    nguoi_tao_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id"), nullable=False
    )
    nguoi_duyet_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    trang_thai: Mapped[TrangThaiViTri] = mapped_column(
        E_TRANG_THAI_VI_TRI, nullable=False, server_default=sa.text("'nhap'")
    )
    ly_do_tu_choi: Mapped[str | None] = mapped_column(sa.Text)
    han_nop_ho_so: Mapped[dt.date | None] = mapped_column(sa.Date)
    ngay_duyet: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    ngay_dang: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()

    tieu_chi: Mapped[list[TieuChiSangLoc]] = relationship(
        back_populates="vi_tri", cascade="all, delete-orphan"
    )
    don: Mapped[list[DonUngTuyen]] = relationship(back_populates="vi_tri")


class TieuChiSangLoc(Base):
    __tablename__ = "tieu_chi_sang_loc"
    __table_args__ = (
        # Mỗi loại tiêu chí phải trỏ đúng danh mục của nó, không để trống lung tung.
        sa.CheckConstraint(
            "(loai_tieu_chi = 'ky_nang'    AND ky_nang_id IS NOT NULL"
            " AND ngon_ngu_id IS NULL AND bac_id IS NULL)"
            " OR (loai_tieu_chi = 'ngoai_ngu'  AND ngon_ngu_id IS NOT NULL"
            " AND ky_nang_id IS NULL AND bac_id IS NULL)"
            " OR (loai_tieu_chi = 'hoc_van'    AND bac_id IS NOT NULL"
            " AND ky_nang_id IS NULL AND ngon_ngu_id IS NULL)"
            " OR (loai_tieu_chi = 'kinh_nghiem' AND ky_nang_id IS NULL"
            " AND ngon_ngu_id IS NULL AND bac_id IS NULL AND muc_yeu_cau IS NOT NULL)",
            name="tieu_chi_tham_chieu_ck",
        ),
        sa.Index("tieu_chi_vi_tri_idx", "vi_tri_id"),
        # Không khai trùng một kỹ năng hai lần cho cùng vị trí.
        sa.Index("tieu_chi_ky_nang_uq", "vi_tri_id", "ky_nang_id", unique=True,
                 postgresql_where=sa.text("ky_nang_id IS NOT NULL")),
        {"schema": "tuyen_dung"},
    )

    tieu_chi_id: Mapped[uuid.UUID] = khoa_chinh()
    vi_tri_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.vi_tri_tuyen_dung.vi_tri_id", ondelete="CASCADE"),
        nullable=False,
    )
    loai_tieu_chi: Mapped[LoaiTieuChi] = mapped_column(E_LOAI_TIEU_CHI, nullable=False)
    ky_nang_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("danh_muc.ky_nang.ky_nang_id")
    )
    ngon_ngu_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("danh_muc.ngon_ngu.ngon_ngu_id")
    )
    bac_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("danh_muc.bac_hoc_van.bac_id")
    )
    muc_yeu_cau: Mapped[decimal.Decimal | None] = mapped_column(
        sa.Numeric(6, 2),
        comment="Mức yêu cầu: số năm kinh nghiệm, bậc ngoại ngữ, mức thành thạo...",
    )
    mo_ta: Mapped[str | None] = mapped_column(sa.Text)
    bat_buoc: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    trong_so: Mapped[decimal.Decimal] = mapped_column(
        D_TY_LE, nullable=False,
        comment="Trọng số 0-1; tổng trọng số của một vị trí phải bằng 1 "
                "(kiểm tra bằng constraint trigger)",
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()

    vi_tri: Mapped[ViTriTuyenDung] = relationship(back_populates="tieu_chi")


class DonUngTuyen(Base):
    __tablename__ = "don_ung_tuyen"
    __table_args__ = (
        # Một ứng viên chỉ có một đơn đang xử lý cho mỗi vị trí; nộp CV mới thì
        # cập nhật cv_id của đơn cũ chứ không tạo đơn mới.
        sa.Index("don_dang_xu_ly_uq", "vi_tri_id", "ung_vien_id", unique=True,
                 postgresql_where=sa.text(_DON_DANG_XU_LY)),
        sa.Index("don_vi_tri_idx", "vi_tri_id", "trang_thai"),
        sa.Index("don_ung_vien_idx", "ung_vien_id", sa.text("ngay_nop DESC")),
        sa.Index("don_phu_trach_idx", "nguoi_phu_trach_id",
                 postgresql_where=sa.text("nguoi_phu_trach_id IS NOT NULL")),
        sa.Index("don_cv_idx", "cv_id"),
        {"schema": "tuyen_dung"},
    )

    don_id: Mapped[uuid.UUID] = khoa_chinh()
    vi_tri_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.vi_tri_tuyen_dung.vi_tri_id"), nullable=False
    )
    ung_vien_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.ung_vien.ung_vien_id"), nullable=False
    )
    cv_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("ho_so.ho_so_cv.cv_id"), nullable=False
    )
    trang_thai: Mapped[TrangThaiDon] = mapped_column(
        E_TRANG_THAI_DON, nullable=False, server_default=sa.text("'moi_nop'")
    )
    thu_tuyen: Mapped[str | None] = mapped_column(
        sa.Text, comment="Thư giới thiệu ứng viên tự viết"
    )
    ghi_chu: Mapped[str | None] = mapped_column(
        sa.Text, comment="Ghi chú nội bộ của chuyên viên tuyển dụng"
    )
    nguoi_phu_trach_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    nguon_ung_tuyen: Mapped[NguonUngTuyen] = mapped_column(
        E_NGUON_UNG_TUYEN, nullable=False, server_default=sa.text("'trang_cong_ty'"),
        comment="Kênh đưa ứng viên tới: link ?nguon= trên tin đăng ở TopCV, LinkedIn…",
    )
    nguoi_nhap_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id"),
        comment="Chuyên viên nhập hộ (lô nhập CV); NULL = ứng viên tự nộp",
    )
    ngay_vao_phong_van: Mapped[dt.datetime | None] = mapped_column(
        sa.DateTime(timezone=True),
        comment="Lần đầu đơn vào vòng phỏng vấn — mốc của phễu tuyển dụng, giữ lại cả khi đơn bị loại sau đó (0012)",
    )
    ngay_nop: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()

    vi_tri: Mapped[ViTriTuyenDung] = relationship(back_populates="don")
    ket_qua_cham_diem: Mapped[list[KetQuaChamDiem]] = relationship(
        back_populates="don", cascade="all, delete-orphan"
    )
    lich_phong_van: Mapped[list[LichPhongVan]] = relationship(
        back_populates="don", cascade="all, delete-orphan"
    )


#: Giới hạn một lô nhập (kế hoạch cải tiến đợt 2, giai đoạn 1b) — API kiểm trước, CHECK giữ lại.
SO_TEP_TOI_DA_MOT_LO = 50


class LoNhapCV(Base):
    """Một lần chuyên viên nhập CV hàng loạt vào một tin (CV tải về từ TopCV, VietnamWorks, đính kèm email…).

    Lô và từng dòng là **căn cứ thu thập** của hồ sơ nhập hộ (Luật Bảo vệ dữ liệu cá nhân 2025, Điều 25): ai nhập, lúc nào, từ kênh
    nào. Không có cột trạng thái — trạng thái của lô suy ra từ các dòng."""

    __tablename__ = "lo_nhap_cv"
    __table_args__ = (
        sa.CheckConstraint(f"so_tep BETWEEN 1 AND {SO_TEP_TOI_DA_MOT_LO}"),
        sa.Index("lo_nhap_vi_tri_idx", "vi_tri_id", sa.text("ngay_tao DESC")),
        {"schema": "tuyen_dung"},
    )

    lo_id: Mapped[uuid.UUID] = khoa_chinh()
    vi_tri_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.vi_tri_tuyen_dung.vi_tri_id"), nullable=False
    )
    nguon_ung_tuyen: Mapped[NguonUngTuyen] = mapped_column(E_NGUON_UNG_TUYEN, nullable=False)
    nguoi_nhap_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id"), nullable=False
    )
    so_tep: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    ghi_chu: Mapped[str | None] = mapped_column(sa.Text)
    ngay_tao: Mapped[dt.datetime] = ngay_tao()

    dong: Mapped[list[DongLoNhap]] = relationship(back_populates="lo", cascade="all, delete-orphan")


class DongLoNhap(Base):
    """Một tệp trong lô nhập. Worker AI chỉ đọc họ tên / email / SĐT trên tệp (không tạo tài khoản); chuyên
    viên xác nhận qua hàm ``ho_so.nhap_cv_ho`` thì dòng mới thành hồ sơ CV + đơn ứng tuyển."""

    __tablename__ = "dong_lo_nhap"
    __table_args__ = (
        sa.UniqueConstraint("lo_id", "thu_tu"),
        sa.CheckConstraint("kich_thuoc_byte > 0 AND kich_thuoc_byte <= 5 * 1024 * 1024"),   # như ho_so_cv
        sa.CheckConstraint("octet_length(ma_bam_tep) = 32"),
        sa.CheckConstraint("so_lan_thu BETWEEN 0 AND 3"),
        sa.CheckConstraint(
            "trang_thai <> 'da_nhap' OR (ung_vien_id IS NOT NULL AND cv_id IS NOT NULL AND don_id IS NOT NULL)",
            name="dong_lo_nhap_da_nhap_ck",
        ),
        sa.CheckConstraint(
            "trang_thai <> 'da_co_don' OR (ung_vien_id IS NOT NULL AND don_id IS NOT NULL)",
            name="dong_lo_nhap_da_co_don_ck",
        ),
        sa.CheckConstraint(
            "trang_thai NOT IN ('loi_doc', 'bo_qua') OR loi IS NOT NULL",
            name="dong_lo_nhap_co_ly_do_ck",
        ),
        # Hàng đợi đọc liên hệ của worker.
        sa.Index("dong_lo_nhap_hang_doi_idx", "ngay_tao",
                 postgresql_where=sa.text("trang_thai = 'cho_doc'")),
        {"schema": "tuyen_dung"},
    )

    dong_id: Mapped[uuid.UUID] = khoa_chinh()
    lo_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.lo_nhap_cv.lo_id", ondelete="CASCADE"), nullable=False
    )
    thu_tu: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    ten_tep: Mapped[str] = mapped_column(sa.Text, nullable=False)
    khoa_luu_tru: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    dinh_dang: Mapped[DinhDangCV] = mapped_column(E_DINH_DANG_CV, nullable=False)
    kich_thuoc_byte: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    ma_bam_tep: Mapped[bytes] = mapped_column(postgresql.BYTEA, nullable=False)
    trang_thai: Mapped[TrangThaiDongNhap] = mapped_column(
        E_TRANG_THAI_DONG_NHAP, nullable=False, server_default=sa.text("'cho_doc'")
    )
    so_lan_thu: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("0")
    )
    # Worker ghi, chỉ chuyên viên đọc được (quyền theo cột): dis_dich_vu_ai không đọc lại họ tên.
    ho_ten_doc_duoc: Mapped[str | None] = mapped_column(sa.Text)
    email_doc_duoc: Mapped[str | None] = mapped_column(D_EMAIL)
    sdt_doc_duoc: Mapped[str | None] = mapped_column(D_DIEN_THOAI)
    loi: Mapped[str | None] = mapped_column(sa.Text, comment="Lý do đọc lỗi / bỏ qua")
    ung_vien_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("core.ung_vien.ung_vien_id"))
    cv_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("ho_so.ho_so_cv.cv_id"))
    don_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("tuyen_dung.don_ung_tuyen.don_id"))
    nguoi_xac_nhan_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    ngay_xac_nhan: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    ngay_xoa_tep: Mapped[dt.datetime | None] = mapped_column(
        sa.DateTime(timezone=True),
        comment="Lúc worker xoá tệp của dòng không thành CV (hết hạn giữ tệp lô nhập, 0017) và gỡ liên hệ đọc được",
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()

    lo: Mapped[LoNhapCV] = relationship(back_populates="dong")


class KetQuaChamDiem(Base):
    __tablename__ = "ket_qua_cham_diem"
    __table_args__ = (
        sa.CheckConstraint("phien_ban_cham > 0"),
        sa.CheckConstraint("thu_hang IS NULL OR thu_hang > 0"),
        sa.CheckConstraint("thoi_gian_xu_ly_ms >= 0"),
        sa.CheckConstraint(
            "dat_tieu_chi_bat_buoc OR cardinality(ly_do_khong_dat) > 0",
            name="cham_diem_ly_do_ck",
        ),
        # Hai cách chấm chạy song song để đối chứng — xem mục 6.5 của báo cáo.
        sa.CheckConstraint("nguon_cham IN ('cong_thuc', 'mo_hinh')"),
        sa.UniqueConstraint("don_id", "nguon_cham", "phien_ban_cham"),
        # Mỗi đơn có đúng một kết quả "mới nhất" CHO MỖI NGUỒN CHẤM.
        sa.Index("cham_diem_moi_nhat_uq", "don_id", "nguon_cham", unique=True,
                 postgresql_where=sa.text("la_ban_moi_nhat")),
        # Chỉ mục phục vụ màn hình bảng xếp hạng: 1.000 hồ sơ phải tải dưới 2 giây.
        sa.Index("cham_diem_xep_hang_idx", "don_id", "nguon_cham",
                 sa.text("diem_tong DESC"),
                 postgresql_where=sa.text("la_ban_moi_nhat")),
        {"schema": "tuyen_dung"},
    )

    cham_diem_id: Mapped[uuid.UUID] = khoa_chinh()
    don_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.don_ung_tuyen.don_id", ondelete="CASCADE"),
        nullable=False,
    )
    trich_xuat_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("ho_so.thong_tin_trich_xuat.trich_xuat_id"), nullable=False
    )
    phien_ban_cham: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("1")
    )
    nguon_cham: Mapped[str] = mapped_column(
        sa.Text, nullable=False, server_default=sa.text("'cong_thuc'"),
        comment="'cong_thuc' = công thức trọng số (đối chứng); "
                "'mo_hinh' = mô hình xếp hạng đã huấn luyện",
    )

    # Giai đoạn 1: lọc theo tiêu chí bắt buộc. KHÔNG loại hồ sơ, chỉ đánh dấu.
    dat_tieu_chi_bat_buoc: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.true()
    )
    ly_do_khong_dat: Mapped[list[str]] = mapped_column(
        postgresql.ARRAY(sa.Text), nullable=False, server_default=sa.text("'{}'"),
        comment="Lý do không đạt tiêu chí bắt buộc. Hồ sơ vẫn giữ trong danh sách, "
                "hệ thống không tự loại",
    )

    # Giai đoạn 2: điểm thành phần và điểm tổng, thang 0 – 100.
    diem_ky_nang: Mapped[decimal.Decimal] = mapped_column(D_DIEM, nullable=False)
    diem_kinh_nghiem: Mapped[decimal.Decimal] = mapped_column(D_DIEM, nullable=False)
    diem_hoc_van: Mapped[decimal.Decimal] = mapped_column(D_DIEM, nullable=False)
    diem_ngoai_ngu: Mapped[decimal.Decimal] = mapped_column(D_DIEM, nullable=False)
    diem_tong: Mapped[decimal.Decimal] = mapped_column(D_DIEM, nullable=False)
    trong_so_da_dung: Mapped[dict] = mapped_column(
        postgresql.JSONB, nullable=False,
        comment="Trọng số thực tế đã dùng, chụp lại tại thời điểm chấm "
                "để tái lập kết quả. Với nguon_cham = 'mo_hinh' đây là trọng số "
                "đưa vào mô hình dưới dạng đặc trưng",
    )
    thu_hang: Mapped[int | None] = mapped_column(sa.Integer)

    giai_thich: Mapped[str] = mapped_column(sa.Text, nullable=False)
    phien_ban_mo_hinh_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("danh_muc.phien_ban_mo_hinh.phien_ban_id"), nullable=False
    )
    thoi_gian_xu_ly_ms: Mapped[int | None] = mapped_column(sa.Integer)
    la_ban_moi_nhat: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.true()
    )
    ngay_cham: Mapped[dt.datetime] = ngay_tao()

    don: Mapped[DonUngTuyen] = relationship(back_populates="ket_qua_cham_diem")
    chi_tiet: Mapped[list[ChiTietDiemKyNang]] = relationship(
        back_populates="cham_diem", cascade="all, delete-orphan"
    )


class ChiTietDiemKyNang(Base):
    __tablename__ = "chi_tiet_diem_ky_nang"
    __table_args__ = (
        # Cách khớp, đúng theo bảng công thức chấm điểm trong báo cáo:
        #   ten_chuan = 1,0 | tu_dong_nghia = 0,9 | ngu_nghia = cosine | khong_khop = 0
        sa.CheckConstraint(
            "cach_khop IN ('ten_chuan', 'tu_dong_nghia', 'ngu_nghia', 'khong_khop')"
        ),
        sa.UniqueConstraint("cham_diem_id", "tieu_chi_id"),
        sa.Index("chi_tiet_diem_cham_idx", "cham_diem_id"),
        # Danh sách kỹ năng còn thiếu của một hồ sơ.
        sa.Index("chi_tiet_diem_thieu_idx", "cham_diem_id",
                 postgresql_where=sa.text("cach_khop = 'khong_khop'")),
        {"schema": "tuyen_dung"},
    )

    chi_tiet_id: Mapped[uuid.UUID] = khoa_chinh()
    cham_diem_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.ket_qua_cham_diem.cham_diem_id", ondelete="CASCADE"),
        nullable=False,
    )
    # Tiêu chí bị xoá sau khi đã chấm thì dòng chi tiết cũ vẫn giữ (kỹ năng, cách khớp, điểm góp),
    # chỉ mất liên kết tới tiêu chí. Trước đây khoá ngoại không có ON DELETE nên một khi đã chấm thì
    # không xoá được tiêu chí nào (migration 0007).
    tieu_chi_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("tuyen_dung.tieu_chi_sang_loc.tieu_chi_id", ondelete="SET NULL")
    )
    ky_nang_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("danh_muc.ky_nang.ky_nang_id")
    )
    cach_khop: Mapped[str] = mapped_column(sa.Text, nullable=False)
    muc_khop: Mapped[decimal.Decimal] = mapped_column(D_TY_LE, nullable=False)
    diem_dong_gop: Mapped[decimal.Decimal] = mapped_column(D_DIEM, nullable=False)
    ghi_chu: Mapped[str | None] = mapped_column(sa.Text)

    cham_diem: Mapped[KetQuaChamDiem] = relationship(back_populates="chi_tiet")


class PhanHoiKetQua(Base):
    """Nút "Báo sai kết quả" ở mục 6.5 của báo cáo."""

    __tablename__ = "phan_hoi_ket_qua"
    __table_args__ = (
        sa.CheckConstraint(
            "loai_loi IN ('trich_xuat_sai', 'thieu_ky_nang',"
            " 'khop_sai_ky_nang', 'diem_khong_hop_ly', 'khac')"
        ),
        sa.Index("phan_hoi_chua_xu_ly_idx", sa.text("ngay_bao DESC"),
                 postgresql_where=sa.text("da_xu_ly = false")),
        {"schema": "tuyen_dung"},
    )

    phan_hoi_id: Mapped[uuid.UUID] = khoa_chinh()
    cham_diem_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.ket_qua_cham_diem.cham_diem_id", ondelete="CASCADE"),
        nullable=False,
    )
    nguoi_bao_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id"), nullable=False
    )
    loai_loi: Mapped[str] = mapped_column(sa.Text, nullable=False)
    mo_ta: Mapped[str] = mapped_column(sa.Text, nullable=False)
    da_xu_ly: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    nguoi_xu_ly_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    ket_qua_xu_ly: Mapped[str | None] = mapped_column(sa.Text)
    ngay_bao: Mapped[dt.datetime] = ngay_tao()
    ngay_xu_ly: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))


class LichPhongVan(Base):
    __tablename__ = "lich_phong_van"
    __table_args__ = (
        sa.CheckConstraint("vong_phong_van BETWEEN 1 AND 5"),
        sa.CheckConstraint("thoi_luong_phut BETWEEN 15 AND 480"),
        sa.CheckConstraint("length(phan_hoi_ung_vien) <= 1000"),
        sa.CheckConstraint("lan_moi >= 0"),
        # Mỗi vòng một lịch còn hiệu lực; lịch đã huỷ không giữ chỗ vòng — huỷ rồi đặt lại được (0012).
        sa.Index("lich_vong_con_hieu_luc_uq", "don_id", "vong_phong_van", unique=True,
                 postgresql_where=sa.text("trang_thai <> 'da_huy'")),
        sa.CheckConstraint(
            "hinh_thuc = 'dien_thoai' OR dia_diem_hoac_link IS NOT NULL",
            name="lich_truc_tuyen_co_link_ck",
        ),
        sa.Index("lich_don_idx", "don_id"),
        sa.Index("lich_thoi_gian_idx", "thoi_gian_bat_dau",
                 postgresql_where=sa.text(
                     "trang_thai NOT IN ('da_huy', 'hoan_thanh')"
                 )),
        {"schema": "tuyen_dung"},
    )

    lich_id: Mapped[uuid.UUID] = khoa_chinh()
    don_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.don_ung_tuyen.don_id", ondelete="CASCADE"),
        nullable=False,
    )
    vong_phong_van: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("1")
    )
    thoi_gian_bat_dau: Mapped[dt.datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False
    )
    thoi_luong_phut: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("60")
    )
    # Khoảng [bắt đầu, kết thúc) dùng cho ràng buộc chống trùng lịch. Không dùng
    # cột sinh được vì "timestamptz + interval" phụ thuộc múi giờ nên PostgreSQL
    # coi là không bất biến; thay bằng trigger tuyen_dung.dat_khoang_lich().
    khoang_thoi_gian: Mapped[object] = mapped_column(
        postgresql.TSTZRANGE, nullable=False
    )
    hinh_thuc: Mapped[HinhThucPhongVan] = mapped_column(
        E_HINH_THUC_PHONG_VAN, nullable=False
    )
    dia_diem_hoac_link: Mapped[str | None] = mapped_column(sa.Text)
    trang_thai: Mapped[TrangThaiLich] = mapped_column(
        E_TRANG_THAI_LICH, nullable=False, server_default=sa.text("'da_len_lich'")
    )
    ghi_chu: Mapped[str | None] = mapped_column(
        sa.Text, comment="Lời nhắn gửi ứng viên, in trong thư mời (mang giấy tờ gì, hỏi ai ở lễ tân…)"
    )
    phan_hoi_ung_vien: Mapped[str | None] = mapped_column(
        sa.Text, comment="Lý do ứng viên xin đổi lịch, hoặc lời nhắn khi xác nhận"
    )
    lan_moi: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("0"),
        comment="Số lần đã gửi thư mời — SEQUENCE của tệp .ics, để lịch Outlook / Google thay sự kiện cũ",
    )
    nguoi_tao_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id"), nullable=False
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()

    don: Mapped[DonUngTuyen] = relationship(back_populates="lich_phong_van")
    nguoi_phong_van: Mapped[list[NguoiPhongVan]] = relationship(
        back_populates="lich", cascade="all, delete-orphan"
    )


class NguoiPhongVan(Base):
    __tablename__ = "nguoi_phong_van"
    __table_args__ = (
        sa.CheckConstraint(
            "vai_tro_phong_van IN ('chu_tri', 'nguoi_phong_van', 'quan_sat')"
        ),
        # Một người không thể ngồi hai phòng phỏng vấn cùng lúc.
        postgresql.ExcludeConstraint(
            ("nguoi_dung_id", "="),
            ("khoang_thoi_gian", "&&"),
            using="gist",
        ),
        sa.Index("nguoi_pv_nguoi_dung_idx", "nguoi_dung_id"),
        {"schema": "tuyen_dung"},
    )

    lich_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.lich_phong_van.lich_id", ondelete="CASCADE"),
        primary_key=True,
    )
    nguoi_dung_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id"), primary_key=True
    )
    vai_tro_phong_van: Mapped[str] = mapped_column(
        sa.Text, nullable=False, server_default=sa.text("'nguoi_phong_van'")
    )
    da_xac_nhan: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    khoang_thoi_gian: Mapped[object] = mapped_column(
        postgresql.TSTZRANGE, nullable=False,
        comment="Cùng khoảng thời gian với lịch, để chặn xếp trùng hai cuộc phỏng vấn",
    )

    lich: Mapped[LichPhongVan] = relationship(back_populates="nguoi_phong_van")


class DanhGiaPhongVan(Base):
    __tablename__ = "danh_gia_phong_van"
    __table_args__ = (
        sa.CheckConstraint("diem_chuyen_mon BETWEEN 1 AND 10"),
        sa.CheckConstraint("diem_thai_do BETWEEN 1 AND 10"),
        sa.CheckConstraint("diem_giao_tiep BETWEEN 1 AND 10"),
        sa.CheckConstraint("length(btrim(nhan_xet)) >= 10"),
        # Mỗi người phỏng vấn nộp đúng một phiếu cho một cuộc phỏng vấn.
        sa.UniqueConstraint("lich_id", "nguoi_danh_gia_id"),
        # Chỉ người được phân công mới chấm được (khoá ngoại ghép).
        sa.ForeignKeyConstraint(
            ["lich_id", "nguoi_danh_gia_id"],
            ["tuyen_dung.nguoi_phong_van.lich_id",
             "tuyen_dung.nguoi_phong_van.nguoi_dung_id"],
        ),
        sa.Index("danh_gia_lich_idx", "lich_id"),
        {"schema": "tuyen_dung"},
    )

    danh_gia_id: Mapped[uuid.UUID] = khoa_chinh()
    lich_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.lich_phong_van.lich_id", ondelete="CASCADE"),
        nullable=False,
    )
    nguoi_danh_gia_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id"), nullable=False
    )
    diem_chuyen_mon: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    diem_thai_do: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    diem_giao_tiep: Mapped[int | None] = mapped_column(sa.SmallInteger)
    nhan_xet: Mapped[str] = mapped_column(sa.Text, nullable=False)
    de_xuat: Mapped[DeXuatPhongVan] = mapped_column(
        E_DE_XUAT_PHONG_VAN, nullable=False
    )
    ngay_danh_gia: Mapped[dt.datetime] = ngay_tao()


class QuyetDinhTuyenDung(Base):
    __tablename__ = "quyet_dinh_tuyen_dung"
    __table_args__ = (
        sa.CheckConstraint("length(btrim(ly_do)) >= 10"),
        sa.CheckConstraint("diem_phong_van BETWEEN 0 AND 10"),
        sa.CheckConstraint("muc_luong_de_xuat >= 0"),
        sa.CheckConstraint(
            "ung_vien_phan_hoi IS NULL"
            " OR ung_vien_phan_hoi IN ('dong_y', 'tu_choi', 'chua_phan_hoi')"
        ),
        sa.CheckConstraint(
            "ket_qua <> 'trung_tuyen' OR muc_luong_de_xuat IS NOT NULL",
            name="quyet_dinh_luong_ck",
        ),
        sa.Index("quyet_dinh_nguoi_qd_idx", "nguoi_quyet_dinh_id"),
        {"schema": "tuyen_dung"},
    )

    quyet_dinh_id: Mapped[uuid.UUID] = khoa_chinh()
    don_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("tuyen_dung.don_ung_tuyen.don_id", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    nguoi_quyet_dinh_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id"), nullable=False
    )
    ket_qua: Mapped[KetQuaTuyenDung] = mapped_column(
        E_KET_QUA_TUYEN_DUNG, nullable=False
    )
    ly_do: Mapped[str] = mapped_column(sa.Text, nullable=False)
    diem_ho_so: Mapped[decimal.Decimal | None] = mapped_column(
        D_DIEM, comment="Điểm hồ sơ tại thời điểm quyết định, chụp lại để đối chiếu"
    )
    diem_phong_van: Mapped[decimal.Decimal | None] = mapped_column(sa.Numeric(4, 2))
    muc_luong_de_xuat: Mapped[int | None] = mapped_column(sa.Integer)
    ngay_du_kien_nhan_viec: Mapped[dt.date | None] = mapped_column(sa.Date)
    ung_vien_phan_hoi: Mapped[str | None] = mapped_column(sa.Text)
    ngay_quyet_dinh: Mapped[dt.datetime] = ngay_tao()
