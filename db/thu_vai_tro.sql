-- =====================================================================
-- thu_vai_tro.sql — Thử phân quyền ngay trong DBeaver
--
-- Mở tệp này bằng kết nối "Sàng lọc CV — quản trị (pan)".
-- Chạy từng khối một (đặt con trỏ vào câu lệnh rồi Ctrl+Enter),
-- đọc kết quả rồi chạy khối tiếp theo. Cả tệp dùng chung một phiên kết nối
-- nên SET ROLE ở khối trước còn hiệu lực ở khối sau — nhớ RESET ROLE khi xong.
-- =====================================================================

-- ---------------------------------------------------------------- 0. Chuẩn bị
-- Xem có những ai trong dữ liệu mẫu (chạy bằng quyền superuser nên thấy hết).
SELECT nguoi_dung_id, ho_ten, email, ma_vai_tro, pham_vi_phong_ban
  FROM core.v_nguoi_dung_vai_tro
 ORDER BY ma_vai_tro;

-- Ghi nhớ danh tính để dùng cho các khối sau.
-- (Chạy khối này TRƯỚC khi SET ROLE, vì sau khi SET ROLE sẽ không tra được nữa.)
SELECT set_config('app.nguoi_dung_id',
                  (SELECT nguoi_dung_id::text FROM core.nguoi_dung
                    WHERE email = 'ha.pham@email.vn'), false) AS dang_dong_vai;

-- ============================================================ 1. Ứng viên
SET ROLE dis_ung_vien;

SELECT current_user AS dang_la_role,
       current_setting('app.nguoi_dung_id') AS danh_tinh;

-- Chỉ thấy tài khoản của chính mình, dù câu lệnh không hề có WHERE.
SELECT nguoi_dung_id, ho_ten, email FROM core.nguoi_dung;

-- Chỉ thấy đơn của chính mình.
SELECT don_id, vi_tri_id, trang_thai, ngay_nop FROM tuyen_dung.don_ung_tuyen;

-- Chỉ thấy tin ĐANG ĐĂNG, không thấy tin nháp hay tin chờ duyệt.
SELECT ma_vi_tri, tieu_de, trang_thai FROM tuyen_dung.vi_tri_tuyen_dung;

-- Thấy điểm của mình kèm giải thích, không thấy điểm của người khác.
SELECT diem_tong, thu_hang, dat_tieu_chi_bat_buoc, giai_thich
  FROM tuyen_dung.ket_qua_cham_diem;

RESET ROLE;

-- ============================================ 2. Chuyên viên tuyển dụng
SELECT set_config('app.nguoi_dung_id',
                  (SELECT nguoi_dung_id::text FROM core.nguoi_dung
                    WHERE email = 'cvtuyendung@congty.vn'), false) AS dang_dong_vai;

SET ROLE dis_tuyen_dung;

-- Màn hình chính: bảng xếp hạng ứng viên.
SELECT ung_vien, diem_tong, thu_hang, nhan_hien_thi,
       so_ky_nang_khop, so_ky_nang_thieu, can_kiem_tra_tay
  FROM tuyen_dung.v_bang_xep_hang
 ORDER BY thu_hang;

-- Giải thích chi tiết: từng kỹ năng khớp bằng cách nào, đóng góp bao nhiêu điểm.
SELECT ky_nang, bat_buoc, trong_so, cach_khop, muc_khop, diem_dong_gop, ghi_chu
  FROM tuyen_dung.v_giai_thich_diem;

-- Chỉ thấy vị trí thuộc phạm vi phòng ban được gán (phòng CNTT).
SELECT ma_vi_tri, tieu_de, trang_thai FROM tuyen_dung.vi_tri_tuyen_dung;

-- Thử sửa điểm do AI chấm -> phải báo lỗi "permission denied".
UPDATE tuyen_dung.ket_qua_cham_diem SET diem_tong = 100;

RESET ROLE;

-- ==================================================== 3. Dịch vụ AI
SET ROLE dis_dich_vu_ai;

-- Đọc được hàng đợi cần bóc tách.
SELECT * FROM ho_so.v_hang_doi_boc_tach;

-- Đọc được hồ sơ để chấm điểm, nhưng đã bị che danh tính:
-- không có họ tên, ngày sinh, giới tính, ảnh, tên công ty cũ.
SELECT * FROM ho_so.v_ho_so_khuyet_danh;

-- Thử đọc bảng tài khoản -> phải báo lỗi "permission denied".
SELECT ho_ten, email FROM core.nguoi_dung;

-- Thử đọc họ tên trên CV -> cũng phải báo lỗi, quyền cấp theo từng CỘT.
SELECT ho_ten_tren_cv FROM ho_so.thong_tin_trich_xuat;

-- Nhưng các cột kỹ thuật thì đọc được, vì dịch vụ AI cần chúng để làm việc.
SELECT trich_xuat_id, do_tin_cay, can_kiem_tra_tay, la_ban_moi_nhat
  FROM ho_so.thong_tin_trich_xuat;

RESET ROLE;

-- ============================================ 4. Role đăng nhập của ứng dụng
-- dis_app tự nó trắng quyền. Đây là chỗ dễ làm sai nhất: nếu membership để
-- INHERIT thì nó gom quyền của cả 5 vai trò và toàn bộ phân quyền mất tác dụng.
SET ROLE dis_app;

SELECT current_user;

-- Phải báo lỗi "permission denied for schema core".
SELECT count(*) FROM core.nguoi_dung;

RESET ROLE;

-- Kiểm tra tận gốc: cả 5 membership phải là INHERIT FALSE.
SELECT g.rolname AS role_nghiep_vu, m.inherit_option AS thua_huong_quyen,
       m.set_option AS duoc_set_role
  FROM pg_auth_members m
  JOIN pg_roles r ON r.oid = m.member
  JOIN pg_roles g ON g.oid = m.roleid
 WHERE r.rolname = 'dis_app'
 ORDER BY 1;

-- ============================================================ 5. Dọn dẹp
RESET ROLE;
SELECT set_config('app.nguoi_dung_id', '', false);
SELECT current_user AS da_tro_ve;
