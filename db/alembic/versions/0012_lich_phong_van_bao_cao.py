"""Lịch phỏng vấn (thư mời .ics, máy trạng thái lịch, phiếu đánh giá, quyết định), thông báo, báo cáo tuyển dụng

Revision ID: 0012
Revises: 0011
Ngày tạo: 2026-10-17

Kế hoạch cải tiến đợt 2, giai đoạn 3 (``docs/ke-hoach-cai-tien-dot-2.md``).

1. ``core.e_loai_thu`` thêm ``moi_phong_van``, ``phan_cong_phong_van``, ``huy_phong_van``. Hạ cấp KHÔNG gỡ được nhãn
   ENUM (PostgreSQL không có DROP VALUE) — để lại, vô hại; nâng lại dùng ``ADD VALUE IF NOT EXISTS``.
2. ``lich_phong_van``: ``phan_hoi_ung_vien``, ``lan_moi`` (SEQUENCE của tệp .ics); mỗi vòng một lịch CÒN HIỆU LỰC
   (chỉ mục duy nhất từng phần thay ràng buộc UNIQUE — huỷ rồi đặt lại được). ``don_ung_tuyen.ngay_vao_phong_van``:
   mốc của phễu, điền ngược từ nhật ký hoạt động (lần đầu đơn sang ``vao_vong_phong_van``).
3. Khoảng thời gian của người phỏng vấn thành rỗng khi lịch huỷ / xong / vắng (trước đây lịch đã huỷ vẫn giữ giờ).
4. Trigger: máy trạng thái lịch theo role (Hình 11), phiếu đánh giá chỉ sau buổi phỏng vấn và trước quyết định, quyết
   định chỉ cho đơn đã phỏng vấn (điểm do database chụp), trúng tuyển phải có quyết định; thư mời / huỷ + thông báo
   theo mũi tên lịch; nhắc trưởng bộ phận khi đơn phỏng vấn xong; ``xep_thu_ket_qua`` kèm thông báo.
5. Hàm ``nguoi_phong_van_duoc_chon``, ``core.ten_nhan_vien``; view ``v_pheu_tuyen_dung``, ``v_bao_cao_nguon``,
   ``v_ai_so_voi_nguoi``. Ứng viên đọc ``quyet_dinh_tuyen_dung`` theo cột (không thấy điểm, lý do). Phép thử phân
   quyền 28.

SQL chép nguyên văn từ ``db/sql`` lúc viết migration; bản cũ của bốn hàm sửa lấy từ database ở 0011
(``pg_get_functiondef``).
"""
from __future__ import annotations

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

COT_CMT = r"""
COMMENT ON COLUMN tuyen_dung.lich_phong_van.ghi_chu IS 'Lời nhắn gửi ứng viên, in trong thư mời (mang giấy tờ gì, hỏi ai ở lễ tân…)';
COMMENT ON COLUMN tuyen_dung.lich_phong_van.phan_hoi_ung_vien IS 'Lý do ứng viên xin đổi lịch, hoặc lời nhắn khi xác nhận';
COMMENT ON COLUMN tuyen_dung.lich_phong_van.lan_moi IS 'Số lần đã gửi thư mời — SEQUENCE của tệp .ics, để lịch Outlook / Google thay sự kiện cũ';
COMMENT ON COLUMN tuyen_dung.don_ung_tuyen.ngay_vao_phong_van IS 'Lần đầu đơn vào vòng phỏng vấn — mốc của phễu tuyển dụng, giữ lại cả khi đơn bị loại sau đó (0012)';
"""

MUC_6 = r"""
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
"""

TRIGGER_DOI_GIO = r"""
CREATE TRIGGER trg_doi_gio_phong_van
  AFTER UPDATE OF thoi_gian_bat_dau, thoi_luong_phut, trang_thai ON tuyen_dung.lich_phong_van
  FOR EACH ROW WHEN (OLD.khoang_thoi_gian IS DISTINCT FROM NEW.khoang_thoi_gian
                     OR (NEW.trang_thai IN ('da_huy', 'hoan_thanh', 'ung_vien_vang')
                         AND OLD.trang_thai IS DISTINCT FROM NEW.trang_thai))
  EXECUTE FUNCTION tuyen_dung.doi_gio_phong_van();
"""

