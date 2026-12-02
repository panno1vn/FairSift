"""Mô hình chấm điểm: nguồn chấm đối chứng và loại mô hình 'cham_diem'

Revision ID: 0002
Revises: 0001
Ngày tạo: 2026-09-19

Đi kèm việc chuyển hướng thiết kế ở mục 6.2, 6.5 và 6.12 của báo cáo: bỏ gọi
mô hình ngôn ngữ lúc hệ thống vận hành, chấm điểm bằng mô hình xếp hạng tự
huấn luyện, và giữ công thức trọng số cũ chạy song song để đối chứng.

Autogenerate của Alembic chỉ thấy bảng và chỉ mục, nên phần trigger, hàm và
view ở đây phải viết tay — đúng như ghi chú của revision 0001.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- 1. Loại mô hình mới: 'cham_diem' --------------------------------
    op.execute(
        "ALTER TABLE danh_muc.phien_ban_mo_hinh"
        " DROP CONSTRAINT IF EXISTS phien_ban_mo_hinh_loai_mo_hinh_check"
    )
    op.execute(
        "ALTER TABLE danh_muc.phien_ban_mo_hinh ADD CHECK ("
        " loai_mo_hinh IN ('trich_xuat', 'embedding', 'ocr',"
        " 'giai_thich', 'cham_diem'))"
    )

    # --- 2. Cột nguon_cham và các ràng buộc đi kèm ------------------------
    op.add_column(
        "ket_qua_cham_diem",
        sa.Column(
            "nguon_cham", sa.Text(), nullable=False,
            server_default=sa.text("'cong_thuc'"),
            comment="'cong_thuc' = công thức trọng số (đối chứng); "
                    "'mo_hinh' = mô hình xếp hạng đã huấn luyện",
        ),
        schema="tuyen_dung",
    )
    op.execute(
        "ALTER TABLE tuyen_dung.ket_qua_cham_diem"
        " ADD CHECK (nguon_cham IN ('cong_thuc', 'mo_hinh'))"
    )
    op.execute(
        "COMMENT ON COLUMN tuyen_dung.ket_qua_cham_diem.trong_so_da_dung IS"
        " 'Trọng số thực tế đã dùng, chụp lại tại thời điểm chấm để tái lập"
        " kết quả. Với nguon_cham = ''mo_hinh'' đây là trọng số đưa vào mô hình"
        " dưới dạng đặc trưng'"
    )

    # --- 3. Ràng buộc duy nhất và chỉ mục: tách theo từng nguồn chấm ------
    op.execute(
        "ALTER TABLE tuyen_dung.ket_qua_cham_diem"
        " DROP CONSTRAINT IF EXISTS ket_qua_cham_diem_don_id_phien_ban_cham_key"
    )
    op.create_unique_constraint(
        "ket_qua_cham_diem_don_id_nguon_cham_phien_ban_cham_key",
        "ket_qua_cham_diem", ["don_id", "nguon_cham", "phien_ban_cham"],
        schema="tuyen_dung",
    )
    op.drop_index("cham_diem_moi_nhat_uq", table_name="ket_qua_cham_diem",
                  schema="tuyen_dung")
    op.create_index(
        "cham_diem_moi_nhat_uq", "ket_qua_cham_diem", ["don_id", "nguon_cham"],
        unique=True, schema="tuyen_dung",
        postgresql_where=sa.text("la_ban_moi_nhat"),
    )
    op.drop_index("cham_diem_xep_hang_idx", table_name="ket_qua_cham_diem",
                  schema="tuyen_dung")
    op.create_index(
        "cham_diem_xep_hang_idx", "ket_qua_cham_diem",
        ["don_id", "nguon_cham", sa.text("diem_tong DESC")],
        schema="tuyen_dung", postgresql_where=sa.text("la_ban_moi_nhat"),
    )

    # --- 4. Trigger "bản mới nhất": tính riêng cho mỗi nguồn chấm ---------
    op.execute("""
    CREATE OR REPLACE FUNCTION tuyen_dung.dat_ban_cham_diem_moi_nhat()
    RETURNS trigger
    LANGUAGE plpgsql
    SET search_path = tuyen_dung, pg_catalog
    AS $$
    BEGIN
      UPDATE tuyen_dung.ket_qua_cham_diem
         SET la_ban_moi_nhat = false
       WHERE don_id = NEW.don_id
         AND nguon_cham = NEW.nguon_cham
         AND cham_diem_id <> NEW.cham_diem_id
         AND la_ban_moi_nhat;
      RETURN NULL;
    END $$;
    """)

    # --- 5. Xếp hạng: tách theo nguồn chấm --------------------------------
    op.execute("""
    CREATE OR REPLACE FUNCTION tuyen_dung.xep_hang_vi_tri(p_vi_tri_id uuid)
    RETURNS integer
    LANGUAGE plpgsql
    SET search_path = tuyen_dung, pg_catalog
    AS $$
    DECLARE v_so_dong integer;
    BEGIN
      WITH xh AS (
        SELECT kq.cham_diem_id,
               rank() OVER (PARTITION BY kq.nguon_cham
                                ORDER BY kq.dat_tieu_chi_bat_buoc DESC,
                                         kq.diem_tong DESC,
                                         d.ngay_nop ASC) AS hang
          FROM tuyen_dung.ket_qua_cham_diem kq
          JOIN tuyen_dung.don_ung_tuyen d ON d.don_id = kq.don_id
         WHERE d.vi_tri_id = p_vi_tri_id
           AND kq.la_ban_moi_nhat
      )
      UPDATE tuyen_dung.ket_qua_cham_diem kq
         SET thu_hang = xh.hang
        FROM xh
       WHERE kq.cham_diem_id = xh.cham_diem_id
         AND kq.thu_hang IS DISTINCT FROM xh.hang;
      GET DIAGNOSTICS v_so_dong = ROW_COUNT;
      RETURN v_so_dong;
    END $$;
    """)

    # --- 6. View: lọc theo nguồn chấm, thêm view đối chứng ----------------
    #     Định nghĩa đầy đủ nằm trong db/ddl/11_view.sql; ở đây chạy lại
    #     nguyên văn để database đang chạy khớp với bản sinh từ models + ddl.
    op.execute("DROP VIEW IF EXISTS tuyen_dung.v_doi_chung_xep_hang")
    op.execute("""
    CREATE VIEW tuyen_dung.v_doi_chung_xep_hang
    WITH (security_invoker = true) AS
    SELECT d.vi_tri_id, d.don_id,
           ct.thu_hang AS hang_cong_thuc, ct.diem_tong AS diem_cong_thuc,
           mh.thu_hang AS hang_mo_hinh,   mh.diem_tong AS diem_mo_hinh,
           mh.thu_hang - ct.thu_hang AS chenh_lech_hang,
           ct.dat_tieu_chi_bat_buoc,
           pb_ct.ma_phien_ban AS phien_ban_cong_thuc,
           pb_mh.ma_phien_ban AS phien_ban_mo_hinh
      FROM tuyen_dung.don_ung_tuyen d
      LEFT JOIN tuyen_dung.ket_qua_cham_diem ct
             ON ct.don_id = d.don_id AND ct.la_ban_moi_nhat
            AND ct.nguon_cham = 'cong_thuc'
      LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
             ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat
            AND mh.nguon_cham = 'mo_hinh'
      LEFT JOIN danh_muc.phien_ban_mo_hinh pb_ct
             ON pb_ct.phien_ban_id = ct.phien_ban_mo_hinh_id
      LEFT JOIN danh_muc.phien_ban_mo_hinh pb_mh
             ON pb_mh.phien_ban_id = mh.phien_ban_mo_hinh_id
     WHERE ct.cham_diem_id IS NOT NULL OR mh.cham_diem_id IS NOT NULL;
    """)
    op.execute(
        "GRANT SELECT ON tuyen_dung.v_doi_chung_xep_hang"
        " TO dis_quan_tri, dis_dich_vu_ai"
    )
    op.execute(
        "COMMENT ON VIEW tuyen_dung.v_doi_chung_xep_hang IS"
        " 'So thứ hạng của công thức trọng số và của mô hình đã huấn luyện trên"
        " cùng một vị trí. Là nguồn số liệu để quyết định có đặt dang_su_dung ="
        " true cho mô hình hay không — xem cổng thăng cấp ở mục 6.5 của báo cáo'"
    )
    print("  !! v_bang_xep_hang, v_giai_thich_diem và v_bao_cao_vi_tri phải"
          " được tạo lại từ db/ddl/11_view.sql (chúng lọc theo nguon_cham).")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS tuyen_dung.v_doi_chung_xep_hang")
    op.drop_index("cham_diem_xep_hang_idx", table_name="ket_qua_cham_diem",
                  schema="tuyen_dung")
    op.create_index(
        "cham_diem_xep_hang_idx", "ket_qua_cham_diem",
        ["don_id", sa.text("diem_tong DESC")],
        schema="tuyen_dung", postgresql_where=sa.text("la_ban_moi_nhat"),
    )
    op.drop_index("cham_diem_moi_nhat_uq", table_name="ket_qua_cham_diem",
                  schema="tuyen_dung")
    op.create_index(
        "cham_diem_moi_nhat_uq", "ket_qua_cham_diem", ["don_id"],
        unique=True, schema="tuyen_dung",
        postgresql_where=sa.text("la_ban_moi_nhat"),
    )
    op.drop_constraint(
        "ket_qua_cham_diem_don_id_nguon_cham_phien_ban_cham_key",
        "ket_qua_cham_diem", schema="tuyen_dung",
    )
    op.create_unique_constraint(
        "ket_qua_cham_diem_don_id_phien_ban_cham_key",
        "ket_qua_cham_diem", ["don_id", "phien_ban_cham"], schema="tuyen_dung",
    )
    op.drop_column("ket_qua_cham_diem", "nguon_cham", schema="tuyen_dung")
    op.execute(
        "ALTER TABLE danh_muc.phien_ban_mo_hinh"
        " DROP CONSTRAINT IF EXISTS phien_ban_mo_hinh_loai_mo_hinh_check"
    )
    op.execute(
        "ALTER TABLE danh_muc.phien_ban_mo_hinh ADD CHECK ("
        " loai_mo_hinh IN ('trich_xuat', 'embedding', 'ocr', 'giai_thich'))"
    )
