import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";

import { ThongBaoLoi } from "../components/chung";
import { trangSauDangNhap } from "../components/KhungTrang";
import { usePhien } from "../phien";

export default function DangKy() {
  const { toi, dangKy } = usePhien();
  const [hoTen, setHoTen] = useState("");
  const [email, setEmail] = useState("");
  const [matKhau, setMatKhau] = useState("");
  const [nhapLai, setNhapLai] = useState("");
  const [dongY, setDongY] = useState(false);
  const [loi, setLoi] = useState<unknown>(null);
  const [dangGui, setDangGui] = useState(false);
  const dieuHuong = useNavigate();
  // Đến từ nút "Ứng tuyển" của một tin (link TopCV, LinkedIn…): đăng ký xong quay lại đúng tin đó.
  const tu = (useLocation().state as { tu?: string } | null)?.tu;

  // Phải cùng đích với dieuHuong() trong gui(): đăng ký xong `toi` có giá trị, trang vẽ lại và Navigate này chạy sau.
  if (toi) return <Navigate to={trangSauDangNhap(tu, toi.vai_tro)} replace />;

  async function gui(e: FormEvent) {
    e.preventDefault();
    setLoi(null);
    if (matKhau.length < 10) return setLoi(new Error("Mật khẩu cần ít nhất 10 ký tự"));
    if (matKhau !== nhapLai) return setLoi(new Error("Hai lần nhập mật khẩu không giống nhau"));
    setDangGui(true);
    try {
      await dangKy(hoTen.trim(), email.trim(), matKhau);
      dieuHuong(trangSauDangNhap(tu, "dis_ung_vien"), { replace: true });
    } catch (x) {
      setLoi(x);
    } finally {
      setDangGui(false);
    }
  }

  return (
    <div className="trang-xac-thuc">
      <form className="the the-xac-thuc" onSubmit={gui}>
        <h1>Đăng ký tài khoản ứng viên</h1>
        <label>Họ và tên
          <input required minLength={2} maxLength={150} autoComplete="name" value={hoTen}
                 onChange={(e) => setHoTen(e.target.value)} />
        </label>
        <label>Email
          <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>Mật khẩu (ít nhất 10 ký tự)
          <input type="password" required minLength={10} maxLength={128} autoComplete="new-password" value={matKhau}
                 onChange={(e) => setMatKhau(e.target.value)} />
        </label>
        <label>Nhập lại mật khẩu
          <input type="password" required autoComplete="new-password" value={nhapLai}
                 onChange={(e) => setNhapLai(e.target.value)} />
        </label>
        <label className="dong-chon">
          <input type="checkbox" checked={dongY} onChange={(e) => setDongY(e.target.checked)} required />
          <span>
            Tôi đồng ý để đơn vị tuyển dụng xử lý dữ liệu cá nhân trong CV cho mục đích tuyển dụng (Luật Bảo vệ dữ
            liệu cá nhân 2025). Hệ thống chấm điểm để gợi ý thứ tự xem hồ sơ, không tự loại hồ sơ nào; họ tên, ngày
            sinh, giới tính và ảnh <b>không</b> được dùng khi chấm; hồ sơ được ẩn danh khi hết thời hạn lưu.
          </span>
        </label>
        <ThongBaoLoi loi={loi} />
        <button type="submit" className="nut nut-chinh" disabled={dangGui || !dongY}>
          {dangGui ? "Đang tạo tài khoản…" : "Đăng ký"}
        </button>
        <p>Đã có tài khoản? <Link to="/dang-nhap" state={{ tu }}>Đăng nhập</Link></p>
      </form>
    </div>
  );
}
