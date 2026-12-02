-- =====================================================================
-- tests/kiem_thu_rls.sql — Kiểm thử phân quyền
--
-- Chạy sau khi đã nạp dữ liệu mẫu (./db/install.sh --co-du-lieu-mau):
--   psql -v ON_ERROR_STOP=1 -d sang_loc_cv -f db/tests/kiem_thu_rls.sql
--
-- 37 phép thử. Mỗi phép thử mô phỏng đúng cách ứng dụng thật kết nối:
--   SET LOCAL ROLE <role nghiệp vụ>;
--   SET LOCAL app.nguoi_dung_id = '<uuid người đăng nhập>';
-- Sai một phép thử là script dừng ngay và báo lỗi.
-- =====================================================================
\set ON_ERROR_STOP on
\pset pager off

-- Lấy sẵn id của các tài khoản mẫu.
SELECT nguoi_dung_id AS id_ha      FROM core.nguoi_dung WHERE email = 'ha.pham@email.vn' \gset
SELECT nguoi_dung_id AS id_nam     FROM core.nguoi_dung WHERE email = 'nam.do@email.vn' \gset
SELECT nguoi_dung_id AS id_cv      FROM core.nguoi_dung WHERE email = 'cvtuyendung@congty.vn' \gset
SELECT nguoi_dung_id AS id_truong  FROM core.nguoi_dung WHERE email = 'truongbp.cntt@congty.vn' \gset
SELECT nguoi_dung_id AS id_qt      FROM core.nguoi_dung WHERE email = 'quantri@congty.vn' \gset

-- Thêm dữ liệu phục vụ phép thử: một tin còn ở trạng thái nháp và một tin
-- của phòng Kinh doanh (ngoài phạm vi của chuyên viên tuyển dụng CNTT).
SET ROLE dis_owner;
INSERT INTO tuyen_dung.vi_tri_tuyen_dung
  (ma_vi_tri, tieu_de, phong_ban_id, mo_ta_cong_viec, nguoi_tao_id, trang_thai)
SELECT 'CNTT-2026-002', 'Kỹ sư DevOps (bản nháp)', pb.phong_ban_id,
       'Tin chưa gửi duyệt', :'id_cv', 'nhap'
  FROM core.phong_ban pb WHERE pb.ma_phong_ban = 'CNTT';
INSERT INTO tuyen_dung.vi_tri_tuyen_dung
  (ma_vi_tri, tieu_de, phong_ban_id, mo_ta_cong_viec, nguoi_tao_id, nguoi_duyet_id,
   trang_thai, ngay_duyet, ngay_dang)
SELECT 'KD-2026-001', 'Nhân viên Kinh doanh', pb.phong_ban_id,
       'Tin của phòng khác', :'id_cv', :'id_truong', 'dang_dang', now(), now()
  FROM core.phong_ban pb WHERE pb.ma_phong_ban = 'KINH_DOANH';
RESET ROLE;

\echo '--- 1. Ứng viên chỉ thấy đơn của chính mình'
BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.don_ung_tuyen;
    IF n <> 1 THEN RAISE EXCEPTION 'Hà phải thấy đúng 1 đơn, thực tế %', n; END IF;
  END $$;
COMMIT;

BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_nam';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.don_ung_tuyen;
    IF n <> 0 THEN RAISE EXCEPTION 'Nam chưa nộp đơn nào, phải thấy 0, thực tế %', n; END IF;
    SELECT count(*) INTO n FROM tuyen_dung.ket_qua_cham_diem;
    IF n <> 0 THEN RAISE EXCEPTION 'Nam không được xem điểm của người khác, thực tế %', n; END IF;
  END $$;
COMMIT;

\echo '--- 2. Ứng viên chỉ đọc được tài khoản của chính mình'
BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM core.nguoi_dung;
    IF n <> 1 THEN RAISE EXCEPTION 'Ứng viên phải chỉ thấy 1 tài khoản, thực tế %', n; END IF;
  END $$;
COMMIT;

\echo '--- 3. Ứng viên không thấy tin nháp, chỉ thấy tin đang đăng'
BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  DECLARE n int; n_nhap int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.vi_tri_tuyen_dung;
    SELECT count(*) INTO n_nhap FROM tuyen_dung.vi_tri_tuyen_dung WHERE trang_thai <> 'dang_dang';
    IF n_nhap <> 0 THEN RAISE EXCEPTION 'Tin chưa duyệt bị lộ ra cổng ứng viên'; END IF;
    IF n <> 2 THEN RAISE EXCEPTION 'Phải thấy 2 tin đang đăng, thực tế %', n; END IF;
  END $$;
COMMIT;

\echo '--- 4. Chuyên viên tuyển dụng chỉ thấy vị trí trong phạm vi phòng ban của mình'
BEGIN;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.vi_tri_tuyen_dung;
    IF n <> 2 THEN
      RAISE EXCEPTION 'Chuyên viên CNTT phải thấy 2 tin của phòng CNTT, thực tế %', n;
    END IF;
    SELECT count(*) INTO n FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'KD-2026-001';
    IF n <> 0 THEN RAISE EXCEPTION 'Chuyên viên CNTT không được thấy tin phòng Kinh doanh'; END IF;
  END $$;
COMMIT;

\echo '--- 5. Chuyên viên tuyển dụng không sửa được điểm do AI chấm'
BEGIN;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    EXECUTE 'UPDATE tuyen_dung.ket_qua_cham_diem SET diem_tong = 100';
    RAISE EXCEPTION 'LỖI: chuyên viên sửa được điểm — phân quyền sai';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: bị chặn đúng như mong đợi';
  END $$;
ROLLBACK;

\echo '--- 6. Dịch vụ AI không đọc được bảng tài khoản'
BEGIN;
  SET LOCAL ROLE dis_dich_vu_ai;
  DO $$
  BEGIN
    EXECUTE 'SELECT ho_ten FROM core.nguoi_dung LIMIT 1';
    RAISE EXCEPTION 'LỖI: dịch vụ AI đọc được họ tên người dùng';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: bị chặn đúng như mong đợi';
  END $$;
ROLLBACK;

\echo '--- 7. Dịch vụ AI không đọc được họ tên trên CV, chỉ thấy hồ sơ khuyết danh'
BEGIN;
  SET LOCAL ROLE dis_dich_vu_ai;
  DO $$
  BEGIN
    EXECUTE 'SELECT ho_ten_tren_cv FROM ho_so.thong_tin_trich_xuat LIMIT 1';
    RAISE EXCEPTION 'LỖI: dịch vụ AI đọc được họ tên trên CV';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: cột họ tên bị chặn';
  END $$;
  -- Phải đọc được THẬT SỰ TỪNG CỘT, không chỉ count(*): count(*) không tính
  -- biểu thức trong danh sách chọn nên từng bỏ lọt lỗi thiếu quyền ở hàm
  -- ho_so.so_thang_kinh_nghiem() mà view này gọi bên trong.
  DO $$
  DECLARE r record; n int := 0;
  BEGIN
    FOR r IN SELECT trich_xuat_id, so_nam_kinh_nghiem, bac_hoc_cao_nhat,
                    cac_chuyen_nganh, cac_ky_nang, do_tin_cay
               FROM ho_so.v_ho_so_khuyet_danh
    LOOP
      n := n + 1;
      IF r.so_nam_kinh_nghiem IS NULL THEN
        RAISE EXCEPTION 'Cột so_nam_kinh_nghiem rỗng — hàm tính số tháng không chạy được';
      END IF;
    END LOOP;
    IF n < 1 THEN RAISE EXCEPTION 'Dịch vụ AI phải đọc được hồ sơ khuyết danh'; END IF;
    RAISE NOTICE '   OK: đọc được % hồ sơ khuyết danh, đủ cột', n;
  END $$;
COMMIT;

\echo '--- 8. Không ai sửa hoặc xoá được nhật ký hoạt động'
BEGIN;
  SET LOCAL ROLE dis_quan_tri;
  SET LOCAL app.nguoi_dung_id = :'id_qt';
  DO $$
  BEGIN
    EXECUTE 'DELETE FROM audit.nhat_ky_hoat_dong';
    RAISE EXCEPTION 'LỖI: xoá được nhật ký';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: nhật ký chỉ ghi thêm, không sửa không xoá';
  END $$;
ROLLBACK;

\echo '--- 9. Tổng trọng số tiêu chí phải bằng 100%'
BEGIN;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE v_vi_tri uuid;
  BEGIN
    SELECT vi_tri_id INTO v_vi_tri FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'CNTT-2026-001';
    BEGIN
      UPDATE tuyen_dung.tieu_chi_sang_loc SET trong_so = 0.5000
       WHERE vi_tri_id = v_vi_tri AND loai_tieu_chi = 'kinh_nghiem';
      -- Ràng buộc là DEFERRED nên chỉ nổ khi kết thúc khối; ép kiểm tra ngay:
      SET CONSTRAINTS ALL IMMEDIATE;
      RAISE EXCEPTION 'LỖI: nhận tổng trọng số khác 100%%';
    EXCEPTION WHEN check_violation THEN
      RAISE NOTICE '   OK: bị chặn đúng như mong đợi';
    END;
  END $$;
ROLLBACK;

\echo '--- 10. Một người phỏng vấn không nhận hai cuộc trùng giờ'
BEGIN;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE v_don uuid; v_l1 uuid; v_l2 uuid;
  BEGIN
    SELECT don_id INTO v_don FROM tuyen_dung.don_ung_tuyen LIMIT 1;
    INSERT INTO tuyen_dung.lich_phong_van
      (don_id, vong_phong_van, thoi_gian_bat_dau, thoi_luong_phut, hinh_thuc,
       dia_diem_hoac_link, nguoi_tao_id)
    VALUES (v_don, 1, now() + interval '3 days', 60, 'truc_tiep', 'Phòng họp A',
            (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'cvtuyendung@congty.vn'))
    RETURNING lich_id INTO v_l1;
    INSERT INTO tuyen_dung.lich_phong_van
      (don_id, vong_phong_van, thoi_gian_bat_dau, thoi_luong_phut, hinh_thuc,
       dia_diem_hoac_link, nguoi_tao_id)
    VALUES (v_don, 2, now() + interval '3 days' + interval '30 minutes', 60, 'truc_tiep',
            'Phòng họp B',
            (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'cvtuyendung@congty.vn'))
    RETURNING lich_id INTO v_l2;

    INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id, khoang_thoi_gian)
    VALUES (v_l1, (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'truongbp.cntt@congty.vn'),
            'empty'::tstzrange);
    BEGIN
      INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id, khoang_thoi_gian)
      VALUES (v_l2, (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'truongbp.cntt@congty.vn'),
              'empty'::tstzrange);
      RAISE EXCEPTION 'LỖI: xếp được hai cuộc phỏng vấn trùng giờ';
    EXCEPTION WHEN exclusion_violation THEN
      RAISE NOTICE '   OK: bị chặn đúng như mong đợi';
    END;
  END $$;
ROLLBACK;

\echo '--- 11. Trigger ghi nhật ký có chạy'
BEGIN;
  SET LOCAL ROLE dis_quan_tri;
  SET LOCAL app.nguoi_dung_id = :'id_qt';
  DO $$
  DECLARE n_truoc int; n_sau int; v_id uuid;
  BEGIN
    SELECT count(*) INTO n_truoc FROM audit.nhat_ky_hoat_dong;
    SELECT nguoi_dung_id INTO v_id FROM core.nguoi_dung WHERE email = 'nam.do@email.vn';
    UPDATE core.nguoi_dung SET trang_thai = 'tam_khoa' WHERE nguoi_dung_id = v_id;
    SELECT count(*) INTO n_sau FROM audit.nhat_ky_hoat_dong;
    IF n_sau <= n_truoc THEN RAISE EXCEPTION 'Không ghi được nhật ký khi khoá tài khoản'; END IF;
    IF EXISTS (SELECT 1 FROM audit.nhat_ky_hoat_dong
                WHERE du_lieu_moi ? 'mat_khau_hash') THEN
      RAISE EXCEPTION 'LỖI: nhật ký chép cả mã băm mật khẩu';
    END IF;
  END $$;
ROLLBACK;

\echo '--- 12. Bảng xếp hạng trả về đúng dữ liệu cho chuyên viên tuyển dụng'
BEGIN;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  SELECT ung_vien, diem_tong, thu_hang, nhan_hien_thi, so_ky_nang_khop, so_ky_nang_thieu
    FROM tuyen_dung.v_bang_xep_hang;
COMMIT;

\echo '--- 13. Role đăng nhập dis_app tự nó không có quyền gì, phải SET ROLE mới làm được'
BEGIN;
  SET LOCAL ROLE dis_app;
  DO $$
  BEGIN
    EXECUTE 'SELECT count(*) FROM core.nguoi_dung';
    RAISE EXCEPTION 'LỖI: dis_app đọc được dữ liệu mà không cần SET ROLE — '
                    'membership đang để INHERIT, toàn bộ phân quyền mất tác dụng';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: dis_app trắng quyền cho tới khi SET ROLE';
  END $$;
ROLLBACK;

-- Kiểm tra tận gốc: cờ inherit_option của từng membership phải bằng false.
DO $$
DECLARE n int;
BEGIN
  SELECT count(*) INTO n
    FROM pg_auth_members m
    JOIN pg_roles r ON r.oid = m.member
   WHERE r.rolname = 'dis_app' AND m.inherit_option;
  IF n > 0 THEN
    RAISE EXCEPTION 'LỖI: % membership của dis_app vẫn đang để INHERIT. '
                    'Chạy lại db/sql/00_cum_role.sql để cấp lại WITH INHERIT FALSE.', n;
  END IF;
  RAISE NOTICE '   OK: toàn bộ membership của dis_app đều INHERIT FALSE';
END $$;

\echo '--- 14. Đặc trưng cho mô hình chỉ đọc qua hồ sơ khuyết danh'
-- Viết TRƯỚC hàm tuyen_dung.dac_trung_xep_hang() (mục 9 của báo cáo): nếu hàm đọc
-- bảng gốc thì mô hình học được tuổi, giới tính và toàn bộ bảo đảm của RLS mất
-- hiệu lực trong im lặng — không phép thử nào khác bắt được lỗi này.
DO $$
DECLARE
  f regprocedure := 'tuyen_dung.dac_trung_xep_hang(uuid)'::regprocedure;
  bang text;
  cot text;
BEGIN
  -- a. Chạy bằng quyền người gọi; SECURITY DEFINER sẽ là đường vòng qua GRANT.
  IF (SELECT prosecdef FROM pg_proc WHERE oid = f) THEN
    RAISE EXCEPTION 'LỖI: dac_trung_xep_hang là SECURITY DEFINER';
  END IF;
  -- b. Thân hàm viết kiểu BEGIN ATOMIC nên PostgreSQL ghi phụ thuộc vào pg_depend:
  --    không được tham chiếu bảng nào chứa danh tính hoặc chi tiết lý lịch.
  SELECT string_agg(DISTINCT n.nspname || '.' || c.relname, ', ') INTO bang
    FROM pg_depend d
    JOIN pg_class c ON c.oid = d.refobjid
    JOIN pg_namespace n ON n.oid = c.relnamespace
   WHERE d.classid = 'pg_proc'::regclass AND d.objid = f
     AND d.refclassid = 'pg_class'::regclass
     AND n.nspname || '.' || c.relname IN
         ('core.nguoi_dung', 'ho_so.ho_so_cv', 'ho_so.thong_tin_trich_xuat',
          'ho_so.kinh_nghiem', 'ho_so.hoc_van', 'ho_so.ngoai_ngu_cv', 'ho_so.cv_ky_nang');
  IF bang IS NOT NULL THEN
    RAISE EXCEPTION 'LỖI: dac_trung_xep_hang đọc thẳng bảng gốc: %', bang;
  END IF;
  -- c. Và phải thật sự đọc qua view khuyết danh.
  IF NOT EXISTS (SELECT 1 FROM pg_depend d
                  WHERE d.classid = 'pg_proc'::regclass AND d.objid = f
                    AND d.refobjid = 'ho_so.v_ho_so_khuyet_danh'::regclass) THEN
    RAISE EXCEPTION 'LỖI: dac_trung_xep_hang không đọc qua ho_so.v_ho_so_khuyet_danh';
  END IF;
  -- d. Không cột kết quả nào mang thông tin nhân khẩu học.
  SELECT string_agg(a, ', ') INTO cot
    FROM pg_proc p, unnest(p.proargnames) a
   WHERE p.oid = f
     AND a ~ '(ho_ten|email|dien_thoai|ngay_sinh|nam_sinh|gioi_tinh|dia_chi|anh|ten_cong_ty|ten_truong)';
  IF cot IS NOT NULL THEN
    RAISE EXCEPTION 'LỖI: kết quả có cột nhân khẩu học: %', cot;
  END IF;
  RAISE NOTICE '   OK: SECURITY INVOKER, chỉ phụ thuộc view khuyết danh, không cột nhân khẩu học';
END $$;
BEGIN;
  SET LOCAL ROLE dis_dich_vu_ai;
  -- e. Dịch vụ AI gọi được và đọc được TỪNG CỘT (xem lý do ở phép thử 7).
  DO $$
  DECLARE r record; n int := 0; v uuid;
  BEGIN
    SELECT vi_tri_id INTO v FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'CNTT-2026-001';
    FOR r IN SELECT * FROM tuyen_dung.dac_trung_xep_hang(v) LOOP
      n := n + 1;
      IF r.kn_yc_bb IS NULL OR r.ti_le_nam IS NULL OR r.diem_nn IS NULL OR r.bac_cv IS NULL THEN
        RAISE EXCEPTION 'LỖI: đặc trưng rỗng — %', row_to_json(r);
      END IF;
    END LOOP;
    IF n < 1 THEN RAISE EXCEPTION 'Dịch vụ AI phải lấy được đặc trưng của vị trí mẫu'; END IF;
    RAISE NOTICE '   OK: dịch vụ AI lấy được đặc trưng của % đơn', n;
  END $$;
  -- f. Ngoại ngữ chỉ đến qua view, không đọc thẳng được.
  DO $$
  BEGIN
    EXECUTE 'SELECT ten_chung_chi FROM ho_so.ngoai_ngu_cv LIMIT 1';
    RAISE EXCEPTION 'LỖI: dịch vụ AI đọc thẳng được bảng ngoai_ngu_cv';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: bảng ngoai_ngu_cv bị chặn, điểm ngoại ngữ chỉ đến qua view';
  END $$;
