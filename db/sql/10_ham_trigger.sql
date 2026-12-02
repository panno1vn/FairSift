-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 10_ham_trigger.sql — Hàm nghiệp vụ và trigger
-- Đây là nơi các ràng buộc nghiệp vụ trong báo cáo được cài đặt thật sự.
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- ===================================================================
-- 1. Tự cập nhật cột ngay_cap_nhat
-- ===================================================================
DO $$
DECLARE r record;
BEGIN
  FOR r IN
    SELECT c.table_schema, c.table_name
      FROM information_schema.columns c
      JOIN information_schema.tables t
        ON t.table_schema = c.table_schema AND t.table_name = c.table_name
     WHERE c.column_name = 'ngay_cap_nhat'
       AND t.table_type = 'BASE TABLE'
       AND c.table_schema IN ('core', 'danh_muc', 'ho_so', 'tuyen_dung')
  LOOP
    EXECUTE format(
      'CREATE TRIGGER trg_%s_ngay_cap_nhat BEFORE UPDATE ON %I.%I
         FOR EACH ROW EXECUTE FUNCTION core.dat_ngay_cap_nhat()',
      r.table_name, r.table_schema, r.table_name);
  END LOOP;
END $$;

-- ===================================================================
-- 2. Ghi nhật ký thay đổi (dùng chung cho mọi bảng cần theo dõi)
-- ===================================================================
CREATE OR REPLACE FUNCTION audit.ghi_nhat_ky()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = audit, core, pg_catalog
AS $$
DECLARE
  v_cu   jsonb;
  v_moi  jsonb;
  v_id   text;
  v_hanh_dong audit.e_hanh_dong;
  -- Cột nhạy cảm không bao giờ được chép vào nhật ký.
  v_bo_qua text[] := ARRAY['mat_khau_hash', 'token_hash', 'du_lieu_tho'];
BEGIN
  IF TG_OP = 'INSERT' THEN
    v_hanh_dong := 'them';  v_moi := to_jsonb(NEW);
  ELSIF TG_OP = 'UPDATE' THEN
    v_hanh_dong := 'sua';   v_cu  := to_jsonb(OLD);  v_moi := to_jsonb(NEW);
    -- Không ghi gì nếu bản ghi thực chất không đổi.
    IF v_cu = v_moi THEN RETURN NULL; END IF;
  ELSE
    v_hanh_dong := 'xoa';   v_cu  := to_jsonb(OLD);
  END IF;

  v_cu  := v_cu  - v_bo_qua;
  v_moi := v_moi - v_bo_qua;
  v_id  := COALESCE(v_moi, v_cu) ->> (TG_ARGV[0]);

  INSERT INTO audit.nhat_ky_hoat_dong
         (nguoi_dung_id, hanh_dong, doi_tuong, doi_tuong_id, du_lieu_cu, du_lieu_moi, dia_chi_ip)
  VALUES (core.nguoi_dung_hien_tai(), v_hanh_dong,
          TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME, v_id, v_cu, v_moi,
          NULLIF(current_setting('app.dia_chi_ip', true), '')::inet);
  RETURN NULL;
END $$;

COMMENT ON FUNCTION audit.ghi_nhat_ky() IS
  'Trigger AFTER ... FOR EACH ROW; tham số đầu tiên là tên cột khoá chính của bảng';

-- Gắn cho các bảng nhạy cảm: đổi quyền, đổi trạng thái hồ sơ, đổi tiêu chí.
CREATE TRIGGER trg_nhat_ky_nguoi_dung AFTER INSERT OR UPDATE OR DELETE ON core.nguoi_dung
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('nguoi_dung_id');
CREATE TRIGGER trg_nhat_ky_nd_vai_tro AFTER INSERT OR UPDATE OR DELETE ON core.nguoi_dung_vai_tro
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('nguoi_dung_id');
CREATE TRIGGER trg_nhat_ky_vai_tro_quyen AFTER INSERT OR UPDATE OR DELETE ON core.vai_tro_quyen
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('vai_tro_id');
CREATE TRIGGER trg_nhat_ky_vi_tri AFTER INSERT OR UPDATE OR DELETE ON tuyen_dung.vi_tri_tuyen_dung
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('vi_tri_id');
CREATE TRIGGER trg_nhat_ky_tieu_chi AFTER INSERT OR UPDATE OR DELETE ON tuyen_dung.tieu_chi_sang_loc
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('tieu_chi_id');
CREATE TRIGGER trg_nhat_ky_don AFTER INSERT OR UPDATE OR DELETE ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('don_id');
CREATE TRIGGER trg_nhat_ky_quyet_dinh AFTER INSERT OR UPDATE OR DELETE ON tuyen_dung.quyet_dinh_tuyen_dung
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('quyet_dinh_id');
CREATE TRIGGER trg_nhat_ky_tham_so AFTER INSERT OR UPDATE OR DELETE ON danh_muc.tham_so_he_thong
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('ma_tham_so');
-- Lô nhập CV hàng loạt là căn cứ thu thập của hồ sơ nhập hộ: ai nhập, vào tin nào, từ kênh nào.
CREATE TRIGGER trg_nhat_ky_lo_nhap AFTER INSERT OR UPDATE OR DELETE ON tuyen_dung.lo_nhap_cv
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('lo_id');
-- Danh mục kỹ năng (0017): sửa tên chuẩn / từ đồng nghĩa / nhóm đổi kết quả trích xuất và chấm điểm của mọi CV sau đó.
CREATE TRIGGER trg_nhat_ky_ky_nang AFTER INSERT OR UPDATE OR DELETE ON danh_muc.ky_nang
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('ky_nang_id');
CREATE TRIGGER trg_nhat_ky_tu_dong_nghia AFTER INSERT OR UPDATE OR DELETE ON danh_muc.tu_dong_nghia
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('tu_dong_nghia_id');
CREATE TRIGGER trg_nhat_ky_nhom_ky_nang AFTER INSERT OR UPDATE OR DELETE ON danh_muc.nhom_ky_nang
  FOR EACH ROW EXECUTE FUNCTION audit.ghi_nhat_ky('nhom_id');

-- ===================================================================
-- 3. Tổng trọng số tiêu chí của một vị trí phải bằng 100%
--    (ràng buộc nghiệp vụ nêu ở mục 6.3 của báo cáo)
-- ===================================================================
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_tong_trong_so()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_vi_tri uuid := COALESCE(NEW.vi_tri_id, OLD.vi_tri_id);
  v_tong   numeric;
  v_trang_thai tuyen_dung.e_trang_thai_vi_tri;
BEGIN
  SELECT trang_thai INTO v_trang_thai
    FROM tuyen_dung.vi_tri_tuyen_dung WHERE vi_tri_id = v_vi_tri;

  -- Tin còn ở trạng thái nháp thì cho phép khai dở dang.
  IF v_trang_thai IS NULL OR v_trang_thai = 'nhap' THEN
    RETURN NULL;
  END IF;

  SELECT COALESCE(sum(trong_so), 0) INTO v_tong
    FROM tuyen_dung.tieu_chi_sang_loc WHERE vi_tri_id = v_vi_tri;

  IF round(v_tong, 4) <> 1.0000 THEN
    RAISE EXCEPTION
      'Tổng trọng số tiêu chí của vị trí % phải bằng 100 phần trăm, hiện là % phần trăm',
      v_vi_tri, round(v_tong * 100, 2)
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NULL;
END $$;

-- DEFERRABLE: cho phép sửa nhiều dòng tiêu chí trong một transaction,
-- chỉ kiểm tra tổng ở thời điểm COMMIT.
CREATE CONSTRAINT TRIGGER trg_tong_trong_so
  AFTER INSERT OR UPDATE OR DELETE ON tuyen_dung.tieu_chi_sang_loc
  DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_tong_trong_so();

-- ===================================================================
-- 4. Giữ đúng một "bản mới nhất" cho trích xuất và chấm điểm
-- ===================================================================
-- BEFORE, không phải AFTER: chỉ mục duy nhất từng phần (trich_xuat_moi_nhat_uq,
-- cham_diem_moi_nhat_uq) bị kiểm NGAY khi dòng mới chèn vào — lúc trigger AFTER chạy để gỡ cờ
-- của bản cũ thì câu INSERT đã hỏng rồi. Chỉ mục từng phần không khai DEFERRABLE được, nên phải gỡ cờ
-- bản cũ TRƯỚC. Bản AFTER cũ chỉ chạy được khi mỗi đơn chưa có bản nào; chấm lại lần hai là hỏng
-- (phát hiện khi viết worker, migration 0007). NEW.<khoá chính> đã có giá trị mặc định ở BEFORE.
CREATE OR REPLACE FUNCTION ho_so.dat_ban_trich_xuat_moi_nhat()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ho_so, pg_catalog
AS $$
BEGIN
  UPDATE ho_so.thong_tin_trich_xuat
     SET la_ban_moi_nhat = false
   WHERE cv_id = NEW.cv_id
     AND trich_xuat_id <> NEW.trich_xuat_id
     AND la_ban_moi_nhat;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_trich_xuat_moi_nhat
  BEFORE INSERT OR UPDATE OF la_ban_moi_nhat ON ho_so.thong_tin_trich_xuat
  FOR EACH ROW WHEN (NEW.la_ban_moi_nhat)
  EXECUTE FUNCTION ho_so.dat_ban_trich_xuat_moi_nhat();

CREATE OR REPLACE FUNCTION tuyen_dung.dat_ban_cham_diem_moi_nhat()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  UPDATE tuyen_dung.ket_qua_cham_diem
     SET la_ban_moi_nhat = false
   WHERE don_id = NEW.don_id
     AND nguon_cham = NEW.nguon_cham   -- mỗi nguồn chấm có bản mới nhất riêng
     AND cham_diem_id <> NEW.cham_diem_id
     AND la_ban_moi_nhat;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_cham_diem_moi_nhat
  BEFORE INSERT OR UPDATE OF la_ban_moi_nhat ON tuyen_dung.ket_qua_cham_diem
  FOR EACH ROW WHEN (NEW.la_ban_moi_nhat)
  EXECUTE FUNCTION tuyen_dung.dat_ban_cham_diem_moi_nhat();

-- ===================================================================
-- 5. Tiêu chí đổi -> đưa toàn bộ đơn của vị trí vào hàng đợi chấm lại
--    (ràng buộc nghiệp vụ nêu ở mục 5.2 và 6.3)
-- ===================================================================
-- FOR EACH ROW, không phải FOR EACH STATEMENT: ở trigger mức câu lệnh NEW / OLD luôn là NULL,
-- nên bản cũ (mức câu lệnh) chạy "UPDATE … WHERE vi_tri_id = NULL" và chưa bao giờ đưa đơn nào về
-- chấm lại. Phát hiện khi viết worker (migration 0007, phép thử phân quyền 19).
-- SECURITY DEFINER: đây là chuyển trạng thái của HỆ THỐNG (tiêu chí đổi → chấm lại), không phải của
-- người sửa tiêu chí, nên không đi qua máy trạng thái theo role ở mục 9 bên dưới.
CREATE OR REPLACE FUNCTION tuyen_dung.danh_dau_cham_lai()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  UPDATE tuyen_dung.don_ung_tuyen
     SET trang_thai = 'dang_sang_loc'
   WHERE vi_tri_id = COALESCE(NEW.vi_tri_id, OLD.vi_tri_id)
     AND trang_thai IN ('da_cham_diem', 'can_kiem_tra_tay');
  RETURN NULL;
END $$;

CREATE TRIGGER trg_tieu_chi_doi_cham_lai
  AFTER INSERT OR UPDATE OR DELETE ON tuyen_dung.tieu_chi_sang_loc
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.danh_dau_cham_lai();

-- ===================================================================
-- 6. Lịch phỏng vấn: tính khoảng thời gian và đồng bộ cho người phỏng vấn
-- ===================================================================
CREATE OR REPLACE FUNCTION tuyen_dung.dat_khoang_lich()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
BEGIN
  NEW.khoang_thoi_gian := tstzrange(
      NEW.thoi_gian_bat_dau,
      NEW.thoi_gian_bat_dau + make_interval(mins => NEW.thoi_luong_phut), '[)');
  RETURN NEW;
END $$;

CREATE TRIGGER trg_khoang_lich
  BEFORE INSERT OR UPDATE OF thoi_gian_bat_dau, thoi_luong_phut
  ON tuyen_dung.lich_phong_van
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.dat_khoang_lich();

-- Lịch đã huỷ / đã xong / ứng viên vắng không còn giữ giờ của người phỏng vấn: khoảng của họ thành 'empty' — khoảng
-- rỗng không giao với khoảng nào, nên ràng buộc loại trừ bỏ qua mà không cần cột hay điều kiện riêng (0012; trước đó
-- lịch đã huỷ vẫn chặn người phỏng vấn nhận buổi khác cùng giờ).
CREATE OR REPLACE FUNCTION tuyen_dung.dong_bo_khoang_phong_van()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  SELECT CASE WHEN trang_thai IN ('da_huy', 'hoan_thanh', 'ung_vien_vang') THEN 'empty'::tstzrange
              ELSE khoang_thoi_gian END
    INTO NEW.khoang_thoi_gian
    FROM tuyen_dung.lich_phong_van WHERE lich_id = NEW.lich_id;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_khoang_phong_van
  BEFORE INSERT OR UPDATE OF lich_id ON tuyen_dung.nguoi_phong_van
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.dong_bo_khoang_phong_van();

-- Lịch dời giờ thì khoảng thời gian của người phỏng vấn phải dời theo; lịch khép lại thì trả giờ (khoảng rỗng).
-- Điều kiện WHEN lọc đúng hai trường hợp đó: ứng viên xác nhận / xin đổi lịch không chạm tới bảng người phỏng vấn
-- (ứng viên không có quyền trên bảng này).
CREATE OR REPLACE FUNCTION tuyen_dung.doi_gio_phong_van()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
BEGIN
  UPDATE tuyen_dung.nguoi_phong_van
     SET khoang_thoi_gian = CASE WHEN NEW.trang_thai IN ('da_huy', 'hoan_thanh', 'ung_vien_vang')
                                 THEN 'empty'::tstzrange ELSE NEW.khoang_thoi_gian END
   WHERE lich_id = NEW.lich_id;
  RETURN NULL;
END $$;

