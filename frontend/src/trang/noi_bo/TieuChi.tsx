/** Khai báo tiêu chí và trọng số (Hình 14, UC-08). */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";

import { goi } from "../../api/client";
import type { KyNangDanhMuc, LoaiTieuChi, ViTri } from "../../api/kieu";
import { KHOA, useBacHoc, useNgonNgu } from "../../api/truy_van";
import { NutDeXuatKyNang, ThongBaoLoi } from "../../components/chung";
import { chiaTrongSo, NHOM_CUA_LOAI, phanTramTheoNhom, TEN_LOAI_TIEU_CHI, type NhomTrongSo } from "../../nhan";
import { usePhien } from "../../phien";

interface Dong {
  loai: LoaiTieuChi;
  thamChieu: string | null;  // ky_nang_id / ngon_ngu_id / bac_id; kinh nghiệm: null
  ten: string;
  muc_yeu_cau: number | null;
  bat_buoc: boolean;
  mo_ta: string;
}

const NHOM: { k: NhomTrongSo; ten: string }[] = [
  { k: "kn", ten: "Kỹ năng" }, { k: "nam", ten: "Kinh nghiệm" }, { k: "hoc", ten: "Học vấn" }, { k: "nn", ten: "Ngoại ngữ" },
];
const MAC_DINH: Record<NhomTrongSo, number> = { kn: 40, nam: 30, hoc: 20, nn: 10 };

function tuMayChu(vt: ViTri): { dong: Dong[]; pt: Record<NhomTrongSo, number> } {
  const tc = vt.tieu_chi ?? [];
  const dong = tc.map((t): Dong => ({
    loai: t.loai_tieu_chi,
    thamChieu: t.ky_nang_id ?? t.ngon_ngu_id ?? t.bac_id,
    ten: t.ky_nang ?? t.ngon_ngu ?? t.bac_hoc ?? "Số năm kinh nghiệm",
    muc_yeu_cau: t.muc_yeu_cau,
    bat_buoc: t.bat_buoc,
    mo_ta: t.mo_ta ?? "",
  }));
  const pt = phanTramTheoNhom(tc);
  return { dong, pt: tc.length && Object.values(pt).some((x) => x > 0) ? pt : { ...MAC_DINH } };
}

