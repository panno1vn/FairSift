import { describe, expect, it } from "vitest";

import type { TrangThaiDon } from "../api/kieu";
import { buocUngVien, chiaTrongSo, mauDiem, phanTramTheoNhom, TRANG_THAI_DON, TRANG_THAI_DON_UNG_VIEN } from "../nhan";

describe("chiaTrongSo", () => {
  it("tổng đúng 1.0000 kể cả khi chia không hết (trigger trg_tong_trong_so so sánh 4 chữ số)", () => {
    const loai = ["ky_nang", "ky_nang", "ky_nang", "kinh_nghiem", "hoc_van", "ngoai_ngu"] as const;
    const ts = chiaTrongSo([...loai], { kn: 40, nam: 30, hoc: 20, nn: 10 });
    expect(ts).toEqual([0.1334, 0.1333, 0.1333, 0.3, 0.2, 0.1]);
    expect(Math.round(ts.reduce((a, b) => a + b, 0) * 10000)).toBe(10000);
  });

  it("nhóm không có tiêu chí thì không chia, tiêu chí của nhóm 0% nhận 0", () => {
    expect(chiaTrongSo(["ky_nang", "ngoai_ngu"], { kn: 100, nam: 0, hoc: 0, nn: 0 })).toEqual([1, 0]);
  });

  it("mọi cách chia 3–7 tiêu chí kỹ năng đều cộng đúng 100%", () => {
    for (let n = 1; n <= 7; n++) {
      const ts = chiaTrongSo([...Array(n).fill("ky_nang"), "kinh_nghiem"], { kn: 70, nam: 30, hoc: 0, nn: 0 });
      expect(Math.round(ts.reduce((a, b) => a + b, 0) * 10000)).toBe(10000);
      ts.forEach((x) => expect(Number(x.toFixed(4))).toBe(x));
    }
  });

  it("đọc ngược trọng số đang lưu ra phần trăm từng nhóm", () => {
    const ds = chiaTrongSo(["ky_nang", "ky_nang", "ky_nang", "kinh_nghiem"], { kn: 55, nam: 45, hoc: 0, nn: 0 });
    const loai = ["ky_nang", "ky_nang", "ky_nang", "kinh_nghiem"] as const;
    expect(phanTramTheoNhom(loai.map((l, i) => ({ loai_tieu_chi: l, trong_so: ds[i] })))).toEqual({ kn: 55, nam: 45, hoc: 0, nn: 0 });
  });
});

describe("nhãn trạng thái", () => {
  const tat = Object.keys(TRANG_THAI_DON) as TrangThaiDon[];

  it("đủ 11 trạng thái của Hình 10 ở cả hai bộ nhãn", () => {
    expect(tat).toHaveLength(11);
    expect(Object.keys(TRANG_THAI_DON_UNG_VIEN).sort()).toEqual([...tat].sort());
  });

  it("ứng viên không thấy chữ nào lộ việc máy chấm hay cờ kiểm tra tay", () => {
    for (const t of ["dang_sang_loc", "da_cham_diem", "can_kiem_tra_tay"] as TrangThaiDon[]) {
      expect(TRANG_THAI_DON_UNG_VIEN[t]).toBe("Đang xem xét");
      expect(buocUngVien(t)).toBe(1);
    }
    expect(TRANG_THAI_DON_UNG_VIEN.khong_trung_tuyen).toBe("Chưa phù hợp lần này");
    for (const t of tat) expect(TRANG_THAI_DON_UNG_VIEN[t]).not.toMatch(/điểm|chấm|kiểm tra tay|loại/i);
  });

  it("màu ô điểm theo nhãn database (ngưỡng là tham số, mục 6.5)", () => {
    // Màu theo nhãn database tính từ tham số cham_diem.nguong_hien_thi (0016), không theo ngưỡng chép sang TypeScript.
    expect([mauDiem(55, "rat_phu_hop"), mauDiem(90, "phu_hop"), mauDiem(90, "can_xem_xet_them"), mauDiem(null, "rat_phu_hop")])
      .toEqual(["xanh", "vang", "xam", "xam"]);
  });
});

describe("quay lại trang cũ sau đăng nhập", async () => {
  const { trangSauDangNhap, vaiTroDuocVao } = await import("../components/KhungTrang");

  it("chỉ quay lại khi vai trò mới được vào trang đó", () => {
    expect(trangSauDangNhap("/tin/moi", "dis_tuyen_dung")).toBe("/tin/moi");
    // Chuyên viên đăng xuất ở /tin/moi, trưởng bộ phận đăng nhập trên cùng máy: về trang chính của mình.
    expect(trangSauDangNhap("/tin/moi", "dis_truong_bo_phan")).toBe("/tin");
    expect(trangSauDangNhap("/don/abc", "dis_ung_vien")).toBe("/viec-lam");
    expect(trangSauDangNhap("/ho-so-cua-toi?x=1", "dis_ung_vien")).toBe("/ho-so-cua-toi?x=1");
    expect(trangSauDangNhap(undefined, "dis_quan_tri")).toBe("/tin");
  });

  it("trang công khai không bị chặn", () => {
    expect(vaiTroDuocVao("/dang-nhap")).toBeNull();
    expect(vaiTroDuocVao("/kiem-tra-tay")).not.toContain("dis_quan_tri");
  });
});

describe("link theo kênh và nguồn ứng tuyển", async () => {
  const { laNguon, linkKenh, TEN_NGUON } = await import("../nhan");
  const { trangSauDangNhap, vaiTroDuocVao } = await import("../components/KhungTrang");

  it("mỗi kênh một link về trang tin công khai, trang công ty không kèm ?nguon", () => {
    expect(linkKenh("https://tuyendung.congty.vn/", "CNTT-2026-001", "topcv"))
      .toBe("https://tuyendung.congty.vn/viec-lam/CNTT-2026-001?nguon=topcv");
    expect(linkKenh("https://tuyendung.congty.vn", "CNTT-2026-001", "trang_cong_ty"))
      .toBe("https://tuyendung.congty.vn/viec-lam/CNTT-2026-001");
  });

  it("chỉ nhận đúng nhãn nguồn của database", () => {
    expect(Object.keys(TEN_NGUON)).toHaveLength(8);
    expect([laNguon("linkedin"), laNguon("abc"), laNguon(null), laNguon("toString")]).toEqual([true, false, false, false]);
  });

  it("trang tin công khai không cần vai trò; nộp hồ sơ chỉ dành cho ứng viên", () => {
    expect(vaiTroDuocVao("/viec-lam")).toBeNull();
    expect(vaiTroDuocVao("/viec-lam/CNTT-2026-001")).toBeNull();
    expect(vaiTroDuocVao("/viec-lam/CNTT-2026-001/ung-tuyen")).toEqual(["dis_ung_vien"]);
    // Khách bấm "Ứng tuyển" từ link TopCV → đăng ký → quay lại đúng bước nộp, giữ ?nguon.
    expect(trangSauDangNhap("/viec-lam/CNTT-2026-001/ung-tuyen", "dis_ung_vien")).toBe("/viec-lam/CNTT-2026-001/ung-tuyen");
    expect(trangSauDangNhap("/viec-lam/CNTT-2026-001?nguon=topcv", "dis_tuyen_dung")).toBe("/viec-lam/CNTT-2026-001?nguon=topcv");
    expect(trangSauDangNhap("/dang-nhap", "dis_ung_vien")).toBe("/viec-lam");
  });
});
