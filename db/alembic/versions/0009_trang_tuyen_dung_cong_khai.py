"""Trang tuyển dụng công khai: nguồn ứng tuyển của đơn, role dis_khach, hai view công khai

Revision ID: 0009
Revises: 0008
Ngày tạo: 2026-10-16

Kế hoạch cải tiến đợt 2, giai đoạn 1a (``docs/ke-hoach-cai-tien-dot-2.md``): chuyên viên đăng tin lên TopCV,
LinkedIn… kèm link ``/viec-lam/<mã tin>?nguon=topcv`` về trang tuyển dụng của công ty.

1. ENUM ``tuyen_dung.e_nguon_ung_tuyen`` và cột ``don_ung_tuyen.nguon_ung_tuyen`` (đơn cũ: ``trang_cong_ty``);
   cột thêm vào cuối ``v_bang_xep_hang``.
2. Role ``dis_khach`` (người chưa đăng nhập) — role cấp cụm, giống ``00_cum_role.sql``; ``dis_app`` được SET ROLE
   sang nhưng không thừa hưởng quyền. Hạ cấp KHÔNG xoá role: role dùng chung cho mọi database trong cụm
   (database thật, database thử).
3. Hai view security definer ``v_tin_cong_khai``, ``v_tieu_chi_cong_khai`` — cánh cửa duy nhất của dis_khach.
   Phép thử phân quyền 25.
"""
from __future__ import annotations

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

NHAN_NGUON = ("trang_cong_ty", "topcv", "vietnamworks", "linkedin", "facebook", "email", "gioi_thieu", "khac")

V_BANG_XEP_HANG_MOI = r"""
CREATE OR REPLACE VIEW tuyen_dung.v_bang_xep_hang
WITH (security_invoker = true) AS
SELECT d.don_id,
       d.vi_tri_id,
       vt.tieu_de            AS vi_tri,
       d.ung_vien_id,
       nd.ho_ten             AS ung_vien,
       nd.email,
       d.trang_thai          AS trang_thai_don,
       kq.thu_hang,
       kq.diem_tong,
       kq.diem_ky_nang,
       kq.diem_kinh_nghiem,
       kq.diem_hoc_van,
       kq.diem_ngoai_ngu,
       kq.dat_tieu_chi_bat_buoc,
       kq.ly_do_khong_dat,
       tx.can_kiem_tra_tay,
       -- Nhãn hiển thị theo ngưỡng ở mục 6.4 — chỉ để tô màu, KHÔNG dùng để loại hồ sơ.
       CASE WHEN kq.diem_tong >= 80 THEN 'rat_phu_hop'
            WHEN kq.diem_tong >= 60 THEN 'phu_hop'
            ELSE 'can_xem_xet_them' END AS nhan_hien_thi,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop <> 'khong_khop') AS so_ky_nang_khop,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop = 'khong_khop') AS so_ky_nang_thieu,
       kq.giai_thich,
       pbmh.ma_phien_ban     AS phien_ban_mo_hinh,
       -- Cột đối chứng: thứ hạng do mô hình đã huấn luyện đề xuất.
       -- Hiển thị song song để chuyên viên so sánh, KHÔNG thay thế cột chính.
       mh.thu_hang           AS thu_hang_mo_hinh,
       mh.diem_tong          AS diem_mo_hinh,
       kq.ngay_cham,
       d.ngay_nop,
       -- Thêm ở 0009, đặt cuối để CREATE OR REPLACE VIEW nâng được mà không phải xoá view.
       d.nguon_ung_tuyen
  FROM tuyen_dung.don_ung_tuyen d
  JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  JOIN core.ung_vien uv                ON uv.ung_vien_id = d.ung_vien_id
  JOIN core.nguoi_dung nd              ON nd.nguoi_dung_id = uv.nguoi_dung_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq
         ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
         ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat
        AND mh.nguon_cham = 'mo_hinh'
  LEFT JOIN ho_so.thong_tin_trich_xuat tx
         ON tx.cv_id = d.cv_id AND tx.la_ban_moi_nhat
  LEFT JOIN danh_muc.phien_ban_mo_hinh pbmh
         ON pbmh.phien_ban_id = kq.phien_ban_mo_hinh_id;
"""

