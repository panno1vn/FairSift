import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { goi } from "../../api/client";
import type { TrangThaiViTri, ViTri } from "../../api/kieu";
import { usePhongBan } from "../../api/truy_van";
import { DangTai, Nhan, ThongBaoLoi, type MauNhan } from "../../components/chung";
import { ngay, TRANG_THAI_VI_TRI } from "../../nhan";
import { usePhien } from "../../phien";

export const MAU_TIN: Record<TrangThaiViTri, MauNhan> = {
  nhap: "xam", cho_duyet: "vang", bi_tu_choi: "do", dang_dang: "xanh-la", tam_dung: "cam", da_dong: "xam",
};

export default function DanhSachTin() {
  const { toi } = usePhien();
  const [trangThai, setTrangThai] = useState("");
  const [q, setQ] = useState("");
  const ts = new URLSearchParams({ gioi_han: "200" });
  if (trangThai) ts.set("trang_thai", trangThai);
  if (q.trim()) ts.set("q", q.trim());
  const ds = useQuery({ queryKey: ["vi-tri", "ds", trangThai, q.trim()], queryFn: () => goi<ViTri[]>(`/vi-tri?${ts}`) });
  const pb = usePhongBan();
  const tenPb = (id: string) => pb.data?.find((p) => p.phong_ban_id === id)?.ten_phong_ban ?? "";
  const choDuyet = toi?.vai_tro === "dis_truong_bo_phan" ? ds.data?.filter((t) => t.trang_thai === "cho_duyet").length : 0;

  return (
    <>
      <div className="dau-muc">
        <div>
          <h1>Tin tuyển dụng</h1>
          <p className="chu-nhat">
            Chỉ hiện tin trong phạm vi phòng ban của bạn.
            {choDuyet ? <> <b>{choDuyet} tin đang chờ bạn duyệt.</b></> : null}
          </p>
        </div>
        {toi?.vai_tro === "dis_tuyen_dung" && <Link className="nut nut-chinh" to="/tin/moi">+ Tạo tin mới</Link>}
      </div>
      <div className="thanh-loc">
        <select value={trangThai} onChange={(e) => setTrangThai(e.target.value)} aria-label="Trạng thái">
          <option value="">Trạng thái: Tất cả</option>
          {Object.entries(TRANG_THAI_VI_TRI).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <input type="search" placeholder="🔍 Tìm theo tiêu đề…" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <ThongBaoLoi loi={ds.error} />
      {ds.isPending ? <DangTai /> : (
        <table className="bang">
          <thead>
            <tr><th>Mã</th><th>Tiêu đề</th><th>Phòng ban</th><th>Số lượng</th><th>Hạn nộp</th><th>Trạng thái</th><th /></tr>
          </thead>
          <tbody>
            {ds.data?.map((t) => (
              <tr key={t.vi_tri_id}>
                <td className="chu-nhat">{t.ma_vi_tri}</td>
                <td><Link to={`/tin/${t.vi_tri_id}`}><b>{t.tieu_de}</b></Link></td>
                <td>{tenPb(t.phong_ban_id)}</td>
                <td>{t.so_luong_can_tuyen}</td>
                <td>{ngay(t.han_nop_ho_so)}</td>
                <td><Nhan mau={MAU_TIN[t.trang_thai]}>{TRANG_THAI_VI_TRI[t.trang_thai]}</Nhan></td>
                <td className="thao-tac">
                  <Link to={`/tin/${t.vi_tri_id}/tieu-chi`}>Tiêu chí</Link>
                  <Link to={`/tin/${t.vi_tri_id}/ung-vien`}>Ứng viên</Link>
                </td>
              </tr>
            ))}
            {ds.data?.length === 0 && <tr><td colSpan={7} className="o-trong">Không có tin nào.</td></tr>}
          </tbody>
        </table>
      )}
    </>
  );
}