export default function TieuChi({ vt, soHoSo }: { vt: ViTri; soHoSo: number }) {
  const { toi } = usePhien();
  const qc = useQueryClient();
  const goc = useMemo(() => tuMayChu(vt), [vt]);
  const [dong, setDong] = useState(goc.dong);
  const [pt, setPt] = useState(goc.pt);
  const [loi, setLoi] = useState<unknown>(null);
  const [dangLuu, setDangLuu] = useState(false);
  const [daLuu, setDaLuu] = useState(false);
  useEffect(() => {
    setDong(goc.dong);
    setPt(goc.pt);
  }, [goc]);

  const suaDuoc = toi?.vai_tro === "dis_tuyen_dung" && vt.trang_thai !== "da_dong";
  const tong = NHOM.reduce((s, n) => s + pt[n.k], 0);
  const nhomThieu = NHOM.filter((n) => pt[n.k] > 0 && !dong.some((d) => NHOM_CUA_LOAI[d.loai] === n.k));
  const trongSo = chiaTrongSo(dong.map((d) => d.loai), pt);
  const payload = dong.map((d, i) => ({
    loai_tieu_chi: d.loai,
    ky_nang_id: d.loai === "ky_nang" ? d.thamChieu : null,
    ngon_ngu_id: d.loai === "ngoai_ngu" ? d.thamChieu : null,
    bac_id: d.loai === "hoc_van" ? d.thamChieu : null,
    muc_yeu_cau: d.muc_yeu_cau,
    bat_buoc: d.bat_buoc,
    trong_so: trongSo[i].toFixed(4),
    mo_ta: d.mo_ta.trim() || null,
  }));
  const doi = JSON.stringify(dong) !== JSON.stringify(goc.dong) || JSON.stringify(pt) !== JSON.stringify(goc.pt);
  const luuDuoc = suaDuoc && doi && tong === 100 && nhomThieu.length === 0 && dong.length > 0;

  async function luu() {
    setLoi(null);
    setDangLuu(true);
    try {
      const moi = await goi<ViTri>(`/vi-tri/${vt.vi_tri_id}/tieu-chi`, { method: "PUT", body: payload });
      qc.setQueryData(KHOA.viTri(vt.vi_tri_id), { ...moi, chuyen_duoc: vt.chuyen_duoc });
      qc.invalidateQueries({ queryKey: KHOA.thongKe(vt.vi_tri_id) });
      qc.invalidateQueries({ queryKey: KHOA.xepHang(vt.vi_tri_id) });
      setDaLuu(true);
    } catch (e) {
      setLoi(e);
    } finally {
      setDangLuu(false);
    }
  }

  const sua = (i: number, d: Partial<Dong>) => {
    setDaLuu(false);
    setDong(dong.map((x, j) => (j === i ? { ...x, ...d } : x)));
  };
  const them = (d: Dong) => {
    setDaLuu(false);
    setDong([...dong, d]);
  };

  return (
    <div className="hai-cot">
      <div>
        {soHoSo > 0 && suaDuoc && (
          <div className="hop-bao vang">
            ⚠ Vị trí đã có {soHoSo} hồ sơ. Lưu thay đổi sẽ <b>chấm lại toàn bộ</b> hồ sơ theo bộ tiêu chí mới; kết quả
            chấm cũ vẫn được giữ để tra lại.
          </div>
        )}
        <table className="bang bang-tieu-chi">
          <thead>
            <tr><th>Loại</th><th>Nội dung</th><th>Mức yêu cầu</th><th>Bắt buộc</th><th>Ghi chú</th><th>Trọng số</th>{suaDuoc && <th />}</tr>
          </thead>
          <tbody>
            {dong.map((d, i) => (
              <tr key={`${d.loai}-${d.thamChieu}`}>
                <td className={`o-loai loai-${d.loai}`}>{TEN_LOAI_TIEU_CHI[d.loai]}</td>
                <td>{d.ten}</td>
                <td>
                  {d.loai === "kinh_nghiem" ? (
                    suaDuoc ? (
                      <span>≥ <input type="number" min={0} max={50} step={0.5} className="o-so" value={d.muc_yeu_cau ?? 0}
                                     onChange={(e) => sua(i, { muc_yeu_cau: Number(e.target.value) })} /> năm</span>
                    ) : <>≥ {d.muc_yeu_cau} năm</>
                  ) : d.loai === "hoc_van" ? d.ten : "—"}
                </td>
                <td className="giua">
                  <input type="checkbox" checked={d.bat_buoc} disabled={!suaDuoc}
                         onChange={(e) => sua(i, { bat_buoc: e.target.checked })} aria-label="Bắt buộc" />
                </td>
                <td>
                  {suaDuoc
                    ? <input className="o-ghi-chu" maxLength={500} value={d.mo_ta} placeholder={d.bat_buoc ? "" : "ưu tiên"}
                             onChange={(e) => sua(i, { mo_ta: e.target.value })} />
                    : <span className="chu-nhat">{d.mo_ta}</span>}
                </td>
                <td className="so chu-nhat">{(trongSo[i] * 100).toLocaleString("vi-VN", { maximumFractionDigits: 2 })}%</td>
                {suaDuoc && (
                  <td><button type="button" className="nut-x" aria-label={`Xoá ${d.ten}`}
                              onClick={() => setDong(dong.filter((_, j) => j !== i))}>×</button></td>
                )}
              </tr>
            ))}
            {dong.length === 0 && <tr><td colSpan={7} className="o-trong">Chưa có tiêu chí nào.</td></tr>}
          </tbody>
        </table>
        {suaDuoc && <ThemTieuChi dong={dong} onThem={them} />}
      </div>

      <aside className="the khung-ben">
        <h3>Trọng số bốn thành phần</h3>
        {NHOM.map((n) => (
          <div key={n.k} className={`thanh-truot nhom-${n.k}`}>
            <span>{n.ten}</span>
            <input type="range" min={0} max={100} step={5} value={pt[n.k]} disabled={!suaDuoc} aria-label={`Trọng số ${n.ten}`}
                   onChange={(e) => { setDaLuu(false); setPt({ ...pt, [n.k]: Number(e.target.value) }); }} />
            <input type="number" min={0} max={100} className="o-so" value={pt[n.k]} disabled={!suaDuoc} aria-label={`${n.ten} (%)`}
                   onChange={(e) => { setDaLuu(false); setPt({ ...pt, [n.k]: Math.max(0, Math.min(100, Math.round(Number(e.target.value)))) }); }} />
            <span>%</span>
          </div>
        ))}
        <p className={tong === 100 ? "chu-xanh" : "chu-do"}>
          <b>Tổng: {tong}%</b> {tong === 100 ? "✓" : "– cần đúng 100% mới lưu được"}
        </p>
        {nhomThieu.length > 0 && (
          <p className="chu-do">Nhóm {nhomThieu.map((n) => n.ten).join(", ")} có trọng số nhưng chưa có tiêu chí nào.</p>
        )}
        <p className="chu-nhat nho">
          Trong nhóm Kỹ năng: kỹ năng bắt buộc chiếm 70%, ưu tiên 30% (Bảng 9). Trọng số của nhóm chia đều cho các
          tiêu chí trong nhóm khi lưu xuống <i>tieu_chi_sang_loc.trong_so</i>; cơ sở dữ liệu kiểm lại tổng bằng trigger.
        </p>
        <ThongBaoLoi loi={loi} />
        {daLuu && !doi && <p className="chu-xanh">Đã lưu.{soHoSo > 0 && " Hồ sơ đang được chấm lại."}</p>}
        {suaDuoc ? (
          <div className="hang-nut">
            <button className="nut nut-chinh" disabled={!luuDuoc || dangLuu} onClick={luu}>
              {dangLuu ? "Đang lưu…" : soHoSo > 0 ? "Lưu và chấm lại" : "Lưu tiêu chí"}
            </button>
            <button className="nut" disabled={!doi} onClick={() => { setDong(goc.dong); setPt(goc.pt); }}>Huỷ thay đổi</button>
          </div>
        ) : (
          <p className="chu-nhat">
            {vt.trang_thai === "da_dong" ? "Tin đã đóng, tiêu chí giữ nguyên." : "Chỉ chuyên viên tuyển dụng sửa được tiêu chí."}
          </p>
        )}
      </aside>
    </div>
  );
}

