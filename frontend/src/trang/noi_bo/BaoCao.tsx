/** Trang "Báo cáo" (giai đoạn 3): phễu theo tin, hiệu quả theo kênh, AI so với người; xuất CSV và Excel .xlsx (0017).
 * Số liệu theo phạm vi của người xem (RLS). Không có tên ứng viên — chỉ số đếm. */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import type { DongNguon, DongPheu } from "../../api/kieu";
import { goi } from "../../api/client";
import { taiTep, usePhongBan } from "../../api/truy_van";
import { DangTai, ThongBaoLoi } from "../../components/chung";
import { ngay, so, TEN_NGUON, TRANG_THAI_VI_TRI, tyLe } from "../../nhan";

const BUOC: { k: keyof DongPheu; ten: string }[] = [
  { k: "so_ho_so", ten: "Hồ sơ" },
  { k: "so_da_cham", ten: "AI chấm xong" },
  { k: "so_vao_phong_van", ten: "Vào phỏng vấn" },
  { k: "so_da_phong_van", ten: "Phỏng vấn xong" },
  { k: "so_trung_tuyen", ten: "Trúng tuyển" },
];

function Thanh({ gtri, max }: { gtri: number; max: number }) {
  return <div className="thanh thanh-nho"><div style={{ width: `${max ? (100 * gtri) / max : 0}%` }} /></div>;
}

