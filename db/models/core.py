"""Schema ``core`` — tài khoản, phòng ban, vai trò, quyền, phiên, thông báo.

ERD ban đầu để vai trò là MỘT CỘT trong NguoiDung. Ở mức vật lý nó tách thành
bốn bảng (vai_tro, quyen, vai_tro_quyen, nguoi_dung_vai_tro) để một người giữ
được nhiều vai trò, vai trò có phạm vi phòng ban và có thời hạn hiệu lực.
Xem mục 6.4 của báo cáo và trang 8 của tệp .drawio.
"""
from __future__ import annotations

import datetime as dt
import decimal
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    D_DIEN_THOAI,
    D_EMAIL,
    Base,
    PgName,
    khoa_chinh,
    ngay_cap_nhat,
    ngay_tao,
)
from .kieu import (
    E_LOAI_THONG_BAO,
    E_LOAI_THU,
    E_MUC_DICH_MA,
    E_NGUON_TAI_KHOAN,
    E_TRANG_THAI_TAI_KHOAN,
    E_TRANG_THAI_THU,
    LoaiThongBao,
    LoaiThu,
    MucDichMa,
    NguonTaiKhoan,
    TrangThaiTaiKhoan,
    TrangThaiThu,
)


class PhongBan(Base):
    __tablename__ = "phong_ban"
    __table_args__ = (
        sa.CheckConstraint("ma_phong_ban ~ '^[A-Z0-9_]{2,20}$'"),
        sa.CheckConstraint("length(btrim(ten_phong_ban)) > 0"),
        {
            "schema": "core",
            "comment": "Phòng ban — dùng làm phạm vi phân quyền cho trưởng bộ phận "
                       "và chuyên viên tuyển dụng",
        },
    )

    phong_ban_id: Mapped[uuid.UUID] = khoa_chinh()
    ma_phong_ban: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    ten_phong_ban: Mapped[str] = mapped_column(sa.Text, nullable=False)
    phong_ban_cha_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.phong_ban.phong_ban_id")
    )
    dang_hoat_dong: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.true()
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()

    phong_ban_cha: Mapped[PhongBan | None] = relationship(remote_side=[phong_ban_id])


