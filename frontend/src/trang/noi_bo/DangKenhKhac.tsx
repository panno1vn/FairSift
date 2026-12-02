/** "Đăng lên kênh khác": chuyên viên đăng tin lên TopCV, LinkedIn… bằng tay, dán link riêng của từng kênh về trang
 * tuyển dụng công khai của công ty. Đơn nộp qua link ghi lại kênh (``?nguon=``) — biết hồ sơ đến từ đâu mà không
 * phụ thuộc API của bên thứ ba (LinkedIn chỉ mở API đăng tin cho đối tác có hợp đồng; TopCV, VietnamWorks không có). */
import QRCode from "qrcode";
import { useEffect, useState } from "react";

import type { NguonUngTuyen, ViTri } from "../../api/kieu";
import { linkKenh, luong, ngay, TEN_NGUON } from "../../nhan";

const KENH: NguonUngTuyen[] = ["topcv", "vietnamworks", "linkedin", "facebook", "email", "trang_cong_ty"];

/** Nội dung tin dạng văn bản thuần — dán thẳng vào ô mô tả của TopCV / LinkedIn / bài đăng Facebook. */
export function vanBanTin(t: ViTri, link: string): string {
  const dong = [
    t.tieu_de,
    `Địa điểm: ${t.dia_diem ?? "thoả thuận"} · Mức lương: ${luong(t.muc_luong_tu, t.muc_luong_den)} · Số lượng: ${t.so_luong_can_tuyen}`,
    t.han_nop_ho_so ? `Hạn nộp hồ sơ: ${ngay(t.han_nop_ho_so)}` : "",
    "", "MÔ TẢ CÔNG VIỆC", t.mo_ta_cong_viec ?? "",
  ];
  if (t.yeu_cau) dong.push("", "YÊU CẦU", t.yeu_cau);
  if (t.quyen_loi) dong.push("", "QUYỀN LỢI", t.quyen_loi);
  dong.push("", `Ứng tuyển tại: ${link}`);
  return dong.filter((d, i) => d !== "" || dong[i - 1] !== "").join("\n").trim();
}

function NutSaoChep({ chu, noiDung }: { chu: string; noiDung: string }) {
  const [xong, setXong] = useState(false);
  return (
    <button type="button" className="nut" onClick={async () => {
      try {
        await navigator.clipboard.writeText(noiDung);
        setXong(true);
        setTimeout(() => setXong(false), 1500);
      } catch {
        window.prompt("Sao chép thủ công:", noiDung);
      }
    }}>{xong ? "✓ Đã sao chép" : chu}</button>
  );
}

export default function DangKenhKhac({ t }: { t: ViTri }) {
  const goc = window.location.origin;
  const [qr, setQr] = useState<string | null>(null);
  const linkQr = linkKenh(goc, t.ma_vi_tri, "khac");
  useEffect(() => {
    QRCode.toDataURL(linkQr, { margin: 1, width: 180 }).then(setQr).catch(() => setQr(null));
  }, [linkQr]);
  const dangNhan = t.trang_thai === "dang_dang";
  return (
    <div className="the">
      <h3>Đăng lên kênh khác</h3>
      <p className="chu-nhat nho">
        Đăng tin lên TopCV, LinkedIn… như bình thường, dán <b>link riêng của kênh đó</b> vào phần “Cách ứng tuyển”.
        Hồ sơ nộp qua link ghi lại nguồn, xem ở bảng xếp hạng và báo cáo theo kênh.
        {!dangNhan && <b className="chu-do"> Tin chưa ở trạng thái “Đang đăng” — link sẽ báo không tìm thấy cho tới khi tin được duyệt.</b>}
      </p>
      <table className="bang bang-kenh">
        <tbody>
          {KENH.map((k) => {
            const link = linkKenh(goc, t.ma_vi_tri, k);
            return (
              <tr key={k}>
                <td><b>{TEN_NGUON[k]}</b></td>
                <td className="chu-nhat nho o-link">{link}</td>
                <td><NutSaoChep chu="Sao chép link" noiDung={link} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <div className="hang-nut">
        <NutSaoChep chu="Sao chép nội dung tin (văn bản)" noiDung={vanBanTin(t, linkKenh(goc, t.ma_vi_tri, "trang_cong_ty"))} />
        {qr && <a className="nut" href={qr} download={`QR-${t.ma_vi_tri}.png`}>Tải mã QR (poster)</a>}
      </div>
      {qr && <img className="ma-qr" src={qr} alt={`Mã QR dẫn tới tin ${t.ma_vi_tri}`} />}
    </div>
  );
}
