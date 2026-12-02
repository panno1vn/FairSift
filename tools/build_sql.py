#!/usr/bin/env python3
"""Sinh db/sql/*.sql từ models SQLAlchemy và các mảnh DDL thuần trong db/ddl/.

    python3 tools/build_sql.py

Nguồn:
  * db/models/*.py — bảng, cột, kiểu, ràng buộc, chỉ mục, ENUM.
  * db/ddl/*.sql   — role, domain, hàm, trigger, view, GRANT, RLS, phân mảnh,
                     pgvector. Đây là những thứ SQLAlchemy không mô tả được.

Kết quả ghi vào db/sql/, là thứ psql thật sự chạy. KHÔNG sửa tay tệp trong đó.
"""
from __future__ import annotations

import os
import sys

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql.named_types import CreateDomainType, CreateEnumType
from sqlalchemy.schema import AddConstraint, CreateIndex, CreateTable

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "db"))

from models import SEARCH_PATH, TAT_CA_DOMAIN, TAT_CA_ENUM, metadata  # noqa: E402

DDL_DIR = os.path.join(ROOT, "db", "ddl")
OUT_DIR = os.path.join(ROOT, "db", "sql")
DIALECT = postgresql.dialect()

BANNER = (
    "-- ========================================================================\n"
    "-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.\n"
    "--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py\n"
    "--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql\n"
    "--   Sinh lại bằng:  python3 tools/build_sql.py\n"
    "-- ========================================================================\n"
)

#: Bảng nào ra tệp nào. Tách 07/08 bằng danh sách tên vì cả hai cùng schema
#: tuyen_dung nhưng báo cáo trình bày thành hai nhóm khác nhau.
BANG_PHONG_VAN = (
    "lich_phong_van",
    "nguoi_phong_van",
    "danh_gia_phong_van",
    "quyet_dinh_tuyen_dung",
)


def _cau(ddl) -> str:
    """Biên dịch một cấu trúc DDL thành câu lệnh SQL kèm dấu chấm phẩy."""
    return str(ddl.compile(dialect=DIALECT)).strip() + ";\n"


def _binh_luan(bang: sa.Table) -> list[str]:
    """Các câu COMMENT ON của một bảng, giữ đúng thứ tự cột."""
    ra: list[str] = []
    if bang.comment:
        ra.append(_cau(sa.schema.SetTableComment(bang)))
    for cot in bang.columns:
        if cot.comment:
            ra.append(_cau(sa.schema.SetColumnComment(cot)))
    return ra


def sinh_bang(bang: sa.Table) -> str:
    """CREATE TABLE + các chỉ mục rời + COMMENT ON của một bảng."""
    phan = [_cau(CreateTable(bang))]
    for chi_muc in sorted(bang.indexes, key=lambda i: i.name or ""):
        phan.append(_cau(CreateIndex(chi_muc)))
    phan.extend(_binh_luan(bang))
    return "\n".join(phan)


def _bang_cua(loc) -> list[sa.Table]:
    """Các bảng khớp điều kiện ``loc``, theo thứ tự phụ thuộc khoá ngoại."""
    return [b for b in metadata.sorted_tables if loc(b)]


def doc_ddl(ten: str) -> str:
    with open(os.path.join(DDL_DIR, ten), encoding="utf-8") as f:
        return f.read().rstrip() + "\n"


def sinh_enum() -> str:
    """14 câu CREATE TYPE ... AS ENUM, sinh từ db/models/kieu.py."""
    return "\n".join(_cau(CreateEnumType(e)) for e in TAT_CA_ENUM)


def sinh_domain() -> str:
    """4 câu CREATE DOMAIN, sinh từ db/models/base.py."""
    return "\n".join(_cau(CreateDomainType(d)) for d in TAT_CA_DOMAIN)


def khoi_bang(tieu_de: str, bang: list[sa.Table]) -> str:
    """Một khối bảng kèm tiêu đề và dòng SET search_path."""
    than = "\n".join(sinh_bang(b) for b in bang)
    return (
        "-- =====================================================================\n"
        f"-- {tieu_de}\n"
        "-- =====================================================================\n"
        f"SET search_path = {SEARCH_PATH};\n\n" + than
    )


