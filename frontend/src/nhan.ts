/** Nhãn hiển thị và vài phép tính thuần (không gọi API) — có phép thử riêng ở src/thu/. */
import type {
  DeXuatPhongVan, HinhThucPhongVan, LoaiTieuChi, NguonUngTuyen, TrangThaiDon, TrangThaiDongNhap, TrangThaiLich,
  TrangThaiViTri, VaiTro, VaiTroPhongVan,
} from "./api/kieu";
import type { MauNhan } from "./components/chung";

export const TEN_VAI_TRO: Record<VaiTro, string> = {
  dis_ung_vien: "Ứng viên",
  dis_tuyen_dung: "Chuyên viên tuyển dụng",
  dis_truong_bo_phan: "Trưởng bộ phận",
  dis_quan_tri: "Quản trị viên",
};

export const TRANG_THAI_VI_TRI: Record<TrangThaiViTri, string> = {
  nhap: "Nháp", cho_duyet: "Chờ duyệt", bi_tu_choi: "Bị từ chối",
  dang_dang: "Đang đăng", tam_dung: "Tạm dừng", da_dong: "Đã đóng",
};

/** Nhãn nội bộ — đúng 11 trạng thái của Hình 10. */
export const TRANG_THAI_DON: Record<TrangThaiDon, string> = {
  moi_nop: "Mới nộp", dang_sang_loc: "Đang sàng lọc", da_cham_diem: "Đã chấm điểm",
  can_kiem_tra_tay: "Cần kiểm tra tay", vao_vong_phong_van: "Vào vòng phỏng vấn", da_phong_van: "Đã phỏng vấn",
  trung_tuyen: "Trúng tuyển", khong_trung_tuyen: "Không trúng tuyển", ung_vien_tu_choi: "Ứng viên từ chối",
  khong_phan_hoi: "Không phản hồi", rut_ho_so: "Đã rút hồ sơ",
};

/** Nhãn ứng viên thấy (Hình 17, Bảng 10b): ba trạng thái nội bộ của bước sàng lọc gộp thành "Đang xem
 * xét" — ứng viên không cần biết hồ sơ chờ máy hay chờ người, và cờ "cần kiểm tra tay" không bị hiểu là
 * bị đánh giá thấp. khong_trung_tuyen hiện là "Chưa phù hợp lần này". */
export const TRANG_THAI_DON_UNG_VIEN: Record<TrangThaiDon, string> = {
  moi_nop: "Đã nộp", dang_sang_loc: "Đang xem xét", da_cham_diem: "Đang xem xét",
  can_kiem_tra_tay: "Đang xem xét", vao_vong_phong_van: "Mời phỏng vấn", da_phong_van: "Đã phỏng vấn",
  trung_tuyen: "Trúng tuyển", khong_trung_tuyen: "Chưa phù hợp lần này", ung_vien_tu_choi: "Đã từ chối",
  khong_phan_hoi: "Hết hạn phản hồi", rut_ho_so: "Đã rút hồ sơ",
};

/** Bước trên thanh tiến trình của ứng viên: 0 Đã nộp, 1 Đang xem xét, 2 Phỏng vấn, 3 Kết quả. */
export function buocUngVien(t: TrangThaiDon): number {
  if (t === "moi_nop") return 0;
  if (t === "dang_sang_loc" || t === "da_cham_diem" || t === "can_kiem_tra_tay") return 1;
  if (t === "vao_vong_phong_van" || t === "da_phong_van") return 2;
  return 3;
}

export const DON_CON_XU_LY: TrangThaiDon[] = [
  "moi_nop", "dang_sang_loc", "da_cham_diem", "can_kiem_tra_tay", "vao_vong_phong_van", "da_phong_van",
];

/** Nút bấm cho từng mũi tên chuyên viên / trưởng bộ phận đi được (danh sách do backend trả về). */
export const NUT_CHUYEN: Partial<Record<TrangThaiDon, { nhan: string; kieu: "chinh" | "phu" | "nguy_hiem" }>> = {
  vao_vong_phong_van: { nhan: "Mời phỏng vấn", kieu: "chinh" },
  da_phong_van: { nhan: "Đã phỏng vấn xong", kieu: "phu" },
  trung_tuyen: { nhan: "Quyết định tuyển", kieu: "chinh" },
  khong_trung_tuyen: { nhan: "Không trúng tuyển", kieu: "nguy_hiem" },
  khong_phan_hoi: { nhan: "Ứng viên không phản hồi", kieu: "phu" },
  ung_vien_tu_choi: { nhan: "Ứng viên từ chối nhận việc", kieu: "phu" },
  dang_sang_loc: { nhan: "Đã kiểm tra — chấm lại", kieu: "chinh" },
};

export const TEN_LOAI_TIEU_CHI: Record<LoaiTieuChi, string> = {
  ky_nang: "Kỹ năng", kinh_nghiem: "Kinh nghiệm", hoc_van: "Học vấn", ngoai_ngu: "Ngoại ngữ",
};