DON = r"""
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_trang_thai_don()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = tuyen_dung, pg_catalog
AS $$
DECLARE
  v_canh text;
  v_dang_xu_ly text[] := ARRAY['moi_nop', 'dang_sang_loc', 'da_cham_diem', 'can_kiem_tra_tay',
                               'vao_vong_phong_van', 'da_phong_van'];
  v_chuyen_vien text[] := ARRAY['da_cham_diem>vao_vong_phong_van', 'da_cham_diem>khong_trung_tuyen',
                                'can_kiem_tra_tay>dang_sang_loc', 'vao_vong_phong_van>da_phong_van',
                                'vao_vong_phong_van>khong_phan_hoi', 'da_phong_van>khong_trung_tuyen',
                                'trung_tuyen>ung_vien_tu_choi'];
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
    WHEN 'dis_truong_bo_phan' THEN v_canh = ANY (v_chuyen_vien || 'da_phong_van>trung_tuyen'::text)
    WHEN 'dis_ung_vien' THEN
      (NEW.trang_thai = 'rut_ho_so' AND OLD.trang_thai::text = ANY (v_dang_xu_ly))
      OR v_canh = 'trung_tuyen>ung_vien_tu_choi'
    ELSE false
  END;
  IF NOT v_hop_le THEN
    RAISE EXCEPTION 'Vai trò % không được chuyển đơn từ % sang %', current_user, OLD.trang_thai, NEW.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  -- Trúng tuyển phải có quyết định tuyển dụng của trưởng bộ phận đứng tên, có lý do (0012) — đi qua bảng
  -- quyet_dinh_tuyen_dung chứ không chỉ một cú bấm đổi trạng thái.
  -- IF lồng nhau, không viết "A AND NOT EXISTS (…)": câu truy vấn con được kiểm quyền ngay khi lập kế hoạch, kể cả khi
  -- A sai — dịch vụ AI (không có quyền đọc bảng quyết định) sẽ hỏng ở mọi lần đổi trạng thái.
  IF NEW.trang_thai = 'trung_tuyen' THEN
    IF NOT EXISTS (SELECT 1 FROM tuyen_dung.quyet_dinh_tuyen_dung q
                    WHERE q.don_id = NEW.don_id AND q.ket_qua = 'trung_tuyen') THEN
      RAISE EXCEPTION 'Đơn chỉ sang trúng tuyển khi đã có quyết định tuyển dụng' USING ERRCODE = 'check_violation';
    END IF;
  END IF;
  RETURN NEW;
END $$;
"""

MUC_9 = r"""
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

CREATE TRIGGER trg_kiem_tra_quyet_dinh
  BEFORE INSERT ON tuyen_dung.quyet_dinh_tuyen_dung
  FOR EACH ROW EXECUTE FUNCTION tuyen_dung.kiem_tra_quyet_dinh();
"""

KET_QUA = r"""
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
"""

MUC_13 = r"""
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
"""

