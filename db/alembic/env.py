"""Cấu hình môi trường chạy migration.

Ba điểm khác cấu hình Alembic mặc định:

1. ``include_schemas=True`` — lược đồ nằm trên 5 schema chứ không phải public.
2. ``include_object`` lọc bỏ những thứ có trong database nhưng KHÔNG có trong
   models: phân mảnh con của nhật ký, ba bảng vector tuỳ chọn của pgvector, và
   các view. Không lọc thì mỗi lần autogenerate Alembic sẽ đòi DROP chúng.
3. Bảng ``alembic_version`` để trong schema ``core`` cho khỏi đụng vào public.
"""
from __future__ import annotations

import os
import re

from alembic import context
from sqlalchemy import engine_from_config, pool

from models import SCHEMAS, PgName, metadata

config = context.config

if os.environ.get("DB"):
    config.set_main_option(
        "sqlalchemy.url", f"postgresql+psycopg:///{os.environ['DB']}"
    )

target_metadata = metadata

VERSION_TABLE_SCHEMA = "core"

#: Phân mảnh con của audit.nhat_ky_hoat_dong: tạo bằng audit.tao_phan_manh_thang().
PHAN_MANH = re.compile(r"^nhat_ky_hoat_dong_(mac_dinh|\d{4}_\d{2})$")

#: Bảng vector ngữ nghĩa — chỉ có khi cài pgvector (db/ddl/15_pgvector_tuy_chon.sql).
BANG_VECTOR = {"vector_ky_nang", "vector_vi_tri", "vector_ho_so"}


def so_sanh_kieu(ngu_canh, cot_phan_anh, cot_model, kieu_phan_anh, kieu_model):
    """Bỏ qua khác biệt giả của kiểu ``name``.

    PostgreSQL phản ánh cột kiểu ``name`` về thành VARCHAR, nên nếu để Alembic
    tự so thì lần autogenerate nào cũng đẻ ra một câu alter_column vô nghĩa.
    Trả None ở các trường hợp còn lại để Alembic tự quyết như thường.
    """
    if isinstance(kieu_model, PgName):
        return False
    return None


def include_object(doi_tuong, ten, loai, da_phan_anh, doi_tuong_so_sanh):
    if loai == "table":
        if doi_tuong.schema not in SCHEMAS:
            return False
        if PHAN_MANH.match(ten) or ten in BANG_VECTOR:
            return False
    return True


def chay_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
        include_object=include_object,
        version_table_schema=VERSION_TABLE_SCHEMA,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def chay_online() -> None:
    # search_path phải đặt ngay trong connect_args: dialect chốt
    # default_schema_name ở lần kết nối ĐẦU TIÊN, trước cả câu SET đầu tiên ta
    # gửi đi. Để nguyên thì current_schema() là "core", Alembic coi core là
    # schema mặc định và tưởng 9 bảng của core chưa tồn tại.
    engine = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={"options": "-csearch_path=public"},
    )
    with engine.connect() as ket_noi:
        # Migration phải chạy bằng chủ sở hữu lược đồ, giống db/install.sh.
        # Câu SET ROLE này tự nó mở một transaction, nên begin_transaction() của
        # Alembic bên dưới thành no-op và sẽ KHÔNG commit giúp — phải tự commit,
        # nếu không `alembic stamp` chạy êm ru mà chẳng ghi được gì.
        ket_noi.exec_driver_sql("SET ROLE dis_owner")
        context.configure(
            connection=ket_noi,
            target_metadata=target_metadata,
            include_schemas=True,
            include_object=include_object,
            version_table_schema=VERSION_TABLE_SCHEMA,
            compare_type=so_sanh_kieu,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        ket_noi.commit()


if context.is_offline_mode():
    chay_offline()
else:
    chay_online()
