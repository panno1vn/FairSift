/** Ba trang mở từ thư (kế hoạch cải tiến đợt 2, giai đoạn 2): quên mật khẩu, đặt mật khẩu bằng đường dẫn (đặt lại /
 * kích hoạt hồ sơ nhập hộ / xác nhận ứng tuyển nhanh), xác minh email. Mở được khi chưa đăng nhập. Mã trong đường dẫn
 * chỉ gửi lên API, không lưu ở trình duyệt. */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { goi, type Token } from "../api/client";
import type { ThongTinMa } from "../api/kieu";
import { DangTai, ThongBaoLoi } from "../components/chung";
import { trangChu } from "../components/KhungTrang";
import { usePhien } from "../phien";

const TIEU_DE: Record<ThongTinMa["muc_dich"], string> = {
  dat_lai_mat_khau: "Đặt mật khẩu mới",
  kich_hoat: "Kích hoạt tài khoản",
  ung_tuyen_nhanh: "Xác nhận nộp hồ sơ",
  xac_minh_email: "Xác minh email",
};

export function QuenMatKhau() {
  const [email, setEmail] = useState("");
  const [xong, setXong] = useState<string | null>(null);
  const [loi, setLoi] = useState<unknown>(null);
  const [dangGui, setDangGui] = useState(false);

  async function gui(e: FormEvent) {
    e.preventDefault();
    setLoi(null);
    setDangGui(true);
    try {
      const r = await goi<{ thong_diep: string }>("/xac-thuc/quen-mat-khau", { body: { email: email.trim() }, khongXacThuc: true });
      setXong(r.thong_diep);
    } catch (x) {
      setLoi(x);
    } finally {
      setDangGui(false);
    }
  }

  return (
    <div className="trang-xac-thuc">
      <form className="the the-xac-thuc" onSubmit={gui}>
        <h1>Quên mật khẩu</h1>
        {xong ? <div className="hop-bao xanh">{xong}</div> : (
          <>
            <p className="chu-nhat">
              Nhập email của tài khoản. Hồ sơ do bộ phận tuyển dụng nhập hộ cũng kích hoạt được ở đây.
            </p>
            <label>Email
              <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <ThongBaoLoi loi={loi} />
            <button type="submit" className="nut nut-chinh" disabled={dangGui}>{dangGui ? "Đang gửi…" : "Gửi thư đặt mật khẩu"}</button>
          </>
        )}
        <p><Link to="/dang-nhap">← Đăng nhập</Link></p>
      </form>
    </div>
  );
}