V_BANG_XEP_HANG_CU = r"""
CREATE VIEW tuyen_dung.v_bang_xep_hang
WITH (security_invoker = true) AS
SELECT d.don_id,
       d.vi_tri_id,
       vt.tieu_de            AS vi_tri,
       d.ung_vien_id,
       nd.ho_ten             AS ung_vien,
       nd.email,
       d.trang_thai          AS trang_thai_don,
       kq.thu_hang,
       kq.diem_tong,
       kq.diem_ky_nang,
       kq.diem_kinh_nghiem,
       kq.diem_hoc_van,
       kq.diem_ngoai_ngu,
       kq.dat_tieu_chi_bat_buoc,
       kq.ly_do_khong_dat,
       tx.can_kiem_tra_tay,
       -- Nhãn hiển thị theo ngưỡng ở mục 6.4 — chỉ để tô màu, KHÔNG dùng để loại hồ sơ.
       CASE WHEN kq.diem_tong >= 80 THEN 'rat_phu_hop'
            WHEN kq.diem_tong >= 60 THEN 'phu_hop'
            ELSE 'can_xem_xet_them' END AS nhan_hien_thi,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop <> 'khong_khop') AS so_ky_nang_khop,
       (SELECT count(*) FROM tuyen_dung.chi_tiet_diem_ky_nang ct
         WHERE ct.cham_diem_id = kq.cham_diem_id AND ct.cach_khop = 'khong_khop') AS so_ky_nang_thieu,
       kq.giai_thich,
       pbmh.ma_phien_ban     AS phien_ban_mo_hinh,
       -- Cột đối chứng: thứ hạng do mô hình đã huấn luyện đề xuất.
       -- Hiển thị song song để chuyên viên so sánh, KHÔNG thay thế cột chính.
       mh.thu_hang           AS thu_hang_mo_hinh,
       mh.diem_tong          AS diem_mo_hinh,
       kq.ngay_cham,
       d.ngay_nop
  FROM tuyen_dung.don_ung_tuyen d
  JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  JOIN core.ung_vien uv                ON uv.ung_vien_id = d.ung_vien_id
  JOIN core.nguoi_dung nd              ON nd.nguoi_dung_id = uv.nguoi_dung_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq
         ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
         ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat
        AND mh.nguon_cham = 'mo_hinh'
  LEFT JOIN ho_so.thong_tin_trich_xuat tx
         ON tx.cv_id = d.cv_id AND tx.la_ban_moi_nhat
  LEFT JOIN danh_muc.phien_ban_mo_hinh pbmh
         ON pbmh.phien_ban_id = kq.phien_ban_mo_hinh_id;
"""

V_CONG_KHAI = r"""
CREATE VIEW tuyen_dung.v_tin_cong_khai AS
SELECT vt.vi_tri_id, vt.ma_vi_tri, vt.tieu_de, pb.ten_phong_ban, vt.mo_ta_cong_viec, vt.yeu_cau,
       vt.quyen_loi, vt.so_luong_can_tuyen, vt.muc_luong_tu, vt.muc_luong_den, vt.dia_diem,
       vt.han_nop_ho_so, vt.ngay_dang
  FROM tuyen_dung.vi_tri_tuyen_dung vt
  JOIN core.phong_ban pb ON pb.phong_ban_id = vt.phong_ban_id
 WHERE vt.trang_thai = 'dang_dang'
   AND (vt.han_nop_ho_so IS NULL OR vt.han_nop_ho_so >= CURRENT_DATE);

CREATE VIEW tuyen_dung.v_tieu_chi_cong_khai AS
SELECT tc.vi_tri_id, tc.loai_tieu_chi, kn.ten_chuan AS ky_nang, nn.ten_ngon_ngu AS ngon_ngu,
       b.ten_bac AS bac_hoc, tc.muc_yeu_cau, tc.bat_buoc, tc.mo_ta
  FROM tuyen_dung.tieu_chi_sang_loc tc
  JOIN tuyen_dung.v_tin_cong_khai vt ON vt.vi_tri_id = tc.vi_tri_id
  LEFT JOIN danh_muc.ky_nang kn     ON kn.ky_nang_id = tc.ky_nang_id
  LEFT JOIN danh_muc.ngon_ngu nn    ON nn.ngon_ngu_id = tc.ngon_ngu_id
  LEFT JOIN danh_muc.bac_hoc_van b  ON b.bac_id = tc.bac_id;

COMMENT ON VIEW tuyen_dung.v_tin_cong_khai IS
  'Tin đang đăng cho người chưa đăng nhập (dis_khach) — security definer, chỉ cột in trên tin';
"""