VIEW = r"""
-- Cả ba view đặt security_invoker: chuyên viên / trưởng bộ phận chỉ thấy số của tin trong phạm vi mình (RLS của bảng
-- gốc), quản trị viên thấy hết. Chỉ có số đếm theo tin / kênh — không một dòng nào mang tên hay mã ứng viên.
-- Mốc "vào phỏng vấn" đọc từ don_ung_tuyen.ngay_vao_phong_van, không từ trạng thái hiện tại: đơn phỏng vấn xong rồi
-- không trúng tuyển vẫn phải được đếm ở bước phỏng vấn của phễu.

-- Phễu theo tin: nộp → AI chấm xong → vào phỏng vấn → phỏng vấn xong → trúng tuyển; thời gian tuyển tính từ ngày
-- đăng tin tới ngày có quyết định trúng tuyển.
CREATE VIEW tuyen_dung.v_pheu_tuyen_dung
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

COMMENT ON VIEW tuyen_dung.v_pheu_tuyen_dung IS
  'Phễu tuyển dụng theo tin: nộp, AI chấm xong, vào phỏng vấn, phỏng vấn xong, trúng tuyển; số ngày tuyển trung bình';

-- Hiệu quả theo kênh (trang công ty, TopCV, LinkedIn…): mỗi tin × kênh một dòng, API cộng lại theo kênh. Cột
-- nguon_ung_tuyen chỉ dùng để đo kênh ở đây — không đi vào view khuyết danh hay đặc trưng chấm điểm.
CREATE VIEW tuyen_dung.v_bao_cao_nguon
WITH (security_invoker = true) AS
SELECT d.vi_tri_id,
       vt.phong_ban_id,
       d.nguon_ung_tuyen,
       count(*)                                                          AS so_ho_so,
       count(*) FILTER (WHERE d.nguoi_nhap_id IS NOT NULL)               AS so_nhap_ho,
       count(*) FILTER (WHERE d.ngay_vao_phong_van IS NOT NULL)          AS so_vao_phong_van,
       count(qd.quyet_dinh_id) FILTER (WHERE qd.ket_qua = 'trung_tuyen') AS so_trung_tuyen
  FROM tuyen_dung.don_ung_tuyen d
  JOIN tuyen_dung.vi_tri_tuyen_dung vt ON vt.vi_tri_id = d.vi_tri_id
  LEFT JOIN tuyen_dung.quyet_dinh_tuyen_dung qd ON qd.don_id = d.don_id
 GROUP BY d.vi_tri_id, vt.phong_ban_id, d.nguon_ung_tuyen;

COMMENT ON VIEW tuyen_dung.v_bao_cao_nguon IS
  'Số hồ sơ, số vào phỏng vấn, số trúng tuyển theo tin và kênh ứng tuyển';

-- AI so với người, trên dữ liệu thật của công ty (cổng thăng cấp, mục 6.5): K = số đơn người chọn mời phỏng vấn;
-- mỗi nguồn chấm có bao nhiêu đơn được mời nằm trong K hạng đầu của nó, và đơn được mời / trúng tuyển đứng hạng mấy.
-- Thứ hạng là của lần chấm mới nhất. Mỗi nguồn một lần JOIN, có điều kiện nguon_cham (không thì số dòng nhân đôi).
CREATE VIEW tuyen_dung.v_ai_so_voi_nguoi
WITH (security_invoker = true) AS
WITH don AS (
  SELECT d.vi_tri_id,
         d.ngay_vao_phong_van IS NOT NULL                 AS duoc_moi,
         coalesce(qd.ket_qua = 'trung_tuyen', false)      AS trung_tuyen,
         ct.thu_hang                                      AS hang_cong_thuc,
         mh.thu_hang                                      AS hang_mo_hinh,
         count(*) FILTER (WHERE d.ngay_vao_phong_van IS NOT NULL) OVER (PARTITION BY d.vi_tri_id) AS k
    FROM tuyen_dung.don_ung_tuyen d
    LEFT JOIN tuyen_dung.ket_qua_cham_diem ct
           ON ct.don_id = d.don_id AND ct.la_ban_moi_nhat AND ct.nguon_cham = 'cong_thuc'
    LEFT JOIN tuyen_dung.ket_qua_cham_diem mh
           ON mh.don_id = d.don_id AND mh.la_ban_moi_nhat AND mh.nguon_cham = 'mo_hinh'
    LEFT JOIN tuyen_dung.quyet_dinh_tuyen_dung qd ON qd.don_id = d.don_id
)
SELECT vi_tri_id,
       count(*) FILTER (WHERE hang_cong_thuc IS NOT NULL)                   AS so_da_cham,
       count(*) FILTER (WHERE hang_mo_hinh IS NOT NULL)                     AS so_mo_hinh_da_cham,
       count(*) FILTER (WHERE duoc_moi)                                     AS so_duoc_moi,
       count(*) FILTER (WHERE duoc_moi AND hang_cong_thuc <= k)             AS cong_thuc_trung_lua_chon,
       count(*) FILTER (WHERE duoc_moi AND hang_mo_hinh <= k)               AS mo_hinh_trung_lua_chon,
       round(avg(hang_cong_thuc) FILTER (WHERE duoc_moi), 1)                AS hang_tb_duoc_moi_cong_thuc,
       round(avg(hang_mo_hinh) FILTER (WHERE duoc_moi), 1)                  AS hang_tb_duoc_moi_mo_hinh,
       count(*) FILTER (WHERE trung_tuyen)                                  AS so_trung_tuyen,
       round(avg(hang_cong_thuc) FILTER (WHERE trung_tuyen), 1)             AS hang_tb_trung_tuyen_cong_thuc,
       round(avg(hang_mo_hinh) FILTER (WHERE trung_tuyen), 1)               AS hang_tb_trung_tuyen_mo_hinh
  FROM don
 GROUP BY vi_tri_id;

COMMENT ON VIEW tuyen_dung.v_ai_so_voi_nguoi IS
  'Đơn người mời phỏng vấn / tuyển nằm ở hạng nào theo công thức và theo mô hình — số liệu cho cổng thăng cấp';
"""