COMMIT;

\echo '--- 15. Ứng viên chỉ thấy kỹ năng khớp / còn thiếu, không thấy điểm hay thứ hạng'
-- Điểm và thứ hạng là đề xuất cho chuyên viên, không phải kết quả gửi ứng viên
-- (mục 6.6). Chặn ở tầng CSDL, không chỉ ẩn trên giao diện.
BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  DECLARE cot text; n int := 0; r record;
  BEGIN
    FOREACH cot IN ARRAY ARRAY['diem_tong', 'diem_ky_nang', 'thu_hang', 'giai_thich', 'ly_do_khong_dat'] LOOP
      BEGIN
        EXECUTE format('SELECT %I FROM tuyen_dung.ket_qua_cham_diem LIMIT 1', cot);
        RAISE EXCEPTION 'LỖI: ứng viên đọc được cột %', cot;
      EXCEPTION WHEN insufficient_privilege THEN NULL;
      END;
    END LOOP;
    BEGIN
      EXECUTE 'SELECT diem_dong_gop FROM tuyen_dung.chi_tiet_diem_ky_nang LIMIT 1';
      RAISE EXCEPTION 'LỖI: ứng viên đọc được điểm đóng góp từng kỹ năng';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      EXECUTE 'SELECT 1 FROM tuyen_dung.v_bang_xep_hang LIMIT 1';
      RAISE EXCEPTION 'LỖI: ứng viên đọc được bảng xếp hạng';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    IF EXISTS (SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'tuyen_dung' AND table_name = 'v_ket_qua_cua_toi'
                  AND column_name ~ '(diem|thu_hang|giai_thich)') THEN
      RAISE EXCEPTION 'LỖI: v_ket_qua_cua_toi có cột điểm / thứ hạng';
    END IF;
    FOR r IN SELECT don_id, trang_thai, ky_nang_khop, ky_nang_con_thieu
               FROM tuyen_dung.v_ket_qua_cua_toi LOOP
      n := n + 1;
      IF r.ky_nang_khop IS NULL AND r.ky_nang_con_thieu IS NULL THEN
        RAISE EXCEPTION 'LỖI: đơn đã chấm mà không có danh sách kỹ năng — %', row_to_json(r);
      END IF;
    END LOOP;
    IF n <> 1 THEN RAISE EXCEPTION 'Hà phải thấy đúng 1 đơn, thực tế %', n; END IF;
    RAISE NOTICE '   OK: điểm, thứ hạng, giải thích bị chặn; thấy kỹ năng khớp / thiếu của 1 đơn';
  END $$;
COMMIT;
BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_nam';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.v_ket_qua_cua_toi;
    IF n <> 0 THEN RAISE EXCEPTION 'Nam chưa nộp đơn, phải thấy 0 dòng, thực tế %', n; END IF;
    RAISE NOTICE '   OK: ứng viên khác không thấy kết quả của Hà';
  END $$;
COMMIT;

\echo '--- 16. Ứng viên vẫn đọc được tin mình đã nộp sau khi tin đóng, tin khác thì không'
BEGIN;
  SET LOCAL ROLE dis_owner;
  UPDATE tuyen_dung.vi_tri_tuyen_dung SET trang_thai = 'da_dong' WHERE ma_vi_tri = 'CNTT-2026-001';
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  DECLARE t text; n int;
  BEGIN
    SELECT vi_tri INTO t FROM tuyen_dung.v_ket_qua_cua_toi;
    IF t IS NULL THEN RAISE EXCEPTION 'LỖI: tin đã đóng thì ứng viên mất tên tin trong Hồ sơ của tôi'; END IF;
    SELECT count(*) INTO n FROM tuyen_dung.vi_tri_tuyen_dung WHERE trang_thai = 'da_dong';
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: Hà phải thấy đúng 1 tin đã đóng (tin mình nộp), thực tế %', n; END IF;
    RAISE NOTICE '   OK: Hà vẫn thấy tin đã đóng mà mình đã nộp';
  END $$;
  SET LOCAL app.nguoi_dung_id = :'id_nam';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.vi_tri_tuyen_dung WHERE trang_thai <> 'dang_dang';
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: Nam thấy % tin không đang đăng mà mình không nộp', n; END IF;
    RAISE NOTICE '   OK: ứng viên chưa nộp không thấy tin đã đóng, nháp hay chờ duyệt';
  END $$;
ROLLBACK;

\echo '--- 17. dis_app chỉ tự gọi được hàm xác thực, và hàm xác thực không lộ tài khoản khác'
-- Lúc đăng nhập / đăng ký chưa có danh tính để SET ROLE nên dis_app được gọi thẳng 6 hàm
-- SECURITY DEFINER (04_ham_view_core.sql). Phép thử giữ cho đường này hẹp đúng như thiết kế.
BEGIN;
  SET LOCAL ROLE dis_app;
  DO $$
  DECLARE r record; n int;
  BEGIN
    -- a. Email có thật: thấy đúng tài khoản đó và đúng role của nó, không gì khác.
    SELECT count(*) INTO n FROM core.tai_khoan_dang_nhap('ha.pham@email.vn');
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: tai_khoan_dang_nhap phải trả đúng 1 dòng, thực tế %', n; END IF;
    SELECT * INTO r FROM core.tai_khoan_dang_nhap('HA.PHAM@email.vn');   -- email không phân biệt hoa thường
    IF r.vai_tro <> ARRAY['dis_ung_vien'] THEN
      RAISE EXCEPTION 'LỖI: vai trò của Hà phải là {dis_ung_vien}, thực tế %', r.vai_tro;
    END IF;
    -- b. Email lạ hoặc không phải email: trả rỗng, không báo lỗi.
    SELECT count(*) INTO n FROM core.tai_khoan_dang_nhap('khong.ton.tai@email.vn');
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: email lạ mà vẫn trả dòng'; END IF;
    SELECT count(*) INTO n FROM core.tai_khoan_dang_nhap($q$' OR 1=1 --$q$);
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: chuỗi lạ mà vẫn trả dòng'; END IF;
    -- c. Ngoài 6 hàm đó, dis_app vẫn trắng quyền: không gọi được hàm nghiệp vụ.
    BEGIN
      PERFORM core.quyen_cua(r.nguoi_dung_id);
      RAISE EXCEPTION 'LỖI: dis_app gọi được core.quyen_cua mà không cần SET ROLE';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    RAISE NOTICE '   OK: tra tài khoản theo email, email lạ trả rỗng, hàm khác vẫn bị chặn';
  END $$;
ROLLBACK;

BEGIN;
  SET LOCAL ROLE dis_app;
  DO $$
  DECLARE v_id uuid; v_ma bytea := ext.digest('token-thu-1', 'sha256'); r record; n int;
  BEGIN
    -- d. Đăng ký ứng viên: có tài khoản, có hồ sơ ứng viên, có đúng vai trò ứng viên.
    v_id := core.dang_ky_ung_vien('Lê Thử Nghiệm', 'thu.nghiem@email.vn', 'bam-gia', 'argon2id', true);
    SELECT * INTO r FROM core.tai_khoan_dang_nhap('thu.nghiem@email.vn');
    IF r.nguoi_dung_id <> v_id OR r.vai_tro <> ARRAY['dis_ung_vien'] OR r.trang_thai <> 'dang_hoat_dong' THEN
      RAISE EXCEPTION 'LỖI: đăng ký ra tài khoản sai: %', r;
    END IF;
    BEGIN
      PERFORM core.dang_ky_ung_vien('Lê Thử Hai', 'thu.hai@email.vn', 'bam-gia', 'argon2id', false);
      RAISE EXCEPTION 'LỖI: chưa đồng ý xử lý dữ liệu cá nhân mà vẫn đăng ký được';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    -- e. Phiên xoay vòng: token cũ dùng lại sau khi đã đổi thì mọi phiên bị thu hồi.
    PERFORM core.tao_phien(v_id, v_ma, now() + interval '1 day', '127.0.0.1', 'phép thử');
    SELECT count(*) INTO n FROM core.doi_phien(v_ma, ext.digest('token-thu-2', 'sha256'), now() + interval '1 day');
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: đổi phiên hợp lệ phải trả 1 dòng, thực tế %', n; END IF;
    SELECT count(*) INTO n FROM core.doi_phien(v_ma, ext.digest('token-thu-3', 'sha256'), now() + interval '1 day');
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: token đã thu hồi mà vẫn đổi được phiên'; END IF;
    SELECT count(*) INTO n FROM core.doi_phien(ext.digest('token-thu-2', 'sha256'),
                                               ext.digest('token-thu-4', 'sha256'), now() + interval '1 day');
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: token cũ bị dùng lại mà phiên mới vẫn còn hiệu lực'; END IF;
    -- f. Sai mật khẩu 5 lần liên tiếp thì khoá tạm.
    FOR i IN 1..5 LOOP
      PERFORM core.ghi_dang_nhap(v_id, NULL, false, '127.0.0.1');
    END LOOP;
    SELECT * INTO r FROM core.tai_khoan_dang_nhap('thu.nghiem@email.vn');
    IF r.khoa_den IS NULL OR r.khoa_den <= now() THEN RAISE EXCEPTION 'LỖI: sai 5 lần mà chưa bị khoá'; END IF;
    RAISE NOTICE '   OK: đăng ký đúng vai trò, phiên xoay vòng chặn token dùng lại, sai 5 lần thì khoá';
  END $$;
ROLLBACK;

\echo '--- 18. Hồ sơ khuyết danh dùng kết quả bộ trích khi chưa có dòng chi tiết'
-- Bộ trích (từ điển + regex) chỉ cho một con số năm kinh nghiệm và mã bậc học, không cho
-- tên công ty hay tên trường. Hai con số đó nằm trong du_lieu_tho; mô hình học trên đúng
-- chúng, kể cả phân biệt "không đọc được" (NULL) với "0 năm".
BEGIN;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE v_cv uuid; v_tx uuid; v_pb uuid; r record;
  BEGIN
    SELECT cv_id INTO v_cv FROM ho_so.ho_so_cv WHERE ten_tep = 'CV_DoQuangNam.pdf';
    SELECT phien_ban_id INTO v_pb FROM danh_muc.phien_ban_mo_hinh WHERE ma_phien_ban = 'trich-xuat-v1';
    INSERT INTO ho_so.thong_tin_trich_xuat (cv_id, phien_ban_mo_hinh_id, do_tin_cay, du_lieu_tho)
    VALUES (v_cv, v_pb, 0.9, '{"so_nam_kinh_nghiem": 3.5, "bac_hoc": "thac_si"}')
    RETURNING trich_xuat_id INTO v_tx;
    INSERT INTO ho_so.ngoai_ngu_cv (trich_xuat_id, ngon_ngu_id, ten_chung_chi)
    SELECT v_tx, ngon_ngu_id, 'JLPT N2' FROM danh_muc.ngon_ngu WHERE ma_ngon_ngu = 'ja';
    SELECT * INTO r FROM ho_so.v_ho_so_khuyet_danh WHERE trich_xuat_id = v_tx;
    IF r.so_nam_kinh_nghiem <> 3.5 OR r.bac_hoc_cao_nhat <> 5 THEN
      RAISE EXCEPTION 'LỖI: chưa có dòng chi tiết mà view không lấy số của bộ trích: %', r;
    END IF;
    IF r.diem_ngoai_ngu IS DISTINCT FROM 80 OR NOT r.co_chung_chi THEN
      RAISE EXCEPTION 'LỖI: JLPT N2 (không ghi điểm) phải quy đổi 80, thực tế %', r.diem_ngoai_ngu;
    END IF;
    -- Có dòng kinh_nghiem (người sửa / bổ sung) thì dòng đó thắng.
    INSERT INTO ho_so.kinh_nghiem (trich_xuat_id, cong_ty, chuc_danh, tu_thang, den_thang)
    VALUES (v_tx, 'Công ty A', 'Lập trình viên', DATE '2020-01-01', DATE '2021-01-01');
    SELECT * INTO r FROM ho_so.v_ho_so_khuyet_danh WHERE trich_xuat_id = v_tx;
    IF r.so_nam_kinh_nghiem <> 1.0 THEN
      RAISE EXCEPTION 'LỖI: đã có dòng kinh_nghiem mà view vẫn dùng số của bộ trích: %', r.so_nam_kinh_nghiem;
    END IF;
    -- Không đọc được số năm: NULL chứ không phải 0.
    UPDATE ho_so.thong_tin_trich_xuat SET du_lieu_tho = '{}' WHERE trich_xuat_id = v_tx;
    DELETE FROM ho_so.kinh_nghiem WHERE trich_xuat_id = v_tx;
    SELECT * INTO r FROM ho_so.v_ho_so_khuyet_danh WHERE trich_xuat_id = v_tx;
    IF r.so_nam_kinh_nghiem IS NOT NULL THEN
      RAISE EXCEPTION 'LỖI: không đọc được số năm mà view trả %', r.so_nam_kinh_nghiem;
    END IF;
    RAISE NOTICE '   OK: số năm, bậc học lấy từ bộ trích; dòng chi tiết thắng; JLPT được tính';
  END $$;
ROLLBACK;

\echo '--- 19. Đổi tiêu chí thì đơn đã chấm quay về chờ chấm lại'
-- Trigger cũ khai FOR EACH STATEMENT mà đọc NEW / OLD (luôn NULL ở mức câu lệnh) nên chưa bao giờ
-- đưa đơn nào về chấm lại — không phép thử nào bắt được cho tới phép thử này (0007).
BEGIN;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  UPDATE tuyen_dung.tieu_chi_sang_loc SET mo_ta = 'sửa để thử'
   WHERE tieu_chi_id = (SELECT tc.tieu_chi_id FROM tuyen_dung.tieu_chi_sang_loc tc
                          JOIN tuyen_dung.vi_tri_tuyen_dung vt USING (vi_tri_id)
                         WHERE vt.ma_vi_tri = 'CNTT-2026-001' LIMIT 1);
  DO $$
  DECLARE t text;
  BEGIN
    SELECT d.trang_thai INTO t FROM tuyen_dung.don_ung_tuyen d
      JOIN tuyen_dung.vi_tri_tuyen_dung vt USING (vi_tri_id) WHERE vt.ma_vi_tri = 'CNTT-2026-001';
    IF t <> 'dang_sang_loc' THEN
      RAISE EXCEPTION 'LỖI: đổi tiêu chí mà đơn đã chấm vẫn ở %, không về dang_sang_loc', t;
    END IF;
    RAISE NOTICE '   OK: đổi tiêu chí đưa đơn đã chấm về dang_sang_loc';
  END $$;
ROLLBACK;

\echo '--- 20. Máy trạng thái đơn ở database: không ai đi được mũi tên không có trên Hình 10; loại sau phỏng vấn phải có quyết định'
BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'trung_tuyen';
    RAISE EXCEPTION 'LỖI: ứng viên tự đặt được đơn của mình thành trung_tuyen';
  EXCEPTION WHEN check_violation THEN
    RAISE NOTICE '   OK: ứng viên không tự đặt được trung_tuyen';
  END $$;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'trung_tuyen' WHERE trang_thai = 'da_cham_diem';
    RAISE EXCEPTION 'LỖI: chuyên viên nhảy thẳng da_cham_diem → trung_tuyen';
  EXCEPTION WHEN check_violation THEN
    RAISE NOTICE '   OK: chuyên viên không nhảy cóc sang trung_tuyen';
  END $$;
  UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'vao_vong_phong_van' WHERE trang_thai = 'da_cham_diem';
  -- 0019: kết quả sau phỏng vấn chỉ qua quyết định của trưởng bộ phận — chuyên viên không còn đường tắt, trưởng bộ phận
  -- cũng không đổi thẳng trạng thái khi chưa có dòng quyet_dinh_tuyen_dung.
  UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_phong_van' WHERE trang_thai = 'vao_vong_phong_van';
  DO $$
  BEGIN
    IF NOT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen WHERE trang_thai = 'da_phong_van') THEN
      RAISE EXCEPTION 'LỖI: dữ liệu thử không có đơn đã phỏng vấn trong phạm vi chuyên viên';
    END IF;
    UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'khong_trung_tuyen' WHERE trang_thai = 'da_phong_van';
    RAISE EXCEPTION 'LỖI: chuyên viên loại được ứng viên đã phỏng vấn mà không qua quyết định';
  EXCEPTION WHEN check_violation THEN
    RAISE NOTICE '   OK: chuyên viên không loại được ứng viên đã phỏng vấn — phải qua quyết định của trưởng bộ phận';
  END $$;
  SET LOCAL ROLE dis_truong_bo_phan;
  SET LOCAL app.nguoi_dung_id = :'id_truong';
  DO $$
  BEGIN
    IF NOT EXISTS (SELECT 1 FROM tuyen_dung.don_ung_tuyen WHERE trang_thai = 'da_phong_van') THEN
      RAISE EXCEPTION 'LỖI: dữ liệu thử không có đơn đã phỏng vấn trong phạm vi trưởng bộ phận';
    END IF;
    UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'khong_trung_tuyen' WHERE trang_thai = 'da_phong_van';
    RAISE EXCEPTION 'LỖI: trưởng bộ phận loại thẳng được ứng viên đã phỏng vấn khi chưa có quyết định';
  EXCEPTION WHEN check_violation THEN
    RAISE NOTICE '   OK: trưởng bộ phận không loại thẳng được khi chưa có quyết định tuyển dụng';
  END $$;
  SET LOCAL ROLE dis_owner;
  UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'dang_sang_loc';
  SET LOCAL ROLE dis_dich_vu_ai;
  DO $$
  BEGIN
    UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'khong_trung_tuyen';
    RAISE EXCEPTION 'LỖI: dịch vụ AI tự loại được ứng viên';
  EXCEPTION WHEN check_violation THEN
    RAISE NOTICE '   OK: dịch vụ AI không tự loại được ứng viên, chỉ chuyển sang da_cham_diem / can_kiem_tra_tay';
  END $$;
  UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_cham_diem';
ROLLBACK;

\echo '--- 21. Đơn chỉ nộp được bằng CV của chính ứng viên'
-- Khoá ngoại không chịu RLS: Nam không nhìn thấy CV của Hà, nhưng đoán được uuid thì vẫn ghi được
-- khoá ngoại tới nó. Lấy uuid CV của Hà bằng quyền chủ, rồi để Nam thử nộp bằng nó.
SELECT cv.cv_id AS cv_ha FROM ho_so.ho_so_cv cv JOIN core.ung_vien uv USING (ung_vien_id)
 WHERE uv.nguoi_dung_id = :'id_ha' LIMIT 1 \gset