class NguoiDung(Base):
    __tablename__ = "nguoi_dung"
    __table_args__ = (
        sa.CheckConstraint("length(btrim(ho_ten)) BETWEEN 2 AND 150"),
        sa.CheckConstraint(
            "thuat_toan_bam IN ('bcrypt', 'argon2id', 'scrypt')"
        ),
        sa.CheckConstraint("so_lan_dang_nhap_sai >= 0"),
        sa.CheckConstraint(
            "dong_y_xu_ly_dlcn = false OR ngay_dong_y_dlcn IS NOT NULL",
            name="nguoi_dung_dong_y_dlcn_ck",
        ),
        sa.CheckConstraint(
            "khoa_den IS NULL OR trang_thai <> 'dang_hoat_dong' OR khoa_den > ngay_tao",
            name="nguoi_dung_khoa_den_ck",
        ),
        # Tài khoản do chuyên viên nhập hộ chưa có mật khẩu (cho_kich_hoat); đã hoạt động mà đăng nhập bằng
        # mật khẩu thì phải có mật khẩu — chỉ tài khoản SSO được để trống.
        sa.CheckConstraint(
            "mat_khau_hash IS NOT NULL OR trang_thai <> 'dang_hoat_dong' OR nguon_tai_khoan = 'sso'",
            name="nguoi_dung_mat_khau_ck",
        ),
        # Email chỉ duy nhất trong số tài khoản chưa xoá — xoá mềm rồi thì
        # đăng ký lại bằng chính địa chỉ đó được.
        sa.Index("nguoi_dung_email_uq", "email", unique=True,
                 postgresql_where=sa.text("ngay_xoa IS NULL")),
        sa.Index("nguoi_dung_phong_ban_idx", "phong_ban_id",
                 postgresql_where=sa.text("ngay_xoa IS NULL")),
        sa.Index("nguoi_dung_trang_thai_idx", "trang_thai",
                 postgresql_where=sa.text("ngay_xoa IS NULL")),
        {"schema": "core"},
    )

    nguoi_dung_id: Mapped[uuid.UUID] = khoa_chinh()
    ho_ten: Mapped[str] = mapped_column(sa.Text, nullable=False)
    email: Mapped[str] = mapped_column(D_EMAIL, nullable=False)
    mat_khau_hash: Mapped[str | None] = mapped_column(
        sa.Text,
        comment="Chuỗi băm mật khẩu, không bao giờ lưu mật khẩu gốc; NULL = chưa đặt (tài khoản nhập hộ, SSO)",
    )
    # Thuật toán băm được ghi lại để còn nâng cấp dần (bcrypt -> argon2id).
    thuat_toan_bam: Mapped[str] = mapped_column(
        sa.Text, nullable=False, server_default=sa.text("'bcrypt'")
    )
    so_dien_thoai: Mapped[str | None] = mapped_column(D_DIEN_THOAI)
    phong_ban_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.phong_ban.phong_ban_id")
    )
    trang_thai: Mapped[TrangThaiTaiKhoan] = mapped_column(
        E_TRANG_THAI_TAI_KHOAN, nullable=False,
        server_default=sa.text("'cho_kich_hoat'"),
    )
    nguon_tai_khoan: Mapped[NguonTaiKhoan] = mapped_column(
        E_NGUON_TAI_KHOAN, nullable=False, server_default=sa.text("'tu_dang_ky'"),
    )
    ngay_xac_minh_email: Mapped[dt.datetime | None] = mapped_column(
        sa.DateTime(timezone=True),
        comment="Lúc chủ email bấm đường dẫn gửi tới email đó (xác minh / đặt mật khẩu); NULL = chưa xác minh",
    )
    bat_xac_thuc_2_lop: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    so_lan_dang_nhap_sai: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("0")
    )
    khoa_den: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    lan_dang_nhap_cuoi: Mapped[dt.datetime | None] = mapped_column(
        sa.DateTime(timezone=True)
    )
    ngay_doi_mat_khau: Mapped[dt.datetime] = ngay_tao()
    # Luật Bảo vệ dữ liệu cá nhân 2025 (thay Nghị định 13/2023): ghi nhận việc đồng ý xử lý dữ liệu cá nhân.
    dong_y_xu_ly_dlcn: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    ngay_dong_y_dlcn: Mapped[dt.datetime | None] = mapped_column(
        sa.DateTime(timezone=True)
    )
    nguoi_tao_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()
    # Xoá mềm: giữ lại để nhật ký và báo cáo cũ không bị đứt tham chiếu.
    ngay_xoa: Mapped[dt.datetime | None] = mapped_column(
        sa.DateTime(timezone=True),
        comment="Xoá mềm; toàn bộ truy vấn nghiệp vụ phải lọc ngay_xoa IS NULL",
    )

    phong_ban: Mapped[PhongBan | None] = relationship(foreign_keys=[phong_ban_id])
    vai_tro_duoc_gan: Mapped[list[NguoiDungVaiTro]] = relationship(
        back_populates="nguoi_dung",
        foreign_keys="NguoiDungVaiTro.nguoi_dung_id",
        cascade="all, delete-orphan",
    )
    ung_vien: Mapped[UngVien | None] = relationship(back_populates="nguoi_dung")


class VaiTro(Base):
    __tablename__ = "vai_tro"
    __table_args__ = (
        sa.CheckConstraint("ma_vai_tro ~ '^[a-z][a-z0-9_]{2,39}$'"),
        {"schema": "core"},
    )

    vai_tro_id: Mapped[uuid.UUID] = khoa_chinh()
    ma_vai_tro: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    ten_vai_tro: Mapped[str] = mapped_column(sa.Text, nullable=False)
    mo_ta: Mapped[str | None] = mapped_column(sa.Text)
    role_database: Mapped[str] = mapped_column(
        PgName, nullable=False,
        comment="Tên ROLE trong PostgreSQL, ví dụ dis_tuyen_dung — "
                "nối tầng ứng dụng với tầng database",
    )
    # Vai trò hệ thống thì không cho xoá, chỉ cho sửa mô tả.
    la_vai_tro_he_thong: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()

    quyen_duoc_gan: Mapped[list[VaiTroQuyen]] = relationship(
        back_populates="vai_tro", cascade="all, delete-orphan"
    )


