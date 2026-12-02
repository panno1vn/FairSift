import { Navigate, Route, Routes } from "react-router-dom";

import { DangTai } from "./components/chung";
import { CanVaiTro, KhungTrang, trangChu } from "./components/KhungTrang";
import { usePhien } from "./phien";
import DangKy from "./trang/DangKy";
import DangNhap from "./trang/DangNhap";
import { DatMatKhau, QuenMatKhau, XacMinhEmail } from "./trang/DuongDanThu";
import ChiTietHoSo from "./trang/noi_bo/ChiTietHoSo";
import BaoCao from "./trang/noi_bo/BaoCao";
import ChiTietTin from "./trang/noi_bo/ChiTietTin";
import DanhSachTin from "./trang/noi_bo/DanhSachTin";
import KiemTraTay from "./trang/noi_bo/KiemTraTay";
import LichPhongVan from "./trang/noi_bo/LichPhongVan";
import TaoTin from "./trang/noi_bo/TaoTin";
import { DanhMucKyNang, KyNangDeXuatTrang, PhongBan, ThamSo } from "./trang/quan_tri/DanhMuc";
import NguoiDung from "./trang/quan_tri/NguoiDung";
import ChiTietViecLam from "./trang/ung_vien/ChiTietViecLam";
import HoSoCuaToi from "./trang/ung_vien/HoSoCuaToi";
import UngTuyen from "./trang/ung_vien/UngTuyen";
import ViecLam from "./trang/ung_vien/ViecLam";

function VeTrangChu() {
  const { toi, dangTai } = usePhien();
  if (dangTai) return <DangTai />;
  return <Navigate to={toi ? trangChu(toi.vai_tro) : "/viec-lam"} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route element={<KhungTrang />}>
        <Route path="/dang-nhap" element={<DangNhap />} />
        <Route path="/dang-ky" element={<DangKy />} />
        {/* Mở từ thư (giai đoạn 2): không cần đăng nhập. */}
        <Route path="/quen-mat-khau" element={<QuenMatKhau />} />
        <Route path="/dat-mat-khau" element={<DatMatKhau />} />
        <Route path="/xac-minh-email" element={<XacMinhEmail />} />
        <Route path="/" element={<VeTrangChu />} />
        {/* Trang tuyển dụng công khai — đích của link đăng trên TopCV, LinkedIn… (?nguon=…) */}
        <Route path="/viec-lam" element={<ViecLam />} />
        <Route path="/viec-lam/:ma" element={<ChiTietViecLam />} />

        <Route element={<CanVaiTro />}>
          <Route path="/viec-lam/:ma/ung-tuyen" element={<UngTuyen />} />
          <Route path="/ho-so-cua-toi" element={<HoSoCuaToi />} />

          <Route path="/tin" element={<DanhSachTin />} />
          <Route path="/tin/moi" element={<TaoTin />} />
          <Route path="/tin/:id" element={<ChiTietTin />} />
          <Route path="/tin/:id/:the" element={<ChiTietTin />} />
          <Route path="/don/:id" element={<ChiTietHoSo />} />
          <Route path="/kiem-tra-tay" element={<KiemTraTay />} />
          <Route path="/lich-phong-van" element={<LichPhongVan />} />
          <Route path="/bao-cao" element={<BaoCao />} />
          <Route path="/quan-tri/nguoi-dung" element={<NguoiDung />} />
          <Route path="/quan-tri/phong-ban" element={<PhongBan />} />
          <Route path="/quan-tri/ky-nang" element={<KyNangDeXuatTrang />} />
          <Route path="/quan-tri/danh-muc-ky-nang" element={<DanhMucKyNang />} />
          <Route path="/quan-tri/tham-so" element={<ThamSo />} />
        </Route>

        <Route path="*" element={<div className="hop-bao">Không có trang này. <a href="/">Về trang chính</a></div>} />
      </Route>
    </Routes>
  );
}
