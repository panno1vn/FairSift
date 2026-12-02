"""Sửa thông tin trích xuất: bản mới đứng tên người sửa, giữ bản AI

Revision ID: 0014
Revises: 0013
Ngày tạo: 2026-11-26

Kế hoạch cải tiến đợt 2, giai đoạn 5 (``docs/ke-hoach-cai-tien-dot-2.md``; UC-04, UC-26).

1. ``ho_so.thong_tin_trich_xuat``: ``nguon_trich_xuat`` (ENUM ``e_nguon_trich_xuat`` đã có — ``ai_trich_xuat``,
   ``ung_vien_sua``, ``chuyen_vien_bo_sung``), ``sua_tu_id`` (bản AI được sửa); bản người sửa phải có ``nguoi_sua_id``.
2. Hàm ``ho_so.sua_trich_xuat(cv_id, jsonb)`` (SECURITY DEFINER): tạo bản trích mới, chép kỹ năng giữ lại + vector
   ngữ nghĩa, đưa đơn đã chấm về ``dang_sang_loc``. Thu lại quyền ghi thẳng vào bản trích của ứng viên (trước đây
   UPDATE / INSERT / DELETE được cả bản AI) và của chuyên viên (``cv_ky_nang``, các cột họ tên / email / tóm tắt).
3. ``v_bang_xep_hang`` thêm cột ``nguon_thong_tin`` ở cuối.
4. Có pgvector: ``dis_owner`` được đọc / ghi ``ho_so.vector_ho_so`` (chính sách ``vector_ho_so_ban_sua``) để hàm chép
   vector — phát hiện khi chạy kịch bản đầu-cuối trên stack Docker (database thử trên máy không cài pgvector).

SQL chép nguyên văn từ ``db/sql`` lúc viết migration. Phép thử phân quyền 30.
"""
from __future__ import annotations

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

HAM = r"""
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
"""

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
       d.ngay_nop,
       -- Thêm ở 0009 / 0010, đặt cuối để CREATE OR REPLACE VIEW nâng được mà không phải xoá view.
       d.nguon_ung_tuyen,
       d.nguoi_nhap_id IS NOT NULL AS nhap_ho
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


def upgrade() -> None:
    op.execute("SET ROLE dis_owner")
    op.execute("""ALTER TABLE ho_so.thong_tin_trich_xuat
                    ADD COLUMN nguon_trich_xuat ho_so.e_nguon_trich_xuat DEFAULT 'ai_trich_xuat' NOT NULL,
                    ADD COLUMN sua_tu_id uuid REFERENCES ho_so.thong_tin_trich_xuat (trich_xuat_id) ON DELETE SET NULL,
                    ADD CONSTRAINT trich_xuat_ban_sua_ck
                        CHECK (nguon_trich_xuat = 'ai_trich_xuat' OR nguoi_sua_id IS NOT NULL)""")
    op.execute("CREATE INDEX trich_xuat_sua_tu_idx ON ho_so.thong_tin_trich_xuat (sua_tu_id) "
               "WHERE sua_tu_id IS NOT NULL")
    op.execute("COMMENT ON COLUMN ho_so.thong_tin_trich_xuat.nguon_trich_xuat IS "
               "'Ai làm ra bản này: bộ trích, ứng viên tự sửa, hay chuyên viên bổ sung'")
    op.execute("COMMENT ON COLUMN ho_so.thong_tin_trich_xuat.sua_tu_id IS "
               "'Bản được sửa (bản AI đọc); NULL nếu là bản AI hoặc người nhập khi AI không đọc được CV'")
    op.execute("COMMENT ON COLUMN ho_so.thong_tin_trich_xuat.du_lieu_tho IS "
               "'Bản JSON thô mô hình trả về, giữ lại để đối chiếu khi có khiếu nại; bản người sửa thì là "
               "bản của AI với số năm / bậc học người khai đè lên, kèm khoá nguoi_sua'")
    op.execute(HAM)
    op.execute("REVOKE ALL ON FUNCTION ho_so.sua_trich_xuat(uuid, jsonb) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION ho_so.sua_trich_xuat(uuid, jsonb) TO dis_ung_vien, dis_tuyen_dung")
    # Không sửa đè bản AI nữa: mọi lần sửa đi qua hàm trên.
    op.execute("REVOKE UPDATE ON ho_so.thong_tin_trich_xuat FROM dis_ung_vien")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON ho_so.hoc_van, ho_so.kinh_nghiem, ho_so.cv_ky_nang, "
               "ho_so.ngoai_ngu_cv FROM dis_ung_vien")
    op.execute("REVOKE UPDATE (ho_ten_tren_cv, email_lien_he, dien_thoai, tom_tat) "
               "ON ho_so.thong_tin_trich_xuat FROM dis_tuyen_dung")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON ho_so.cv_ky_nang FROM dis_tuyen_dung")
    op.execute(V_BANG_XEP_HANG_MOI)
    # Máy có pgvector: bảng vector do superuser tạo (15_pgvector_tuy_chon.sql) — hàm trên (chủ dis_owner) cần quyền
    # chép vector. Quyền trên bảng của superuser chỉ superuser cấp được (như 0013: RESET ROLE rồi trả về dis_owner).
    op.execute("RESET ROLE")
    op.execute("""DO $$ BEGIN
      IF to_regclass('ho_so.vector_ho_so') IS NOT NULL THEN
        GRANT SELECT, INSERT ON ho_so.vector_ho_so TO dis_owner;
        CREATE POLICY vector_ho_so_ban_sua ON ho_so.vector_ho_so FOR ALL TO dis_owner USING (true) WITH CHECK (true);
      END IF;
    END $$""")
    op.execute("SET ROLE dis_owner")


