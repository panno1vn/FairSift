/** Quản trị danh mục (giai đoạn 4 của kế hoạch đợt 2): phòng ban (UC-18), kỹ năng chuyên viên đề xuất (UC-19), danh mục
 * kỹ năng đã duyệt — tên chuẩn, nhóm, từ đồng nghĩa (0017), tham số (UC-20). */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { goi } from "../../api/client";
import type { KyNangDanhMuc, KyNangDeXuat, KyNangQT, NhomKyNangQT, PhongBanQT } from "../../api/kieu";
import { DangTai, ThongBaoLoi } from "../../components/chung";
import { ngay } from "../../nhan";

export function PhongBan() {
  const qc = useQueryClient();
  const ds = useQuery({ queryKey: ["quan-tri", "phong-ban"], queryFn: () => goi<PhongBanQT[]>("/quan-tri/phong-ban") });
  const [ma, setMa] = useState("");
  const [ten, setTen] = useState("");
  const lamMoi = () => {
    qc.invalidateQueries({ queryKey: ["quan-tri", "phong-ban"] });
    qc.invalidateQueries({ queryKey: ["danh-muc", "phong-ban"] });
  };
  const them = useMutation({
    mutationFn: () => goi("/quan-tri/phong-ban", { body: { ma_phong_ban: ma.trim().toUpperCase(), ten_phong_ban: ten.trim() } }),
    onSuccess: () => { setMa(""); setTen(""); lamMoi(); },
  });
  const doi = useMutation({
    mutationFn: (p: PhongBanQT) => goi(`/quan-tri/phong-ban/${p.phong_ban_id}`, { method: "PATCH", body: { dang_hoat_dong: !p.dang_hoat_dong } }),
    onSuccess: lamMoi,
  });
  return (
    <>
      <h1>Phòng ban</h1>
      <p className="chu-nhat">Phòng ban là phạm vi của vai trò: chuyên viên, trưởng bộ phận chỉ thấy tin và hồ sơ của phòng ban mình. Không
        xoá phòng ban (tin, đơn đã trỏ tới) — chỉ ngừng: không chọn được cho tin hay vai trò mới.</p>
      <form className="hang-nut" onSubmit={(e) => { e.preventDefault(); them.mutate(); }}>
        <input required placeholder="Mã (VD: KE_TOAN)" maxLength={30} pattern="[A-Za-z0-9_]+" value={ma} onChange={(e) => setMa(e.target.value)} />
        <input required placeholder="Tên phòng ban" maxLength={200} value={ten} onChange={(e) => setTen(e.target.value)} />
        <button type="submit" className="nut nut-chinh" disabled={them.isPending}>+ Thêm phòng ban</button>
      </form>
      <ThongBaoLoi loi={ds.error ?? them.error ?? doi.error} />
      {ds.isPending ? <DangTai /> : (
        <table className="bang">
          <thead><tr><th>Mã</th><th>Tên</th><th>Nhân viên</th><th>Tin tuyển dụng</th><th>Trạng thái</th><th /></tr></thead>
          <tbody>
            {ds.data?.map((p) => (
              <tr key={p.phong_ban_id} className={p.dang_hoat_dong ? "" : "chu-nhat"}>
                <td>{p.ma_phong_ban}</td><td>{p.ten_phong_ban}</td>
                <td className="so">{p.so_nhan_vien}</td><td className="so">{p.so_tin}</td>
                <td>{p.dang_hoat_dong ? "Đang dùng" : "Đã ngừng"}</td>
                <td><button className="nut-chu" disabled={doi.isPending} onClick={() => doi.mutate(p)}>{p.dang_hoat_dong ? "Ngừng" : "Dùng lại"}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

export function KyNangDeXuatTrang() {
  const qc = useQueryClient();
  const ds = useQuery({ queryKey: ["quan-tri", "ky-nang-de-xuat"], queryFn: () => goi<KyNangDeXuat[]>("/quan-tri/ky-nang-de-xuat") });
  const nhom = useQuery({ queryKey: ["quan-tri", "nhom-ky-nang"], queryFn: () => goi<{ nhom_id: string; ten_nhom: string }[]>("/quan-tri/nhom-ky-nang") });
  const [baoTin, setBaoTin] = useState("");
  const xuLy = useMutation({
    mutationFn: (x: { id: string; hanh_dong: "duyet" | "tu_choi" | "gop"; nhom_id?: string | null; vao_ky_nang_id?: string }) =>
      goi(`/quan-tri/ky-nang/${x.id}/duyet`, { body: { hanh_dong: x.hanh_dong, nhom_id: x.nhom_id ?? null, vao_ky_nang_id: x.vao_ky_nang_id ?? null } }),
    onSuccess: (_, x) => {
      setBaoTin({ duyet: "Đã duyệt — dùng được ở tiêu chí ngay; bộ đọc CV nhận ra từ lần nạp từ điển sau.",
                  tu_choi: "Đã từ chối.", gop: "Đã gộp thành từ đồng nghĩa." }[x.hanh_dong]);
      qc.invalidateQueries({ queryKey: ["quan-tri", "ky-nang-de-xuat"] });
      qc.invalidateQueries({ queryKey: ["danh-muc", "ky-nang"] });
    },
  });
  return (
    <>
      <h1>Kỹ năng đề xuất</h1>
      <p className="chu-nhat">Chuyên viên đề xuất khi không tìm thấy kỹ năng trong danh mục. Kỹ năng chưa duyệt không khai tiêu chí được và bộ
        đọc CV chưa nhận ra. Trùng ý với kỹ năng có sẵn (cách viết khác) thì <b>gộp</b> thành từ đồng nghĩa thay vì duyệt thành kỹ
        năng mới — tránh hai tên cho một kỹ năng.</p>
      {baoTin && <div className="hop-bao xanh nho">{baoTin}</div>}
      <ThongBaoLoi loi={ds.error ?? xuLy.error} />
      {ds.isPending ? <DangTai /> : ds.data?.length ? ds.data.map((k) => (
        <DongDeXuat key={k.ky_nang_id} k={k} nhom={nhom.data ?? []} dangGui={xuLy.isPending}
                    onXuLy={(x) => xuLy.mutate({ id: k.ky_nang_id, ...x })} />
      )) : <p className="o-trong">Không có kỹ năng nào chờ duyệt. ✓</p>}
    </>
  );
}

function DongDeXuat({ k, nhom, dangGui, onXuLy }: {
  k: KyNangDeXuat; nhom: { nhom_id: string; ten_nhom: string }[]; dangGui: boolean;
  onXuLy: (x: { hanh_dong: "duyet" | "tu_choi" | "gop"; nhom_id?: string | null; vao_ky_nang_id?: string }) => void;
}) {
  const [chonNhom, setChonNhom] = useState("");
  const [q, setQ] = useState("");
  const tim = useQuery({
    queryKey: ["danh-muc", "ky-nang", q.trim()],
    queryFn: () => goi<KyNangDanhMuc[]>(`/danh-muc/ky-nang?q=${encodeURIComponent(q.trim())}&gioi_han=8`),
    enabled: q.trim().length > 0,
  });
  const goiY = q.trim() ? tim.data ?? [] : k.gan_giong;
  return (
    <div className="the">
      <h3>{k.ten_chuan}</h3>
      <p className="chu-nhat nho">Đề xuất bởi {k.nguoi_de_xuat ?? "—"} ngày {ngay(k.ngay_tao)}{k.mo_ta ? ` — “${k.mo_ta}”` : ""}</p>
      <div className="hang-nut">
        <select value={chonNhom} onChange={(e) => setChonNhom(e.target.value)} aria-label="Nhóm kỹ năng">
          <option value="">(không nhóm)</option>
          {nhom.map((n) => <option key={n.nhom_id} value={n.nhom_id}>{n.ten_nhom}</option>)}
        </select>
        <button className="nut nut-chinh" disabled={dangGui} onClick={() => onXuLy({ hanh_dong: "duyet", nhom_id: chonNhom || null })}>Duyệt thành kỹ năng mới</button>
        <button className="nut nut-nguy-hiem" disabled={dangGui} onClick={() => onXuLy({ hanh_dong: "tu_choi" })}>Từ chối</button>
      </div>
      <div>
        <b>Hoặc gộp vào kỹ năng có sẵn:</b>{" "}
        <input type="search" className="o-tim" placeholder="🔍 Tìm kỹ năng có sẵn…" value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="goi-y">
          {goiY.map((g) => (
            <button key={g.ky_nang_id} type="button" className="the-goi-y" disabled={dangGui}
                    onClick={() => window.confirm(`Gộp “${k.ten_chuan}” thành cách viết khác của “${g.ten_chuan}”?`)
                      && onXuLy({ hanh_dong: "gop", vao_ky_nang_id: g.ky_nang_id })}>
              → {g.ten_chuan}
            </button>
          ))}
          {!goiY.length && <span className="chu-nhat nho">{q.trim() ? "Không tìm thấy." : "Không có kỹ năng gần giống."}</span>}
        </div>
      </div>
    </div>
  );
}

/** Danh mục kỹ năng đã duyệt (0017): là từ điển của bộ đọc CV. Một chuỗi chỉ thuộc một kỹ năng (API trả 409 nếu trùng). */
export function DanhMucKyNang() {
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [locNhom, setLocNhom] = useState("");
  const [trangThai, setTrangThai] = useState<"dang_dung" | "ngung" | "tat_ca">("dang_dung");
  const [baoTin, setBaoTin] = useState("");
  const thamSo = new URLSearchParams({ q: q.trim(), trang_thai: trangThai, gioi_han: "100", ...(locNhom ? { nhom_id: locNhom } : {}) });
  const ds = useQuery({
    queryKey: ["quan-tri", "ky-nang", thamSo.toString()],
    queryFn: () => goi<{ tong: number; ky_nang: KyNangQT[]; ghi_chu: string }>(`/quan-tri/ky-nang?${thamSo}`),
  });
  const nhom = useQuery({ queryKey: ["quan-tri", "nhom-ky-nang"], queryFn: () => goi<NhomKyNangQT[]>("/quan-tri/nhom-ky-nang") });
  const lamMoi = (tin?: string) => {
    if (tin) setBaoTin(tin);
    qc.invalidateQueries({ queryKey: ["quan-tri", "ky-nang"] });
    qc.invalidateQueries({ queryKey: ["quan-tri", "nhom-ky-nang"] });
    qc.invalidateQueries({ queryKey: ["danh-muc", "ky-nang"] });
  };
  const [tenMoi, setTenMoi] = useState("");
  const [nhomMoi, setNhomMoi] = useState("");
  const them = useMutation({
    mutationFn: () => goi<KyNangQT>("/quan-tri/ky-nang", { body: { ten_chuan: tenMoi.trim(), nhom_id: nhomMoi || null } }),
    onSuccess: (k) => { setTenMoi(""); lamMoi(`Đã thêm “${k.ten_chuan}”.`); },
  });
  return (
    <>
      <h1>Danh mục kỹ năng</h1>
      <p className="chu-nhat">Đây là từ điển của bộ đọc CV và danh sách để khai tiêu chí. Mỗi cách viết (so không dấu, không phân biệt
        hoa thường) chỉ thuộc <b>một</b> kỹ năng. {ds.data?.ghi_chu} Kỹ năng đã dùng ở tiêu chí thì không xoá — chỉ ngừng dùng.</p>
      {baoTin && <div className="hop-bao xanh nho">{baoTin}</div>}
      <ThongBaoLoi loi={ds.error ?? them.error} />
      <div className="thanh-loc">
        <input type="search" placeholder="🔍 Tìm theo tên hoặc từ đồng nghĩa…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Lọc nhóm" value={locNhom} onChange={(e) => setLocNhom(e.target.value)}>
          <option value="">Mọi nhóm</option>
          {nhom.data?.map((n) => <option key={n.nhom_id} value={n.nhom_id}>{n.ten_nhom}</option>)}
        </select>
        <select aria-label="Lọc trạng thái" value={trangThai} onChange={(e) => setTrangThai(e.target.value as typeof trangThai)}>
          <option value="dang_dung">Đang dùng</option><option value="ngung">Đã ngừng</option><option value="tat_ca">Tất cả</option>
        </select>
      </div>
      <form className="hang-nut" onSubmit={(e) => { e.preventDefault(); them.mutate(); }}>
        <input required placeholder="Tên chuẩn kỹ năng mới" maxLength={100} value={tenMoi} onChange={(e) => setTenMoi(e.target.value)} />
        <select aria-label="Nhóm của kỹ năng mới" value={nhomMoi} onChange={(e) => setNhomMoi(e.target.value)}>
          <option value="">(không nhóm)</option>
          {nhom.data?.map((n) => <option key={n.nhom_id} value={n.nhom_id}>{n.ten_nhom}</option>)}
        </select>
        <button type="submit" className="nut nut-chinh" disabled={them.isPending}>+ Thêm kỹ năng</button>
      </form>
      {ds.isPending ? <DangTai /> : (
        <>
          <p className="chu-nhat nho">{ds.data?.tong} kỹ năng{(ds.data?.tong ?? 0) > (ds.data?.ky_nang.length ?? 0)
            ? ` — hiện ${ds.data?.ky_nang.length} đầu tiên, gõ để tìm` : ""}.</p>
          <table className="bang bang-ky-nang">
            <thead><tr><th>Tên chuẩn</th><th>Nhóm</th><th>Từ đồng nghĩa (cách viết khác)</th><th>Tiêu chí</th><th /></tr></thead>
            <tbody>
              {ds.data?.ky_nang.map((k) => <DongKyNang key={k.ky_nang_id} k={k} nhom={nhom.data ?? []} onXong={lamMoi} />)}
            </tbody>
          </table>
          {!ds.data?.ky_nang.length && <p className="o-trong">Không có kỹ năng nào khớp.</p>}
        </>
      )}
      <NhomKyNang ds={nhom.data ?? []} onXong={lamMoi} />
    </>
  );
}

function DongKyNang({ k, nhom, onXong }: { k: KyNangQT; nhom: NhomKyNangQT[]; onXong: (tin?: string) => void }) {
  const [sua, setSua] = useState(false);
  const [ten, setTen] = useState(k.ten_chuan);
  const [tdn, setTdn] = useState("");
  const doi = useMutation({
    mutationFn: (body: Record<string, unknown>) => goi<KyNangQT>(`/quan-tri/ky-nang/${k.ky_nang_id}`, { method: "PATCH", body }),
    onSuccess: () => { setSua(false); onXong(); },
  });
  const themTdn = useMutation({
    mutationFn: () => goi(`/quan-tri/ky-nang/${k.ky_nang_id}/tu-dong-nghia`, { body: { tu_dong_nghia: tdn.trim() } }),
    onSuccess: () => { setTdn(""); onXong(); },
  });
  const xoaTdn = useMutation({
    mutationFn: (id: string) => goi(`/quan-tri/tu-dong-nghia/${id}`, { method: "DELETE" }),
    onSuccess: () => onXong(),
  });
  const loi = doi.error ?? themTdn.error ?? xoaTdn.error;
  return (
    <tr className={k.dang_hoat_dong ? "" : "chu-nhat"}>
      <td>
        {sua ? (
          <form className="hang-nut" onSubmit={(e) => { e.preventDefault(); doi.mutate({ ten_chuan: ten.trim() }); }}>
            <input aria-label="Tên chuẩn" required maxLength={100} value={ten} onChange={(e) => setTen(e.target.value)} />
            <button type="submit" className="nut-chu" disabled={doi.isPending}>Lưu</button>
            <button type="button" className="nut-chu" onClick={() => { setSua(false); setTen(k.ten_chuan); }}>Huỷ</button>
          </form>
        ) : <><b>{k.ten_chuan}</b>{!k.dang_hoat_dong && <span className="nhan-sua">đã ngừng</span>}</>}
        {loi ? <ThongBaoLoi loi={loi} /> : null}
      </td>
      <td>
        <select aria-label={`Nhóm của ${k.ten_chuan}`} value={k.nhom_id ?? ""} disabled={doi.isPending}
                onChange={(e) => doi.mutate({ nhom_id: e.target.value || null })}>
          <option value="">(không nhóm)</option>
          {nhom.map((n) => <option key={n.nhom_id} value={n.nhom_id}>{n.ten_nhom}</option>)}
        </select>
      </td>
      <td>
        <div className="ds-chip">
          {k.tu_dong_nghia.map((t) => (
            <span key={t.tu_dong_nghia_id} className="chip" title={`Nguồn: ${t.nguon}`}>
              {t.tu_dong_nghia}
              <button type="button" className="nut-x" aria-label={`Xoá ${t.tu_dong_nghia}`} disabled={xoaTdn.isPending}
                      onClick={() => window.confirm(`Xoá cách viết “${t.tu_dong_nghia}” khỏi “${k.ten_chuan}”? CV viết như vậy sẽ không còn được nhận ra là kỹ năng này.`)
                        && xoaTdn.mutate(t.tu_dong_nghia_id)}>×</button>
            </span>
          ))}
          <form onSubmit={(e) => { e.preventDefault(); if (tdn.trim()) themTdn.mutate(); }}>
            <input className="o-tdn" aria-label={`Thêm từ đồng nghĩa cho ${k.ten_chuan}`} placeholder="+ cách viết khác" maxLength={100}
                   value={tdn} onChange={(e) => setTdn(e.target.value)} />
          </form>
        </div>
      </td>
      <td className="so">{k.so_tieu_chi}</td>
      <td className="thao-tac">
        {!sua && <button className="nut-chu" onClick={() => setSua(true)}>Đổi tên</button>}
        <button className="nut-chu" disabled={doi.isPending}
                onClick={() => (k.dang_hoat_dong
                  ? window.confirm(`Ngừng dùng “${k.ten_chuan}”? Không khai tiêu chí mới được và bộ đọc CV thôi nhận ra kỹ năng này (tiêu chí đã có giữ nguyên).`)
                  : true) && doi.mutate({ dang_hoat_dong: !k.dang_hoat_dong })}>
          {k.dang_hoat_dong ? "Ngừng dùng" : "Dùng lại"}
        </button>
      </td>
    </tr>
  );
}

function NhomKyNang({ ds, onXong }: { ds: NhomKyNangQT[]; onXong: (tin?: string) => void }) {
  const [ma, setMa] = useState("");
  const [ten, setTen] = useState("");
  const them = useMutation({
    mutationFn: () => goi("/quan-tri/nhom-ky-nang", { body: { ma_nhom: ma.trim().toLowerCase(), ten_nhom: ten.trim(), thu_tu_hien_thi: (ds.length + 1) * 10 } }),
    onSuccess: () => { setMa(""); setTen(""); onXong("Đã thêm nhóm."); },
  });
  const doiTen = useMutation({
    mutationFn: (x: { id: string; ten: string }) => goi(`/quan-tri/nhom-ky-nang/${x.id}`, { method: "PATCH", body: { ten_nhom: x.ten } }),
    onSuccess: () => onXong(),
  });
  const xoa = useMutation({
    mutationFn: (id: string) => goi(`/quan-tri/nhom-ky-nang/${id}`, { method: "DELETE" }),
    onSuccess: () => onXong("Đã xoá nhóm."),
  });
  return (
    <>
      <h3>Nhóm kỹ năng</h3>
      <p className="chu-nhat nho">Nhóm chỉ để sắp xếp khi khai tiêu chí và xem danh mục — không ảnh hưởng điểm. Xoá được nhóm không còn kỹ năng.</p>
      <ThongBaoLoi loi={them.error ?? doiTen.error ?? xoa.error} />
      <table className="bang">
        <thead><tr><th>Mã</th><th>Tên nhóm</th><th>Kỹ năng</th><th /></tr></thead>
        <tbody>
          {ds.map((n) => (
            <tr key={n.nhom_id}>
              <td><code>{n.ma_nhom}</code></td>
              <td>{n.ten_nhom}</td>
              <td className="so">{n.so_ky_nang}</td>
              <td className="thao-tac">
                <button className="nut-chu" onClick={() => { const t = window.prompt("Tên nhóm mới", n.ten_nhom); if (t?.trim()) doiTen.mutate({ id: n.nhom_id, ten: t.trim() }); }}>Đổi tên</button>
                {n.so_ky_nang === 0 && <button className="nut-chu" disabled={xoa.isPending}
                  onClick={() => window.confirm(`Xoá nhóm “${n.ten_nhom}”?`) && xoa.mutate(n.nhom_id)}>Xoá</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <form className="hang-nut" onSubmit={(e) => { e.preventDefault(); them.mutate(); }}>
        <input required placeholder="Mã (vd: du_lieu_lon)" maxLength={40} pattern="[a-z0-9_]+" value={ma} onChange={(e) => setMa(e.target.value)} />
        <input required placeholder="Tên nhóm" maxLength={100} value={ten} onChange={(e) => setTen(e.target.value)} />
        <button type="submit" className="nut" disabled={them.isPending}>+ Thêm nhóm</button>
      </form>
    </>
  );
}

interface ThamSoQT {
  ma_tham_so: string;
  nhom: string;
  mo_ta: string;
  gia_tri: unknown;
  trang_thai: "sua_duoc" | "co_dinh" | "khong_dung";
  ly_do: string | null;
  anh_huong: string | null;
  gioi_han: string | null;
  nguoi_sua: string | null;
  ngay_cap_nhat: string | null;
}

/** Tham số hệ thống (UC-20). Chỉ sửa được tham số hệ thống thật sự đọc; tham số cố định hiện kèm lý do. */
export function ThamSo() {
  const qc = useQueryClient();
  const ds = useQuery({
    queryKey: ["quan-tri", "tham-so"],
    queryFn: () => goi<{ tham_so: ThamSoQT[]; luu_tru: { sap_het_han_30_ngay: number; da_an_danh: number } }>("/quan-tri/tham-so"),
  });
  const [baoTin, setBaoTin] = useState("");
  const luu = useMutation({
    mutationFn: (x: { ma: string; gia_tri: unknown }) => goi(`/quan-tri/tham-so/${x.ma}`, { method: "PUT", body: { gia_tri: x.gia_tri } }),
    onSuccess: () => { setBaoTin("Đã lưu."); qc.invalidateQueries({ queryKey: ["quan-tri", "tham-so"] }); qc.invalidateQueries({ queryKey: ["vi-tri"] }); },
  });
  if (ds.isPending) return <DangTai />;
  if (ds.error) return <ThongBaoLoi loi={ds.error} />;
  const { tham_so, luu_tru } = ds.data;
  const nhom = (tt: ThamSoQT["trang_thai"]) => tham_so.filter((t) => t.trang_thai === tt);
  return (
    <>
      <h1>Tham số hệ thống</h1>
      <p className="chu-nhat">
        Lưu trữ hồ sơ (Luật Bảo vệ dữ liệu cá nhân 2025): <b>{luu_tru.sap_het_han_30_ngay}</b> hồ sơ hết hạn trong 30 ngày tới,{" "}
        <b>{luu_tru.da_an_danh}</b> hồ sơ đã ẩn danh. Hệ thống dọn mỗi ngày một lần.
      </p>
      {baoTin && <div className="hop-bao xanh nho">{baoTin}</div>}
      <ThongBaoLoi loi={luu.error} />
      <h3>Sửa được</h3>
      {nhom("sua_duoc").map((t) => <DongThamSo key={t.ma_tham_so} t={t} dangGui={luu.isPending}
                                              onLuu={(gia_tri) => luu.mutate({ ma: t.ma_tham_so, gia_tri })} />)}
      <h3>Cố định</h3>
      <table className="bang">
        <thead><tr><th>Tham số</th><th>Giá trị</th><th>Vì sao không sửa ở đây</th></tr></thead>
        <tbody>
          {nhom("co_dinh").map((t) => (
            <tr key={t.ma_tham_so}><td>{t.mo_ta}<div className="chu-nhat nho">{t.ma_tham_so}</div></td>
              <td><code>{JSON.stringify(t.gia_tri)}</code></td><td className="chu-nhat">{t.ly_do}</td></tr>
          ))}
        </tbody>
      </table>
      {nhom("khong_dung").length > 0 && (
        <>
          <h3>Không có tác dụng</h3>
          <p className="chu-nhat nho">Các dòng này có trong cơ sở dữ liệu (dữ liệu mẫu) nhưng không thành phần nào đọc.</p>
          <ul className="chu-nhat">{nhom("khong_dung").map((t) => <li key={t.ma_tham_so}><code>{t.ma_tham_so}</code> — {t.mo_ta}</li>)}</ul>
        </>
      )}
    </>
  );
}

function DongThamSo({ t, dangGui, onLuu }: { t: ThamSoQT; dangGui: boolean; onLuu: (v: unknown) => void }) {
  const doiTuong = typeof t.gia_tri === "object" && t.gia_tri !== null;
  const [gt, setGt] = useState<Record<string, string>>(() =>
    doiTuong ? Object.fromEntries(Object.entries(t.gia_tri as Record<string, number>).map(([k, v]) => [k, String(v)]))
             : { "": String(t.gia_tri) });
  const nhanKhoa: Record<string, string> = { phu_hop: "Phù hợp từ", rat_phu_hop: "Rất phù hợp từ", "": "Giá trị" };
  const thanhSo = (x: string) => Number(x.replace(",", "."));
  return (
    <form className="the" onSubmit={(e) => {
      e.preventDefault();
      onLuu(doiTuong ? Object.fromEntries(Object.entries(gt).map(([k, v]) => [k, thanhSo(v)])) : thanhSo(gt[""]));
    }}>
      <b>{t.mo_ta}</b> <span className="chu-nhat nho">({t.ma_tham_so})</span>
      <div className="hang-nut">
        {Object.entries(gt).map(([k, v]) => (
          <label key={k}>{nhanKhoa[k] ?? k} <input className="o-so" inputMode="decimal" value={v}
                 onChange={(e) => setGt({ ...gt, [k]: e.target.value })} /></label>
        ))}
        <button type="submit" className="nut nut-chinh" disabled={dangGui}>Lưu</button>
      </div>
      <p className="chu-nhat nho">Giới hạn: {t.gioi_han}. {t.anh_huong}
        {t.nguoi_sua && ` Sửa lần cuối bởi ${t.nguoi_sua}${t.ngay_cap_nhat ? ` ngày ${ngay(t.ngay_cap_nhat)}` : ""}.`}</p>
    </form>
  );
}
