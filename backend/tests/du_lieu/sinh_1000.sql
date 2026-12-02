\set ON_ERROR_STOP on
-- 1.000 ứng viên đã chấm cho vị trí DO-1000 của phòng CNTT — chỉ dùng cho tests/test_hieu_nang.py,
-- trên database thử. Chạy bằng superuser.
BEGIN;
SET LOCAL ROLE dis_owner;
CREATE TEMP TABLE tam AS
SELECT i, core.id_moi() AS nd, core.id_moi() AS uv, core.id_moi() AS cv, core.id_moi() AS tx, core.id_moi() AS don
  FROM generate_series(1, 1000) i;
INSERT INTO tuyen_dung.vi_tri_tuyen_dung (ma_vi_tri, tieu_de, phong_ban_id, mo_ta_cong_viec, nguoi_tao_id)
SELECT 'DO-1000', 'Vị trí đo tải 1.000 hồ sơ', pb.phong_ban_id, 'Đo hiệu năng',
       (SELECT nguoi_dung_id FROM core.nguoi_dung WHERE email = 'cvtuyendung@congty.vn')
  FROM core.phong_ban pb WHERE pb.ma_phong_ban = 'CNTT';
INSERT INTO tuyen_dung.tieu_chi_sang_loc (vi_tri_id, loai_tieu_chi, ky_nang_id, bat_buoc, trong_so)
SELECT vt.vi_tri_id, 'ky_nang', kn.ky_nang_id, n <= 3, 0.1
  FROM tuyen_dung.vi_tri_tuyen_dung vt,
       (SELECT ky_nang_id, row_number() OVER (ORDER BY ten_chuan) n FROM danh_muc.ky_nang LIMIT 10) kn
 WHERE vt.ma_vi_tri = 'DO-1000';
INSERT INTO core.nguoi_dung (nguoi_dung_id, ho_ten, email, mat_khau_hash, trang_thai)
SELECT nd, 'Ứng Viên Đo ' || i, 'do' || i || '@email.vn', 'x', 'dang_hoat_dong' FROM tam;
INSERT INTO core.ung_vien (ung_vien_id, nguoi_dung_id) SELECT uv, nd FROM tam;
INSERT INTO ho_so.ho_so_cv (cv_id, ung_vien_id, ten_tep, khoa_luu_tru, dinh_dang, kich_thuoc_byte, ma_bam_tep, trang_thai_boc_tach)
SELECT cv, uv, 'cv.pdf', 'cv/' || cv || '.pdf', 'pdf', 1000, ext.digest(cv::text, 'sha256'), 'thanh_cong' FROM tam;
INSERT INTO ho_so.thong_tin_trich_xuat (trich_xuat_id, cv_id, phien_ban_mo_hinh_id, do_tin_cay)
SELECT tx, cv, (SELECT phien_ban_id FROM danh_muc.phien_ban_mo_hinh WHERE ma_phien_ban = 'trich-xuat-v1'), 0.9 FROM tam;
INSERT INTO tuyen_dung.don_ung_tuyen (don_id, vi_tri_id, ung_vien_id, cv_id, trang_thai)
SELECT don, (SELECT vi_tri_id FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'DO-1000'), uv, cv, 'da_cham_diem' FROM tam;
INSERT INTO tuyen_dung.ket_qua_cham_diem (don_id, trich_xuat_id, nguon_cham, diem_ky_nang, diem_kinh_nghiem,
       diem_hoc_van, diem_ngoai_ngu, diem_tong, trong_so_da_dung, giai_thich, phien_ban_mo_hinh_id)
SELECT don, tx, ng, 50, 50, 50, 50, round((random() * 100)::numeric, 2), '{}', 'đo',
       (SELECT phien_ban_id FROM danh_muc.phien_ban_mo_hinh WHERE ma_phien_ban = CASE ng WHEN 'cong_thuc' THEN 'giai-thich-v1' ELSE 'cham-diem-v1' END)
  FROM tam, unnest(ARRAY['cong_thuc', 'mo_hinh']) ng;
INSERT INTO tuyen_dung.chi_tiet_diem_ky_nang (cham_diem_id, tieu_chi_id, ky_nang_id, cach_khop, muc_khop, diem_dong_gop)
SELECT kq.cham_diem_id, tc.tieu_chi_id, tc.ky_nang_id, CASE WHEN random() < 0.6 THEN 'ten_chuan' ELSE 'khong_khop' END, 1, 4
  FROM tuyen_dung.ket_qua_cham_diem kq JOIN tam ON tam.don = kq.don_id
  JOIN tuyen_dung.tieu_chi_sang_loc tc ON tc.vi_tri_id = (SELECT vi_tri_id FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'DO-1000')
 WHERE kq.nguon_cham = 'cong_thuc';
SELECT tuyen_dung.xep_hang_vi_tri(vi_tri_id) FROM tuyen_dung.vi_tri_tuyen_dung WHERE ma_vi_tri = 'DO-1000';
COMMIT;
ANALYZE;
