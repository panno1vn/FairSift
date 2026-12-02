"""Backend đợt 1: hàm xác thực cho dis_app, view khuyết danh đọc kết quả bộ trích

Revision ID: 0006
Revises: 0005
Ngày tạo: 2026-10-15

Ba thay đổi, đều không đổi bảng (autogenerate không thấy gì — viết tay theo db/ddl/):

1. Sáu hàm xác thực SECURITY DEFINER trong ``core`` (``db/ddl/04_ham_view_core.sql``), cấp
   EXECUTE thẳng cho ``dis_app``. Lúc đăng nhập / đăng ký / làm mới phiên, backend chưa biết
   người dùng là ai nên chưa SET ROLE được, mà không role nghiệp vụ nào đọc được
   ``mat_khau_hash`` hay tạo được tài khoản ứng viên. Phép thử phân quyền số 17.
2. ``ho_so.v_ho_so_khuyet_danh``: khi chưa có dòng ``kinh_nghiem`` / ``hoc_van``, lấy số năm và
   bậc học bộ trích đọc được (lưu trong ``du_lieu_tho``) — bộ trích từ điển + regex chỉ cho một
   con số, không cho tên công ty hay tên trường. Không đọc được thì NULL, không phải 0. Thêm
   cột ``cac_ky_nang_dong_nghia``, ``co_chung_chi``; sửa lỗi chứng chỉ không ghi điểm (JLPT)
   không bao giờ được quy đổi. ``dac_trung_xep_hang()`` lấy ``co_chung_chi`` từ cột mới. Đây là
   chỗ đặc trưng lúc chấm phải khớp lúc huấn luyện (``tools/du_lieu_local/b7_huan_luyen.py``).
   Phép thử phân quyền số 18.
3. Sửa chuỗi băm mật khẩu của tài khoản mẫu: chuỗi cũ trong ``db/seed.py`` là chuỗi giả, không
   khớp "MatKhau@123". Chỉ đụng các dòng còn mang đúng chuỗi giả đó.
"""
from __future__ import annotations

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

HAM_XAC_THUC = ['core.tai_khoan_dang_nhap(text)', 'core.ghi_dang_nhap(uuid, text, boolean, inet)', 'core.dang_ky_ung_vien(text, text, text, text, boolean)', 'core.tao_phien(uuid, bytea, timestamptz, inet, text)', 'core.doi_phien(bytea, bytea, timestamptz)', 'core.thu_hoi_phien(bytea)']
BAM_GIA = '$2b$12$K8fV1QwJ0m3pZ5tGx2bYyOeQx7cN4aLmR6sTuVwXyZaBcDeFgHiJk'
BAM_THAT = '$2b$12$dBusFW/G2Qw9.w4mToIirepV5POWT2kxhgID84Ep56CBeE43PVteK'


