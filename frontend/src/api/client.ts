/**
 * Gọi API của backend (`/api/...`, cùng nguồn gốc với giao diện).
 *
 * - Access token (JWT 15 phút) chỉ giữ TRONG BỘ NHỚ, không ghi localStorage: mã độc chèn vào trang (XSS)
 *   không đọc lại được sau khi tải lại trang.
 * - Refresh token nằm trong cookie httpOnly, Path=/api/xac-thuc (backend đặt). Tải lại trang hay access token
 *   hết hạn thì gọi /api/xac-thuc/lam-moi; nhiều request cùng hết hạn chỉ làm mới MỘT lần.
 * - Lỗi trả về theo một định dạng của backend: { loi: { ma, thong_diep, chi_tiet }, ma_yeu_cau }.
 */
export const TIEN_TO = "/api";

export class LoiApi extends Error {
  constructor(
    public maHttp: number,
    public ma: string,
    thongDiep: string,
    public chiTiet?: unknown,
    public maYeuCau?: string,
  ) {
    super(thongDiep);
  }
}

export interface Token {
  access_token: string;
  vai_tro: string;
  cac_vai_tro: string[];
  het_han_sau_giay: number;
}

let accessToken: string | null = null;
let dangLamMoi: Promise<Token | null> | null = null;
let khiHetPhien: (() => void) | null = null;

export function datToken(t: Token | null): void {
  accessToken = t?.access_token ?? null;
}

/** Gọi khi làm mới thất bại (phiên hết hạn / bị thu hồi) — giao diện chuyển về trang đăng nhập. */
export function khiPhienHetHan(f: () => void): void {
  khiHetPhien = f;
}

async function docLoi(r: Response): Promise<LoiApi> {
  try {
    const d = await r.json();
    return new LoiApi(r.status, d?.loi?.ma ?? "loi_http", d?.loi?.thong_diep ?? r.statusText, d?.loi?.chi_tiet, d?.ma_yeu_cau);
  } catch {
    return new LoiApi(r.status, "loi_http", `Lỗi ${r.status}`);
  }
}

/** Làm mới access token bằng cookie. Trả null nếu không có phiên hợp lệ. */
export function lamMoi(vaiTro?: string): Promise<Token | null> {
  if (!dangLamMoi) {
    const duongDan = `${TIEN_TO}/xac-thuc/lam-moi${vaiTro ? `?vai_tro=${encodeURIComponent(vaiTro)}` : ""}`;
    dangLamMoi = fetch(duongDan, { method: "POST", credentials: "same-origin" })
      .then(async (r) => {
        if (!r.ok) return null;
        const t = (await r.json()) as Token;
        datToken(t);
        return t;
      })
      .catch(() => null)
      .finally(() => {
        dangLamMoi = null;
      });
  }
  return dangLamMoi;
}

export interface TuyChon {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  /** Gửi tệp (multipart). */
  tep?: { ten: string; duLieu: Blob };
  /** Trường form đi kèm tệp (multipart), ví dụ thứ tự tệp trong lô nhập CV. */
  truong?: Record<string, string>;
  /** Không đính token, không thử làm mới (đăng nhập, đăng ký). */
  khongXacThuc?: boolean;
  /** Trả về Blob thay vì JSON (tải tệp CV). */
  blob?: boolean;
}

export async function goi<T>(duongDan: string, tuyChon: TuyChon = {}, daThuLamMoi = false): Promise<T> {
  const headers: Record<string, string> = {};
  let body: BodyInit | undefined;
  if (tuyChon.tep) {
    const f = new FormData();
    for (const [k, v] of Object.entries(tuyChon.truong ?? {})) f.append(k, v);
    f.append("tep", tuyChon.tep.duLieu, tuyChon.tep.ten);
    body = f;
  } else if (tuyChon.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(tuyChon.body);
  }
  if (!tuyChon.khongXacThuc && accessToken) headers.Authorization = `Bearer ${accessToken}`;
  const r = await fetch(`${TIEN_TO}${duongDan}`, {
    method: tuyChon.method ?? (body ? "POST" : "GET"),
    headers,
    body,
    credentials: "same-origin",
  });
  if (r.status === 401 && !tuyChon.khongXacThuc && !daThuLamMoi) {
    const t = await lamMoi();
    if (t) return goi<T>(duongDan, tuyChon, true);
    datToken(null);
    khiHetPhien?.();
  }
  if (!r.ok) throw await docLoi(r);
  if (tuyChon.blob) return (await r.blob()) as T;
  if (r.status === 204) return undefined as T;
  return (await r.json()) as T;
}