SELECT vi_tri_id AS vt_kd FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'KD-2026-001' \gset
BEGIN;
  SELECT set_config('thu.cv_ha', :'cv_ha', true), set_config('thu.vt_kd', :'vt_kd', true);
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_nam';
  DO $$
  BEGIN
    INSERT INTO tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id, cv_id)
    VALUES (current_setting('thu.vt_kd')::uuid, core.ung_vien_hien_tai(), current_setting('thu.cv_ha')::uuid);
    RAISE EXCEPTION 'LỖI: Nam nộp được đơn bằng CV của Hà';
  EXCEPTION WHEN check_violation THEN
    RAISE NOTICE '   OK: nộp bằng CV của người khác bị từ chối';
  END $$;
ROLLBACK;

\echo '--- 22. Tin tuyển dụng: chuyên viên không tự đăng tin; gửi duyệt cần đủ tiêu chí; ứng viên thấy tiêu chí'
BEGIN;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    UPDATE tuyen_dung.vi_tri_tuyen_dung SET trang_thai = 'cho_duyet' WHERE ma_vi_tri = 'CNTT-2026-002';
    RAISE EXCEPTION 'LỖI: tin chưa có tiêu chí mà gửi duyệt được';
  EXCEPTION WHEN check_violation THEN
    RAISE NOTICE '   OK: tin chưa có tiêu chí không gửi duyệt được';
  END $$;
  SET LOCAL ROLE dis_owner;
  UPDATE tuyen_dung.vi_tri_tuyen_dung SET trang_thai = 'cho_duyet' WHERE ma_vi_tri = 'CNTT-2026-002';
  SET LOCAL ROLE dis_tuyen_dung;
  DO $$
  BEGIN
    UPDATE tuyen_dung.vi_tri_tuyen_dung
       SET trang_thai = 'dang_dang', nguoi_duyet_id = core.nguoi_dung_hien_tai(), ngay_duyet = now(), ngay_dang = now()
     WHERE ma_vi_tri = 'CNTT-2026-002';
    RAISE EXCEPTION 'LỖI: chuyên viên tự duyệt được tin';
  EXCEPTION WHEN check_violation THEN
    RAISE NOTICE '   OK: chỉ trưởng bộ phận đưa tin chờ duyệt lên dang_dang';
  END $$;
ROLLBACK;
BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_nam';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.tieu_chi_sang_loc tc
      JOIN tuyen_dung.vi_tri_tuyen_dung vt USING (vi_tri_id) WHERE vt.ma_vi_tri = 'CNTT-2026-001';
    IF n = 0 THEN RAISE EXCEPTION 'LỖI: ứng viên không xem được tiêu chí của tin đang đăng'; END IF;
    RAISE NOTICE '   OK: ứng viên xem được % tiêu chí của tin đang đăng', n;
  END $$;
ROLLBACK;

\echo '--- 23. Bản chụp hiển thị: ghi qua hàm, người xem lấy từ phiên, chuyên viên không đọc lại được'
SELECT vi_tri_id AS vt_kd FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'KD-2026-001' \gset
BEGIN;
  SELECT set_config('thu.vt_kd', :'vt_kd', true);
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  SELECT set_config('thu.lan_xem', audit.ghi_lan_xem_xep_hang(
           vt.vi_tri_id, 'cong_thuc', NULL, 0, 'cham-diem-v1',
           jsonb_build_array(jsonb_build_object('don_id', d.don_id, 'thu_hang', 1, 'diem_tong', 70)))::text, true)
    FROM tuyen_dung.vi_tri_tuyen_dung vt JOIN tuyen_dung.don_ung_tuyen d USING (vi_tri_id)
   WHERE vt.ma_vi_tri = 'CNTT-2026-001';
  DO $$
  BEGIN
    PERFORM count(*) FROM audit.lan_xem_xep_hang;
    RAISE EXCEPTION 'LỖI: chuyên viên đọc được bảng bản chụp';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: chuyên viên chỉ ghi qua hàm, không đọc lại được';
  END $$;
  DO $$
  BEGIN
    PERFORM audit.ghi_lan_xem_xep_hang(current_setting('thu.vt_kd')::uuid, 'cong_thuc', NULL, 0, NULL, '[]');
    RAISE EXCEPTION 'LỖI: ghi được bản chụp cho tin ngoài phạm vi';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: tin ngoài phạm vi bị từ chối';
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE r record;
  BEGIN
    SELECT l.nguoi_xem_id, l.role_database, l.so_dong, d.thu_tu_hien_thi INTO r
      FROM audit.lan_xem_xep_hang l JOIN audit.dong_xem_xep_hang d USING (lan_xem_id)
     WHERE l.lan_xem_id = current_setting('thu.lan_xem')::uuid;
    IF r.nguoi_xem_id <> current_setting('app.nguoi_dung_id')::uuid OR r.role_database <> 'dis_tuyen_dung'
       OR r.so_dong <> 1 OR r.thu_tu_hien_thi <> 1 THEN
      RAISE EXCEPTION 'LỖI: bản chụp ghi sai: %', r;
    END IF;
    RAISE NOTICE '   OK: bản chụp đúng người xem, đúng role, đúng thứ tự hiển thị';
  END $$;
ROLLBACK;

\echo '--- 24. Chấm lại lần hai: mỗi nguồn vẫn đúng một bản mới nhất'
-- Trigger "bản mới nhất" từng chạy AFTER INSERT trong khi chỉ mục duy nhất từng phần bị kiểm ngay lúc
-- INSERT, nên lần chấm thứ hai luôn hỏng (0007).
BEGIN;
  SET LOCAL ROLE dis_dich_vu_ai;
  INSERT INTO tuyen_dung.ket_qua_cham_diem
         (don_id, trich_xuat_id, phien_ban_cham, nguon_cham, diem_ky_nang, diem_kinh_nghiem, diem_hoc_van,
          diem_ngoai_ngu, diem_tong, trong_so_da_dung, giai_thich, phien_ban_mo_hinh_id)
  SELECT kq.don_id, kq.trich_xuat_id, kq.phien_ban_cham + 1, kq.nguon_cham, 50, 50, 50, 50, 50, '{}',
         'chấm lại để thử', kq.phien_ban_mo_hinh_id
    FROM tuyen_dung.ket_qua_cham_diem kq WHERE kq.la_ban_moi_nhat;
  DO $$
  DECLARE n int; m int;
  BEGIN
    SELECT count(*), count(DISTINCT (don_id, nguon_cham)) INTO n, m
      FROM tuyen_dung.ket_qua_cham_diem WHERE la_ban_moi_nhat;
    IF n <> m OR n = 0 THEN RAISE EXCEPTION 'LỖI: sau khi chấm lại có % bản mới nhất cho % cặp (đơn, nguồn)', n, m; END IF;
    RAISE NOTICE '   OK: chấm lại được, mỗi (đơn, nguồn) đúng một bản mới nhất';
  END $$;
ROLLBACK;

\echo '--- 25. Người chưa đăng nhập (dis_khach): chỉ tin đang đăng, còn hạn, qua hai view công khai'
-- Link đăng trên TopCV / LinkedIn mở trang tin khi chưa có tài khoản (kế hoạch cải tiến đợt 2).
BEGIN;
  -- Một tin đang đăng nhưng đã quá hạn nộp: không được hiện.
  SET LOCAL ROLE dis_owner;
  UPDATE tuyen_dung.vi_tri_tuyen_dung SET han_nop_ho_so = CURRENT_DATE - 1 WHERE ma_vi_tri = 'KD-2026-001';
  SET LOCAL ROLE dis_khach;
  DO $$
  DECLARE n_dang int; n_nhap int; n_qua_han int; n_tc int;
  BEGIN
    SELECT count(*) INTO n_dang FROM tuyen_dung.v_tin_cong_khai WHERE ma_vi_tri = 'CNTT-2026-001';
    SELECT count(*) INTO n_nhap FROM tuyen_dung.v_tin_cong_khai WHERE ma_vi_tri = 'CNTT-2026-002';
    SELECT count(*) INTO n_qua_han FROM tuyen_dung.v_tin_cong_khai WHERE ma_vi_tri = 'KD-2026-001';
    SELECT count(*) INTO n_tc FROM tuyen_dung.v_tieu_chi_cong_khai tc
      JOIN tuyen_dung.v_tin_cong_khai vt USING (vi_tri_id) WHERE vt.ma_vi_tri = 'CNTT-2026-001';
    IF n_dang <> 1 OR n_nhap <> 0 OR n_qua_han <> 0 OR n_tc = 0 THEN
      RAISE EXCEPTION 'LỖI: khách thấy % tin đang đăng, % tin nháp, % tin quá hạn, % tiêu chí',
        n_dang, n_nhap, n_qua_han, n_tc;
    END IF;
    RAISE NOTICE '   OK: khách thấy tin đang đăng và tiêu chí; không thấy tin nháp, tin quá hạn';
  END $$;
  DO $$
  BEGIN
    PERFORM count(*) FROM tuyen_dung.vi_tri_tuyen_dung;
    RAISE EXCEPTION 'LỖI: khách đọc được bảng tin gốc';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: không đọc được bảng gốc';
  END $$;
  DO $$
  BEGIN
    PERFORM count(*) FROM core.nguoi_dung;
    RAISE EXCEPTION 'LỖI: khách đọc được danh sách người dùng';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: không đọc được người dùng';
  END $$;
  DO $$
  BEGIN
    PERFORM count(*) FROM tuyen_dung.v_bang_xep_hang;
    RAISE EXCEPTION 'LỖI: khách đọc được bảng xếp hạng';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: không đọc được bảng xếp hạng';
  END $$;
  DO $$
  BEGIN
    PERFORM trong_so FROM tuyen_dung.v_tieu_chi_cong_khai;
    RAISE EXCEPTION 'LỖI: view công khai lộ trọng số tiêu chí';
  EXCEPTION WHEN undefined_column THEN
    RAISE NOTICE '   OK: không có trọng số trong view công khai';
  END $$;
  DO $$
  BEGIN
    INSERT INTO tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id, cv_id)
    SELECT vi_tri_id, vi_tri_id, vi_tri_id FROM tuyen_dung.v_tin_cong_khai LIMIT 1;
    RAISE EXCEPTION 'LỖI: khách ghi được đơn ứng tuyển';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: không ghi được đơn';
  END $$;
ROLLBACK;

\echo '--- 26. Nhập CV hàng loạt: lô theo phạm vi; worker chỉ ghi liên hệ; gộp hồ sơ qua hàm; tài khoản chờ kích hoạt'
-- Kế hoạch cải tiến đợt 2, giai đoạn 1b. Không có tệp thật: mã băm và khoá lưu trữ là giá trị giả.
SELECT vi_tri_id AS vt_cntt FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'CNTT-2026-001' \gset
SELECT vi_tri_id AS vt_kd   FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'KD-2026-001' \gset
SELECT encode(cv.ma_bam_tep, 'hex') AS bam_ha
  FROM tuyen_dung.don_ung_tuyen d
  JOIN ho_so.ho_so_cv cv  ON cv.cv_id = d.cv_id
  JOIN core.ung_vien uv   ON uv.ung_vien_id = d.ung_vien_id
 WHERE uv.nguoi_dung_id = :'id_ha' AND d.vi_tri_id = :'vt_cntt' LIMIT 1 \gset
