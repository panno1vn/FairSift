"""Schema ``danh_muc`` — danh mục dùng chung: kỹ năng, ngoại ngữ, tham số.

Khác ERD ban đầu: cột ``cac_tu_dong_nghia`` của KyNang tách thành bảng riêng
``tu_dong_nghia``. Từ đồng nghĩa bị TRA CỨU liên tục khi chuẩn hoá kỹ năng; để
trong một ô văn bản thì không đánh chỉ mục được, mỗi lần đối sánh phải quét
toàn bảng.
"""
from __future__ import annotations

import datetime as dt
import decimal
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import D_DIEM, Base, khoa_chinh, ngay_cap_nhat, ngay_tao


class NhomKyNang(Base):
    __tablename__ = "nhom_ky_nang"
    __table_args__ = {"schema": "danh_muc"}

    nhom_id: Mapped[uuid.UUID] = khoa_chinh()
    ma_nhom: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    ten_nhom: Mapped[str] = mapped_column(sa.Text, nullable=False)
    thu_tu_hien_thi: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("0")
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()

    ky_nang: Mapped[list[KyNang]] = relationship(back_populates="nhom")


class KyNang(Base):
    __tablename__ = "ky_nang"
    __table_args__ = (
        sa.CheckConstraint("length(btrim(ten_chuan)) > 0"),
        # Tên chuẩn so sánh không phân biệt hoa thường và không phân biệt dấu.
        sa.Index("ky_nang_ten_chuan_uq", sa.text("lower(core.bo_dau(ten_chuan))"),
                 unique=True),
        # Tìm gần đúng khi người dùng gõ tay ("reac" -> "ReactJS").
        sa.Index("ky_nang_ten_trgm_idx", "ten_chuan",
                 postgresql_using="gin",
                 postgresql_ops={"ten_chuan": "ext.gin_trgm_ops"}),
        sa.Index("ky_nang_nhom_idx", "nhom_id"),
        {"schema": "danh_muc"},
    )

    ky_nang_id: Mapped[uuid.UUID] = khoa_chinh()
    ten_chuan: Mapped[str] = mapped_column(sa.Text, nullable=False)
    nhom_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("danh_muc.nhom_ky_nang.nhom_id")
    )
    mo_ta: Mapped[str | None] = mapped_column(sa.Text)
    # Kỹ năng do AI đề xuất nhưng quản trị viên chưa duyệt thì chưa dùng để chấm điểm.
    da_duyet: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.true()
    )
    dang_hoat_dong: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.true()
    )
    nguoi_tao_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()

    nhom: Mapped[NhomKyNang | None] = relationship(back_populates="ky_nang")
    tu_dong_nghia: Mapped[list[TuDongNghia]] = relationship(
        back_populates="ky_nang", cascade="all, delete-orphan"
    )


class TuDongNghia(Base):
    __tablename__ = "tu_dong_nghia"
    __table_args__ = (
        sa.CheckConstraint("length(btrim(tu_dong_nghia)) > 0"),
        sa.CheckConstraint(
            "nguon IN ('quan_tri', 'ai_de_xuat', 'phan_hoi_nguoi_dung')"
        ),
        # Một chuỗi chỉ được là từ đồng nghĩa của đúng một kỹ năng chuẩn, nếu
        # không việc chuẩn hoá sẽ cho ra hai kết quả khác nhau.
        sa.Index("tu_dong_nghia_uq", sa.text("lower(core.bo_dau(tu_dong_nghia))"),
                 unique=True),
        sa.Index("tu_dong_nghia_ky_nang_idx", "ky_nang_id"),
        {"schema": "danh_muc"},
    )

    tu_dong_nghia_id: Mapped[uuid.UUID] = khoa_chinh()
    ky_nang_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("danh_muc.ky_nang.ky_nang_id", ondelete="CASCADE"), nullable=False
    )
    tu_dong_nghia: Mapped[str] = mapped_column(sa.Text, nullable=False)
    nguon: Mapped[str] = mapped_column(
        sa.Text, nullable=False, server_default=sa.text("'quan_tri'"),
        comment="Nguồn: quản trị viên nhập, AI đề xuất, hay chuyên viên báo sai kết quả",
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()

    ky_nang: Mapped[KyNang] = relationship(back_populates="tu_dong_nghia")


class NgonNgu(Base):
    """Thành phần ngoại ngữ chiếm 10% điểm tổng nhưng ERD ban đầu chưa có chỗ lưu."""

    __tablename__ = "ngon_ngu"
    __table_args__ = (
        sa.CheckConstraint("ma_ngon_ngu ~ '^[a-z]{2,3}$'"),
        {"schema": "danh_muc"},
    )

    ngon_ngu_id: Mapped[uuid.UUID] = khoa_chinh()
    ma_ngon_ngu: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    ten_ngon_ngu: Mapped[str] = mapped_column(sa.Text, nullable=False)


class QuyDoiNgoaiNgu(Base):
    """Quy đổi chứng chỉ ngoại ngữ về thang chung 0 – 100 (dùng ở bước chấm điểm)."""

    __tablename__ = "quy_doi_ngoai_ngu"
    __table_args__ = (
        sa.CheckConstraint("bac_quy_doi BETWEEN 1 AND 6"),
        sa.UniqueConstraint("ngon_ngu_id", "ten_chung_chi", "bac_quy_doi"),
        sa.CheckConstraint(
            "diem_tu IS NULL OR diem_den IS NULL OR diem_den >= diem_tu",
            name="quy_doi_khoang_ck",
        ),
        {"schema": "danh_muc"},
    )

    quy_doi_id: Mapped[uuid.UUID] = khoa_chinh()
    ngon_ngu_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("danh_muc.ngon_ngu.ngon_ngu_id"), nullable=False
    )
    ten_chung_chi: Mapped[str] = mapped_column(sa.Text, nullable=False)
    diem_tu: Mapped[decimal.Decimal | None] = mapped_column(sa.Numeric(6, 2))
    diem_den: Mapped[decimal.Decimal | None] = mapped_column(sa.Numeric(6, 2))
    bac_quy_doi: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False)
    diem_thang_100: Mapped[decimal.Decimal] = mapped_column(D_DIEM, nullable=False)

    ngon_ngu: Mapped[NgonNgu] = relationship()