CREATE TRIGGER trg_doi_gio_phong_van
  AFTER UPDATE OF thoi_gian_bat_dau, thoi_luong_phut, trang_thai ON tuyen_dung.lich_phong_van
  FOR EACH ROW WHEN (OLD.khoang_thoi_gian IS DISTINCT FROM NEW.khoang_thoi_gian
                     OR (NEW.trang_thai IN ('da_huy', 'hoan_thanh', 'ung_vien_vang')
                         AND OLD.trang_thai IS DISTINCT FROM NEW.trang_thai))
  EXECUTE FUNCTION tuyen_dung.doi_gio_phong_van();

-- ===================================================================
-- 7. Xếp hạng ứng viên của một vị trí
-- ===================================================================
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

COMMENT ON FUNCTION tuyen_dung.xep_hang_vi_tri(uuid) IS
  'Tính lại thứ hạng cho toàn bộ hồ sơ của một vị trí, TÁCH RIÊNG theo nguon_cham '
  '(công thức đối chứng và mô hình xếp hạng có bảng xếp hạng độc lập). Hồ sơ không '
  'đạt tiêu chí bắt buộc bị xếp xuống cuối nhưng VẪN có thứ hạng và vẫn hiển thị';

-- ===================================================================
-- 8. Dọn dữ liệu hết hạn lưu (Luật Bảo vệ dữ liệu cá nhân 2025, Nghị định 356/2025/NĐ-CP)
-- ===================================================================
-- Ẩn danh MỘT ứng viên (0017): dùng chung cho hồ sơ hết hạn lưu (an_danh_ho_so_het_han) và ứng viên tự yêu cầu xoá
-- (core.xoa_du_lieu_cua_toi, mục 17). Gỡ mọi chỗ còn tên / email / SĐT / ngày sinh / địa chỉ; giữ đơn, điểm, quyết định
-- để báo cáo không bị lệch. Tệp CV gốc: xoá mềm ở đây, worker xoá tệp thật (ho_so.tep_can_xoa) — muốn tệp bị xoá thì
-- ngay_het_han_luu phải ở quá khứ. Trả số CV vừa xoá mềm. Không GRANT cho role nào: chỉ gọi qua hai hàm trên.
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

COMMENT ON FUNCTION core.an_danh_ung_vien(uuid) IS
  'Ẩn danh một ứng viên (hết hạn lưu hoặc tự yêu cầu xoá): gỡ thông tin định danh, xoá mềm CV, giữ số liệu thống kê';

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

COMMENT ON FUNCTION core.an_danh_ho_so_het_han() IS
  'Chạy hằng ngày: ẩn danh ứng viên quá thời hạn lưu và xoá mềm tệp CV của họ';

-- ===================================================================
-- 9. Máy trạng thái ở tầng database (Hình 10, Hình 11 của báo cáo)
-- ===================================================================
-- Backend kiểm chuyển trạng thái trước (sang_loc/trang_thai.py), ở đây kiểm lại theo đúng role
-- đang SET ROLE: GRANT cho ứng viên quyền UPDATE cột trang_thai (để rút hồ sơ), nên thiếu lớp này thì
-- ai nối thẳng database bằng role ứng viên tự đặt được đơn của mình thành trung_tuyen.
-- Role không phải role nghiệp vụ (dis_owner chạy job, hàm SECURITY DEFINER như danh_dau_cham_lai,
-- superuser) không bị chặn — đó là đường của hệ thống.
-- Nguyên tắc xuyên suốt: dịch vụ AI chỉ có ba mũi tên, không mũi tên nào tới khong_trung_tuyen.

CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_trang_thai_don()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_canh text;
  v_dang_xu_ly text[] := ARRAY['moi_nop', 'dang_sang_loc', 'da_cham_diem', 'can_kiem_tra_tay',
                               'vao_vong_phong_van', 'da_phong_van'];
  -- Chuyên viên không có mũi tên nào rời da_phong_van (0019): kết quả sau phỏng vấn là quyết định của trưởng bộ phận.
  v_chuyen_vien text[] := ARRAY['da_cham_diem>vao_vong_phong_van', 'da_cham_diem>khong_trung_tuyen',
                                'can_kiem_tra_tay>dang_sang_loc', 'vao_vong_phong_van>da_phong_van',
                                'vao_vong_phong_van>khong_phan_hoi', 'trung_tuyen>ung_vien_tu_choi'];
  v_hop_le boolean;
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.trang_thai <> 'moi_nop' THEN
      RAISE EXCEPTION 'Đơn mới phải ở trạng thái moi_nop, không phải %', NEW.trang_thai
        USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.trang_thai = OLD.trang_thai THEN
    RETURN NEW;
  END IF;
  v_canh := OLD.trang_thai::text || '>' || NEW.trang_thai::text;
  v_hop_le := CASE current_user
    WHEN 'dis_dich_vu_ai' THEN
      v_canh = ANY (ARRAY['moi_nop>dang_sang_loc', 'dang_sang_loc>da_cham_diem', 'dang_sang_loc>can_kiem_tra_tay'])
    WHEN 'dis_tuyen_dung' THEN v_canh = ANY (v_chuyen_vien)
    WHEN 'dis_truong_bo_phan' THEN
      v_canh = ANY (v_chuyen_vien || ARRAY['da_phong_van>trung_tuyen', 'da_phong_van>khong_trung_tuyen'])
    WHEN 'dis_ung_vien' THEN
      (NEW.trang_thai = 'rut_ho_so' AND OLD.trang_thai::text = ANY (v_dang_xu_ly))
      OR v_canh = 'trung_tuyen>ung_vien_tu_choi'
    ELSE false
  END;
  IF NOT v_hop_le THEN
    RAISE EXCEPTION 'Vai trò % không được chuyển đơn từ % sang %', current_user, OLD.trang_thai, NEW.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  -- Kết quả sau phỏng vấn phải có quyết định tuyển dụng của trưởng bộ phận đứng tên, có lý do — đi qua bảng
  -- quyet_dinh_tuyen_dung chứ không chỉ một cú bấm đổi trạng thái: trúng tuyển từ 0012, không trúng tuyển sau phỏng
  -- vấn từ 0019 (loại ở vòng hồ sơ, da_cham_diem → khong_trung_tuyen, vẫn là việc của chuyên viên).
  -- IF lồng nhau, không viết "A AND NOT EXISTS (…)": câu truy vấn con được kiểm quyền ngay khi lập kế hoạch, kể cả khi
  -- A sai — dịch vụ AI (không có quyền đọc bảng quyết định) sẽ hỏng ở mọi lần đổi trạng thái.
  IF NEW.trang_thai = 'trung_tuyen' THEN
    IF NOT EXISTS (SELECT 1 FROM tuyen_dung.quyet_dinh_tuyen_dung q
                    WHERE q.don_id = NEW.don_id AND q.ket_qua = 'trung_tuyen') THEN
      RAISE EXCEPTION 'Đơn chỉ sang trúng tuyển khi đã có quyết định tuyển dụng' USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  IF NEW.trang_thai = 'khong_trung_tuyen' THEN
    IF OLD.trang_thai = 'da_phong_van' THEN
      IF NOT EXISTS (SELECT 1 FROM tuyen_dung.quyet_dinh_tuyen_dung q
                      WHERE q.don_id = NEW.don_id AND q.ket_qua = 'khong_trung_tuyen') THEN
        RAISE EXCEPTION 'Đơn đã phỏng vấn chỉ sang không trúng tuyển khi đã có quyết định tuyển dụng'
          USING ERRCODE = 'check_violation';
      END IF;
    END IF;
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_trang_thai_don
  BEFORE INSERT OR UPDATE OF trang_thai ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_trang_thai_don();

-- Đơn chỉ được nộp bằng CV của chính ứng viên. Khoá ngoại không chịu RLS: thiếu kiểm tra này thì
-- ứng viên đoán được uuid CV của người khác là nộp hộ được. SECURITY DEFINER vì phải nhìn được CV
-- không thuộc người đang đăng nhập để nói "không".
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_cv_cua_don()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ho_so, pg_catalog
AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM ho_so.ho_so_cv cv
                  WHERE cv.cv_id = NEW.cv_id AND cv.ung_vien_id = NEW.ung_vien_id AND cv.ngay_xoa IS NULL) THEN
    RAISE EXCEPTION 'CV không thuộc ứng viên của đơn hoặc đã bị xoá' USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_cv_cua_don
  BEFORE INSERT OR UPDATE OF cv_id, ung_vien_id ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_cv_cua_don();

-- Tin tuyển dụng: chỉ trưởng bộ phận đưa tin chờ duyệt lên dang_dang (đứng tên chính mình); gửi duyệt
-- phải có ít nhất một tiêu chí và tổng trọng số 100% — trigger trg_tong_trong_so chỉ kiểm khi SỬA tiêu
-- chí, không kiểm lúc đổi trạng thái tin.
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_trang_thai_vi_tri()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_canh text;
  v_chung text[] := ARRAY['dang_dang>tam_dung', 'dang_dang>da_dong', 'tam_dung>dang_dang', 'tam_dung>da_dong'];
  v_so int;
  v_tong numeric;
  v_hop_le boolean;
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.trang_thai <> 'nhap' THEN
      RAISE EXCEPTION 'Tin mới phải ở trạng thái nhap' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
  END IF;
  IF NEW.trang_thai = OLD.trang_thai THEN
    RETURN NEW;
  END IF;
  v_canh := OLD.trang_thai::text || '>' || NEW.trang_thai::text;
  -- Gán vào biến trước: PL/pgSQL đọc điều kiện IF tới chữ THEN đầu tiên, kể cả THEN nằm trong CASE.
  v_hop_le := CASE current_user
       WHEN 'dis_tuyen_dung' THEN v_canh = ANY (v_chung || ARRAY['nhap>cho_duyet', 'bi_tu_choi>nhap'])
       WHEN 'dis_truong_bo_phan' THEN v_canh = ANY (v_chung || ARRAY['cho_duyet>dang_dang', 'cho_duyet>bi_tu_choi'])
       ELSE false
     END;
  IF NOT v_hop_le THEN
    RAISE EXCEPTION 'Vai trò % không được chuyển tin từ % sang %', current_user, OLD.trang_thai, NEW.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  IF OLD.trang_thai = 'cho_duyet' AND NEW.nguoi_duyet_id IS DISTINCT FROM core.nguoi_dung_hien_tai() THEN
    RAISE EXCEPTION 'Người duyệt phải là người đang đăng nhập' USING ERRCODE = 'check_violation';
  END IF;
  IF NEW.trang_thai = 'cho_duyet' THEN
    SELECT count(*), coalesce(sum(trong_so), 0) INTO v_so, v_tong
      FROM tuyen_dung.tieu_chi_sang_loc WHERE vi_tri_id = NEW.vi_tri_id;
    IF v_so = 0 OR round(v_tong, 4) <> 1.0000 THEN
      RAISE EXCEPTION 'Gửi duyệt cần ít nhất một tiêu chí và tổng trọng số 100 phần trăm, hiện là % phần trăm',
        round(v_tong * 100, 2) USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_trang_thai_vi_tri
  BEFORE INSERT OR UPDATE OF trang_thai ON tuyen_dung.vi_tri_tuyen_dung
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_trang_thai_vi_tri();

-- Lịch phỏng vấn (Hình 11; 0012). Chuyên viên đặt lịch, gửi thư mời, ghi nhận xác nhận ứng viên báo qua điện thoại,
-- mở lại để đổi giờ, đánh dấu xong / vắng, huỷ. Ứng viên chỉ xác nhận hoặc xin đổi — GRANT cho ứng viên quyền UPDATE
-- cột trang_thai, nên thiếu lớp này thì ứng viên tự đặt được lịch của mình thành hoan_thanh. Trưởng bộ phận không sửa
-- lịch (chỉ có SELECT), họ tham gia với tư cách người phỏng vấn qua phiếu đánh giá.
-- Đã gửi thư mời thì giờ / địa điểm không sửa thẳng được: phải qua doi_lich → da_len_lich rồi gửi lại thư (lan_moi
-- tăng, tệp .ics mới thay sự kiện cũ trong lịch Outlook / Google của người nhận).
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_trang_thai_lich()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_canh text;
  v_hop_le boolean;
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.trang_thai <> 'da_len_lich' OR NEW.lan_moi <> 0 THEN
      RAISE EXCEPTION 'Lịch mới phải ở trạng thái da_len_lich' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
  END IF;
  IF OLD.trang_thai NOT IN ('da_len_lich', 'doi_lich')
     AND (NEW.don_id, NEW.vong_phong_van, NEW.thoi_gian_bat_dau, NEW.thoi_luong_phut, NEW.hinh_thuc,
          NEW.dia_diem_hoac_link)
         IS DISTINCT FROM (OLD.don_id, OLD.vong_phong_van, OLD.thoi_gian_bat_dau, OLD.thoi_luong_phut,
                           OLD.hinh_thuc, OLD.dia_diem_hoac_link) THEN
    RAISE EXCEPTION 'Lịch đã gửi thư mời: muốn đổi giờ hoặc địa điểm thì chuyển sang doi_lich trước'
      USING ERRCODE = 'check_violation';
  END IF;
  IF NEW.trang_thai = OLD.trang_thai THEN
    RETURN NEW;
  END IF;
  v_canh := OLD.trang_thai::text || '>' || NEW.trang_thai::text;
  v_hop_le := CASE current_user
    WHEN 'dis_tuyen_dung' THEN
      v_canh = ANY (ARRAY['da_len_lich>cho_xac_nhan', 'cho_xac_nhan>da_xac_nhan', 'cho_xac_nhan>doi_lich',
                          'da_xac_nhan>doi_lich', 'doi_lich>da_len_lich', 'da_xac_nhan>hoan_thanh',
                          'da_xac_nhan>ung_vien_vang', 'da_len_lich>da_huy', 'cho_xac_nhan>da_huy',
                          'da_xac_nhan>da_huy', 'doi_lich>da_huy'])
    WHEN 'dis_ung_vien' THEN
      v_canh = ANY (ARRAY['cho_xac_nhan>da_xac_nhan', 'cho_xac_nhan>doi_lich', 'da_xac_nhan>doi_lich'])
    ELSE false
  END;
  IF NOT v_hop_le THEN
    RAISE EXCEPTION 'Vai trò % không được chuyển lịch từ % sang %', current_user, OLD.trang_thai, NEW.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  IF NEW.trang_thai IN ('hoan_thanh', 'ung_vien_vang') AND NEW.thoi_gian_bat_dau > now() THEN
    RAISE EXCEPTION 'Buổi phỏng vấn chưa tới giờ' USING ERRCODE = 'check_violation';
  END IF;
  IF NEW.trang_thai = 'hoan_thanh' THEN     -- IF lồng nhau: xem kiem_tra_trang_thai_don
    IF NOT EXISTS (SELECT 1 FROM tuyen_dung.danh_gia_phong_van dg WHERE dg.lich_id = NEW.lich_id) THEN
      RAISE EXCEPTION 'Phỏng vấn xong phải có ít nhất một phiếu đánh giá' USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  IF NEW.trang_thai = 'cho_xac_nhan' THEN
    NEW.lan_moi := OLD.lan_moi + 1;
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_trang_thai_lich
  BEFORE INSERT OR UPDATE ON tuyen_dung.lich_phong_van
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_trang_thai_lich();