BEGIN;
  SELECT set_config('thu.vt_cntt', :'vt_cntt', true), set_config('thu.vt_kd', :'vt_kd', true),
         set_config('thu.bam_ha', :'bam_ha', true), set_config('thu.id_truong', :'id_truong', true),
         set_config('thu.id_cv', :'id_cv', true);
  -- Một lô của tin phòng Kinh doanh (ngoài phạm vi chuyên viên CNTT), tạo bằng chủ bảng.
  SET LOCAL ROLE dis_owner;
  WITH lo AS (INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep)
              VALUES (:'vt_kd', 'email', :'id_cv', 1) RETURNING lo_id)
  INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte,
                                       ma_bam_tep, trang_thai, ho_ten_doc_duoc, email_doc_duoc)
  SELECT lo_id, 1, 'kd.pdf', 'thu/kd', 'pdf', 1000, sha256('kd'::bytea), 'da_doc', 'Ngô Kinh Doanh', 'kd@email.vn'
    FROM lo;

  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE v_lo uuid;
  BEGIN
    BEGIN
      INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep)
      VALUES (current_setting('thu.vt_kd')::uuid, 'topcv', core.nguoi_dung_hien_tai(), 1);
      RAISE EXCEPTION 'LỖI: chuyên viên CNTT tạo được lô cho tin phòng Kinh doanh';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: không tạo được lô cho tin ngoài phạm vi';
    END;
    BEGIN
      INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep)
      VALUES (current_setting('thu.vt_cntt')::uuid, 'topcv', current_setting('thu.id_truong')::uuid, 1);
      RAISE EXCEPTION 'LỖI: chuyên viên tạo được lô đứng tên người khác';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: lô phải đứng tên chính người nhập';
    END;
    INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep)
    VALUES (current_setting('thu.vt_cntt')::uuid, 'topcv', core.nguoi_dung_hien_tai(), 6)
    RETURNING lo_id INTO v_lo;
    PERFORM set_config('thu.lo', v_lo::text, true);
    INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep)
    VALUES (v_lo, 1, 'moi.pdf',      'thu/1', 'pdf',  1000, sha256('tep-1'::bytea)),
           (v_lo, 2, 'cung-tep.pdf', 'thu/2', 'pdf',  1000, decode(current_setting('thu.bam_ha'), 'hex')),
           (v_lo, 3, 'email-ha.pdf', 'thu/3', 'pdf',  1000, sha256('tep-3'::bytea)),
           (v_lo, 4, 'lan-2.docx',   'thu/4', 'docx', 1000, sha256('tep-4'::bytea)),
           (v_lo, 5, 'hong.png',     'thu/5', 'png',  1000, sha256('tep-5'::bytea)),
           (v_lo, 6, 'khac.pdf',     'thu/6', 'pdf',  1000, sha256('tep-6'::bytea));
    BEGIN
      INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte,
                                           ma_bam_tep, trang_thai)
      VALUES (v_lo, 7, 'x.pdf', 'thu/7', 'pdf', 1000, sha256('tep-7'::bytea), 'da_doc');
      RAISE EXCEPTION 'LỖI: chuyên viên tự đặt được trạng thái dòng lúc thêm';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: dòng mới luôn bắt đầu ở cho_doc';
    END;
  END $$;

  -- Worker AI: ghi họ tên / email / SĐT đọc được, không đọc lại được, không thấy lô.
  SET LOCAL ROLE dis_dich_vu_ai;
  SET LOCAL app.nguoi_dung_id = '';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.dong_lo_nhap WHERE trang_thai = 'cho_doc';
    IF n <> 6 THEN RAISE EXCEPTION 'LỖI: worker phải thấy 6 dòng chờ đọc, thực tế %', n; END IF;
    UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'da_doc', ho_ten_doc_duoc = 'Trần Văn Nhập',
           email_doc_duoc = 'tran.nhap@email.vn', sdt_doc_duoc = '0912345678' WHERE ma_bam_tep = sha256('tep-1'::bytea);
    UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'da_doc', ho_ten_doc_duoc = 'Phạm Thu Hà',
           email_doc_duoc = 'ha.email.khac@email.vn' WHERE ma_bam_tep = decode(current_setting('thu.bam_ha'), 'hex');
    UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'da_doc', ho_ten_doc_duoc = 'Phạm Thu Hà',
           email_doc_duoc = 'ha.pham@email.vn' WHERE ma_bam_tep = sha256('tep-3'::bytea);
    UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'da_doc', ho_ten_doc_duoc = 'Trần Văn Nhập',
           email_doc_duoc = 'TRAN.NHAP@email.vn' WHERE ma_bam_tep = sha256('tep-4'::bytea);
    UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'loi_doc', loi = 'Không đọc được chữ'
     WHERE ma_bam_tep = sha256('tep-5'::bytea);
    UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'da_doc', ho_ten_doc_duoc = 'Lê Thu',
           email_doc_duoc = 'le.thu@email.vn' WHERE ma_bam_tep = sha256('tep-6'::bytea);
    SELECT count(*) INTO n FROM tuyen_dung.dong_lo_nhap WHERE trang_thai IN ('cho_doc', 'dang_doc');
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: còn % dòng chưa đọc', n; END IF;
    UPDATE tuyen_dung.dong_lo_nhap SET ho_ten_doc_duoc = 'Sửa sau' WHERE ma_bam_tep = sha256('tep-1'::bytea);
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: worker sửa được dòng đã đọc xong'; END IF;
    RAISE NOTICE '   OK: worker ghi được liên hệ, rồi không sửa được dòng đã đọc xong';
    BEGIN
      PERFORM ho_ten_doc_duoc FROM tuyen_dung.dong_lo_nhap;
      RAISE EXCEPTION 'LỖI: worker đọc lại được họ tên trên CV';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: worker không đọc lại được họ tên / email';
    END;
    BEGIN
      PERFORM count(*) FROM tuyen_dung.lo_nhap_cv;
      RAISE EXCEPTION 'LỖI: worker đọc được lô nhập (ai nhập, tin nào)';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: worker không thấy lô nhập';
    END;
  END $$;

  -- Ứng viên và trưởng bộ phận không gọi được hàm nhập hộ; ứng viên không tự điền "nhập hộ" vào đơn.
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    BEGIN
      PERFORM ho_so.nhap_cv_ho(core.id_moi());
      RAISE EXCEPTION 'LỖI: ứng viên gọi được hàm nhập CV hộ';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: ứng viên không gọi được hàm nhập hộ';
    END;
    BEGIN
      INSERT INTO tuyen_dung.don_ung_tuyen (vi_tri_id, ung_vien_id, cv_id, nguoi_nhap_id)
      SELECT current_setting('thu.vt_kd')::uuid, core.ung_vien_hien_tai(), cv.cv_id, current_setting('thu.id_cv')::uuid
        FROM ho_so.ho_so_cv cv LIMIT 1;
      RAISE EXCEPTION 'LỖI: ứng viên tự đánh dấu đơn là chuyên viên nhập hộ';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: ứng viên không ghi được cột nguoi_nhap_id';
    END;
  END $$;
  SET LOCAL ROLE dis_truong_bo_phan;
  SET LOCAL app.nguoi_dung_id = :'id_truong';
  DO $$
  BEGIN
    PERFORM ho_so.nhap_cv_ho(core.id_moi());
    RAISE EXCEPTION 'LỖI: trưởng bộ phận gọi được hàm nhập CV hộ';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: trưởng bộ phận không gọi được hàm nhập hộ';
  END $$;

  -- Chuyên viên xác nhận: hồ sơ mới / trùng tệp / email tự đăng ký / gộp theo email.
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE
    v_lo uuid := current_setting('thu.lo')::uuid;
    d uuid[];
    r1 jsonb; r2 jsonb; r3 jsonb; r4 jsonb;
    v_tt text; v_nguon text; v_nguoi uuid; n int;
  BEGIN
    SELECT array_agg(dong_id ORDER BY thu_tu) INTO d FROM tuyen_dung.dong_lo_nhap WHERE lo_id = v_lo;
    r1 := ho_so.nhap_cv_ho(d[1]);
    r2 := ho_so.nhap_cv_ho(d[2]);
    r3 := ho_so.nhap_cv_ho(d[3]);
    r4 := ho_so.nhap_cv_ho(d[4]);
    IF r1 ->> 'trang_thai' <> 'da_nhap' THEN RAISE EXCEPTION 'LỖI: hồ sơ mới: %', r1; END IF;
    IF r2 ->> 'trang_thai' <> 'da_co_don' THEN RAISE EXCEPTION 'LỖI: trùng tệp CV của Hà (đã có đơn): %', r2; END IF;
    IF r3 ->> 'trang_thai' <> 'bo_qua' THEN
      RAISE EXCEPTION 'LỖI: email trùng tài khoản tự đăng ký phải bị bỏ qua, không gộp: %', r3;
    END IF;
    IF r4 ->> 'trang_thai' <> 'da_co_don' OR r4 ->> 'ung_vien_id' <> r1 ->> 'ung_vien_id' THEN
      RAISE EXCEPTION 'LỖI: cùng email (khác hoa / thường) phải gộp vào hồ sơ vừa nhập: %', r4;
    END IF;
    RAISE NOTICE '   OK: mới → da_nhap; trùng tệp → da_co_don; email tự đăng ký → bo_qua; cùng email → gộp';
    SELECT d2.nguon_ung_tuyen, d2.nguoi_nhap_id INTO v_nguon, v_nguoi
      FROM tuyen_dung.don_ung_tuyen d2 WHERE d2.don_id = (r1 ->> 'don_id')::uuid;
    SELECT nd.trang_thai INTO v_tt
      FROM core.nguoi_dung nd JOIN core.ung_vien uv ON uv.nguoi_dung_id = nd.nguoi_dung_id
     WHERE uv.ung_vien_id = (r1 ->> 'ung_vien_id')::uuid;
    IF v_nguon <> 'topcv' OR v_nguoi <> core.nguoi_dung_hien_tai() OR v_tt <> 'cho_kich_hoat' THEN
      RAISE EXCEPTION 'LỖI: đơn nhập hộ phải mang nguồn của lô và người nhập, tài khoản chờ kích hoạt: % % %',
        v_nguon, v_nguoi, v_tt;
    END IF;
    RAISE NOTICE '   OK: đơn ghi nguồn của lô và người nhập; tài khoản ở cho_kich_hoat';
    BEGIN
      PERFORM ho_so.nhap_cv_ho(d[1]);
      RAISE EXCEPTION 'LỖI: xác nhận lại được dòng đã nhập';
    EXCEPTION WHEN check_violation THEN
      RAISE NOTICE '   OK: dòng đã nhập không xác nhận lại được';
    END;
    BEGIN
      PERFORM ho_so.nhap_cv_ho(d[6], NULL, 'khong-phai-email', NULL);
      RAISE EXCEPTION 'LỖI: nhập được email sai định dạng';
    EXCEPTION WHEN check_violation THEN
      RAISE NOTICE '   OK: email sai định dạng bị từ chối';
    END;
    BEGIN
      UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'da_nhap' WHERE dong_id = d[6];
      RAISE EXCEPTION 'LỖI: chuyên viên tự đặt dòng thành da_nhap mà không qua hàm';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: chuyên viên chỉ đổi được dòng sang bo_qua';
    END;
    UPDATE tuyen_dung.dong_lo_nhap SET trang_thai = 'bo_qua', loi = 'CV hỏng, xin ứng viên gửi lại'
     WHERE dong_id = d[5];
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: chuyên viên không bỏ qua được dòng đọc lỗi'; END IF;
    SELECT count(*) INTO n FROM tuyen_dung.dong_lo_nhap WHERE ten_tep = 'kd.pdf';
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: chuyên viên CNTT thấy dòng nhập của tin phòng Kinh doanh'; END IF;
    BEGIN
      PERFORM ho_so.nhap_cv_ho((SELECT dong_id FROM tuyen_dung.dong_lo_nhap WHERE ten_tep = 'kd.pdf'));
      RAISE EXCEPTION 'LỖI: nhập được dòng không nhìn thấy';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: dòng ngoài phạm vi không thấy, không nhập được';
    END;
  END $$;
  -- Biết mã dòng (đoán / lộ) cũng không nhập được dòng ngoài phạm vi.
  SET LOCAL ROLE dis_owner;
  SELECT set_config('thu.dong_kd', (SELECT dong_id::text FROM tuyen_dung.dong_lo_nhap WHERE ten_tep = 'kd.pdf'), true);
  SET LOCAL ROLE dis_tuyen_dung;
  DO $$
  BEGIN
    PERFORM ho_so.nhap_cv_ho(current_setting('thu.dong_kd')::uuid);
    RAISE EXCEPTION 'LỖI: chuyên viên CNTT nhập được CV vào tin phòng Kinh doanh';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: biết mã dòng cũng không nhập được vào tin ngoài phạm vi';
  END $$;

  -- Tài khoản nhập hộ: không mật khẩu, không đăng nhập được, không bật được khi chưa có mật khẩu.
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE v_bam text; v_nguon text;
  BEGIN
    SELECT mat_khau_hash, nguon_tai_khoan INTO v_bam, v_nguon FROM core.nguoi_dung WHERE email = 'tran.nhap@email.vn';
    IF v_bam IS NOT NULL OR v_nguon <> 'chuyen_vien_nhap' THEN
      RAISE EXCEPTION 'LỖI: tài khoản nhập hộ phải không có mật khẩu, nguồn chuyen_vien_nhap (% %)', v_bam, v_nguon;
    END IF;
    BEGIN
      UPDATE core.nguoi_dung SET trang_thai = 'dang_hoat_dong' WHERE email = 'tran.nhap@email.vn';
      RAISE EXCEPTION 'LỖI: bật được tài khoản chưa có mật khẩu';
    EXCEPTION WHEN check_violation THEN
      RAISE NOTICE '   OK: tài khoản chưa có mật khẩu không bật hoạt động được';
    END;
  END $$;
  RESET ROLE;
  SET LOCAL ROLE dis_app;
  DO $$
  DECLARE r record;
  BEGIN
    -- Gõ email khác hoa / thường vẫn ra đúng tài khoản (citext; trước 0010 hàm so như text thường).
    SELECT * INTO r FROM core.tai_khoan_dang_nhap('Tran.Nhap@EMAIL.vn');
    IF r.nguoi_dung_id IS NULL THEN
      RAISE EXCEPTION 'LỖI: hàm đăng nhập phân biệt hoa thường trong email';
    END IF;
    IF r.trang_thai <> 'cho_kich_hoat' OR r.mat_khau_hash IS NOT NULL THEN
      RAISE EXCEPTION 'LỖI: hàm đăng nhập phải thấy tài khoản chờ kích hoạt, không mật khẩu';
    END IF;
    RAISE NOTICE '   OK: email không phân biệt hoa thường; tài khoản nhập hộ ở cho_kich_hoat — backend từ chối đăng nhập';
  END $$;
ROLLBACK;

\echo '--- 27. Thư và mã một lần: gửi thư chỉ thấy hàng đợi; mã chỉ lưu băm, dùng một lần; ứng tuyển nhanh không lộ email'
-- Kế hoạch cải tiến đợt 2, giai đoạn 2. Mã thô ở đây là chuỗi giả; ứng dụng thật sinh bằng secrets.token_urlsafe.
SELECT vi_tri_id AS vt_cntt FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'CNTT-2026-001' \gset
BEGIN;
  SELECT set_config('thu.vt_cntt', :'vt_cntt', true), set_config('thu.id_cv', :'id_cv', true),
         set_config('thu.id_ha', :'id_ha', true);
  -- a. Đăng ký → thư xác minh; quên mật khẩu → thư đặt lại (email lạ: im lặng; gọi liền hai lần: một thư).
  SET LOCAL ROLE dis_app;
  DO $$
  DECLARE v_id uuid; n int;
  BEGIN
    v_id := core.dang_ky_ung_vien('Phan Thư Mới', 'thu.moi@email.vn', 'bam-gia', 'argon2id', true);
    PERFORM set_config('thu.id_moi', v_id::text, true);
    PERFORM core.yeu_cau_dat_lai_mat_khau('HA.PHAM@email.vn');
    PERFORM core.yeu_cau_dat_lai_mat_khau('ha.pham@email.vn');
    PERFORM core.yeu_cau_dat_lai_mat_khau('khong.co.ai@email.vn');
    PERFORM core.yeu_cau_dat_lai_mat_khau($q$' OR 1=1 --$q$);
    RAISE NOTICE '   OK: quên mật khẩu với email lạ / chuỗi lạ không báo lỗi, không lộ gì';
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM core.thu_cho_gui
     WHERE nguoi_dung_id = current_setting('thu.id_moi')::uuid AND loai_thu = 'xac_minh_email';
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: đăng ký phải xếp đúng 1 thư xác minh, thực tế %', n; END IF;
    SELECT count(*) INTO n FROM core.thu_cho_gui
     WHERE nguoi_dung_id = current_setting('thu.id_ha')::uuid AND loai_thu = 'dat_lai_mat_khau';
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: hai lần quên mật khẩu liền nhau phải ra 1 thư, thực tế %', n; END IF;
    RAISE NOTICE '   OK: đăng ký xếp thư xác minh; quên mật khẩu một thư mỗi 2 phút';
  END $$;

  -- b. Tiến trình gửi thư: thấy hàng đợi, không thấy người dùng hay bảng mã; chỉ ghi mã cho thư đang gửi.
  SET LOCAL ROLE dis_gui_thu;
  DO $$
  DECLARE v_thu uuid;
  BEGIN
    SELECT thu_id INTO v_thu FROM core.thu_cho_gui
     WHERE loai_thu = 'xac_minh_email' AND email_nhan = 'thu.moi@email.vn';
    BEGIN
      PERFORM core.ghi_ma_cho_thu(v_thu, sha256('ma-xm'::bytea));
      RAISE EXCEPTION 'LỖI: ghi được mã cho thư chưa nhận gửi';
    EXCEPTION WHEN insufficient_privilege THEN
      RAISE NOTICE '   OK: chỉ ghi mã cho thư đang gửi';
    END;
    UPDATE core.thu_cho_gui SET trang_thai = 'dang_gui' WHERE thu_id = v_thu;
    PERFORM core.ghi_ma_cho_thu(v_thu, sha256('ma-xm'::bytea));
    UPDATE core.thu_cho_gui SET trang_thai = 'dang_gui' WHERE loai_thu = 'dat_lai_mat_khau';
    PERFORM core.ghi_ma_cho_thu(thu_id, sha256('ma-dl'::bytea))
       FROM core.thu_cho_gui WHERE loai_thu = 'dat_lai_mat_khau' AND trang_thai = 'dang_gui';
    BEGIN
      PERFORM count(*) FROM core.nguoi_dung;
      RAISE EXCEPTION 'LỖI: tiến trình gửi thư đọc được bảng người dùng';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      PERFORM count(*) FROM core.ma_xac_thuc;
      RAISE EXCEPTION 'LỖI: tiến trình gửi thư đọc được bảng mã';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    RAISE NOTICE '   OK: tiến trình gửi thư không đọc được người dùng, bảng mã';
  END $$;

  -- c. Dùng mã: xác minh email một lần; đặt lại mật khẩu thu hồi phiên cũ, mã dùng lại / hết hạn bị từ chối.
  SET LOCAL ROLE dis_app;
  DO $$
  DECLARE r record; v_ok boolean;
  BEGIN
    PERFORM core.tao_phien(current_setting('thu.id_ha')::uuid, sha256('phien-cu'::bytea), now() + interval '1 day',
                           NULL, 'thu');
    IF NOT core.xac_minh_email_bang_ma(sha256('ma-xm'::bytea)) THEN
      RAISE EXCEPTION 'LỖI: mã xác minh hợp lệ bị từ chối';
    END IF;
    IF core.xac_minh_email_bang_ma(sha256('ma-xm'::bytea)) THEN
      RAISE EXCEPTION 'LỖI: mã xác minh dùng được hai lần';
    END IF;
    SELECT * INTO r FROM core.dat_mat_khau_bang_ma(sha256('ma-dl'::bytea), 'bam-moi', 'argon2id', false);
    IF r.nguoi_dung_id <> current_setting('thu.id_ha')::uuid OR r.vai_tro <> ARRAY['dis_ung_vien'] THEN
      RAISE EXCEPTION 'LỖI: đặt lại mật khẩu trả sai tài khoản: %', r;
    END IF;
    BEGIN
      PERFORM core.dat_mat_khau_bang_ma(sha256('ma-dl'::bytea), 'bam-khac', 'argon2id', false);
      RAISE EXCEPTION 'LỖI: mã đặt lại mật khẩu dùng được hai lần';
    EXCEPTION WHEN raise_exception THEN NULL;
    END;
    RAISE NOTICE '   OK: mã xác minh và mã đặt lại mật khẩu chỉ dùng được một lần';
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM core.phien_dang_nhap
     WHERE nguoi_dung_id = current_setting('thu.id_ha')::uuid AND thu_hoi_luc IS NULL;
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: đặt lại mật khẩu mà còn % phiên cũ', n; END IF;
    IF NOT EXISTS (SELECT 1 FROM core.nguoi_dung WHERE nguoi_dung_id = current_setting('thu.id_moi')::uuid
                    AND ngay_xac_minh_email IS NOT NULL) THEN
      RAISE EXCEPTION 'LỖI: xác minh xong mà email chưa được đánh dấu';
    END IF;
    -- Mã hết hạn (dựng thẳng bằng chủ bảng).
    INSERT INTO core.ma_xac_thuc (nguoi_dung_id, muc_dich, ma_bam, het_han, ngay_tao)
    VALUES (current_setting('thu.id_ha')::uuid, 'dat_lai_mat_khau', sha256('ma-het-han'::bytea),
            now() - interval '1 hour', now() - interval '2 hours');
    RAISE NOTICE '   OK: đặt lại mật khẩu thu hồi mọi phiên cũ; email đã xác minh';
  END $$;
  SET LOCAL ROLE dis_app;
  DO $$
  BEGIN
    PERFORM core.dat_mat_khau_bang_ma(sha256('ma-het-han'::bytea), 'bam', 'argon2id', false);
    RAISE EXCEPTION 'LỖI: dùng được mã đã hết hạn';
  EXCEPTION WHEN raise_exception THEN
    RAISE NOTICE '   OK: mã hết hạn bị từ chối';
  END $$;

  -- d. Ứng tuyển nhanh: email mới → tài khoản chờ kích hoạt + CV, CHƯA có đơn; email đã có → không tạo gì, chỉ
  --    thư nhắc; tin không nhận hồ sơ → lỗi. Bấm đường dẫn (đặt mật khẩu) → có đơn, ghi đúng kênh.
  DO $$
  DECLARE v text;
  BEGIN
    v := core.ung_tuyen_nhanh('CNTT-2026-001', 'Ngô Nộp Nhanh', 'nop.nhanh@email.vn', '0912 000 111', 'topcv',
                              'cv.pdf', 'thu/nhanh-1', 'pdf', 1000, sha256('tep-nhanh-1'::bytea), true);
    IF v <> 'da_tao' THEN RAISE EXCEPTION 'LỖI: ứng tuyển nhanh email mới phải tạo hồ sơ, ra %', v; END IF;
    v := core.ung_tuyen_nhanh('CNTT-2026-001', 'Kẻ Dò Email', 'Ha.Pham@email.vn', NULL, 'topcv',
                              'cv.pdf', 'thu/nhanh-2', 'pdf', 1000, sha256('tep-nhanh-2'::bytea), true);
    IF v <> 'da_co_tai_khoan' THEN RAISE EXCEPTION 'LỖI: email đã có tài khoản phải không tạo gì, ra %', v; END IF;
    BEGIN
      PERFORM core.ung_tuyen_nhanh('CNTT-2026-002', 'X Y', 'x.y@email.vn', NULL, 'topcv',
                                   'cv.pdf', 'thu/nhanh-3', 'pdf', 1000, sha256('tep-nhanh-3'::bytea), true);
      RAISE EXCEPTION 'LỖI: ứng tuyển nhanh được vào tin nháp';
    EXCEPTION WHEN raise_exception THEN NULL;
    END;
    RAISE NOTICE '   OK: ứng tuyển nhanh: email mới tạo hồ sơ chờ kích hoạt, email đã có không tạo gì, tin nháp bị chặn';
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM tuyen_dung.don_ung_tuyen d JOIN core.ung_vien uv USING (ung_vien_id)
      JOIN core.nguoi_dung nd USING (nguoi_dung_id) WHERE nd.email = 'nop.nhanh@email.vn';
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: chưa bấm đường dẫn mà đã có đơn'; END IF;
    SELECT count(*) INTO n FROM core.nguoi_dung WHERE email = 'x.y@email.vn' OR ho_ten = 'Kẻ Dò Email';
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: ứng tuyển nhanh lỗi / trùng email vẫn tạo tài khoản'; END IF;
    IF NOT EXISTS (SELECT 1 FROM core.thu_cho_gui WHERE loai_thu = 'email_da_co_tai_khoan'
                    AND nguoi_dung_id = current_setting('thu.id_ha')::uuid) THEN
      RAISE EXCEPTION 'LỖI: email đã có tài khoản mà không có thư nhắc';
    END IF;
  END $$;
  SET LOCAL ROLE dis_gui_thu;
  UPDATE core.thu_cho_gui SET trang_thai = 'dang_gui' WHERE loai_thu = 'ung_tuyen_nhanh';
  SELECT core.ghi_ma_cho_thu(thu_id, sha256('ma-nhanh'::bytea)) FROM core.thu_cho_gui WHERE loai_thu = 'ung_tuyen_nhanh';
  SET LOCAL ROLE dis_app;
  DO $$
  DECLARE r record;
  BEGIN
    SELECT * INTO r FROM core.xem_ma_xac_thuc(sha256('ma-nhanh'::bytea));
    IF r.muc_dich <> 'ung_tuyen_nhanh' OR NOT r.con_hieu_luc OR r.can_dong_y THEN
      RAISE EXCEPTION 'LỖI: xem mã ứng tuyển nhanh sai: %', r;
    END IF;
    SELECT * INTO r FROM core.dat_mat_khau_bang_ma(sha256('ma-nhanh'::bytea), 'bam', 'argon2id', false);
    IF r.don_id IS NULL THEN RAISE EXCEPTION 'LỖI: bấm đường dẫn ứng tuyển nhanh mà không có đơn'; END IF;
    PERFORM set_config('thu.don_nhanh', r.don_id::text, true);
    RAISE NOTICE '   OK: bấm đường dẫn → tài khoản hoạt động, có đơn';
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE v_nguon text; v_tt text;
  BEGIN
    SELECT d.nguon_ung_tuyen, nd.trang_thai INTO v_nguon, v_tt FROM tuyen_dung.don_ung_tuyen d
      JOIN core.ung_vien uv USING (ung_vien_id) JOIN core.nguoi_dung nd USING (nguoi_dung_id)
     WHERE d.don_id = current_setting('thu.don_nhanh')::uuid;
    IF v_nguon <> 'topcv' OR v_tt <> 'dang_hoat_dong' THEN
      RAISE EXCEPTION 'LỖI: đơn ứng tuyển nhanh phải ghi kênh topcv, tài khoản hoạt động: % %', v_nguon, v_tt;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM core.thu_cho_gui WHERE loai_thu = 'da_nhan_ho_so'
                    AND du_lieu ->> 'don_id' = current_setting('thu.don_nhanh')) THEN
      RAISE EXCEPTION 'LỖI: có đơn mà không có thư "đã nhận hồ sơ"';
    END IF;
    RAISE NOTICE '   OK: đơn ứng tuyển nhanh ghi kênh, có thư "đã nhận hồ sơ"';
    -- e. Hồ sơ nhập hộ chưa đồng ý xử lý dữ liệu: kích hoạt phải kèm đồng ý.
    INSERT INTO core.nguoi_dung (ho_ten, email, mat_khau_hash, trang_thai, nguon_tai_khoan)
    VALUES ('Lò Văn Nhập', 'lo.nhap@email.vn', NULL, 'cho_kich_hoat', 'chuyen_vien_nhap');
    PERFORM core.xep_thu(nguoi_dung_id, 'kich_hoat_nhap_ho') FROM core.nguoi_dung WHERE email = 'lo.nhap@email.vn';
  END $$;
  SET LOCAL ROLE dis_gui_thu;
  UPDATE core.thu_cho_gui SET trang_thai = 'dang_gui' WHERE loai_thu = 'kich_hoat_nhap_ho';
  SELECT core.ghi_ma_cho_thu(thu_id, sha256('ma-kh'::bytea)) FROM core.thu_cho_gui WHERE loai_thu = 'kich_hoat_nhap_ho';
  SET LOCAL ROLE dis_app;
  DO $$
  BEGIN
    BEGIN
      PERFORM core.dat_mat_khau_bang_ma(sha256('ma-kh'::bytea), 'bam', 'argon2id', false);
      RAISE EXCEPTION 'LỖI: kích hoạt hồ sơ nhập hộ mà không cần đồng ý xử lý dữ liệu';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    PERFORM core.dat_mat_khau_bang_ma(sha256('ma-kh'::bytea), 'bam', 'argon2id', true);
    RAISE NOTICE '   OK: kích hoạt hồ sơ nhập hộ phải kèm đồng ý xử lý dữ liệu';
  END $$;

  -- f. Thư kết quả: chỉ khi đơn đã khép, chỉ người trong phạm vi, mỗi đơn một lần; ứng viên không gọi được.
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    BEGIN
      PERFORM tuyen_dung.xep_thu_ket_qua(current_setting('thu.don_nhanh')::uuid);
      RAISE EXCEPTION 'LỖI: gửi được thư kết quả cho đơn chưa khép';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
      PERFORM tuyen_dung.xep_thu_ket_qua(core.id_moi());
      RAISE EXCEPTION 'LỖI: gửi được thư kết quả cho đơn ngoài phạm vi';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_owner;
  UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'khong_trung_tuyen' WHERE don_id = current_setting('thu.don_nhanh')::uuid;
  SET LOCAL ROLE dis_tuyen_dung;
  DO $$
  BEGIN
    IF NOT tuyen_dung.xep_thu_ket_qua(current_setting('thu.don_nhanh')::uuid) THEN
      RAISE EXCEPTION 'LỖI: không xếp được thư kết quả';
    END IF;
    IF tuyen_dung.xep_thu_ket_qua(current_setting('thu.don_nhanh')::uuid) THEN
      RAISE EXCEPTION 'LỖI: thư kết quả xếp được hai lần cho một đơn';
    END IF;
    RAISE NOTICE '   OK: thư kết quả chỉ khi đơn đã khép, trong phạm vi, một lần';
  END $$;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    BEGIN
      PERFORM tuyen_dung.xep_thu_ket_qua(current_setting('thu.don_nhanh')::uuid);
      RAISE EXCEPTION 'LỖI: ứng viên tự xếp được thư kết quả';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      PERFORM count(*) FROM core.thu_cho_gui;
      RAISE EXCEPTION 'LỖI: ứng viên đọc được hàng đợi thư';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    RAISE NOTICE '   OK: ứng viên không xếp thư, không đọc hàng đợi';
  END $$;
  SET LOCAL ROLE dis_khach;
  DO $$
  BEGIN
    PERFORM core.ung_tuyen_nhanh('CNTT-2026-001', 'X Y', 'x.y@email.vn', NULL, 'topcv',
                                 'cv.pdf', 'thu/nhanh-4', 'pdf', 1000, sha256('tep-nhanh-4'::bytea), true);
    RAISE EXCEPTION 'LỖI: dis_khach gọi thẳng được hàm ứng tuyển nhanh';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: ứng tuyển nhanh chỉ đi qua dis_app (API, có giới hạn tần suất)';
  END $$;

  -- g. Tài khoản tự đăng ký ĐÃ xác minh email: hồ sơ nhập hộ cùng email được gộp vào (chưa xác minh: phép thử 26).
  SET LOCAL ROLE dis_owner;
  WITH lo AS (INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep)
              VALUES (current_setting('thu.vt_cntt')::uuid, 'email', current_setting('thu.id_cv')::uuid, 1)
              RETURNING lo_id)
  INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep,
                                       trang_thai, ho_ten_doc_duoc, email_doc_duoc)
  SELECT lo_id, 1, 'gop.pdf', 'thu/gop', 'pdf', 1000, sha256('tep-gop'::bytea), 'da_doc', 'Phan Thư Mới',
         'thu.moi@email.vn' FROM lo;
  SELECT set_config('thu.dong_gop', (SELECT dong_id::text FROM tuyen_dung.dong_lo_nhap WHERE ten_tep = 'gop.pdf'), true);
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE r jsonb;
  BEGIN
    r := ho_so.nhap_cv_ho(current_setting('thu.dong_gop')::uuid);
    IF r ->> 'trang_thai' <> 'da_nhap' OR (r ->> 'tai_khoan_moi')::boolean THEN
      RAISE EXCEPTION 'LỖI: email đã xác minh phải gộp vào tài khoản có sẵn: %', r;
    END IF;
    RAISE NOTICE '   OK: hồ sơ nhập hộ gộp vào tài khoản tự đăng ký đã xác minh email';
  END $$;