class Quyen(Base):
    __tablename__ = "quyen"
    __table_args__ = (
        # Mã quyền theo dạng <đối tượng>.<hành động>, ví dụ: vi_tri.duyet
        sa.CheckConstraint("ma_quyen ~ '^[a-z][a-z0-9_]*\\.[a-z][a-z0-9_]*$'"),
        sa.CheckConstraint(
            "ma_quyen = doi_tuong || '.' || hanh_dong", name="quyen_ma_khop_ck"
        ),
        sa.Index("quyen_doi_tuong_idx", "doi_tuong"),
        {"schema": "core"},
    )

    quyen_id: Mapped[uuid.UUID] = khoa_chinh()
    ma_quyen: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    doi_tuong: Mapped[str] = mapped_column(sa.Text, nullable=False)
    hanh_dong: Mapped[str] = mapped_column(sa.Text, nullable=False)
    mo_ta: Mapped[str] = mapped_column(sa.Text, nullable=False)
    ngay_tao: Mapped[dt.datetime] = ngay_tao()


class VaiTroQuyen(Base):
    """Vai trò – quyền (N–N)."""

    __tablename__ = "vai_tro_quyen"
    __table_args__ = (
        sa.Index("vai_tro_quyen_quyen_idx", "quyen_id"),
        {"schema": "core"},
    )

    vai_tro_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.vai_tro.vai_tro_id", ondelete="CASCADE"), primary_key=True
    )
    quyen_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.quyen.quyen_id", ondelete="CASCADE"), primary_key=True
    )
    nguoi_gan_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    ngay_gan: Mapped[dt.datetime] = ngay_tao()

    vai_tro: Mapped[VaiTro] = relationship(back_populates="quyen_duoc_gan")
    quyen: Mapped[Quyen] = relationship()


class NguoiDungVaiTro(Base):
    """Người dùng – vai trò (N–N), có phạm vi phòng ban và thời hạn hiệu lực."""

    __tablename__ = "nguoi_dung_vai_tro"
    __table_args__ = (
        sa.CheckConstraint(
            "hieu_luc_den IS NULL OR hieu_luc_den > hieu_luc_tu", name="ndvt_hieu_luc_ck"
        ),
        sa.Index("ndvt_vai_tro_idx", "vai_tro_id"),
        sa.Index("ndvt_pham_vi_idx", "pham_vi_phong_ban_id",
                 postgresql_where=sa.text("pham_vi_phong_ban_id IS NOT NULL")),
        {
            "schema": "core",
            "comment": "Gán vai trò cho người dùng, có phạm vi phòng ban "
                       "và thời hạn hiệu lực",
        },
    )

    nguoi_dung_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id", ondelete="CASCADE"),
        primary_key=True,
    )
    vai_tro_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.vai_tro.vai_tro_id", ondelete="RESTRICT"), primary_key=True
    )
    # Phạm vi: NULL = toàn hệ thống, có giá trị = chỉ trong phòng ban đó.
    pham_vi_phong_ban_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.phong_ban.phong_ban_id")
    )
    hieu_luc_tu: Mapped[dt.datetime] = ngay_tao()
    hieu_luc_den: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    nguoi_gan_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    ghi_chu: Mapped[str | None] = mapped_column(sa.Text)

    nguoi_dung: Mapped[NguoiDung] = relationship(
        back_populates="vai_tro_duoc_gan", foreign_keys=[nguoi_dung_id]
    )
    vai_tro: Mapped[VaiTro] = relationship()
    pham_vi_phong_ban: Mapped[PhongBan | None] = relationship()