DON_CU = r"""
CREATE OR REPLACE FUNCTION tuyen_dung.kiem_tra_trang_thai_don()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO 'tuyen_dung', 'pg_catalog'
AS $function$
DECLARE
  v_canh text;
  v_dang_xu_ly text[] := ARRAY['moi_nop', 'dang_sang_loc', 'da_cham_diem', 'can_kiem_tra_tay',
                               'vao_vong_phong_van', 'da_phong_van'];
  v_chuyen_vien text[] := ARRAY['da_cham_diem>vao_vong_phong_van', 'da_cham_diem>khong_trung_tuyen',
                                'can_kiem_tra_tay>dang_sang_loc', 'vao_vong_phong_van>da_phong_van',
                                'vao_vong_phong_van>khong_phan_hoi', 'da_phong_van>khong_trung_tuyen',
                                'trung_tuyen>ung_vien_tu_choi'];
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
    WHEN 'dis_truong_bo_phan' THEN v_canh = ANY (v_chuyen_vien || 'da_phong_van>trung_tuyen'::text)
    WHEN 'dis_ung_vien' THEN
      (NEW.trang_thai = 'rut_ho_so' AND OLD.trang_thai::text = ANY (v_dang_xu_ly))
      OR v_canh = 'trung_tuyen>ung_vien_tu_choi'
    ELSE false
  END;
  IF NOT v_hop_le THEN
    RAISE EXCEPTION 'Vai trò % không được chuyển đơn từ % sang %', current_user, OLD.trang_thai, NEW.trang_thai
      USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END $function$;
"""

KET_QUA_CU = r"""
CREATE OR REPLACE FUNCTION tuyen_dung.xep_thu_ket_qua(p_don_id uuid)
 RETURNS boolean
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'tuyen_dung', 'core', 'pg_catalog'
AS $function$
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
  RETURN core.xep_thu(d.nguoi_dung_id, v_loai, jsonb_build_object('don_id', p_don_id, 'tieu_de', d.tieu_de,
                                                                  'ma_vi_tri', d.ma_vi_tri)) IS NOT NULL;
END $function$;
"""

MUC_6_CU = r"""
CREATE OR REPLACE FUNCTION tuyen_dung.dong_bo_khoang_phong_van()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO 'tuyen_dung', 'pg_catalog'
AS $function$
BEGIN
  SELECT khoang_thoi_gian INTO NEW.khoang_thoi_gian
    FROM tuyen_dung.lich_phong_van WHERE lich_id = NEW.lich_id;
  RETURN NEW;
END $function$;

CREATE OR REPLACE FUNCTION tuyen_dung.doi_gio_phong_van()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO 'tuyen_dung', 'pg_catalog'
AS $function$
BEGIN
  UPDATE tuyen_dung.nguoi_phong_van
     SET khoang_thoi_gian = NEW.khoang_thoi_gian
   WHERE lich_id = NEW.lich_id;
  RETURN NULL;
END $function$;
"""

HAM_MOI = "tuyen_dung.kiem_tra_trang_thai_lich(), tuyen_dung.kiem_tra_phieu_danh_gia(), tuyen_dung.kiem_tra_quyet_dinh(), tuyen_dung.gio_viet(timestamptz), tuyen_dung.du_lieu_thu_lich(tuyen_dung.lich_phong_van), tuyen_dung.bao_tin_lich(), tuyen_dung.bao_bo_phan_cong(), tuyen_dung.nhac_quyet_dinh(), tuyen_dung.dat_moc_don(), tuyen_dung.nguoi_phong_van_duoc_chon(uuid), core.ten_nhan_vien(uuid[])"