-- Phiếu đánh giá chỉ viết khi buổi phỏng vấn đã diễn ra (lịch đã xác nhận / đã xong, tới giờ), và chỉ sửa được tới
-- lúc đơn có quyết định — quyết định được ra với đúng những phiếu đang có trước mặt (0012).
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_phieu_danh_gia()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  l record;
BEGIN
  IF current_user NOT IN ('dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                          'dis_quan_tri', 'dis_dich_vu_ai') THEN
    RETURN NEW;
  END IF;
  SELECT x.trang_thai, x.thoi_gian_bat_dau, x.don_id INTO l
    FROM tuyen_dung.lich_phong_van x WHERE x.lich_id = NEW.lich_id;
  IF NOT FOUND OR l.trang_thai NOT IN ('da_xac_nhan', 'hoan_thanh') OR l.thoi_gian_bat_dau > now() THEN
    RAISE EXCEPTION 'Chỉ viết phiếu đánh giá cho buổi phỏng vấn đã diễn ra' USING ERRCODE = 'check_violation';
  END IF;
  IF EXISTS (SELECT 1 FROM tuyen_dung.quyet_dinh_tuyen_dung q WHERE q.don_id = l.don_id) THEN
    RAISE EXCEPTION 'Đơn đã có quyết định tuyển dụng, phiếu đánh giá không sửa được nữa'
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_phieu_danh_gia
  BEFORE INSERT OR UPDATE ON tuyen_dung.danh_gia_phong_van
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_phieu_danh_gia();

-- Quyết định tuyển dụng: đơn đã phỏng vấn xong, có ít nhất một phiếu đánh giá. Điểm hồ sơ (cột công thức) và điểm
-- phỏng vấn (trung bình các phiếu) do database chụp lại, không lấy số ứng dụng gửi lên (0012).
-- Dự phòng (0017): đơn giữ ở da_phong_van; quyết định dự phòng là quyết định DUY NHẤT sửa được — trưởng bộ phận chốt nó
-- thành trúng tuyển / không trúng tuyển (đứng tên người chốt, chụp lại điểm, ngày quyết định = lúc chốt; nhật ký giữ
-- bản dự phòng cũ). Ứng viên không thấy quyết định dự phòng (RLS qd_cua_toi).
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

-- UPDATE chỉ theo các cột của quyết định: ứng viên ghi ung_vien_phan_hoi (đồng ý nhận việc) không chạm trigger này.
CREATE TRIGGER trg_kiem_tra_quyet_dinh
  BEFORE INSERT OR UPDATE OF don_id, ket_qua, ly_do, muc_luong_de_xuat, ngay_du_kien_nhan_viec, nguoi_quyet_dinh_id,
                             diem_ho_so, diem_phong_van, ngay_quyet_dinh
  ON tuyen_dung.quyet_dinh_tuyen_dung
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_quyet_dinh();

-- ===================================================================
-- 10. Bản chụp hiển thị của bảng xếp hạng (audit.lan_xem_xep_hang)
-- ===================================================================
-- Ghi qua hàm này, không cấp INSERT thẳng: người xem lấy từ phiên (core.nguoi_dung_hien_tai()), ứng
-- dụng không tự khai được; chỉ ghi được tin nằm trong phạm vi của người xem; mọi đơn trong bản chụp phải
-- thuộc đúng tin đó. p_dong là mảng JSON các dòng đã hiện, theo thứ tự trên màn hình:
--   [{"don_id": …, "thu_hang": …, "thu_hang_mo_hinh": …, "diem_tong": …, "diem_mo_hinh": …}, …]
CREATE OR REPLACE FUNCTION audit.ghi_lan_xem_xep_hang(p_vi_tri_id uuid, p_cot_sap_xep text,
                                                      p_loc_trang_thai text, p_bo_qua integer,
                                                      p_phien_ban_mo_hinh text, p_dong jsonb)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = audit, core, tuyen_dung, pg_catalog
AS $$
DECLARE
  v_nguoi uuid := core.nguoi_dung_hien_tai();
  v_id uuid;
BEGIN
  IF v_nguoi IS NULL THEN
    RAISE EXCEPTION 'Chưa có danh tính người dùng trong phiên' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM tuyen_dung.vi_tri_tuyen_dung vt
                  WHERE vt.vi_tri_id = p_vi_tri_id AND core.trong_pham_vi(vt.phong_ban_id)) THEN
    RAISE EXCEPTION 'Tin không tồn tại hoặc ngoài phạm vi của người xem' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF EXISTS (SELECT 1 FROM jsonb_array_elements(p_dong) d
              WHERE NOT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen don
                                 WHERE don.don_id = (d ->> 'don_id')::uuid AND don.vi_tri_id = p_vi_tri_id)) THEN
    RAISE EXCEPTION 'Bản chụp có đơn không thuộc tin này' USING ERRCODE = 'check_violation';
  END IF;
  INSERT INTO audit.lan_xem_xep_hang
         (vi_tri_id, nguoi_xem_id, role_database, cot_sap_xep, loc_trang_thai, bo_qua, so_dong, phien_ban_mo_hinh)
  -- current_user ở đây là chủ hàm; role người gọi đã SET ROLE nằm trong tham số 'role'.
  VALUES (p_vi_tri_id, v_nguoi, current_setting('role'), p_cot_sap_xep, p_loc_trang_thai, p_bo_qua,
          jsonb_array_length(p_dong), p_phien_ban_mo_hinh)
  RETURNING lan_xem_id INTO v_id;
  INSERT INTO audit.dong_xem_xep_hang
         (lan_xem_id, thu_tu_hien_thi, don_id, thu_hang_cong_thuc, thu_hang_mo_hinh, diem_cong_thuc, diem_mo_hinh)
  SELECT v_id, p_bo_qua + d.thu_tu, (d.dong ->> 'don_id')::uuid, (d.dong ->> 'thu_hang')::int,
         (d.dong ->> 'thu_hang_mo_hinh')::int, (d.dong ->> 'diem_tong')::numeric, (d.dong ->> 'diem_mo_hinh')::numeric
    FROM jsonb_array_elements(p_dong) WITH ORDINALITY AS d(dong, thu_tu);
  RETURN v_id;
END $$;

COMMENT ON FUNCTION audit.ghi_lan_xem_xep_hang(uuid, text, text, integer, text, jsonb) IS
  'Ghi bản chụp một lần xem bảng xếp hạng; người xem lấy từ phiên. Xem audit.lan_xem_xep_hang';

-- ===================================================================
-- 11. Nhập CV hàng loạt (kế hoạch cải tiến đợt 2, giai đoạn 1b)
-- ===================================================================
-- Chuyên viên tải lên một lô CV (INSERT thẳng vào tuyen_dung.lo_nhap_cv / dong_lo_nhap, RLS kiểm phạm vi);
-- worker AI chỉ đọc họ tên / email / SĐT trên tệp, không tạo tài khoản; chuyên viên xác nhận từng dòng qua
-- hàm dưới thì dòng mới thành tài khoản ứng viên + hồ sơ CV + đơn — đơn đó đi qua đúng luồng chấm như đơn tự
-- nộp. SECURITY DEFINER vì chuyên viên không có (và không nên có) quyền ghi bảng tài khoản hay hồ sơ của
-- người khác: hàm chỉ làm đúng một việc hẹp, kiểm phạm vi phòng ban của tin.
--
-- Gộp hồ sơ trùng, theo thứ tự:
--   1. cùng mã băm tệp với một CV đã có (của bất kỳ ai) → ứng viên đó, dùng lại CV đó;
--   2. cùng email với một tài khoản CŨNG do chuyên viên nhập, hoặc tài khoản ứng viên tự đăng ký ĐÃ XÁC MINH email
--      (0011) → ứng viên đó;
--   3. cùng số điện thoại với một tài khoản do chuyên viên nhập → ứng viên đó;
--   4. không trùng → tài khoản mới: cho_kich_hoat, chưa có mật khẩu, nguon_tai_khoan = chuyen_vien_nhap.
-- Email trùng tài khoản ứng viên tự đăng ký CHƯA xác minh email thì KHÔNG gộp mà bỏ qua kèm lý do: ai đăng ký
-- trước bằng email của người khác sẽ nhận được CV của người đó. Trùng mã băm thì an toàn: chủ tài khoản đã có
-- đúng tệp đó. Email trùng tài khoản nội bộ cũng bỏ qua. Hồ sơ mới thì xếp thư kích hoạt (0011).
-- Ứng viên đã có đơn chưa khép ở tin này → da_co_don, không tạo gì thêm.
CREATE OR REPLACE FUNCTION core.so_dien_thoai_chuan(p_sdt text)
RETURNS text
LANGUAGE sql IMMUTABLE
SET search_path = pg_catalog
AS $$
  -- Chỉ giữ chữ số; "+84 912…" và "0912…" là một số.
  SELECT CASE WHEN s ~ '^84[0-9]{9}$' THEN '0' || substr(s, 3) ELSE s END
    FROM (SELECT regexp_replace(p_sdt, '[^0-9]', '', 'g') AS s) x
$$;

CREATE OR REPLACE FUNCTION ho_so.nhap_cv_ho(p_dong_id uuid, p_ho_ten text DEFAULT NULL,
                                            p_email text DEFAULT NULL, p_so_dien_thoai text DEFAULT NULL)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ho_so, core, tuyen_dung, pg_catalog
AS $$
DECLARE
  v_nguoi uuid := core.nguoi_dung_hien_tai();
  d record;
  v_ho_ten text;
  v_email core.d_email;
  v_sdt core.d_dien_thoai;
  v_nd uuid;
  v_uv uuid;
  v_cv uuid;
  v_don uuid;
  v_nguon_tk core.e_nguon_tai_khoan;
  v_xac_minh timestamptz;
  v_moi boolean := false;
  v_ly_do text;
  v_ghi_chu text;
