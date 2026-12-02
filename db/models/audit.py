"""Schema ``audit`` — nhật ký hoạt động, nhật ký truy cập CV, thống kê thiên lệch.

Hai đặc điểm so với bảng NhatKyHoatDong trong ERD ban đầu:
  * Chia phân mảnh theo tháng. Nhật ký là bảng lớn nhất hệ thống; chia theo
    tháng thì xoá dữ liệu quá hạn chỉ là DROP một phân mảnh.
  * Chỉ cho THÊM, không cho sửa/xoá. Quyền UPDATE/DELETE không cấp cho bất kỳ
    role nghiệp vụ nào (xem db/ddl/12_phan_quyen.sql).

Phân mảnh mặc định và hàm ``audit.tao_phan_manh_thang()`` nằm ở
``db/ddl/09_phan_manh.sql`` — SQLAlchemy mô tả được bảng cha ``PARTITION BY``
nhưng không mô tả được từng phân mảnh con.
"""
from __future__ import annotations

import datetime as dt
import decimal
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column

from .base import D_DIEM, Base, PgName, khoa_chinh, ngay_tao
from .kieu import E_HANH_DONG, HanhDong


class NhatKyHoatDong(Base):
    __tablename__ = "nhat_ky_hoat_dong"
    __table_args__ = (
        sa.Index("nhat_ky_nguoi_dung_idx", "nguoi_dung_id", sa.text("thoi_diem DESC")),
        sa.Index("nhat_ky_doi_tuong_idx", "doi_tuong", "doi_tuong_id",
                 sa.text("thoi_diem DESC")),
        sa.Index("nhat_ky_hanh_dong_idx", "hanh_dong", sa.text("thoi_diem DESC")),
        {
            "schema": "audit",
            "postgresql_partition_by": "RANGE (thoi_diem)",
        },
    )

    nhat_ky_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, primary_key=True, server_default=sa.text("core.id_moi()")
    )
    thoi_diem: Mapped[dt.datetime] = mapped_column(
        sa.DateTime(timezone=True), primary_key=True, server_default=sa.text("now()")
    )
    # Không đặt khoá ngoại: nhật ký phải sống lâu hơn tài khoản.
    nguoi_dung_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid)
    role_database: Mapped[str] = mapped_column(
        PgName, nullable=False, server_default=sa.text("current_user")
    )
    hanh_dong: Mapped[HanhDong] = mapped_column(E_HANH_DONG, nullable=False)
    doi_tuong: Mapped[str] = mapped_column(
        sa.Text, nullable=False, comment="Tên bảng hoặc tên nghiệp vụ"
    )
    doi_tuong_id: Mapped[str | None] = mapped_column(
        sa.Text,
        comment="Khoá của bản ghi bị tác động, để dạng text vì khoá chính của "
                "các bảng không đồng nhất",
    )
    du_lieu_cu: Mapped[dict | None] = mapped_column(postgresql.JSONB)
    du_lieu_moi: Mapped[dict | None] = mapped_column(postgresql.JSONB)
    dia_chi_ip: Mapped[str | None] = mapped_column(postgresql.INET)
    user_agent: Mapped[str | None] = mapped_column(sa.Text)
    ghi_chu: Mapped[str | None] = mapped_column(sa.Text)


class NhatKyTruyCapCV(Base):
    """Yêu cầu phi chức năng: tệp CV chỉ truy cập qua đường dẫn có thời hạn,
    và mọi lần truy cập đều để lại dấu vết (mục bảo vệ dữ liệu cá nhân)."""

    __tablename__ = "nhat_ky_truy_cap_cv"
    __table_args__ = (
        sa.CheckConstraint(
            "muc_dich IN ('xem', 'tai_ve', 'boc_tach_ai', 'xuat_bao_cao')"
        ),
        sa.Index("truy_cap_cv_idx", "cv_id", sa.text("thoi_diem DESC")),
        sa.Index("truy_cap_nguoi_dung_idx", "nguoi_dung_id", sa.text("thoi_diem DESC")),
        {"schema": "audit"},
    )

    truy_cap_id: Mapped[uuid.UUID] = khoa_chinh()
    cv_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    nguoi_dung_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid)
    muc_dich: Mapped[str] = mapped_column(sa.Text, nullable=False)
    dia_chi_ip: Mapped[str | None] = mapped_column(postgresql.INET)
    duong_dan_het_han: Mapped[dt.datetime | None] = mapped_column(
        sa.DateTime(timezone=True)
    )
    thoi_diem: Mapped[dt.datetime] = ngay_tao()


