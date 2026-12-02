"""Tham số hệ thống có hiệu lực; dọn hồ sơ hết hạn lưu chạy thật và xoá tệp gốc

Revision ID: 0016
Revises: 0015
Ngày tạo: 2026-11-26

UC-20 và Nghị định 13/2023. Trước bản này: chỉ ``ai.nguong_do_tin_cay`` được đọc; ngưỡng tô màu viết cứng trong
``v_bang_xep_hang``; ``ngay_het_han_luu`` chỉ có ở dữ liệu mẫu nên ``an_danh_ho_so_het_han()`` không bao giờ chọn được ai;
tệp CV gốc chỉ bị xoá mềm.

1. ``danh_muc.tham_so(ma, mac_dinh)``; ``v_bang_xep_hang.nhan_hien_thi`` đọc ``cham_diem.nguong_hien_thi``.
2. ``core.cap_nhat_han_luu`` (lần hoạt động cuối + ``luu_tru.so_thang_luu_ho_so``), ``core.don_dep_het_han`` (worker gọi
   hằng ngày), ``ho_so.tep_can_xoa`` / ``danh_dau_da_xoa_tep`` + cột ``ho_so_cv.ngay_xoa_tep``.
3. Nhắc lịch phỏng vấn: ``core.e_loai_thu`` thêm ``nhac_phong_van`` (hạ cấp không gỡ được nhãn ENUM — để lại, vô hại),
   ``core.xep_thu_nhac_phong_van()`` cho tiến trình gửi thư.
4. Chú thích ``ho_so_cv.khoa_luu_tru`` bỏ "đường dẫn ký có thời hạn" (không có — tải qua API có xác thực).

SQL chép nguyên văn từ ``db/sql`` lúc viết migration. Phép thử phân quyền 32, 33.
"""
from __future__ import annotations

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

