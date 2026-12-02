/** Ghi nhớ kênh ứng viên đến từ (``?nguon=topcv`` trên link đăng ở TopCV, LinkedIn…) cho tới lúc nộp đơn.
 * Người bấm link thường phải đăng ký / đăng nhập trước khi nộp, qua vài trang — nên giữ trong sessionStorage
 * của thẻ đó. Lưu trữ có thể bị chặn (chế độ riêng tư): khi đó đơn ghi "trang_cong_ty", không lỗi. */
import type { NguonUngTuyen } from "./api/kieu";
import { laNguon } from "./nhan";

const KHOA = "sang_loc_nguon";

export function ghiNguonTuUrl(search: string): void {
  const n = new URLSearchParams(search).get("nguon");
  if (!laNguon(n)) return;
  try {
    sessionStorage.setItem(KHOA, n);
  } catch {
    /* lưu trữ bị chặn */
  }
}

export function docNguon(): NguonUngTuyen | undefined {
  try {
    const n = sessionStorage.getItem(KHOA);
    return laNguon(n) ? n : undefined;
  } catch {
    return undefined;
  }
}