ROLLBACK;

\echo '--- 28. Lịch phỏng vấn, phiếu đánh giá, quyết định: đúng mũi tên Hình 11, thư mời, ứng viên không thấy điểm'
-- Kế hoạch cải tiến đợt 2, giai đoạn 3. Lịch đặt lùi vài giờ để thử được "phỏng vấn xong" ngay trong phép thử.
SELECT vi_tri_id AS vt_cntt FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'CNTT-2026-001' \gset
SELECT vi_tri_id AS vt_kd FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'KD-2026-001' \gset
SELECT d.don_id AS don_pv FROM tuyen_dung.don_ung_tuyen d JOIN core.ung_vien uv USING (ung_vien_id)
 WHERE uv.nguoi_dung_id = :'id_ha' AND d.vi_tri_id = :'vt_cntt' LIMIT 1 \gset
BEGIN;
  SELECT set_config('pv.don', :'don_pv', true), set_config('pv.cv', :'id_cv', true),
         set_config('pv.truong', :'id_truong', true), set_config('pv.ha', :'id_ha', true),
         set_config('pv.vt', :'vt_cntt', true), set_config('pv.vt_kd', :'vt_kd', true);
  SET LOCAL ROLE dis_owner;
  UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'vao_vong_phong_van' WHERE don_id = :'don_pv';

  -- a. Ứng viên không tự đặt lịch; lịch mới phải ở da_len_lich; một người phỏng vấn không ngồi hai buổi cùng giờ.
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    INSERT INTO tuyen_dung.lich_phong_van (don_id, thoi_gian_bat_dau, hinh_thuc, dia_diem_hoac_link, nguoi_tao_id)
    VALUES (current_setting('pv.don')::uuid, now(), 'truc_tiep', 'Phòng họp 1', current_setting('pv.ha')::uuid);
    RAISE EXCEPTION 'LỖI: ứng viên tự đặt được lịch phỏng vấn';
  EXCEPTION WHEN insufficient_privilege THEN
    RAISE NOTICE '   OK: ứng viên không tự đặt lịch phỏng vấn';
  END $$;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE v_lich uuid; v_lich2 uuid; v_lan int;
  BEGIN
    BEGIN
      INSERT INTO tuyen_dung.lich_phong_van (don_id, thoi_gian_bat_dau, hinh_thuc, dia_diem_hoac_link,
                                             trang_thai, nguoi_tao_id)
      VALUES (current_setting('pv.don')::uuid, now(), 'truc_tiep', 'Phòng họp 1', 'cho_xac_nhan',
              current_setting('pv.cv')::uuid);
      RAISE EXCEPTION 'LỖI: lịch mới bỏ qua được trạng thái da_len_lich';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    INSERT INTO tuyen_dung.lich_phong_van (don_id, thoi_gian_bat_dau, thoi_luong_phut, hinh_thuc,
                                           dia_diem_hoac_link, ghi_chu, nguoi_tao_id)
    VALUES (current_setting('pv.don')::uuid, now() - interval '2 hours', 60, 'truc_tiep', 'Phòng họp 1',
            'Mang theo bản in CV', current_setting('pv.cv')::uuid)
    RETURNING lich_id INTO v_lich;
    PERFORM set_config('pv.lich', v_lich::text, true);
    INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id, vai_tro_phong_van)
    VALUES (v_lich, current_setting('pv.cv')::uuid, 'chu_tri'),
           (v_lich, current_setting('pv.truong')::uuid, 'nguoi_phong_van');
    BEGIN
      INSERT INTO tuyen_dung.lich_phong_van (don_id, vong_phong_van, thoi_gian_bat_dau, hinh_thuc,
                                             dia_diem_hoac_link, nguoi_tao_id)
      VALUES (current_setting('pv.don')::uuid, 2, now() - interval '90 minutes', 'truc_tuyen',
              'https://meet.example/x', current_setting('pv.cv')::uuid) RETURNING lich_id INTO v_lich2;
      INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id) VALUES (v_lich2, current_setting('pv.truong')::uuid);
      RAISE EXCEPTION 'LỖI: một người phỏng vấn bị xếp hai buổi trùng giờ';
    EXCEPTION WHEN exclusion_violation THEN NULL;
    END;
    -- b. Gửi thư mời = mũi tên da_len_lich → cho_xac_nhan; lan_moi tăng. Đã gửi thì không sửa giờ thẳng được.
    UPDATE tuyen_dung.lich_phong_van SET trang_thai = 'cho_xac_nhan' WHERE lich_id = v_lich;
    SELECT lan_moi INTO v_lan FROM tuyen_dung.lich_phong_van WHERE lich_id = v_lich;
    IF v_lan <> 1 THEN RAISE EXCEPTION 'LỖI: gửi thư mời mà lan_moi = %', v_lan; END IF;
    BEGIN
      UPDATE tuyen_dung.lich_phong_van SET thoi_gian_bat_dau = thoi_gian_bat_dau + interval '1 day'
       WHERE lich_id = v_lich;
      RAISE EXCEPTION 'LỖI: đổi được giờ của lịch đã gửi thư mời mà không qua doi_lich';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    RAISE NOTICE '   OK: lịch mới ở da_len_lich; trùng giờ người phỏng vấn bị chặn; đã gửi thư mời thì không sửa giờ thẳng';
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE n int;
  BEGIN
    SELECT count(*) INTO n FROM core.thu_cho_gui WHERE du_lieu ->> 'lich_id' = current_setting('pv.lich');
    IF n <> 3 THEN RAISE EXCEPTION 'LỖI: gửi thư mời phải xếp 3 thư (ứng viên + 2 người phỏng vấn), thực tế %', n; END IF;
    IF NOT EXISTS (SELECT 1 FROM core.thu_cho_gui WHERE loai_thu = 'moi_phong_van'
                    AND nguoi_dung_id = current_setting('pv.ha')::uuid
                    AND du_lieu ->> 'loi_nhan' = 'Mang theo bản in CV' AND (du_lieu ->> 'lan_moi')::int = 1) THEN
      RAISE EXCEPTION 'LỖI: thư mời của ứng viên thiếu lời nhắn hoặc số lần mời';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM core.thong_bao WHERE nguoi_dung_id = current_setting('pv.ha')::uuid
                    AND loai_thong_bao = 'moi_phong_van') THEN
      RAISE EXCEPTION 'LỖI: ứng viên không có thông báo lời mời phỏng vấn';
    END IF;
    RAISE NOTICE '   OK: thư mời + thông báo cho ứng viên và từng người phỏng vấn';
  END $$;

  -- c. Ứng viên: không tự đánh dấu xong, không sửa giờ; xin đổi lịch kèm lời nhắn → chuyên viên có thông báo.
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    BEGIN
      UPDATE tuyen_dung.lich_phong_van SET trang_thai = 'hoan_thanh' WHERE lich_id = current_setting('pv.lich')::uuid;
      RAISE EXCEPTION 'LỖI: ứng viên tự đánh dấu buổi phỏng vấn là xong';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
      UPDATE tuyen_dung.lich_phong_van SET thoi_gian_bat_dau = now() WHERE lich_id = current_setting('pv.lich')::uuid;
      RAISE EXCEPTION 'LỖI: ứng viên tự sửa giờ phỏng vấn';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    UPDATE tuyen_dung.lich_phong_van SET trang_thai = 'doi_lich', phan_hoi_ung_vien = 'Hôm đó tôi có lịch thi'
     WHERE lich_id = current_setting('pv.lich')::uuid;
    RAISE NOTICE '   OK: ứng viên chỉ xác nhận / xin đổi lịch, không tự đánh dấu xong hay sửa giờ';
  END $$;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE v_lan int;
  BEGIN
    IF NOT EXISTS (SELECT 1 FROM core.thong_bao WHERE nguoi_dung_id = current_setting('pv.cv')::uuid
                    AND noi_dung LIKE '%Hôm đó tôi có lịch thi%') THEN
      RAISE EXCEPTION 'LỖI: chuyên viên không nhận được thông báo ứng viên xin đổi lịch';
    END IF;
    -- Xếp lại: sửa giờ và về da_len_lich trong một lệnh, rồi gửi lại thư mời (lan_moi = 2).
    UPDATE tuyen_dung.lich_phong_van SET thoi_gian_bat_dau = now() - interval '3 hours', trang_thai = 'da_len_lich'
     WHERE lich_id = current_setting('pv.lich')::uuid;
    UPDATE tuyen_dung.lich_phong_van SET trang_thai = 'cho_xac_nhan' WHERE lich_id = current_setting('pv.lich')::uuid;
    SELECT lan_moi INTO v_lan FROM tuyen_dung.lich_phong_van WHERE lich_id = current_setting('pv.lich')::uuid;
    IF v_lan <> 2 THEN RAISE EXCEPTION 'LỖI: gửi lại thư mời mà lan_moi = %', v_lan; END IF;
    RAISE NOTICE '   OK: chuyên viên có thông báo xin đổi lịch, xếp lại giờ và gửi lại thư mời';
  END $$;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  UPDATE tuyen_dung.lich_phong_van SET trang_thai = 'da_xac_nhan' WHERE lich_id = current_setting('pv.lich')::uuid;

  -- d. Phiếu đánh giá: đứng tên chính mình; "xong" cần ít nhất một phiếu; xong thì trả giờ cho người phỏng vấn.
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    BEGIN
      UPDATE tuyen_dung.lich_phong_van SET trang_thai = 'hoan_thanh' WHERE lich_id = current_setting('pv.lich')::uuid;
      RAISE EXCEPTION 'LỖI: đánh dấu xong khi chưa có phiếu đánh giá';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    RAISE NOTICE '   OK: "phỏng vấn xong" phải có phiếu đánh giá';
  END $$;
  SET LOCAL ROLE dis_truong_bo_phan;
  SET LOCAL app.nguoi_dung_id = :'id_truong';
  DO $$
  BEGIN
    BEGIN
      INSERT INTO tuyen_dung.danh_gia_phong_van (lich_id, nguoi_danh_gia_id, diem_chuyen_mon, diem_thai_do, nhan_xet,
                                                 de_xuat)
      VALUES (current_setting('pv.lich')::uuid, current_setting('pv.cv')::uuid, 9, 9, 'Viết hộ đồng nghiệp', 'tuyen');
      RAISE EXCEPTION 'LỖI: viết được phiếu đứng tên người khác';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    INSERT INTO tuyen_dung.danh_gia_phong_van (lich_id, nguoi_danh_gia_id, diem_chuyen_mon, diem_thai_do,
                                               diem_giao_tiep, nhan_xet, de_xuat)
    VALUES (current_setting('pv.lich')::uuid, current_setting('pv.truong')::uuid, 8, 7, 9,
            'Nắm chắc SQL, trả lời mạch lạc', 'tuyen');
    RAISE NOTICE '   OK: phiếu đánh giá chỉ đứng tên chính mình';
  END $$;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE v_khoang tstzrange;
  BEGIN
    UPDATE tuyen_dung.lich_phong_van SET trang_thai = 'hoan_thanh' WHERE lich_id = current_setting('pv.lich')::uuid;
    SELECT khoang_thoi_gian INTO v_khoang FROM tuyen_dung.nguoi_phong_van
     WHERE lich_id = current_setting('pv.lich')::uuid AND nguoi_dung_id = current_setting('pv.truong')::uuid;
    IF NOT isempty(v_khoang) THEN RAISE EXCEPTION 'LỖI: lịch đã xong mà vẫn giữ giờ người phỏng vấn'; END IF;
    -- Đơn sang "đã phỏng vấn" → trưởng bộ phận có nhắc việc.
    UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_phong_van' WHERE don_id = current_setting('pv.don')::uuid;
    RAISE NOTICE '   OK: phỏng vấn xong trả giờ cho người phỏng vấn';
  END $$;

  -- e. Quyết định: chỉ trưởng bộ phận; trúng tuyển phải có quyết định; điểm do database chụp; sau quyết định phiếu khoá.
  SET LOCAL ROLE dis_truong_bo_phan;
  SET LOCAL app.nguoi_dung_id = :'id_truong';
  DO $$
  DECLARE q record;
  BEGIN
    IF NOT EXISTS (SELECT 1 FROM core.thong_bao WHERE nguoi_dung_id = current_setting('pv.truong')::uuid
                    AND lien_ket = '/don/' || current_setting('pv.don')) THEN
      RAISE EXCEPTION 'LỖI: trưởng bộ phận không được nhắc ra quyết định';
    END IF;
    BEGIN
      UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'trung_tuyen' WHERE don_id = current_setting('pv.don')::uuid;
      RAISE EXCEPTION 'LỖI: đơn sang trúng tuyển mà không có quyết định';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    INSERT INTO tuyen_dung.quyet_dinh_tuyen_dung (don_id, nguoi_quyet_dinh_id, ket_qua, ly_do, diem_phong_van,
                                                  diem_ho_so, muc_luong_de_xuat)
    VALUES (current_setting('pv.don')::uuid, current_setting('pv.truong')::uuid, 'trung_tuyen',
            'Phiếu đánh giá tốt, đúng nhu cầu nhóm', 10, 100, 25000000)
    RETURNING diem_phong_van, diem_ho_so INTO q;
    IF q.diem_phong_van <> 8.00 OR q.diem_ho_so = 100 THEN
      RAISE EXCEPTION 'LỖI: điểm trong quyết định lấy số ứng dụng gửi lên: %', q;
    END IF;
    UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'trung_tuyen' WHERE don_id = current_setting('pv.don')::uuid;
    BEGIN
      UPDATE tuyen_dung.danh_gia_phong_van SET diem_chuyen_mon = 10 WHERE lich_id = current_setting('pv.lich')::uuid;
      RAISE EXCEPTION 'LỖI: sửa được phiếu đánh giá sau khi đã có quyết định';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    RAISE NOTICE '   OK: trúng tuyển đi qua quyết định; điểm do database chụp; phiếu khoá sau quyết định';
  END $$;

  -- f. Ứng viên thấy kết quả và ngày nhận việc, KHÔNG thấy điểm hay lý do nội bộ trong quyết định.
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  DECLARE v text;
  BEGIN
    SELECT ket_qua INTO v FROM tuyen_dung.quyet_dinh_tuyen_dung WHERE don_id = current_setting('pv.don')::uuid;
    IF v IS DISTINCT FROM 'trung_tuyen' THEN RAISE EXCEPTION 'LỖI: ứng viên không thấy kết quả của mình'; END IF;
    BEGIN
      PERFORM diem_phong_van FROM tuyen_dung.quyet_dinh_tuyen_dung;
      RAISE EXCEPTION 'LỖI: ứng viên đọc được điểm phỏng vấn';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      PERFORM ly_do FROM tuyen_dung.quyet_dinh_tuyen_dung;
      RAISE EXCEPTION 'LỖI: ứng viên đọc được lý do nội bộ của quyết định';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      PERFORM 1 FROM tuyen_dung.danh_gia_phong_van;
      RAISE EXCEPTION 'LỖI: ứng viên đọc được phiếu đánh giá';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    RAISE NOTICE '   OK: ứng viên thấy kết quả, không thấy điểm, lý do hay phiếu đánh giá';
  END $$;

  -- g. Báo cáo và hàm chọn người phỏng vấn đi theo phạm vi; họ tên nhân viên không mở ra họ tên ứng viên.
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE n int;
  BEGIN
    SELECT so_vao_phong_van INTO n FROM tuyen_dung.v_pheu_tuyen_dung WHERE vi_tri_id = current_setting('pv.vt')::uuid;
    IF n < 1 THEN RAISE EXCEPTION 'LỖI: phễu không đếm đơn đã vào phỏng vấn'; END IF;
    SELECT count(*) INTO n FROM tuyen_dung.v_pheu_tuyen_dung WHERE vi_tri_id = current_setting('pv.vt_kd')::uuid;
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: chuyên viên CNTT thấy phễu của tin phòng Kinh doanh'; END IF;
    SELECT count(*) INTO n FROM tuyen_dung.nguoi_phong_van_duoc_chon(current_setting('pv.vt')::uuid);
    IF n <> 2 THEN RAISE EXCEPTION 'LỖI: tin CNTT phải có 2 người chọn được làm người phỏng vấn, thực tế %', n; END IF;
    SELECT count(*) INTO n FROM tuyen_dung.nguoi_phong_van_duoc_chon(current_setting('pv.vt_kd')::uuid);
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: liệt kê được người phỏng vấn của tin ngoài phạm vi'; END IF;
    SELECT count(*) INTO n FROM core.ten_nhan_vien(ARRAY[current_setting('pv.ha')::uuid, current_setting('pv.truong')::uuid]);
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: ten_nhan_vien trả cả họ tên ứng viên'; END IF;
    RAISE NOTICE '   OK: báo cáo và danh sách người phỏng vấn theo phạm vi; ten_nhan_vien chỉ trả nhân viên';
  END $$;
