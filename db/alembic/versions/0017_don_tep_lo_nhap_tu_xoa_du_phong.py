"""Dọn tệp lô nhập CV; ứng viên tự yêu cầu xoá dữ liệu; quyết định dự phòng; nhật ký danh mục kỹ năng

Revision ID: 0017
Revises: 0016
Ngày tạo: 2026-11-27

1. ``dong_lo_nhap.ngay_xoa_tep``; ``tuyen_dung.bo_qua_dong_lo_qua_han`` (dòng quá ``luu_tru.so_ngay_giu_tep_lo_nhap`` ngày
   chưa xác nhận → bỏ qua), ``tep_lo_nhap_can_xoa`` / ``danh_dau_da_xoa_tep_lo`` (tệp không thành CV → worker xoá, gỡ liên
   hệ đọc được). ``core.don_dep_het_han`` thêm cột ``so_dong_lo_qua_han`` (đổi kiểu trả về → DROP rồi tạo lại).
2. ``core.an_danh_ung_vien`` (một ứng viên: gỡ cả ngày sinh, địa chỉ, tên tệp, họ tên trên CV, liên hệ ở lô nhập, phiên,
   mã, thông báo, thư, khoá định danh trong nhật ký); ``an_danh_ho_so_het_han`` gọi nó; ``core.xoa_du_lieu_cua_toi``.
3. Quyết định ``du_phong``: trigger ``kiem_tra_quyet_dinh`` chạy cả UPDATE (chỉ chốt dòng dự phòng), quyền UPDATE theo
   cột + RLS ``qd_chot_du_phong`` cho trưởng bộ phận, ``qd_cua_toi`` ẩn dòng dự phòng với ứng viên; ``v_pheu_tuyen_dung``
   thêm ``so_du_phong``.
4. Nhật ký thay đổi ``danh_muc.ky_nang``, ``tu_dong_nghia``, ``nhom_ky_nang`` (màn hình sửa danh mục kỹ năng).

SQL chép nguyên văn từ ``db/ddl`` (bản mới) và ``db/sql`` của 0016 (bản cũ). Phép thử phân quyền 34, 35, 36.
"""
from __future__ import annotations

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

