/** Kiểu dữ liệu trả về từ backend (`backend/sang_loc/api/`). Tên trường giữ nguyên như API. */

export type VaiTro = "dis_ung_vien" | "dis_tuyen_dung" | "dis_truong_bo_phan" | "dis_quan_tri";

export interface ToiLa {
  nguoi_dung_id: string;
  ho_ten: string;
  email: string;
  vai_tro: VaiTro;
  cac_vai_tro: VaiTro[];
  quyen: string[];
  /** Đã bấm đường dẫn gửi tới email (xác minh / đặt mật khẩu) — giai đoạn 2. */
  email_da_xac_minh?: boolean;
}

export type TrangThaiViTri = "nhap" | "cho_duyet" | "bi_tu_choi" | "dang_dang" | "tam_dung" | "da_dong";

export interface ViTri {
  vi_tri_id: string;
  ma_vi_tri: string;
  tieu_de: string;
  phong_ban_id: string;
  mo_ta_cong_viec?: string;
  yeu_cau?: string | null;
  quyen_loi?: string | null;
  so_luong_can_tuyen: number;
  muc_luong_tu: number | null;
  muc_luong_den: number | null;
  dia_diem: string | null;
  han_nop_ho_so: string | null;
  trang_thai: TrangThaiViTri;
  ly_do_tu_choi?: string | null;
  ngay_dang: string | null;
  ngay_tao?: string;
  tieu_chi?: TieuChi[];
  /** Trạng thái vai trò đang dùng chuyển tin sang được (Hình 11) — chỉ có ở GET /vi-tri/{id}. */
  chuyen_duoc?: TrangThaiViTri[];
}

export type LoaiTieuChi = "ky_nang" | "kinh_nghiem" | "hoc_van" | "ngoai_ngu";

export interface TieuChi {
  tieu_chi_id?: string;
  loai_tieu_chi: LoaiTieuChi;
  ky_nang_id: string | null;
  ky_nang?: string | null;
  ngon_ngu_id: string | null;
  ngon_ngu?: string | null;
  bac_id: string | null;
  bac_hoc?: string | null;
  muc_yeu_cau: number | null;
  bat_buoc: boolean;
  trong_so: number;
  mo_ta: string | null;
}

export interface KyNangDanhMuc { ky_nang_id: string; ten_chuan: string; ten_nhom: string | null }
export interface BacHoc { bac_id: string; ma_bac: string; ten_bac: string; thu_bac: number }
export interface NgonNgu { ngon_ngu_id: string; ma_ngon_ngu: string; ten_ngon_ngu: string }
export interface PhongBan { phong_ban_id: string; ma_phong_ban: string; ten_phong_ban: string }

export type TrangThaiDon =
  | "moi_nop" | "dang_sang_loc" | "da_cham_diem" | "can_kiem_tra_tay" | "vao_vong_phong_van"
  | "da_phong_van" | "trung_tuyen" | "khong_trung_tuyen" | "ung_vien_tu_choi" | "khong_phan_hoi" | "rut_ho_so";

/** Đúng nhãn ENUM tuyen_dung.e_nguon_ung_tuyen — có phép thử backend khớp với database. */
export type NguonUngTuyen =
  | "trang_cong_ty" | "topcv" | "vietnamworks" | "linkedin" | "facebook" | "email" | "gioi_thieu" | "khac";

/** Tiêu chí như trang công khai trả về: không có trọng số (cách chấm là nội bộ). */
export interface TieuChiCongKhai {
  loai_tieu_chi: LoaiTieuChi;
  ky_nang: string | null;
  ngon_ngu: string | null;
  bac_hoc: string | null;
  muc_yeu_cau: number | null;
  bat_buoc: boolean;
  mo_ta: string | null;
}

/** Tin trên trang tuyển dụng công khai (GET /cong-khai/viec-lam…) — mở được khi chưa đăng nhập. */
export interface TinCongKhai {
  vi_tri_id: string;
  ma_vi_tri: string;
  tieu_de: string;
  ten_phong_ban: string;
  mo_ta_cong_viec?: string;
  yeu_cau?: string | null;
  quyen_loi?: string | null;
  so_luong_can_tuyen: number;
  muc_luong_tu: number | null;
  muc_luong_den: number | null;
  dia_diem: string | null;
  han_nop_ho_so: string | null;
  ngay_dang: string | null;
  tieu_chi?: TieuChiCongKhai[];
}