export const CACH_KHOP: Record<string, string> = {
  ten_chuan: "Tên chuẩn", tu_dong_nghia: "Từ đồng nghĩa", ngu_nghia: "Gần nghĩa", khong_khop: "Không có",
};

/** Màu ô điểm theo nhãn database tính từ tham số cham_diem.nguong_hien_thi (0016) — chỉ để quét bằng mắt, KHÔNG dùng
 * để loại hồ sơ. Ngưỡng không chép sang TypeScript: quản trị viên đổi ngưỡng thì màu đổi theo. */
export function mauDiem(diem: number | null | undefined, nhan?: string | null): "xanh" | "vang" | "xam" {
  if (diem == null) return "xam";
  return nhan === "rat_phu_hop" ? "xanh" : nhan === "phu_hop" ? "vang" : "xam";
}

export function so(x: number | null | undefined, chuSo = 1): string {
  if (x == null) return "—";
  return x.toLocaleString("vi-VN", { maximumFractionDigits: chuSo });
}

export function ngay(s: string | null | undefined): string {
  if (!s) return "—";
  return new Date(s).toLocaleDateString("vi-VN");
}

export function luong(tu: number | null, den: number | null): string {
  const f = (x: number) => `${(x / 1_000_000).toLocaleString("vi-VN", { maximumFractionDigits: 1 })} triệu`;
  if (tu && den) return `${f(tu)} – ${f(den)}`;
  if (tu) return `từ ${f(tu)}`;
  if (den) return `đến ${f(den)}`;
  return "Thoả thuận";
}

export type NhomTrongSo = "kn" | "nam" | "hoc" | "nn";
export const NHOM_CUA_LOAI: Record<LoaiTieuChi, NhomTrongSo> = {
  ky_nang: "kn", kinh_nghiem: "nam", hoc_van: "hoc", ngoai_ngu: "nn",
};

/**
 * Chia trọng số của mỗi nhóm (phần trăm nguyên) đều cho các tiêu chí trong nhóm, ra số thập phân 4 chữ số
 * (`tieu_chi_sang_loc.trong_so` là numeric(5,4)). Phần dư dồn vào tiêu chí đầu nhóm, để tổng ĐÚNG 1.0000 —
 * trigger trg_tong_trong_so so sánh tổng làm tròn 4 chữ số với 1.
 */
export function chiaTrongSo(loai: LoaiTieuChi[], phanTram: Record<NhomTrongSo, number>): number[] {
  const ra = loai.map(() => 0);
  for (const nhom of Object.keys(phanTram) as NhomTrongSo[]) {
    const vt = loai.map((l, i) => (NHOM_CUA_LOAI[l] === nhom ? i : -1)).filter((i) => i >= 0);
    if (!vt.length) continue;
    const tong = Math.round(phanTram[nhom] * 100); // phần vạn
    const moi = Math.floor(tong / vt.length);
    vt.forEach((i, k) => {
      ra[i] = (moi + (k === 0 ? tong - moi * vt.length : 0)) / 10000;
    });
  }
  return ra;
}

/** Ngược lại: tổng trọng số đang lưu của từng nhóm, ra phần trăm (để nạp lại các thanh trượt). */
export function phanTramTheoNhom(ds: { loai_tieu_chi: LoaiTieuChi; trong_so: number }[]): Record<NhomTrongSo, number> {
  const ra: Record<NhomTrongSo, number> = { kn: 0, nam: 0, hoc: 0, nn: 0 };
  for (const t of ds) ra[NHOM_CUA_LOAI[t.loai_tieu_chi]] += t.trong_so * 100;
  for (const k of Object.keys(ra) as NhomTrongSo[]) ra[k] = Math.round(ra[k]);
  return ra;
}

export const TEN_NGUON: Record<NguonUngTuyen, string> = {
  trang_cong_ty: "Trang công ty", topcv: "TopCV", vietnamworks: "VietnamWorks", linkedin: "LinkedIn",
  facebook: "Facebook", email: "Email", gioi_thieu: "Giới thiệu", khac: "Khác",
};

export function laNguon(s: string | null | undefined): s is NguonUngTuyen {
  return !!s && Object.prototype.hasOwnProperty.call(TEN_NGUON, s);
}

/** Link đăng lên một kênh: trang tin công khai + ``?nguon=`` để biết hồ sơ đến từ đâu. */
export function linkKenh(goc: string, maViTri: string, nguon: NguonUngTuyen): string {
  const url = `${goc.replace(/\/$/, "")}/viec-lam/${encodeURIComponent(maViTri)}`;
  return nguon === "trang_cong_ty" ? url : `${url}?nguon=${nguon}`;
}

export const TRANG_THAI_DONG_NHAP: Record<TrangThaiDongNhap, string> = {
  cho_doc: "Chờ đọc", dang_doc: "Đang đọc", da_doc: "Chờ xác nhận", loi_doc: "Không đọc được chữ",
  da_nhap: "Đã nhập", da_co_don: "Đã có đơn", bo_qua: "Bỏ qua",
};