HAM_MOI = r"""
CREATE OR REPLACE FUNCTION core.an_danh_ung_vien(p_ung_vien_id uuid)
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, ho_so, tuyen_dung, audit, pg_catalog
AS $$
DECLARE
  v_nd uuid;
  v_ho_ten text;
  v_email_moi core.d_email;
  v_cv integer;
  v_don uuid[];
  v_khoa_dinh_danh text[] := ARRAY['ho_ten', 'email', 'so_dien_thoai'];
BEGIN
  SELECT uv.nguoi_dung_id, nd.ho_ten INTO v_nd, v_ho_ten
    FROM core.ung_vien uv JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = uv.nguoi_dung_id
   WHERE uv.ung_vien_id = p_ung_vien_id;
  IF v_nd IS NULL THEN
    RETURN 0;
  END IF;
  v_email_moi := ('an.danh.' || v_nd || '@vidu.invalid')::core.d_email;
  SELECT coalesce(array_agg(d.don_id), '{}') INTO v_don FROM tuyen_dung.don_ung_tuyen d WHERE d.ung_vien_id = p_ung_vien_id;

  IF v_ho_ten <> 'Đã ẩn danh' THEN
    UPDATE core.nguoi_dung
       SET ho_ten = 'Đã ẩn danh', email = v_email_moi, so_dien_thoai = NULL, mat_khau_hash = 'DA_VO_HIEU_HOA',
           trang_thai = 'da_khoa', ngay_xoa = coalesce(ngay_xoa, now())
     WHERE nguoi_dung_id = v_nd;
    UPDATE core.ung_vien SET ngay_sinh = NULL, dia_chi = NULL, tinh_thanh = NULL, link_ca_nhan = NULL
     WHERE ung_vien_id = p_ung_vien_id;
    -- Họ tên đọc từ CV, tên tệp gốc (thường là tên người: "CV_NguyenVanA.pdf").
    UPDATE ho_so.thong_tin_trich_xuat tx SET ho_ten_tren_cv = NULL
      FROM ho_so.ho_so_cv cv
     WHERE cv.cv_id = tx.cv_id AND cv.ung_vien_id = p_ung_vien_id AND tx.ho_ten_tren_cv IS NOT NULL;
    UPDATE ho_so.ho_so_cv SET ten_tep = 'cv-da-an-danh.' || dinh_dang
     WHERE ung_vien_id = p_ung_vien_id;
    UPDATE tuyen_dung.dong_lo_nhap SET ho_ten_doc_duoc = NULL, email_doc_duoc = NULL, sdt_doc_duoc = NULL
     WHERE ung_vien_id = p_ung_vien_id;
    -- Phiên, mã trong thư, thông báo của chính người đó; thư: bỏ địa chỉ và nội dung, huỷ thư chưa gửi.
    UPDATE core.phien_dang_nhap SET thu_hoi_luc = now() WHERE nguoi_dung_id = v_nd AND thu_hoi_luc IS NULL;
    DELETE FROM core.ma_xac_thuc WHERE nguoi_dung_id = v_nd;
    DELETE FROM core.thong_bao WHERE nguoi_dung_id = v_nd;
    UPDATE core.thu_cho_gui
       SET email_nhan = v_email_moi, du_lieu = '{}'::jsonb,
           trang_thai = CASE WHEN trang_thai IN ('cho_gui', 'dang_gui') THEN 'loi' ELSE trang_thai END,
           loi_gan_nhat = CASE WHEN trang_thai IN ('cho_gui', 'dang_gui') THEN 'Huỷ: hồ sơ đã ẩn danh'
                               ELSE loi_gan_nhat END
     WHERE nguoi_dung_id = v_nd;
    -- Thư / thông báo gửi NGƯỜI KHÁC (người phỏng vấn, trưởng bộ phận) có nhắc tên ứng viên.
    UPDATE core.thu_cho_gui SET du_lieu = du_lieu - 'ung_vien'
     WHERE du_lieu ? 'ung_vien' AND (du_lieu ->> 'don_id')::uuid = ANY (v_don);
    UPDATE core.thong_bao
       SET tieu_de = replace(tieu_de, v_ho_ten, 'ứng viên đã ẩn danh'),
           noi_dung = replace(noi_dung, v_ho_ten, 'ứng viên đã ẩn danh')
     WHERE lien_ket = ANY (SELECT '/don/' || x FROM unnest(v_don) x)
       AND (strpos(tieu_de, v_ho_ten) > 0 OR strpos(noi_dung, v_ho_ten) > 0);
    -- Nhật ký chỉ ghi thêm, trừ đúng một việc: gỡ tên / email / SĐT khỏi bản chụp của tài khoản này (kể cả bản chụp
    -- câu UPDATE ở trên vừa sinh ra). Dòng nhật ký — ai làm gì, lúc nào — vẫn giữ.
    UPDATE audit.nhat_ky_hoat_dong
       SET du_lieu_cu = du_lieu_cu - v_khoa_dinh_danh, du_lieu_moi = du_lieu_moi - v_khoa_dinh_danh
     WHERE doi_tuong = 'core.nguoi_dung' AND doi_tuong_id = v_nd::text
       AND (du_lieu_cu ?| v_khoa_dinh_danh OR du_lieu_moi ?| v_khoa_dinh_danh);
  END IF;

  WITH cv_xoa AS (
    UPDATE ho_so.ho_so_cv SET ngay_xoa = now()
     WHERE ung_vien_id = p_ung_vien_id AND ngay_xoa IS NULL
    RETURNING 1)
  SELECT count(*) INTO v_cv FROM cv_xoa;
  RETURN v_cv;
END $$;

CREATE OR REPLACE FUNCTION core.an_danh_ho_so_het_han()
RETURNS TABLE (so_ung_vien integer, so_cv integer)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, ho_so, pg_catalog
AS $$
DECLARE v_uv integer := 0; v_cv integer := 0; r record;
BEGIN
  FOR r IN SELECT uv.ung_vien_id, nd.ho_ten
             FROM core.ung_vien uv JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = uv.nguoi_dung_id
            WHERE uv.ngay_het_han_luu < CURRENT_DATE
              AND (nd.ho_ten <> 'Đã ẩn danh'
                   OR EXISTS (SELECT 1 FROM ho_so.ho_so_cv cv WHERE cv.ung_vien_id = uv.ung_vien_id AND cv.ngay_xoa IS NULL))
  LOOP
    v_cv := v_cv + core.an_danh_ung_vien(r.ung_vien_id);
    IF r.ho_ten <> 'Đã ẩn danh' THEN v_uv := v_uv + 1; END IF;
  END LOOP;
  RETURN QUERY SELECT v_uv, v_cv;
END $$;

CREATE OR REPLACE FUNCTION tuyen_dung.bo_qua_dong_lo_qua_han()
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, danh_muc, pg_catalog
AS $$
DECLARE
  v_ngay int := (danh_muc.tham_so('luu_tru.so_ngay_giu_tep_lo_nhap', '30') #>> '{}')::int;
  v_n int;
BEGIN
  UPDATE tuyen_dung.dong_lo_nhap
     SET trang_thai = 'bo_qua', loi = format('Quá %s ngày chưa xác nhận — tự bỏ qua, tệp bị xoá', v_ngay)
   WHERE trang_thai IN ('cho_doc', 'dang_doc', 'da_doc', 'loi_doc')
     AND ngay_tao < now() - make_interval(days => v_ngay);
  GET DIAGNOSTICS v_n = ROW_COUNT;
  RETURN v_n;
END $$;

CREATE OR REPLACE FUNCTION tuyen_dung.tep_lo_nhap_can_xoa(p_gioi_han integer DEFAULT 100)
RETURNS TABLE (dong_id uuid, khoa_luu_tru text)
LANGUAGE sql STABLE
SECURITY DEFINER
SET search_path = tuyen_dung, ho_so, danh_muc, pg_catalog
AS $$
  SELECT d.dong_id, d.khoa_luu_tru
    FROM tuyen_dung.dong_lo_nhap d
   WHERE d.ngay_xoa_tep IS NULL
     AND d.trang_thai IN ('bo_qua', 'da_co_don', 'da_nhap')
     AND coalesce(d.ngay_xac_nhan, d.ngay_tao)
         < now() - make_interval(days => (danh_muc.tham_so('luu_tru.so_ngay_giu_tep_lo_nhap', '30') #>> '{}')::int)
     AND NOT EXISTS (SELECT 1 FROM ho_so.ho_so_cv cv WHERE cv.khoa_luu_tru = d.khoa_luu_tru)
   ORDER BY coalesce(d.ngay_xac_nhan, d.ngay_tao)
   LIMIT p_gioi_han
$$;

CREATE OR REPLACE FUNCTION tuyen_dung.danh_dau_da_xoa_tep_lo(p_dong_id uuid)
RETURNS boolean
LANGUAGE sql
SECURITY DEFINER
SET search_path = tuyen_dung, ho_so, pg_catalog
AS $$
  UPDATE tuyen_dung.dong_lo_nhap d
     SET ngay_xoa_tep = now(), ho_ten_doc_duoc = NULL, email_doc_duoc = NULL, sdt_doc_duoc = NULL
   WHERE d.dong_id = p_dong_id AND d.ngay_xoa_tep IS NULL
     AND d.trang_thai IN ('bo_qua', 'da_co_don', 'da_nhap')
     AND NOT EXISTS (SELECT 1 FROM ho_so.ho_so_cv cv WHERE cv.khoa_luu_tru = d.khoa_luu_tru)
  RETURNING true
$$;

CREATE OR REPLACE FUNCTION core.xoa_du_lieu_cua_toi()
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, tuyen_dung, pg_catalog
AS $$
DECLARE
  v_nd uuid := core.nguoi_dung_hien_tai();
  v_uv uuid;
  v_mo int;
  v_cv int;
BEGIN
  IF v_nd IS NULL OR current_setting('role') <> 'dis_ung_vien' THEN
    RAISE EXCEPTION 'Chỉ ứng viên tự xoá được dữ liệu của mình' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT uv.ung_vien_id INTO v_uv FROM core.ung_vien uv WHERE uv.nguoi_dung_id = v_nd FOR UPDATE;
  IF v_uv IS NULL THEN
    RAISE EXCEPTION 'Tài khoản không phải tài khoản ứng viên' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT count(*) INTO v_mo FROM tuyen_dung.don_ung_tuyen d
   WHERE d.ung_vien_id = v_uv
     AND d.trang_thai NOT IN ('khong_trung_tuyen', 'ung_vien_tu_choi', 'rut_ho_so', 'khong_phan_hoi');
  IF v_mo > 0 THEN
    RAISE EXCEPTION 'Bạn còn % đơn chưa khép — rút hồ sơ (hoặc liên hệ bộ phận tuyển dụng nếu đã trúng tuyển) rồi xoá', v_mo
      USING ERRCODE = 'check_violation', HINT = 'con_don_chua_khep';
  END IF;
  -- Hạn lưu ở quá khứ: lượt dọn tệp của worker (ho_so.tep_can_xoa) nhận ra CV của người này.
  UPDATE core.ung_vien SET ngay_het_han_luu = CURRENT_DATE - 1 WHERE ung_vien_id = v_uv;
  v_cv := core.an_danh_ung_vien(v_uv);
  RETURN jsonb_build_object('so_cv', v_cv);
END $$;

CREATE OR REPLACE FUNCTION core.don_dep_het_han()
RETURNS TABLE (so_cap_nhat_han integer, so_ung_vien integer, so_cv integer, so_dong_lo_qua_han integer)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE v_han int; r record;
BEGIN
  IF NOT pg_try_advisory_xact_lock(hashtext('core.don_dep_het_han')) THEN
    RETURN QUERY SELECT 0, 0, 0, 0;
    RETURN;
  END IF;
  v_han := core.cap_nhat_han_luu();
  SELECT * INTO r FROM core.an_danh_ho_so_het_han();
  RETURN QUERY SELECT v_han, r.so_ung_vien, r.so_cv, tuyen_dung.bo_qua_dong_lo_qua_han();
END $$;

CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_quyet_dinh()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'UPDATE' THEN
    IF OLD.ket_qua <> 'du_phong' OR NEW.ket_qua = 'du_phong' OR NEW.don_id <> OLD.don_id THEN
      RAISE EXCEPTION 'Chỉ quyết định dự phòng mới sửa được, và chỉ để chốt thành trúng tuyển / không trúng tuyển'
        USING ERRCODE = 'check_violation';
    END IF;
    NEW.ngay_quyet_dinh := now();
  END IF;
  IF NOT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen d
                  WHERE d.don_id = NEW.don_id AND d.trang_thai = 'da_phong_van') THEN
    RAISE EXCEPTION 'Chỉ ra quyết định cho đơn đã phỏng vấn xong' USING ERRCODE = 'check_violation';
  END IF;
  SELECT round(avg((dg.diem_chuyen_mon + dg.diem_thai_do + coalesce(dg.diem_giao_tiep, 0))::numeric
                   / CASE WHEN dg.diem_giao_tiep IS NULL THEN 2 ELSE 3 END), 2)
    INTO NEW.diem_phong_van
    FROM tuyen_dung.danh_gia_phong_van dg
    JOIN tuyen_dung.lich_phong_van l ON l.lich_id = dg.lich_id
   WHERE l.don_id = NEW.don_id;
  IF NEW.diem_phong_van IS NULL THEN
    RAISE EXCEPTION 'Chưa có phiếu đánh giá phỏng vấn nào cho đơn này' USING ERRCODE = 'check_violation';
  END IF;
  SELECT kq.diem_tong INTO NEW.diem_ho_so
    FROM tuyen_dung.ket_qua_cham_diem kq
   WHERE kq.don_id = NEW.don_id AND kq.la_ban_moi_nhat AND kq.nguon_cham = 'cong_thuc';
  RETURN NEW;
END $$;
"""

