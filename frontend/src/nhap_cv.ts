/** Chuẩn bị tệp cho lô nhập CV hàng loạt: giải nén ZIP ngay trên trình duyệt, lọc định dạng / kích thước, bỏ tệp
 * trùng tên. Mỗi tệp tải lên một request riêng (≤ 5 MB) — vừa giới hạn 6 MB của Caddy, không phải nới proxy cho
 * một request vài chục MB. Server vẫn kiểm lại tất cả (chữ ký tệp, kích thước, trùng nội dung). */
import { unzipSync } from "fflate";

/** Khớp CHECK của tuyen_dung.lo_nhap_cv và cấu hình kich_thuoc_tep_toi_da của API. */
export const SO_TEP_TOI_DA = 50;
export const KICH_THUOC_TOI_DA = 5 * 1024 * 1024;
const DUOI_HOP_LE = ["pdf", "docx", "jpg", "jpeg", "png"];

export interface TepNhap {
  ten: string;
  duLieu: Blob;
}

export interface TepBiLoai {
  ten: string;
  lyDo: string;
}

function duoi(ten: string): string {
  return ten.toLowerCase().split(".").pop() ?? "";
}

/** Lý do loại một tệp, hoặc null nếu nhận. */
export function lyDoLoai(ten: string, kichThuoc: number): string | null {
  if (!DUOI_HOP_LE.includes(duoi(ten))) {
    return duoi(ten) === "doc" ? "Tệp .doc cũ — lưu lại thành .docx hoặc PDF" : "Chỉ nhận PDF, DOCX, JPG, PNG";
  }
  if (kichThuoc === 0) return "Tệp rỗng";
  if (kichThuoc > KICH_THUOC_TOI_DA) return "Vượt quá 5 MB";
  return null;
}

/** Tệp hệ thống / thư mục trong ZIP (macOS, Windows) — bỏ qua im lặng, không tính là lỗi. */
function laTepAn(duongDan: string): boolean {
  const ten = duongDan.split("/").pop() ?? "";
  return duongDan.endsWith("/") || duongDan.startsWith("__MACOSX/") || ten.startsWith(".") || ten === "Thumbs.db";
}

/** Giải nén các ZIP, lọc tệp hợp lệ, bỏ tệp trùng tên. Không tải lên quá ``SO_TEP_TOI_DA`` tệp một lô. */
export async function chuanBiTep(tep: File[]): Promise<{ nhan: TepNhap[]; loai: TepBiLoai[] }> {
  const nhan: TepNhap[] = [];
  const loai: TepBiLoai[] = [];
  const daCo = new Set<string>();
  const them = (ten: string, duLieu: Blob) => {
    const ly = lyDoLoai(ten, duLieu.size);
    if (ly) loai.push({ ten, lyDo: ly });
    else if (daCo.has(ten.toLowerCase())) loai.push({ ten, lyDo: "Trùng tên với một tệp đã chọn" });
    else if (nhan.length >= SO_TEP_TOI_DA) loai.push({ ten, lyDo: `Một lô tối đa ${SO_TEP_TOI_DA} tệp` });
    else {
      daCo.add(ten.toLowerCase());
      nhan.push({ ten, duLieu });
    }
  };
  for (const t of tep) {
    if (duoi(t.name) !== "zip") {
      them(t.name, t);
      continue;
    }
    let bung: Record<string, Uint8Array>;
    try {
      bung = unzipSync(new Uint8Array(await t.arrayBuffer()), {
        // Không bung tệp quá lớn (ZIP bom): kích thước khai báo > 5 MB thì báo loại, không giải nén.
        filter: (f) => {
          if (laTepAn(f.name)) return false;
          if (f.originalSize > KICH_THUOC_TOI_DA) {
            loai.push({ ten: f.name.split("/").pop() ?? f.name, lyDo: "Vượt quá 5 MB" });
            return false;
          }
          return true;
        },
      });
    } catch {
      loai.push({ ten: t.name, lyDo: "Không giải nén được ZIP" });
      continue;
    }
    for (const [duongDan, duLieu] of Object.entries(bung)) {
      const ten = duongDan.split("/").pop() ?? duongDan;
      them(ten, new Blob([duLieu as BlobPart]));
    }
  }
  return { nhan, loai };
}
