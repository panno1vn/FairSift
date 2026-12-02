/** Khung "Phỏng vấn" của trang chi tiết hồ sơ (giai đoạn 3): các buổi phỏng vấn theo vòng, đặt / đổi lịch, phiếu
 * đánh giá, quyết định tuyển dụng của trưởng bộ phận. Nút chuyển trạng thái lịch lấy từ chuyen_duoc của API (bảng
 * CHUYEN_LICH, trigger database kiểm lại) — không chép bảng mũi tên sang đây. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { goi } from "../../api/client";
import type {
  DeXuatPhongVan, HinhThucPhongVan, LichPhongVan, NguoiChonDuoc, PhongVanCuaDon, TrangThaiLich, VaiTroPhongVan,
} from "../../api/kieu";
import { HopThoai, Nhan, ThongBaoLoi } from "../../components/chung";
import {
  DE_XUAT_PV, gioPhongVan, HINH_THUC_PV, MAU_LICH, ngay, NUT_LICH, sangODatetime, so, TRANG_THAI_LICH, tuODatetime,
  VAI_TRO_PV,
} from "../../nhan";
import { usePhien } from "../../phien";

export const khoaPhongVan = (donId: string) => ["don", donId, "phong-van"] as const;
export const usePhongVan = (donId: string) =>
  useQuery({ queryKey: khoaPhongVan(donId), queryFn: () => goi<PhongVanCuaDon>(`/don/${donId}/phong-van`) });
/** Thứ tự nút: việc chính trước, huỷ sau cùng. */
const THU_TU_NUT: TrangThaiLich[] = ["cho_xac_nhan", "da_xac_nhan", "hoan_thanh", "ung_vien_vang", "doi_lich", "da_huy"];