class UngVien(Base):
    __tablename__ = "ung_vien"
    __table_args__ = (
        sa.CheckConstraint(
            "ngay_sinh IS NULL OR ngay_sinh BETWEEN DATE '1940-01-01' AND CURRENT_DATE"
        ),
        sa.CheckConstraint("tong_nam_kinh_nghiem BETWEEN 0 AND 60"),
        sa.Index("ung_vien_het_han_idx", "ngay_het_han_luu",
                 postgresql_where=sa.text("ngay_het_han_luu IS NOT NULL")),
        {"schema": "core"},
    )

    ung_vien_id: Mapped[uuid.UUID] = khoa_chinh()
    nguoi_dung_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    ngay_sinh: Mapped[dt.date | None] = mapped_column(sa.Date)
    dia_chi: Mapped[str | None] = mapped_column(sa.Text)
    tinh_thanh: Mapped[str | None] = mapped_column(sa.Text)
    tong_nam_kinh_nghiem: Mapped[decimal.Decimal | None] = mapped_column(sa.Numeric(4, 1))
    link_ca_nhan: Mapped[str | None] = mapped_column(sa.Text)
    # Luật Bảo vệ dữ liệu cá nhân 2025: hết hạn lưu thì job dọn dữ liệu sẽ ẩn danh hoá hồ sơ.
    ngay_het_han_luu: Mapped[dt.date | None] = mapped_column(sa.Date)
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()

    nguoi_dung: Mapped[NguoiDung] = relationship(back_populates="ung_vien")
    ho_so_cv: Mapped[list["HoSoCV"]] = relationship(  # noqa: F821
        back_populates="ung_vien", cascade="all, delete-orphan"
    )


class PhienDangNhap(Base):
    __tablename__ = "phien_dang_nhap"
    __table_args__ = (
        sa.CheckConstraint("het_han_luc > ngay_tao", name="phien_het_han_ck"),
        sa.Index("phien_nguoi_dung_idx", "nguoi_dung_id",
                 postgresql_where=sa.text("thu_hoi_luc IS NULL")),
        sa.Index("phien_het_han_idx", "het_han_luc"),
        {"schema": "core"},
    )

    phien_id: Mapped[uuid.UUID] = khoa_chinh()
    nguoi_dung_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[bytes] = mapped_column(
        postgresql.BYTEA, nullable=False, unique=True,
        comment="Chỉ lưu mã băm của refresh token, không lưu token gốc",
    )
    dia_chi_ip: Mapped[str | None] = mapped_column(postgresql.INET)
    thiet_bi: Mapped[str | None] = mapped_column(sa.Text)
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    het_han_luc: Mapped[dt.datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False
    )
    thu_hoi_luc: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))


class ThongBao(Base):
    __tablename__ = "thong_bao"
    __table_args__ = (
        sa.CheckConstraint(
            "da_doc = false OR ngay_doc IS NOT NULL", name="thong_bao_da_doc_ck"
        ),
        # Truy vấn hay gặp nhất: "thông báo chưa đọc của tôi, mới nhất trước".
        sa.Index("thong_bao_chua_doc_idx", "nguoi_dung_id", sa.text("ngay_gui DESC"),
                 postgresql_where=sa.text("da_doc = false")),
        {"schema": "core"},
    )

    thong_bao_id: Mapped[uuid.UUID] = khoa_chinh()
    nguoi_dung_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id", ondelete="CASCADE"), nullable=False
    )
    loai_thong_bao: Mapped[LoaiThongBao] = mapped_column(E_LOAI_THONG_BAO, nullable=False)
    tieu_de: Mapped[str] = mapped_column(sa.Text, nullable=False)
    noi_dung: Mapped[str] = mapped_column(sa.Text, nullable=False)
    lien_ket: Mapped[str | None] = mapped_column(
        sa.Text, comment="Đường dẫn mở thẳng tới đối tượng liên quan trên giao diện"
    )
    da_doc: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    ngay_doc: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    da_gui_email: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    ngay_gui: Mapped[dt.datetime] = ngay_tao()


