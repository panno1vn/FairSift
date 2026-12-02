import { describe, expect, it } from "vitest";

import { vaiTroDuocVao } from "../components/KhungTrang";
import {
  gioPhongVan, ngayPhongVan, NUT_LICH, sangODatetime, TRANG_THAI_LICH, TRANG_THAI_LICH_UNG_VIEN, tuODatetime, tyLe,
} from "../nhan";

describe("lịch phỏng vấn (giai đoạn 3)", () => {
  it("đủ nhãn cho 7 trạng thái của Hình 11, phía ứng viên không nhắc điểm / chấm", () => {
    expect(Object.keys(TRANG_THAI_LICH)).toHaveLength(7);
    expect(Object.keys(TRANG_THAI_LICH_UNG_VIEN).sort()).toEqual(Object.keys(TRANG_THAI_LICH).sort());
    for (const nhan of Object.values(TRANG_THAI_LICH_UNG_VIEN)) expect(nhan).not.toMatch(/điểm|chấm|hạng/i);
    // da_len_lich là trạng thái xuất phát, không có nút "chuyển sang"
    expect(NUT_LICH.da_len_lich).toBeUndefined();
  });

  it("giờ viết như thư mời, theo giờ Việt Nam dù trình duyệt ở múi giờ nào", () => {
    expect(gioPhongVan("2026-10-20T02:30:00Z")).toBe("09:30, thứ Ba 20/10/2026");
    expect(gioPhongVan("2026-10-20T20:00:00Z")).toBe("03:00, thứ Tư 21/10/2026");   // qua nửa đêm ở Việt Nam
    expect(ngayPhongVan("2026-10-25T01:00:00Z")).toBe("Chủ nhật, 25/10/2026");
    expect(gioPhongVan(null)).toBe("—");
  });

  it("ô datetime-local nhập giờ Việt Nam ↔ ISO giữ nguyên thời điểm", () => {
    expect(tuODatetime("2026-10-20T09:30")).toBe("2026-10-20T02:30:00.000Z");
    expect(sangODatetime("2026-10-20T02:30:00.000Z")).toBe("2026-10-20T09:30");
  });

  it("tỷ lệ báo cáo: mẫu 0 không chia", () => {
    expect(tyLe(1, 3)).toBe("33%");
    expect(tyLe(0, 0)).toBe("—");
  });

  it("lịch phỏng vấn và báo cáo chỉ dành cho nội bộ", () => {
    expect(vaiTroDuocVao("/lich-phong-van")).toEqual(["dis_tuyen_dung", "dis_truong_bo_phan", "dis_quan_tri"]);
    expect(vaiTroDuocVao("/bao-cao")).not.toContain("dis_ung_vien");
  });
});