HAM_CU = r"""
CREATE OR REPLACE FUNCTION core.an_danh_ho_so_het_han()
RETURNS TABLE (so_ung_vien integer, so_cv integer)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, ho_so, pg_catalog
AS $$
DECLARE v_uv integer; v_cv integer;
BEGIN
  -- Ẩn danh thông tin định danh, giữ lại phần thống kê để báo cáo không bị lệch.
  WITH da_xu_ly AS (
    UPDATE core.nguoi_dung nd
       SET ho_ten        = 'Đã ẩn danh',
           email         = ('an.danh.' || nd.nguoi_dung_id || '@vidu.invalid')::core.d_email,
           so_dien_thoai = NULL,
           mat_khau_hash = 'DA_VO_HIEU_HOA',
           trang_thai    = 'da_khoa',
           ngay_xoa      = COALESCE(nd.ngay_xoa, now())
      FROM core.ung_vien uv
     WHERE uv.nguoi_dung_id = nd.nguoi_dung_id
       AND uv.ngay_het_han_luu < CURRENT_DATE
       AND nd.ho_ten <> 'Đã ẩn danh'
    RETURNING nd.nguoi_dung_id)
  SELECT count(*) INTO v_uv FROM da_xu_ly;

  -- Tệp CV gốc thì xoá mềm; job dọn object storage sẽ xoá tệp thật sau đó.
  WITH cv_xoa AS (
    UPDATE ho_so.ho_so_cv cv
       SET ngay_xoa = now()
      FROM core.ung_vien uv
     WHERE uv.ung_vien_id = cv.ung_vien_id
       AND uv.ngay_het_han_luu < CURRENT_DATE
       AND cv.ngay_xoa IS NULL
    RETURNING cv.cv_id)
  SELECT count(*) INTO v_cv FROM cv_xoa;

  RETURN QUERY SELECT v_uv, v_cv;
END $$;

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

CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_quyet_dinh()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen d
                  WHERE d.don_id = NEW.don_id AND d.trang_thai = 'da_phong_van') THEN
    RAISE EXCEPTION 'Chỉ ra quyết định cho đơn đã phỏng vấn xong' USING ERRCODE = 'check_violation';
  END IF;
  SELECT round(avg((dg.diem_chuyen_mon + dg.diem_thai_do + coalesce(dg.diem_giao_tiep, 0))::numeric
                   / CASE WHEN dg.diem_giao_tiep IS NULL THEN 2 ELSE 3 END), 2)
    INTO NEW.diem_phong_van
    FROM tuyen_dung.danh_gia_phong_van dg
    JOIN tuyen_dung.lich_phong_van l ON l.lich_id = dg.lich_id
   WHERE l.don_id = NEW.don_id;
  IF NEW.diem_phong_van IS NULL THEN
    RAISE EXCEPTION 'Chưa có phiếu đánh giá phỏng vấn nào cho đơn này' USING ERRCODE = 'check_violation';
  END IF;
  SELECT kq.diem_tong INTO NEW.diem_ho_so
    FROM tuyen_dung.ket_qua_cham_diem kq
   WHERE kq.don_id = NEW.don_id AND kq.la_ban_moi_nhat AND kq.nguon_cham = 'cong_thuc';
  RETURN NEW;
END $$;
"""