export function DatMatKhau() {
  const [ts] = useSearchParams();
  const ma = ts.get("ma") ?? "";
  const { nhanPhien } = usePhien();
  const dieuHuong = useNavigate();
  const [thongTin, setThongTin] = useState<ThongTinMa | null>(null);
  const [loiMa, setLoiMa] = useState<unknown>(null);
  const [matKhau, setMatKhau] = useState("");
  const [nhapLai, setNhapLai] = useState("");
  const [dongY, setDongY] = useState(false);
  const [loi, setLoi] = useState<unknown>(null);
  const [dangGui, setDangGui] = useState(false);

  useEffect(() => {
    goi<ThongTinMa>(`/xac-thuc/ma/${encodeURIComponent(ma)}`, { khongXacThuc: true }).then(setThongTin).catch(setLoiMa);
  }, [ma]);

  async function gui(e: FormEvent) {
    e.preventDefault();
    setLoi(null);
    if (matKhau.length < 10) return setLoi(new Error("Mật khẩu cần ít nhất 10 ký tự"));
    if (matKhau !== nhapLai) return setLoi(new Error("Hai lần nhập mật khẩu không giống nhau"));
    setDangGui(true);
    try {
      const t = await goi<Token & { don_id: string | null }>("/xac-thuc/dat-mat-khau", {
        body: { ma, mat_khau: matKhau, dong_y_xu_ly_dlcn: dongY }, khongXacThuc: true,
      });
      const ai = await nhanPhien(t);
      dieuHuong(ai.vai_tro === "dis_ung_vien" ? "/ho-so-cua-toi" : trangChu(ai.vai_tro), { replace: true });
    } catch (x) {
      setLoi(x);
    } finally {
      setDangGui(false);
    }
  }

  if (loiMa) {
    return (
      <div className="trang-xac-thuc">
        <div className="the the-xac-thuc">
          <h1>Đường dẫn không còn dùng được</h1>
          <ThongBaoLoi loi={loiMa} />
          <p><Link to="/quen-mat-khau">Gửi thư mới</Link> · <Link to="/dang-nhap">Đăng nhập</Link></p>
        </div>
      </div>
    );
  }
  if (!thongTin) return <DangTai />;
  return (
    <div className="trang-xac-thuc">
      <form className="the the-xac-thuc" onSubmit={gui}>
        <h1>{TIEU_DE[thongTin.muc_dich]}</h1>
        <p className="chu-nhat">
          Tài khoản <b>{thongTin.ho_ten}</b> ({thongTin.email}).
          {thongTin.muc_dich === "ung_tuyen_nhanh" && thongTin.tieu_de_tin && (
            <> Đặt mật khẩu để hoàn tất nộp hồ sơ vào <b>{thongTin.tieu_de_tin}</b> và theo dõi trạng thái hồ sơ.</>
          )}
          {thongTin.muc_dich === "kich_hoat" && (thongTin.la_nhan_vien
            ? <> Quản trị viên đã tạo tài khoản nhân viên cho bạn; đặt mật khẩu để bắt đầu dùng hệ thống tuyển dụng.</>
            : <> Bộ phận tuyển dụng đã nhận CV của bạn; đặt mật khẩu để theo dõi hồ sơ.</>)}
        </p>
        <label>Mật khẩu (ít nhất 10 ký tự)
          <input type="password" required minLength={10} maxLength={128} autoComplete="new-password" value={matKhau}
                 onChange={(e) => setMatKhau(e.target.value)} />
        </label>
        <label>Nhập lại mật khẩu
          <input type="password" required autoComplete="new-password" value={nhapLai} onChange={(e) => setNhapLai(e.target.value)} />
        </label>
        {thongTin.can_dong_y && (
          <label className="dong-chon">
            <input type="checkbox" checked={dongY} onChange={(e) => setDongY(e.target.checked)} required />
            {thongTin.la_nhan_vien ? (
              <span>
                Tôi đồng ý để công ty xử lý dữ liệu cá nhân của tôi (họ tên, email, nhật ký thao tác) để quản lý tài khoản
                trên hệ thống tuyển dụng (Luật Bảo vệ dữ liệu cá nhân 2025).
              </span>
            ) : (
              <span>
                Tôi đồng ý để đơn vị tuyển dụng xử lý dữ liệu cá nhân trong CV cho mục đích tuyển dụng (Luật Bảo vệ
                dữ liệu cá nhân 2025). Hệ thống chấm điểm để gợi ý thứ tự xem hồ sơ, không tự loại hồ sơ nào; họ tên,
                ngày sinh, giới tính và ảnh <b>không</b> được dùng khi chấm.
              </span>
            )}
          </label>
        )}
        <ThongBaoLoi loi={loi} />
        <button type="submit" className="nut nut-chinh" disabled={dangGui || (thongTin.can_dong_y && !dongY)}>
          {dangGui ? "Đang lưu…" : thongTin.muc_dich === "ung_tuyen_nhanh" ? "Xác nhận và nộp hồ sơ" : "Lưu mật khẩu"}
        </button>
      </form>
    </div>
  );
}

export function XacMinhEmail() {
  const [ts] = useSearchParams();
  const { toi, taiLaiToi } = usePhien();
  const [kq, setKq] = useState<"dang" | "xong" | unknown>("dang");
  const daGui = useRef(false);   // StrictMode gọi effect hai lần — mã chỉ dùng được một lần

  useEffect(() => {
    if (daGui.current) return;
    daGui.current = true;
    goi("/xac-thuc/xac-minh-email", { body: { ma: ts.get("ma") ?? "" }, khongXacThuc: true })
      .then(() => setKq("xong"))
      .catch(setKq);
  }, [ts]);
  useEffect(() => {
    if (kq === "xong" && toi) taiLaiToi().catch(() => null);
  }, [kq]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="trang-xac-thuc">
      <div className="the the-xac-thuc">
        <h1>Xác minh email</h1>
        {kq === "dang" ? <DangTai chu="Đang xác minh…" /> : kq === "xong" ? (
          <div className="hop-bao xanh">Email đã được xác minh. Cảm ơn bạn!</div>
        ) : <ThongBaoLoi loi={kq} />}
        <p><Link to={toi ? trangChu(toi.vai_tro) : "/dang-nhap"}>Tiếp tục</Link></p>
      </div>
    </div>
  );
}