class BacHocVan(Base):
    __tablename__ = "bac_hoc_van"
    __table_args__ = (
        sa.CheckConstraint("thu_bac BETWEEN 1 AND 10"),
        {
            "schema": "danh_muc",
            "comment": "Bảng quy đổi bậc học sang thang 0-100, "
                       "phục vụ thành phần điểm học vấn",
        },
    )

    bac_id: Mapped[uuid.UUID] = khoa_chinh()
    ma_bac: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    ten_bac: Mapped[str] = mapped_column(sa.Text, nullable=False)
    thu_bac: Mapped[int] = mapped_column(sa.SmallInteger, nullable=False, unique=True)
    diem_quy_doi: Mapped[decimal.Decimal] = mapped_column(D_DIEM, nullable=False)


class ThamSoHeThong(Base):
    __tablename__ = "tham_so_he_thong"
    __table_args__ = (
        sa.CheckConstraint("ma_tham_so ~ '^[a-z][a-z0-9_.]{2,60}$'"),
        sa.CheckConstraint(
            "kieu_du_lieu IN ('so', 'chuoi', 'luan_ly', 'danh_sach', 'doi_tuong')"
        ),
        {
            "schema": "danh_muc",
            "comment": "Tham số cấu hình: định dạng tệp, dung lượng tối đa, "
                       "ngưỡng độ tin cậy, ngưỡng điểm...",
        },
    )

    ma_tham_so: Mapped[str] = mapped_column(sa.Text, primary_key=True)
    gia_tri: Mapped[dict] = mapped_column(postgresql.JSONB, nullable=False)
    kieu_du_lieu: Mapped[str] = mapped_column(sa.Text, nullable=False)
    mo_ta: Mapped[str] = mapped_column(sa.Text, nullable=False)
    nhom_tham_so: Mapped[str] = mapped_column(
        sa.Text, nullable=False, server_default=sa.text("'chung'")
    )
    nguoi_sua_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()


class PhienBanMoHinh(Base):
    """Mọi kết quả chấm điểm đều trỏ về đây.

    Nhờ vậy khi mô hình nâng cấp vẫn tra ngược được kết quả cũ sinh ra bằng
    mô hình nào.
    """

    __tablename__ = "phien_ban_mo_hinh"
    __table_args__ = (
        sa.CheckConstraint(
            "loai_mo_hinh IN ('trich_xuat', 'embedding', 'ocr',"
            " 'giai_thich', 'cham_diem')"
        ),
        sa.CheckConstraint(
            "so_chieu_vector IS NULL OR so_chieu_vector BETWEEN 64 AND 8192"
        ),
        # Mỗi loại mô hình chỉ có đúng một phiên bản đang dùng.
        sa.Index("phien_ban_dang_dung_uq", "loai_mo_hinh", unique=True,
                 postgresql_where=sa.text("dang_su_dung")),
        {"schema": "danh_muc"},
    )

    phien_ban_id: Mapped[uuid.UUID] = khoa_chinh()
    ma_phien_ban: Mapped[str] = mapped_column(sa.Text, nullable=False, unique=True)
    loai_mo_hinh: Mapped[str] = mapped_column(sa.Text, nullable=False)
    nha_cung_cap: Mapped[str] = mapped_column(sa.Text, nullable=False)
    ten_mo_hinh: Mapped[str] = mapped_column(sa.Text, nullable=False)
    so_chieu_vector: Mapped[int | None] = mapped_column(sa.Integer)
    tham_so: Mapped[dict] = mapped_column(
        postgresql.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
    )
    dang_su_dung: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    ngay_bat_dau: Mapped[dt.datetime] = ngay_tao()
    ngay_ket_thuc: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
