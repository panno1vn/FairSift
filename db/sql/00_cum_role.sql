-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 00_cum_role.sql — Tạo các ROLE ở mức cụm (cluster) PostgreSQL
-- Đề tài 70: Hệ thống sàng lọc CV có tích hợp AI
-- Chạy MỘT LẦN bằng tài khoản superuser, TRƯỚC khi tạo database.
--   psql -U postgres -f db/sql/00_cum_role.sql
--
-- Mô hình phân quyền gồm hai tầng, tách bạch nhau:
--   * Tầng ứng dụng : bảng core.vai_tro / core.quyen / core.nguoi_dung_vai_tro
--                     — quyết định người dùng thấy được menu, nút bấm nào.
--   * Tầng database : các ROLE dưới đây + GRANT + Row Level Security
--                     — hàng rào cuối cùng, ứng dụng có lỗi cũng không vượt qua được.
--
-- Ứng dụng KHÔNG đăng nhập thẳng bằng role nghiệp vụ. Pool kết nối đăng nhập
-- bằng dis_app (LOGIN), mỗi request chạy:
--     SET LOCAL ROLE dis_tuyen_dung;               -- role theo vai trò người dùng
--     SET LOCAL app.nguoi_dung_id = '<uuid>';      -- danh tính cho RLS
-- Hết transaction thì mọi thứ tự trả về trạng thái cũ.
-- =====================================================================

-- --------------------------------------------------------------- chủ sở hữu
-- Sở hữu toàn bộ schema/bảng. NOLOGIN: không ai đăng nhập trực tiếp được,
-- chỉ dùng qua "SET ROLE" khi chạy migration.
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dis_owner') THEN
    CREATE ROLE dis_owner NOLOGIN;
  END IF;
END $$;

-- ------------------------------------------------- các role nghiệp vụ (NOLOGIN)
-- Tương ứng 1–1 với 5 tác nhân trong báo cáo (mục 2).
DO $$
DECLARE r text;
BEGIN
  FOREACH r IN ARRAY ARRAY[
      'dis_ung_vien',        -- Ứng viên
      'dis_tuyen_dung',      -- Chuyên viên tuyển dụng
      'dis_truong_bo_phan',  -- Trưởng bộ phận
      'dis_quan_tri',        -- Quản trị viên hệ thống
      'dis_dich_vu_ai',      -- Dịch vụ AI sàng lọc CV (tác nhân tự động)
      'dis_bao_cao',         -- Chỉ đọc: BI, thống kê, trích xuất báo cáo
      'dis_khach',           -- Người chưa đăng nhập: chỉ đọc tin đang đăng qua hai view công khai
      'dis_gui_thu'          -- Tiến trình gửi thư: chỉ đọc / cập nhật hàng đợi thư (giai đoạn 2 của đợt cải tiến 2)
  ] LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('CREATE ROLE %I NOLOGIN', r);
    END IF;
  END LOOP;
END $$;

-- ------------------------------------------------------ role đăng nhập của app
-- Pool kết nối của backend. Bản thân nó gần như không có quyền gì;
-- quyền thực sự đến từ SET ROLE sang một trong các role nghiệp vụ ở trên.
--
-- NOINHERIT là bắt buộc, không phải tuỳ chọn. Mặc định của PostgreSQL là
-- INHERIT: role thành viên tự động có TẤT CẢ quyền của các role cha cộng lại.
-- Nếu để mặc định thì dis_app sẽ gom quyền của cả 5 role nghiệp vụ, đọc được
-- mọi bảng mà không cần SET ROLE, và chính sách RLS cũng áp dụng theo kiểu hợp
-- của 5 role — tức là toàn bộ thiết kế phân quyền mất tác dụng.
-- Với NOINHERIT, dis_app chỉ có quyền sau khi SET ROLE một cách tường minh.
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dis_app') THEN
    CREATE ROLE dis_app LOGIN NOINHERIT
           PASSWORD 'doi_mat_khau_nay_khi_trien_khai'
           CONNECTION LIMIT 100;
  END IF;
END $$;
ALTER ROLE dis_app NOINHERIT;   -- áp cả khi role đã tồn tại từ trước

-- Cho phép dis_app CHUYỂN sang các role nghiệp vụ (SET ROLE), nhưng KHÔNG
-- thừa hưởng quyền của chúng.
--
-- Từ PostgreSQL 16, mỗi lần GRANT lưu riêng một cờ inherit_option, chốt ngay lúc
-- cấp và KHÔNG đổi theo về sau. Nghĩa là chỉ ALTER ROLE ... NOINHERIT thôi thì
-- các membership đã cấp trước đó vẫn tiếp tục cho thừa hưởng quyền. Vì vậy phải
-- nói rõ WITH INHERIT FALSE ở chính câu GRANT.
DO $$
DECLARE r text;
BEGIN
  FOREACH r IN ARRAY ARRAY['dis_ung_vien', 'dis_tuyen_dung', 'dis_truong_bo_phan',
                           'dis_quan_tri', 'dis_dich_vu_ai', 'dis_khach', 'dis_gui_thu'] LOOP
    IF current_setting('server_version_num')::int >= 160000 THEN
      EXECUTE format('GRANT %I TO dis_app WITH INHERIT FALSE, SET TRUE', r);
    ELSE
      -- PostgreSQL 15 trở về trước: chưa có cờ theo từng membership,
      -- thuộc tính NOINHERIT của chính dis_app là đủ.
      EXECUTE format('GRANT %I TO dis_app', r);
    END IF;
  END LOOP;
END $$;

-- Tài khoản chỉ đọc cho bộ phận báo cáo (đăng nhập riêng, không qua app).
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dis_bi') THEN
    CREATE ROLE dis_bi LOGIN PASSWORD 'doi_mat_khau_nay_khi_trien_khai'
           CONNECTION LIMIT 5;
  END IF;
END $$;
-- dis_bi giữ INHERIT (mặc định): nó chỉ là thành viên của đúng một role chỉ đọc,
-- nên không có chuyện gom quyền của nhiều vai trò như dis_app.
GRANT dis_bao_cao TO dis_bi;

-- Tài khoản sao lưu: chỉ cần đọc, dùng cho pg_dump định kỳ (deploy/sao_luu.sh).
-- pg_read_all_data KHÔNG vượt RLS: thiếu BYPASSRLS thì pg_dump (row_security = off) dừng ở bảng có chính sách đầu
-- tiên — "query would be affected by row-level security policy". Bản sao lưu phải đủ mọi dòng.
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'dis_sao_luu') THEN
    CREATE ROLE dis_sao_luu LOGIN PASSWORD 'doi_mat_khau_nay_khi_trien_khai'
           CONNECTION LIMIT 2;
  END IF;
END $$;
ALTER ROLE dis_sao_luu BYPASSRLS;
GRANT pg_read_all_data TO dis_sao_luu;

-- Ghi chú triển khai:
--   * Mật khẩu ở trên chỉ là chỗ giữ chỗ. Khi triển khai thật phải đổi bằng
--     ALTER ROLE ... PASSWORD và lưu trong trình quản lý bí mật, không để trong repo.
--   * pg_hba.conf nên buộc scram-sha-256 + hostssl cho toàn bộ role dis_*.
