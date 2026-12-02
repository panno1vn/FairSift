/** Quản trị người dùng (giai đoạn 4 của kế hoạch đợt 2; UC-18): danh sách tài khoản, mời nhân viên, gán vai trò nội bộ
 * (phạm vi phòng ban, thời hạn), khoá / mở khoá, gửi lại thư. Ràng buộc (ba vai trò nội bộ, không tự gỡ quyền / tự khoá,
 * luôn còn một quản trị viên) nằm ở database — màn hình chỉ hiện lỗi database trả về. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { goi } from "../../api/client";
import type { GanVaiTro, NguoiDungQT, VaiTroNoiBo } from "../../api/kieu";
import { usePhongBan } from "../../api/truy_van";
import { DangTai, HopThoai, ThongBaoLoi } from "../../components/chung";
import { ngay } from "../../nhan";
import { usePhien } from "../../phien";

const TEN_VAI_TRO: Record<VaiTroNoiBo, string> = {
  tuyen_dung: "Chuyên viên tuyển dụng", truong_bo_phan: "Trưởng bộ phận", quan_tri: "Quản trị viên",
};
const TRANG_THAI: Record<NguoiDungQT["trang_thai"], [string, string]> = {
  cho_kich_hoat: ["Chờ kích hoạt", "nhan-vang"], dang_hoat_dong: ["Đang hoạt động", "nhan-xanh-la"],
  tam_khoa: ["Tạm khoá (sai mật khẩu)", "nhan-cam"], da_khoa: ["Đã khoá", "nhan-do"],
};
const KHOA_DS = ["quan-tri", "nguoi-dung"];

export default function NguoiDung() {
  const qc = useQueryClient();
  const { toi } = usePhien();
  const [q, setQ] = useState("");
  const [qTre, setQTre] = useState("");
  const [nhom, setNhom] = useState<"noi_bo" | "ung_vien" | "tat_ca">("noi_bo");
  const [moi, setMoi] = useState(false);
  const [sua, setSua] = useState<NguoiDungQT | null>(null);
  const [baoTin, setBaoTin] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setQTre(q.trim()), 250);
    return () => clearTimeout(t);
  }, [q]);
  const ds = useQuery({
    queryKey: [...KHOA_DS, nhom, qTre],
    queryFn: () => goi<NguoiDungQT[]>(`/quan-tri/nguoi-dung?nhom=${nhom}&q=${encodeURIComponent(qTre)}`),
  });
  const xong = (chu: string) => { setBaoTin(chu); qc.invalidateQueries({ queryKey: KHOA_DS }); };
  const khoa = useMutation({
    mutationFn: (x: { id: string; khoa: boolean }) => goi<{ trang_thai: string }>(`/quan-tri/nguoi-dung/${x.id}/khoa`, { body: { khoa: x.khoa } }),
    onSuccess: (_, x) => xong(x.khoa ? "Đã khoá tài khoản và đăng xuất mọi phiên." : "Đã mở khoá."),
  });
  const guiLai = useMutation({
    mutationFn: (id: string) => goi<{ loai_thu: string }>(`/quan-tri/nguoi-dung/${id}/gui-lai-thu`, { method: "POST" }),
    onSuccess: (r) => xong(r.loai_thu === "moi_nhan_vien" ? "Đã xếp thư mời mới (đường dẫn cũ hết hiệu lực)." : "Đã xếp thư đặt lại mật khẩu."),
  });

  return (
    <>
      <div className="dau-muc">
        <h1>Người dùng</h1>
        <button className="nut nut-chinh" onClick={() => setMoi(true)}>+ Mời nhân viên</button>
      </div>
      <div className="hang-nut">
        <input type="search" className="o-tim" placeholder="🔍 Tìm theo tên (không dấu) hoặc email" value={q}
               onChange={(e) => setQ(e.target.value)} />
        <select value={nhom} onChange={(e) => setNhom(e.target.value as typeof nhom)} aria-label="Nhóm tài khoản">
          <option value="noi_bo">Nhân viên</option>
          <option value="ung_vien">Ứng viên</option>
          <option value="tat_ca">Tất cả</option>
        </select>
      </div>
      {baoTin && <div className="hop-bao xanh nho">{baoTin}</div>}
      <ThongBaoLoi loi={ds.error ?? khoa.error ?? guiLai.error} />
      {ds.isPending ? <DangTai /> : (
        <table className="bang">
          <thead><tr><th>Họ tên</th><th>Email</th><th>Phòng ban</th><th>Vai trò (phạm vi, thời hạn)</th><th>Trạng thái</th>
            <th>Đăng nhập gần nhất</th><th /></tr></thead>
          <tbody>
            {ds.data?.map((n) => {
              const [tt, mau] = TRANG_THAI[n.trang_thai];
              const laToi = n.nguoi_dung_id === toi?.nguoi_dung_id;
              return (
                <tr key={n.nguoi_dung_id}>
                  <td>{n.ho_ten}{laToi && <span className="chu-nhat nho"> (bạn)</span>}</td>
                  <td className="chu-nhat">{n.email}</td>
                  <td>{n.ten_phong_ban ?? "—"}</td>
                  <td>
                    {n.la_ung_vien ? <span className="chu-nhat">Ứng viên</span> : n.vai_tro.length ? n.vai_tro.map((v) => (
                      <div key={v.ma_vai_tro} className={v.con_hieu_luc ? "" : "chu-nhat"}>
                        {v.ten_vai_tro} <span className="chu-nhat nho">
                          · {v.ten_pham_vi ?? "toàn hệ thống"}{v.hieu_luc_den ? ` · đến ${ngay(v.hieu_luc_den)}` : ""}
                          {!v.con_hieu_luc && " · hết hạn"}</span>
                      </div>
                    )) : <span className="chu-do">Chưa có vai trò</span>}
                  </td>
                  <td><span className={`nhan ${mau}`}>{tt}</span></td>
                  <td className="chu-nhat">{n.lan_dang_nhap_cuoi ? ngay(n.lan_dang_nhap_cuoi) : "—"}</td>
                  <td className="hang-nut">
                    {!n.la_ung_vien && <button className="nut-chu" onClick={() => setSua(n)}>Vai trò</button>}
                    {n.trang_thai !== "da_khoa" && n.nguon_tai_khoan !== "sso" && (
                      <button className="nut-chu" disabled={guiLai.isPending} onClick={() => guiLai.mutate(n.nguoi_dung_id)}>
                        {n.trang_thai === "cho_kich_hoat" && n.nguon_tai_khoan === "quan_tri_tao" ? "Gửi lại thư mời" : "Gửi thư đặt mật khẩu"}
                      </button>
                    )}
                    {!laToi && (n.trang_thai === "da_khoa"
                      ? <button className="nut-chu" onClick={() => khoa.mutate({ id: n.nguoi_dung_id, khoa: false })}>Mở khoá</button>
                      : <button className="nut-chu chu-do" onClick={() => window.confirm(`Khoá tài khoản ${n.ho_ten}? Mọi phiên đăng nhập bị thu hồi.`)
                          && khoa.mutate({ id: n.nguoi_dung_id, khoa: true })}>Khoá</button>)}
                  </td>
                </tr>
              );
            })}
            {ds.data?.length === 0 && <tr><td colSpan={7} className="o-trong">Không có tài khoản nào khớp.</td></tr>}
          </tbody>
        </table>
      )}
      <p className="chu-nhat nho">
        Đổi vai trò hoặc khoá thì người đó bị đăng xuất khỏi mọi thiết bị (phiên đang mở còn dùng được tối đa 15 phút).
        Tài khoản ứng viên không nhận vai trò nội bộ — nhân viên muốn ứng tuyển dùng tài khoản ứng viên riêng.
      </p>
      <HopThoai mo={moi} tieuDe="Mời nhân viên" onDong={() => setMoi(false)}>
        {moi && <FormMoi onXong={(email) => { setMoi(false); xong(`Đã mời ${email} — thư mời có đường dẫn đặt mật khẩu, hiệu lực 7 ngày.`); }} />}
      </HopThoai>
      <HopThoai mo={!!sua} tieuDe={sua ? `Vai trò của ${sua.ho_ten}` : ""} onDong={() => setSua(null)}>
        {sua && <FormVaiTro nd={sua} onXong={() => { setSua(null); xong("Đã lưu vai trò. Người đó cần đăng nhập lại."); }} />}
      </HopThoai>
    </>
  );
}

type DongVaiTro = { bat: boolean; pham_vi: string; han: string };
const RONG: Record<VaiTroNoiBo, DongVaiTro> = {
  tuyen_dung: { bat: false, pham_vi: "", han: "" },
  truong_bo_phan: { bat: false, pham_vi: "", han: "" },
  quan_tri: { bat: false, pham_vi: "", han: "" },
};

/** Ba dòng cố định — mỗi vai trò nội bộ gán tối đa một lần (khoá chính nguoi_dung_id + vai_tro_id). */
function ChonVaiTro({ gia_tri, onDoi }: { gia_tri: Record<VaiTroNoiBo, DongVaiTro>; onDoi: (v: Record<VaiTroNoiBo, DongVaiTro>) => void }) {
  const pb = usePhongBan();
  return (
    <table className="bang nho">
      <thead><tr><th>Vai trò</th><th>Phạm vi</th><th>Hiệu lực đến</th></tr></thead>
      <tbody>
        {(Object.keys(TEN_VAI_TRO) as VaiTroNoiBo[]).map((m) => {
          const d = gia_tri[m];
          const doi = (x: Partial<DongVaiTro>) => onDoi({ ...gia_tri, [m]: { ...d, ...x } });
          return (
            <tr key={m}>
              <td><label className="dong-chon"><input type="checkbox" checked={d.bat} onChange={(e) => doi({ bat: e.target.checked })} />
                <span>{TEN_VAI_TRO[m]}</span></label></td>
              <td>
                <select disabled={!d.bat} value={d.pham_vi} onChange={(e) => doi({ pham_vi: e.target.value })} aria-label={`Phạm vi ${TEN_VAI_TRO[m]}`}>
                  <option value="">Toàn hệ thống</option>
                  {pb.data?.map((p) => <option key={p.phong_ban_id} value={p.phong_ban_id}>{p.ten_phong_ban}</option>)}
                </select>
              </td>
              <td><input type="date" disabled={!d.bat} value={d.han} onChange={(e) => doi({ han: e.target.value })}
                         aria-label={`Hạn ${TEN_VAI_TRO[m]}`} /></td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function thanhDanhSach(v: Record<VaiTroNoiBo, DongVaiTro>): GanVaiTro[] {
  return (Object.keys(v) as VaiTroNoiBo[]).filter((m) => v[m].bat).map((m) => ({
    ma_vai_tro: m, pham_vi_phong_ban_id: v[m].pham_vi || null,
    // Hết ngày đã chọn theo giờ Việt Nam.
    hieu_luc_den: v[m].han ? `${v[m].han}T23:59:59+07:00` : null,
  }));
}

function FormMoi({ onXong }: { onXong: (email: string) => void }) {
  const pb = usePhongBan();
  const [hoTen, setHoTen] = useState("");
  const [email, setEmail] = useState("");
  const [phongBan, setPhongBan] = useState("");
  const [vaiTro, setVaiTro] = useState({ ...RONG, tuyen_dung: { bat: true, pham_vi: "", han: "" } });
  const gui = useMutation({
    mutationFn: () => goi("/quan-tri/nguoi-dung", { body: {
      ho_ten: hoTen.trim(), email: email.trim(), phong_ban_id: phongBan || null, vai_tro: thanhDanhSach(vaiTro) } }),
    onSuccess: () => onXong(email.trim()),
  });
  return (
    <form onSubmit={(e) => { e.preventDefault(); gui.mutate(); }}>
      <label>Họ và tên <input required maxLength={200} value={hoTen} onChange={(e) => setHoTen(e.target.value)} /></label>
      <label>Email công việc <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
      <label>Phòng ban trực thuộc
        <select value={phongBan} onChange={(e) => {
          setPhongBan(e.target.value);
          // Gợi ý: phạm vi của vai trò đang bật theo phòng ban vừa chọn (đổi được).
          setVaiTro(Object.fromEntries(Object.entries(vaiTro).map(([k, d]) => [k, d.bat && !d.pham_vi ? { ...d, pham_vi: e.target.value } : d])) as typeof vaiTro);
        }}>
          <option value="">(chưa chọn)</option>
          {pb.data?.map((p) => <option key={p.phong_ban_id} value={p.phong_ban_id}>{p.ten_phong_ban}</option>)}
        </select>
      </label>
      <ChonVaiTro gia_tri={vaiTro} onDoi={setVaiTro} />
      <p className="chu-nhat nho">Hệ thống gửi thư mời có đường dẫn đặt mật khẩu (7 ngày). Tài khoản ở trạng thái chờ kích hoạt tới khi người đó đặt mật khẩu.</p>
      <ThongBaoLoi loi={gui.error} />
      <div className="hang-nut">
        <button type="submit" className="nut nut-chinh" disabled={gui.isPending || !thanhDanhSach(vaiTro).length}>Gửi thư mời</button>
      </div>
    </form>
  );
}

function FormVaiTro({ nd, onXong }: { nd: NguoiDungQT; onXong: () => void }) {
  const [vaiTro, setVaiTro] = useState(() => {
    const v = structuredClone(RONG);
    for (const x of nd.vai_tro) v[x.ma_vai_tro] = { bat: true, pham_vi: x.pham_vi_phong_ban_id ?? "", han: x.hieu_luc_den?.slice(0, 10) ?? "" };
    return v;
  });
  const luu = useMutation({
    mutationFn: () => goi(`/quan-tri/nguoi-dung/${nd.nguoi_dung_id}/vai-tro`, { method: "PUT", body: thanhDanhSach(vaiTro) }),
    onSuccess: onXong,
  });
  return (
    <form onSubmit={(e) => { e.preventDefault(); luu.mutate(); }}>
      <ChonVaiTro gia_tri={vaiTro} onDoi={setVaiTro} />
      <p className="chu-nhat nho">Bỏ hết vai trò = người đó vẫn đăng nhập được nhưng không vào màn hình nội bộ nào. Muốn chặn hẳn thì khoá tài khoản.</p>
      <ThongBaoLoi loi={luu.error} />
      <div className="hang-nut"><button type="submit" className="nut nut-chinh" disabled={luu.isPending}>Lưu vai trò</button></div>
    </form>
  );
}