ROLLBACK;

\echo ''
\echo '--- 29. Role sao lưu: đọc mọi dòng kể cả bảng có RLS (pg_dump chạy được), không ghi được gì'
BEGIN;
  SET LOCAL ROLE dis_sao_luu;
  -- Như pg_dump: row_security = off — role không vượt được RLS thì báo lỗi thay vì lọc bớt dòng.
  SET LOCAL row_security = off;
  DO $$
  BEGIN
    PERFORM count(*) FROM core.ma_xac_thuc;
    PERFORM count(*) FROM core.nguoi_dung;
    PERFORM count(*) FROM ho_so.ho_so_cv;
    BEGIN
      UPDATE core.nguoi_dung SET ho_ten = ho_ten WHERE false;
      RAISE EXCEPTION 'LỖI: role sao lưu sửa được dữ liệu';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    RAISE NOTICE '   OK: dis_sao_luu đọc được bảng có RLS, không ghi được';
  END $$;
ROLLBACK;

\echo '--- 30. Sửa thông tin trích xuất: chỉ qua hàm, tạo bản mới giữ bản AI, đúng người, đơn đã chấm quay về chấm lại'
-- Trước 0014 ứng viên UPDATE / INSERT / DELETE thẳng được bản trích của AI (sửa là mất bản gốc); chuyên viên ghi thẳng
-- được cv_ky_nang. Giờ mọi lần sửa đi qua ho_so.sua_trich_xuat (SECURITY DEFINER).
BEGIN;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  DECLARE v_cv uuid; v_cu uuid; v_moi uuid; kq jsonb; r record; n int;
  BEGIN
    SELECT cv_id INTO v_cv FROM ho_so.ho_so_cv WHERE ten_tep = 'CV_PhamThuHa.pdf';
    SELECT trich_xuat_id INTO v_cu FROM ho_so.thong_tin_trich_xuat WHERE cv_id = v_cv AND la_ban_moi_nhat;
    BEGIN
      UPDATE ho_so.thong_tin_trich_xuat SET tom_tat = 'sửa thẳng' WHERE trich_xuat_id = v_cu;
      RAISE EXCEPTION 'LỖI: ứng viên vẫn sửa thẳng được bản trích của AI';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      DELETE FROM ho_so.cv_ky_nang WHERE trich_xuat_id = v_cu;
      RAISE EXCEPTION 'LỖI: ứng viên vẫn xoá thẳng được kỹ năng AI đọc';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      PERFORM ho_so.sua_trich_xuat(v_cv, jsonb_build_object('ky_nang', jsonb_build_array(gen_random_uuid())));
      RAISE EXCEPTION 'LỖI: nhận kỹ năng không có trong danh mục';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    -- Giữ Java (AI đọc), bỏ Spring Boot / PostgreSQL / Git, thêm Docker; 5 năm, thạc sĩ, IELTS 7.0.
    kq := ho_so.sua_trich_xuat(v_cv, jsonb_build_object(
      'so_nam_kinh_nghiem', 5, 'bac_hoc', 'thac_si', 'ghi_chu', 'CV ghi thiếu',
      'ky_nang', (SELECT jsonb_agg(ky_nang_id) FROM danh_muc.ky_nang WHERE ten_chuan IN ('Java', 'Docker')),
      'ngoai_ngu', jsonb_build_array(jsonb_build_object('ma_ngon_ngu', 'en', 'ten_chung_chi', 'IELTS', 'diem', 7.0))));
    v_moi := (kq ->> 'trich_xuat_id')::uuid;
    IF (kq ->> 'so_don_cham_lai')::int <> 1 THEN RAISE EXCEPTION 'LỖI: đơn đã chấm phải quay về chấm lại: %', kq; END IF;
    SELECT * INTO r FROM ho_so.thong_tin_trich_xuat WHERE trich_xuat_id = v_moi;
    IF NOT r.la_ban_moi_nhat OR r.nguon_trich_xuat <> 'ung_vien_sua' OR r.sua_tu_id <> v_cu
       OR r.nguoi_sua_id <> current_setting('app.nguoi_dung_id')::uuid OR r.ho_ten_tren_cv <> 'Phạm Thu Hà' THEN
      RAISE EXCEPTION 'LỖI: bản sửa sai nguồn / người / bản gốc: %', r;
    END IF;
    IF (SELECT la_ban_moi_nhat FROM ho_so.thong_tin_trich_xuat WHERE trich_xuat_id = v_cu) THEN
      RAISE EXCEPTION 'LỖI: bản AI vẫn là bản mới nhất';
    END IF;
    SELECT count(*) INTO n FROM ho_so.cv_ky_nang WHERE trich_xuat_id = v_cu;
    IF n <> 4 THEN RAISE EXCEPTION 'LỖI: bản AI phải giữ nguyên 4 kỹ năng, còn %', n; END IF;
    SELECT string_agg(k.ten_chuan || ':' || c.nguon_trich_xuat || ':' || c.do_khop_danh_muc, ',' ORDER BY k.ten_chuan)
      INTO STRICT r FROM ho_so.cv_ky_nang c JOIN danh_muc.ky_nang k USING (ky_nang_id) WHERE c.trich_xuat_id = v_moi;
    IF r.string_agg <> 'Docker:ung_vien_sua:1.0000,Java:ai_trich_xuat:1.0000' THEN
      RAISE EXCEPTION 'LỖI: kỹ năng của bản sửa sai: %', r.string_agg;
    END IF;
    RAISE NOTICE '   OK: ứng viên không sửa thẳng được; sửa qua hàm tạo bản mới đứng tên mình, bản AI giữ nguyên';
  END $$;
  -- Bước chấm (view khuyết danh) dùng đúng bản sửa; đơn về dang_sang_loc.
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE r record; t text;
  BEGIN
    SELECT h.* INTO r FROM ho_so.v_ho_so_khuyet_danh h
      JOIN ho_so.ho_so_cv cv USING (cv_id) WHERE cv.ten_tep = 'CV_PhamThuHa.pdf';
    IF r.so_nam_kinh_nghiem <> 5.0 OR r.bac_hoc_cao_nhat <> 5 OR r.diem_ngoai_ngu IS NULL
       OR cardinality(r.cac_ky_nang) <> 2 OR cardinality(r.cac_ky_nang_dong_nghia) IS NOT NULL THEN
      RAISE EXCEPTION 'LỖI: view khuyết danh không đọc đúng bản sửa: %', r;
    END IF;
    SELECT d.trang_thai INTO t FROM tuyen_dung.don_ung_tuyen d JOIN ho_so.ho_so_cv cv USING (cv_id)
     WHERE cv.ten_tep = 'CV_PhamThuHa.pdf';
    IF t <> 'dang_sang_loc' THEN RAISE EXCEPTION 'LỖI: đơn đã chấm phải về dang_sang_loc, đang %', t; END IF;
    BEGIN
      INSERT INTO ho_so.thong_tin_trich_xuat (cv_id, phien_ban_mo_hinh_id, do_tin_cay, nguon_trich_xuat)
      SELECT cv_id, phien_ban_mo_hinh_id, 1, 'chuyen_vien_bo_sung' FROM ho_so.thong_tin_trich_xuat LIMIT 1;
      RAISE EXCEPTION 'LỖI: bản người sửa không có người đứng tên';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    RAISE NOTICE '   OK: bước chấm đọc bản sửa (5 năm, thạc sĩ, IELTS, 2 kỹ năng); bản người sửa phải có người đứng tên';
  END $$;
ROLLBACK;

BEGIN;
  -- Ứng viên khác, CV đang đọc dở, CV đã dùng cho đơn vào vòng phỏng vấn.
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_nam';
  DO $$
  BEGIN
    BEGIN
      PERFORM ho_so.sua_trich_xuat((SELECT cv_id FROM ho_so.ho_so_cv WHERE ten_tep = 'CV_DoQuangNam.pdf'), '{}');
      RAISE EXCEPTION 'LỖI: sửa được CV hệ thống còn đang đọc';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_owner;
  SELECT set_config('thu.cv_ha', :'cv_ha', true) \gset
  SET LOCAL ROLE dis_ung_vien;
  DO $$
  BEGIN
    BEGIN
      PERFORM ho_so.sua_trich_xuat(current_setting('thu.cv_ha')::uuid, '{}');
      RAISE EXCEPTION 'LỖI: ứng viên sửa được CV của người khác';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_truong_bo_phan;
  SET LOCAL app.nguoi_dung_id = :'id_truong';
  DO $$
  BEGIN
    BEGIN
      PERFORM ho_so.sua_trich_xuat(current_setting('thu.cv_ha')::uuid, '{}');
      RAISE EXCEPTION 'LỖI: trưởng bộ phận gọi được hàm sửa thông tin trích xuất';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_owner;
  UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'vao_vong_phong_van' WHERE cv_id = current_setting('thu.cv_ha')::uuid;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    BEGIN
      PERFORM ho_so.sua_trich_xuat(current_setting('thu.cv_ha')::uuid, '{"so_nam_kinh_nghiem": 9}');
      RAISE EXCEPTION 'LỖI: ứng viên sửa được CV của đơn đã vào vòng phỏng vấn';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
  END $$;
  -- Chuyên viên trong phạm vi: sửa được, gỡ cờ kiểm tra tay; đơn đã qua sàng lọc giữ nguyên trạng thái.
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  DECLARE kq jsonb; r record;
  BEGIN
    BEGIN
      INSERT INTO ho_so.cv_ky_nang (trich_xuat_id, ten_tho)
      SELECT trich_xuat_id, 'x' FROM ho_so.thong_tin_trich_xuat WHERE cv_id = current_setting('thu.cv_ha')::uuid LIMIT 1;
      RAISE EXCEPTION 'LỖI: chuyên viên vẫn ghi thẳng được cv_ky_nang';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    kq := ho_so.sua_trich_xuat(current_setting('thu.cv_ha')::uuid, '{"so_nam_kinh_nghiem": null, "bac_hoc": "dai_hoc"}');
    SELECT * INTO r FROM ho_so.thong_tin_trich_xuat WHERE trich_xuat_id = (kq ->> 'trich_xuat_id')::uuid;
    IF r.nguon_trich_xuat <> 'chuyen_vien_bo_sung' OR r.can_kiem_tra_tay OR (kq ->> 'so_don_cham_lai')::int <> 0
       OR r.du_lieu_tho -> 'so_nam_kinh_nghiem' <> 'null'::jsonb THEN
      RAISE EXCEPTION 'LỖI: bản chuyên viên sửa sai: % / %', r, kq;
    END IF;
    BEGIN
      PERFORM ho_so.sua_trich_xuat((SELECT cv_id FROM ho_so.ho_so_cv WHERE ten_tep = 'CV_DoQuangNam.pdf'), '{}');
      RAISE EXCEPTION 'LỖI: chuyên viên sửa được CV ngoài phạm vi (chưa nộp vào tin nào của mình)';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    RAISE NOTICE '   OK: người khác / trưởng bộ phận / CV đang đọc / đơn đã phỏng vấn bị chặn; chuyên viên sửa được, gỡ cờ';
  END $$;
ROLLBACK;