export interface DongXepHang {
  don_id: string;
  ung_vien_id: string;
  ung_vien: string;
  email: string;
  trang_thai_don: TrangThaiDon;
  thu_hang: number | null;
  diem_tong: number | null;
  diem_ky_nang: number | null;
  diem_kinh_nghiem: number | null;
  diem_hoc_van: number | null;
  diem_ngoai_ngu: number | null;
  dat_tieu_chi_bat_buoc: boolean | null;
  ly_do_khong_dat: string[] | null;
  can_kiem_tra_tay: boolean | null;
  nhan_hien_thi: "rat_phu_hop" | "phu_hop" | "can_xem_xet_them";
  so_ky_nang_khop: number;
  so_ky_nang_thieu: number;
  giai_thich: string | null;
  thu_hang_mo_hinh: number | null;
  diem_mo_hinh: number | null;
  phien_ban_mo_hinh: string | null;
  ngay_cham: string | null;
  ngay_nop: string;
  nguon_ung_tuyen: NguonUngTuyen;
  /** Chuyên viên nhập hộ (lô nhập CV) — ứng viên chưa kích hoạt tài khoản. */
  nhap_ho?: boolean;
  /** Thông tin đang dùng để chấm do ai làm ra (0014): bộ trích, ứng viên tự sửa, chuyên viên bổ sung. */
  nguon_thong_tin?: NguonTrichXuat | null;
  ky_nang_khop?: string[];
  ky_nang_thieu_bat_buoc?: string[];
  ky_nang_thieu_uu_tien?: string[];
}

export interface BangXepHang {
  vi_tri_id: string;
  tong: number;
  sap_xep: "cong_thuc" | "mo_hinh" | "ngay_nop";
  cot_chinh: "cong_thuc";
  lan_xem_id: string;
  dong: DongXepHang[];
}

export interface KetQuaCham {
  cham_diem_id: string;
  nguon_cham: "cong_thuc" | "mo_hinh";
  diem_tong: number;
  diem_ky_nang: number;
  diem_kinh_nghiem: number;
  diem_hoc_van: number;
  diem_ngoai_ngu: number;
  thu_hang: number | null;
  dat_tieu_chi_bat_buoc: boolean;
  ly_do_khong_dat: string[];
  giai_thich: string;
  ngay_cham: string;
  trong_so_da_dung: Record<string, unknown>;
}

export interface ChiTietKyNang {
  nguon_cham: "cong_thuc" | "mo_hinh";
  loai_tieu_chi: LoaiTieuChi | null;
  ky_nang: string | null;
  bat_buoc: boolean | null;
  trong_so: number | null;
  cach_khop: "ten_chuan" | "tu_dong_nghia" | "ngu_nghia" | "khong_khop";
  muc_khop: number;
  diem_dong_gop: number;
  ghi_chu: string | null;
}

export interface ChiTietDon {
  don: DongXepHang & { vi_tri: string; vi_tri_id: string };
  cv_id: string;
  chuyen_duoc: TrangThaiDon[];
  trich_xuat: null | {
    tom_tat: string | null;
    do_tin_cay: number;
    can_kiem_tra_tay: boolean;
    ly_do_kiem_tra_tay: string | null;
    ngay_trich_xuat: string;
    nguon_trich_xuat: NguonTrichXuat;
  };
  ky_nang: { ten_tho: string; ten_chuan: string | null; do_khop_danh_muc: number | null }[];
  ngoai_ngu: { ten_ngon_ngu: string; ten_chung_chi: string | null; diem_chung_chi: number | null }[];
  ket_qua: KetQuaCham[];
  chi_tiet_ky_nang: ChiTietKyNang[];
  /** Bản trích đang dùng ở dạng sửa được; null khi hệ thống chưa / không đọc được CV. */
  ban_trich: BanTrich | null;
  /** Bản bộ trích đọc ban đầu — chỉ có khi bản đang dùng do người sửa. */
  ban_ai: BanTrich | null;
  /** Họ tên chuyên viên đã sửa, hoặc "Ứng viên". */
  nguoi_sua: string | null;
  sua_trich_duoc: boolean;
}

export type NguonTrichXuat = "ai_trich_xuat" | "ung_vien_sua" | "chuyen_vien_bo_sung";

/** Bốn thứ bước chấm dùng — dạng gửi lên PUT /ho-so-cv/{id}/trich-xuat. */
export interface NoiDungTrich {
  so_nam_kinh_nghiem: number | null;
  bac_hoc: string | null;
  ky_nang: { ky_nang_id: string; ten_chuan: string; nguon?: NguonTrichXuat }[];
  ngoai_ngu: { ma_ngon_ngu: string; ten_ngon_ngu?: string; ten_chung_chi: string; diem_chung_chi: number | null }[];
}