function ThemTieuChi({ dong, onThem }: { dong: Dong[]; onThem: (d: Dong) => void }) {
  const [loai, setLoai] = useState<LoaiTieuChi>("ky_nang");
  const [q, setQ] = useState("");
  const [qTre, setQTre] = useState("");
  const [nam, setNam] = useState(2);
  const [chon, setChon] = useState("");
  const bac = useBacHoc();
  const nn = useNgonNgu();
  useEffect(() => {
    const t = setTimeout(() => setQTre(q.trim()), 250);
    return () => clearTimeout(t);
  }, [q]);
  const kn = useQuery({
    queryKey: ["danh-muc", "ky-nang", qTre],
    queryFn: () => goi<KyNangDanhMuc[]>(`/danh-muc/ky-nang?q=${encodeURIComponent(qTre)}&gioi_han=12`),
    enabled: loai === "ky_nang" && qTre.length > 0,
  });
  const daCo = (l: LoaiTieuChi, id: string | null) => dong.some((d) => d.loai === l && d.thamChieu === id);

  return (
    <div className="them-tieu-chi">
      <div className="hang-nut">
        <select value={loai} onChange={(e) => { setLoai(e.target.value as LoaiTieuChi); setChon(""); }} aria-label="Loại tiêu chí">
          {Object.entries(TEN_LOAI_TIEU_CHI).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        {loai === "ky_nang" && (
          <input type="search" className="o-tim" placeholder="🔍 Gõ tên kỹ năng… (tra danh mục + từ đồng nghĩa)"
                 value={q} onChange={(e) => setQ(e.target.value)} />
        )}
        {loai === "kinh_nghiem" && (
          <>
            <span>Từ</span>
            <input type="number" className="o-so" min={0} max={50} step={0.5} value={nam} onChange={(e) => setNam(Number(e.target.value))} />
            <span>năm kinh nghiệm</span>
            <button className="nut nut-chinh" disabled={daCo("kinh_nghiem", null)}
                    onClick={() => onThem({ loai, thamChieu: null, ten: "Số năm kinh nghiệm", muc_yeu_cau: nam, bat_buoc: true, mo_ta: "" })}>
              + Thêm tiêu chí
            </button>
            {daCo("kinh_nghiem", null) && <span className="chu-nhat">Đã có — sửa số năm ngay trên bảng.</span>}
          </>
        )}
        {(loai === "hoc_van" || loai === "ngoai_ngu") && (
          <>
            <select value={chon} onChange={(e) => setChon(e.target.value)} aria-label={loai === "hoc_van" ? "Bậc học" : "Ngôn ngữ"}>
              <option value="">— Chọn {loai === "hoc_van" ? "bậc học tối thiểu" : "ngôn ngữ"} —</option>
              {loai === "hoc_van"
                ? bac.data?.map((b) => <option key={b.bac_id} value={b.bac_id} disabled={daCo(loai, b.bac_id)}>{b.ten_bac}</option>)
                : nn.data?.map((n) => <option key={n.ngon_ngu_id} value={n.ngon_ngu_id} disabled={daCo(loai, n.ngon_ngu_id)}>{n.ten_ngon_ngu}</option>)}
            </select>
            <button className="nut nut-chinh" disabled={!chon} onClick={() => {
              const ten = loai === "hoc_van"
                ? bac.data?.find((b) => b.bac_id === chon)?.ten_bac
                : nn.data?.find((n) => n.ngon_ngu_id === chon)?.ten_ngon_ngu;
              onThem({ loai, thamChieu: chon, ten: ten ?? "", muc_yeu_cau: null, bat_buoc: loai === "hoc_van", mo_ta: "" });
              setChon("");
            }}>+ Thêm tiêu chí</button>
          </>
        )}
      </div>
      {loai === "ky_nang" && qTre && (
        <div className="goi-y">
          {kn.isPending && <span className="chu-nhat">Đang tìm…</span>}
          {kn.data?.length === 0 && (
            <span className="chu-nhat">
              Không thấy “{qTre}” trong danh mục kỹ năng đã duyệt.{" "}
              <NutDeXuatKyNang key={qTre} ten={qTre} onDaCo={(k) => {
                onThem({ loai: "ky_nang", thamChieu: k.ky_nang_id, ten: k.ten_chuan, muc_yeu_cau: null, bat_buoc: false, mo_ta: "" });
                setQ("");
              }} />
            </span>
          )}
          {kn.data?.map((k) => (
            <button key={k.ky_nang_id} type="button" className="the-goi-y" disabled={daCo("ky_nang", k.ky_nang_id)}
                    onClick={() => {
                      onThem({ loai: "ky_nang", thamChieu: k.ky_nang_id, ten: k.ten_chuan, muc_yeu_cau: null, bat_buoc: false, mo_ta: "" });
                      setQ("");
                    }}>
              {k.ten_chuan}{k.ten_nhom && <span className="chu-nhat"> · {k.ten_nhom}</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