def downgrade() -> None:
    op.execute("RESET ROLE")
    op.execute("""DO $$ BEGIN
      IF to_regclass('ho_so.vector_ho_so') IS NOT NULL THEN
        DROP POLICY IF EXISTS vector_ho_so_ban_sua ON ho_so.vector_ho_so;
        REVOKE SELECT, INSERT ON ho_so.vector_ho_so FROM dis_owner;
      END IF;
    END $$""")
    op.execute("SET ROLE dis_owner")
    op.execute("""DO $$ DECLARE n int; BEGIN
      SELECT count(*) INTO n FROM ho_so.thong_tin_trich_xuat WHERE nguon_trich_xuat <> 'ai_trich_xuat';
      IF n > 0 THEN
        RAISE EXCEPTION 'Còn % bản trích do người sửa — hạ xuống 0013 sẽ mất nguồn của chúng', n;
      END IF;
    END $$""")
    # CREATE OR REPLACE VIEW không bỏ được cột → xoá rồi tạo lại, cấp lại quyền như 12_phan_quyen.sql.
    op.execute("DROP VIEW tuyen_dung.v_bang_xep_hang")
    op.execute(V_BANG_XEP_HANG_CU)
    op.execute("GRANT SELECT ON tuyen_dung.v_bang_xep_hang TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri")
    op.execute("DROP FUNCTION ho_so.sua_trich_xuat(uuid, jsonb)")
    op.execute("GRANT UPDATE (ho_ten_tren_cv, email_lien_he, dien_thoai, tom_tat, nguoi_sua_id, ngay_sua) "
               "ON ho_so.thong_tin_trich_xuat TO dis_ung_vien")
    op.execute("GRANT INSERT, UPDATE, DELETE ON ho_so.hoc_van, ho_so.kinh_nghiem, ho_so.cv_ky_nang, "
               "ho_so.ngoai_ngu_cv TO dis_ung_vien")
    op.execute("GRANT UPDATE (ho_ten_tren_cv, email_lien_he, dien_thoai, tom_tat) "
               "ON ho_so.thong_tin_trich_xuat TO dis_tuyen_dung")
    op.execute("GRANT INSERT, UPDATE, DELETE ON ho_so.cv_ky_nang TO dis_tuyen_dung")
    op.execute("COMMENT ON COLUMN ho_so.thong_tin_trich_xuat.du_lieu_tho IS "
               "'Bản JSON thô mô hình trả về, giữ lại để đối chiếu khi có khiếu nại'")
    op.execute("DROP INDEX ho_so.trich_xuat_sua_tu_idx")
    op.execute("""ALTER TABLE ho_so.thong_tin_trich_xuat
                    DROP CONSTRAINT trich_xuat_ban_sua_ck,
                    DROP COLUMN sua_tu_id,
                    DROP COLUMN nguon_trich_xuat""")