BEGIN
  -- current_user ở đây là chủ hàm; role người gọi đã SET ROLE nằm trong tham số 'role'.
  IF v_nguoi IS NULL OR current_setting('role') <> 'dis_tuyen_dung' THEN
    RAISE EXCEPTION 'Chỉ chuyên viên tuyển dụng nhập CV hộ được' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT dl.*, lo.vi_tri_id, lo.nguon_ung_tuyen, vt.phong_ban_id, vt.trang_thai AS trang_thai_tin, vt.tieu_de,
         vt.ma_vi_tri
    INTO d
    FROM tuyen_dung.dong_lo_nhap dl
    JOIN tuyen_dung.lo_nhap_cv lo         ON lo.lo_id = dl.lo_id
    JOIN tuyen_dung.vi_tri_tuyen_dung vt  ON vt.vi_tri_id = lo.vi_tri_id
   WHERE dl.dong_id = p_dong_id
     FOR UPDATE OF dl;
  IF NOT FOUND OR NOT core.trong_pham_vi(d.phong_ban_id) THEN
    RAISE EXCEPTION 'Dòng nhập không tồn tại hoặc ngoài phạm vi của bạn' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF d.trang_thai NOT IN ('da_doc', 'loi_doc') THEN
    RAISE EXCEPTION 'Dòng nhập đang ở trạng thái %, không xác nhận được', d.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  IF d.trang_thai_tin NOT IN ('dang_dang', 'tam_dung') THEN
    RAISE EXCEPTION 'Tin không còn nhận hồ sơ (%)', d.trang_thai_tin USING ERRCODE = 'check_violation';
  END IF;

  -- Chuyên viên sửa / bổ sung thì dùng giá trị của chuyên viên, không thì dùng giá trị worker đọc được.
  -- Gán vào biến kiểu domain: email / SĐT sai định dạng ném check_violation ngay tại đây.
  v_ho_ten := coalesce(nullif(btrim(p_ho_ten), ''), d.ho_ten_doc_duoc);
  v_email  := coalesce(nullif(btrim(p_email), ''), d.email_doc_duoc::text);
  v_sdt    := coalesce(nullif(btrim(p_so_dien_thoai), ''), d.sdt_doc_duoc::text);
  IF v_ho_ten IS NULL OR v_email IS NULL THEN
    RAISE EXCEPTION 'Cần họ tên và email của ứng viên' USING ERRCODE = 'not_null_violation';
  END IF;

  -- 1. Cùng tệp với một CV đã có.
  SELECT cv.ung_vien_id, cv.cv_id INTO v_uv, v_cv
    FROM ho_so.ho_so_cv cv
   WHERE cv.ma_bam_tep = d.ma_bam_tep AND cv.ngay_xoa IS NULL
   ORDER BY cv.ngay_tai_len
   LIMIT 1;
  IF v_uv IS NOT NULL THEN
    v_ghi_chu := 'Trùng tệp với một CV đã có trong hệ thống';
  END IF;

  -- 2. Cùng email.
  IF v_uv IS NULL THEN
    SELECT nd.nguoi_dung_id, nd.nguon_tai_khoan, nd.ngay_xac_minh_email, uv.ung_vien_id
      INTO v_nd, v_nguon_tk, v_xac_minh, v_uv
      FROM core.nguoi_dung nd
      LEFT JOIN core.ung_vien uv ON uv.nguoi_dung_id = nd.nguoi_dung_id
     WHERE nd.email OPERATOR(ext.=) v_email AND nd.ngay_xoa IS NULL;   -- citext: không phân biệt hoa thường
    IF v_nd IS NOT NULL AND v_uv IS NULL THEN
      v_ly_do := 'Email trùng một tài khoản nội bộ';
    ELSIF v_nd IS NOT NULL AND v_nguon_tk <> 'chuyen_vien_nhap' AND v_xac_minh IS NULL THEN
      v_ly_do := 'Email trùng một tài khoản ứng viên chưa xác minh email — chưa gộp tự động; mời ứng viên xác '
              || 'minh email (thư đã gửi lúc đăng ký) hoặc nộp qua link của tin';
    ELSIF v_uv IS NOT NULL THEN
      v_ghi_chu := CASE WHEN v_nguon_tk = 'chuyen_vien_nhap' THEN 'Gộp với hồ sơ đã nhập trước đó (cùng email)'
                        ELSE 'Gộp với tài khoản ứng viên đã xác minh email' END;
    END IF;
    IF v_ly_do IS NOT NULL THEN
      UPDATE tuyen_dung.dong_lo_nhap
         SET trang_thai = 'bo_qua', loi = v_ly_do, nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
       WHERE dong_id = p_dong_id;
      RETURN jsonb_build_object('trang_thai', 'bo_qua', 'ghi_chu', v_ly_do);
    END IF;
  END IF;

  -- 3. Cùng số điện thoại — chỉ trong các hồ sơ nhập hộ, cùng lý do như email.
  IF v_uv IS NULL AND v_sdt IS NOT NULL THEN
    SELECT uv.ung_vien_id INTO v_uv
      FROM core.nguoi_dung nd
      JOIN core.ung_vien uv ON uv.nguoi_dung_id = nd.nguoi_dung_id
     WHERE nd.nguon_tai_khoan = 'chuyen_vien_nhap' AND nd.ngay_xoa IS NULL
       AND core.so_dien_thoai_chuan(nd.so_dien_thoai) = core.so_dien_thoai_chuan(v_sdt)
     ORDER BY nd.ngay_tao
     LIMIT 1;
    IF v_uv IS NOT NULL THEN
      v_ghi_chu := 'Gộp với hồ sơ đã nhập trước đó (cùng số điện thoại)';
    END IF;
  END IF;

  -- Đã có đơn chưa khép ở tin này (như chỉ mục don_dang_xu_ly_uq, DON_DA_KHEP trong db/models/kieu.py).
  IF v_uv IS NOT NULL THEN
    SELECT dn.don_id INTO v_don
      FROM tuyen_dung.don_ung_tuyen dn
     WHERE dn.vi_tri_id = d.vi_tri_id AND dn.ung_vien_id = v_uv
       AND dn.trang_thai NOT IN ('khong_trung_tuyen', 'ung_vien_tu_choi', 'rut_ho_so', 'khong_phan_hoi');
    IF v_don IS NOT NULL THEN
      UPDATE tuyen_dung.dong_lo_nhap
         SET trang_thai = 'da_co_don', ung_vien_id = v_uv, don_id = v_don, loi = NULL,
             nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
       WHERE dong_id = p_dong_id;
      RETURN jsonb_build_object('trang_thai', 'da_co_don', 'ung_vien_id', v_uv, 'don_id', v_don,
                                'ghi_chu', 'Ứng viên đã có đơn đang xử lý ở tin này');
    END IF;
  END IF;

  -- 4. Hồ sơ mới: chưa có mật khẩu, chưa đăng nhập được, chưa đồng ý xử lý dữ liệu trên hệ thống — căn cứ
  -- thu thập là lô nhập (ứng viên đã tự gửi CV cho công ty qua kênh của lô). Kích hoạt qua email: giai đoạn 2.
  IF v_uv IS NULL THEN
    INSERT INTO core.nguoi_dung (ho_ten, email, so_dien_thoai, mat_khau_hash, trang_thai, nguon_tai_khoan,
                                 nguoi_tao_id)
    VALUES (btrim(v_ho_ten), v_email, v_sdt, NULL, 'cho_kich_hoat', 'chuyen_vien_nhap', v_nguoi)
    RETURNING nguoi_dung_id INTO v_nd;
    INSERT INTO core.ung_vien (nguoi_dung_id) VALUES (v_nd) RETURNING ung_vien_id INTO v_uv;
    INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, nguoi_gan_id, ghi_chu)
    SELECT v_nd, vt.vai_tro_id, v_nguoi, 'Chuyên viên nhập CV hộ'
      FROM core.vai_tro vt WHERE vt.ma_vai_tro = 'ung_vien';
    v_ghi_chu := 'Hồ sơ mới';
    v_moi := true;
  END IF;

  IF v_cv IS NULL THEN
    INSERT INTO ho_so.ho_so_cv (ung_vien_id, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep,
                                phien_ban)
    VALUES (v_uv, d.ten_tep, d.khoa_luu_tru, d.dinh_dang, d.kich_thuoc_byte, d.ma_bam_tep,
            coalesce((SELECT max(c.phien_ban) FROM ho_so.ho_so_cv c
                       WHERE c.ung_vien_id = v_uv AND c.ngay_xoa IS NULL), 0) + 1)
    RETURNING cv_id INTO v_cv;
  END IF;

  INSERT INTO tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id, cv_id, nguon_ung_tuyen, nguoi_nhap_id)
  VALUES (d.vi_tri_id, v_uv, v_cv, d.nguon_ung_tuyen, v_nguoi)
  RETURNING don_id INTO v_don;
  UPDATE tuyen_dung.dong_lo_nhap
     SET trang_thai = 'da_nhap', ung_vien_id = v_uv, cv_id = v_cv, don_id = v_don, loi = NULL,
         nguoi_xac_nhan_id = v_nguoi, ngay_xac_nhan = now()
   WHERE dong_id = p_dong_id;
  -- Thư báo cho người được nhập hộ: công ty đã nhận CV qua kênh nào, dữ liệu dùng vào việc gì, đường dẫn kích
  -- hoạt tài khoản để theo dõi đơn (Nghị định 13/2023: người được thu thập dữ liệu phải được biết).
  IF v_moi THEN
    PERFORM core.xep_thu(v_nd, 'kich_hoat_nhap_ho',
                         jsonb_build_object('tieu_de', d.tieu_de, 'ma_vi_tri', d.ma_vi_tri, 'kenh', d.nguon_ung_tuyen));
  END IF;
  RETURN jsonb_build_object('trang_thai', 'da_nhap', 'ung_vien_id', v_uv, 'cv_id', v_cv, 'don_id', v_don,
                            'ghi_chu', v_ghi_chu, 'tai_khoan_moi', v_moi);
END $$;

COMMENT ON FUNCTION ho_so.nhap_cv_ho(uuid, text, text, text) IS
  'Chuyên viên xác nhận một dòng của lô nhập CV: gộp hồ sơ trùng, tạo tài khoản chờ kích hoạt + CV + đơn';

-- ===================================================================
-- 12. Thư theo sự kiện nghiệp vụ (kế hoạch cải tiến đợt 2, giai đoạn 2; migration 0011)
-- ===================================================================
-- Thư xếp vào core.thu_cho_gui trong cùng giao dịch với sự kiện (core.xep_thu, 04_ham_view_core.sql). Không có thư
-- kết quả nào tự gửi: "chưa phù hợp" / "trúng tuyển" chỉ xếp khi người bấm chọn gửi (tuyen_dung.xep_thu_ket_qua).

-- Ứng viên tự nộp đơn (kể cả xác nhận ứng tuyển nhanh) → thư "đã nhận hồ sơ". Đơn chuyên viên nhập hộ thì không:
-- người đó nhận thư kích hoạt từ ho_so.nhap_cv_ho.
CREATE OR REPLACE FUNCTION tuyen_dung.thu_da_nhan_ho_so()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
BEGIN
  IF NEW.nguoi_nhap_id IS NULL THEN
    PERFORM core.xep_thu(uv.nguoi_dung_id, 'da_nhan_ho_so',
                         jsonb_build_object('don_id', NEW.don_id, 'tieu_de', vt.tieu_de, 'ma_vi_tri', vt.ma_vi_tri))
       FROM core.ung_vien uv, tuyen_dung.vi_tri_tuyen_dung vt
      WHERE uv.ung_vien_id = NEW.ung_vien_id AND vt.vi_tri_id = NEW.vi_tri_id;
  END IF;
  RETURN NULL;
END $$;

CREATE TRIGGER trg_thu_da_nhan_ho_so
  AFTER INSERT ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.thu_da_nhan_ho_so();

-- Xếp thư báo kết quả cho một đơn đã khép (dis_tuyen_dung, dis_truong_bo_phan): người bấm chọn gửi, đơn trong phạm
-- vi, mỗi loại thư một lần cho mỗi đơn. Trả false nếu đã xếp trước đó.
CREATE OR REPLACE FUNCTION tuyen_dung.xep_thu_ket_qua(p_don_id uuid)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
DECLARE
  d record;
  v_loai core.e_loai_thu;
BEGIN
  IF core.nguoi_dung_hien_tai() IS NULL OR current_setting('role') NOT IN ('dis_tuyen_dung', 'dis_truong_bo_phan')
     OR NOT core.don_trong_pham_vi(p_don_id) THEN
    RAISE EXCEPTION 'Đơn không tồn tại hoặc ngoài phạm vi của bạn' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT dn.trang_thai, uv.nguoi_dung_id, vt.tieu_de, vt.ma_vi_tri INTO d
    FROM tuyen_dung.don_ung_tuyen dn
    JOIN core.ung_vien uv ON uv.ung_vien_id = dn.ung_vien_id
    JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = dn.vi_tri_id
   WHERE dn.don_id = p_don_id;
  v_loai := CASE d.trang_thai WHEN 'khong_trung_tuyen' THEN 'ket_qua_chua_phu_hop'::core.e_loai_thu
                              WHEN 'trung_tuyen' THEN 'ket_qua_trung_tuyen'::core.e_loai_thu END;
  IF v_loai IS NULL THEN
    RAISE EXCEPTION 'Chỉ gửi thư kết quả cho đơn đã ở "không trúng tuyển" hoặc "trúng tuyển"'
      USING ERRCODE = 'check_violation';
  END IF;
  IF EXISTS (SELECT 1 FROM core.thu_cho_gui t
              WHERE t.loai_thu = v_loai AND t.du_lieu ->> 'don_id' = p_don_id::text) THEN
    RETURN false;
  END IF;
  -- Thông báo trong ứng dụng đi cùng thư (0012) — cũng chỉ khi người bấm chọn gửi.
  INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
  VALUES (d.nguoi_dung_id, 'ket_qua', 'Kết quả hồ sơ — ' || d.tieu_de,
          CASE v_loai WHEN 'ket_qua_trung_tuyen' THEN 'Chúc mừng bạn đã trúng tuyển. Người phụ trách sẽ liên hệ về các bước tiếp theo.'
                      ELSE 'Hồ sơ chưa phù hợp với vị trí ở thời điểm này. Cảm ơn bạn đã quan tâm.' END,
          '/ho-so-cua-toi');
  RETURN core.xep_thu(d.nguoi_dung_id, v_loai, jsonb_build_object('don_id', p_don_id, 'tieu_de', d.tieu_de,
                                                                  'ma_vi_tri', d.ma_vi_tri)) IS NOT NULL;
END $$;

-- Ứng tuyển nhanh từ trang tin công khai (dis_app, chưa đăng nhập): họ tên, email, CV, đồng ý xử lý dữ liệu.
-- Email đã có tài khoản thì không tạo gì, chỉ gửi thư nhắc đăng nhập tới email đó — kết quả trả về cho người gửi
-- biểu mẫu như nhau ở cả hai nhánh (ứng dụng luôn báo "kiểm tra hộp thư"), nên không dò được email nào đã đăng ký.
-- Email mới: tài khoản chờ kích hoạt + CV; ĐƠN chỉ tạo khi người nhận bấm đường dẫn (core.dat_mat_khau_bang_ma).
-- Kênh và định dạng nhận dạng text, ép kiểu bên trong: dis_app không có USAGE trên schema tuyen_dung / ho_so nên
-- không tự viết được kiểu ENUM của hai schema đó (phép thử 13 giữ dis_app trắng quyền).
CREATE OR REPLACE FUNCTION core.ung_tuyen_nhanh(p_ma_vi_tri text, p_ho_ten text, p_email text, p_so_dien_thoai text,
                                                p_nguon text, p_ten_tep text, p_khoa_luu_tru text, p_dinh_dang text,
                                                p_kich_thuoc integer, p_ma_bam bytea, p_dong_y_xu_ly_dlcn boolean)
RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, ho_so, tuyen_dung, pg_catalog
AS $$
DECLARE
  vt record;
  v_email core.d_email := p_email;
  v_sdt core.d_dien_thoai := nullif(btrim(p_so_dien_thoai), '');
  v_nd uuid;
  v_uv uuid;
  v_cv uuid;
BEGIN
  IF p_dong_y_xu_ly_dlcn IS NOT TRUE THEN
    RAISE EXCEPTION 'Phải đồng ý cho xử lý dữ liệu cá nhân mới nộp được' USING ERRCODE = 'check_violation';
  END IF;
  SELECT x.vi_tri_id, x.tieu_de, x.ma_vi_tri INTO vt
    FROM tuyen_dung.vi_tri_tuyen_dung x
   WHERE x.ma_vi_tri = p_ma_vi_tri AND x.trang_thai = 'dang_dang'
     AND (x.han_nop_ho_so IS NULL OR x.han_nop_ho_so >= CURRENT_DATE);
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Tin này hiện không nhận hồ sơ';
  END IF;
  SELECT nd.nguoi_dung_id INTO v_nd
    FROM core.nguoi_dung nd WHERE nd.email OPERATOR(ext.=) v_email AND nd.ngay_xoa IS NULL;
  IF v_nd IS NOT NULL THEN
    IF NOT EXISTS (SELECT 1 FROM core.thu_cho_gui t
                    WHERE t.nguoi_dung_id = v_nd AND t.loai_thu = 'email_da_co_tai_khoan'
                      AND t.ngay_tao > now() - interval '10 minutes') THEN
      PERFORM core.xep_thu(v_nd, 'email_da_co_tai_khoan',
                           jsonb_build_object('tieu_de', vt.tieu_de, 'ma_vi_tri', vt.ma_vi_tri));
    END IF;
    RETURN 'da_co_tai_khoan';
  END IF;
  INSERT INTO core.nguoi_dung (ho_ten, email, so_dien_thoai, mat_khau_hash, trang_thai, nguon_tai_khoan,
                               dong_y_xu_ly_dlcn, ngay_dong_y_dlcn)
  VALUES (btrim(p_ho_ten), v_email, v_sdt, NULL, 'cho_kich_hoat', 'tu_dang_ky', true, now())
  RETURNING nguoi_dung_id INTO v_nd;
  INSERT INTO core.ung_vien (nguoi_dung_id) VALUES (v_nd) RETURNING ung_vien_id INTO v_uv;
  INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, ghi_chu)
  SELECT v_nd, x.vai_tro_id, 'Ứng tuyển nhanh' FROM core.vai_tro x WHERE x.ma_vai_tro = 'ung_vien';
  INSERT INTO ho_so.ho_so_cv (ung_vien_id, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep, phien_ban)
  VALUES (v_uv, p_ten_tep, p_khoa_luu_tru, p_dinh_dang::ho_so.e_dinh_dang_cv, p_kich_thuoc, p_ma_bam, 1)
  RETURNING cv_id INTO v_cv;
  PERFORM core.xep_thu(v_nd, 'ung_tuyen_nhanh',
                       jsonb_build_object('vi_tri_id', vt.vi_tri_id, 'cv_id', v_cv,
                                          'nguon', p_nguon::tuyen_dung.e_nguon_ung_tuyen,
                                          'tieu_de', vt.tieu_de, 'ma_vi_tri', vt.ma_vi_tri));
  RETURN 'da_tao';