class ThuChoGui(Base):
    """Hàng đợi thư (kế hoạch cải tiến đợt 2, giai đoạn 2). Sự kiện nghiệp vụ ghi thư vào đây trong CÙNG giao dịch
    (đăng ký, nộp đơn, nhập hộ, báo kết quả); tiến trình ``gui_thu`` (role ``dis_gui_thu``) lấy ra gửi qua SMTP, thử
    lại khi lỗi. Không lưu nội dung đã dựng hay mã trong đường dẫn: ``du_lieu`` chỉ là tham số của mẫu thư."""

    __tablename__ = "thu_cho_gui"
    __table_args__ = (
        sa.CheckConstraint("so_lan_thu BETWEEN 0 AND 5"),
        sa.CheckConstraint("trang_thai <> 'da_gui' OR ngay_gui IS NOT NULL", name="thu_da_gui_ck"),
        sa.CheckConstraint("trang_thai <> 'loi' OR loi_gan_nhat IS NOT NULL", name="thu_loi_ck"),
        sa.Index("thu_hang_doi_idx", "gui_sau", postgresql_where=sa.text("trang_thai = 'cho_gui'")),
        sa.Index("thu_nguoi_nhan_idx", "nguoi_dung_id", sa.text("ngay_tao DESC")),
        {"schema": "core"},
    )

    thu_id: Mapped[uuid.UUID] = khoa_chinh()
    nguoi_dung_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id", ondelete="CASCADE"), nullable=False
    )
    #: Chụp lại lúc xếp thư: người dùng đổi email sau đó thì thư vẫn tới đúng địa chỉ lúc xảy ra sự kiện.
    email_nhan: Mapped[str] = mapped_column(D_EMAIL, nullable=False)
    loai_thu: Mapped[LoaiThu] = mapped_column(E_LOAI_THU, nullable=False)
    du_lieu: Mapped[dict] = mapped_column(
        postgresql.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb"),
        comment="Tham số của mẫu thư (họ tên, tên tin…) — không chứa mã trong đường dẫn",
    )
    trang_thai: Mapped[TrangThaiThu] = mapped_column(
        E_TRANG_THAI_THU, nullable=False, server_default=sa.text("'cho_gui'")
    )
    so_lan_thu: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False, server_default=sa.text("0"))
    gui_sau: Mapped[dt.datetime] = ngay_tao()
    loi_gan_nhat: Mapped[str | None] = mapped_column(sa.Text)
    ngay_gui: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()


class MaXacThuc(Base):
    """Mã dùng một lần trong đường dẫn gửi qua email. Chỉ lưu SHA-256 của mã; mã thô chỉ có trong thư. Không role nào
    đọc bảng này — chỉ các hàm SECURITY DEFINER của ``04_ham_view_core.sql``."""

    __tablename__ = "ma_xac_thuc"
    __table_args__ = (
        sa.CheckConstraint("octet_length(ma_bam) = 32"),
        sa.CheckConstraint("het_han > ngay_tao", name="ma_het_han_ck"),
        sa.Index("ma_con_hieu_luc_idx", "nguoi_dung_id", "muc_dich",
                 postgresql_where=sa.text("da_dung_luc IS NULL")),
        {"schema": "core"},
    )

    ma_id: Mapped[uuid.UUID] = khoa_chinh()
    nguoi_dung_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id", ondelete="CASCADE"), nullable=False
    )
    muc_dich: Mapped[MucDichMa] = mapped_column(E_MUC_DICH_MA, nullable=False)
    ma_bam: Mapped[bytes] = mapped_column(postgresql.BYTEA, nullable=False, unique=True)
    thu_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.thu_cho_gui.thu_id", ondelete="SET NULL")
    )
    du_lieu: Mapped[dict] = mapped_column(
        postgresql.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb"),
        comment="Ứng tuyển nhanh: tin, CV, kênh của đơn sẽ tạo khi người nhận bấm đường dẫn",
    )
    het_han: Mapped[dt.datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    da_dung_luc: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    ngay_tao: Mapped[dt.datetime] = ngay_tao()