HAM = r"""
CREATE OR REPLACE FUNCTION danh_muc.tham_so(p_ma text, p_mac_dinh jsonb)
RETURNS jsonb
LANGUAGE sql STABLE
SET search_path = danh_muc, pg_catalog
AS $$
  SELECT coalesce((SELECT t.gia_tri FROM danh_muc.tham_so_he_thong t WHERE t.ma_tham_so = p_ma), p_mac_dinh)
$$;

-- Hạn lưu của từng ứng viên = lần hoạt động cuối (đăng nhập, tải CV, nộp / đơn đổi trạng thái, tạo tài khoản) cộng
-- luu_tru.so_thang_luu_ho_so tháng. Đang có đơn chưa khép (kể cả trúng tuyển — hồ sơ thành hồ sơ nhân sự) thì không có hạn.
-- Trước 0016 không gì đặt ngay_het_han_luu ngoài dữ liệu mẫu, nên an_danh_ho_so_het_han() không bao giờ chọn được ai.
CREATE OR REPLACE FUNCTION core.cap_nhat_han_luu()
RETURNS integer
LANGUAGE plpgsql
SET search_path = core, ho_so, tuyen_dung, danh_muc, pg_catalog
AS $$
DECLARE
  v_thang int := (danh_muc.tham_so('luu_tru.so_thang_luu_ho_so', '24') #>> '{}')::int;
  v_n int;
BEGIN
  UPDATE core.ung_vien uv SET ngay_het_han_luu = x.han
    FROM (SELECT u.ung_vien_id,
                 CASE WHEN EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen d
                                    WHERE d.ung_vien_id = u.ung_vien_id
                                      AND d.trang_thai NOT IN ('khong_trung_tuyen', 'ung_vien_tu_choi', 'rut_ho_so',
                                                               'khong_phan_hoi'))
                      THEN NULL
                      ELSE (greatest(nd.ngay_tao, nd.lan_dang_nhap_cuoi,
                                     (SELECT max(cv.ngay_tai_len) FROM ho_so.ho_so_cv cv WHERE cv.ung_vien_id = u.ung_vien_id),
                                     (SELECT max(greatest(d.ngay_nop, d.ngay_cap_nhat)) FROM tuyen_dung.don_ung_tuyen d
                                       WHERE d.ung_vien_id = u.ung_vien_id))
                            + make_interval(months => v_thang))::date
                 END AS han
            FROM core.ung_vien u JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = u.nguoi_dung_id
           WHERE nd.ho_ten <> 'Đã ẩn danh') x
   WHERE uv.ung_vien_id = x.ung_vien_id AND uv.ngay_het_han_luu IS DISTINCT FROM x.han;
  GET DIAGNOSTICS v_n = ROW_COUNT;
  RETURN v_n;
END $$;

-- Việc hằng ngày (worker AI gọi, quản trị viên gọi tay được): tính lại hạn lưu rồi ẩn danh hồ sơ quá hạn
-- (an_danh_ho_so_het_han, mục 8). Nhiều worker gọi cùng lúc thì chỉ một cái chạy.
CREATE OR REPLACE FUNCTION core.don_dep_het_han()
RETURNS TABLE (so_cap_nhat_han integer, so_ung_vien integer, so_cv integer)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE v_han int; r record;
BEGIN
  IF NOT pg_try_advisory_xact_lock(hashtext('core.don_dep_het_han')) THEN
    RETURN QUERY SELECT 0, 0, 0;
    RETURN;
  END IF;
  v_han := core.cap_nhat_han_luu();
  SELECT * INTO r FROM core.an_danh_ho_so_het_han();
  RETURN QUERY SELECT v_han, r.so_ung_vien, r.so_cv;
END $$;

-- Tệp gốc của CV đã xoá mềm vì hết hạn lưu mà chưa xoá khỏi kho lưu trữ. CV ứng viên tự xoá thì giữ tệp tới khi hồ sơ
-- hết hạn (đơn đã nộp bằng CV đó còn cần đối chiếu). Worker xoá tệp rồi gọi danh_dau_da_xoa_tep.
CREATE OR REPLACE FUNCTION ho_so.tep_can_xoa(p_gioi_han integer DEFAULT 100)
RETURNS TABLE (cv_id uuid, khoa_luu_tru text)
LANGUAGE sql STABLE
SECURITY DEFINER
SET search_path = ho_so, core, pg_catalog
AS $$
  SELECT cv.cv_id, cv.khoa_luu_tru
    FROM ho_so.ho_so_cv cv
    JOIN core.ung_vien uv ON uv.ung_vien_id = cv.ung_vien_id
   WHERE cv.ngay_xoa IS NOT NULL AND cv.ngay_xoa_tep IS NULL AND uv.ngay_het_han_luu < CURRENT_DATE
   ORDER BY cv.ngay_xoa
   LIMIT p_gioi_han
$$;

CREATE OR REPLACE FUNCTION ho_so.danh_dau_da_xoa_tep(p_cv_id uuid)
RETURNS boolean
LANGUAGE sql
SECURITY DEFINER
SET search_path = ho_so, core, pg_catalog
AS $$
  UPDATE ho_so.ho_so_cv cv SET ngay_xoa_tep = now()
    FROM core.ung_vien uv
   WHERE cv.cv_id = p_cv_id AND uv.ung_vien_id = cv.ung_vien_id
     AND cv.ngay_xoa IS NOT NULL AND cv.ngay_xoa_tep IS NULL AND uv.ngay_het_han_luu < CURRENT_DATE
  RETURNING true
$$;

-- Nhắc lịch phỏng vấn (0016): tiến trình gửi thư gọi mỗi vòng. Buổi đã gửi thư mời (cho_xac_nhan / da_xac_nhan) bắt đầu
-- trong 1 – 24 giờ tới → một thư nhắc cho ứng viên và cho từng người phỏng vấn, mỗi lần mời (lan_moi) một lần: đổi giờ thì
-- nhắc lại theo giờ mới. Không thêm cột: đã nhắc hay chưa xem ngay trong hàng đợi thư. Trả số thư đã xếp.
CREATE OR REPLACE FUNCTION core.xep_thu_nhac_phong_van()
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
DECLARE
  l tuyen_dung.lich_phong_van%ROWTYPE;
  v jsonb;
  v_uv uuid;
  v_n int := 0;
  v_dong int;
BEGIN
  IF NOT pg_try_advisory_xact_lock(hashtext('core.xep_thu_nhac_phong_van')) THEN
    RETURN 0;
  END IF;
  FOR l IN SELECT lp.* FROM tuyen_dung.lich_phong_van lp
            WHERE lp.trang_thai IN ('cho_xac_nhan', 'da_xac_nhan') AND lp.lan_moi > 0
              AND lp.thoi_gian_bat_dau BETWEEN now() + interval '1 hour' AND now() + interval '24 hours'
              AND NOT EXISTS (SELECT 1 FROM core.thu_cho_gui t
                               WHERE t.loai_thu = 'nhac_phong_van' AND t.du_lieu ->> 'lich_id' = lp.lich_id::text
                                 AND (t.du_lieu ->> 'lan_moi')::int = lp.lan_moi)
  LOOP
    v := tuyen_dung.du_lieu_thu_lich(l);
    SELECT uv.nguoi_dung_id INTO v_uv
      FROM tuyen_dung.don_ung_tuyen d JOIN core.ung_vien uv ON uv.ung_vien_id = d.ung_vien_id
     WHERE d.don_id = l.don_id;
    IF core.xep_thu(v_uv, 'nhac_phong_van', v) IS NOT NULL THEN v_n := v_n + 1; END IF;
    INSERT INTO core.thu_cho_gui (nguoi_dung_id, email_nhan, loai_thu, du_lieu)
    SELECT nd.nguoi_dung_id, nd.email, 'nhac_phong_van',
           jsonb_build_object('ho_ten', nd.ho_ten, 'noi_bo', true, 'vai_tro_phong_van', npv.vai_tro_phong_van) || v
      FROM tuyen_dung.nguoi_phong_van npv JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = npv.nguoi_dung_id
     WHERE npv.lich_id = l.lich_id AND nd.ngay_xoa IS NULL AND nd.trang_thai = 'dang_hoat_dong';
    GET DIAGNOSTICS v_dong = ROW_COUNT;
    v_n := v_n + v_dong;
  END LOOP;
  RETURN v_n;
END $$;
"""