export function KhungPhongVan({ donId, viTriId, ungVien }: { donId: string; viTriId: string; ungVien: string }) {
  const qc = useQueryClient();
  const { toi } = usePhien();
  const pv = usePhongVan(donId);
  const [form, setForm] = useState<{ lich?: LichPhongVan } | null>(null);
  const [phieu, setPhieu] = useState<LichPhongVan | null>(null);
  const [quyetDinh, setQuyetDinh] = useState(false);
  const lamMoi = () => {
    qc.invalidateQueries({ queryKey: ["don", donId] });
    qc.invalidateQueries({ queryKey: ["lich-phong-van"] });
    qc.invalidateQueries({ queryKey: ["thong-bao"] });
  };
  const doi = useMutation({
    mutationFn: ({ id, den }: { id: string; den: TrangThaiLich }) =>
      goi(`/lich-phong-van/${id}/trang-thai`, { body: { trang_thai: den } }),
    onSuccess: lamMoi,
  });

  if (!pv.data) return <ThongBaoLoi loi={pv.error} />;
  const d = pv.data;
  if (!d.lich.length && !d.dat_lich_duoc && !d.quyet_dinh) return null;
  return (
    <section className="khung-phong-van">
      <div className="dau-muc">
        <h2>Phỏng vấn</h2>
        <div className="hang-nut">
          {d.dat_lich_duoc && <button className="nut nut-chinh" onClick={() => setForm({})}>Đặt lịch phỏng vấn</button>}
          {d.quyet_dinh_duoc && <button className="nut nut-chinh" onClick={() => setQuyetDinh(true)}>
            {d.quyet_dinh?.ket_qua === "du_phong" ? "Chốt quyết định dự phòng" : "Ra quyết định tuyển dụng"}</button>}
        </div>
      </div>
      <ThongBaoLoi loi={doi.error} />
      {d.lich.length === 0 && <p className="chu-nhat">Chưa có buổi phỏng vấn nào. Đặt lịch rồi gửi thư mời — thư kèm tệp .ics để ứng viên và người phỏng vấn thêm vào lịch Outlook / Google.</p>}
      {d.lich.map((l) => (
        <TheLich key={l.lich_id} l={l} dangDoi={doi.isPending} coQuyetDinh={!!d.quyet_dinh}
                 daViet={l.phieu.some((p) => p.nguoi_danh_gia_id === toi?.nguoi_dung_id)}
                 onDoi={(den) => {
                   if (den === "doi_lich") return setForm({ lich: l });
                   if (den === "da_huy" && !confirm(l.lan_moi > 0
                     ? "Huỷ buổi phỏng vấn? Ứng viên và người phỏng vấn nhận thư huỷ (tệp .ics gỡ sự kiện khỏi lịch)."
                     : "Huỷ lịch nháp này?")) return;
                   doi.mutate({ id: l.lich_id, den });
                 }}
                 onSua={() => setForm({ lich: l })} onPhieu={() => setPhieu(l)} />
      ))}
      {d.quyet_dinh && (
        <div className={`the the-quyet-dinh ${d.quyet_dinh.ket_qua === "trung_tuyen" ? "xanh" : d.quyet_dinh.ket_qua === "du_phong" ? "vang" : ""}`}>
          <b>Quyết định: {KET_QUA_QD[d.quyet_dinh.ket_qua]}</b>
          <span className="chu-nhat"> — {d.quyet_dinh.nguoi_quyet_dinh}, {ngay(d.quyet_dinh.ngay_quyet_dinh)}</span>
          <p className="giu-dong">{d.quyet_dinh.ly_do}</p>
          {d.quyet_dinh.ket_qua === "du_phong" && (
            <p className="chu-nhat nho">Đơn giữ ở “đã phỏng vấn”, ứng viên chưa thấy gì. Khi có chỗ (người trúng tuyển từ chối…) hoặc khi
              đóng tin, trưởng bộ phận chốt thành trúng tuyển / không trúng tuyển.</p>
          )}
          <p className="chu-nhat nho">
            Chụp lúc quyết định: điểm hồ sơ (công thức) {so(d.quyet_dinh.diem_ho_so, 0)}, điểm phỏng vấn trung bình{" "}
            {so(d.quyet_dinh.diem_phong_van, 2)} / 10
            {d.quyet_dinh.muc_luong_de_xuat != null && <> • lương đề xuất {d.quyet_dinh.muc_luong_de_xuat.toLocaleString("vi-VN")} đ</>}
            {d.quyet_dinh.ngay_du_kien_nhan_viec && <> • nhận việc dự kiến {ngay(d.quyet_dinh.ngay_du_kien_nhan_viec)}</>}
            {d.quyet_dinh.ung_vien_phan_hoi === "dong_y" && <> • <b>ứng viên đã đồng ý nhận việc</b></>}
          </p>
        </div>
      )}

      <HopThoai mo={!!form} tieuDe={form?.lich ? `Đổi lịch phỏng vấn vòng ${form.lich.vong_phong_van}` : "Đặt lịch phỏng vấn"}
                onDong={() => setForm(null)}>
        {form && <FormLich donId={donId} viTriId={viTriId} ungVien={ungVien} lich={form.lich}
                           onXong={() => { setForm(null); lamMoi(); }} />}
      </HopThoai>
      <HopThoai mo={!!phieu} tieuDe="Phiếu đánh giá phỏng vấn" onDong={() => setPhieu(null)}>
        {phieu && <FormPhieu lichId={phieu.lich_id} cu={phieu.phieu.find((p) => p.nguoi_danh_gia_id === toi?.nguoi_dung_id)}
                             onXong={() => { setPhieu(null); lamMoi(); }} />}
      </HopThoai>
      <HopThoai mo={quyetDinh} tieuDe={`Quyết định tuyển dụng — ${ungVien}`} onDong={() => setQuyetDinh(false)}>
        {quyetDinh && <FormQuyetDinh donId={donId} pv={d} onXong={() => { setQuyetDinh(false); lamMoi(); }} />}
      </HopThoai>
    </section>
  );
}