\echo '--- 31. Quản trị người dùng: mời, gán vai trò, khoá chỉ qua hàm, chỉ quản trị viên; đề xuất kỹ năng chưa duyệt'
BEGIN;
  SET LOCAL ROLE dis_owner;
  -- Một phiên đang mở của chuyên viên: đổi vai trò / khoá phải thu hồi nó.
  INSERT INTO core.phien_dang_nhap (nguoi_dung_id, token_hash, het_han_luc)
  VALUES (:'id_cv', sha256('phien-thu-31'), now() + interval '1 day');
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    BEGIN
      PERFORM core.moi_nhan_vien('Kẻ Lạ', 'ke.la@congty.vn', NULL, '[{"ma_vai_tro": "quan_tri"}]');
      RAISE EXCEPTION 'LỖI: chuyên viên mời được nhân viên';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id)
      SELECT core.nguoi_dung_hien_tai(), vai_tro_id FROM core.vai_tro WHERE ma_vai_tro = 'quan_tri';
      RAISE EXCEPTION 'LỖI: chuyên viên tự gán được quyền quản trị';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    -- Đề xuất kỹ năng: mới thì chưa duyệt; trùng (không dấu, hoa thường, cả từ đồng nghĩa) thì trả kỹ năng có sẵn.
    IF (SELECT trang_thai FROM danh_muc.de_xuat_ky_nang('Apache  Airflow-thu')) <> 'da_de_xuat'
       OR (SELECT trang_thai FROM danh_muc.de_xuat_ky_nang('apache airflow-THU')) <> 'cho_duyet'
       OR (SELECT trang_thai FROM danh_muc.de_xuat_ky_nang('python')) <> 'da_co' THEN
      RAISE EXCEPTION 'LỖI: đề xuất kỹ năng trả sai trạng thái';
    END IF;
    IF (SELECT da_duyet FROM danh_muc.ky_nang WHERE ten_chuan = 'Apache Airflow-thu') THEN
      RAISE EXCEPTION 'LỖI: kỹ năng đề xuất đã được duyệt sẵn';
    END IF;
  END $$;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    BEGIN
      PERFORM danh_muc.de_xuat_ky_nang('Rác');
      RAISE EXCEPTION 'LỖI: ứng viên đề xuất được kỹ năng';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;

  SET LOCAL ROLE dis_quan_tri;
  SELECT set_config('app.nguoi_dung_id', :'id_qt', true), set_config('thu.id_cv', :'id_cv', true),
         set_config('thu.id_ha', :'id_ha', true) \gset
  DO $$
  DECLARE v_moi uuid; v_cntt uuid; r record; n int;
  BEGIN
    SELECT phong_ban_id INTO v_cntt FROM core.phong_ban WHERE ma_phong_ban = 'CNTT';
    v_moi := core.moi_nhan_vien('Nguyễn Mới Vào', 'Moi.Vao@CongTy.vn', v_cntt,
               jsonb_build_array(jsonb_build_object('ma_vai_tro', 'tuyen_dung', 'pham_vi_phong_ban_id', v_cntt)));
    SELECT * INTO r FROM core.nguoi_dung WHERE nguoi_dung_id = v_moi;
    IF r.trang_thai <> 'cho_kich_hoat' OR r.nguon_tai_khoan <> 'quan_tri_tao' OR r.mat_khau_hash IS NOT NULL
       OR r.email <> 'moi.vao@congty.vn' THEN
      RAISE EXCEPTION 'LỖI: tài khoản mời sai: %', r;
    END IF;
    SELECT count(*) INTO n FROM core.v_nguoi_dung_vai_tro WHERE nguoi_dung_id = v_moi;
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: tài khoản mời phải có đúng 1 vai trò, có %', n; END IF;
    BEGIN
      PERFORM core.moi_nhan_vien('Trùng', 'moi.vao@congty.vn', NULL, '[{"ma_vai_tro": "tuyen_dung"}]');
      RAISE EXCEPTION 'LỖI: mời trùng email';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    -- Gửi lại: vừa mời xong thì chặn (2 phút); tài khoản đang hoạt động thì là thư đặt lại mật khẩu.
    BEGIN
      PERFORM core.gui_lai_thu_tai_khoan(v_moi);
      RAISE EXCEPTION 'LỖI: gửi lại thư mời ngay sau khi mời';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    IF core.gui_lai_thu_tai_khoan(current_setting('thu.id_ha')::uuid) <> 'dat_lai_mat_khau' THEN
      RAISE EXCEPTION 'LỖI: tài khoản đang hoạt động phải nhận thư đặt lại mật khẩu';
    END IF;
    -- Chỉ ba vai trò nội bộ; tài khoản ứng viên không kiêm vai trò nội bộ.
    BEGIN
      PERFORM core.dat_vai_tro_noi_bo(v_moi, '[{"ma_vai_tro": "dich_vu_ai"}]');
      RAISE EXCEPTION 'LỖI: gán được vai trò dịch vụ AI';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
      PERFORM core.dat_vai_tro_noi_bo(current_setting('thu.id_ha')::uuid, '[{"ma_vai_tro": "tuyen_dung"}]');
      RAISE EXCEPTION 'LỖI: tài khoản ứng viên nhận được vai trò nội bộ';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    -- Không tự gỡ / tự khoá.
    BEGIN
      PERFORM core.dat_vai_tro_noi_bo(core.nguoi_dung_hien_tai(), '[{"ma_vai_tro": "tuyen_dung"}]');
      RAISE EXCEPTION 'LỖI: tự gỡ được quyền quản trị';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
      PERFORM core.khoa_tai_khoan(core.nguoi_dung_hien_tai(), true);
      RAISE EXCEPTION 'LỖI: tự khoá được chính mình';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    -- Đổi vai trò của chuyên viên: thêm trưởng bộ phận có hạn; phiên đang mở bị thu hồi.
    n := core.dat_vai_tro_noi_bo(current_setting('thu.id_cv')::uuid, jsonb_build_array(
           jsonb_build_object('ma_vai_tro', 'tuyen_dung', 'pham_vi_phong_ban_id', v_cntt),
           jsonb_build_object('ma_vai_tro', 'truong_bo_phan', 'pham_vi_phong_ban_id', v_cntt,
                              'hieu_luc_den', now() + interval '30 days')));
    IF n <> 2 THEN RAISE EXCEPTION 'LỖI: chuyên viên phải còn 2 vai trò nội bộ, có %', n; END IF;
    IF EXISTS (SELECT 1 FROM core.phien_dang_nhap WHERE nguoi_dung_id = current_setting('thu.id_cv')::uuid
                AND thu_hoi_luc IS NULL) THEN
      RAISE EXCEPTION 'LỖI: đổi vai trò mà phiên cũ vẫn mở';
    END IF;
    -- Khoá / mở khoá.
    IF core.khoa_tai_khoan(current_setting('thu.id_cv')::uuid, true) <> 'da_khoa'
       OR core.khoa_tai_khoan(current_setting('thu.id_cv')::uuid, false) <> 'dang_hoat_dong'
       OR core.khoa_tai_khoan(v_moi, true) <> 'da_khoa' OR core.khoa_tai_khoan(v_moi, false) <> 'cho_kich_hoat' THEN
      RAISE EXCEPTION 'LỖI: khoá / mở khoá sai trạng thái';
    END IF;
    -- Quản trị viên duyệt kỹ năng đề xuất (danh_muc: quyền bảng có sẵn).
    UPDATE danh_muc.ky_nang SET da_duyet = true WHERE ten_chuan = 'Apache Airflow-thu';
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: quản trị viên không duyệt được kỹ năng'; END IF;
    RAISE NOTICE '   OK: chỉ quản trị viên mời / gán / khoá; ba vai trò nội bộ; không tự gỡ, tự khoá; phiên bị thu hồi';
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  BEGIN
    IF (SELECT count(*) FROM core.thu_cho_gui t JOIN core.nguoi_dung nd USING (nguoi_dung_id)
         WHERE nd.email = 'moi.vao@congty.vn' AND t.loai_thu = 'moi_nhan_vien') <> 1 THEN
      RAISE EXCEPTION 'LỖI: phải có đúng 1 thư mời';
    END IF;
    RAISE NOTICE '   OK: thư mời xếp cùng giao dịch; đề xuất kỹ năng chỉ cho chuyên viên / trưởng bộ phận, chưa duyệt';
  END $$;
ROLLBACK;

\echo '--- 32. Tham số có hiệu lực; dọn hồ sơ hết hạn lưu: ẩn danh, xoá tệp, chỉ worker / quản trị viên gọi được'
BEGIN;
  SET LOCAL ROLE dis_owner;
  -- Ngưỡng tô màu đọc từ tham số: đặt ngưỡng trên mọi điểm có thể → không đơn nào "rất phù hợp".
  INSERT INTO danh_muc.tham_so_he_thong (ma_tham_so, gia_tri, kieu_du_lieu, mo_ta)
  VALUES ('cham_diem.nguong_hien_thi', '{"phu_hop": 100.5, "rat_phu_hop": 101}', 'doi_tuong', 'thử')
  ON CONFLICT (ma_tham_so) DO UPDATE SET gia_tri = EXCLUDED.gia_tri;
  -- Nam (không có đơn) hoạt động lần cuối 3 năm trước → quá hạn lưu 24 tháng.
  UPDATE core.nguoi_dung SET ngay_tao = now() - interval '3 years', lan_dang_nhap_cuoi = now() - interval '3 years'
   WHERE email = 'nam.do@email.vn';
  UPDATE ho_so.ho_so_cv SET ngay_tai_len = now() - interval '3 years' WHERE ten_tep = 'CV_DoQuangNam.pdf';
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    IF EXISTS (SELECT 1 FROM tuyen_dung.v_bang_xep_hang WHERE nhan_hien_thi <> 'can_xem_xet_them' AND diem_tong IS NOT NULL) THEN
      RAISE EXCEPTION 'LỖI: nhãn tô màu không theo tham số cham_diem.nguong_hien_thi';
    END IF;
    BEGIN
      PERFORM core.don_dep_het_han();
      RAISE EXCEPTION 'LỖI: chuyên viên chạy được việc dọn hồ sơ';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_dich_vu_ai;
  DO $$
  DECLARE r record; v_cv uuid; n int;
  BEGIN
    SELECT * INTO r FROM core.don_dep_het_han();
    IF r.so_ung_vien <> 1 OR r.so_cv <> 1 THEN RAISE EXCEPTION 'LỖI: phải ẩn danh đúng Nam và CV của Nam: %', r; END IF;
    SELECT t.cv_id INTO v_cv FROM ho_so.tep_can_xoa(100) t;
    IF v_cv IS NULL OR (SELECT count(*) FROM ho_so.tep_can_xoa(100)) <> 1 THEN
      RAISE EXCEPTION 'LỖI: phải có đúng một tệp cần xoá';
    END IF;
    IF NOT ho_so.danh_dau_da_xoa_tep(v_cv) THEN RAISE EXCEPTION 'LỖI: không đánh dấu được tệp đã xoá'; END IF;
    SELECT count(*) INTO n FROM ho_so.tep_can_xoa(100);
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: tệp đã xoá vẫn trong danh sách'; END IF;
    -- Chạy lại: không làm gì thêm.
    SELECT * INTO r FROM core.don_dep_het_han();
    IF r.so_ung_vien <> 0 THEN RAISE EXCEPTION 'LỖI: chạy lại vẫn ẩn danh thêm: %', r; END IF;
    BEGIN
      PERFORM 1 FROM core.nguoi_dung LIMIT 1;
      RAISE EXCEPTION 'LỖI: dịch vụ AI đọc được bảng tài khoản';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE r record;
  BEGIN
    SELECT nd.ho_ten, nd.trang_thai, uv.ngay_het_han_luu INTO r
      FROM core.nguoi_dung nd JOIN core.ung_vien uv USING (nguoi_dung_id) WHERE nd.email LIKE 'an.danh.%' LIMIT 1;
    IF r.ho_ten <> 'Đã ẩn danh' OR r.trang_thai <> 'da_khoa' THEN RAISE EXCEPTION 'LỖI: Nam chưa được ẩn danh: %', r; END IF;
    -- Hà đang có đơn: không có hạn, không bị đụng tới.
    IF (SELECT uv.ngay_het_han_luu FROM core.ung_vien uv JOIN core.nguoi_dung nd USING (nguoi_dung_id)
         WHERE nd.email = 'ha.pham@email.vn') IS NOT NULL THEN
      RAISE EXCEPTION 'LỖI: ứng viên đang có đơn mà vẫn có hạn lưu';
    END IF;
    RAISE NOTICE '   OK: ngưỡng tô màu theo tham số; hồ sơ quá hạn bị ẩn danh, tệp được đánh dấu xoá; đơn đang xử lý giữ nguyên';
  END $$;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    BEGIN
      PERFORM * FROM ho_so.tep_can_xoa(1);
      RAISE EXCEPTION 'LỖI: ứng viên xem được danh sách tệp cần xoá';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
ROLLBACK;

\echo '--- 33. Nhắc lịch phỏng vấn: một thư mỗi lần mời cho ứng viên và người phỏng vấn, chỉ tiến trình gửi thư gọi'
BEGIN;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE v_don uuid; v_l uuid; v_xa uuid;
  BEGIN
    SELECT d.don_id INTO v_don FROM tuyen_dung.don_ung_tuyen d JOIN ho_so.ho_so_cv cv USING (cv_id)
     WHERE cv.ten_tep = 'CV_PhamThuHa.pdf';
    -- Buổi đã gửi thư mời, còn 3 giờ → nhắc; buổi còn 3 ngày → chưa nhắc.
    INSERT INTO tuyen_dung.lich_phong_van (don_id, vong_phong_van, thoi_gian_bat_dau, thoi_luong_phut, hinh_thuc,
                                           dia_diem_hoac_link, nguoi_tao_id, trang_thai, lan_moi)
    VALUES (v_don, 1, now() + interval '3 hours', 60, 'truc_tiep', 'Phòng họp A',
            (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'cvtuyendung@congty.vn'), 'cho_xac_nhan', 1)
    RETURNING lich_id INTO v_l;
    INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id, khoang_thoi_gian)
    VALUES (v_l, (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'truongbp.cntt@congty.vn'), 'empty'::tstzrange);
    INSERT INTO tuyen_dung.lich_phong_van (don_id, vong_phong_van, thoi_gian_bat_dau, thoi_luong_phut, hinh_thuc,
                                           dia_diem_hoac_link, nguoi_tao_id, trang_thai, lan_moi)
    VALUES (v_don, 2, now() + interval '3 days', 60, 'truc_tuyen', 'https://meet.vidu/x',
            (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'cvtuyendung@congty.vn'), 'cho_xac_nhan', 1);
  END $$;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    BEGIN
      PERFORM core.xep_thu_nhac_phong_van();
      RAISE EXCEPTION 'LỖI: chuyên viên gọi được hàm xếp thư nhắc';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_gui_thu;
  DO $$
  DECLARE n int;
  BEGIN
    n := core.xep_thu_nhac_phong_van();
    IF n <> 2 THEN RAISE EXCEPTION 'LỖI: phải xếp 2 thư nhắc (ứng viên + người phỏng vấn), xếp %', n; END IF;
    n := core.xep_thu_nhac_phong_van();
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: gọi lại vẫn xếp thêm % thư nhắc', n; END IF;
  END $$;
  SET LOCAL ROLE dis_owner;
  -- Đổi giờ (gửi lại thư mời, lan_moi tăng) → nhắc lại theo giờ mới.
  UPDATE tuyen_dung.lich_phong_van SET lan_moi = 2, thoi_gian_bat_dau = now() + interval '5 hours'
   WHERE vong_phong_van = 1 AND dia_diem_hoac_link = 'Phòng họp A';
  SET LOCAL ROLE dis_gui_thu;
  DO $$
  BEGIN
    IF core.xep_thu_nhac_phong_van() <> 2 THEN RAISE EXCEPTION 'LỖI: đổi giờ mà không nhắc lại'; END IF;
    RAISE NOTICE '   OK: nhắc một lần mỗi lần mời, cho ứng viên và người phỏng vấn; buổi còn xa chưa nhắc; chỉ tiến trình gửi thư gọi';
  END $$;
ROLLBACK;

\echo '--- 34. Dọn tệp lô nhập: dòng quá hạn chưa xác nhận bị bỏ qua; tệp không thành CV bị xoá, gỡ liên hệ; chỉ worker gọi'
BEGIN;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE v_lo uuid; v_cv record;
  BEGIN
    INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep)
    VALUES ((SELECT vi_tri_id FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'CNTT-2026-001'), 'topcv',
            (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'cvtuyendung@congty.vn'), 4)
    RETURNING lo_id INTO v_lo;
    SELECT cv.cv_id, cv.ung_vien_id, cv.khoa_luu_tru, d.don_id INTO v_cv
      FROM ho_so.ho_so_cv cv JOIN tuyen_dung.don_ung_tuyen d ON d.cv_id = cv.cv_id WHERE cv.ten_tep = 'CV_PhamThuHa.pdf';
    -- a. bỏ qua 40 ngày trước → xoá; b. đọc xong 40 ngày trước, chưa ai xác nhận → tự bỏ qua rồi xoá;
    -- c. bỏ qua hôm qua → còn giữ; d. đã nhập, tệp là tệp của CV → không đụng.
    INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep,
                                         trang_thai, loi, ho_ten_doc_duoc, email_doc_duoc, ngay_xac_nhan, ngay_tao)
    VALUES (v_lo, 1, 'a.pdf', 'lo/thu34-a.pdf', 'pdf', 100, decode(repeat('a1', 32), 'hex'), 'bo_qua', 'Trùng',
            'Người A', 'nguoi.a@email.vn', now() - interval '40 days', now() - interval '41 days'),
           (v_lo, 2, 'b.pdf', 'lo/thu34-b.pdf', 'pdf', 100, decode(repeat('b2', 32), 'hex'), 'da_doc', NULL,
            'Người B', 'nguoi.b@email.vn', NULL, now() - interval '40 days'),
           (v_lo, 3, 'c.pdf', 'lo/thu34-c.pdf', 'pdf', 100, decode(repeat('c3', 32), 'hex'), 'bo_qua', 'Trùng',
            'Người C', NULL, now() - interval '1 day', now() - interval '2 days');
    INSERT INTO tuyen_dung.dong_lo_nhap (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep,
                                         trang_thai, ung_vien_id, cv_id, don_id, ngay_xac_nhan, ngay_tao)
    SELECT v_lo, 4, 'd.pdf', v_cv.khoa_luu_tru, 'pdf', 100, decode(repeat('d4', 32), 'hex'), 'da_nhap',
           v_cv.ung_vien_id, v_cv.cv_id, v_cv.don_id, now() - interval '60 days', now() - interval '60 days'
     WHERE NOT EXISTS (SELECT 1 FROM tuyen_dung.dong_lo_nhap x WHERE x.khoa_luu_tru = v_cv.khoa_luu_tru);
  END $$;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    BEGIN
      PERFORM * FROM tuyen_dung.tep_lo_nhap_can_xoa(10);
      RAISE EXCEPTION 'LỖI: chuyên viên xem được danh sách tệp lô nhập cần xoá';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    BEGIN
      PERFORM tuyen_dung.bo_qua_dong_lo_qua_han();
      RAISE EXCEPTION 'LỖI: chuyên viên gọi thẳng được bước bỏ qua dòng quá hạn';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_dich_vu_ai;
  DO $$
  DECLARE r record; v_ds text[]; v_id uuid;
  BEGIN
    SELECT * INTO r FROM core.don_dep_het_han();
    IF r.so_dong_lo_qua_han <> 1 THEN RAISE EXCEPTION 'LỖI: phải tự bỏ qua đúng dòng b: %', r; END IF;
    SELECT array_agg(t.khoa_luu_tru ORDER BY t.khoa_luu_tru) INTO v_ds FROM tuyen_dung.tep_lo_nhap_can_xoa(10) t;
    IF v_ds IS DISTINCT FROM ARRAY['lo/thu34-a.pdf', 'lo/thu34-b.pdf'] THEN
      RAISE EXCEPTION 'LỖI: tệp cần xoá phải là a, b (không c còn hạn, không d là tệp CV): %', v_ds;
    END IF;
    FOR v_id IN SELECT t.dong_id FROM tuyen_dung.tep_lo_nhap_can_xoa(10) t LOOP
      IF NOT tuyen_dung.danh_dau_da_xoa_tep_lo(v_id) THEN RAISE EXCEPTION 'LỖI: không đánh dấu được'; END IF;
    END LOOP;
    IF EXISTS (SELECT 1 FROM tuyen_dung.tep_lo_nhap_can_xoa(10)) THEN RAISE EXCEPTION 'LỖI: tệp đã xoá còn trong danh sách'; END IF;
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  BEGIN
    IF EXISTS (SELECT 1 FROM tuyen_dung.dong_lo_nhap WHERE khoa_luu_tru IN ('lo/thu34-a.pdf', 'lo/thu34-b.pdf')
                AND (ngay_xoa_tep IS NULL OR ho_ten_doc_duoc IS NOT NULL OR email_doc_duoc IS NOT NULL)) THEN
      RAISE EXCEPTION 'LỖI: dòng đã xoá tệp vẫn giữ liên hệ đọc được';
    END IF;
    IF (SELECT trang_thai FROM tuyen_dung.dong_lo_nhap WHERE khoa_luu_tru = 'lo/thu34-b.pdf') <> 'bo_qua' THEN
      RAISE EXCEPTION 'LỖI: dòng quá hạn chưa bị bỏ qua';
    END IF;
    IF (SELECT ho_ten_doc_duoc FROM tuyen_dung.dong_lo_nhap WHERE khoa_luu_tru = 'lo/thu34-c.pdf') IS NULL THEN
      RAISE EXCEPTION 'LỖI: dòng còn hạn giữ bị gỡ liên hệ';
    END IF;
    RAISE NOTICE '   OK: dòng quá hạn tự bỏ qua; tệp không thành CV bị xoá sau hạn giữ, gỡ liên hệ; tệp của CV không đụng';
  END $$;