def upgrade() -> None:
    op.execute(r"""
-- Thông tin để kiểm mật khẩu. Không có tài khoản thì trả rỗng — ứng dụng vẫn phải băm
-- thử một lần để thời gian trả lời không lộ email nào đã đăng ký.
CREATE OR REPLACE FUNCTION core.tai_khoan_dang_nhap(p_email text)
RETURNS TABLE (nguoi_dung_id uuid, mat_khau_hash text, thuat_toan_bam text,
               trang_thai core.e_trang_thai_tai_khoan, khoa_den timestamptz,
               vai_tro text[])
LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
#variable_conflict use_column
BEGIN
  RETURN QUERY
  SELECT nd.nguoi_dung_id, nd.mat_khau_hash, nd.thuat_toan_bam, nd.trang_thai, nd.khoa_den,
         -- role_database của các vai trò đang hiệu lực (Bảng 7): ứng dụng chỉ SET ROLE
         -- được sang những role có trong danh sách này.
         coalesce((SELECT array_agg(DISTINCT vt.role_database::text)
                     FROM core.nguoi_dung_vai_tro ndvt
                     JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                    WHERE ndvt.nguoi_dung_id = nd.nguoi_dung_id
                      AND ndvt.hieu_luc_tu <= now()
                      AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())),
                  '{}'::text[])
    FROM core.nguoi_dung nd
   WHERE nd.email = p_email::core.d_email
     AND nd.ngay_xoa IS NULL;
EXCEPTION WHEN check_violation THEN
  RETURN;   -- chuỗi không phải email hợp lệ: coi như không có tài khoản
END $$;

-- Ghi kết quả một lần đăng nhập: đếm lần sai, khoá tạm sau 5 lần sai liên tiếp
-- (15 phút), ghi nhật ký. p_nguoi_dung_id NULL = email không tồn tại.
CREATE OR REPLACE FUNCTION core.ghi_dang_nhap(p_nguoi_dung_id uuid, p_email text,
                                              p_thanh_cong boolean, p_dia_chi_ip inet)
RETURNS void
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, audit, pg_catalog
AS $$
DECLARE
  c_so_lan_toi_da constant int      := 5;
  c_thoi_gian_khoa constant interval := '15 minutes';
BEGIN
  IF p_nguoi_dung_id IS NOT NULL THEN
    IF p_thanh_cong THEN
      UPDATE core.nguoi_dung
         SET so_lan_dang_nhap_sai = 0, khoa_den = NULL, lan_dang_nhap_cuoi = now()
       WHERE nguoi_dung_id = p_nguoi_dung_id;
    ELSE
      UPDATE core.nguoi_dung
         SET so_lan_dang_nhap_sai = least(so_lan_dang_nhap_sai + 1, 32767),
             khoa_den = CASE WHEN so_lan_dang_nhap_sai + 1 >= c_so_lan_toi_da
                             THEN now() + c_thoi_gian_khoa ELSE khoa_den END
       WHERE nguoi_dung_id = p_nguoi_dung_id;
    END IF;
  END IF;
  INSERT INTO audit.nhat_ky_hoat_dong
         (nguoi_dung_id, hanh_dong, doi_tuong, doi_tuong_id, du_lieu_moi, dia_chi_ip)
  VALUES (p_nguoi_dung_id,
          (CASE WHEN p_thanh_cong THEN 'dang_nhap' ELSE 'dang_nhap_that_bai' END)::audit.e_hanh_dong,
          'core.nguoi_dung', p_nguoi_dung_id::text,
          CASE WHEN p_nguoi_dung_id IS NULL THEN jsonb_build_object('email', left(p_email, 254)) END,
          p_dia_chi_ip);
END $$;

-- Đăng ký tài khoản ứng viên (UC-01). Tài khoản nội bộ do quản trị viên tạo, không qua đây.
-- Bắt buộc đồng ý xử lý dữ liệu cá nhân (Nghị định 13/2023/NĐ-CP).
CREATE OR REPLACE FUNCTION core.dang_ky_ung_vien(p_ho_ten text, p_email text, p_mat_khau_hash text,
                                                 p_thuat_toan_bam text, p_dong_y_xu_ly_dlcn boolean)
RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_id uuid;
  v_vai_tro uuid;
BEGIN
  IF p_dong_y_xu_ly_dlcn IS NOT TRUE THEN
    RAISE EXCEPTION 'Phải đồng ý cho xử lý dữ liệu cá nhân mới đăng ký được'
      USING ERRCODE = 'check_violation';
  END IF;
  SELECT vt.vai_tro_id INTO STRICT v_vai_tro FROM core.vai_tro vt WHERE vt.ma_vai_tro = 'ung_vien';
  INSERT INTO core.nguoi_dung (ho_ten, email, mat_khau_hash, thuat_toan_bam, trang_thai,
                               dong_y_xu_ly_dlcn, ngay_dong_y_dlcn)
  VALUES (btrim(p_ho_ten), p_email, p_mat_khau_hash, p_thuat_toan_bam, 'dang_hoat_dong', true, now())
  RETURNING nguoi_dung_id INTO v_id;
  INSERT INTO core.ung_vien (nguoi_dung_id) VALUES (v_id);
  INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, ghi_chu)
  VALUES (v_id, v_vai_tro, 'Tự đăng ký');
  RETURN v_id;
END $$;

-- Phiên đăng nhập: chỉ lưu mã băm của refresh token. Tạo sau khi ứng dụng đã kiểm
-- xong mật khẩu.
CREATE OR REPLACE FUNCTION core.tao_phien(p_nguoi_dung_id uuid, p_token_hash bytea,
                                          p_het_han timestamptz, p_dia_chi_ip inet, p_thiet_bi text)
RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE v_id uuid;
BEGIN
  INSERT INTO core.phien_dang_nhap (nguoi_dung_id, token_hash, het_han_luc, dia_chi_ip, thiet_bi)
  VALUES (p_nguoi_dung_id, p_token_hash, p_het_han, p_dia_chi_ip, left(p_thiet_bi, 300))
  RETURNING phien_id INTO v_id;
  RETURN v_id;
END $$;

-- Làm mới phiên theo kiểu xoay vòng: token cũ bị thu hồi, token mới thay chỗ.
-- Token cũ đã bị thu hồi mà còn được dùng lại nghĩa là token đã lộ — thu hồi mọi phiên
-- của tài khoản đó và trả rỗng. Tài khoản bị khoá hay xoá thì cũng trả rỗng.
CREATE OR REPLACE FUNCTION core.doi_phien(p_token_hash_cu bytea, p_token_hash_moi bytea,
                                          p_het_han timestamptz)
RETURNS TABLE (nguoi_dung_id uuid, vai_tro text[])
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
#variable_conflict use_column
DECLARE
  v_phien core.phien_dang_nhap;
BEGIN
  SELECT * INTO v_phien FROM core.phien_dang_nhap p
   WHERE p.token_hash = p_token_hash_cu FOR UPDATE;
  IF NOT FOUND OR v_phien.het_han_luc <= now() THEN
    RETURN;
  END IF;
  IF v_phien.thu_hoi_luc IS NOT NULL THEN
    UPDATE core.phien_dang_nhap p SET thu_hoi_luc = now()
     WHERE p.nguoi_dung_id = v_phien.nguoi_dung_id AND p.thu_hoi_luc IS NULL;
    RETURN;
  END IF;
  UPDATE core.phien_dang_nhap p SET thu_hoi_luc = now() WHERE p.phien_id = v_phien.phien_id;
  IF NOT EXISTS (SELECT 1 FROM core.nguoi_dung nd
                  WHERE nd.nguoi_dung_id = v_phien.nguoi_dung_id
                    AND nd.ngay_xoa IS NULL
                    AND nd.trang_thai = 'dang_hoat_dong'
                    AND (nd.khoa_den IS NULL OR nd.khoa_den <= now())) THEN
    RETURN;
  END IF;
  INSERT INTO core.phien_dang_nhap (nguoi_dung_id, token_hash, het_han_luc, dia_chi_ip, thiet_bi)
  VALUES (v_phien.nguoi_dung_id, p_token_hash_moi, p_het_han, v_phien.dia_chi_ip, v_phien.thiet_bi);
  RETURN QUERY
  SELECT v_phien.nguoi_dung_id,
         coalesce((SELECT array_agg(DISTINCT vt.role_database::text)
                     FROM core.nguoi_dung_vai_tro ndvt
                     JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                    WHERE ndvt.nguoi_dung_id = v_phien.nguoi_dung_id
                      AND ndvt.hieu_luc_tu <= now()
                      AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())),
                  '{}'::text[]);
END $$;

-- Đăng xuất: thu hồi đúng phiên mang token này.
CREATE OR REPLACE FUNCTION core.thu_hoi_phien(p_token_hash bytea)
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
BEGIN
  UPDATE core.phien_dang_nhap SET thu_hoi_luc = now()
   WHERE token_hash = p_token_hash AND thu_hoi_luc IS NULL;
  RETURN FOUND;
END $$;
""")
    for ham in HAM_XAC_THUC:
        op.execute(f"REVOKE ALL ON FUNCTION {ham} FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA core TO dis_app")
    op.execute(f"GRANT EXECUTE ON FUNCTION {', '.join(HAM_XAC_THUC)} TO dis_app")

    op.execute(r"""
CREATE OR REPLACE VIEW ho_so.v_ho_so_khuyet_danh AS
SELECT tx.trich_xuat_id,
       cv.cv_id,
       -- Không có: họ tên, email, điện thoại, ngày sinh, địa chỉ, ảnh.
       tx.tom_tat,
       tx.do_tin_cay,
       tx.can_kiem_tra_tay,
       tx.phien_ban_mo_hinh_id,
       -- Chỉ giữ số năm kinh nghiệm, không giữ tên công ty cũ (dễ suy ra lý lịch).
       -- Có dòng kinh_nghiem (người sửa / bổ sung) thì tính từ các dòng đó; chưa có thì
       -- lấy con số bộ trích đọc được, lưu trong du_lieu_tho. NULL = không đọc được —
       -- mô hình học trên đúng phân biệt "không rõ" với "0 năm" này (đặc trưng nam_khong_ro).
       CASE WHEN EXISTS (SELECT 1 FROM ho_so.kinh_nghiem kn WHERE kn.trich_xuat_id = tx.trich_xuat_id)
            THEN round(ho_so.so_thang_kinh_nghiem(tx.trich_xuat_id) / 12.0, 1)
            WHEN jsonb_typeof(tx.du_lieu_tho -> 'so_nam_kinh_nghiem') = 'number'
            THEN round((tx.du_lieu_tho ->> 'so_nam_kinh_nghiem')::numeric, 1)
       END AS so_nam_kinh_nghiem,
       -- Tương tự: dòng hoc_van trước, mã bậc bộ trích đọc được sau.
       coalesce((SELECT max(bhv.thu_bac)
                   FROM ho_so.hoc_van hv
                   JOIN danh_muc.bac_hoc_van bhv ON bhv.bac_id = hv.bac_id
                  WHERE hv.trich_xuat_id = tx.trich_xuat_id),
                (SELECT bhv.thu_bac FROM danh_muc.bac_hoc_van bhv
                  WHERE bhv.ma_bac = tx.du_lieu_tho ->> 'bac_hoc')) AS bac_hoc_cao_nhat,
       (SELECT array_agg(hv.chuyen_nganh) FILTER (WHERE hv.chuyen_nganh IS NOT NULL)
          FROM ho_so.hoc_van hv WHERE hv.trich_xuat_id = tx.trich_xuat_id) AS cac_chuyen_nganh,
       (SELECT array_agg(ck.ky_nang_id) FILTER (WHERE ck.ky_nang_id IS NOT NULL)
          FROM ho_so.cv_ky_nang ck WHERE ck.trich_xuat_id = tx.trich_xuat_id) AS cac_ky_nang,
       -- Ngoại ngữ: chỉ giữ điểm quy đổi thang 100 cao nhất (Bảng 9), không giữ ngày cấp.
       -- Chứng chỉ không khớp khoảng điểm nào trong bảng quy đổi thì không được tính.
       -- Dòng quy đổi không có khoảng điểm (JLPT N2…) khớp theo tên, kể cả khi chứng chỉ
       -- không ghi điểm — trước đây BETWEEN NULL làm JLPT không bao giờ được tính.
       (SELECT max(qd.diem_thang_100)
          FROM ho_so.ngoai_ngu_cv nn
          JOIN danh_muc.quy_doi_ngoai_ngu qd
            ON qd.ngon_ngu_id = nn.ngon_ngu_id
           AND lower(qd.ten_chung_chi) = lower(nn.ten_chung_chi)
           AND ((qd.diem_tu IS NULL AND qd.diem_den IS NULL)
                OR nn.diem_chung_chi BETWEEN coalesce(qd.diem_tu, nn.diem_chung_chi)
                                         AND coalesce(qd.diem_den, nn.diem_chung_chi))
         WHERE nn.trich_xuat_id = tx.trich_xuat_id) AS diem_ngoai_ngu,
       -- Kỹ năng khớp qua từ đồng nghĩa (do_khop_danh_muc < 1): công thức tính 0,9 thay vì 1,0
       -- (Bảng 9) và mô hình có đặc trưng kn_khop_dong_nghia.
       (SELECT array_agg(ck.ky_nang_id)
          FROM ho_so.cv_ky_nang ck
         WHERE ck.trich_xuat_id = tx.trich_xuat_id
           AND ck.ky_nang_id IS NOT NULL AND ck.do_khop_danh_muc < 1) AS cac_ky_nang_dong_nghia,
       -- Có ghi chứng chỉ ngoại ngữ nào không, kể cả chứng chỉ không có trong bảng quy đổi.
       EXISTS (SELECT 1 FROM ho_so.ngoai_ngu_cv nn
                WHERE nn.trich_xuat_id = tx.trich_xuat_id) AS co_chung_chi
  FROM ho_so.thong_tin_trich_xuat tx
  JOIN ho_so.ho_so_cv cv ON cv.cv_id = tx.cv_id
 WHERE tx.la_ban_moi_nhat
   AND cv.ngay_xoa IS NULL;
""")
    op.execute(r"""
CREATE OR REPLACE FUNCTION tuyen_dung.dac_trung_xep_hang(p_vi_tri_id uuid)
RETURNS TABLE (
  don_id uuid, cv_id uuid, trich_xuat_id uuid,
  kn_yc_bb int, kn_yc_ut int, kn_khop_bb int, kn_khop_ut int, kn_thieu_bb int,
  ti_le_khop_bb numeric, ti_le_khop_ut numeric, ti_le_cv_lien_quan numeric,
  nam_khong_ro int, nam_yc numeric, ti_le_nam numeric, thieu_nam numeric,
  bac_cv numeric, bac_yc numeric, dat_bac int, diem_nn numeric, co_chung_chi int,
  trong_so_ky_nang numeric, trong_so_kinh_nghiem numeric,
  trong_so_hoc_van numeric, trong_so_ngoai_ngu numeric)
LANGUAGE sql STABLE
BEGIN ATOMIC
  WITH yc AS (
    SELECT coalesce(array_agg(t.ky_nang_id) FILTER (WHERE t.loai_tieu_chi = 'ky_nang' AND t.bat_buoc),
                    '{}'::uuid[]) AS bb,
           coalesce(array_agg(t.ky_nang_id) FILTER (WHERE t.loai_tieu_chi = 'ky_nang' AND NOT t.bat_buoc),
                    '{}'::uuid[]) AS ut,
           coalesce(max(t.muc_yeu_cau) FILTER (WHERE t.loai_tieu_chi = 'kinh_nghiem'), 0) AS nam,
           coalesce(max(b.diem_quy_doi) FILTER (WHERE t.loai_tieu_chi = 'hoc_van'), 0) AS bac,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'ky_nang'), 0) AS ts_kn,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'kinh_nghiem'), 0) AS ts_nam,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'hoc_van'), 0) AS ts_hoc,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'ngoai_ngu'), 0) AS ts_nn
      FROM tuyen_dung.tieu_chi_sang_loc t
      LEFT JOIN danh_muc.bac_hoc_van b ON b.bac_id = t.bac_id
     WHERE t.vi_tri_id = p_vi_tri_id
  ), hs AS (
    SELECT d.don_id, h.cv_id, h.trich_xuat_id, h.so_nam_kinh_nghiem, h.diem_ngoai_ngu, h.co_chung_chi,
           coalesce(bcv.diem_quy_doi, 0) AS bac_cv,
           coalesce(h.cac_ky_nang, '{}'::uuid[]) AS kn
      FROM tuyen_dung.don_ung_tuyen d
      JOIN ho_so.v_ho_so_khuyet_danh h ON h.cv_id = d.cv_id
      LEFT JOIN danh_muc.bac_hoc_van bcv ON bcv.thu_bac = h.bac_hoc_cao_nhat
     WHERE d.vi_tri_id = p_vi_tri_id
  ), dem AS (
    SELECT hs.*, yc.*,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.bb))) AS khop_bb,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.ut))) AS khop_ut,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.bb || yc.ut))) AS khop_tat_ca
      FROM hs CROSS JOIN yc
  )
  SELECT dem.don_id, dem.cv_id, dem.trich_xuat_id,
         cardinality(dem.bb), cardinality(dem.ut), dem.khop_bb, dem.khop_ut,
         cardinality(dem.bb) - dem.khop_bb,
         CASE WHEN cardinality(dem.bb) > 0 THEN dem.khop_bb::numeric / cardinality(dem.bb) ELSE -1 END,
         CASE WHEN cardinality(dem.ut) > 0 THEN dem.khop_ut::numeric / cardinality(dem.ut) ELSE -1 END,
         CASE WHEN cardinality(dem.kn) > 0 THEN dem.khop_tat_ca::numeric / cardinality(dem.kn) ELSE 0 END,
         (dem.so_nam_kinh_nghiem IS NULL)::int,
         dem.nam,
         CASE WHEN dem.nam > 0 THEN least(coalesce(dem.so_nam_kinh_nghiem, 0) / dem.nam, 1) ELSE 1 END,
         greatest(dem.nam - coalesce(dem.so_nam_kinh_nghiem, 0), 0),
         dem.bac_cv, dem.bac, (dem.bac_cv >= dem.bac)::int,
         coalesce(dem.diem_ngoai_ngu, 0), dem.co_chung_chi::int,
         dem.ts_kn, dem.ts_nam, dem.ts_hoc, dem.ts_nn
    FROM dem;
END;
""")

    op.execute(f"UPDATE core.nguoi_dung SET mat_khau_hash = '{BAM_THAT}' WHERE mat_khau_hash = '{BAM_GIA}'")


