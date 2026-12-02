"""Ứng viên chỉ thấy kỹ năng khớp / còn thiếu, không thấy điểm hay thứ hạng

Revision ID: 0004
Revises: 0003
Ngày tạo: 2026-10-11

Quyết định ở mục 6.6 của báo cáo (Bảng 10b): điểm và thứ hạng là đề xuất cho chuyên
viên, không phải kết quả gửi ứng viên. Trước revision này ứng viên đọc được mọi cột
của ``ket_qua_cham_diem`` và cả ``v_bang_xep_hang`` (RLS chỉ giới hạn dòng).

- Thu quyền đọc cả bảng, cấp lại theo cột (không có ``diem_*``, ``thu_hang``,
  ``giai_thich``, ``ly_do_khong_dat``, ``diem_dong_gop``).
- Thu quyền đọc ``v_bang_xep_hang``; thêm view ``tuyen_dung.v_ket_qua_cua_toi``.

Không đổi bảng hay chỉ mục — viết tay theo ``db/ddl/11_view.sql`` và ``12_phan_quyen.sql``.
Phép thử phân quyền số 15.
"""
from __future__ import annotations

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

_VIEW = """
CREATE VIEW tuyen_dung.v_ket_qua_cua_toi
WITH (security_invoker = true) AS
SELECT d.don_id,
       d.vi_tri_id,
       vt.tieu_de AS vi_tri,
       d.trang_thai,
       d.ngay_nop,
       kq.ngay_cham,
       array_agg(kn.ten_chuan ORDER BY kn.ten_chuan)
         FILTER (WHERE ct.cach_khop <> 'khong_khop') AS ky_nang_khop,
       array_agg(kn.ten_chuan ORDER BY kn.ten_chuan)
         FILTER (WHERE ct.cach_khop = 'khong_khop') AS ky_nang_con_thieu
  FROM tuyen_dung.don_ung_tuyen d
  LEFT JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq
         ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.chi_tiet_diem_ky_nang ct ON ct.cham_diem_id = kq.cham_diem_id
  LEFT JOIN danh_muc.ky_nang kn ON kn.ky_nang_id = ct.ky_nang_id
 GROUP BY d.don_id, d.vi_tri_id, vt.tieu_de, d.trang_thai, d.ngay_nop, kq.ngay_cham
"""


def upgrade() -> None:
    op.execute("REVOKE SELECT ON tuyen_dung.ket_qua_cham_diem FROM dis_ung_vien")
    op.execute("GRANT SELECT (cham_diem_id, don_id, nguon_cham, la_ban_moi_nhat, ngay_cham)"
               " ON tuyen_dung.ket_qua_cham_diem TO dis_ung_vien")
    op.execute("GRANT SELECT (chi_tiet_id, cham_diem_id, tieu_chi_id, ky_nang_id, cach_khop)"
               " ON tuyen_dung.chi_tiet_diem_ky_nang TO dis_ung_vien")
    op.execute("REVOKE SELECT ON tuyen_dung.v_bang_xep_hang FROM dis_ung_vien")
    op.execute(_VIEW)
    op.execute("COMMENT ON VIEW tuyen_dung.v_ket_qua_cua_toi IS 'Trang theo dõi đơn của ứng viên:"
               " kỹ năng khớp / còn thiếu, không có điểm hay thứ hạng'")
    op.execute("GRANT SELECT ON tuyen_dung.v_ket_qua_cua_toi TO dis_ung_vien")


def downgrade() -> None:
    op.execute("DROP VIEW tuyen_dung.v_ket_qua_cua_toi")
    op.execute("REVOKE SELECT (chi_tiet_id, cham_diem_id, tieu_chi_id, ky_nang_id, cach_khop)"
               " ON tuyen_dung.chi_tiet_diem_ky_nang FROM dis_ung_vien")
    op.execute("REVOKE SELECT (cham_diem_id, don_id, nguon_cham, la_ban_moi_nhat, ngay_cham)"
               " ON tuyen_dung.ket_qua_cham_diem FROM dis_ung_vien")
    op.execute("GRANT SELECT ON tuyen_dung.ket_qua_cham_diem TO dis_ung_vien")
    op.execute("GRANT SELECT ON tuyen_dung.v_bang_xep_hang TO dis_ung_vien")
