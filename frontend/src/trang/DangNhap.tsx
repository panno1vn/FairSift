import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from "react-router-dom";

import { goi, TIEN_TO } from "../api/client";
import { ThongBaoLoi } from "../components/chung";
import { trangSauDangNhap } from "../components/KhungTrang";
import { usePhien } from "../phien";

/** Mã lỗi backend gửi về qua ``/dang-nhap?sso_loi=…`` (``api/sso.py``). */
const LOI_SSO: Record<string, string> = {
  huy: "Bạn đã huỷ đăng nhập một lần.",
  phien_sso: "Phiên đăng nhập một lần đã hết hạn hoặc không hợp lệ — bấm lại nút đăng nhập.",
  nha_cung_cap: "Không xác thực được với nhà cung cấp tài khoản. Thử lại sau ít phút.",
  email_chua_xac_minh: "Email của tài khoản này chưa được xác minh ở nhà cung cấp.",
  ten_mien: "Chỉ email thuộc tên miền của công ty mới đăng nhập một lần được.",
  khong_co_tai_khoan_noi_bo:
    "Email này chưa có tài khoản nhân viên trong hệ thống. Đăng nhập một lần chỉ dành cho nhân viên đã được quản trị viên mời; ứng viên đăng nhập bằng mật khẩu.",
  bi_khoa: "Tài khoản đang bị khoá hoặc chưa kích hoạt — kích hoạt qua thư mời, hoặc liên hệ quản trị viên.",
  sso_chua_bat: "Hệ thống chưa bật đăng nhập một lần.",
};

export default function DangNhap() {
  const { toi, dangNhap } = usePhien();
  const [email, setEmail] = useState("");
  const [matKhau, setMatKhau] = useState("");
  const [loi, setLoi] = useState<unknown>(null);
  const [dangGui, setDangGui] = useState(false);
  const dieuHuong = useNavigate();
  const [thamSo] = useSearchParams();
  // Sau đăng nhập một lần, backend chuyển về /dang-nhap?tu=… (cookie phiên đã đặt; phiên tự làm mới khi tải trang).
  const tu = (useLocation().state as { tu?: string } | null)?.tu ?? thamSo.get("tu") ?? undefined;
  const loiSso = thamSo.get("sso_loi");
  const sso = useQuery({
    queryKey: ["sso"],
    queryFn: () => goi<{ bat: boolean; nha_cung_cap: string | null }>("/xac-thuc/sso/trang-thai", { khongXacThuc: true }),
    staleTime: 5 * 60_000,
  });

  if (toi) return <Navigate to={trangSauDangNhap(tu, toi.vai_tro)} replace />;

  async function gui(e: FormEvent) {
    e.preventDefault();
    setLoi(null);
    setDangGui(true);
    try {
      const ai = await dangNhap(email.trim(), matKhau);
      dieuHuong(trangSauDangNhap(tu, ai.vai_tro), { replace: true });
    } catch (x) {
      setLoi(x);
    } finally {
      setDangGui(false);
    }
  }

  return (
    <div className="trang-xac-thuc">
      <form className="the the-xac-thuc" onSubmit={gui}>
        <h1>Đăng nhập</h1>
        <p className="chu-nhat">Hệ thống sàng lọc CV — ứng viên và cán bộ tuyển dụng dùng chung một cổng.</p>
        <label>Email
          <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>Mật khẩu
          <input type="password" autoComplete="current-password" required value={matKhau}
                 onChange={(e) => setMatKhau(e.target.value)} />
        </label>
        <ThongBaoLoi loi={loi} />
        {loiSso && <div className="hop-bao loi" role="alert">{LOI_SSO[loiSso] ?? "Đăng nhập một lần không thành công."}</div>}
        <button type="submit" className="nut nut-chinh" disabled={dangGui}>{dangGui ? "Đang đăng nhập…" : "Đăng nhập"}</button>
        {sso.data?.bat && (
          <>
            <div className="hoac">hoặc</div>
            {/* Điều hướng cả trang (không fetch): trình duyệt phải đi sang trang đăng nhập của nhà cung cấp. */}
            <a className="nut nut-sso" href={`${TIEN_TO}/xac-thuc/sso/bat-dau?tu=${encodeURIComponent(tu ?? "/")}`}>
              Nhân viên: đăng nhập bằng {sso.data.nha_cung_cap}
            </a>
          </>
        )}
        <p>Ứng viên chưa có tài khoản? <Link to="/dang-ky" state={{ tu }}>Đăng ký</Link></p>
        <p><Link to="/quen-mat-khau">Quên mật khẩu?</Link> (hồ sơ do bộ phận tuyển dụng nhập hộ cũng kích hoạt ở đây)</p>
      </form>
    </div>
  );
}