END $$;

COMMENT ON FUNCTION core.ung_tuyen_nhanh(text, text, text, text, text, text, text, text, integer, bytea, boolean) IS
  'Ứng tuyển nhanh không cần tài khoản: tài khoản chờ kích hoạt + CV; đơn tạo khi bấm đường dẫn trong thư';


-- ===================================================================
-- 13. Lịch phỏng vấn: thư mời, thông báo trong ứng dụng (kế hoạch cải tiến đợt 2, giai đoạn 3; migration 0012)
-- ===================================================================
-- Thư mời / huỷ (kèm tệp .ics, dựng ở tiến trình gui_thu) và thông báo (core.thong_bao) sinh từ trigger trên đúng mũi
-- tên của Hình 11, cùng giao dịch với việc đổi trạng thái: "gửi thư mời" là mũi tên da_len_lich → cho_xac_nhan do
-- chuyên viên bấm, không có thư nào đi khi không ai bấm.

-- Giờ phỏng vấn viết cho người đọc: "09:30, thứ Ba 20/10/2026" theo giờ Việt Nam (hệ thống phục vụ một công ty ở
-- Việt Nam; múi giờ cố định, không đổi giờ mùa hè). Tệp .ics vẫn ghi giờ UTC.
CREATE OR REPLACE FUNCTION tuyen_dung.gio_viet(p timestamptz)
RETURNS text
LANGUAGE sql
STABLE
SET search_path = pg_catalog
AS $$
  SELECT to_char(p AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI') || ', '
         || (ARRAY['thứ Hai', 'thứ Ba', 'thứ Tư', 'thứ Năm', 'thứ Sáu', 'thứ Bảy', 'Chủ nhật'])
              [extract(isodow FROM p AT TIME ZONE 'Asia/Ho_Chi_Minh')::int]
         || ' ' || to_char(p AT TIME ZONE 'Asia/Ho_Chi_Minh', 'DD/MM/YYYY')
$$;

-- Tham số chung của thư mời / thư huỷ: đủ để dựng tệp .ics (UID theo lich_id, SEQUENCE = lan_moi).
CREATE OR REPLACE FUNCTION tuyen_dung.du_lieu_thu_lich(l tuyen_dung.lich_phong_van)
RETURNS jsonb
LANGUAGE sql
STABLE
SET search_path = tuyen_dung, core, pg_catalog
AS $$
  SELECT jsonb_build_object(
           'lich_id', l.lich_id, 'don_id', l.don_id, 'tieu_de', vt.tieu_de, 'ma_vi_tri', vt.ma_vi_tri,
           'vong', l.vong_phong_van, 'lan_moi', l.lan_moi,
           'bat_dau', to_char(l.thoi_gian_bat_dau AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
           'bat_dau_hien_thi', tuyen_dung.gio_viet(l.thoi_gian_bat_dau),
           'thoi_luong_phut', l.thoi_luong_phut, 'hinh_thuc', l.hinh_thuc,
           'dia_diem', l.dia_diem_hoac_link, 'loi_nhan', l.ghi_chu, 'ung_vien', nd.ho_ten)
    FROM tuyen_dung.don_ung_tuyen d
    JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
    JOIN core.ung_vien uv ON uv.ung_vien_id = d.ung_vien_id
    JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = uv.nguoi_dung_id
   WHERE d.don_id = l.don_id
$$;

CREATE OR REPLACE FUNCTION tuyen_dung.bao_tin_lich()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
DECLARE
  v jsonb := tuyen_dung.du_lieu_thu_lich(NEW);
  v_uv uuid;
  v_gio text := v ->> 'bat_dau_hien_thi';
  v_tin text := v ->> 'tieu_de';
  v_ten text := v ->> 'ung_vien';
  -- Trong hàm SECURITY DEFINER current_user là chủ hàm; vai trò thật của người bấm nằm ở biến role.
  v_role text := current_setting('role');
  r record;
BEGIN
  SELECT uv.nguoi_dung_id INTO v_uv
    FROM tuyen_dung.don_ung_tuyen d JOIN core.ung_vien uv ON uv.ung_vien_id = d.ung_vien_id
   WHERE d.don_id = NEW.don_id;
  IF NEW.trang_thai = 'cho_xac_nhan' THEN
    PERFORM core.xep_thu(v_uv, 'moi_phong_van', v);
    INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
    VALUES (v_uv, 'moi_phong_van',
            CASE WHEN NEW.lan_moi > 1 THEN 'Lịch phỏng vấn mới — ' ELSE 'Lời mời phỏng vấn — ' END || v_tin,
            'Vòng ' || NEW.vong_phong_van || ', ' || v_gio || '. Xác nhận tham dự hoặc xin đổi lịch ở trang Hồ sơ của tôi.',
            '/ho-so-cua-toi');
    FOR r IN SELECT npv.nguoi_dung_id, npv.vai_tro_phong_van FROM tuyen_dung.nguoi_phong_van npv
              WHERE npv.lich_id = NEW.lich_id LOOP
      PERFORM core.xep_thu(r.nguoi_dung_id, 'phan_cong_phong_van',
                           v || jsonb_build_object('vai_tro_phong_van', r.vai_tro_phong_van));
      INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
      VALUES (r.nguoi_dung_id, 'nhac_viec', 'Phỏng vấn ' || v_ten || ' — ' || v_tin,
              'Vòng ' || NEW.vong_phong_van || ', ' || v_gio || '. Sau buổi phỏng vấn, viết phiếu đánh giá.',
              '/lich-phong-van');
    END LOOP;
  ELSIF NEW.trang_thai IN ('da_xac_nhan', 'doi_lich') AND v_role = 'dis_ung_vien' THEN
    INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
    VALUES (NEW.nguoi_tao_id, 'nhac_viec',
            CASE NEW.trang_thai WHEN 'da_xac_nhan' THEN 'Ứng viên xác nhận phỏng vấn: '
                                ELSE 'Ứng viên xin đổi lịch phỏng vấn: ' END || v_ten,
            v_tin || ', vòng ' || NEW.vong_phong_van || ', ' || v_gio || '.'
              || coalesce(' Lời nhắn: ' || NEW.phan_hoi_ung_vien, ''),
            '/don/' || NEW.don_id);
  ELSIF NEW.trang_thai = 'da_huy' AND NEW.lan_moi > 0 THEN
    -- Chỉ báo huỷ cho người đã nhận thư mời; lịch huỷ khi còn là bản nháp (lan_moi = 0) thì không ai biết tới nó.
    PERFORM core.xep_thu(v_uv, 'huy_phong_van', v);
    INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
    VALUES (v_uv, 'moi_phong_van', 'Huỷ lịch phỏng vấn — ' || v_tin,
            'Buổi phỏng vấn vòng ' || NEW.vong_phong_van || ' lúc ' || v_gio || ' đã huỷ.', '/ho-so-cua-toi');
    FOR r IN SELECT npv.nguoi_dung_id FROM tuyen_dung.nguoi_phong_van npv WHERE npv.lich_id = NEW.lich_id LOOP
      PERFORM core.xep_thu(r.nguoi_dung_id, 'huy_phong_van', v || jsonb_build_object('noi_bo', true));
      INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
      VALUES (r.nguoi_dung_id, 'nhac_viec', 'Huỷ phỏng vấn ' || v_ten || ' — ' || v_tin,
              'Buổi phỏng vấn lúc ' || v_gio || ' đã huỷ.', '/lich-phong-van');
    END LOOP;
  END IF;
  RETURN NULL;
END $$;

CREATE TRIGGER trg_bao_tin_lich
  AFTER UPDATE OF trang_thai ON tuyen_dung.lich_phong_van
  FOR EACH ROW WHEN (OLD.trang_thai IS DISTINCT FROM NEW.trang_thai)
  EXECUTE FUNCTION tuyen_dung.bao_tin_lich();

-- Bỏ một người khỏi buổi đã gửi thư mời (lúc xếp lại lịch) → người đó nhận thư huỷ để sự kiện cũ rời khỏi lịch của họ.
CREATE OR REPLACE FUNCTION tuyen_dung.bao_bo_phan_cong()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
DECLARE
  l tuyen_dung.lich_phong_van;
BEGIN
  SELECT * INTO l FROM tuyen_dung.lich_phong_van x WHERE x.lich_id = OLD.lich_id;
  IF FOUND AND l.lan_moi > 0 AND l.trang_thai NOT IN ('da_huy', 'hoan_thanh', 'ung_vien_vang') THEN
    PERFORM core.xep_thu(OLD.nguoi_dung_id, 'huy_phong_van',
                         tuyen_dung.du_lieu_thu_lich(l) || jsonb_build_object('noi_bo', true));
  END IF;
  RETURN NULL;
END $$;

CREATE TRIGGER trg_bao_bo_phan_cong
  AFTER DELETE ON tuyen_dung.nguoi_phong_van
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.bao_bo_phan_cong();

-- Đơn phỏng vấn xong → nhắc trưởng bộ phận (vai trò còn hiệu lực, phạm vi gồm phòng ban của tin) ra quyết định.
CREATE OR REPLACE FUNCTION tuyen_dung.nhac_quyet_dinh()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
BEGIN
  INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
  SELECT DISTINCT ndvt.nguoi_dung_id, 'nhac_viec'::core.e_loai_thong_bao,
         'Chờ quyết định tuyển dụng: ' || nd.ho_ten,
         vt.tieu_de || ' — ứng viên đã phỏng vấn xong, phiếu đánh giá có trong hồ sơ.', '/don/' || NEW.don_id
    FROM tuyen_dung.vi_tri_tuyen_dung vt
    JOIN core.nguoi_dung_vai_tro ndvt ON ndvt.pham_vi_phong_ban_id IS NULL OR ndvt.pham_vi_phong_ban_id = vt.phong_ban_id
    JOIN core.vai_tro x ON x.vai_tro_id = ndvt.vai_tro_id AND x.ma_vai_tro = 'truong_bo_phan'
    JOIN core.nguoi_dung nv ON nv.nguoi_dung_id = ndvt.nguoi_dung_id AND nv.trang_thai = 'dang_hoat_dong'
    JOIN core.ung_vien uv ON uv.ung_vien_id = NEW.ung_vien_id
    JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = uv.nguoi_dung_id
   WHERE vt.vi_tri_id = NEW.vi_tri_id
     AND ndvt.hieu_luc_tu <= now() AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now());
  RETURN NULL;
END $$;

CREATE TRIGGER trg_nhac_quyet_dinh
  AFTER UPDATE OF trang_thai ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW WHEN (NEW.trang_thai = 'da_phong_van' AND OLD.trang_thai IS DISTINCT FROM NEW.trang_thai)
  EXECUTE FUNCTION tuyen_dung.nhac_quyet_dinh();

-- Mốc của phễu: lần đầu đơn vào vòng phỏng vấn. Trạng thái hiện tại không đủ — đơn phỏng vấn xong rồi không trúng
-- tuyển nằm ở khong_trung_tuyen giống hệt đơn bị loại ngay từ vòng hồ sơ.
CREATE OR REPLACE FUNCTION tuyen_dung.dat_moc_don()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $$
BEGIN
  IF NEW.trang_thai = 'vao_vong_phong_van' AND NEW.ngay_vao_phong_van IS NULL THEN
    NEW.ngay_vao_phong_van := now();
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER trg_moc_don
  BEFORE UPDATE OF trang_thai ON tuyen_dung.don_ung_tuyen
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.dat_moc_don();

-- Người chọn được làm người phỏng vấn của một tin: nhân viên đang hoạt động có vai trò chuyên viên tuyển dụng hoặc
-- trưởng bộ phận còn hiệu lực, phạm vi gồm phòng ban của tin — đúng những người RLS cho xem được lịch và viết phiếu.
-- SECURITY DEFINER vì chuyên viên không đọc được bảng gán vai trò; người gọi phải thấy được tin.
CREATE OR REPLACE FUNCTION tuyen_dung.nguoi_phong_van_duoc_chon(p_vi_tri_id uuid)
RETURNS TABLE (nguoi_dung_id uuid, ho_ten text, email text, ma_vai_tro text)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
  SELECT DISTINCT ON (nd.nguoi_dung_id) nd.nguoi_dung_id, nd.ho_ten, nd.email::text, x.ma_vai_tro
    FROM tuyen_dung.vi_tri_tuyen_dung vt
    JOIN core.nguoi_dung_vai_tro ndvt ON ndvt.pham_vi_phong_ban_id IS NULL OR ndvt.pham_vi_phong_ban_id = vt.phong_ban_id
    JOIN core.vai_tro x ON x.vai_tro_id = ndvt.vai_tro_id AND x.ma_vai_tro IN ('tuyen_dung', 'truong_bo_phan')
    JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = ndvt.nguoi_dung_id
   CROSS JOIN (SELECT core.pham_vi_mang() AS pv) s       -- như core.trong_pham_vi (13_rls.sql, tạo sau tệp này)
   WHERE vt.vi_tri_id = p_vi_tri_id
     AND (s.pv IS NULL OR vt.phong_ban_id = ANY (s.pv))
     AND nd.trang_thai = 'dang_hoat_dong' AND nd.ngay_xoa IS NULL
     AND ndvt.hieu_luc_tu <= now() AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now())
   ORDER BY nd.nguoi_dung_id, x.ma_vai_tro DESC