V_MOI = r"""
CREATE OR REPLACE VIEW tuyen_dung.v_pheu_tuyen_dung
WITH (security_invoker = true) AS
SELECT vt.vi_tri_id,
       vt.ma_vi_tri,
       vt.tieu_de,
       vt.phong_ban_id,
       pb.ten_phong_ban,
       vt.trang_thai,
       vt.so_luong_can_tuyen,
       vt.ngay_dang,
       count(d.don_id)                                                         AS so_ho_so,
       count(d.don_id) FILTER (WHERE kq.cham_diem_id IS NOT NULL)              AS so_da_cham,
       count(d.don_id) FILTER (WHERE d.ngay_vao_phong_van IS NOT NULL)         AS so_vao_phong_van,
       count(d.don_id) FILTER (WHERE EXISTS (SELECT 1 FROM tuyen_dung.lich_phong_van l
                                              WHERE l.don_id = d.don_id AND l.trang_thai = 'hoan_thanh'))
                                                                               AS so_da_phong_van,
       count(qd.quyet_dinh_id) FILTER (WHERE qd.ket_qua = 'trung_tuyen')       AS so_trung_tuyen,
       count(d.don_id) FILTER (WHERE d.trang_thai = 'ung_vien_tu_choi')        AS so_tu_choi_nhan_viec,
       round(avg(extract(epoch FROM qd.ngay_quyet_dinh - vt.ngay_dang) / 86400)
               FILTER (WHERE qd.ket_qua = 'trung_tuyen'), 1)                   AS so_ngay_tuyen_tb,
       -- 0017, đặt cuối để CREATE OR REPLACE VIEW nâng được.
       count(qd.quyet_dinh_id) FILTER (WHERE qd.ket_qua = 'du_phong')          AS so_du_phong
  FROM tuyen_dung.vi_tri_tuyen_dung vt
  JOIN core.phong_ban pb ON pb.phong_ban_id = vt.phong_ban_id
  LEFT JOIN tuyen_dung.don_ung_tuyen d ON d.vi_tri_id = vt.vi_tri_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.quyet_dinh_tuyen_dung qd ON qd.don_id = d.don_id
 GROUP BY vt.vi_tri_id, pb.ten_phong_ban;
"""