export interface BanTrich extends NoiDungTrich {
  trich_xuat_id: string;
  ten_bac: string | null;
  can_kiem_tra_tay: boolean;
  ly_do_kiem_tra_tay: string | null;
  nguon_trich_xuat: NguonTrichXuat;
  ngay_sua: string | null;
  ghi_chu_sua: string | null;
  nguon_van_ban: string | null;
}

export interface HoSoCV {
  cv_id: string;
  ten_tep: string;
  dinh_dang: string;
  kich_thuoc_byte: number;
  phien_ban: number;
  trang_thai_boc_tach: "cho_xu_ly" | "dang_xu_ly" | "thanh_cong" | "that_bai" | "cho_xu_ly_lai";
  ngay_tai_len: string;
  loi_gan_nhat?: string | null;
  trich_xuat?: null | {
    can_kiem_tra_tay: boolean;
    ly_do_kiem_tra_tay: string | null;
    nguon_van_ban: string | null;
    bac_hoc: string | null;
    so_nam_kinh_nghiem: number | null;
    ky_nang: string[];
    ngoai_ngu: { ten_ngon_ngu: string; ten_chung_chi: string | null; diem_chung_chi: number | null }[];
    nguon_trich_xuat: NguonTrichXuat;
    ngay_sua: string | null;
    chinh_sua: NoiDungTrich;
  };
  /** Sửa được thông tin hệ thống đọc: đã đọc xong (kể cả không đọc được) và CV chưa dùng cho đơn đã vào phỏng vấn. */
  sua_duoc?: boolean;
}

export interface DonCuaToi {
  don_id: string;
  vi_tri_id: string;
  vi_tri: string | null;
  trang_thai: TrangThaiDon;
  ngay_nop: string;
  ngay_cham: string | null;
  /** Có thể chứa null (tiêu chí không phải kỹ năng) — lọc trước khi hiện. */
  ky_nang_khop: (string | null)[] | null;
  ky_nang_con_thieu: (string | null)[] | null;
  /** Chỉ có ở đơn trúng tuyển (cột ứng viên đọc được của quyết định — không có điểm, lý do). */
  ngay_du_kien_nhan_viec: string | null;
  ung_vien_phan_hoi: "dong_y" | "tu_choi" | "chua_phan_hoi" | null;
}

export interface HangKiemTraTay {
  don_id: string;
  vi_tri_id: string;
  vi_tri: string;
  ung_vien: string;
  cv_id: string;
  ten_tep: string;
  do_tin_cay: number | null;
  ly_do_kiem_tra_tay: string | null;
  trang_thai_boc_tach: string;
  ngay_nop: string;
}

export interface ThongKeViTri {
  tong: number;
  theo_trang_thai: Partial<Record<TrangThaiDon, number>>;
}

/** Đúng nhãn ENUM tuyen_dung.e_trang_thai_dong_nhap. */
export type TrangThaiDongNhap = "cho_doc" | "dang_doc" | "da_doc" | "loi_doc" | "da_nhap" | "da_co_don" | "bo_qua";

/** Một lần nhập CV hàng loạt vào một tin (GET /vi-tri/{id}/lo-nhap). */
export interface LoNhapTomTat {
  lo_id: string;
  nguon_ung_tuyen: NguonUngTuyen;
  so_tep: number;
  ghi_chu: string | null;
  nguoi_nhap: string | null;
  ngay_tao: string;
  so_dong: number;
  dang_doc: number;
  cho_xac_nhan: number;
  da_nhap: number;
  da_co_don: number;
  bo_qua: number;
}

export interface DongLoNhap {
  dong_id: string;
  thu_tu: number;
  ten_tep: string;
  dinh_dang: string;
  kich_thuoc_byte: number;
  trang_thai: TrangThaiDongNhap;
  ho_ten_doc_duoc: string | null;
  email_doc_duoc: string | null;
  sdt_doc_duoc: string | null;
  loi: string | null;
  ung_vien_id: string | null;
  don_id: string | null;
  ung_vien: string | null;
  ngay_xac_nhan: string | null;
  /** 0017: tệp không thành CV đã bị xoá sau hạn giữ (liên hệ đọc được cũng đã gỡ). */
  ngay_xoa_tep: string | null;
}

export interface LoNhap {
  lo_id: string;
  vi_tri_id: string;
  ma_vi_tri: string;
  tieu_de: string;
  nguon_ung_tuyen: NguonUngTuyen;
  so_tep: number;
  ghi_chu: string | null;
  nguoi_nhap_id: string;
  nguoi_nhap: string | null;
  ngay_tao: string;
  dong?: DongLoNhap[];
}