// ------------------------------------------------------------------------- phỏng vấn (Hình 11)
export const TRANG_THAI_LICH: Record<TrangThaiLich, string> = {
  da_len_lich: "Đã lên lịch (chưa gửi thư)", cho_xac_nhan: "Chờ ứng viên xác nhận", da_xac_nhan: "Ứng viên đã xác nhận",
  doi_lich: "Ứng viên xin đổi lịch", hoan_thanh: "Đã phỏng vấn", ung_vien_vang: "Ứng viên vắng", da_huy: "Đã huỷ",
};
/** Phía ứng viên: lịch nháp không hiện; da_len_lich sau một lần mời = đang xếp lại. */
export const TRANG_THAI_LICH_UNG_VIEN: Record<TrangThaiLich, string> = {
  da_len_lich: "Đang xếp lịch mới", cho_xac_nhan: "Chờ bạn xác nhận", da_xac_nhan: "Đã xác nhận tham dự",
  doi_lich: "Đã gửi yêu cầu đổi lịch", hoan_thanh: "Đã phỏng vấn", ung_vien_vang: "Vắng mặt", da_huy: "Đã huỷ",
};
export const MAU_LICH: Record<TrangThaiLich, MauNhan> = {
  da_len_lich: "xam", cho_xac_nhan: "vang", da_xac_nhan: "xanh-la", doi_lich: "cam",
  hoan_thanh: "xanh-duong", ung_vien_vang: "do", da_huy: "xam",
};
/** Nút cho từng mũi tên lịch chuyên viên đi được (backend trả chuyen_duoc). doi_lich mở biểu mẫu đổi giờ. */
export const NUT_LICH: Partial<Record<TrangThaiLich, { nhan: string; kieu: "chinh" | "phu" | "nguy_hiem" }>> = {
  cho_xac_nhan: { nhan: "Gửi thư mời", kieu: "chinh" },
  da_xac_nhan: { nhan: "Ghi nhận ứng viên đã xác nhận", kieu: "phu" },
  doi_lich: { nhan: "Đổi giờ / địa điểm", kieu: "phu" },
  hoan_thanh: { nhan: "Đã phỏng vấn xong", kieu: "chinh" },
  ung_vien_vang: { nhan: "Ứng viên vắng", kieu: "phu" },
  da_huy: { nhan: "Huỷ buổi phỏng vấn", kieu: "nguy_hiem" },
};
export const HINH_THUC_PV: Record<HinhThucPhongVan, string> = {
  truc_tiep: "Trực tiếp", truc_tuyen: "Trực tuyến", dien_thoai: "Điện thoại",
};
export const VAI_TRO_PV: Record<VaiTroPhongVan, string> = {
  chu_tri: "Chủ trì", nguoi_phong_van: "Phỏng vấn", quan_sat: "Quan sát",
};
export const DE_XUAT_PV: Record<DeXuatPhongVan, string> = {
  tuyen: "Nên tuyển", can_can_nhac: "Cần cân nhắc", khong_tuyen: "Không nên tuyển",
};

/** Giờ phỏng vấn luôn theo giờ Việt Nam (UTC+7, không đổi giờ mùa hè) — như thư mời (tuyen_dung.gio_viet), dù trình
 * duyệt đặt múi giờ nào: chuyên viên đặt 9:00 thì ứng viên, người phỏng vấn, thư và tệp .ics cùng thấy 9:00. */
const LECH_VN = 7 * 3600_000;
const p2 = (n: number) => String(n).padStart(2, "0");
function gioVn(s: string): Date {
  return new Date(Date.parse(s) + LECH_VN);   // đọc bằng getUTC*() = giờ Việt Nam
}

/** "09:30, thứ Ba 20/10/2026". */
export function gioPhongVan(s: string | null | undefined): string {
  if (!s) return "—";
  const d = gioVn(s);
  const thu = ["Chủ nhật", "thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy"][d.getUTCDay()];
  return `${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}, ${thu} ${p2(d.getUTCDate())}/${p2(d.getUTCMonth() + 1)}/${d.getUTCFullYear()}`;
}

/** "thứ Ba, 20/10/2026" — tiêu đề nhóm theo ngày ở trang Lịch phỏng vấn. */
export function ngayPhongVan(s: string): string {
  return gioPhongVan(s).split(", ")[1].replace(/ (\d{2}\/)/, ", $1");
}

/** Giá trị cho <input type="datetime-local"> (giờ Việt Nam) ↔ ISO gửi API. */
export function sangODatetime(iso: string): string {
  const d = gioVn(iso);
  return `${d.getUTCFullYear()}-${p2(d.getUTCMonth() + 1)}-${p2(d.getUTCDate())}T${p2(d.getUTCHours())}:${p2(d.getUTCMinutes())}`;
}
export function tuODatetime(gtri: string): string {
  return new Date(`${gtri}:00+07:00`).toISOString();
}

/** Tỷ lệ phần trăm cho báo cáo; mẫu 0 → "—". */
export function tyLe(tu: number | null | undefined, mau: number | null | undefined): string {
  if (!mau || tu == null) return "—";
  return `${Math.round((100 * tu) / mau)}%`;
}