def upgrade() -> None:
    # Role cấp cụm: tạo và cấp cho dis_app phải là superuser (env.py chạy migration bằng dis_owner).
    op.execute("RESET ROLE")
    op.execute("""
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dis_khach') THEN
    CREATE ROLE dis_khach NOLOGIN;
  END IF;
  IF current_setting('server_version_num')::int >= 160000 THEN
    GRANT dis_khach TO dis_app WITH INHERIT FALSE, SET TRUE;
  ELSE
    GRANT dis_khach TO dis_app;
  END IF;
END $$""")
    op.execute("SET ROLE dis_owner")
    nhan = ", ".join(f"'{n}'" for n in NHAN_NGUON)
    op.execute(f"CREATE TYPE tuyen_dung.e_nguon_ung_tuyen AS ENUM ({nhan})")
    op.execute("""ALTER TABLE tuyen_dung.don_ung_tuyen
                  ADD COLUMN nguon_ung_tuyen tuyen_dung.e_nguon_ung_tuyen NOT NULL DEFAULT 'trang_cong_ty'""")
    op.execute("""COMMENT ON COLUMN tuyen_dung.don_ung_tuyen.nguon_ung_tuyen IS
                  'Kênh đưa ứng viên tới: link ?nguon= trên tin đăng ở TopCV, LinkedIn…'""")
    op.execute(V_BANG_XEP_HANG_MOI)
    op.execute(V_CONG_KHAI)
    op.execute("GRANT USAGE ON SCHEMA core, tuyen_dung TO dis_khach")
    op.execute("GRANT EXECUTE ON FUNCTION core.bo_dau(text) TO dis_khach")
    op.execute("GRANT SELECT ON tuyen_dung.v_tin_cong_khai, tuyen_dung.v_tieu_chi_cong_khai TO dis_khach")
    # Như bản dựng mới: 12_phan_quyen.sql cấp quản trị viên SELECT mọi bảng / view của tuyen_dung.
    op.execute("GRANT SELECT ON tuyen_dung.v_tin_cong_khai, tuyen_dung.v_tieu_chi_cong_khai TO dis_quan_tri")


def downgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("DROP VIEW tuyen_dung.v_tieu_chi_cong_khai")
    op.execute("DROP VIEW tuyen_dung.v_tin_cong_khai")
    # CREATE OR REPLACE VIEW không bỏ được cột → xoá rồi tạo lại, cấp lại quyền như 12_phan_quyen.sql.
    op.execute("DROP VIEW tuyen_dung.v_bang_xep_hang")
    op.execute(V_BANG_XEP_HANG_CU)
    op.execute("GRANT SELECT ON tuyen_dung.v_bang_xep_hang TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri")
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen DROP COLUMN nguon_ung_tuyen")
    op.execute("DROP TYPE tuyen_dung.e_nguon_ung_tuyen")
    op.execute("REVOKE USAGE ON SCHEMA core, tuyen_dung FROM dis_khach")
    op.execute("REVOKE EXECUTE ON FUNCTION core.bo_dau(text) FROM dis_khach")
