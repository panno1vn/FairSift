/** Trang "Lịch phỏng vấn" (giai đoạn 3): các buổi phỏng vấn trong phạm vi, từ 14 ngày trước tới 60 ngày sau, nhóm
 * theo ngày; việc cần làm của tôi là các buổi đã diễn ra mà tôi chưa viết phiếu. Đặt / đổi lịch làm ở trang hồ sơ. */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { goi } from "../../api/client";
import type { LichTrongDanhSach } from "../../api/kieu";
import { DangTai, HopThoai, Nhan, ThongBaoLoi } from "../../components/chung";
import { gioPhongVan, HINH_THUC_PV, MAU_LICH, ngayPhongVan, TRANG_THAI_LICH, VAI_TRO_PV } from "../../nhan";
import { usePhien } from "../../phien";
import { FormPhieu } from "./PhongVan";

export default function LichPhongVan() {
  const { toi } = usePhien();
  const qc = useQueryClient();
  const [cuaToi, setCuaToi] = useState(toi?.vai_tro === "dis_truong_bo_phan");
  const ds = useQuery({
    queryKey: ["lich-phong-van", { cuaToi }],
    queryFn: () => goi<LichTrongDanhSach[]>(`/lich-phong-van?cua_toi=${cuaToi}`),
  });
  const [phieu, setPhieu] = useState<LichTrongDanhSach | null>(null);
  const canViet = ds.data?.filter((l) => l.can_viet_phieu) ?? [];
  const theoNgay = new Map<string, LichTrongDanhSach[]>();
  for (const l of ds.data ?? []) {
    const k = ngayPhongVan(l.thoi_gian_bat_dau);
    theoNgay.set(k, [...(theoNgay.get(k) ?? []), l]);
  }
  return (
    <>
      <div className="dau-muc">
        <h1>Lịch phỏng vấn</h1>
        <label className="dong-chon">
          <input type="checkbox" checked={cuaToi} onChange={(e) => setCuaToi(e.target.checked)} />
          <span>Chỉ buổi tôi là người phỏng vấn</span>
        </label>
      </div>
      <ThongBaoLoi loi={ds.error} />
      {canViet.length > 0 && (
        <div className="hop-bao vang">
          <b>Cần viết phiếu đánh giá ({canViet.length}):</b>{" "}
          {canViet.map((l) => (
            <button key={l.lich_id} className="nut-chu" onClick={() => setPhieu(l)}>
              {l.ung_vien} — {l.vi_tri} (vòng {l.vong_phong_van})
            </button>
          ))}
          <div className="chu-nhat nho">Trưởng bộ phận ra quyết định dựa trên các phiếu này.</div>
        </div>
      )}
      {ds.isPending ? <DangTai /> : theoNgay.size === 0 ? (
        <p className="chu-nhat">Không có buổi phỏng vấn nào từ 14 ngày trước tới 60 ngày tới.</p>
      ) : [...theoNgay].map(([ngay, cac]) => (
        <section key={ngay}>
          <h3 className="ngay-lich">{ngay}</h3>
          <table className="bang">
            <thead><tr><th>Giờ</th><th>Ứng viên — vị trí</th><th>Vòng</th><th>Hình thức</th><th>Người phỏng vấn</th><th>Trạng thái</th><th></th></tr></thead>
            <tbody>
              {cac.map((l) => (
                <tr key={l.lich_id} className={l.trang_thai === "da_huy" ? "mo" : undefined}>
                  <td className="so">{gioPhongVan(l.thoi_gian_bat_dau).slice(0, 5)}<div className="chu-nhat nho">{l.thoi_luong_phut} phút</div></td>
                  <td><Link to={`/don/${l.don_id}`}>{l.ung_vien ?? "(ứng viên)"}</Link><div className="chu-nhat nho">{l.vi_tri}</div></td>
                  <td className="so">{l.vong_phong_van}</td>
                  <td>{HINH_THUC_PV[l.hinh_thuc]}
                    {l.dia_diem_hoac_link && <div className="chu-nhat nho cat-dong">{/^https?:\/\//.test(l.dia_diem_hoac_link)
                      ? <a href={l.dia_diem_hoac_link} target="_blank" rel="noreferrer">link họp</a> : l.dia_diem_hoac_link}</div>}
                  </td>
                  <td className="nho">{l.nguoi_phong_van.join(", ")}
                    {l.vai_tro_cua_toi && <div className="chu-nhat">Tôi: {VAI_TRO_PV[l.vai_tro_cua_toi].toLowerCase()}{l.toi_da_danh_gia && " • đã viết phiếu ✓"}</div>}
                  </td>
                  <td><Nhan mau={MAU_LICH[l.trang_thai]}>{TRANG_THAI_LICH[l.trang_thai]}</Nhan></td>
                  <td>{l.can_viet_phieu
                    ? <button className="nut nut-chinh" onClick={() => setPhieu(l)}>Viết phiếu</button>
                    : <Link to={`/don/${l.don_id}`} className="nut-chu">Mở hồ sơ</Link>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ))}
      <HopThoai mo={!!phieu} tieuDe={phieu ? `Phiếu đánh giá — ${phieu.ung_vien}, vòng ${phieu.vong_phong_van}` : ""}
                onDong={() => setPhieu(null)}>
        {phieu && <FormPhieu lichId={phieu.lich_id} onXong={() => {
          setPhieu(null);
          qc.invalidateQueries({ queryKey: ["lich-phong-van"] });
          qc.invalidateQueries({ queryKey: ["don", phieu.don_id] });
        }} />}
      </HopThoai>
    </>
  );
}