V_MOI = r"""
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
       -- Nhãn hiển thị theo ngưỡng ở mục 6.4 — chỉ để tô màu, KHÔNG dùng để loại hồ sơ. Ngưỡng là tham số
       -- cham_diem.nguong_hien_thi (quản trị viên sửa được, 0016); thiếu dòng tham số thì 80 / 60.
       CASE WHEN kq.diem_tong >= (danh_muc.tham_so('cham_diem.nguong_hien_thi', '{"rat_phu_hop": 80}') ->> 'rat_phu_hop')::numeric
            THEN 'rat_phu_hop'
            WHEN kq.diem_tong >= (danh_muc.tham_so('cham_diem.nguong_hien_thi', '{"phu_hop": 60}') ->> 'phu_hop')::numeric
            THEN 'phu_hop'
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
       -- Thêm ở 0009 / 0010, đặt cuối để CREATE OR REPLACE VIEW nâng được mà không phải xoá view.
       d.nguon_ung_tuyen,
       d.nguoi_nhap_id IS NOT NULL AS nhap_ho,
       -- 0014: thông tin chấm đang dùng do ai làm ra (bộ trích / ứng viên tự sửa / chuyên viên bổ sung) — chuyên viên
       -- thấy ngay hồ sơ nào có thông tin tự khai.
       tx.nguon_trich_xuat   AS nguon_thong_tin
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

V_CU = r"""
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
       -- Thêm ở 0009 / 0010, đặt cuối để CREATE OR REPLACE VIEW nâng được mà không phải xoá view.
       d.nguon_ung_tuyen,
       d.nguoi_nhap_id IS NOT NULL AS nhap_ho,
       -- 0014: thông tin chấm đang dùng do ai làm ra (bộ trích / ứng viên tự sửa / chuyên viên bổ sung) — chuyên viên
       -- thấy ngay hồ sơ nào có thông tin tự khai.
       tx.nguon_trich_xuat   AS nguon_thong_tin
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

CAC_HAM = ("core.xep_thu_nhac_phong_van()", "ho_so.danh_dau_da_xoa_tep(uuid)", "ho_so.tep_can_xoa(integer)", "core.don_dep_het_han()",
           "core.cap_nhat_han_luu()", "danh_muc.tham_so(text, jsonb)")
CMT_KHOA_CU = "Khoá object storage; tệp chỉ tải được qua đường dẫn ký có thời hạn, không public"
CMT_KHOA_MOI = ("Khoá tệp trong kho lưu trữ; tệp chỉ tải được qua API có xác thực, kiểm RLS và ghi nhật ký truy cập, "
                "không public")


def upgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("ALTER TYPE core.e_loai_thu ADD VALUE IF NOT EXISTS 'nhac_phong_van'")
    op.execute("ALTER TABLE ho_so.ho_so_cv ADD COLUMN ngay_xoa_tep TIMESTAMP WITH TIME ZONE")
    op.execute("COMMENT ON COLUMN ho_so.ho_so_cv.ngay_xoa_tep IS 'Lúc xoá tệp gốc khỏi kho lưu trữ (hồ sơ hết hạn lưu, "
               "Nghị định 13/2023) — dòng giữ lại cho thống kê'")
    op.execute(f"COMMENT ON COLUMN ho_so.ho_so_cv.khoa_luu_tru IS '{CMT_KHOA_MOI}'")
    op.execute(HAM)
    for h in CAC_HAM:
        op.execute(f"REVOKE ALL ON FUNCTION {h} FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION danh_muc.tham_so(text, jsonb) "
               "TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri, dis_dich_vu_ai")
    op.execute("GRANT EXECUTE ON FUNCTION core.don_dep_het_han() TO dis_dich_vu_ai, dis_quan_tri")
    op.execute("GRANT EXECUTE ON FUNCTION ho_so.tep_can_xoa(integer), ho_so.danh_dau_da_xoa_tep(uuid) TO dis_dich_vu_ai")
    op.execute("GRANT EXECUTE ON FUNCTION core.xep_thu_nhac_phong_van() TO dis_gui_thu")
    op.execute(V_MOI)


def downgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute(V_CU)
    for h in CAC_HAM:
        op.execute(f"DROP FUNCTION {h}")
    op.execute(f"COMMENT ON COLUMN ho_so.ho_so_cv.khoa_luu_tru IS '{CMT_KHOA_CU}'")
    op.execute("ALTER TABLE ho_so.ho_so_cv DROP COLUMN ngay_xoa_tep")
