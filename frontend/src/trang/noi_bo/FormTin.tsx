/** Nội dung một tin tuyển dụng — dùng chung cho tạo mới và sửa (chỉ sửa được khi tin là nháp / bị từ chối). */
import { useState, type FormEvent } from "react";

import type { ViTri } from "../../api/kieu";
import { usePhongBan } from "../../api/truy_van";
import { ThongBaoLoi } from "../../components/chung";

export interface NoiDungTin {
  tieu_de: string;
  phong_ban_id?: string;
  mo_ta_cong_viec: string;
  yeu_cau: string | null;
  quyen_loi: string | null;
  so_luong_can_tuyen: number;
  muc_luong_tu: number | null;
  muc_luong_den: number | null;
  dia_diem: string | null;
  han_nop_ho_so: string | null;
}

const TRIEU = 1_000_000;
const soHoacNull = (s: string) => (s.trim() === "" ? null : Math.round(Number(s.replace(",", ".")) * TRIEU));
const chuoiHoacNull = (s: string) => (s.trim() === "" ? null : s.trim());

export default function FormTin({ ban, coPhongBan, onLuu, onHuy, nutLuu }: {
  ban?: ViTri;
  coPhongBan: boolean;
  onLuu: (d: NoiDungTin) => Promise<unknown>;
  onHuy?: () => void;
  nutLuu: string;
}) {
  const pb = usePhongBan(coPhongBan);
  const [f, setF] = useState({
    tieu_de: ban?.tieu_de ?? "",
    phong_ban_id: ban?.phong_ban_id ?? "",
    mo_ta_cong_viec: ban?.mo_ta_cong_viec ?? "",
    yeu_cau: ban?.yeu_cau ?? "",
    quyen_loi: ban?.quyen_loi ?? "",
    so_luong_can_tuyen: String(ban?.so_luong_can_tuyen ?? 1),
    luong_tu: ban?.muc_luong_tu ? String(ban.muc_luong_tu / TRIEU) : "",
    luong_den: ban?.muc_luong_den ? String(ban.muc_luong_den / TRIEU) : "",
    dia_diem: ban?.dia_diem ?? "",
    han_nop_ho_so: ban?.han_nop_ho_so ?? "",
  });
  const [loi, setLoi] = useState<unknown>(null);
  const [dangGui, setDangGui] = useState(false);
  const dat = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function gui(e: FormEvent) {
    e.preventDefault();
    setLoi(null);
    const tu = soHoacNull(f.luong_tu), den = soHoacNull(f.luong_den);
    if (tu != null && den != null && tu > den) return setLoi(new Error("Mức lương “từ” lớn hơn mức “đến”"));
    setDangGui(true);
    try {
      await onLuu({
        tieu_de: f.tieu_de.trim(),
        ...(coPhongBan ? { phong_ban_id: f.phong_ban_id } : {}),
        mo_ta_cong_viec: f.mo_ta_cong_viec.trim(),
        yeu_cau: chuoiHoacNull(f.yeu_cau),
        quyen_loi: chuoiHoacNull(f.quyen_loi),
        so_luong_can_tuyen: Number(f.so_luong_can_tuyen) || 1,
        muc_luong_tu: tu,
        muc_luong_den: den,
        dia_diem: chuoiHoacNull(f.dia_diem),
        han_nop_ho_so: f.han_nop_ho_so || null,
      });
    } catch (x) {
      setLoi(x);
    } finally {
      setDangGui(false);
    }
  }

  return (
    <form className="the form-luoi" onSubmit={gui}>
      <label className="rong">Tiêu đề tin
        <input required maxLength={200} value={f.tieu_de} onChange={dat("tieu_de")} placeholder="Ví dụ: Lập trình viên Java" />
      </label>
      {coPhongBan && (
        <label>Phòng ban
          <select required value={f.phong_ban_id} onChange={dat("phong_ban_id")}>
            <option value="">— Chọn phòng ban —</option>
            {pb.data?.map((p) => <option key={p.phong_ban_id} value={p.phong_ban_id}>{p.ten_phong_ban}</option>)}
          </select>
        </label>
      )}
      <label>Số lượng cần tuyển
        <input type="number" min={1} max={1000} value={f.so_luong_can_tuyen} onChange={dat("so_luong_can_tuyen")} />
      </label>
      <label>Lương từ (triệu đồng)
        <input inputMode="decimal" value={f.luong_tu} onChange={dat("luong_tu")} placeholder="bỏ trống = thoả thuận" />
      </label>
      <label>Lương đến (triệu đồng)
        <input inputMode="decimal" value={f.luong_den} onChange={dat("luong_den")} />
      </label>
      <label>Địa điểm
        <input maxLength={300} value={f.dia_diem} onChange={dat("dia_diem")} />
      </label>
      <label>Hạn nộp hồ sơ
        <input type="date" value={f.han_nop_ho_so} onChange={dat("han_nop_ho_so")} />
      </label>
      <label className="rong">Mô tả công việc
        <textarea required rows={6} value={f.mo_ta_cong_viec} onChange={dat("mo_ta_cong_viec")} />
      </label>
      <label className="rong">Yêu cầu (hiện cho ứng viên; tiêu chí chấm khai riêng ở tab Tiêu chí)
        <textarea rows={4} value={f.yeu_cau} onChange={dat("yeu_cau")} />
      </label>
      <label className="rong">Quyền lợi
        <textarea rows={3} value={f.quyen_loi} onChange={dat("quyen_loi")} />
      </label>
      <div className="rong"><ThongBaoLoi loi={loi} /></div>
      <div className="rong hang-nut">
        <button type="submit" className="nut nut-chinh" disabled={dangGui}>{dangGui ? "Đang lưu…" : nutLuu}</button>
        {onHuy && <button type="button" className="nut" onClick={onHuy}>Huỷ</button>}
      </div>
    </form>
  );
}