V_CU = r"""
CREATE OR REPLACE VIEW tuyen_dung.v_pheu_tuyen_dung
WITH (security_invoker = true) AS
SELECT vt.vi_tri_id,
       vt.ma_vi_tri,
       vt.tieu_de,
       vt.phong_ban_id,
       pb.ten_phong_ban,
       vt.trang_thai,
       vt.so_luong_can_tuyen,
       vt.ngay_dang,
       count(d.don_id)                                                         AS so_ho_so,
       count(d.don_id) FILTER (WHERE kq.cham_diem_id IS NOT NULL)              AS so_da_cham,
       count(d.don_id) FILTER (WHERE d.ngay_vao_phong_van IS NOT NULL)         AS so_vao_phong_van,
       count(d.don_id) FILTER (WHERE EXISTS (SELECT 1 FROM tuyen_dung.lich_phong_van l
                                              WHERE l.don_id = d.don_id AND l.trang_thai = 'hoan_thanh'))
                                                                               AS so_da_phong_van,
       count(qd.quyet_dinh_id) FILTER (WHERE qd.ket_qua = 'trung_tuyen')       AS so_trung_tuyen,
       count(d.don_id) FILTER (WHERE d.trang_thai = 'ung_vien_tu_choi')        AS so_tu_choi_nhan_viec,
       round(avg(extract(epoch FROM qd.ngay_quyet_dinh - vt.ngay_dang) / 86400)
               FILTER (WHERE qd.ket_qua = 'trung_tuyen'), 1)                   AS so_ngay_tuyen_tb
  FROM tuyen_dung.vi_tri_tuyen_dung vt
  JOIN core.phong_ban pb ON pb.phong_ban_id = vt.phong_ban_id
  LEFT JOIN tuyen_dung.don_ung_tuyen d ON d.vi_tri_id = vt.vi_tri_id
  LEFT JOIN tuyen_dung.ket_qua_cham_diem kq ON kq.don_id = d.don_id AND kq.la_ban_moi_nhat
        AND kq.nguon_cham = 'cong_thuc'
  LEFT JOIN tuyen_dung.quyet_dinh_tuyen_dung qd ON qd.don_id = d.don_id
 GROUP BY vt.vi_tri_id, pb.ten_phong_ban;
"""

