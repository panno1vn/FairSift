/** Bảng xếp hạng ứng viên của một tin (Hình 8, UC-09). Cột chính là điểm công thức; "Gợi ý của mô hình"
 * đứng cạnh, chữ nhạt, chỉ để đối chiếu. Hồ sơ cần kiểm tra tay luôn hiện, không bị lọc bỏ tự động. */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { goi } from "../../api/client";
import type { BangXepHang as Bang, ChiTietDon, DongXepHang, ViTri } from "../../api/kieu";
import { KHOA, moCvGoc, useThongKe } from "../../api/truy_van";
import { CanhBaoAI, DangTai, PhanTrang, ThongBaoLoi } from "../../components/chung";
import { mauDiem, phanTramTheoNhom, so, TEN_NGUON, TRANG_THAI_DON, type NhomTrongSo } from "../../nhan";
import { usePhien } from "../../phien";
import BaoSai from "./BaoSai";

const GIOI_HAN = 20;
const TAT: Record<NhomTrongSo, string> = { kn: "KN", nam: "KNo", hoc: "HV", nn: "NN" };
const COT_DIEM: Record<NhomTrongSo, keyof DongXepHang> = {
  kn: "diem_ky_nang", nam: "diem_kinh_nghiem", hoc: "diem_hoc_van", nn: "diem_ngoai_ngu",
};

function thamSo(o: Record<string, string | number | boolean | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(o)) if (v !== undefined && v !== "" && v !== false) p.set(k, String(v));
  return p.toString();
}

