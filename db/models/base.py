"""Nền chung cho toàn bộ model: Base, MetaData, kiểu riêng của PostgreSQL.

Quy ước đặt tên ràng buộc: cố ý KHÔNG dùng naming_convention của SQLAlchemy.
Lược đồ hiện tại để PostgreSQL tự đặt tên khoá chính, khoá ngoại và ràng buộc
duy nhất (ví dụ nguoi_phong_van_nguoi_dung_id_khoang_thoi_gian_excl được nhắc
tên trong một câu COMMENT). Thêm naming_convention vào sẽ đổi hàng loạt tên đó
và làm bản SQL sinh ra lệch với cơ sở dữ liệu đang chạy. Chỗ nào bản SQL cũ đặt
tên tường minh thì model cũng đặt tên tường minh y như vậy.
"""
from __future__ import annotations

import datetime as dt
import decimal
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import DeclarativeBase, mapped_column

# Năm schema nghiệp vụ, theo đúng thứ tự trong search_path.
SCHEMAS = ("core", "danh_muc", "ho_so", "tuyen_dung", "audit")

SEARCH_PATH = "core, danh_muc, ho_so, tuyen_dung, audit, public, ext"


class Base(DeclarativeBase):
    """Lớp gốc của mọi model."""

    metadata = sa.MetaData()


# ===================================================================
# Kiểu riêng của PostgreSQL mà SQLAlchemy không có sẵn
# ===================================================================
class ExtCitext(sa.types.UserDefinedType):
    """``ext.citext`` — kiểu văn bản không phân biệt hoa thường của extension citext.

    Viết rõ schema ``ext`` thay vì để ``CITEXT`` trần, vì search_path có thể bị
    đổi và extension được cố ý cài riêng trong schema ext.
    """

    cache_ok = True

    def get_col_spec(self, **kw) -> str:
        return "ext.citext"

    @property
    def python_type(self):
        return str


class PgName(sa.types.UserDefinedType):
    """Kiểu ``name`` của PostgreSQL — định danh 63 byte, dùng cho tên role."""

    cache_ok = True

    def get_col_spec(self, **kw) -> str:
        return "name"

    @property
    def python_type(self):
        return str


# ------------------------------------------------- các miền giá trị dùng chung
# Dùng postgresql.DOMAIN của SQLAlchemy 2.0 nên chính câu CREATE DOMAIN cũng
# sinh ra từ đây; không phải giữ thêm một bản chép tay trong db/ddl/.
D_EMAIL = postgresql.DOMAIN(
    "d_email",
    ExtCitext(),
    schema="core",
    check=r"VALUE ~ '^[^@[:space:]]+@[^@[:space:]]+\.[A-Za-z]{2,}$'",
)

D_DIEN_THOAI = postgresql.DOMAIN(
    "d_dien_thoai",
    sa.Text(),
    schema="core",
    check=r"VALUE ~ '^[0-9+][0-9 .()-]{7,19}$'",
)

#: Điểm luôn nằm trên thang 0 – 100, làm tròn 2 chữ số.
D_DIEM = postgresql.DOMAIN(
    "d_diem",
    sa.Numeric(5, 2),
    schema="tuyen_dung",
    check="VALUE >= 0 AND VALUE <= 100",
)

#: Trọng số và mức khớp nằm trên thang 0 – 1.
D_TY_LE = postgresql.DOMAIN(
    "d_ty_le",
    sa.Numeric(5, 4),
    schema="tuyen_dung",
    check="VALUE >= 0 AND VALUE <= 1",
)

#: Đúng thứ tự khai báo trong tệp SQL sinh ra.
TAT_CA_DOMAIN = (D_EMAIL, D_DIEN_THOAI, D_DIEM, D_TY_LE)


# ===================================================================
# Cột dùng lại nhiều nơi
# ===================================================================
def khoa_chinh(comment: str | None = None):
    """Khoá chính uuid sinh bằng ``core.id_moi()`` (ưu tiên UUID v7)."""
    return mapped_column(
        sa.Uuid,
        primary_key=True,
        server_default=sa.text("core.id_moi()"),
        comment=comment,
    )


def ngay_tao():
    return mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )


def ngay_cap_nhat():
    return mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")
    )


# Kiểu Python dùng trong chú thích Mapped[...]
Uuid = uuid.UUID
Thoi_diem = dt.datetime
So = decimal.Decimal