COT_TRIGGER_QD = ("don_id, ket_qua, ly_do, muc_luong_de_xuat, ngay_du_kien_nhan_viec, nguoi_quyet_dinh_id, diem_ho_so, "
                  "diem_phong_van, ngay_quyet_dinh")
HAM_MOI_TEN = ("core.an_danh_ung_vien(uuid)", "tuyen_dung.bo_qua_dong_lo_qua_han()",
               "tuyen_dung.tep_lo_nhap_can_xoa(integer)", "tuyen_dung.danh_dau_da_xoa_tep_lo(uuid)",
               "core.xoa_du_lieu_cua_toi()")
NHAT_KY = (("ky_nang", "ky_nang", "ky_nang_id"), ("tu_dong_nghia", "tu_dong_nghia", "tu_dong_nghia_id"),
           ("nhom_ky_nang", "nhom_ky_nang", "nhom_id"))
CMT_VIEW_CU = ("Phễu tuyển dụng theo tin: nộp, AI chấm xong, vào phỏng vấn, phỏng vấn xong, trúng tuyển; "
               "số ngày tuyển trung bình")
CMT_VIEW_MOI = ("Phễu tuyển dụng theo tin: nộp, AI chấm xong, vào phỏng vấn, phỏng vấn xong, trúng tuyển, dự phòng; "
                "số ngày tuyển trung bình")