def downgrade() -> None:
    op.execute(f"UPDATE core.nguoi_dung SET mat_khau_hash = '{BAM_GIA}' WHERE mat_khau_hash = '{BAM_THAT}'")
    # Hàm phụ thuộc view (BEGIN ATOMIC) và view cũ ít cột hơn: phải bỏ cả hai rồi tạo lại.
    op.execute("DROP FUNCTION tuyen_dung.dac_trung_xep_hang(uuid)")
    op.execute("DROP VIEW ho_so.v_ho_so_khuyet_danh")
    op.execute(r"""
CREATE VIEW ho_so.v_ho_so_khuyet_danh AS
SELECT tx.trich_xuat_id,
       cv.cv_id,
       -- Không có: họ tên, email, điện thoại, ngày sinh, địa chỉ, ảnh.
       tx.tom_tat,
       tx.do_tin_cay,
       tx.can_kiem_tra_tay,
       tx.phien_ban_mo_hinh_id,
       -- Chỉ giữ số năm kinh nghiệm, không giữ tên công ty cũ (dễ suy ra lý lịch).
       round(ho_so.so_thang_kinh_nghiem(tx.trich_xuat_id) / 12.0, 1) AS so_nam_kinh_nghiem,
       (SELECT max(bhv.thu_bac)
          FROM ho_so.hoc_van hv
          JOIN danh_muc.bac_hoc_van bhv ON bhv.bac_id = hv.bac_id
         WHERE hv.trich_xuat_id = tx.trich_xuat_id) AS bac_hoc_cao_nhat,
       (SELECT array_agg(hv.chuyen_nganh) FILTER (WHERE hv.chuyen_nganh IS NOT NULL)
          FROM ho_so.hoc_van hv WHERE hv.trich_xuat_id = tx.trich_xuat_id) AS cac_chuyen_nganh,
       (SELECT array_agg(ck.ky_nang_id) FILTER (WHERE ck.ky_nang_id IS NOT NULL)
          FROM ho_so.cv_ky_nang ck WHERE ck.trich_xuat_id = tx.trich_xuat_id) AS cac_ky_nang,
       (SELECT max(qd.diem_thang_100)
          FROM ho_so.ngoai_ngu_cv nn
          JOIN danh_muc.quy_doi_ngoai_ngu qd
            ON qd.ngon_ngu_id = nn.ngon_ngu_id
           AND lower(qd.ten_chung_chi) = lower(nn.ten_chung_chi)
           AND nn.diem_chung_chi BETWEEN coalesce(qd.diem_tu, nn.diem_chung_chi)
                                     AND coalesce(qd.diem_den, nn.diem_chung_chi)
         WHERE nn.trich_xuat_id = tx.trich_xuat_id) AS diem_ngoai_ngu
  FROM ho_so.thong_tin_trich_xuat tx
  JOIN ho_so.ho_so_cv cv ON cv.cv_id = tx.cv_id
 WHERE tx.la_ban_moi_nhat
   AND cv.ngay_xoa IS NULL;
""")
    op.execute("COMMENT ON VIEW ho_so.v_ho_so_khuyet_danh IS "
               "'Hồ sơ đã che thông tin nhân khẩu học; dịch vụ AI chỉ được chấm điểm trên view này'")
    op.execute("GRANT SELECT ON ho_so.v_ho_so_khuyet_danh TO dis_dich_vu_ai")
    op.execute(r"""
CREATE FUNCTION tuyen_dung.dac_trung_xep_hang(p_vi_tri_id uuid)
RETURNS TABLE (
  don_id uuid, cv_id uuid, trich_xuat_id uuid,
  kn_yc_bb int, kn_yc_ut int, kn_khop_bb int, kn_khop_ut int, kn_thieu_bb int,
  ti_le_khop_bb numeric, ti_le_khop_ut numeric, ti_le_cv_lien_quan numeric,
  nam_khong_ro int, nam_yc numeric, ti_le_nam numeric, thieu_nam numeric,
  bac_cv numeric, bac_yc numeric, dat_bac int, diem_nn numeric, co_chung_chi int,
  trong_so_ky_nang numeric, trong_so_kinh_nghiem numeric,
  trong_so_hoc_van numeric, trong_so_ngoai_ngu numeric)
LANGUAGE sql STABLE
BEGIN ATOMIC
  WITH yc AS (
    SELECT coalesce(array_agg(t.ky_nang_id) FILTER (WHERE t.loai_tieu_chi = 'ky_nang' AND t.bat_buoc),
                    '{}'::uuid[]) AS bb,
           coalesce(array_agg(t.ky_nang_id) FILTER (WHERE t.loai_tieu_chi = 'ky_nang' AND NOT t.bat_buoc),
                    '{}'::uuid[]) AS ut,
           coalesce(max(t.muc_yeu_cau) FILTER (WHERE t.loai_tieu_chi = 'kinh_nghiem'), 0) AS nam,
           coalesce(max(b.diem_quy_doi) FILTER (WHERE t.loai_tieu_chi = 'hoc_van'), 0) AS bac,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'ky_nang'), 0) AS ts_kn,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'kinh_nghiem'), 0) AS ts_nam,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'hoc_van'), 0) AS ts_hoc,
           coalesce(sum(t.trong_so) FILTER (WHERE t.loai_tieu_chi = 'ngoai_ngu'), 0) AS ts_nn
      FROM tuyen_dung.tieu_chi_sang_loc t
      LEFT JOIN danh_muc.bac_hoc_van b ON b.bac_id = t.bac_id
     WHERE t.vi_tri_id = p_vi_tri_id
  ), hs AS (
    SELECT d.don_id, h.cv_id, h.trich_xuat_id, h.so_nam_kinh_nghiem, h.diem_ngoai_ngu,
           coalesce(bcv.diem_quy_doi, 0) AS bac_cv,
           coalesce(h.cac_ky_nang, '{}'::uuid[]) AS kn
      FROM tuyen_dung.don_ung_tuyen d
      JOIN ho_so.v_ho_so_khuyet_danh h ON h.cv_id = d.cv_id
      LEFT JOIN danh_muc.bac_hoc_van bcv ON bcv.thu_bac = h.bac_hoc_cao_nhat
     WHERE d.vi_tri_id = p_vi_tri_id
  ), dem AS (
    SELECT hs.*, yc.*,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.bb))) AS khop_bb,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.ut))) AS khop_ut,
           cardinality(ARRAY(SELECT unnest(hs.kn) INTERSECT SELECT unnest(yc.bb || yc.ut))) AS khop_tat_ca
      FROM hs CROSS JOIN yc
  )
  SELECT dem.don_id, dem.cv_id, dem.trich_xuat_id,
         cardinality(dem.bb), cardinality(dem.ut), dem.khop_bb, dem.khop_ut,
         cardinality(dem.bb) - dem.khop_bb,
         CASE WHEN cardinality(dem.bb) > 0 THEN dem.khop_bb::numeric / cardinality(dem.bb) ELSE -1 END,
         CASE WHEN cardinality(dem.ut) > 0 THEN dem.khop_ut::numeric / cardinality(dem.ut) ELSE -1 END,
         CASE WHEN cardinality(dem.kn) > 0 THEN dem.khop_tat_ca::numeric / cardinality(dem.kn) ELSE 0 END,
         (dem.so_nam_kinh_nghiem IS NULL)::int,
         dem.nam,
         CASE WHEN dem.nam > 0 THEN least(coalesce(dem.so_nam_kinh_nghiem, 0) / dem.nam, 1) ELSE 1 END,
         greatest(dem.nam - coalesce(dem.so_nam_kinh_nghiem, 0), 0),
         dem.bac_cv, dem.bac, (dem.bac_cv >= dem.bac)::int,
         coalesce(dem.diem_ngoai_ngu, 0), (dem.diem_ngoai_ngu IS NOT NULL)::int,
         dem.ts_kn, dem.ts_nam, dem.ts_hoc, dem.ts_nn
    FROM dem;
END;
""")
    op.execute("COMMENT ON FUNCTION tuyen_dung.dac_trung_xep_hang(uuid) IS "
               "'Đặc trưng Bảng 9b cho mỗi đơn của vị trí; chỉ đọc hồ sơ qua v_ho_so_khuyet_danh "
               "(phép thử phân quyền 14)'")
    op.execute("REVOKE ALL ON FUNCTION tuyen_dung.dac_trung_xep_hang(uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tuyen_dung.dac_trung_xep_hang(uuid) TO dis_dich_vu_ai")
    for ham in HAM_XAC_THUC:
        op.execute(f"DROP FUNCTION {ham}")
    op.execute("REVOKE USAGE ON SCHEMA core FROM dis_app")