# Lần đầu đơn sang vao_vong_phong_van theo nhật ký hoạt động (trigger trg_nhat_ky_don ghi từ 0001); đơn nào nhật ký
# đã dọn mà trạng thái cho thấy từng vào phỏng vấn thì lấy ngày cập nhật cuối.
DIEN_MOC = r"""
UPDATE tuyen_dung.don_ung_tuyen d
   SET ngay_vao_phong_van = coalesce(
         (SELECT min(nk.thoi_diem) FROM audit.nhat_ky_hoat_dong nk
           WHERE nk.doi_tuong = 'tuyen_dung.don_ung_tuyen' AND nk.doi_tuong_id = d.don_id::text
             AND nk.du_lieu_moi ->> 'trang_thai' = 'vao_vong_phong_van'),
         CASE WHEN d.trang_thai IN ('vao_vong_phong_van', 'da_phong_van', 'trung_tuyen', 'ung_vien_tu_choi',
                                    'khong_phan_hoi') THEN d.ngay_cap_nhat END)
"""


def upgrade() -> None:
    op.execute("SET ROLE dis_owner")
    for nhan in ("moi_phong_van", "phan_cong_phong_van", "huy_phong_van"):
        op.execute(f"ALTER TYPE core.e_loai_thu ADD VALUE IF NOT EXISTS '{nhan}'")

    op.execute("ALTER TABLE tuyen_dung.lich_phong_van "
               "ADD COLUMN phan_hoi_ung_vien TEXT CHECK (length(phan_hoi_ung_vien) <= 1000), "
               "ADD COLUMN lan_moi SMALLINT DEFAULT 0 NOT NULL CHECK (lan_moi >= 0)")
    op.execute("ALTER TABLE tuyen_dung.lich_phong_van DROP CONSTRAINT lich_phong_van_don_id_vong_phong_van_key")
    op.execute("CREATE UNIQUE INDEX lich_vong_con_hieu_luc_uq ON tuyen_dung.lich_phong_van (don_id, vong_phong_van) "
               "WHERE trang_thai <> 'da_huy'")
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen ADD COLUMN ngay_vao_phong_van TIMESTAMP WITH TIME ZONE")
    op.execute(COT_CMT)
    # Điền mốc mà không sinh dòng nhật ký / đổi ngay_cap_nhat của mọi đơn.
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen DISABLE TRIGGER trg_nhat_ky_don")
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen DISABLE TRIGGER trg_don_ung_tuyen_ngay_cap_nhat")
    op.execute(DIEN_MOC)
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen ENABLE TRIGGER trg_nhat_ky_don")
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen ENABLE TRIGGER trg_don_ung_tuyen_ngay_cap_nhat")

    op.execute(MUC_6)
    op.execute("DROP TRIGGER trg_doi_gio_phong_van ON tuyen_dung.lich_phong_van")
    op.execute(TRIGGER_DOI_GIO)
    op.execute("""UPDATE tuyen_dung.nguoi_phong_van npv SET khoang_thoi_gian = 'empty'
                    FROM tuyen_dung.lich_phong_van l
                   WHERE l.lich_id = npv.lich_id AND l.trang_thai IN ('da_huy', 'hoan_thanh', 'ung_vien_vang')""")
    op.execute(DON)
    op.execute(MUC_9)
    op.execute(KET_QUA)
    op.execute(MUC_13)
    op.execute(VIEW)
    op.execute(f"REVOKE ALL ON FUNCTION {HAM_MOI} FROM PUBLIC")

    # GRANT như 12_phan_quyen.sql (mục 1, 4, 7e).
    op.execute("GRANT UPDATE (phan_hoi_ung_vien) ON tuyen_dung.lich_phong_van TO dis_ung_vien")
    op.execute("REVOKE SELECT ON tuyen_dung.quyet_dinh_tuyen_dung FROM dis_ung_vien")
    op.execute("GRANT SELECT (quyet_dinh_id, don_id, ket_qua, ngay_du_kien_nhan_viec, ung_vien_phan_hoi, "
               "ngay_quyet_dinh) ON tuyen_dung.quyet_dinh_tuyen_dung TO dis_ung_vien")
    op.execute("GRANT UPDATE (da_doc, ngay_doc) ON core.thong_bao TO dis_quan_tri")
    op.execute("GRANT EXECUTE ON FUNCTION tuyen_dung.nguoi_phong_van_duoc_chon(uuid) TO dis_tuyen_dung")
    op.execute("GRANT EXECUTE ON FUNCTION core.ten_nhan_vien(uuid[]) "
               "TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri")
    op.execute("GRANT SELECT ON tuyen_dung.v_pheu_tuyen_dung, tuyen_dung.v_bao_cao_nguon, "
               "tuyen_dung.v_ai_so_voi_nguoi TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri")


def downgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("DROP VIEW tuyen_dung.v_ai_so_voi_nguoi, tuyen_dung.v_bao_cao_nguon, tuyen_dung.v_pheu_tuyen_dung")
    for bang, trg in (("tuyen_dung.lich_phong_van", "trg_trang_thai_lich"),
                      ("tuyen_dung.lich_phong_van", "trg_bao_tin_lich"),
                      ("tuyen_dung.danh_gia_phong_van", "trg_phieu_danh_gia"),
                      ("tuyen_dung.quyet_dinh_tuyen_dung", "trg_kiem_tra_quyet_dinh"),
                      ("tuyen_dung.nguoi_phong_van", "trg_bao_bo_phan_cong"),
                      ("tuyen_dung.don_ung_tuyen", "trg_nhac_quyet_dinh"),
                      ("tuyen_dung.don_ung_tuyen", "trg_moc_don"),
                      ("tuyen_dung.lich_phong_van", "trg_doi_gio_phong_van")):
        op.execute(f"DROP TRIGGER {trg} ON {bang}")
    op.execute(f"DROP FUNCTION {HAM_MOI}")
    op.execute(DON_CU)
    op.execute(KET_QUA_CU)
    op.execute(MUC_6_CU)
    op.execute("CREATE TRIGGER trg_doi_gio_phong_van AFTER UPDATE OF thoi_gian_bat_dau, thoi_luong_phut "
               "ON tuyen_dung.lich_phong_van FOR EACH ROW "
               "WHEN (OLD.khoang_thoi_gian IS DISTINCT FROM NEW.khoang_thoi_gian) "
               "EXECUTE FUNCTION tuyen_dung.doi_gio_phong_van()")
    op.execute("""UPDATE tuyen_dung.nguoi_phong_van npv SET khoang_thoi_gian = l.khoang_thoi_gian
                    FROM tuyen_dung.lich_phong_van l WHERE l.lich_id = npv.lich_id""")
    op.execute("REVOKE UPDATE (phan_hoi_ung_vien) ON tuyen_dung.lich_phong_van FROM dis_ung_vien")
    op.execute("REVOKE SELECT (quyet_dinh_id, don_id, ket_qua, ngay_du_kien_nhan_viec, ung_vien_phan_hoi, "
               "ngay_quyet_dinh) ON tuyen_dung.quyet_dinh_tuyen_dung FROM dis_ung_vien")
    op.execute("GRANT SELECT ON tuyen_dung.quyet_dinh_tuyen_dung TO dis_ung_vien")
    op.execute("REVOKE UPDATE (da_doc, ngay_doc) ON core.thong_bao FROM dis_quan_tri")
    op.execute("ALTER TABLE tuyen_dung.don_ung_tuyen DROP COLUMN ngay_vao_phong_van")
    op.execute("DROP INDEX tuyen_dung.lich_vong_con_hieu_luc_uq")
    # Lịch đã huỷ rồi đặt lại cùng vòng sẽ chặn bước này — hạ cấp chỉ dùng trên bản thử.
    op.execute("ALTER TABLE tuyen_dung.lich_phong_van ADD CONSTRAINT lich_phong_van_don_id_vong_phong_van_key "
               "UNIQUE (don_id, vong_phong_van)")
    op.execute("ALTER TABLE tuyen_dung.lich_phong_van DROP COLUMN phan_hoi_ung_vien, DROP COLUMN lan_moi")
    op.execute("COMMENT ON COLUMN tuyen_dung.lich_phong_van.ghi_chu IS NULL")