export interface KetQuaXacNhan {
  dong_id: string;
  trang_thai: TrangThaiDongNhap | "loi";
  ghi_chu?: string | null;
  loi?: string;
  don_id?: string;
}

/** GET /xac-thuc/ma/{ma}: thông tin cho trang đặt mật khẩu (không tiêu mã). */
export interface ThongTinMa {
  muc_dich: "dat_lai_mat_khau" | "kich_hoat" | "ung_tuyen_nhanh" | "xac_minh_email";
  ho_ten: string;
  email: string;
  can_dong_y: boolean;
  tieu_de_tin: string | null;
  /** Thư mời nhân viên (0015) cũng dùng mã kich_hoat — trang phải nói đúng người. */
  la_nhan_vien?: boolean;
}

// ---- Quản trị (giai đoạn 4) ----
export type VaiTroNoiBo = "tuyen_dung" | "truong_bo_phan" | "quan_tri";
export interface GanVaiTro {
  ma_vai_tro: VaiTroNoiBo;
  pham_vi_phong_ban_id: string | null;
  hieu_luc_den: string | null;
  ghi_chu?: string | null;
}
export interface NguoiDungQT {
  nguoi_dung_id: string;
  ho_ten: string;
  email: string;
  trang_thai: "cho_kich_hoat" | "dang_hoat_dong" | "tam_khoa" | "da_khoa";
  nguon_tai_khoan: string;
  lan_dang_nhap_cuoi: string | null;
  ngay_tao: string;
  phong_ban_id: string | null;
  ten_phong_ban: string | null;
  la_ung_vien: boolean;
  vai_tro: (GanVaiTro & { ten_vai_tro: string; ten_pham_vi: string | null; con_hieu_luc: boolean })[];
}
export interface PhongBanQT {
  phong_ban_id: string;
  ma_phong_ban: string;
  ten_phong_ban: string;
  dang_hoat_dong: boolean;
  so_nhan_vien: number;
  so_tin: number;
}
export interface KyNangDeXuat {
  ky_nang_id: string;
  ten_chuan: string;
  mo_ta: string | null;
  ngay_tao: string;
  nguoi_de_xuat: string | null;
  gan_giong: { ky_nang_id: string; ten_chuan: string }[];
}


// ------------------------------------------------------------ phỏng vấn, thông báo, báo cáo (giai đoạn 3)

/** Đúng nhãn ENUM tuyen_dung.e_trang_thai_lich (Hình 11). */
export type TrangThaiLich =
  | "da_len_lich" | "cho_xac_nhan" | "da_xac_nhan" | "doi_lich" | "hoan_thanh" | "ung_vien_vang" | "da_huy";
export type HinhThucPhongVan = "truc_tiep" | "truc_tuyen" | "dien_thoai";
export type VaiTroPhongVan = "chu_tri" | "nguoi_phong_van" | "quan_sat";
export type DeXuatPhongVan = "tuyen" | "can_can_nhac" | "khong_tuyen";

export interface NguoiChonDuoc {
  nguoi_dung_id: string;
  ho_ten: string;
  email: string;
  ma_vai_tro: "tuyen_dung" | "truong_bo_phan";
}

export interface PhieuDanhGia {
  danh_gia_id: string;
  lich_id: string;
  nguoi_danh_gia_id: string;
  nguoi_danh_gia: string | null;
  diem_chuyen_mon: number;
  diem_thai_do: number;
  diem_giao_tiep: number | null;
  nhan_xet: string;
  de_xuat: DeXuatPhongVan;
  ngay_danh_gia: string;
}

export interface LichPhongVan {
  lich_id: string;
  don_id: string;
  vong_phong_van: number;
  thoi_gian_bat_dau: string;
  thoi_luong_phut: number;
  hinh_thuc: HinhThucPhongVan;
  dia_diem_hoac_link: string | null;
  ghi_chu: string | null;
  trang_thai: TrangThaiLich;
  phan_hoi_ung_vien: string | null;
  lan_moi: number;
  nguoi_tao: string | null;
  nguoi_phong_van: { nguoi_dung_id: string; ho_ten: string | null; vai_tro_phong_van: VaiTroPhongVan; da_danh_gia: boolean }[];
  phieu: PhieuDanhGia[];
  chuyen_duoc: TrangThaiLich[];
  toi_phong_van: boolean;
}