function TheLich({ l, dangDoi, coQuyetDinh, daViet, onDoi, onSua, onPhieu }: {
  l: LichPhongVan; dangDoi: boolean; coQuyetDinh: boolean; daViet: boolean;
  onDoi: (den: TrangThaiLich) => void; onSua: () => void; onPhieu: () => void;
}) {
  const daDenGio = new Date(l.thoi_gian_bat_dau).getTime() <= Date.now();
  const vietDuoc = l.toi_phong_van && daDenGio && !coQuyetDinh && ["da_xac_nhan", "hoan_thanh"].includes(l.trang_thai);
  return (
    <div className={`the the-lich ${l.trang_thai === "da_huy" ? "mo" : ""}`}>
      <div className="dau-muc">
        <div>
          <b>Vòng {l.vong_phong_van} — {gioPhongVan(l.thoi_gian_bat_dau)}</b>{" "}
          <span className="chu-nhat">({l.thoi_luong_phut} phút)</span>{" "}
          <Nhan mau={MAU_LICH[l.trang_thai]}>{TRANG_THAI_LICH[l.trang_thai]}</Nhan>
        </div>
        <div className="hang-nut">
          {["da_len_lich", "doi_lich"].includes(l.trang_thai) && !l.phieu.length && (
            <button className="nut" onClick={onSua}>Sửa lịch</button>
          )}
          {[...l.chuyen_duoc].sort((a, b) => THU_TU_NUT.indexOf(a) - THU_TU_NUT.indexOf(b)).map((den) => {
            const n = NUT_LICH[den];
            if (!n) return null;
            if ((den === "hoan_thanh" || den === "ung_vien_vang") && !daDenGio) return null;
            if (den === "cho_xac_nhan" && daDenGio) return null;
            return (
              <button key={den} disabled={dangDoi}
                      className={`nut ${n.kieu === "chinh" ? "nut-chinh" : n.kieu === "nguy_hiem" ? "nut-nguy-hiem" : ""}`}
                      title={den === "hoan_thanh" && !l.phieu.length ? "Cần ít nhất một phiếu đánh giá" : undefined}
                      onClick={() => onDoi(den)}>
                {den === "cho_xac_nhan" && l.lan_moi > 0 ? "Gửi lại thư mời" : n.nhan}
              </button>
            );
          })}
          {vietDuoc && (
            <button className={`nut ${daViet ? "" : "nut-chinh"}`} onClick={onPhieu}>
              {daViet ? "Sửa phiếu của tôi" : "Viết phiếu đánh giá"}
            </button>
          )}
        </div>
      </div>
      <div className="nho">
        <div>
          {HINH_THUC_PV[l.hinh_thuc]}{l.dia_diem_hoac_link && <>: {/^https?:\/\//.test(l.dia_diem_hoac_link)
            ? <a href={l.dia_diem_hoac_link} target="_blank" rel="noreferrer">{l.dia_diem_hoac_link}</a>
            : l.dia_diem_hoac_link}</>}
        </div>
        <div>
          Người phỏng vấn: {l.nguoi_phong_van.map((n) => (
            <span key={n.nguoi_dung_id} className="nguoi-pv">
              {n.ho_ten ?? "?"}{n.vai_tro_phong_van !== "nguoi_phong_van" && ` (${VAI_TRO_PV[n.vai_tro_phong_van].toLowerCase()})`}
              {n.da_danh_gia && " ✓"}
            </span>
          ))}
        </div>
        {l.ghi_chu && <div className="chu-nhat">Lời nhắn gửi ứng viên: {l.ghi_chu}</div>}
        {l.phan_hoi_ung_vien && <div className="hop-bao vang nho">Ứng viên nhắn: “{l.phan_hoi_ung_vien}”</div>}
        {l.lan_moi > 0 && <div className="chu-nhat">Đã gửi thư mời {l.lan_moi} lần • đặt bởi {l.nguoi_tao}</div>}
      </div>
      {l.phieu.length > 0 && (
        <table className="bang bang-phieu">
          <thead><tr><th>Người đánh giá</th><th>Chuyên môn</th><th>Thái độ</th><th>Giao tiếp</th><th>Đề xuất</th><th>Nhận xét</th></tr></thead>
          <tbody>
            {l.phieu.map((p) => (
              <tr key={p.danh_gia_id}>
                <td>{p.nguoi_danh_gia}</td>
                <td className="so">{p.diem_chuyen_mon}</td>
                <td className="so">{p.diem_thai_do}</td>
                <td className="so">{p.diem_giao_tiep ?? "—"}</td>
                <td>{DE_XUAT_PV[p.de_xuat]}</td>
                <td className="giu-dong nho">{p.nhan_xet}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

/** Mặc định: 9 giờ sáng (giờ Việt Nam) ngày làm việc kế tiếp. */
function gioMacDinh(): string {
  const homNay = sangODatetime(new Date().toISOString()).slice(0, 10);
  const d = new Date(`${homNay}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + (d.getUTCDay() === 5 ? 3 : d.getUTCDay() === 6 ? 2 : 1));
  return `${d.toISOString().slice(0, 10)}T09:00`;
}

function FormLich({ donId, viTriId, ungVien, lich, onXong }: {
  donId: string; viTriId: string; ungVien: string; lich?: LichPhongVan; onXong: () => void;
}) {
  const { toi } = usePhien();
  const chon = useQuery({
    queryKey: ["vi-tri", viTriId, "nguoi-phong-van"],
    queryFn: () => goi<NguoiChonDuoc[]>(`/vi-tri/${viTriId}/nguoi-phong-van`),
  });
  const [gio, setGio] = useState(lich ? sangODatetime(lich.thoi_gian_bat_dau) : gioMacDinh());
  const [phut, setPhut] = useState(lich?.thoi_luong_phut ?? 60);
  const [hinhThuc, setHinhThuc] = useState<HinhThucPhongVan>(lich?.hinh_thuc ?? "truc_tiep");
  const [diaDiem, setDiaDiem] = useState(lich?.dia_diem_hoac_link ?? "");
  const [ghiChu, setGhiChu] = useState(lich?.ghi_chu ?? "");
  const [nguoi, setNguoi] = useState<Record<string, VaiTroPhongVan>>(() =>
    lich ? Object.fromEntries(lich.nguoi_phong_van.map((n) => [n.nguoi_dung_id, n.vai_tro_phong_van]))
      : toi ? { [toi.nguoi_dung_id]: "chu_tri" } : {});
  const [guiThu, setGuiThu] = useState(true);
  const luu = useMutation({
    mutationFn: () => {
      const body = {
        thoi_gian_bat_dau: tuODatetime(gio), thoi_luong_phut: phut, hinh_thuc: hinhThuc,
        dia_diem_hoac_link: diaDiem || null, ghi_chu: ghiChu || null, gui_thu_moi: guiThu,
        nguoi_phong_van: Object.entries(nguoi).map(([nguoi_dung_id, vai_tro_phong_van]) => ({ nguoi_dung_id, vai_tro_phong_van })),
      };
      return lich ? goi(`/lich-phong-van/${lich.lich_id}`, { method: "PUT", body })
        : goi(`/don/${donId}/lich-phong-van`, { body });
    },
    onSuccess: onXong,
  });
  const gui = (e: FormEvent) => {
    e.preventDefault();
    luu.mutate();
  };
  return (
    <form onSubmit={gui} className="form-lich">
      <p className="chu-nhat">Ứng viên: <b>{ungVien}</b></p>
      <div className="hai-o">
        <label>Thời gian bắt đầu (giờ Việt Nam)
          <input type="datetime-local" required value={gio} onChange={(e) => setGio(e.target.value)} />
        </label>
        <label>Thời lượng
          <select value={phut} onChange={(e) => setPhut(Number(e.target.value))}>
            {[30, 45, 60, 90, 120].map((p) => <option key={p} value={p}>{p} phút</option>)}
          </select>
        </label>
      </div>
      <fieldset className="chon-ngang">
        <legend>Hình thức</legend>
        {(Object.keys(HINH_THUC_PV) as HinhThucPhongVan[]).map((h) => (
          <label key={h}><input type="radio" name="hinh_thuc" checked={hinhThuc === h} onChange={() => setHinhThuc(h)} /> {HINH_THUC_PV[h]}</label>
        ))}
      </fieldset>
      <label>{hinhThuc === "truc_tuyen" ? "Link họp" : hinhThuc === "truc_tiep" ? "Địa điểm" : "Ghi chú cuộc gọi (tuỳ chọn)"}
        <input value={diaDiem} maxLength={500} required={hinhThuc !== "dien_thoai"}
               placeholder={hinhThuc === "truc_tuyen" ? "https://meet.google.com/…" : hinhThuc === "truc_tiep" ? "Phòng họp tầng 5, 18 Láng Hạ…" : ""}
               onChange={(e) => setDiaDiem(e.target.value)} />
      </label>
      <fieldset>
        <legend>Người phỏng vấn</legend>
        {chon.data?.map((c) => (
          <div key={c.nguoi_dung_id} className="dong-nguoi-pv">
            <label>
              <input type="checkbox" checked={c.nguoi_dung_id in nguoi} onChange={(e) => {
                const moi = { ...nguoi };
                if (e.target.checked) moi[c.nguoi_dung_id] = "nguoi_phong_van";
                else delete moi[c.nguoi_dung_id];
                setNguoi(moi);
              }} /> {c.ho_ten} <span className="chu-nhat nho">({c.ma_vai_tro === "truong_bo_phan" ? "trưởng bộ phận" : "chuyên viên"})</span>
            </label>
            {c.nguoi_dung_id in nguoi && (
              <select value={nguoi[c.nguoi_dung_id]} onChange={(e) => {
                const v = e.target.value as VaiTroPhongVan;
                const moi = Object.fromEntries(Object.entries(nguoi).map(([k, x]) =>
                  [k, v === "chu_tri" && x === "chu_tri" ? "nguoi_phong_van" : x])) as Record<string, VaiTroPhongVan>;
                moi[c.nguoi_dung_id] = v;
                setNguoi(moi);
              }}>
                {(Object.keys(VAI_TRO_PV) as VaiTroPhongVan[]).map((v) => <option key={v} value={v}>{VAI_TRO_PV[v]}</option>)}
              </select>
            )}
          </div>
        ))}
        <p className="chu-nhat nho">Chỉ người phụ trách phòng ban của tin. Hệ thống chặn xếp một người vào hai buổi trùng giờ.</p>
      </fieldset>
      <label>Lời nhắn gửi ứng viên (in trong thư mời, tuỳ chọn)
        <textarea rows={2} maxLength={2000} value={ghiChu} placeholder="Mang theo CCCD; hỏi lễ tân tầng 1…"
                  onChange={(e) => setGhiChu(e.target.value)} />
      </label>
      <label className="dong-chon">
        <input type="checkbox" checked={guiThu} onChange={(e) => setGuiThu(e.target.checked)} />
        <span>Gửi thư mời ngay cho ứng viên và người phỏng vấn (kèm tệp .ics). Bỏ chọn để lưu nháp, gửi sau.</span>
      </label>
      <ThongBaoLoi loi={luu.error} />
      <div className="hang-nut">
        <button type="submit" className="nut nut-chinh" disabled={luu.isPending || !Object.keys(nguoi).length}>
          {lich ? "Lưu lịch mới" : "Đặt lịch"}
        </button>
      </div>
    </form>
  );
}

export function FormPhieu({ lichId, cu, onXong }: {
  lichId: string;
  cu?: { diem_chuyen_mon: number; diem_thai_do: number; diem_giao_tiep: number | null; nhan_xet: string; de_xuat: DeXuatPhongVan };
  onXong: () => void;
}) {
  const [chuyenMon, setChuyenMon] = useState(cu?.diem_chuyen_mon ?? 7);
  const [thaiDo, setThaiDo] = useState(cu?.diem_thai_do ?? 7);
  const [giaoTiep, setGiaoTiep] = useState<number | "">(cu?.diem_giao_tiep ?? 7);
  const [nhanXet, setNhanXet] = useState(cu?.nhan_xet ?? "");
  const [deXuat, setDeXuat] = useState<DeXuatPhongVan>(cu?.de_xuat ?? "can_can_nhac");
  const luu = useMutation({
    mutationFn: () => goi(`/lich-phong-van/${lichId}/danh-gia`, {
      method: "PUT",
      body: { diem_chuyen_mon: chuyenMon, diem_thai_do: thaiDo, diem_giao_tiep: giaoTiep === "" ? null : giaoTiep,
              nhan_xet: nhanXet, de_xuat: deXuat },
    }),
    onSuccess: onXong,
  });
  const o = (nhan: string, v: number | "", dat: (x: number) => void, tuyChon = false) => (
    <label>{nhan}
      <select value={v} onChange={(e) => dat(e.target.value === "" ? (NaN as number) : Number(e.target.value))}>
        {tuyChon && <option value="">—</option>}
        {Array.from({ length: 10 }, (_, i) => 10 - i).map((x) => <option key={x} value={x}>{x}</option>)}
      </select>
    </label>
  );
  return (
    <form onSubmit={(e) => { e.preventDefault(); luu.mutate(); }}>
      <div className="ba-o">
        {o("Chuyên môn (1–10)", chuyenMon, setChuyenMon)}
        {o("Thái độ (1–10)", thaiDo, setThaiDo)}
        {o("Giao tiếp (tuỳ chọn)", giaoTiep, (x) => setGiaoTiep(Number.isNaN(x) ? "" : x), true)}
      </div>
      <label>Nhận xét (ít nhất 10 ký tự)
        <textarea rows={4} required minLength={10} maxLength={4000} value={nhanXet} onChange={(e) => setNhanXet(e.target.value)} />
      </label>
      <fieldset className="chon-ngang">
        <legend>Đề xuất</legend>
        {(Object.keys(DE_XUAT_PV) as DeXuatPhongVan[]).map((x) => (
          <label key={x}><input type="radio" name="de_xuat" checked={deXuat === x} onChange={() => setDeXuat(x)} /> {DE_XUAT_PV[x]}</label>
        ))}
      </fieldset>
      <p className="chu-nhat nho">Phiếu đứng tên bạn; sửa được tới khi trưởng bộ phận ra quyết định. Ứng viên không xem được phiếu.</p>
      <ThongBaoLoi loi={luu.error} />
      <button type="submit" className="nut nut-chinh" disabled={luu.isPending}>Lưu phiếu</button>
    </form>
  );
}

const KET_QUA_QD = { trung_tuyen: "Trúng tuyển", khong_trung_tuyen: "Không trúng tuyển", du_phong: "Dự phòng" } as const;

function FormQuyetDinh({ donId, pv, onXong }: { donId: string; pv: PhongVanCuaDon; onXong: () => void }) {
  // Đang dự phòng thì form này là để CHỐT: chỉ còn trúng tuyển / không trúng tuyển.
  const dangDuPhong = pv.quyet_dinh?.ket_qua === "du_phong";
  const [ketQua, setKetQua] = useState<"trung_tuyen" | "khong_trung_tuyen" | "du_phong">("trung_tuyen");
  const [lyDo, setLyDo] = useState("");
  const [luong, setLuong] = useState("");
  const [ngayNhan, setNgayNhan] = useState("");
  const [guiThu, setGuiThu] = useState(true);
  const luu = useMutation({
    mutationFn: () => goi(`/don/${donId}/quyet-dinh`, {
      body: { ket_qua: ketQua, ly_do: lyDo, gui_thu: ketQua !== "du_phong" && guiThu,
              muc_luong_de_xuat: ketQua === "trung_tuyen" && luong ? Number(luong.replace(/\D/g, "")) : null,
              ngay_du_kien_nhan_viec: ketQua === "trung_tuyen" && ngayNhan ? ngayNhan : null },
    }),
    onSuccess: onXong,
  });
  const phieu = pv.lich.flatMap((l) => l.phieu.map((p) => ({ ...p, vong: l.vong_phong_van })));
  return (
    <form onSubmit={(e) => { e.preventDefault(); luu.mutate(); }}>
      <b>Phiếu đánh giá ({phieu.length})</b>
      <ul className="ds-phieu nho">
        {phieu.map((p) => (
          <li key={p.danh_gia_id}>
            Vòng {p.vong} — <b>{p.nguoi_danh_gia}</b>: chuyên môn {p.diem_chuyen_mon}, thái độ {p.diem_thai_do}
            {p.diem_giao_tiep != null && `, giao tiếp ${p.diem_giao_tiep}`} — <i>{DE_XUAT_PV[p.de_xuat]}</i>
            <div className="chu-nhat giu-dong">{p.nhan_xet}</div>
          </li>
        ))}
      </ul>
      <fieldset className="chon-ngang">
        <legend>Kết quả</legend>
        <label><input type="radio" checked={ketQua === "trung_tuyen"} onChange={() => setKetQua("trung_tuyen")} /> Trúng tuyển</label>
        <label><input type="radio" checked={ketQua === "khong_trung_tuyen"} onChange={() => setKetQua("khong_trung_tuyen")} /> Không trúng tuyển</label>
        {!dangDuPhong && <label><input type="radio" checked={ketQua === "du_phong"} onChange={() => setKetQua("du_phong")} /> Dự phòng</label>}
      </fieldset>
      {ketQua === "du_phong" && <p className="chu-nhat nho">Giữ hồ sơ trong danh sách dự phòng: đơn ở nguyên “đã phỏng vấn”, không gửi thư,
        ứng viên chưa thấy gì. Chốt lại sau bằng nút “Chốt quyết định dự phòng”.</p>}
      {dangDuPhong && <p className="chu-nhat nho">Đang dự phòng từ {ngay(pv.quyet_dinh!.ngay_quyet_dinh)} ({pv.quyet_dinh!.nguoi_quyet_dinh}): “{pv.quyet_dinh!.ly_do}”.
        Chốt sẽ ghi bạn là người quyết định, chụp lại điểm; bản dự phòng giữ trong nhật ký.</p>}
      <label>Lý do (lưu nội bộ, ứng viên không thấy)
        <textarea rows={3} required minLength={10} maxLength={2000} value={lyDo} onChange={(e) => setLyDo(e.target.value)} />
      </label>
      {ketQua === "trung_tuyen" && (
        <div className="hai-o">
          <label>Mức lương đề xuất (đồng/tháng)
            <input inputMode="numeric" required value={luong} placeholder="25000000" onChange={(e) => setLuong(e.target.value)} />
          </label>
          <label>Ngày dự kiến nhận việc
            <input type="date" value={ngayNhan} onChange={(e) => setNgayNhan(e.target.value)} />
          </label>
        </div>
      )}
      {ketQua !== "du_phong" && (
        <label className="dong-chon">
          <input type="checkbox" checked={guiThu} onChange={(e) => setGuiThu(e.target.checked)} />
          <span>Gửi thư báo kết quả cho ứng viên. Thư không có điểm, lý do hay thứ hạng; bỏ chọn nếu muốn báo sau.</span>
        </label>
      )}
      <p className="chu-nhat nho">Điểm hồ sơ và điểm phỏng vấn trung bình được chụp vào quyết định để đối chiếu sau này.</p>
      <ThongBaoLoi loi={luu.error} />
      <button type="submit" className={`nut ${ketQua === "khong_trung_tuyen" ? "nut-nguy-hiem" : "nut-chinh"}`} disabled={luu.isPending}>
        {ketQua === "du_phong" ? "Đưa vào dự phòng" : dangDuPhong ? "Chốt quyết định" : "Ra quyết định"}
      </button>
    </form>
  );
}