class ThongKeThienLech(Base):
    """Ảnh chụp định kỳ tỷ lệ qua vòng sàng lọc theo nhóm.

    KHÔNG gắn với cá nhân nào — xem mục 6.6 của báo cáo.
    """

    __tablename__ = "thong_ke_thien_lech"
    __table_args__ = (
        sa.CheckConstraint("so_ho_so >= 0"),
        sa.CheckConstraint("so_qua_vong >= 0"),
        sa.CheckConstraint("so_qua_vong <= so_ho_so", name="thong_ke_so_luong_ck"),
        sa.Index("thong_ke_vi_tri_idx", "vi_tri_id", sa.text("ngay_tinh DESC")),
        {"schema": "audit"},
    )

    thong_ke_id: Mapped[uuid.UUID] = khoa_chinh()
    vi_tri_id: Mapped[uuid.UUID | None] = mapped_column(sa.Uuid)
    ky_thong_ke: Mapped[object] = mapped_column(postgresql.DATERANGE, nullable=False)
    tieu_chi_nhom: Mapped[str] = mapped_column(
        sa.Text, nullable=False,
        comment="Ví dụ: 'nhom_tuoi', 'gioi_tinh', 'khu_vuc'",
    )
    gia_tri_nhom: Mapped[str] = mapped_column(sa.Text, nullable=False)
    so_ho_so: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    so_qua_vong: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    diem_trung_binh: Mapped[decimal.Decimal | None] = mapped_column(D_DIEM)
    ngay_tinh: Mapped[dt.datetime] = ngay_tao()


class LanXemXepHang(Base):
    """Bản chụp hiển thị: mỗi lần mở bảng xếp hạng ghi lại người xem đã thấy gì.

    Mỗi lần chuyên viên bấm "vào vòng phỏng vấn" / "không trúng tuyển" là một nhãn người thật cho mô
    hình vòng sau. Nhưng hồ sơ đứng đầu bảng được xem và được gọi nhiều hơn chỉ vì đứng đầu (thiên lệch
    theo vị trí hiển thị): không biết lúc quyết định người ta đã thấy thứ hạng nào, cột nào, thì nhãn
    người chỉ dạy mô hình bắt chước lại thứ tự cũ. Xem mục 5 của ``docs/ke-hoach-backend.md``.

    Không có khoá ngoại, như mọi bảng nhật ký: bản chụp phải sống lâu hơn tin và đơn. Chỉ ghi qua hàm
    ``audit.ghi_lan_xem_xep_hang()`` (người xem lấy từ phiên, không do ứng dụng tự khai).
    """

    __tablename__ = "lan_xem_xep_hang"
    __table_args__ = (
        sa.CheckConstraint("cot_sap_xep IN ('cong_thuc', 'mo_hinh', 'ngay_nop')"),
        sa.CheckConstraint("bo_qua >= 0"),
        sa.CheckConstraint("so_dong >= 0"),
        sa.Index("lan_xem_vi_tri_idx", "vi_tri_id", sa.text("thoi_diem DESC")),
        sa.Index("lan_xem_nguoi_xem_idx", "nguoi_xem_id", sa.text("thoi_diem DESC")),
        {
            "schema": "audit",
            "comment": "Bản chụp hiển thị: mỗi lần mở bảng xếp hạng — để nhãn người (quyết định của "
                       "chuyên viên) tách được khỏi thiên lệch theo vị trí hiển thị",
        },
    )

    lan_xem_id: Mapped[uuid.UUID] = khoa_chinh()
    vi_tri_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    nguoi_xem_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    role_database: Mapped[str] = mapped_column(
        PgName, nullable=False, server_default=sa.text("current_user")
    )
    cot_sap_xep: Mapped[str] = mapped_column(
        sa.Text, nullable=False, comment="Cột đang sắp xếp: cong_thuc (cột chính), mo_hinh, ngay_nop"
    )
    loc_trang_thai: Mapped[str | None] = mapped_column(sa.Text)
    bo_qua: Mapped[int] = mapped_column(sa.Integer, nullable=False, server_default=sa.text("0"))
    so_dong: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    phien_ban_mo_hinh: Mapped[str | None] = mapped_column(
        sa.Text, comment="ma_phien_ban của mô hình đứng ở cột gợi ý lúc xem"
    )
    thoi_diem: Mapped[dt.datetime] = ngay_tao()


class DongXemXepHang(Base):
    """Từng dòng đã hiện trong một lần xem: đơn nào, đứng thứ mấy trên màn hình, hai thứ hạng lúc đó."""

    __tablename__ = "dong_xem_xep_hang"
    __table_args__ = (
        sa.CheckConstraint("thu_tu_hien_thi > 0"),
        sa.Index("dong_xem_don_idx", "don_id"),
        {"schema": "audit"},
    )

    lan_xem_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("audit.lan_xem_xep_hang.lan_xem_id", ondelete="CASCADE"), primary_key=True
    )
    thu_tu_hien_thi: Mapped[int] = mapped_column(
        sa.SmallInteger, primary_key=True, comment="Vị trí trên màn hình, tính cả phần bỏ qua khi phân trang"
    )
    don_id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, nullable=False)
    thu_hang_cong_thuc: Mapped[int | None] = mapped_column(sa.Integer)
    thu_hang_mo_hinh: Mapped[int | None] = mapped_column(sa.Integer)
    diem_cong_thuc: Mapped[decimal.Decimal | None] = mapped_column(D_DIEM)
    diem_mo_hinh: Mapped[decimal.Decimal | None] = mapped_column(D_DIEM)

