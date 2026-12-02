/** Chi tiết một tin trên trang tuyển dụng công khai — đích của link đăng ở TopCV, LinkedIn… (?nguon=…). */
import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";

import { goi } from "../../api/client";
import type { TinCongKhai } from "../../api/kieu";
import { DangTai, DuongDan, ThongBaoLoi } from "../../components/chung";
import { docNguon } from "../../nguon";
import { luong, ngay } from "../../nhan";
import { usePhien } from "../../phien";
import TieuChiCongKhai from "./TieuChiCongKhai";

export function useTinCongKhai(ma: string) {
  return useQuery({
    queryKey: ["cong-khai", "tin", ma],
    queryFn: () => goi<TinCongKhai>(`/cong-khai/viec-lam/${encodeURIComponent(ma)}`, { khongXacThuc: true }),
    enabled: !!ma,
  });
}

function NutUngTuyen({ ma }: { ma: string }) {
  const { toi } = usePhien();
  const dich = `/viec-lam/${encodeURIComponent(ma)}/ung-tuyen`;
  if (!toi) {
    return (
      <div className="hang-nut">
        <Link className="nut nut-chinh" to="/dang-nhap" state={{ tu: dich }}>Ứng tuyển</Link>
        <span className="chu-nhat nho">Cần đăng nhập hoặc <Link to="/dang-ky" state={{ tu: dich }}>tạo tài khoản</Link> để nộp hồ sơ.</span>
      </div>
    );
  }
  if (toi.vai_tro !== "dis_ung_vien") {
    return <span className="chu-nhat">Đăng nhập bằng tài khoản ứng viên để nộp hồ sơ.</span>;
  }
  return <Link className="nut nut-chinh" to={dich}>Ứng tuyển</Link>;
}

/** Ứng tuyển nhanh (giai đoạn 2): không cần tạo tài khoản trước — họ tên, email, CV, đồng ý xử lý dữ liệu; hồ sơ chỉ
 * được nộp khi người nhận bấm đường dẫn trong thư. API luôn trả cùng một câu, dù email đã có tài khoản hay chưa. */
function UngTuyenNhanh({ ma }: { ma: string }) {
  const [hoTen, setHoTen] = useState("");
  const [email, setEmail] = useState("");
  const [sdt, setSdt] = useState("");
  const [tep, setTep] = useState<File | null>(null);
  const [dongY, setDongY] = useState(false);
  const [xong, setXong] = useState<string | null>(null);
  const [loi, setLoi] = useState<unknown>(null);
  const [dangGui, setDangGui] = useState(false);

  async function gui(e: FormEvent) {
    e.preventDefault();
    if (!tep) return;
    setLoi(null);
    setDangGui(true);
    try {
      const r = await goi<{ thong_diep: string }>(`/cong-khai/viec-lam/${encodeURIComponent(ma)}/ung-tuyen-nhanh`, {
        tep: { ten: tep.name, duLieu: tep }, khongXacThuc: true,
        truong: { ho_ten: hoTen.trim(), email: email.trim(), so_dien_thoai: sdt.trim(),
                  nguon: docNguon() ?? "trang_cong_ty", dong_y_xu_ly_dlcn: String(dongY) },
      });
      setXong(r.thong_diep);
    } catch (x) {
      setLoi(x);
    } finally {
      setDangGui(false);
    }
  }

  if (xong) return <div className="the"><h3>Ứng tuyển nhanh</h3><div className="hop-bao xanh">{xong}</div></div>;
  return (
    <form className="the bieu-mau-nhanh" onSubmit={gui}>
      <h3>Ứng tuyển nhanh — không cần tạo tài khoản trước</h3>
      <p className="chu-nhat nho">
        Gửi CV ngay; hệ thống gửi thư tới email của bạn, bấm đường dẫn trong thư để xác nhận và đặt mật khẩu theo dõi hồ sơ.
      </p>
      <label>Họ và tên
        <input required minLength={2} maxLength={150} autoComplete="name" value={hoTen} onChange={(e) => setHoTen(e.target.value)} />
      </label>
      <label>Email
        <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      </label>
      <label>Số điện thoại (không bắt buộc)
        <input type="tel" maxLength={20} autoComplete="tel" value={sdt} onChange={(e) => setSdt(e.target.value)} />
      </label>
      <label>CV (PDF, DOCX, JPG, PNG; tối đa 5 MB)
        <input type="file" required accept=".pdf,.docx,.jpg,.jpeg,.png" onChange={(e) => setTep(e.target.files?.[0] ?? null)} />
      </label>
      <label className="dong-chon">
        <input type="checkbox" checked={dongY} onChange={(e) => setDongY(e.target.checked)} required />
        <span>
          Tôi đồng ý để đơn vị tuyển dụng xử lý dữ liệu cá nhân trong CV cho mục đích tuyển dụng (Luật Bảo vệ dữ liệu cá
          nhân 2025). Hệ thống chấm điểm để gợi ý thứ tự xem hồ sơ, không tự loại hồ sơ nào; họ tên, ngày sinh, giới tính
          và ảnh <b>không</b> được dùng khi chấm.
        </span>
      </label>
      <ThongBaoLoi loi={loi} />
      <button type="submit" className="nut nut-chinh" disabled={dangGui || !dongY || !tep}>
        {dangGui ? "Đang gửi…" : "Gửi hồ sơ"}
      </button>
    </form>
  );
}

export default function ChiTietViecLam() {
  const { ma = "" } = useParams();
  const { toi } = usePhien();
  const tin = useTinCongKhai(ma);
  if (tin.isPending) return <DangTai />;
  if (tin.error) {
    return (
      <>
        <ThongBaoLoi loi={tin.error} />
        <Link to="/viec-lam">Xem các vị trí đang tuyển</Link>
      </>
    );
  }
  const t = tin.data;
  return (
    <>
      <DuongDan cac={[{ chu: "Việc làm", toi: "/viec-lam" }, { chu: t.tieu_de }]} />
      <div className="dau-muc">
        <div>
          <h1>{t.tieu_de}</h1>
          <p className="chu-nhat">
            {t.ten_phong_ban} • {t.dia_diem ?? "Địa điểm: thoả thuận"} • {luong(t.muc_luong_tu, t.muc_luong_den)} •
            Số lượng {t.so_luong_can_tuyen} • Hạn nộp {ngay(t.han_nop_ho_so)}
          </p>
        </div>
        <NutUngTuyen ma={t.ma_vi_tri} />
      </div>
      <div className="hai-cot rong-trai">
        <div>
          <div className="the">
            <h3>Mô tả công việc</h3>
            <p className="giu-dong">{t.mo_ta_cong_viec}</p>
            {t.yeu_cau && <><h3>Yêu cầu</h3><p className="giu-dong">{t.yeu_cau}</p></>}
            {t.quyen_loi && <><h3>Quyền lợi</h3><p className="giu-dong">{t.quyen_loi}</p></>}
          </div>
          {!toi && <UngTuyenNhanh ma={t.ma_vi_tri} />}
        </div>
        <aside className="the khung-ben"><TieuChiCongKhai tieuChi={t.tieu_chi ?? []} /></aside>
      </div>
    </>
  );
}
