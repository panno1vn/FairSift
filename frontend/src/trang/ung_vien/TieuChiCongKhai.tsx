/** Tiêu chí của tin, công khai cho mọi người (view v_tieu_chi_cong_khai) — để tự đối chiếu trước khi nộp. */
import type { TieuChiCongKhai as TieuChi } from "../../api/kieu";

function moTa(t: TieuChi): string {
  switch (t.loai_tieu_chi) {
    case "ky_nang": return t.ky_nang ?? "";
    case "kinh_nghiem": return `Từ ${t.muc_yeu_cau ?? 0} năm kinh nghiệm`;
    case "hoc_van": return `Tốt nghiệp ${t.bac_hoc ?? ""}`.trim();
    case "ngoai_ngu": return `${t.ngon_ngu ?? "Ngoại ngữ"}${t.mo_ta ? ` (${t.mo_ta})` : ""}`;
  }
}

export default function TieuChiCongKhai({ tieuChi }: { tieuChi: TieuChi[] }) {
  const bb = tieuChi.filter((t) => t.bat_buoc), ut = tieuChi.filter((t) => !t.bat_buoc);
  return (
    <div>
      <h3>Tiêu chí của vị trí</h3>
      <p className="chu-nhat nho">Nhà tuyển dụng công bố cho mọi ứng viên.</p>
      {bb.length > 0 && <><b>Bắt buộc</b><ul>{bb.map((t, i) => <li key={i}>{moTa(t)}</li>)}</ul></>}
      {ut.length > 0 && <><b>Ưu tiên</b><ul>{ut.map((t, i) => <li key={i}>{moTa(t)}</li>)}</ul></>}
      <p className="chu-nhat nho">
        Thiếu tiêu chí bắt buộc vẫn nộp được; hồ sơ <b>không</b> bị hệ thống tự loại — chuyên viên tuyển dụng xem và quyết định.
      </p>
    </div>
  );
}