$$;

-- Họ tên của nhân viên (người phỏng vấn, người ra quyết định) theo danh sách id. Trưởng bộ phận không đọc được dòng
-- người dùng của chuyên viên phòng nhân sự (RLS theo phạm vi) nhưng cần thấy ai đã phỏng vấn, ai viết phiếu. Chỉ trả
-- họ tên, chỉ của nhân viên — id của ứng viên không trả gì.
CREATE OR REPLACE FUNCTION core.ten_nhan_vien(p_ids uuid[])
RETURNS TABLE (nguoi_dung_id uuid, ho_ten text)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
  SELECT nd.nguoi_dung_id, nd.ho_ten
    FROM core.nguoi_dung nd
   WHERE nd.nguoi_dung_id = ANY (p_ids)
     AND NOT EXISTS (SELECT 1 FROM core.ung_vien uv WHERE uv.nguoi_dung_id = nd.nguoi_dung_id)
$$;

-- ===================================================================
-- 14. Sửa thông tin trích xuất (kế hoạch cải tiến đợt 2, giai đoạn 5; migration 0014)
-- ===================================================================
-- Ứng viên sửa / chuyên viên bổ sung những gì AI đọc sai hoặc thiếu (UC-04, UC-26). KHÔNG ghi đè bản của AI: tạo một
-- bản trích MỚI (nguon_trich_xuat, sua_tu_id) và để trigger mục 4 đặt nó thành bản mới nhất; bản AI giữ nguyên — mỗi
-- lần sửa là một cặp "AI đọc / người sửa", nhãn người cho bộ trích và cho vòng huấn luyện sau.
-- Chỉ sửa được bốn thứ bước chấm dùng (số năm kinh nghiệm, bậc học, kỹ năng trong danh mục, ngoại ngữ); họ tên / email
-- / SĐT chép nguyên từ bản trước. SECURITY DEFINER vì hai việc không thuộc quyền người sửa: chép vector ngữ nghĩa của
-- bản cũ (bảng chỉ dịch vụ AI ghi), và đưa đơn đã chấm về hàng đợi chấm lại — chuyển trạng thái của HỆ THỐNG như
-- danh_dau_cham_lai (mục 5), không phải của người sửa.
-- Ứng viên sửa: giữ cờ "cần kiểm tra tay" của bản AI (thông tin tự khai, chuyên viên vẫn phải đối chiếu nếu AI đã không
-- chắc), và không sửa được khi CV đã dùng cho một đơn vào vòng phỏng vấn. Chuyên viên sửa: là người đã đối chiếu CV gốc
-- nên gỡ cờ.
-- p_noi_dung: {"so_nam_kinh_nghiem": số | null, "bac_hoc": ma_bac | null, "ky_nang": [ky_nang_id, …],
--              "ngoai_ngu": [{"ma_ngon_ngu": "en", "ten_chung_chi": "IELTS", "diem": 6.5}, …], "ghi_chu": text}
CREATE OR REPLACE FUNCTION ho_so.sua_trich_xuat(p_cv_id uuid, p_noi_dung jsonb)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ho_so, core, danh_muc, tuyen_dung, pg_catalog
AS $$
DECLARE
  v_nguoi uuid := core.nguoi_dung_hien_tai();
  v_role text := current_setting('role');
  v_nguon ho_so.e_nguon_trich_xuat;
  v_boc_tach text;
  v_cu ho_so.thong_tin_trich_xuat%ROWTYPE;
  v_moi uuid;
  v_pb uuid;
  v_so_nam numeric;
  v_bac text;
  v_ten_bac text;
  v_ky_nang uuid[];
  v_n int;
  v_tom_tat text;
  v_so_don int;
BEGIN
  -- current_user ở đây là chủ hàm; role người gọi đã SET ROLE nằm trong tham số 'role' (như nhap_cv_ho).
  IF v_nguoi IS NULL OR v_role NOT IN ('dis_ung_vien', 'dis_tuyen_dung') THEN
    RAISE EXCEPTION 'Chỉ ứng viên hoặc chuyên viên tuyển dụng sửa được thông tin trích xuất'
      USING ERRCODE = 'insufficient_privilege';
  END IF;
  v_nguon := (CASE v_role WHEN 'dis_ung_vien' THEN 'ung_vien_sua' ELSE 'chuyen_vien_bo_sung' END)::ho_so.e_nguon_trich_xuat;

  -- Khoá CV: hai người sửa cùng lúc thì người sau chờ, rồi sửa trên bản của người trước.
  SELECT cv.trang_thai_boc_tach::text INTO v_boc_tach
    FROM ho_so.ho_so_cv cv WHERE cv.cv_id = p_cv_id AND cv.ngay_xoa IS NULL
     FOR UPDATE;
  IF NOT FOUND OR NOT (CASE v_role WHEN 'dis_ung_vien' THEN core.cv_cua_toi(p_cv_id)
                                  ELSE core.co_the_xem_cv(p_cv_id) END) THEN
    RAISE EXCEPTION 'CV không tồn tại hoặc ngoài phạm vi của bạn' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF v_boc_tach NOT IN ('thanh_cong', 'that_bai') THEN
    RAISE EXCEPTION 'Hệ thống đang đọc CV này, chờ đọc xong rồi sửa' USING ERRCODE = 'check_violation';
  END IF;
  -- Đơn đã vào vòng phỏng vấn được xét trên thông tin lúc đó; ứng viên muốn đổi thì tải lên CV mới.
  IF v_role = 'dis_ung_vien' THEN
    IF EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen d
                WHERE d.cv_id = p_cv_id
                  AND d.trang_thai IN ('vao_vong_phong_van', 'da_phong_van', 'trung_tuyen')) THEN
      RAISE EXCEPTION 'CV này đang dùng cho một đơn đã vào vòng phỏng vấn; tải lên CV mới nếu cần sửa'
        USING ERRCODE = 'check_violation';
    END IF;
  END IF;

  SELECT * INTO v_cu FROM ho_so.thong_tin_trich_xuat WHERE cv_id = p_cv_id AND la_ban_moi_nhat;

  -- Số năm: số từ 0 đến 60, hoặc null = "không rõ" (khác 0 năm — mô hình phân biệt hai trường hợp này).
  IF jsonb_typeof(p_noi_dung -> 'so_nam_kinh_nghiem') = 'number' THEN
    v_so_nam := round((p_noi_dung ->> 'so_nam_kinh_nghiem')::numeric, 1);
    IF v_so_nam NOT BETWEEN 0 AND 60 THEN
      RAISE EXCEPTION 'Số năm kinh nghiệm phải từ 0 đến 60' USING ERRCODE = 'check_violation';
    END IF;
  ELSIF coalesce(jsonb_typeof(p_noi_dung -> 'so_nam_kinh_nghiem'), 'null') <> 'null' THEN
    RAISE EXCEPTION 'Số năm kinh nghiệm phải là số' USING ERRCODE = 'check_violation';
  END IF;
  v_bac := nullif(btrim(p_noi_dung ->> 'bac_hoc'), '');
  IF v_bac IS NOT NULL THEN
    SELECT b.ten_bac INTO v_ten_bac FROM danh_muc.bac_hoc_van b WHERE b.ma_bac = v_bac;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'Bậc học % không có trong danh mục', v_bac USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  -- Kỹ năng: trong danh mục đã duyệt và còn dùng, hoặc đã có ở bản trước (AI đề xuất kỹ năng mới chưa duyệt).
  SELECT coalesce(array_agg(DISTINCT x::uuid), '{}') INTO v_ky_nang
    FROM jsonb_array_elements_text(coalesce(p_noi_dung -> 'ky_nang', '[]'::jsonb)) x;
  SELECT count(*) INTO v_n
    FROM unnest(v_ky_nang) k
   WHERE NOT EXISTS (SELECT 1 FROM danh_muc.ky_nang kn
                      WHERE kn.ky_nang_id = k AND kn.da_duyet AND kn.dang_hoat_dong)
     AND NOT EXISTS (SELECT 1 FROM ho_so.cv_ky_nang c
                      WHERE c.trich_xuat_id = v_cu.trich_xuat_id AND c.ky_nang_id = k);
  IF v_n > 0 THEN
    RAISE EXCEPTION 'Có % kỹ năng không thuộc danh mục đã duyệt', v_n USING ERRCODE = 'check_violation';
  END IF;
  SELECT count(*) INTO v_n
    FROM jsonb_array_elements(coalesce(p_noi_dung -> 'ngoai_ngu', '[]'::jsonb)) x
   WHERE NOT EXISTS (SELECT 1 FROM danh_muc.ngon_ngu n WHERE n.ma_ngon_ngu = x ->> 'ma_ngon_ngu')
      OR nullif(btrim(x ->> 'ten_chung_chi'), '') IS NULL;
  IF v_n > 0 THEN
    RAISE EXCEPTION 'Mỗi ngoại ngữ cần mã ngôn ngữ trong danh mục và tên chứng chỉ' USING ERRCODE = 'check_violation';
  END IF;

  v_pb := coalesce(v_cu.phien_ban_mo_hinh_id,
                   (SELECT p.phien_ban_id FROM danh_muc.phien_ban_mo_hinh p
                     WHERE p.loai_mo_hinh = 'trich_xuat' AND p.dang_su_dung));
  IF v_pb IS NULL THEN
    RAISE EXCEPTION 'Chưa có phiên bản bộ trích đang dùng' USING ERRCODE = 'no_data_found';
  END IF;
  -- Tóm tắt dựng như worker (boc_tach.tom_tat): không có tên, tuổi, nơi ở — cột này đi qua view khuyết danh.
  SELECT concat_ws(' · ',
           CASE WHEN v_so_nam IS NULL THEN 'chưa rõ số năm kinh nghiệm'
                ELSE replace(trim_scale(v_so_nam)::text, '.', ',') || ' năm kinh nghiệm' END,
           coalesce(v_ten_bac, 'chưa rõ bậc học'),
           CASE WHEN count(*) > 0 THEN count(*) || ' kỹ năng: '
                  || array_to_string((array_agg(kn.ten_chuan ORDER BY kn.ten_chuan))[1:8], ', ')
                  || CASE WHEN count(*) > 8 THEN '…' ELSE '' END END)
    INTO v_tom_tat
    FROM unnest(v_ky_nang) k JOIN danh_muc.ky_nang kn ON kn.ky_nang_id = k;

  INSERT INTO ho_so.thong_tin_trich_xuat
         (cv_id, phien_ban_mo_hinh_id, ho_ten_tren_cv, email_lien_he, dien_thoai, tom_tat, do_tin_cay,
          can_kiem_tra_tay, ly_do_kiem_tra_tay, du_lieu_tho, nguoi_sua_id, ngay_sua, nguon_trich_xuat, sua_tu_id)
  VALUES (p_cv_id, v_pb, v_cu.ho_ten_tren_cv, v_cu.email_lien_he, v_cu.dien_thoai, v_tom_tat, 1,
          CASE WHEN v_role = 'dis_ung_vien' THEN coalesce(v_cu.can_kiem_tra_tay, true) ELSE false END,
          CASE WHEN v_role <> 'dis_ung_vien' THEN NULL
               WHEN v_cu.trich_xuat_id IS NULL THEN 'Hệ thống không đọc được CV; thông tin do ứng viên tự khai'
               WHEN v_cu.can_kiem_tra_tay THEN coalesce(v_cu.ly_do_kiem_tra_tay, 'Ứng viên đã sửa thông tin hệ thống đọc')
          END,
          -- Hai khoá view khuyết danh đọc, cộng nguồn văn bản (gợi ý OCR ở màn hình ứng viên). Bản thô của AI ở
          -- lại bản sua_tu_id.
          jsonb_build_object('so_nam_kinh_nghiem', v_so_nam, 'bac_hoc', v_bac,
                             'nguon_van_ban', v_cu.du_lieu_tho -> 'nguon_van_ban',
                             'nguoi_sua', jsonb_build_object('vai_tro', v_role,
                                                             'ghi_chu', nullif(btrim(p_noi_dung ->> 'ghi_chu'), ''))),
          v_nguoi, now(), v_nguon, v_cu.trich_xuat_id)
  RETURNING trich_xuat_id INTO v_moi;

  -- Kỹ năng giữ lại từ bản cũ giữ nguyên chuỗi gặp, nguồn và độ khớp (khớp qua từ đồng nghĩa vẫn là 0,9 —
  -- Bảng 9); kỹ năng người thêm ghi nguồn của người sửa, độ khớp 1,0.
  INSERT INTO ho_so.cv_ky_nang (trich_xuat_id, ky_nang_id, ten_tho, muc_do, so_nam_su_dung, nguon_trich_xuat,
                                do_khop_danh_muc)
  SELECT v_moi, k, coalesce(c.ten_tho, kn.ten_chuan), c.muc_do, c.so_nam_su_dung,
         coalesce(c.nguon_trich_xuat, v_nguon), coalesce(c.do_khop_danh_muc, 1)
    FROM unnest(v_ky_nang) k
    JOIN danh_muc.ky_nang kn ON kn.ky_nang_id = k
    LEFT JOIN ho_so.cv_ky_nang c ON c.trich_xuat_id = v_cu.trich_xuat_id AND c.ky_nang_id = k;
  -- Chuỗi chưa khớp danh mục của bản cũ: giữ lại (hàng chờ bổ sung từ điển), không ảnh hưởng điểm.
  INSERT INTO ho_so.cv_ky_nang (trich_xuat_id, ten_tho, muc_do, so_nam_su_dung, nguon_trich_xuat)
  SELECT v_moi, c.ten_tho, c.muc_do, c.so_nam_su_dung, c.nguon_trich_xuat
    FROM ho_so.cv_ky_nang c
   WHERE c.trich_xuat_id = v_cu.trich_xuat_id AND c.ky_nang_id IS NULL;
  INSERT INTO ho_so.ngoai_ngu_cv (trich_xuat_id, ngon_ngu_id, ten_chung_chi, diem_chung_chi)
  SELECT v_moi, n.ngon_ngu_id, btrim(x ->> 'ten_chung_chi'),
         CASE WHEN jsonb_typeof(x -> 'diem') = 'number' THEN (x ->> 'diem')::numeric END
    FROM jsonb_array_elements(coalesce(p_noi_dung -> 'ngoai_ngu', '[]'::jsonb)) x
    JOIN danh_muc.ngon_ngu n ON n.ma_ngon_ngu = x ->> 'ma_ngon_ngu';

  -- Vector ngữ nghĩa tính từ văn bản CV, không đổi khi sửa thông tin — chép sang bản mới (bảng có khi cài pgvector).
  IF v_cu.trich_xuat_id IS NOT NULL AND to_regclass('ho_so.vector_ho_so') IS NOT NULL THEN
    EXECUTE 'INSERT INTO ho_so.vector_ho_so (trich_xuat_id, phien_ban_id, vector_ngu_nghia)
             SELECT $1, phien_ban_id, vector_ngu_nghia FROM ho_so.vector_ho_so WHERE trich_xuat_id = $2'
      USING v_moi, v_cu.trich_xuat_id;
  END IF;

  -- Đơn đã chấm trên bản cũ quay về hàng đợi; đơn đang chờ chấm thì worker tự lấy bản mới. Đơn đã qua vòng sàng
  -- lọc giữ nguyên điểm lúc quyết định.
  UPDATE tuyen_dung.don_ung_tuyen
     SET trang_thai = 'dang_sang_loc'
   WHERE cv_id = p_cv_id AND trang_thai IN ('da_cham_diem', 'can_kiem_tra_tay');
  GET DIAGNOSTICS v_so_don = ROW_COUNT;

  RETURN jsonb_build_object('trich_xuat_id', v_moi, 'so_don_cham_lai', v_so_don);
