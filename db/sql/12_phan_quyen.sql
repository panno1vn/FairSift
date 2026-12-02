-- ========================================================================
-- TỆP NÀY ĐƯỢC SINH RA TỰ ĐỘNG — KHÔNG SỬA TRỰC TIẾP.
--   Bảng, cột, ràng buộc, chỉ mục  ->  sửa ở db/models/*.py
--   Role, hàm, trigger, view, GRANT, RLS  ->  sửa ở db/ddl/*.sql
--   Sinh lại bằng:  python3 tools/build_sql.py
-- ========================================================================

-- =====================================================================
-- 12_phan_quyen.sql — GRANT theo từng role (tầng database)
--
-- Nguyên tắc: cấp đúng đủ dùng, không hơn. Mặc định thu hồi sạch rồi mới cấp
-- lại từng quyền một. Chỗ nào cần chặt hơn thì cấp theo CỘT chứ không theo bảng.
--
-- Bảng phân quyền tóm tắt (C=INSERT, R=SELECT, U=UPDATE, D=DELETE):
--
--   Bảng / nhóm bảng          ung_vien  tuyen_dung  truong_bp  quan_tri  ai   bao_cao
--   core.nguoi_dung             R U        R           R        C R U    –      –
--   core.vai_tro, quyen         –          R           R        C R U D  –      –
--   core.nguoi_dung_vai_tro     –          R           R        C R U D  –      –
--   danh_muc.*                  R          R           R        C R U D  R      R
--   ho_so.ho_so_cv              C R U      R           R        R        R U*   –
--   ho_so.thong_tin_trich_xuat  R          R U*        R        R        C R* U –
--   tuyen_dung.vi_tri           R**        C R U       R U***   R        R      R
--   tuyen_dung.tieu_chi         R**        C R U D     R        R        R      R
--   tuyen_dung.don_ung_tuyen    C* R U     R U         R        R        R U*   R
--   tuyen_dung.lo_nhap_cv       –          C R         R        R        –      –
--   tuyen_dung.dong_lo_nhap     –          C R U*      R        R        R* U*  –
--   tuyen_dung.ket_qua_cham_diem R*        R           R        R        C R U  R
--   tuyen_dung.lich_phong_van   R U*       C R U D     R        R        –      R
--   tuyen_dung.danh_gia         –          C R U       C R U    R        –      R
--   tuyen_dung.quyet_dinh       R*         R           C R U*   R        –      R
--   audit.*                     –          –           –        R        C      R
--
--   *   chỉ một số cột (cấp quyền theo cột)
--   **  chỉ tin đang đăng (lọc thêm bằng RLS)
--   *** chỉ thao tác duyệt / từ chối
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- --------------------------------------------------------- dọn quyền mặc định
REVOKE ALL ON ALL TABLES    IN SCHEMA core, danh_muc, ho_so, tuyen_dung, audit FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA core, danh_muc, ho_so, tuyen_dung, audit FROM PUBLIC;

-- Vào được schema mới nói chuyện tiếp được.
GRANT USAGE ON SCHEMA core, danh_muc, ho_so, tuyen_dung
  TO dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri, dis_dich_vu_ai, dis_bao_cao;
GRANT USAGE ON SCHEMA audit
  TO dis_quan_tri, dis_dich_vu_ai, dis_bao_cao, dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan;

-- Hàm tra quyền và hàm tiện ích: ai cũng gọi được.
GRANT EXECUTE ON FUNCTION core.id_moi(), core.nguoi_dung_hien_tai(), core.bo_dau(text),
                           core.co_quyen(text), core.quyen_cua(uuid),
                           core.pham_vi_phong_ban(), core.pham_vi_mang(), core.ung_vien_hien_tai()
  TO dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri, dis_dich_vu_ai, dis_bao_cao;

-- Hàm xác thực (04_ham_view_core.sql): dis_app gọi THẲNG, không qua SET ROLE, vì lúc
-- đăng nhập / đăng ký / làm mới phiên chưa biết người dùng là ai. Đây là quyền duy nhất
-- dis_app tự có; mọi thứ khác vẫn phải SET ROLE (phép thử 13 và 17).
GRANT USAGE ON SCHEMA core TO dis_app;   -- chỉ để gọi được các hàm dưới, không kèm quyền bảng nào
GRANT EXECUTE ON FUNCTION core.tai_khoan_dang_nhap(text),
                          core.ghi_dang_nhap(uuid, text, boolean, inet),
                          core.dang_ky_ung_vien(text, text, text, text, boolean),
                          core.tao_phien(uuid, bytea, timestamptz, inet, text),
                          core.doi_phien(bytea, bytea, timestamptz),
                          core.thu_hoi_phien(bytea)
  TO dis_app;
-- Đường dẫn trong thư và ứng tuyển nhanh (0011) — cũng chạy trước khi biết người dùng là ai.
GRANT EXECUTE ON FUNCTION core.yeu_cau_dat_lai_mat_khau(text),
                          core.xem_ma_xac_thuc(bytea),
                          core.dat_mat_khau_bang_ma(bytea, text, text, boolean),
                          core.xac_minh_email_bang_ma(bytea),
                          core.ung_tuyen_nhanh(text, text, text, text, text, text, text, text, integer, bytea, boolean)
  TO dis_app;

-- ===================================================================
-- 1. dis_ung_vien — Ứng viên
-- ===================================================================
GRANT SELECT (nguoi_dung_id, ho_ten, email, so_dien_thoai, trang_thai, ngay_tao,
              dong_y_xu_ly_dlcn, ngay_dong_y_dlcn, bat_xac_thuc_2_lop, ngay_xac_minh_email)
  ON core.nguoi_dung TO dis_ung_vien;
GRANT EXECUTE ON FUNCTION core.gui_lai_xac_minh() TO dis_ung_vien;
GRANT UPDATE (ho_ten, so_dien_thoai, mat_khau_hash, thuat_toan_bam,
              bat_xac_thuc_2_lop, dong_y_xu_ly_dlcn, ngay_dong_y_dlcn)
  ON core.nguoi_dung TO dis_ung_vien;

GRANT SELECT, INSERT, UPDATE ON core.ung_vien       TO dis_ung_vien;
GRANT SELECT, UPDATE          ON core.thong_bao     TO dis_ung_vien;
GRANT SELECT, INSERT, DELETE  ON core.phien_dang_nhap TO dis_ung_vien;

GRANT SELECT, INSERT ON ho_so.ho_so_cv TO dis_ung_vien;
GRANT UPDATE (ten_tep, ngay_xoa) ON ho_so.ho_so_cv TO dis_ung_vien;

-- Ứng viên sửa thông tin AI đọc sai (UC-04) chỉ qua hàm ho_so.sua_trich_xuat (mục 7f): hàm tạo bản trích MỚI, bản
-- của AI giữ nguyên. Trước 0014 ứng viên UPDATE / INSERT / DELETE thẳng được bản của AI — sửa là mất bản gốc.
GRANT SELECT ON ho_so.thong_tin_trich_xuat TO dis_ung_vien;
GRANT SELECT ON ho_so.hoc_van, ho_so.kinh_nghiem, ho_so.cv_ky_nang, ho_so.ngoai_ngu_cv TO dis_ung_vien;

GRANT SELECT ON tuyen_dung.vi_tri_tuyen_dung TO dis_ung_vien;
-- Tiêu chí của tin đang đăng (minh bạch tiêu chí tuyển — chính sách RLS tc_cong_khai).
-- Thiếu dòng này thì chính sách RLS có mà không dùng được: phát hiện khi viết backend (0007).
GRANT SELECT ON tuyen_dung.tieu_chi_sang_loc TO dis_ung_vien;
GRANT SELECT ON tuyen_dung.don_ung_tuyen TO dis_ung_vien;
-- Theo cột (0010): không tự điền được nguoi_nhap_id ("chuyên viên nhập hộ") hay trạng thái.
GRANT INSERT (vi_tri_id, ung_vien_id, cv_id, thu_tuyen, nguon_ung_tuyen) ON tuyen_dung.don_ung_tuyen TO dis_ung_vien;
GRANT UPDATE (cv_id, thu_tuyen, trang_thai) ON tuyen_dung.don_ung_tuyen TO dis_ung_vien;
GRANT SELECT ON tuyen_dung.lich_phong_van TO dis_ung_vien;
-- Xác nhận / xin đổi lịch kèm lời nhắn; trigger kiem_tra_trang_thai_lich chỉ cho đúng ba mũi tên của ứng viên.
GRANT UPDATE (trang_thai, phan_hoi_ung_vien) ON tuyen_dung.lich_phong_van TO dis_ung_vien;
-- Theo cột (0012): ứng viên không đọc được lý do nội bộ, điểm hồ sơ hay điểm phỏng vấn chụp trong quyết định.
GRANT SELECT (quyet_dinh_id, don_id, ket_qua, ngay_du_kien_nhan_viec, ung_vien_phan_hoi, ngay_quyet_dinh)
  ON tuyen_dung.quyet_dinh_tuyen_dung TO dis_ung_vien;
GRANT UPDATE (ung_vien_phan_hoi) ON tuyen_dung.quyet_dinh_tuyen_dung TO dis_ung_vien;

-- Ứng viên chỉ thấy kỹ năng khớp / còn thiếu của đơn mình (qua v_ket_qua_cua_toi),
-- KHÔNG thấy điểm, thứ hạng hay câu giải thích có số — điểm là đề xuất cho chuyên
-- viên, không phải kết quả gửi ứng viên (mục 6.6). Cấp theo cột; RLS giới hạn dòng.
-- Phép thử phân quyền số 15.
GRANT SELECT (cham_diem_id, don_id, nguon_cham, la_ban_moi_nhat, ngay_cham)
  ON tuyen_dung.ket_qua_cham_diem TO dis_ung_vien;
GRANT SELECT (chi_tiet_id, cham_diem_id, tieu_chi_id, ky_nang_id, cach_khop)
  ON tuyen_dung.chi_tiet_diem_ky_nang TO dis_ung_vien;
GRANT SELECT ON danh_muc.ky_nang, danh_muc.nhom_ky_nang, danh_muc.tu_dong_nghia,
                danh_muc.ngon_ngu, danh_muc.bac_hoc_van TO dis_ung_vien;
GRANT INSERT ON audit.nhat_ky_truy_cap_cv TO dis_ung_vien;

-- ===================================================================
-- 2. dis_tuyen_dung — Chuyên viên tuyển dụng
-- ===================================================================
GRANT SELECT (nguoi_dung_id, ho_ten, email, so_dien_thoai, phong_ban_id, trang_thai, ngay_tao, ngay_xac_minh_email)
  ON core.nguoi_dung TO dis_tuyen_dung;
GRANT SELECT ON core.ung_vien, core.phong_ban TO dis_tuyen_dung;
GRANT SELECT, UPDATE ON core.thong_bao TO dis_tuyen_dung;
GRANT INSERT ON core.thong_bao TO dis_tuyen_dung;
GRANT SELECT, INSERT, DELETE ON core.phien_dang_nhap TO dis_tuyen_dung;

GRANT SELECT ON ho_so.ho_so_cv, ho_so.thong_tin_trich_xuat, ho_so.hoc_van,
                ho_so.kinh_nghiem, ho_so.cv_ky_nang, ho_so.ngoai_ngu_cv TO dis_tuyen_dung;
-- Xử lý hồ sơ "cần kiểm tra tay" (UC-26): gỡ cờ khi đã đối chiếu CV gốc mà thông tin AI đọc đúng
-- (POST /don/{id}/cham-lai). Bổ sung / sửa thông tin thì qua hàm ho_so.sua_trich_xuat (mục 7f) — không sửa đè bản AI.
GRANT UPDATE (can_kiem_tra_tay, ly_do_kiem_tra_tay, nguoi_sua_id, ngay_sua)
  ON ho_so.thong_tin_trich_xuat TO dis_tuyen_dung;
GRANT UPDATE (trang_thai_boc_tach) ON ho_so.ho_so_cv TO dis_tuyen_dung;

GRANT SELECT, INSERT, UPDATE ON tuyen_dung.vi_tri_tuyen_dung TO dis_tuyen_dung;
GRANT SELECT, INSERT, UPDATE, DELETE ON tuyen_dung.tieu_chi_sang_loc TO dis_tuyen_dung;
GRANT SELECT ON tuyen_dung.don_ung_tuyen TO dis_tuyen_dung;
GRANT UPDATE (trang_thai, ghi_chu, nguoi_phu_trach_id) ON tuyen_dung.don_ung_tuyen TO dis_tuyen_dung;
GRANT SELECT ON tuyen_dung.ket_qua_cham_diem, tuyen_dung.chi_tiet_diem_ky_nang TO dis_tuyen_dung;
GRANT SELECT, INSERT, UPDATE, DELETE
  ON tuyen_dung.lich_phong_van, tuyen_dung.nguoi_phong_van TO dis_tuyen_dung;
GRANT SELECT, INSERT, UPDATE ON tuyen_dung.danh_gia_phong_van TO dis_tuyen_dung;
GRANT SELECT ON tuyen_dung.quyet_dinh_tuyen_dung TO dis_tuyen_dung;
GRANT SELECT, INSERT ON tuyen_dung.phan_hoi_ket_qua TO dis_tuyen_dung;

GRANT SELECT ON ALL TABLES IN SCHEMA danh_muc TO dis_tuyen_dung;
GRANT INSERT ON audit.nhat_ky_truy_cap_cv TO dis_tuyen_dung;
GRANT EXECUTE ON FUNCTION tuyen_dung.xep_hang_vi_tri(uuid),
                          ho_so.so_thang_kinh_nghiem(uuid) TO dis_tuyen_dung;

-- Chuyên viên KHÔNG được sửa điểm do AI chấm. Muốn đổi kết quả thì phải đổi
-- tiêu chí rồi chấm lại, và việc đó có ghi nhật ký.

-- ===================================================================
-- 3. dis_truong_bo_phan — Trưởng bộ phận
-- ===================================================================
GRANT SELECT (nguoi_dung_id, ho_ten, email, so_dien_thoai, phong_ban_id, trang_thai, ngay_xac_minh_email)
  ON core.nguoi_dung TO dis_truong_bo_phan;
GRANT SELECT ON core.ung_vien, core.phong_ban TO dis_truong_bo_phan;
GRANT SELECT, UPDATE ON core.thong_bao TO dis_truong_bo_phan;
GRANT SELECT, INSERT, DELETE ON core.phien_dang_nhap TO dis_truong_bo_phan;

GRANT SELECT ON ho_so.ho_so_cv, ho_so.thong_tin_trich_xuat, ho_so.hoc_van,
                ho_so.kinh_nghiem, ho_so.cv_ky_nang, ho_so.ngoai_ngu_cv TO dis_truong_bo_phan;

GRANT SELECT ON tuyen_dung.vi_tri_tuyen_dung TO dis_truong_bo_phan;
-- Chỉ duyệt / từ chối tin, không sửa được nội dung tin.
GRANT UPDATE (trang_thai, nguoi_duyet_id, ngay_duyet, ngay_dang, ly_do_tu_choi)
  ON tuyen_dung.vi_tri_tuyen_dung TO dis_truong_bo_phan;
GRANT SELECT ON tuyen_dung.tieu_chi_sang_loc, tuyen_dung.don_ung_tuyen,
                tuyen_dung.ket_qua_cham_diem, tuyen_dung.chi_tiet_diem_ky_nang,
                tuyen_dung.lich_phong_van, tuyen_dung.nguoi_phong_van TO dis_truong_bo_phan;
GRANT SELECT, INSERT, UPDATE ON tuyen_dung.danh_gia_phong_van TO dis_truong_bo_phan;
GRANT SELECT, INSERT ON tuyen_dung.quyet_dinh_tuyen_dung TO dis_truong_bo_phan;
-- Chốt quyết định dự phòng (0017): trigger kiem_tra_quyet_dinh chỉ cho sửa dòng du_phong; RLS qd_chot_du_phong.
GRANT UPDATE (ket_qua, ly_do, muc_luong_de_xuat, ngay_du_kien_nhan_viec, nguoi_quyet_dinh_id)
  ON tuyen_dung.quyet_dinh_tuyen_dung TO dis_truong_bo_phan;
GRANT UPDATE (trang_thai) ON tuyen_dung.don_ung_tuyen TO dis_truong_bo_phan;
GRANT SELECT ON ALL TABLES IN SCHEMA danh_muc TO dis_truong_bo_phan;
GRANT INSERT ON audit.nhat_ky_truy_cap_cv TO dis_truong_bo_phan;

-- ===================================================================
-- 4. dis_quan_tri — Quản trị viên hệ thống
--    Quản trị TÀI KHOẢN và DANH MỤC, không phải quản trị dữ liệu tuyển dụng:
--    chỉ đọc hồ sơ và kết quả chấm điểm, không sửa.
-- ===================================================================
GRANT SELECT, INSERT, UPDATE ON core.nguoi_dung, core.phong_ban TO dis_quan_tri;
GRANT SELECT, INSERT, UPDATE, DELETE
  ON core.vai_tro, core.quyen, core.vai_tro_quyen, core.nguoi_dung_vai_tro TO dis_quan_tri;
GRANT SELECT, DELETE ON core.phien_dang_nhap TO dis_quan_tri;   -- thu hồi phiên khi cần
GRANT SELECT, INSERT ON core.thong_bao TO dis_quan_tri;
GRANT UPDATE (da_doc, ngay_doc) ON core.thong_bao TO dis_quan_tri;   -- đánh dấu đã đọc thông báo của mình (0012)
GRANT SELECT ON core.ung_vien TO dis_quan_tri;

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA danh_muc TO dis_quan_tri;

GRANT SELECT ON ALL TABLES IN SCHEMA ho_so TO dis_quan_tri;
GRANT SELECT ON ALL TABLES IN SCHEMA tuyen_dung TO dis_quan_tri;
GRANT UPDATE (da_xu_ly, nguoi_xu_ly_id, ket_qua_xu_ly, ngay_xu_ly)
  ON tuyen_dung.phan_hoi_ket_qua TO dis_quan_tri;

-- Nhật ký: chỉ đọc. Không cấp UPDATE/DELETE cho bất kỳ ai, kể cả quản trị viên.
GRANT SELECT ON ALL TABLES IN SCHEMA audit TO dis_quan_tri;
GRANT EXECUTE ON FUNCTION audit.tao_phan_manh_thang(date),
                           core.an_danh_ho_so_het_han() TO dis_quan_tri;

-- ===================================================================
-- 5. dis_dich_vu_ai — Dịch vụ AI sàng lọc CV
--    Đây là role bị siết chặt nhất: KHÔNG đọc được core.nguoi_dung,
--    chỉ nhìn thấy hồ sơ qua view đã che thông tin nhân khẩu học.
-- ===================================================================
GRANT SELECT ON ho_so.v_ho_so_khuyet_danh TO dis_dich_vu_ai;
GRANT SELECT ON ho_so.v_hang_doi_boc_tach TO dis_dich_vu_ai;
-- ngay_cap_nhat: worker trả lại hàng đợi tệp kẹt ở 'dang_xu_ly' quá lâu (worker chết giữa chừng).
GRANT SELECT (cv_id, ung_vien_id, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep,
              trang_thai_boc_tach, so_lan_thu, ngay_tai_len, ngay_cap_nhat, ngay_xoa)
  ON ho_so.ho_so_cv TO dis_dich_vu_ai;
GRANT UPDATE (trang_thai_boc_tach, so_lan_thu, loi_gan_nhat) ON ho_so.ho_so_cv TO dis_dich_vu_ai;

GRANT INSERT ON ho_so.thong_tin_trich_xuat TO dis_dich_vu_ai;
-- Chỉ đọc lại được các cột kỹ thuật (phục vụ INSERT ... RETURNING),
-- không đọc được họ tên / email / điện thoại trên CV.
GRANT SELECT (trich_xuat_id, cv_id, do_tin_cay, can_kiem_tra_tay,
              phien_ban_mo_hinh_id, la_ban_moi_nhat, ngay_trich_xuat)
  ON ho_so.thong_tin_trich_xuat TO dis_dich_vu_ai;
GRANT UPDATE (can_kiem_tra_tay, ly_do_kiem_tra_tay, la_ban_moi_nhat)
  ON ho_so.thong_tin_trich_xuat TO dis_dich_vu_ai;
GRANT INSERT ON ho_so.hoc_van, ho_so.kinh_nghiem, ho_so.cv_ky_nang, ho_so.ngoai_ngu_cv
  TO dis_dich_vu_ai;
GRANT SELECT (cv_ky_nang_id, trich_xuat_id, ky_nang_id, ten_tho, muc_do,
              so_nam_su_dung, do_khop_danh_muc)
  ON ho_so.cv_ky_nang TO dis_dich_vu_ai;
GRANT UPDATE (ky_nang_id, do_khop_danh_muc) ON ho_so.cv_ky_nang TO dis_dich_vu_ai;

GRANT SELECT ON ALL TABLES IN SCHEMA danh_muc TO dis_dich_vu_ai;
GRANT INSERT ON danh_muc.tu_dong_nghia TO dis_dich_vu_ai;   -- đề xuất từ đồng nghĩa mới
GRANT INSERT ON danh_muc.ky_nang TO dis_dich_vu_ai;         -- kỹ năng mới, mặc định chưa duyệt

GRANT SELECT (vi_tri_id, ma_vi_tri, tieu_de, mo_ta_cong_viec, yeu_cau, trang_thai, phong_ban_id)
  ON tuyen_dung.vi_tri_tuyen_dung TO dis_dich_vu_ai;
GRANT SELECT ON tuyen_dung.tieu_chi_sang_loc TO dis_dich_vu_ai;
GRANT SELECT (don_id, vi_tri_id, ung_vien_id, cv_id, trang_thai, ngay_nop)
  ON tuyen_dung.don_ung_tuyen TO dis_dich_vu_ai;
GRANT UPDATE (trang_thai) ON tuyen_dung.don_ung_tuyen TO dis_dich_vu_ai;
GRANT SELECT, INSERT, UPDATE ON tuyen_dung.ket_qua_cham_diem TO dis_dich_vu_ai;
GRANT SELECT, INSERT ON tuyen_dung.chi_tiet_diem_ky_nang TO dis_dich_vu_ai;
GRANT EXECUTE ON FUNCTION tuyen_dung.xep_hang_vi_tri(uuid),
                          ho_so.so_thang_kinh_nghiem(uuid) TO dis_dich_vu_ai;
GRANT EXECUTE ON FUNCTION tuyen_dung.dac_trung_xep_hang(uuid) TO dis_dich_vu_ai;

GRANT INSERT ON core.thong_bao TO dis_dich_vu_ai;           -- UC-25 gửi thông báo
GRANT INSERT ON audit.nhat_ky_truy_cap_cv TO dis_dich_vu_ai;
GRANT INSERT ON audit.thong_ke_thien_lech TO dis_dich_vu_ai;

-- ===================================================================
-- 6. dis_bao_cao — Chỉ đọc, phục vụ thống kê
--    Chỉ được nhìn qua view tổng hợp, không chạm vào bảng gốc chứa dữ liệu cá nhân.
-- ===================================================================
GRANT SELECT ON tuyen_dung.v_bao_cao_vi_tri TO dis_bao_cao;
GRANT SELECT ON audit.thong_ke_thien_lech   TO dis_bao_cao;
GRANT SELECT ON ALL TABLES IN SCHEMA danh_muc TO dis_bao_cao;

-- ===================================================================
-- 7. View
--    View đặt security_invoker nên vẫn chịu RLS của người truy vấn;
--    cấp quyền đọc view không mở thêm dòng nào ngoài phạm vi đã cho phép.
-- ===================================================================
GRANT SELECT ON tuyen_dung.v_bang_xep_hang, tuyen_dung.v_giai_thich_diem,
                tuyen_dung.v_can_kiem_tra_tay, tuyen_dung.v_bao_cao_vi_tri
  TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri;
-- Đối chứng công thức / mô hình: chỉ quản trị viên và dịch vụ AI cần đọc.
GRANT SELECT ON tuyen_dung.v_doi_chung_xep_hang TO dis_quan_tri, dis_dich_vu_ai;
GRANT SELECT ON tuyen_dung.v_ket_qua_cua_toi TO dis_ung_vien;  -- RLS: chỉ đơn của mình
GRANT SELECT ON core.v_nguoi_dung_vai_tro TO dis_quan_tri;
GRANT SELECT ON ho_so.v_hang_doi_boc_tach TO dis_tuyen_dung;

-- Bản chụp hiển thị của bảng xếp hạng (0007): chỉ ghi qua hàm, không ai có INSERT thẳng; chỉ quản trị
-- viên đọc (để dựng nhãn người cho vòng huấn luyện sau).
GRANT EXECUTE ON FUNCTION audit.ghi_lan_xem_xep_hang(uuid, text, text, integer, text, jsonb)
  TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri;
GRANT SELECT ON audit.lan_xem_xep_hang, audit.dong_xem_xep_hang TO dis_quan_tri;

-- ===================================================================
-- 7b. dis_khach — người chưa đăng nhập (trang tuyển dụng công khai)
-- ===================================================================
-- Không một quyền nào trên bảng: chỉ đọc hai view công khai (11_view.sql, mục 4c) và gọi core.bo_dau
-- để tìm tin không phân biệt dấu. Phép thử phân quyền 25.
GRANT USAGE ON SCHEMA core, tuyen_dung TO dis_khach;
GRANT EXECUTE ON FUNCTION core.bo_dau(text) TO dis_khach;
GRANT SELECT ON tuyen_dung.v_tin_cong_khai, tuyen_dung.v_tieu_chi_cong_khai TO dis_khach;

-- ===================================================================
-- 7c. Nhập CV hàng loạt (kế hoạch cải tiến đợt 2, giai đoạn 1b)
-- ===================================================================
-- Chuyên viên tạo lô và các dòng (RLS: tin trong phạm vi, lô do chính mình tạo); chỉ được đổi dòng sang
-- bo_qua. Biến dòng thành tài khoản + CV + đơn chỉ qua hàm ho_so.nhap_cv_ho (10_ham_trigger.sql, mục 11).
GRANT SELECT ON tuyen_dung.lo_nhap_cv, tuyen_dung.dong_lo_nhap TO dis_tuyen_dung, dis_truong_bo_phan;
GRANT INSERT (vi_tri_id, nguon_ung_tuyen, nguoi_nhap_id, so_tep, ghi_chu) ON tuyen_dung.lo_nhap_cv TO dis_tuyen_dung;
GRANT INSERT (lo_id, thu_tu, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep)
  ON tuyen_dung.dong_lo_nhap TO dis_tuyen_dung;
GRANT UPDATE (trang_thai, loi, nguoi_xac_nhan_id, ngay_xac_nhan) ON tuyen_dung.dong_lo_nhap TO dis_tuyen_dung;
GRANT EXECUTE ON FUNCTION ho_so.nhap_cv_ho(uuid, text, text, text) TO dis_tuyen_dung;
-- Worker AI: đọc tệp của dòng chờ đọc, GHI họ tên / email / SĐT đọc được nhưng không đọc lại được chúng
-- (như email_lien_he của thong_tin_trich_xuat); không thấy lô, tin hay người nhập.
GRANT SELECT (dong_id, khoa_luu_tru, dinh_dang, ma_bam_tep, trang_thai, so_lan_thu, ngay_tao, ngay_cap_nhat)
  ON tuyen_dung.dong_lo_nhap TO dis_dich_vu_ai;
GRANT UPDATE (trang_thai, so_lan_thu, ho_ten_doc_duoc, email_doc_duoc, sdt_doc_duoc, loi)
  ON tuyen_dung.dong_lo_nhap TO dis_dich_vu_ai;

-- ===================================================================
-- 7d. Thư (kế hoạch cải tiến đợt 2, giai đoạn 2)
-- ===================================================================
-- Tiến trình gửi thư chỉ đụng tới hàng đợi: đọc thư chờ gửi, đánh dấu đã gửi / lỗi, ghi mã băm cho thư cần đường
-- dẫn. Không đọc bảng người dùng (họ tên đã chụp vào du_lieu lúc xếp thư), không đọc được core.ma_xac_thuc.
GRANT USAGE ON SCHEMA core TO dis_gui_thu;
GRANT SELECT (thu_id, email_nhan, loai_thu, du_lieu, trang_thai, so_lan_thu, gui_sau, ngay_tao, ngay_cap_nhat)
  ON core.thu_cho_gui TO dis_gui_thu;
GRANT UPDATE (trang_thai, so_lan_thu, gui_sau, loi_gan_nhat, ngay_gui) ON core.thu_cho_gui TO dis_gui_thu;
GRANT EXECUTE ON FUNCTION core.ghi_ma_cho_thu(uuid, bytea) TO dis_gui_thu;
-- Xếp thư kết quả do người bấm (chọn "gửi thư" khi chuyển đơn sang không trúng tuyển / trúng tuyển).
GRANT EXECUTE ON FUNCTION tuyen_dung.xep_thu_ket_qua(uuid) TO dis_tuyen_dung, dis_truong_bo_phan;
-- Quản trị viên theo dõi thư đã gửi / lỗi (schema core cấp theo từng bảng, không có "mọi bảng" như tuyen_dung).
GRANT SELECT ON core.thu_cho_gui TO dis_quan_tri;

-- ===================================================================
-- 7e. Lịch phỏng vấn và báo cáo (kế hoạch cải tiến đợt 2, giai đoạn 3)
-- ===================================================================
-- Chọn người phỏng vấn (chuyên viên đặt lịch) và đọc họ tên nhân viên trên lịch / phiếu / quyết định: hai hàm
-- SECURITY DEFINER thay cho việc mở bảng gán vai trò hay nới RLS của core.nguoi_dung (10_ham_trigger.sql, mục 13).
GRANT EXECUTE ON FUNCTION tuyen_dung.nguoi_phong_van_duoc_chon(uuid) TO dis_tuyen_dung;
GRANT EXECUTE ON FUNCTION core.ten_nhan_vien(uuid[]) TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri;
-- Báo cáo: security_invoker, mỗi người chỉ thấy số của tin trong phạm vi mình.
GRANT SELECT ON tuyen_dung.v_pheu_tuyen_dung, tuyen_dung.v_bao_cao_nguon, tuyen_dung.v_ai_so_voi_nguoi
  TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri;

-- ===================================================================
-- 7f. Sửa thông tin trích xuất (kế hoạch cải tiến đợt 2, giai đoạn 5; migration 0014)
-- ===================================================================
-- Không role nào ghi thẳng vào bản trích (trừ dịch vụ AI tạo bản AI): ứng viên / chuyên viên sửa qua hàm SECURITY
-- DEFINER, hàm tạo bản mới đứng tên người sửa và đưa đơn đã chấm về chấm lại. Phép thử phân quyền 30.
GRANT EXECUTE ON FUNCTION ho_so.sua_trich_xuat(uuid, jsonb) TO dis_ung_vien, dis_tuyen_dung;

-- ===================================================================
-- 7g. Quản trị người dùng, đề xuất kỹ năng (kế hoạch cải tiến đợt 2, giai đoạn 4; migration 0015)
-- ===================================================================
-- Mời nhân viên, gán vai trò, khoá, gửi lại thư: qua hàm (10_ham_trigger.sql mục 15) — chỉ gán được ba vai trò nội bộ,
-- không tự gỡ quyền / tự khoá, luôn còn một quản trị viên. Đề xuất kỹ năng: qua hàm vì da_duyet mặc định true. Phép thử
-- phân quyền 31.
GRANT EXECUTE ON FUNCTION core.dat_vai_tro_noi_bo(uuid, jsonb), core.moi_nhan_vien(text, text, uuid, jsonb),
                          core.khoa_tai_khoan(uuid, boolean), core.gui_lai_thu_tai_khoan(uuid) TO dis_quan_tri;
GRANT EXECUTE ON FUNCTION danh_muc.de_xuat_ky_nang(text, text) TO dis_tuyen_dung, dis_truong_bo_phan;

-- ===================================================================
-- 7h. Tham số hệ thống, dọn hồ sơ hết hạn lưu (UC-20, Luật Bảo vệ dữ liệu cá nhân 2025; migration 0016)
-- ===================================================================
-- danh_muc.tham_so chạy bằng quyền người gọi — v_bang_xep_hang (security_invoker) đọc ngưỡng tô màu qua nó.
GRANT EXECUTE ON FUNCTION danh_muc.tham_so(text, jsonb)
  TO dis_tuyen_dung, dis_truong_bo_phan, dis_quan_tri, dis_dich_vu_ai;
-- Việc hằng ngày của worker; quản trị viên chạy tay được. Worker chỉ thấy khoá tệp cần xoá, không thấy ứng viên là ai.
GRANT EXECUTE ON FUNCTION core.don_dep_het_han() TO dis_dich_vu_ai, dis_quan_tri;
GRANT EXECUTE ON FUNCTION ho_so.tep_can_xoa(integer), ho_so.danh_dau_da_xoa_tep(uuid) TO dis_dich_vu_ai;
-- Nhắc lịch phỏng vấn: tiến trình gửi thư xếp thư nhắc mỗi vòng (thấy hàng đợi, không đọc lịch / ứng viên trực tiếp).
GRANT EXECUTE ON FUNCTION core.xep_thu_nhac_phong_van() TO dis_gui_thu;

-- ===================================================================
-- 7i. Dọn tệp lô nhập CV, ứng viên tự yêu cầu xoá dữ liệu (migration 0017)
-- ===================================================================
-- Worker chỉ thấy khoá tệp của dòng lô nhập cần xoá. core.an_danh_ung_vien và tuyen_dung.bo_qua_dong_lo_qua_han không cấp
-- cho role nào — chỉ chạy bên trong core.don_dep_het_han / core.xoa_du_lieu_cua_toi. Phép thử phân quyền 34, 35.
GRANT EXECUTE ON FUNCTION tuyen_dung.tep_lo_nhap_can_xoa(integer), tuyen_dung.danh_dau_da_xoa_tep_lo(uuid)
  TO dis_dich_vu_ai;
GRANT EXECUTE ON FUNCTION core.xoa_du_lieu_cua_toi() TO dis_ung_vien;

-- ===================================================================
-- 7j. Nhập CV từ hộp thư tuyển dụng (migration 0018)
-- ===================================================================
-- Worker không có quyền INSERT trên lo_nhap_cv / dong_lo_nhap: chỉ tạo lô qua hàm này (đứng tên người tạo tin, nguồn
-- email). Phép thử phân quyền 37.
GRANT EXECUTE ON FUNCTION tuyen_dung.nhan_cv_tu_hop_thu(text, timestamptz, jsonb) TO dis_dich_vu_ai;

-- ===================================================================
-- 8. Quyền mặc định cho bảng tạo sau này (tránh quên GRANT khi migrate)
-- ===================================================================
ALTER DEFAULT PRIVILEGES FOR ROLE dis_owner IN SCHEMA danh_muc
  GRANT SELECT ON TABLES TO dis_ung_vien, dis_tuyen_dung, dis_truong_bo_phan,
                            dis_dich_vu_ai, dis_bao_cao;
ALTER DEFAULT PRIVILEGES FOR ROLE dis_owner IN SCHEMA audit
  GRANT SELECT ON TABLES TO dis_quan_tri;
-- Ghi chú: không cấp INSERT trực tiếp trên audit.nhat_ky_hoat_dong cho role nào.
-- Mọi bản ghi nhật ký đi qua trigger audit.ghi_nhat_ky() chạy SECURITY DEFINER,
-- nên ứng dụng không thể tự bịa hoặc bỏ qua một dòng nhật ký.
