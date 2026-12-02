/** Thành phần nhỏ dùng chung: thông báo lỗi, nhãn trạng thái, hộp thoại, thanh cảnh báo. */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { goi, LoiApi } from "../api/client";

export function ThongBaoLoi({ loi }: { loi: unknown }) {
  if (!loi) return null;
  const thongDiep = loi instanceof Error ? loi.message : String(loi);
  const ma = loi instanceof LoiApi ? loi.maYeuCau : undefined;
  return (
    <div className="hop-bao loi" role="alert">
      {thongDiep}
      {ma && <span className="chu-nhat"> (mã yêu cầu {ma})</span>}
    </div>
  );
}

export function DangTai({ chu = "Đang tải…" }: { chu?: string }) {
  return <div className="dang-tai">{chu}</div>;
}

export type MauNhan = "xanh-duong" | "xanh-la" | "vang" | "do" | "tim" | "cam" | "xam";

export function Nhan({ mau, children }: { mau: MauNhan; children: ReactNode }) {
  return <span className={`nhan nhan-${mau}`}>{children}</span>;
}

/** Hộp thoại dạng <dialog> gốc của trình duyệt: Esc để đóng, khoá nền, đọc được bằng trình đọc màn hình. */
export function HopThoai({ mo, tieuDe, onDong, children }: {
  mo: boolean; tieuDe: string; onDong: () => void; children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (mo && !d.open) d.showModal?.();
    if (!mo && d.open) d.close();
  }, [mo]);
  return (
    <dialog ref={ref} className="hop-thoai" onClose={onDong} aria-label={tieuDe}>
      <div className="hop-thoai-dau">
        <h3>{tieuDe}</h3>
        <button type="button" className="nut-x" onClick={onDong} aria-label="Đóng">×</button>
      </div>
      {mo && children}
    </dialog>
  );
}

/** Câu nhắc nguyên tắc của đề tài, đặt cuối mọi màn hình có điểm (Hình 8, 15). */
export function CanhBaoAI() {
  return (
    <div className="canh-bao-ai">
      ⚠ Điểm số và thứ hạng do hệ thống AI đề xuất, chỉ mang tính tham khảo. Hệ thống không tự loại hồ sơ;
      quyết định chọn hoặc loại ứng viên thuộc về chuyên viên tuyển dụng. Tên, tuổi, giới tính và ảnh được che
      trong bước chấm điểm để hạn chế thiên lệch.
    </div>
  );
}

export function DuongDan({ cac }: { cac: { chu: string; toi?: string }[] }) {
  return (
    <nav className="duong-dan" aria-label="Đường dẫn">
      {cac.map((c, i) => (
        <span key={i}>
          {i > 0 && " › "}
          {c.toi ? <Link to={c.toi}>{c.chu}</Link> : c.chu}
        </span>
      ))}
    </nav>
  );
}

export function PhanTrang({ tong, gioiHan, boQua, onDoi }: {
  tong: number; gioiHan: number; boQua: number; onDoi: (boQua: number) => void;
}) {
  const soTrang = Math.max(1, Math.ceil(tong / gioiHan));
  const trang = Math.floor(boQua / gioiHan) + 1;
  if (soTrang <= 1) return null;
  return (
    <div className="phan-trang">
      <button type="button" className="nut-chu" disabled={trang <= 1} onClick={() => onDoi(boQua - gioiHan)}>‹ Trước</button>
      <span>Trang {trang} / {soTrang}</span>
      <button type="button" className="nut-chu" disabled={trang >= soTrang} onClick={() => onDoi(boQua + gioiHan)}>Sau ›</button>
    </div>
  );
}

/** Kỹ năng gõ vào không có trong danh mục: chuyên viên / trưởng bộ phận đề xuất thêm (giai đoạn 4). Trùng tên hoặc từ đồng
 * nghĩa với kỹ năng có sẵn thì dùng luôn kỹ năng đó (onDaCo); kỹ năng mới chờ quản trị viên duyệt mới dùng được. */
export function NutDeXuatKyNang({ ten, onDaCo }: { ten: string; onDaCo?: (k: { ky_nang_id: string; ten_chuan: string }) => void }) {
  const [kq, setKq] = useState<string | null>(null);
  const [loi, setLoi] = useState<unknown>(null);
  const [dangGui, setDangGui] = useState(false);
  if (kq) return <span className="chu-nhat nho">{kq}</span>;
  return (
    <span>
      <button type="button" className="nut-chu" disabled={dangGui} onClick={async () => {
        setDangGui(true);
        try {
          const r = await goi<{ ky_nang_id: string; ten_chuan: string; trang_thai: string }>("/danh-muc/ky-nang/de-xuat", { body: { ten } });
          if (r.trang_thai === "da_co" && onDaCo) { onDaCo(r); return; }
          setKq({ da_co: `Đã có trong danh mục: ${r.ten_chuan}.`, da_de_xuat: `Đã gửi đề xuất “${r.ten_chuan}” — dùng được khi quản trị viên duyệt.`,
                  cho_duyet: `“${r.ten_chuan}” đang chờ quản trị viên duyệt.`, da_tu_choi: `“${r.ten_chuan}” đã bị từ chối trước đây.` }[r.trang_thai] ?? "");
        } catch (e) { setLoi(e); } finally { setDangGui(false); }
      }}>+ Đề xuất thêm “{ten}” vào danh mục</button>
      <ThongBaoLoi loi={loi} />
    </span>
  );
}