ROLLBACK;

\echo '--- 35. Ứng viên tự xoá dữ liệu: còn đơn chưa khép thì từ chối; xoá xong là ẩn danh hết, phiên thu hồi, tệp vào hàng xoá'
BEGIN;
  SET LOCAL ROLE dis_owner;
  SELECT core.tao_phien(:'id_nam', sha256('phien-nam-thu35'), now() + interval '1 day', NULL, NULL);
  INSERT INTO core.thong_bao (nguoi_dung_id, loai_thong_bao, tieu_de, noi_dung)
  VALUES (:'id_nam', 'he_thong', 'Chào Nam', 'Thông báo thử');
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    BEGIN
      PERFORM core.xoa_du_lieu_cua_toi();
      RAISE EXCEPTION 'LỖI: chuyên viên gọi được hàm tự xoá dữ liệu';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    BEGIN
      PERFORM core.xoa_du_lieu_cua_toi();
      RAISE EXCEPTION 'LỖI: ứng viên còn đơn đang xử lý mà xoá được dữ liệu';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
      PERFORM core.an_danh_ung_vien(gen_random_uuid());
      RAISE EXCEPTION 'LỖI: ứng viên gọi thẳng được hàm ẩn danh';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL app.nguoi_dung_id = :'id_nam';
  DO $$
  DECLARE v jsonb;
  BEGIN
    v := core.xoa_du_lieu_cua_toi();
    IF (v ->> 'so_cv')::int <> 1 THEN RAISE EXCEPTION 'LỖI: phải xoá mềm đúng CV của Nam: %', v; END IF;
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE r record;
  BEGIN
    SELECT nd.ho_ten, nd.email::text AS email, nd.so_dien_thoai, nd.trang_thai, uv.ngay_sinh, uv.ngay_het_han_luu INTO r
      FROM core.nguoi_dung nd JOIN core.ung_vien uv USING (nguoi_dung_id) WHERE nd.nguoi_dung_id = current_setting('app.nguoi_dung_id')::uuid;
    IF r.ho_ten <> 'Đã ẩn danh' OR r.email NOT LIKE 'an.danh.%' OR r.so_dien_thoai IS NOT NULL OR r.trang_thai <> 'da_khoa'
       OR r.ngay_sinh IS NOT NULL OR r.ngay_het_han_luu >= CURRENT_DATE THEN
      RAISE EXCEPTION 'LỖI: Nam chưa được ẩn danh đủ: %', r;
    END IF;
    IF EXISTS (SELECT 1 FROM ho_so.ho_so_cv cv JOIN core.ung_vien uv USING (ung_vien_id)
                WHERE uv.nguoi_dung_id = current_setting('app.nguoi_dung_id')::uuid
                  AND (cv.ten_tep LIKE '%Nam%' OR cv.ngay_xoa IS NULL)) THEN
      RAISE EXCEPTION 'LỖI: CV của Nam còn tên tệp gốc hoặc chưa xoá mềm';
    END IF;
    IF EXISTS (SELECT 1 FROM core.phien_dang_nhap WHERE nguoi_dung_id = current_setting('app.nguoi_dung_id')::uuid
                AND thu_hoi_luc IS NULL) THEN
      RAISE EXCEPTION 'LỖI: phiên của Nam chưa bị thu hồi';
    END IF;
    IF EXISTS (SELECT 1 FROM core.thong_bao WHERE nguoi_dung_id = current_setting('app.nguoi_dung_id')::uuid) THEN
      RAISE EXCEPTION 'LỖI: thông báo của Nam còn';
    END IF;
    IF EXISTS (SELECT 1 FROM audit.nhat_ky_hoat_dong
                WHERE coalesce(du_lieu_cu::text, '') || coalesce(du_lieu_moi::text, '') LIKE '%nam.do@email.vn%') THEN
      RAISE EXCEPTION 'LỖI: nhật ký còn email của Nam';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM audit.nhat_ky_hoat_dong WHERE doi_tuong = 'core.nguoi_dung'
                    AND doi_tuong_id = current_setting('app.nguoi_dung_id') AND hanh_dong = 'sua') THEN
      RAISE EXCEPTION 'LỖI: nhật ký không còn dòng ghi lần ẩn danh';
    END IF;
  END $$;
  SET LOCAL ROLE dis_dich_vu_ai;
  DO $$
  BEGIN
    IF (SELECT count(*) FROM ho_so.tep_can_xoa(100)) <> 1 THEN
      RAISE EXCEPTION 'LỖI: tệp CV của Nam phải vào hàng xoá ngay';
    END IF;
    RAISE NOTICE '   OK: còn đơn thì từ chối; xoá xong: ẩn danh tài khoản, CV, nhật ký, phiên, thông báo; tệp vào hàng xoá';
  END $$;
ROLLBACK;

\echo '--- 36. Quyết định dự phòng: đơn giữ ở đã phỏng vấn, ứng viên không thấy, chỉ trưởng bộ phận chốt được một lần'
SELECT d.don_id AS don_dp FROM tuyen_dung.don_ung_tuyen d JOIN core.ung_vien uv USING (ung_vien_id)
 WHERE uv.nguoi_dung_id = :'id_ha' LIMIT 1 \gset
BEGIN;
  SELECT set_config('dp.don', :'don_dp', true), set_config('dp.truong', :'id_truong', true);
  SET LOCAL ROLE dis_owner;
  UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'da_phong_van' WHERE don_id = :'don_dp';
  INSERT INTO tuyen_dung.lich_phong_van (don_id, vong_phong_van, thoi_gian_bat_dau, thoi_luong_phut, hinh_thuc,
                                         dia_diem_hoac_link, nguoi_tao_id, trang_thai, lan_moi)
  VALUES (:'don_dp', 1, now() - interval '3 hours', 60, 'truc_tiep', 'Phòng họp thử 36', :'id_cv', 'hoan_thanh', 1)
  RETURNING lich_id AS lich_dp \gset
  INSERT INTO tuyen_dung.nguoi_phong_van (lich_id, nguoi_dung_id, khoang_thoi_gian)
  VALUES (:'lich_dp', :'id_truong', 'empty'::tstzrange);
  INSERT INTO tuyen_dung.danh_gia_phong_van (lich_id, nguoi_danh_gia_id, diem_chuyen_mon, diem_thai_do, nhan_xet, de_xuat)
  VALUES (:'lich_dp', :'id_truong', 7, 8, 'Ổn, nhưng còn ứng viên tốt hơn', 'can_can_nhac');
  SET LOCAL ROLE dis_truong_bo_phan;
  SET LOCAL app.nguoi_dung_id = :'id_truong';
  INSERT INTO tuyen_dung.quyet_dinh_tuyen_dung (don_id, nguoi_quyet_dinh_id, ket_qua, ly_do)
  VALUES (:'don_dp', :'id_truong', 'du_phong', 'Xếp sau người trúng tuyển, giữ trong danh sách dự phòng');
  DO $$
  BEGIN
    IF (SELECT sum(so_du_phong) FROM tuyen_dung.v_pheu_tuyen_dung) <> 1 THEN
      RAISE EXCEPTION 'LỖI: phễu không đếm hồ sơ dự phòng';
    END IF;
    BEGIN
      UPDATE tuyen_dung.quyet_dinh_tuyen_dung SET ly_do = 'Sửa lý do mà vẫn dự phòng, không được'
       WHERE don_id = current_setting('dp.don')::uuid;
      RAISE EXCEPTION 'LỖI: sửa được quyết định dự phòng mà không chốt';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    IF EXISTS (SELECT 1 FROM tuyen_dung.quyet_dinh_tuyen_dung WHERE don_id = current_setting('dp.don')::uuid) THEN
      RAISE EXCEPTION 'LỖI: ứng viên thấy quyết định dự phòng';
    END IF;
  END $$;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    BEGIN
      UPDATE tuyen_dung.quyet_dinh_tuyen_dung SET ket_qua = 'trung_tuyen' WHERE don_id = current_setting('dp.don')::uuid;
      RAISE EXCEPTION 'LỖI: chuyên viên chốt được quyết định dự phòng';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_truong_bo_phan;
  SET LOCAL app.nguoi_dung_id = :'id_truong';
  DO $$
  DECLARE n int; v_ngay timestamptz;
  BEGIN
    SELECT ngay_quyet_dinh INTO v_ngay FROM tuyen_dung.quyet_dinh_tuyen_dung WHERE don_id = current_setting('dp.don')::uuid;
    UPDATE tuyen_dung.quyet_dinh_tuyen_dung
       SET ket_qua = 'trung_tuyen', ly_do = 'Người trúng tuyển từ chối nhận việc, gọi người dự phòng',
           muc_luong_de_xuat = 20000000, nguoi_quyet_dinh_id = current_setting('dp.truong')::uuid
     WHERE don_id = current_setting('dp.don')::uuid;
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n <> 1 THEN RAISE EXCEPTION 'LỖI: trưởng bộ phận không chốt được quyết định dự phòng'; END IF;
    UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = 'trung_tuyen' WHERE don_id = current_setting('dp.don')::uuid;
    -- Đã chốt: không còn là dự phòng, không sửa lại được (RLS lọc mất dòng).
    UPDATE tuyen_dung.quyet_dinh_tuyen_dung SET ket_qua = 'khong_trung_tuyen' WHERE don_id = current_setting('dp.don')::uuid;
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n <> 0 THEN RAISE EXCEPTION 'LỖI: sửa được quyết định đã chốt'; END IF;
  END $$;
  SET LOCAL ROLE dis_ung_vien;
  SET LOCAL app.nguoi_dung_id = :'id_ha';
  DO $$
  BEGIN
    IF (SELECT ket_qua FROM tuyen_dung.quyet_dinh_tuyen_dung WHERE don_id = current_setting('dp.don')::uuid)
       IS DISTINCT FROM 'trung_tuyen' THEN
      RAISE EXCEPTION 'LỖI: ứng viên không thấy kết quả sau khi chốt';
    END IF;
    UPDATE tuyen_dung.quyet_dinh_tuyen_dung SET ung_vien_phan_hoi = 'dong_y' WHERE don_id = current_setting('dp.don')::uuid;
    RAISE NOTICE '   OK: dự phòng giữ đơn ở đã phỏng vấn, ứng viên không thấy; chỉ trưởng bộ phận chốt, một lần; ứng viên đồng ý nhận việc được';
  END $$;
ROLLBACK;

\echo '--- 37. Nhập CV từ hộp thư: worker chỉ tạo lô qua hàm; đúng tin đang nhận hồ sơ, đứng tên người tạo tin; bỏ tệp đã nhận'
BEGIN;
  SET LOCAL ROLE dis_tuyen_dung;
  SET LOCAL app.nguoi_dung_id = :'id_cv';
  DO $$
  BEGIN
    BEGIN
      PERFORM tuyen_dung.nhan_cv_tu_hop_thu('CNTT-2026-001', now(), '[]');
      RAISE EXCEPTION 'LỖI: chuyên viên gọi được hàm nhận CV từ hộp thư';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
  END $$;
  SET LOCAL ROLE dis_dich_vu_ai;
  RESET app.nguoi_dung_id;
  DO $$
  DECLARE
    r jsonb;
    t1 jsonb := '{"ten_tep": "CV_A.pdf", "khoa_luu_tru": "cv/thu37-a.pdf", "dinh_dang": "pdf", "kich_thuoc_byte": 1000}'::jsonb
                || jsonb_build_object('ma_bam_tep', repeat('e1', 32));
    t2 jsonb := '{"ten_tep": "CV_B.docx", "khoa_luu_tru": "cv/thu37-b.docx", "dinh_dang": "docx", "kich_thuoc_byte": 2000}'::jsonb
                || jsonb_build_object('ma_bam_tep', repeat('e2', 32));
    t3 jsonb := '{"ten_tep": "CV_C.pdf", "khoa_luu_tru": "cv/thu37-c.pdf", "dinh_dang": "pdf", "kich_thuoc_byte": 3000}'::jsonb
                || jsonb_build_object('ma_bam_tep', repeat('e3', 32));
  BEGIN
    BEGIN
      INSERT INTO tuyen_dung.lo_nhap_cv (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep)
      SELECT vi_tri_id, 'email', nguoi_tao_id, 1 FROM tuyen_dung.vi_tri_tuyen_dung LIMIT 1;
      RAISE EXCEPTION 'LỖI: worker tự tạo được lô nhập';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
    r := tuyen_dung.nhan_cv_tu_hop_thu('cntt-2026-001', now(), jsonb_build_array(t1, t2));
    IF (r ->> 'so_tep')::int IS DISTINCT FROM 2 OR r ->> 'lo_id' IS NULL THEN RAISE EXCEPTION 'LỖI: thư đầu: %', r; END IF;
    r := tuyen_dung.nhan_cv_tu_hop_thu('CNTT-2026-999', now(), jsonb_build_array(t3));
    IF r ->> 'loi' IS DISTINCT FROM 'khong_tim_thay_tin' THEN RAISE EXCEPTION 'LỖI: mã lạ: %', r; END IF;
    r := tuyen_dung.nhan_cv_tu_hop_thu('CNTT-2026-002', now(), jsonb_build_array(t3));
    IF r ->> 'loi' IS DISTINCT FROM 'tin_khong_nhan_ho_so' THEN RAISE EXCEPTION 'LỖI: tin nháp nhận CV: %', r; END IF;
    -- Ứng viên gửi lại B kèm C: chỉ C thành lô mới, khoá của B trả về để worker xoá.
    r := tuyen_dung.nhan_cv_tu_hop_thu('CNTT-2026-001', now(), jsonb_build_array(t2, t3));
    IF (r ->> 'so_tep')::int IS DISTINCT FROM 1 OR r -> 'tep_trung' <> '["cv/thu37-b.docx"]' THEN
      RAISE EXCEPTION 'LỖI: thư gửi lại: %', r;
    END IF;
    r := tuyen_dung.nhan_cv_tu_hop_thu('CNTT-2026-001', now(), jsonb_build_array(t1));
    IF r ->> 'loi' IS DISTINCT FROM 'trung_tep' THEN RAISE EXCEPTION 'LỖI: thư đọc lại sinh lô mới: %', r; END IF;
  END $$;
  SET LOCAL ROLE dis_owner;
  DO $$
  DECLARE v_tao uuid; v_sai int; v_tb int;
  BEGIN
    SELECT nguoi_tao_id INTO v_tao FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'CNTT-2026-001';
    SELECT count(*) FILTER (WHERE lo.nguon_ung_tuyen <> 'email' OR lo.nguoi_nhap_id <> v_tao OR d.trang_thai <> 'cho_doc')
      INTO v_sai
      FROM tuyen_dung.dong_lo_nhap d JOIN tuyen_dung.lo_nhap_cv lo ON lo.lo_id = d.lo_id
     WHERE d.khoa_luu_tru LIKE 'cv/thu37-%';
    IF v_sai <> 0 OR (SELECT count(*) FROM tuyen_dung.dong_lo_nhap WHERE khoa_luu_tru LIKE 'cv/thu37-%') <> 3 THEN
      RAISE EXCEPTION 'LỖI: phải có đúng 3 dòng chờ đọc, lô nguồn email đứng tên người tạo tin';
    END IF;
    SELECT count(*) INTO v_tb FROM core.thong_bao
     WHERE nguoi_dung_id = v_tao AND tieu_de LIKE 'CV mới từ hộp thư%' AND lien_ket LIKE '/tin/%/nhap-cv'
       AND ngay_gui >= now() - interval '1 minute';
    IF v_tb <> 2 THEN RAISE EXCEPTION 'LỖI: người tạo tin phải nhận 2 thông báo (mỗi lô một), có %', v_tb; END IF;
    RAISE NOTICE '   OK: worker chỉ tạo lô qua hàm; mã tin không phân biệt hoa thường; tin nháp / mã lạ bị từ chối; tệp đã nhận bị bỏ';
  END $$;
ROLLBACK;

-- Dọn dữ liệu chỉ dùng cho phép thử.
SET ROLE dis_owner;
DELETE FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri IN ('CNTT-2026-002', 'KD-2026-001');
RESET ROLE;

\echo ''
\echo '===== Toàn bộ phép thử phân quyền đã chạy xong ====='