END $$;

COMMENT ON FUNCTION ho_so.sua_trich_xuat(uuid, jsonb) IS
  'Ứng viên sửa / chuyên viên bổ sung thông tin trích xuất: tạo bản mới, giữ bản AI, đưa đơn đã chấm về chấm lại';

-- ===================================================================
-- 15. Quản trị người dùng (kế hoạch cải tiến đợt 2, giai đoạn 4; migration 0015)
-- ===================================================================
-- Quản trị viên mời nhân viên, gán vai trò nội bộ (phạm vi phòng ban, thời hạn), khoá / mở khoá, gửi lại thư. Đi qua hàm
-- SECURITY DEFINER thay vì GRANT bảng vì ba ràng buộc không viết được bằng quyền: chỉ gán được ba vai trò nội bộ (ứng viên tự
-- đăng ký, dịch vụ AI là tài khoản máy), không tự gỡ quyền quản trị / tự khoá chính mình, và luôn còn ít nhất một quản trị
-- viên đang hoạt động. Đổi vai trò hoặc khoá thì thu hồi mọi phiên của người đó — access token còn sống tối đa 15 phút.
-- current_user ở đây là chủ hàm; role người gọi đã SET ROLE nằm trong tham số 'role' (như nhap_cv_ho).

-- Còn ít nhất một quản trị viên đang hoạt động, vai trò còn hiệu lực? Gọi SAU khi sửa.
CREATE OR REPLACE FUNCTION core.con_quan_tri()
RETURNS boolean
LANGUAGE sql STABLE
SET search_path = core, pg_catalog
AS $$
  SELECT EXISTS (SELECT 1 FROM core.nguoi_dung_vai_tro ndvt
                   JOIN core.vai_tro vt ON vt.vai_tro_id = ndvt.vai_tro_id
                   JOIN core.nguoi_dung nd ON nd.nguoi_dung_id = ndvt.nguoi_dung_id
                  WHERE vt.ma_vai_tro = 'quan_tri' AND nd.trang_thai = 'dang_hoat_dong' AND nd.ngay_xoa IS NULL
                    AND ndvt.hieu_luc_tu <= now() AND (ndvt.hieu_luc_den IS NULL OR ndvt.hieu_luc_den > now()))
$$;

-- p_vai_tro: [{"ma_vai_tro": "tuyen_dung", "pham_vi_phong_ban_id": uuid | null, "hieu_luc_den": timestamptz | null,
--              "ghi_chu": text}, …] — THAY toàn bộ vai trò nội bộ của người đó (mảng rỗng = gỡ hết). Vai trò ứng viên /
-- dịch vụ AI không bị đụng tới. Trả số vai trò nội bộ còn lại.
CREATE OR REPLACE FUNCTION core.dat_vai_tro_noi_bo(p_nguoi_dung_id uuid, p_vai_tro jsonb)
RETURNS int
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_qt uuid := core.nguoi_dung_hien_tai();
  v_n int;
BEGIN
  IF v_qt IS NULL OR current_setting('role') <> 'dis_quan_tri' THEN
    RAISE EXCEPTION 'Chỉ quản trị viên gán được vai trò' USING ERRCODE = 'insufficient_privilege';
  END IF;
  PERFORM 1 FROM core.nguoi_dung WHERE nguoi_dung_id = p_nguoi_dung_id AND ngay_xoa IS NULL FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Không tìm thấy tài khoản' USING ERRCODE = 'check_violation';
  END IF;
  IF jsonb_typeof(coalesce(p_vai_tro, 'null')) <> 'array' THEN
    RAISE EXCEPTION 'Danh sách vai trò không hợp lệ' USING ERRCODE = 'check_violation';
  END IF;
  -- Tài khoản ứng viên không kiêm vai trò nội bộ: nhân viên ứng tuyển thì dùng tài khoản ứng viên riêng — nếu không, RLS
  -- "của tôi" của ứng viên và "trong phạm vi" của chuyên viên chồng lên nhau trên cùng một người.
  IF jsonb_array_length(p_vai_tro) > 0
     AND EXISTS (SELECT 1 FROM core.ung_vien uv WHERE uv.nguoi_dung_id = p_nguoi_dung_id) THEN
    RAISE EXCEPTION 'Tài khoản ứng viên không nhận vai trò nội bộ — mời nhân viên bằng email khác'
      USING ERRCODE = 'check_violation';
  END IF;
  SELECT count(*) INTO v_n FROM jsonb_array_elements(p_vai_tro) x
   WHERE NOT (x ->> 'ma_vai_tro' = ANY (ARRAY['tuyen_dung', 'truong_bo_phan', 'quan_tri']))
      OR (x ->> 'pham_vi_phong_ban_id' IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM core.phong_ban pb
                           WHERE pb.phong_ban_id = (x ->> 'pham_vi_phong_ban_id')::uuid AND pb.dang_hoat_dong))
      OR (x ->> 'hieu_luc_den' IS NOT NULL AND (x ->> 'hieu_luc_den')::timestamptz <= now());
  IF v_n > 0 THEN
    RAISE EXCEPTION 'Vai trò phải là chuyên viên tuyển dụng, trưởng bộ phận hoặc quản trị viên; phạm vi là phòng ban đang '
                    'hoạt động; thời hạn ở tương lai' USING ERRCODE = 'check_violation';
  END IF;
  IF (SELECT count(*) <> count(DISTINCT x ->> 'ma_vai_tro') FROM jsonb_array_elements(p_vai_tro) x) THEN
    RAISE EXCEPTION 'Mỗi vai trò chỉ gán một lần (một phạm vi)' USING ERRCODE = 'check_violation';
  END IF;
  IF p_nguoi_dung_id = v_qt AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(p_vai_tro) x
                                             WHERE x ->> 'ma_vai_tro' = 'quan_tri' AND x ->> 'hieu_luc_den' IS NULL) THEN
    RAISE EXCEPTION 'Không tự gỡ hay đặt hạn cho quyền quản trị của chính mình' USING ERRCODE = 'check_violation';
  END IF;

  DELETE FROM core.nguoi_dung_vai_tro ndvt
   USING core.vai_tro vt
   WHERE vt.vai_tro_id = ndvt.vai_tro_id AND ndvt.nguoi_dung_id = p_nguoi_dung_id
     AND vt.ma_vai_tro IN ('tuyen_dung', 'truong_bo_phan', 'quan_tri')
     AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(p_vai_tro) x WHERE x ->> 'ma_vai_tro' = vt.ma_vai_tro);
  INSERT INTO core.nguoi_dung_vai_tro AS ndvt (nguoi_dung_id, vai_tro_id, pham_vi_phong_ban_id, hieu_luc_den,
                                               nguoi_gan_id, ghi_chu)
  SELECT p_nguoi_dung_id, vt.vai_tro_id, (x ->> 'pham_vi_phong_ban_id')::uuid, (x ->> 'hieu_luc_den')::timestamptz,
         v_qt, nullif(btrim(x ->> 'ghi_chu'), '')
    FROM jsonb_array_elements(p_vai_tro) x
    JOIN core.vai_tro vt ON vt.ma_vai_tro = x ->> 'ma_vai_tro'
  ON CONFLICT (nguoi_dung_id, vai_tro_id) DO UPDATE
     SET pham_vi_phong_ban_id = EXCLUDED.pham_vi_phong_ban_id, hieu_luc_den = EXCLUDED.hieu_luc_den,
         nguoi_gan_id = EXCLUDED.nguoi_gan_id, ghi_chu = EXCLUDED.ghi_chu
   WHERE (ndvt.pham_vi_phong_ban_id, ndvt.hieu_luc_den, ndvt.ghi_chu)
         IS DISTINCT FROM (EXCLUDED.pham_vi_phong_ban_id, EXCLUDED.hieu_luc_den, EXCLUDED.ghi_chu);
  IF NOT core.con_quan_tri() THEN
    RAISE EXCEPTION 'Phải còn ít nhất một quản trị viên đang hoạt động' USING ERRCODE = 'check_violation';
  END IF;
  -- Vai trò nằm trong token: thu hồi phiên để người đó đăng nhập lại với vai trò mới (trừ chính mình).
  IF p_nguoi_dung_id <> v_qt THEN
    UPDATE core.phien_dang_nhap SET thu_hoi_luc = now()
     WHERE nguoi_dung_id = p_nguoi_dung_id AND thu_hoi_luc IS NULL;
  END IF;
  SELECT count(*) INTO v_n FROM core.nguoi_dung_vai_tro ndvt JOIN core.vai_tro vt USING (vai_tro_id)
   WHERE ndvt.nguoi_dung_id = p_nguoi_dung_id AND vt.ma_vai_tro IN ('tuyen_dung', 'truong_bo_phan', 'quan_tri');
  RETURN v_n;
END $$;

-- Mời nhân viên: tài khoản chờ kích hoạt, không mật khẩu, nguồn quan_tri_tao, vai trò như trên; thư mời có đường dẫn đặt
-- mật khẩu (mã kich_hoat 7 ngày, sinh lúc gửi). Email đã có tài khoản thì báo — quản trị viên tìm tài khoản đó mà gán vai trò.
CREATE OR REPLACE FUNCTION core.moi_nhan_vien(p_ho_ten text, p_email text, p_phong_ban_id uuid, p_vai_tro jsonb)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_qt uuid := core.nguoi_dung_hien_tai();
  v_email core.d_email := lower(btrim(p_email));
  v_id uuid;
BEGIN
  IF v_qt IS NULL OR current_setting('role') <> 'dis_quan_tri' THEN
    RAISE EXCEPTION 'Chỉ quản trị viên mời được nhân viên' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF nullif(btrim(p_ho_ten), '') IS NULL OR jsonb_array_length(coalesce(p_vai_tro, '[]')) = 0 THEN
    RAISE EXCEPTION 'Cần họ tên và ít nhất một vai trò' USING ERRCODE = 'check_violation';
  END IF;
  IF EXISTS (SELECT 1 FROM core.nguoi_dung nd WHERE nd.email OPERATOR(ext.=) v_email AND nd.ngay_xoa IS NULL) THEN
    RAISE EXCEPTION 'Email này đã có tài khoản — tìm tài khoản đó để gán vai trò' USING ERRCODE = 'check_violation';
  END IF;
  INSERT INTO core.nguoi_dung (ho_ten, email, phong_ban_id, trang_thai, nguon_tai_khoan, nguoi_tao_id)
  VALUES (btrim(p_ho_ten), v_email, p_phong_ban_id, 'cho_kich_hoat', 'quan_tri_tao', v_qt)
  RETURNING nguoi_dung_id INTO v_id;
  PERFORM core.dat_vai_tro_noi_bo(v_id, p_vai_tro);
  PERFORM core.xep_thu(v_id, 'moi_nhan_vien', jsonb_build_object(
    'nguoi_moi', (SELECT ho_ten FROM core.nguoi_dung WHERE nguoi_dung_id = v_qt),
    'vai_tro', (SELECT string_agg(vt.ten_vai_tro, ', ' ORDER BY vt.ten_vai_tro)
                  FROM core.nguoi_dung_vai_tro ndvt JOIN core.vai_tro vt USING (vai_tro_id)
                 WHERE ndvt.nguoi_dung_id = v_id)));
  RETURN v_id;
END $$;

-- Khoá / mở khoá một tài khoản (cả ứng viên). Khoá thì thu hồi mọi phiên; mở khoá tài khoản chưa có mật khẩu thì về
-- chờ kích hoạt. Không tự khoá chính mình, không khoá quản trị viên cuối cùng. Trả trạng thái mới.
CREATE OR REPLACE FUNCTION core.khoa_tai_khoan(p_nguoi_dung_id uuid, p_khoa boolean)
RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_qt uuid := core.nguoi_dung_hien_tai();
  v_tt core.e_trang_thai_tai_khoan;
BEGIN
  IF v_qt IS NULL OR current_setting('role') <> 'dis_quan_tri' THEN
    RAISE EXCEPTION 'Chỉ quản trị viên khoá được tài khoản' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF p_khoa AND p_nguoi_dung_id = v_qt THEN
    RAISE EXCEPTION 'Không tự khoá tài khoản của chính mình' USING ERRCODE = 'check_violation';
  END IF;
  UPDATE core.nguoi_dung nd
     SET trang_thai = CASE WHEN p_khoa THEN 'da_khoa'
                           WHEN nd.mat_khau_hash IS NULL AND nd.nguon_tai_khoan <> 'sso' THEN 'cho_kich_hoat'
                           ELSE 'dang_hoat_dong' END::core.e_trang_thai_tai_khoan,
         so_lan_dang_nhap_sai = 0, khoa_den = NULL
   WHERE nd.nguoi_dung_id = p_nguoi_dung_id AND nd.ngay_xoa IS NULL
  RETURNING nd.trang_thai INTO v_tt;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Không tìm thấy tài khoản' USING ERRCODE = 'check_violation';
  END IF;
  IF p_khoa THEN
    UPDATE core.phien_dang_nhap SET thu_hoi_luc = now()
     WHERE nguoi_dung_id = p_nguoi_dung_id AND thu_hoi_luc IS NULL;
    IF NOT core.con_quan_tri() THEN
      RAISE EXCEPTION 'Phải còn ít nhất một quản trị viên đang hoạt động' USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN v_tt::text;
