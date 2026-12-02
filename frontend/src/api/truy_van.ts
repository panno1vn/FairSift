/** Các truy vấn dùng ở nhiều màn hình (react-query). Khoá truy vấn đặt ở một chỗ để huỷ bộ nhớ đệm cho đúng. */
import { useQuery } from "@tanstack/react-query";

import { goi } from "./client";
import type { BacHoc, NgonNgu, PhongBan, ThongKeViTri, ViTri } from "./kieu";

export const KHOA = {
  viTri: (id: string) => ["vi-tri", id] as const,
  thongKe: (id: string) => ["vi-tri", id, "thong-ke"] as const,
  xepHang: (id: string) => ["vi-tri", id, "xep-hang"] as const,
  don: (id: string) => ["don", id] as const,
};

export function useViTri(id: string | undefined) {
  return useQuery({ queryKey: KHOA.viTri(id ?? ""), queryFn: () => goi<ViTri>(`/vi-tri/${id}`), enabled: !!id });
}

/** Số đơn theo trạng thái. Đang có đơn chờ chấm thì hỏi lại mỗi 5 giây — rẻ, không ghi nhật ký như bảng xếp hạng. */
export function useThongKe(id: string | undefined, theoDoi = false) {
  return useQuery({
    queryKey: KHOA.thongKe(id ?? ""),
    queryFn: () => goi<ThongKeViTri>(`/vi-tri/${id}/thong-ke`),
    enabled: !!id,
    refetchInterval: (q) => {
      const t = q.state.data?.theo_trang_thai;
      return theoDoi && t && (t.moi_nop || t.dang_sang_loc) ? 5000 : false;
    },
  });
}

const LAU = { staleTime: 10 * 60_000 };
export const usePhongBan = (bat = true) =>
  useQuery({ queryKey: ["danh-muc", "phong-ban"], queryFn: () => goi<PhongBan[]>("/danh-muc/phong-ban"), enabled: bat, ...LAU });
export const useBacHoc = () =>
  useQuery({ queryKey: ["danh-muc", "bac-hoc"], queryFn: () => goi<BacHoc[]>("/danh-muc/bac-hoc"), ...LAU });
export const useNgonNgu = () =>
  useQuery({ queryKey: ["danh-muc", "ngon-ngu"], queryFn: () => goi<NgonNgu[]>("/danh-muc/ngon-ngu"), ...LAU });

/** Mở CV gốc. Mỗi lần mở được ghi vào audit.nhat_ky_truy_cap_cv (backend làm). PDF / ảnh mở ở thẻ mới,
 * DOCX thì tải về. Thẻ mới mở ngay lúc bấm (trước khi chờ mạng) để trình duyệt không chặn cửa sổ bật lên. */
export async function moCvGoc(cvId: string, dinhDang?: string): Promise<void> {
  const xemDuoc = !dinhDang || ["pdf", "jpg", "png"].includes(dinhDang);
  const cuaSo = xemDuoc ? window.open("", "_blank") : null;
  try {
    const tep = await goi<Blob>(`/ho-so-cv/${cvId}/tep`, { blob: true });
    const url = URL.createObjectURL(tep);
    if (cuaSo && (tep.type.startsWith("image/") || tep.type === "application/pdf")) {
      cuaSo.location.href = url;
    } else {
      cuaSo?.close();
      const a = document.createElement("a");
      a.href = url;
      a.download = `cv-${cvId}.${dinhDang ?? "docx"}`;
      a.click();
    }
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (e) {
    cuaSo?.close();
    throw e;
  }
}

/** Tải một tệp API sinh ra (báo cáo CSV) — cần token nên không dùng thẳng thẻ <a href>. */
export async function taiTep(duongDan: string, tenTep: string): Promise<void> {
  const tep = await goi<Blob>(duongDan, { blob: true });
  const url = URL.createObjectURL(tep);
  const a = document.createElement("a");
  a.href = url;
  a.download = tenTep;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