export default function BangXepHang({ vt }: { vt: ViTri }) {
  const { toi } = usePhien();
  const qc = useQueryClient();
  const [sapXep, setSapXep] = useState<"cong_thuc" | "mo_hinh" | "ngay_nop">("cong_thuc");
  const [trangThai, setTrangThai] = useState("");
  const [diemTu, setDiemTu] = useState("");
  const [chiKtt, setChiKtt] = useState(false);
  const [q, setQ] = useState("");
  const [qTre, setQTre] = useState("");
  const [boQua, setBoQua] = useState(0);
  const [chon, setChon] = useState<string | null>(null);
  const [danhDau, setDanhDau] = useState<Set<string>>(new Set());
  const [ketQuaLo, setKetQuaLo] = useState<string | null>(null);
  const [loiLo, setLoiLo] = useState<unknown>(null);
  useEffect(() => {
    const t = setTimeout(() => setQTre(q.trim()), 300);
    return () => clearTimeout(t);
  }, [q]);
  useEffect(() => setBoQua(0), [sapXep, trangThai, diemTu, chiKtt, qTre]);

  const loc = { sap_xep: sapXep, trang_thai: trangThai, diem_tu: diemTu, chi_kiem_tra_tay: chiKtt, q: qTre };
  const bang = useQuery({
    queryKey: [...KHOA.xepHang(vt.vi_tri_id), loc, boQua],
    queryFn: () => goi<Bang>(`/vi-tri/${vt.vi_tri_id}/xep-hang?${thamSo({ ...loc, gioi_han: GIOI_HAN, bo_qua: boQua })}`),
    placeholderData: (truoc) => truoc,
  });

  // Đơn mới được chấm xong thì tải lại bảng. Hỏi số đếm (rẻ) chứ không hỏi lại bảng: mỗi lần đọc bảng là
  // một bản ghi audit.lan_xem_xep_hang.
  const tk = useThongKe(vt.vi_tri_id, true);
  const dauVet = JSON.stringify(tk.data?.theo_trang_thai ?? null);
  const dauVetTruoc = useRef(dauVet);
  useEffect(() => {
    if (dauVetTruoc.current !== dauVet && tk.data) qc.invalidateQueries({ queryKey: KHOA.xepHang(vt.vi_tri_id) });
    dauVetTruoc.current = dauVet;
  }, [dauVet, qc, tk.data, vt.vi_tri_id]);

  const dong = bang.data?.dong ?? [];
  useEffect(() => {
    if (dong.length && (!chon || !dong.some((d) => d.don_id === chon))) setChon(dong[0].don_id);
  }, [dong, chon]);

  const pt = phanTramTheoNhom(vt.tieu_chi ?? []);
  const t = tk.data?.theo_trang_thai ?? {};
  const quyetDinh = toi?.vai_tro === "dis_tuyen_dung" || toi?.vai_tro === "dis_truong_bo_phan";

  async function moiPhongVan(ids: string[]) {
    setKetQuaLo(null);
    setLoiLo(null);
    let ok = 0;
    const loi: string[] = [];
    for (const id of ids) {
      try {
        await goi(`/don/${id}/trang-thai`, { body: { trang_thai: "vao_vong_phong_van" } });
        ok++;
      } catch (e) {
        loi.push(`${dong.find((d) => d.don_id === id)?.ung_vien ?? id}: ${(e as Error).message}`);
      }
    }
    setDanhDau(new Set());
    setKetQuaLo(`Đã mời ${ok} hồ sơ vào vòng phỏng vấn.`);
    if (loi.length) setLoiLo(new Error(`Không mời được ${loi.length} hồ sơ — ${loi.join("; ")}`));
    qc.invalidateQueries({ queryKey: ["vi-tri", vt.vi_tri_id] });
    for (const id of ids) qc.invalidateQueries({ queryKey: KHOA.don(id) });
  }

  async function xuatCsv() {
    const tat = await goi<Bang>(`/vi-tri/${vt.vi_tri_id}/xep-hang?${thamSo({ ...loc, gioi_han: 1000 })}`);
    const cot = ["Hạng", "Ứng viên", "Email", "Điểm công thức", "Kỹ năng", "Kinh nghiệm", "Học vấn", "Ngoại ngữ",
      "Đạt tiêu chí bắt buộc", "Hạng theo mô hình", "Trạng thái", "Kỹ năng khớp", "Thiếu (bắt buộc)", "Nguồn", "Ngày nộp"];
    const o = (x: unknown) => `"${String(x ?? "").replaceAll('"', '""')}"`;
    const dongCsv = tat.dong.map((d) => [d.thu_hang, d.ung_vien, d.email, d.diem_tong, d.diem_ky_nang, d.diem_kinh_nghiem,
      d.diem_hoc_van, d.diem_ngoai_ngu, d.dat_tieu_chi_bat_buoc == null ? "" : d.dat_tieu_chi_bat_buoc ? "Có" : "Không",
      d.thu_hang_mo_hinh, TRANG_THAI_DON[d.trang_thai_don], (d.ky_nang_khop ?? []).join(", "),
      (d.ky_nang_thieu_bat_buoc ?? []).join(", "), TEN_NGUON[d.nguon_ung_tuyen] ?? "", d.ngay_nop?.slice(0, 10)].map(o).join(","));
    const tep = new Blob(["﻿" + [cot.map(o).join(","), ...dongCsv].join("\r\n")], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(tep);
    a.download = `xep-hang-${vt.ma_vi_tri}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
  }

  return (
    <>
      <div className="dau-muc">
        <div>
          <h2>Bảng xếp hạng ứng viên – {vt.tieu_de}</h2>
          <p className="chu-nhat">
            {tk.data?.tong ?? 0} hồ sơ • {t.da_cham_diem ?? 0} đã chấm điểm • {(t.moi_nop ?? 0) + (t.dang_sang_loc ?? 0)} đang
            xử lý • {t.can_kiem_tra_tay ?? 0} cần kiểm tra tay
          </p>
        </div>
        <div className="hang-nut">
          <Link className="nut" to={`/tin/${vt.vi_tri_id}/tieu-chi`}>⚙ Tiêu chí &amp; trọng số</Link>
          {toi?.vai_tro === "dis_tuyen_dung" && <Link className="nut" to={`/tin/${vt.vi_tri_id}/nhap-cv`}>⤒ Nhập CV</Link>}
          <button className="nut" onClick={() => xuatCsv().catch(setLoiLo)} disabled={!bang.data?.tong}>⤓ Xuất CSV</button>
        </div>
      </div>

      <div className="thanh-loc">
        <select value={diemTu} onChange={(e) => setDiemTu(e.target.value)} aria-label="Điểm tối thiểu">
          <option value="">Điểm tổng: Tất cả</option>
          {[50, 60, 70, 80].map((x) => <option key={x} value={x}>Điểm tổng ≥ {x}</option>)}
        </select>
        <select value={trangThai} onChange={(e) => setTrangThai(e.target.value)} aria-label="Trạng thái đơn">
          <option value="">Trạng thái: Tất cả</option>
          {Object.entries(TRANG_THAI_DON).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <label className="dong-chon">
          <input type="checkbox" checked={chiKtt} onChange={(e) => setChiKtt(e.target.checked)} /> Chỉ hồ sơ cần kiểm tra tay
        </label>
        <input type="search" placeholder="🔍 Tìm theo tên, email…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={sapXep} onChange={(e) => setSapXep(e.target.value as typeof sapXep)} aria-label="Sắp xếp">
          <option value="cong_thuc">Sắp theo: điểm công thức</option>
          <option value="mo_hinh">Sắp theo: gợi ý của mô hình</option>
          <option value="ngay_nop">Sắp theo: ngày nộp</option>
        </select>
      </div>
      {sapXep === "mo_hinh" && (
        <p className="chu-nhat">Đang sắp theo gợi ý của mô hình để đối chiếu — cột chính vẫn là điểm công thức.</p>
      )}
      {diemTu && <p className="chu-nhat">Hồ sơ chưa có điểm (đang chấm, không đọc được CV) vẫn hiện dù đang lọc theo điểm.</p>}
      <ThongBaoLoi loi={bang.error} />

      <div className="bang-va-giai-thich">
        <div className="cuon-ngang">
          {bang.isPending ? <DangTai /> : (
            <table className="bang bang-xep-hang">
              <thead>
                <tr>
                  <th>Hạng</th><th>Ứng viên</th><th>Điểm (công thức)</th><th className="cot-mo-hinh">Gợi ý của mô hình</th>
                  <th>Kỹ năng khớp / còn thiếu</th><th>Trạng thái</th><th>Thao tác</th>
                  {quyetDinh && <th><span className="an-di">Chọn</span></th>}
                </tr>
              </thead>
              <tbody>
                {dong.map((d) => (
                  <tr key={d.don_id} className={d.don_id === chon ? "dang-chon" : ""} onClick={() => setChon(d.don_id)}>
                    <td className="hang">{d.thu_hang ?? "—"}</td>
                    <td>
                      <div>{d.ung_vien}</div><div className="chu-nhat nho">{d.email}</div>
                      {d.nguon_ung_tuyen && <span className="nhan-nguon">{TEN_NGUON[d.nguon_ung_tuyen]}</span>}
                      {d.nhap_ho && <span className="nhan-nguon" title="Chuyên viên nhập CV hộ — ứng viên chưa kích hoạt tài khoản">Nhập hộ</span>}
                      {d.nguon_thong_tin === "ung_vien_sua" && (
                        <span className="nhan-sua" title="Ứng viên đã sửa thông tin hệ thống đọc từ CV — đối chiếu CV gốc">✎ Tự khai</span>
                      )}
                      {d.nguon_thong_tin === "chuyen_vien_bo_sung" && (
                        <span className="nhan-sua" title="Chuyên viên đã sửa / bổ sung thông tin hệ thống đọc từ CV">✎ Đã bổ sung</span>
                      )}
                    </td>
                    <td className={`o-diem diem-${mauDiem(d.diem_tong, d.nhan_hien_thi)}`}>
                      {d.diem_tong == null ? (
                        <span className="chu-nhat">{d.trang_thai_don === "moi_nop" || d.trang_thai_don === "dang_sang_loc" ? "Đang chấm…" : "Chưa có điểm"}</span>
                      ) : (
                        <>
                          <b>{so(d.diem_tong, 0)}</b> / 100
                          <div className="chu-nhat nho">
                            {(Object.keys(TAT) as NhomTrongSo[]).filter((k) => pt[k] > 0)
                              .map((k) => `${TAT[k]} ${so(((d[COT_DIEM[k]] as number | null) ?? 0) * pt[k] / 100, 0)}`).join(" • ")}
                          </div>
                          {d.dat_tieu_chi_bat_buoc === false && <div className="chu-do nho">Chưa đạt tiêu chí bắt buộc</div>}
                        </>
                      )}
                    </td>
                    <td className="cot-mo-hinh">{d.thu_hang_mo_hinh ? `hạng ${d.thu_hang_mo_hinh}` : "—"}</td>
                    <td>
                      {d.ky_nang_khop?.length ? <div>{d.ky_nang_khop.join(", ")}</div> : null}
                      {d.ky_nang_thieu_bat_buoc?.length ? <div className="chu-do">Thiếu: {d.ky_nang_thieu_bat_buoc.join(", ")}</div> : null}
                      {d.ky_nang_thieu_uu_tien?.length ? <div className="chu-nhat">Ưu tiên chưa có: {d.ky_nang_thieu_uu_tien.join(", ")}</div> : null}
                    </td>
                    <td>
                      {d.can_kiem_tra_tay && d.trang_thai_don === "can_kiem_tra_tay"
                        ? <span className="co-kiem-tra">⚑ Cần kiểm tra tay</span> : TRANG_THAI_DON[d.trang_thai_don]}
                    </td>
                    <td className="thao-tac" onClick={(e) => e.stopPropagation()}>
                      <Link to={`/don/${d.don_id}`}>Xem hồ sơ</Link>
                      {quyetDinh && d.trang_thai_don === "da_cham_diem" && (
                        <button className="nut-chu" onClick={() => moiPhongVan([d.don_id])}>Mời phỏng vấn</button>
                      )}
                    </td>
                    {quyetDinh && (
                      <td onClick={(e) => e.stopPropagation()}>
                        <input type="checkbox" aria-label={`Chọn ${d.ung_vien}`} checked={danhDau.has(d.don_id)} onChange={(e) => {
                          const s = new Set(danhDau);
                          if (e.target.checked) s.add(d.don_id); else s.delete(d.don_id);
                          setDanhDau(s);
                        }} />
                      </td>
                    )}
                  </tr>
                ))}
                {dong.length === 0 && <tr><td colSpan={8} className="o-trong">Chưa có hồ sơ nào khớp bộ lọc.</td></tr>}
              </tbody>
            </table>
          )}
          <div className="chan-bang">
            {quyetDinh && (
              <div className="hang-nut">
                <span>Đã chọn {danhDau.size} hồ sơ:</span>
                <button className="nut nut-chinh" disabled={!danhDau.size} onClick={() => moiPhongVan([...danhDau])}>Mời phỏng vấn</button>
              </div>
            )}
            <PhanTrang tong={bang.data?.tong ?? 0} gioiHan={GIOI_HAN} boQua={boQua} onDoi={setBoQua} />
          </div>
          {ketQuaLo && <p className="chu-xanh">{ketQuaLo}</p>}
          <ThongBaoLoi loi={loiLo} />
        </div>
        {chon && <GiaiThich donId={chon} />}
      </div>
      <CanhBaoAI />
    </>
  );
}

/** Khung "Giải thích điểm số" bên phải bảng. */
function GiaiThich({ donId }: { donId: string }) {
  const { toi } = usePhien();
  const ct = useQuery({ queryKey: KHOA.don(donId), queryFn: () => goi<ChiTietDon>(`/don/${donId}`) });
  const [baoSai, setBaoSai] = useState(false);
  const [loi, setLoi] = useState<unknown>(null);
  if (ct.isPending) return <aside className="the khung-giai-thich"><DangTai /></aside>;
  if (ct.error) return <aside className="the khung-giai-thich"><ThongBaoLoi loi={ct.error} /></aside>;
  const d = ct.data;
  const congThuc = d.ket_qua.find((k) => k.nguon_cham === "cong_thuc");
  const moHinh = d.ket_qua.find((k) => k.nguon_cham === "mo_hinh");
  return (
    <aside className="the khung-giai-thich">
      <h3>Giải thích điểm số</h3>
      <p><b>{d.don.ung_vien}</b>{congThuc && <> – <b>{so(congThuc.diem_tong, 0)}/100</b></>}</p>
      {congThuc ? (
        <>
          <p className="giu-dong nho">{congThuc.giai_thich}</p>
          {(congThuc.ly_do_khong_dat ?? []).length > 0 && (
            <ul className="chu-do nho">{congThuc.ly_do_khong_dat.map((x) => <li key={x}>{x}</li>)}</ul>
          )}
        </>
      ) : <p className="chu-nhat">Hồ sơ chưa được chấm.</p>}
      {d.trich_xuat?.can_kiem_tra_tay && (
        <p className="co-kiem-tra nho">⚑ Cần kiểm tra tay: {d.trich_xuat.ly_do_kiem_tra_tay ?? "độ tin cậy trích xuất thấp"}</p>
      )}
      {moHinh && (
        <p className="chu-nhat nho">
          Gợi ý của mô hình ({d.don.phien_ban_mo_hinh ?? "mô hình"}): hạng {moHinh.thu_hang ?? "—"}, điểm {so(moHinh.diem_tong, 1)} — chỉ để đối chiếu.
        </p>
      )}
      <div className="hang-nut doc">
        <Link className="nut" to={`/don/${donId}`}>Mở hồ sơ đầy đủ</Link>
        <button className="nut" onClick={() => moCvGoc(d.cv_id).catch(setLoi)}>Xem CV gốc</button>
        {toi?.vai_tro === "dis_tuyen_dung" && d.ket_qua.length > 0 && (
          <button className="nut nut-nguy-hiem" onClick={() => setBaoSai(true)}>Báo sai kết quả</button>
        )}
      </div>
      <ThongBaoLoi loi={loi} />
      <p className="chu-nhat nho">Mỗi lần xem CV gốc được ghi vào nhật ký truy cập (ai xem, lúc nào).</p>
      <BaoSai ketQua={d.ket_qua} mo={baoSai} onDong={() => setBaoSai(false)} />
    </aside>
  );
}