export interface QuyetDinhTuyenDung {
  quyet_dinh_id: string;
  nguoi_quyet_dinh: string | null;
  ket_qua: "trung_tuyen" | "khong_trung_tuyen" | "du_phong";
  ly_do: string;
  diem_ho_so: number | null;
  diem_phong_van: number | null;
  muc_luong_de_xuat: number | null;
  ngay_du_kien_nhan_viec: string | null;
  ung_vien_phan_hoi: string | null;
  ngay_quyet_dinh: string;
}

/** GET /don/{id}/phong-van */
export interface PhongVanCuaDon {
  lich: LichPhongVan[];
  quyet_dinh: QuyetDinhTuyenDung | null;
  dat_lich_duoc: boolean;
  quyet_dinh_duoc: boolean;
}

/** GET /lich-phong-van — trang "Lịch phỏng vấn" của nội bộ. */
export interface LichTrongDanhSach {
  lich_id: string;
  don_id: string;
  vi_tri_id: string;
  vi_tri: string;
  ung_vien: string | null;
  vong_phong_van: number;
  thoi_gian_bat_dau: string;
  thoi_luong_phut: number;
  hinh_thuc: HinhThucPhongVan;
  dia_diem_hoac_link: string | null;
  trang_thai: TrangThaiLich;
  trang_thai_don: TrangThaiDon;
  vai_tro_cua_toi: VaiTroPhongVan | null;
  toi_da_danh_gia: boolean;
  can_viet_phieu: boolean;
  nguoi_phong_van: (string | null)[];
}

/** GET /lich-phong-van/cua-toi — phía ứng viên: không có người phỏng vấn, phiếu hay điểm. */
export interface LichCuaToi {
  lich_id: string;
  don_id: string;
  vi_tri: string | null;
  vong_phong_van: number;
  trang_thai: TrangThaiLich;
  phan_hoi_ung_vien: string | null;
  /** null khi lịch đang được xếp lại (giờ mới chưa chốt). */
  thoi_gian_bat_dau: string | null;
  thoi_luong_phut: number;
  hinh_thuc: HinhThucPhongVan;
  dia_diem_hoac_link: string | null;
  ghi_chu: string | null;
  chuyen_duoc: TrangThaiLich[];
}

export interface ThongBao {
  thong_bao_id: string;
  loai_thong_bao: "he_thong" | "ho_so" | "moi_phong_van" | "ket_qua" | "nhac_viec";
  tieu_de: string;
  noi_dung: string;
  lien_ket: string | null;
  da_doc: boolean;
  ngay_gui: string;
}

/** GET /bao-cao/pheu — mỗi tin một dòng. */
export interface DongPheu {
  vi_tri_id: string;
  ma_vi_tri: string;
  tieu_de: string;
  ten_phong_ban: string;
  trang_thai: TrangThaiViTri;
  so_luong_can_tuyen: number;
  ngay_dang: string | null;
  so_ho_so: number;
  so_da_cham: number;
  so_vao_phong_van: number;
  so_da_phong_van: number;
  so_trung_tuyen: number;
  /** 0017: quyết định dự phòng chưa chốt. */
  so_du_phong: number;
  so_tu_choi_nhan_viec: number;
  so_ngay_tuyen_tb: number | null;
  so_mo_hinh_da_cham: number | null;
  so_duoc_moi: number | null;
  cong_thuc_trung_lua_chon: number | null;
  mo_hinh_trung_lua_chon: number | null;
  hang_tb_duoc_moi_cong_thuc: number | null;
  hang_tb_duoc_moi_mo_hinh: number | null;
  hang_tb_trung_tuyen_cong_thuc: number | null;
  hang_tb_trung_tuyen_mo_hinh: number | null;
}

export interface DongNguon {
  nguon_ung_tuyen: NguonUngTuyen;
  so_ho_so: number;
  so_nhap_ho: number;
  so_vao_phong_van: number;
  so_trung_tuyen: number;
}

/** Danh mục kỹ năng đã duyệt ở màn hình quản trị (0017). */
export interface KyNangQT {
  ky_nang_id: string;
  ten_chuan: string;
  mo_ta: string | null;
  nhom_id: string | null;
  ten_nhom: string | null;
  dang_hoat_dong: boolean;
  ngay_cap_nhat: string;
  tu_dong_nghia: { tu_dong_nghia_id: string; tu_dong_nghia: string; nguon: string }[];
  so_tieu_chi: number;
}
export interface NhomKyNangQT { nhom_id: string; ma_nhom: string; ten_nhom: string; thu_tu_hien_thi: number; so_ky_nang: number }