END $$;

-- Gửi lại thư cho một tài khoản: nhân viên được mời chưa kích hoạt → thư mời mới; còn lại → thư đặt lại mật khẩu (đặt
-- mật khẩu = kích hoạt, như quên mật khẩu). Mã cũ cùng mục đích hết hiệu lực khi thư mới gửi (ghi_ma_cho_thu). Mỗi tài
-- khoản tối đa một thư mỗi 2 phút. Trả loại thư.
CREATE OR REPLACE FUNCTION core.gui_lai_thu_tai_khoan(p_nguoi_dung_id uuid)
RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = core, pg_catalog
AS $$
DECLARE
  v_qt uuid := core.nguoi_dung_hien_tai();
  nd record;
  v_loai core.e_loai_thu;
BEGIN
  IF v_qt IS NULL OR current_setting('role') <> 'dis_quan_tri' THEN
    RAISE EXCEPTION 'Chỉ quản trị viên gửi được thư tài khoản' USING ERRCODE = 'insufficient_privilege';
  END IF;
  SELECT * INTO nd FROM core.nguoi_dung WHERE nguoi_dung_id = p_nguoi_dung_id AND ngay_xoa IS NULL;
  IF NOT FOUND OR nd.trang_thai = 'da_khoa' THEN
    RAISE EXCEPTION 'Tài khoản không tồn tại hoặc đang bị khoá' USING ERRCODE = 'check_violation';
  END IF;
  IF nd.nguon_tai_khoan = 'sso' THEN
    RAISE EXCEPTION 'Tài khoản đăng nhập một lần không dùng mật khẩu' USING ERRCODE = 'check_violation';
  END IF;
  v_loai := CASE WHEN nd.trang_thai = 'cho_kich_hoat' AND nd.nguon_tai_khoan = 'quan_tri_tao' THEN 'moi_nhan_vien'
                 ELSE 'dat_lai_mat_khau' END;
  IF EXISTS (SELECT 1 FROM core.thu_cho_gui t WHERE t.nguoi_dung_id = p_nguoi_dung_id AND t.loai_thu = v_loai
                AND t.ngay_tao > now() - interval '2 minutes') THEN
    RAISE EXCEPTION 'Vừa gửi thư cho tài khoản này — chờ 2 phút' USING ERRCODE = 'check_violation';
  END IF;
  PERFORM core.xep_thu(p_nguoi_dung_id, v_loai, CASE WHEN v_loai = 'moi_nhan_vien' THEN jsonb_build_object(
    'nguoi_moi', (SELECT ho_ten FROM core.nguoi_dung WHERE nguoi_dung_id = v_qt),
    'vai_tro', (SELECT string_agg(vt.ten_vai_tro, ', ' ORDER BY vt.ten_vai_tro)
                  FROM core.nguoi_dung_vai_tro ndvt JOIN core.vai_tro vt USING (vai_tro_id)
                 WHERE ndvt.nguoi_dung_id = p_nguoi_dung_id)) ELSE '{}'::jsonb END);
  RETURN v_loai::text;
END $$;

-- Chuyên viên / trưởng bộ phận đề xuất kỹ năng chưa có trong danh mục (ví dụ khi khai tiêu chí hoặc sửa thông tin CV). Kỹ
-- năng mới CHƯA duyệt — chưa dùng được ở tiêu chí, bộ trích chưa đọc — tới khi quản trị viên duyệt (UC-19). Qua hàm vì
-- da_duyet mặc định true: GRANT INSERT theo cột cũng sẽ sinh kỹ năng đã duyệt. Tên trùng (không phân biệt dấu, hoa thường)
-- với kỹ năng hay từ đồng nghĩa đã có thì trả kỹ năng đó, không tạo mới.
CREATE OR REPLACE FUNCTION danh_muc.de_xuat_ky_nang(p_ten text, p_mo_ta text DEFAULT NULL)
RETURNS TABLE (ky_nang_id uuid, ten_chuan text, trang_thai text)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = danh_muc, core, pg_catalog
AS $$
#variable_conflict use_column
DECLARE
  v_ten text := regexp_replace(btrim(p_ten), '\s+', ' ', 'g');
  k record;
BEGIN
  IF core.nguoi_dung_hien_tai() IS NULL OR current_setting('role') NOT IN ('dis_tuyen_dung', 'dis_truong_bo_phan') THEN
    RAISE EXCEPTION 'Chỉ chuyên viên, trưởng bộ phận đề xuất được kỹ năng' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF v_ten IS NULL OR length(v_ten) NOT BETWEEN 1 AND 80 THEN
    RAISE EXCEPTION 'Tên kỹ năng dài 1 – 80 ký tự' USING ERRCODE = 'check_violation';
  END IF;
  SELECT kn.ky_nang_id, kn.ten_chuan, kn.da_duyet, kn.dang_hoat_dong INTO k
    FROM danh_muc.ky_nang kn
   WHERE lower(core.bo_dau(kn.ten_chuan)) = lower(core.bo_dau(v_ten))
      OR EXISTS (SELECT 1 FROM danh_muc.tu_dong_nghia t WHERE t.ky_nang_id = kn.ky_nang_id
                    AND lower(core.bo_dau(t.tu_dong_nghia)) = lower(core.bo_dau(v_ten)))
   ORDER BY kn.da_duyet DESC
   LIMIT 1;
  IF FOUND THEN
    RETURN QUERY SELECT k.ky_nang_id, k.ten_chuan,
      CASE WHEN k.da_duyet AND k.dang_hoat_dong THEN 'da_co' WHEN k.dang_hoat_dong THEN 'cho_duyet' ELSE 'da_tu_choi' END;
    RETURN;
  END IF;
  INSERT INTO danh_muc.ky_nang (ten_chuan, mo_ta, da_duyet, nguoi_tao_id)
  VALUES (v_ten, nullif(btrim(p_mo_ta), ''), false, core.nguoi_dung_hien_tai())
  RETURNING danh_muc.ky_nang.ky_nang_id INTO k;
  RETURN QUERY SELECT k.ky_nang_id, v_ten, 'da_de_xuat'::text;
END $$;

-- ===================================================================
-- 16. Tham số hệ thống, dọn hồ sơ hết hạn lưu (UC-20, Luật Bảo vệ dữ liệu cá nhân 2025; migration 0016)
-- ===================================================================
-- Giá trị một tham số; thiếu dòng (bản cài không kèm dữ liệu mẫu) thì dùng mặc định truyền vào. Chạy bằng quyền người gọi:
-- ai đọc được danh_muc thì đọc được tham số.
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
-- 0017: thêm bước bỏ qua dòng lô nhập để quá hạn chưa xác nhận (mục 17) — tệp của chúng được worker xoá sau đó.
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

-- ===================================================================
-- 17. Dọn tệp lô nhập CV, ứng viên tự yêu cầu xoá dữ liệu (migration 0017)
-- ===================================================================
-- Tệp của dòng lô nhập KHÔNG thành CV (bỏ qua, ứng viên đã có đơn, trùng tệp với CV có sẵn, đọc lỗi rồi bị bỏ) trước
-- 0017 nằm mãi trong kho cùng họ tên / email / SĐT worker đọc được — dữ liệu cá nhân không còn mục đích. Giữ
-- luu_tru.so_ngay_giu_tep_lo_nhap ngày (mặc định 30) kể từ lúc xử lý dòng để chuyên viên đối chiếu, rồi worker xoá tệp và
-- gỡ liên hệ đọc được. Tệp đã thành CV (dòng da_nhap bình thường) thuộc vòng đời của CV, không xoá ở đây.

-- Dòng để quá hạn mà chưa ai xác nhận (lô bỏ dở) → bỏ qua, không xác nhận được nữa. Gọi từ core.don_dep_het_han.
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

-- Tệp lô nhập cần xoá: dòng đã khép (bỏ qua / đã có đơn / đã nhập) từ quá hạn giữ, tệp không phải tệp của CV nào. Dòng
-- tự bỏ qua vì quá hạn (không có ngay_xac_nhan) thì tính từ ngày tải lên — đã quá hạn, xoá ngay lượt sau.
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

-- Worker xoá tệp rồi đánh dấu; cùng lúc gỡ họ tên / email / SĐT đọc được của dòng.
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

-- Ứng viên tự yêu cầu xoá dữ liệu (Luật Bảo vệ dữ liệu cá nhân 2025, Điều 4 — quyền xoá dữ liệu): ẩn danh NGAY như hồ sơ hết hạn lưu, tệp CV bị
-- worker xoá ở lượt dọn tệp kế tiếp (vài phút). Còn đơn chưa khép (đang xử lý, hoặc trúng tuyển — đã thành hồ sơ nhân
-- sự) thì từ chối: ứng viên rút hồ sơ trước, hoặc liên hệ bộ phận tuyển dụng. API kiểm mật khẩu trước khi gọi.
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

COMMENT ON FUNCTION core.xoa_du_lieu_cua_toi() IS
  'Ứng viên tự yêu cầu xoá dữ liệu: ẩn danh ngay (core.an_danh_ung_vien), tệp CV bị worker xoá sau đó; từ chối nếu còn đơn chưa khép';

-- ===================================================================
-- 18. Nhập CV từ hộp thư tuyển dụng (migration 0018)
-- ===================================================================
-- Worker đọc hộp thư (IMAP), lưu các tệp đính kèm vào kho rồi gọi hàm này: mỗi thư có mã tin trong tiêu đề thành MỘT lô
-- nhập (nguồn 'email') vào tin đó, đứng tên người tạo tin — chuyên viên xem, sửa, xác nhận như lô tự tải lên; không bước
-- nào tự tạo hồ sơ hay loại ai. Tệp trùng nội dung với tệp đã nhận ở tin này (ứng viên gửi lại, hay worker đọc lại thư
-- chưa kịp chuyển thư mục) bị bỏ — hàm trả khoá của chúng để worker xoá. Không ghi người gửi / tiêu đề thư vào lô: lô
-- không thuộc phạm vi core.an_danh_ung_vien.
-- p_tep: [{"ten_tep", "khoa_luu_tru", "dinh_dang", "kich_thuoc_byte", "ma_bam_tep" (hex SHA-256)}, …]
CREATE OR REPLACE FUNCTION tuyen_dung.nhan_cv_tu_hop_thu(p_ma_vi_tri text, p_ngay_thu timestamptz, p_tep jsonb)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = tuyen_dung, core, pg_catalog
AS $$
DECLARE
  vt record;
  v_lo uuid;
  v_moi jsonb;
  v_trung jsonb;
  v_n int;
BEGIN
  SELECT v.vi_tri_id, v.tieu_de, v.trang_thai, v.nguoi_tao_id INTO vt
    FROM tuyen_dung.vi_tri_tuyen_dung v WHERE upper(v.ma_vi_tri) = upper(btrim(p_ma_vi_tri));
  IF NOT FOUND THEN
    RETURN jsonb_build_object('loi', 'khong_tim_thay_tin');
  END IF;
  IF vt.trang_thai NOT IN ('dang_dang', 'tam_dung') THEN
    RETURN jsonb_build_object('loi', 'tin_khong_nhan_ho_so', 'vi_tri_id', vt.vi_tri_id);
  END IF;
  IF jsonb_typeof(p_tep) <> 'array' OR jsonb_array_length(p_tep) = 0 THEN
    RETURN jsonb_build_object('loi', 'khong_co_tep', 'vi_tri_id', vt.vi_tri_id);
  END IF;
  -- Tách tệp mới / tệp đã nhận ở tin này (còn giữ tệp). Trong cùng một thư worker đã bỏ trùng.
  SELECT coalesce(jsonb_agg(t.x ORDER BY t.i) FILTER (WHERE NOT t.trung), '[]'),
         coalesce(jsonb_agg(t.x ->> 'khoa_luu_tru') FILTER (WHERE t.trung), '[]')
    INTO v_moi, v_trung
    FROM (SELECT e.x, e.i,
                 EXISTS (SELECT 1 FROM tuyen_dung.dong_lo_nhap d
                           JOIN tuyen_dung.lo_nhap_cv lo ON lo.lo_id = d.lo_id
                          WHERE lo.vi_tri_id = vt.vi_tri_id AND d.ngay_xoa_tep IS NULL
                            AND d.ma_bam_tep = decode(e.x ->> 'ma_bam_tep', 'hex')) AS trung
            FROM jsonb_array_elements(p_tep) WITH ORDINALITY e(x, i)) t;
  v_n := jsonb_array_length(v_moi);
  IF v_n = 0 THEN
    RETURN jsonb_build_object('loi', 'trung_tep', 'vi_tri_id', vt.vi_tri_id, 'tep_trung', v_trung);
  END IF;

  INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep, ghi_chu)
  VALUES (vt.vi_tri_id, 'email', vt.nguoi_tao_id, v_n,
          'Hộp thư tuyển dụng — thư nhận lúc '
          || to_char(p_ngay_thu AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI DD/MM/YYYY'))
  RETURNING lo_id INTO v_lo;
  INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep)
  SELECT v_lo, e.i, left(e.x ->> 'ten_tep', 200), e.x ->> 'khoa_luu_tru',
         (e.x ->> 'dinh_dang')::ho_so.e_dinh_dang_cv, (e.x ->> 'kich_thuoc_byte')::int, decode(e.x ->> 'ma_bam_tep', 'hex')
    FROM jsonb_array_elements(v_moi) WITH ORDINALITY e(x, i);

  INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung, lien_ket)
  VALUES (vt.nguoi_tao_id, 'ho_so', 'CV mới từ hộp thư — ' || vt.tieu_de,
          format('%s tệp đính kèm đang được đọc. Xem, sửa liên hệ rồi xác nhận ở thẻ Nhập CV.', v_n),
          '/tin/' || vt.vi_tri_id || '/nhap-cv');
  RETURN jsonb_build_object('lo_id', v_lo, 'vi_tri_id', vt.vi_tri_id, 'so_tep', v_n, 'tep_trung', v_trung);
END $$;

COMMENT ON FUNCTION tuyen_dung.nhan_cv_tu_hop_thu(text, timestamptz, jsonb) IS
  'Worker đọc hộp thư: một thư có mã tin → một lô nhập nguồn email đứng tên người tạo tin, bỏ tệp đã nhận, báo người tạo tin';