export default function BaoCao() {
  const [phongBan, setPhongBan] = useState("");
  const pb = usePhongBan();
  const q = phongBan ? `?phong_ban_id=${phongBan}` : "";
  const pheu = useQuery({ queryKey: ["bao-cao", "pheu", phongBan], queryFn: () => goi<DongPheu[]>(`/bao-cao/pheu${q}`) });
  const nguon = useQuery({ queryKey: ["bao-cao", "nguon", phongBan], queryFn: () => goi<DongNguon[]>(`/bao-cao/nguon${q}`) });
  const [loiTai, setLoiTai] = useState<unknown>(null);

  const tong = Object.fromEntries(BUOC.map((b) => [b.k, (pheu.data ?? []).reduce((t, r) => t + Number(r[b.k] ?? 0), 0)])) as Record<string, number>;
  const coNgay = (pheu.data ?? []).filter((r) => r.so_ngay_tuyen_tb != null);
  const ngayTb = coNgay.length ? coNgay.reduce((t, r) => t + Number(r.so_ngay_tuyen_tb), 0) / coNgay.length : null;
  const coMoi = (pheu.data ?? []).filter((r) => r.so_duoc_moi);
  const maxNguon = Math.max(1, ...(nguon.data ?? []).map((n) => n.so_ho_so));

  return (
    <>
      <div className="dau-muc">
        <h1>Báo cáo tuyển dụng</h1>
        <div className="hang-nut">
          <label>Phòng ban{" "}
            <select value={phongBan} onChange={(e) => setPhongBan(e.target.value)}>
              <option value="">Tất cả trong phạm vi của tôi</option>
              {pb.data?.map((p) => <option key={p.phong_ban_id} value={p.phong_ban_id}>{p.ten_phong_ban}</option>)}
            </select>
          </label>
          <button className="nut nut-chinh" onClick={() => taiTep(`/bao-cao/bao-cao.xlsx${q}`, "bao-cao-tuyen-dung.xlsx").catch(setLoiTai)}>
            Tải Excel (.xlsx)</button>
        </div>
      </div>
      <ThongBaoLoi loi={pheu.error ?? nguon.error ?? loiTai} />
      {pheu.isPending ? <DangTai /> : (
        <>
          <div className="o-tong-hop">
            {BUOC.map((b, i) => (
              <div key={b.k} className="the o-chi-so">
                <div className="chu-nhat nho">{b.ten}</div>
                <div className="so-lon">{tong[b.k]}</div>
                {i > 0 && <div className="chu-nhat nho">{tyLe(tong[b.k], tong.so_ho_so)} số hồ sơ</div>}
              </div>
            ))}
            <div className="the o-chi-so">
              <div className="chu-nhat nho">Số ngày tuyển trung bình</div>
              <div className="so-lon">{ngayTb == null ? "—" : so(ngayTb, 1)}</div>
              <div className="chu-nhat nho">từ ngày đăng tới quyết định trúng tuyển</div>
            </div>
          </div>

          <div className="dau-muc">
            <h2>Phễu theo tin</h2>
            <button className="nut" onClick={() => taiTep(`/bao-cao/pheu.csv${q}`, "pheu-tuyen-dung.csv").catch(setLoiTai)}>Xuất CSV (Excel)</button>
          </div>
          <table className="bang bang-bao-cao">
            <thead>
              <tr><th>Tin</th><th>Trạng thái</th><th>Cần tuyển</th>{BUOC.map((b) => <th key={b.k}>{b.ten}</th>)}<th>Dự phòng</th><th>Ngày tuyển TB</th></tr>
            </thead>
            <tbody>
              {pheu.data?.map((r) => (
                <tr key={r.vi_tri_id}>
                  <td><Link to={`/tin/${r.vi_tri_id}`}>{r.tieu_de}</Link><div className="chu-nhat nho">{r.ma_vi_tri} • {r.ten_phong_ban} • đăng {ngay(r.ngay_dang)}</div></td>
                  <td>{TRANG_THAI_VI_TRI[r.trang_thai]}</td>
                  <td className="so">{r.so_luong_can_tuyen}</td>
                  {BUOC.map((b, i) => (
                    <td key={b.k} className="so">
                      {Number(r[b.k] ?? 0)}{i > 0 && <span className="chu-nhat nho"> ({tyLe(Number(r[b.k] ?? 0), r.so_ho_so)})</span>}
                      <Thanh gtri={Number(r[b.k] ?? 0)} max={r.so_ho_so} />
                    </td>
                  ))}
                  <td className="so">{r.so_du_phong || "—"}</td>
                  <td className="so">{r.so_ngay_tuyen_tb == null ? "—" : so(r.so_ngay_tuyen_tb, 1)}</td>
                </tr>
              ))}
              {pheu.data?.length === 0 && <tr><td colSpan={10} className="o-trong">Chưa có tin nào đã đăng trong phạm vi.</td></tr>}
            </tbody>
          </table>

          <div className="dau-muc">
            <h2>Hiệu quả theo kênh</h2>
            <button className="nut" onClick={() => taiTep(`/bao-cao/nguon.csv${q}`, "hieu-qua-theo-kenh.csv").catch(setLoiTai)}>Xuất CSV (Excel)</button>
          </div>
          <table className="bang bang-bao-cao">
            <thead><tr><th>Kênh</th><th>Hồ sơ</th><th>Trong đó nhập hộ</th><th>Vào phỏng vấn</th><th>Trúng tuyển</th></tr></thead>
            <tbody>
              {nguon.data?.map((n) => (
                <tr key={n.nguon_ung_tuyen}>
                  <td>{TEN_NGUON[n.nguon_ung_tuyen]}</td>
                  <td className="so">{n.so_ho_so}<Thanh gtri={n.so_ho_so} max={maxNguon} /></td>
                  <td className="so">{n.so_nhap_ho}</td>
                  <td className="so">{n.so_vao_phong_van} <span className="chu-nhat nho">({tyLe(n.so_vao_phong_van, n.so_ho_so)})</span></td>
                  <td className="so">{n.so_trung_tuyen} <span className="chu-nhat nho">({tyLe(n.so_trung_tuyen, n.so_ho_so)})</span></td>
                </tr>
              ))}
            </tbody>
          </table>

          <h2>AI so với người</h2>
          <p className="chu-nhat">
            K = số hồ sơ người chọn mời phỏng vấn ở mỗi tin. Cột "trùng lựa chọn" đếm bao nhiêu người được mời nằm trong K
            hạng đầu của công thức / của mô hình — số càng gần K, AI càng gợi ý giống quyết định của người. Thứ hạng là
            của lần chấm mới nhất. Đây là số liệu cho cổng thăng cấp mô hình (mục 6.5), không phải tiêu chí đánh giá ứng viên.
          </p>
          <table className="bang bang-bao-cao">
            <thead>
              <tr><th>Tin</th><th>Đã chấm</th><th>K (được mời)</th><th>Công thức trùng lựa chọn</th><th>Mô hình trùng lựa chọn</th>
                <th>Hạng TB người được mời<br />công thức / mô hình</th><th>Hạng TB người trúng tuyển<br />công thức / mô hình</th></tr>
            </thead>
            <tbody>
              {coMoi.map((r) => (
                <tr key={r.vi_tri_id}>
                  <td>{r.tieu_de}<div className="chu-nhat nho">{r.ma_vi_tri}</div></td>
                  <td className="so">{r.so_da_cham}</td>
                  <td className="so">{r.so_duoc_moi}</td>
                  <td className="so">{r.cong_thuc_trung_lua_chon} / {r.so_duoc_moi}</td>
                  <td className="so">{r.so_mo_hinh_da_cham ? `${r.mo_hinh_trung_lua_chon} / ${r.so_duoc_moi}` : "mô hình chưa chấm"}</td>
                  <td className="so">{so(r.hang_tb_duoc_moi_cong_thuc, 1)} / {so(r.hang_tb_duoc_moi_mo_hinh, 1)}</td>
                  <td className="so">{so(r.hang_tb_trung_tuyen_cong_thuc, 1)} / {so(r.hang_tb_trung_tuyen_mo_hinh, 1)}</td>
                </tr>
              ))}
              {coMoi.length === 0 && <tr><td colSpan={7} className="o-trong">Chưa tin nào có người được mời phỏng vấn.</td></tr>}
            </tbody>
          </table>
        </>
      )}
    </>
  );
}