CMT_COT = ("Lúc worker xoá tệp của dòng không thành CV (hết hạn giữ tệp lô nhập, 0017) và gỡ liên hệ đọc được")


def upgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("ALTER TABLE tuyen_dung.dong_lo_nhap ADD COLUMN ngay_xoa_tep TIMESTAMP WITH TIME ZONE")
    op.execute(f"COMMENT ON COLUMN tuyen_dung.dong_lo_nhap.ngay_xoa_tep IS '{CMT_COT}'")
    op.execute("DROP FUNCTION core.don_dep_het_han()")
    op.execute(HAM_MOI)
    op.execute("COMMENT ON FUNCTION core.an_danh_ung_vien(uuid) IS 'Ẩn danh một ứng viên (hết hạn lưu hoặc tự yêu cầu "
               "xoá): gỡ thông tin định danh, xoá mềm CV, giữ số liệu thống kê'")
    op.execute("COMMENT ON FUNCTION core.xoa_du_lieu_cua_toi() IS 'Ứng viên tự yêu cầu xoá dữ liệu: ẩn danh ngay "
               "(core.an_danh_ung_vien), tệp CV bị worker xoá sau đó; từ chối nếu còn đơn chưa khép'")
    for h in HAM_MOI_TEN + ("core.don_dep_het_han()",):
        op.execute(f"REVOKE ALL ON FUNCTION {h} FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION core.don_dep_het_han() TO dis_dich_vu_ai, dis_quan_tri")
    op.execute("GRANT EXECUTE ON FUNCTION tuyen_dung.tep_lo_nhap_can_xoa(integer), "
               "tuyen_dung.danh_dau_da_xoa_tep_lo(uuid) TO dis_dich_vu_ai")
    op.execute("GRANT EXECUTE ON FUNCTION core.xoa_du_lieu_cua_toi() TO dis_ung_vien")
    # Quyết định dự phòng.
    op.execute("DROP TRIGGER trg_kiem_tra_quyet_dinh ON tuyen_dung.quyet_dinh_tuyen_dung")
    op.execute(f"CREATE TRIGGER trg_kiem_tra_quyet_dinh BEFORE INSERT OR UPDATE OF {COT_TRIGGER_QD} "
               "ON tuyen_dung.quyet_dinh_tuyen_dung FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_quyet_dinh()")
    op.execute("GRANT UPDATE (ket_qua, ly_do, muc_luong_de_xuat, ngay_du_kien_nhan_viec, nguoi_quyet_dinh_id) "
               "ON tuyen_dung.quyet_dinh_tuyen_dung TO dis_truong_bo_phan")
    op.execute("DROP POLICY qd_cua_toi ON tuyen_dung.quyet_dinh_tuyen_dung")
    op.execute("CREATE POLICY qd_cua_toi ON tuyen_dung.quyet_dinh_tuyen_dung FOR ALL TO dis_ung_vien "
               "USING (core.don_cua_toi(don_id) AND ket_qua <> 'du_phong') "
               "WITH CHECK (core.don_cua_toi(don_id) AND ket_qua <> 'du_phong')")
    op.execute("CREATE POLICY qd_chot_du_phong ON tuyen_dung.quyet_dinh_tuyen_dung FOR UPDATE TO dis_truong_bo_phan "
               "USING (ket_qua = 'du_phong' AND core.don_trong_pham_vi(don_id)) "
               "WITH CHECK (nguoi_quyet_dinh_id = core.nguoi_dung_hien_tai() AND core.don_trong_pham_vi(don_id))")
    op.execute(V_MOI)
    op.execute(f"COMMENT ON VIEW tuyen_dung.v_pheu_tuyen_dung IS '{CMT_VIEW_MOI}'")
    for ten, bang, khoa in NHAT_KY:
        op.execute(f"CREATE TRIGGER trg_nhat_ky_{ten} AFTER INSERT OR UPDATE OR DELETE ON danh_muc.{bang} "
                   f"FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('{khoa}')")