def dung_tep() -> dict[str, str]:
    """Nội dung của từng tệp trong db/sql/, theo đúng thứ tự chạy."""
    tep: dict[str, str] = {}

    # Ba tệp đầu là DDL thuần: role ở mức cụm, database, schema và extension.
    for ten in ("00_cum_role.sql", "01_tao_database.sql", "02_schema_extension.sql"):
        tep[ten] = doc_ddl(ten)

    # 03: domain và enum sinh từ models, hàm nền lấy nguyên từ ddl/.
    tep["03_kieu_du_lieu.sql"] = (
        doc_ddl("03_domain_ham.sql")
        .replace("-- @DOMAIN@", sinh_domain().rstrip())
        .replace("-- @ENUM@", sinh_enum().rstrip())
    )

    tep["04_core_rbac.sql"] = (
        khoi_bang(
            "04_core_rbac.sql — Tài khoản, phòng ban, vai trò, quyền (schema core)",
            _bang_cua(lambda b: b.schema == "core"),
        )
        + "\n"
        + _than_ddl("04_ham_view_core.sql")
    )

    tep["05_danh_muc.sql"] = khoi_bang(
        "05_danh_muc.sql — Danh mục dùng chung (schema danh_muc)",
        _bang_cua(lambda b: b.schema == "danh_muc"),
    )

    tep["06_ho_so_cv.sql"] = (
        khoi_bang(
            "06_ho_so_cv.sql — Tệp CV gốc và dữ liệu AI trích xuất (schema ho_so)",
            _bang_cua(lambda b: b.schema == "ho_so"),
        )
        + "\n"
        + _than_ddl("06_ham_ho_so.sql")
    )

    tep["07_tuyen_dung.sql"] = khoi_bang(
        "07_tuyen_dung.sql — Vị trí, tiêu chí, đơn ứng tuyển, chấm điểm",
        _bang_cua(
            lambda b: b.schema == "tuyen_dung" and b.name not in BANG_PHONG_VAN
        ),
    )

    tep["08_phong_van.sql"] = (
        khoi_bang(
            "08_phong_van.sql — Lịch phỏng vấn, đánh giá, quyết định tuyển dụng",
            _bang_cua(lambda b: b.schema == "tuyen_dung" and b.name in BANG_PHONG_VAN),
        )
        + "\n"
        + _than_ddl("08_binh_luan.sql")
    )

    tep["09_audit.sql"] = (
        khoi_bang(
            "09_audit.sql — Nhật ký (schema audit)",
            _bang_cua(lambda b: b.schema == "audit"),
        )
        + "\n"
        + _than_ddl("09_phan_manh.sql")
    )

    # Phần còn lại là DDL thuần, chép nguyên.
    for ten in ("10_ham_trigger.sql", "11_view.sql", "12_phan_quyen.sql",
                "13_rls.sql", "15_pgvector_tuy_chon.sql", "99_go_bo.sql"):
        tep[ten] = doc_ddl(ten)

    return tep


#: Dòng header của mảnh DDL — bỏ đi vì khối bảng phía trên đã đặt search_path rồi.
#: So khớp NGUYÊN VĂN cả dòng, tuyệt đối không dùng startswith: các hàm
#: SECURITY DEFINER cũng có dòng "SET search_path = ..." ở cột 0 như một thuộc
#: tính của hàm, cắt nhầm là mất luôn lớp chống chiếm quyền qua schema giả mạo.
HEADER_SEARCH_PATH = f"SET search_path = {SEARCH_PATH};"


def _than_ddl(ten: str) -> str:
    """Nội dung một mảnh DDL, bỏ đúng dòng header SET search_path của tệp."""
    dong = doc_ddl(ten).splitlines()
    giu = [d for d in dong if d.strip() != HEADER_SEARCH_PATH]
    return "\n".join(giu).strip() + "\n"


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    tep = dung_tep()

    cu = {f for f in os.listdir(OUT_DIR) if f.endswith(".sql")}
    for thua in sorted(cu - set(tep)):
        os.remove(os.path.join(OUT_DIR, thua))
        print(f"  - xoá {thua} (không còn trong danh sách sinh)")

    for ten, noi_dung in tep.items():
        with open(os.path.join(OUT_DIR, ten), "w", encoding="utf-8") as f:
            f.write(BANNER + "\n" + noi_dung)
        print(f"  ✓ db/sql/{ten}  ({len(noi_dung.splitlines()) + 6} dòng)")

    print(f"\nĐã sinh {len(tep)} tệp từ {len(metadata.tables)} bảng, "
          f"{len(TAT_CA_DOMAIN)} domain và {len(TAT_CA_ENUM)} kiểu ENUM.")
    print("Chạy tiếp:  ./db/install.sh --lam-lai --co-du-lieu-mau")


if __name__ == "__main__":
    main()