def downgrade() -> None:
    op.execute("SET ROLE dis_owner")
    for ten, bang, _ in NHAT_KY:
        op.execute(f"DROP TRIGGER trg_nhat_ky_{ten} ON danh_muc.{bang}")
    # Cột thêm cuối view: CREATE OR REPLACE không bỏ được cột → xoá view rồi tạo lại (không view nào phụ thuộc nó).
    op.execute("DROP VIEW tuyen_dung.v_pheu_tuyen_dung")
    op.execute(V_CU.replace("CREATE OR REPLACE VIEW", "CREATE VIEW"))
    op.execute("GRANT SELECT ON tuyen_dung.v_pheu_tuyen_dung TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri")
    op.execute(f"COMMENT ON VIEW tuyen_dung.v_pheu_tuyen_dung IS '{CMT_VIEW_CU}'")
    op.execute("DROP POLICY qd_chot_du_phong ON tuyen_dung.quyet_dinh_tuyen_dung")
    op.execute("DROP POLICY qd_cua_toi ON tuyen_dung.quyet_dinh_tuyen_dung")
    op.execute("CREATE POLICY qd_cua_toi ON tuyen_dung.quyet_dinh_tuyen_dung FOR ALL TO dis_ung_vien "
               "USING (core.don_cua_toi(don_id)) WITH CHECK (core.don_cua_toi(don_id))")
    op.execute("REVOKE UPDATE (ket_qua, ly_do, muc_luong_de_xuat, ngay_du_kien_nhan_viec, nguoi_quyet_dinh_id) "
               "ON tuyen_dung.quyet_dinh_tuyen_dung FROM dis_truong_bo_phan")
    op.execute("DROP TRIGGER trg_kiem_tra_quyet_dinh ON tuyen_dung.quyet_dinh_tuyen_dung")
    op.execute("CREATE TRIGGER trg_kiem_tra_quyet_dinh BEFORE INSERT ON tuyen_dung.quyet_dinh_tuyen_dung "
               "FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_quyet_dinh()")
    op.execute("DROP FUNCTION core.don_dep_het_han()")
    op.execute(HAM_CU)
    op.execute("REVOKE ALL ON FUNCTION core.don_dep_het_han() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION core.don_dep_het_han() TO dis_dich_vu_ai, dis_quan_tri")
    for h in HAM_MOI_TEN:
        op.execute(f"DROP FUNCTION {h}")
    op.execute("ALTER TABLE tuyen_dung.dong_lo_nhap DROP COLUMN ngay_xoa_tep")
