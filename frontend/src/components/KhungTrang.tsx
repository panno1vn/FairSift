/** Khung chung: thanh đầu trang tối (như các phác thảo), menu theo vai trò, chặn trang theo vai trò. */
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";

import { goi } from "../api/client";
import type { ThongBao, VaiTro } from "../api/kieu";
import { ghiNguonTuUrl } from "../nguon";
import { ngay, TEN_VAI_TRO } from "../nhan";
import { laNoiBo, usePhien } from "../phien";
import { DangTai, ThongBaoLoi } from "./chung";

const MENU: Record<VaiTro, { chu: string; toi: string }[]> = {
  dis_ung_vien: [
    { chu: "Việc làm", toi: "/viec-lam" },
    { chu: "Hồ sơ của tôi", toi: "/ho-so-cua-toi" },
  ],
  dis_tuyen_dung: [
    { chu: "Tin tuyển dụng", toi: "/tin" },
    { chu: "Lịch phỏng vấn", toi: "/lich-phong-van" },
    { chu: "Cần kiểm tra tay", toi: "/kiem-tra-tay" },
    { chu: "Báo cáo", toi: "/bao-cao" },
  ],
  dis_truong_bo_phan: [
    { chu: "Tin tuyển dụng", toi: "/tin" },
    { chu: "Lịch phỏng vấn", toi: "/lich-phong-van" },
    { chu: "Cần kiểm tra tay", toi: "/kiem-tra-tay" },
    { chu: "Báo cáo", toi: "/bao-cao" },
  ],
  dis_quan_tri: [
    { chu: "Tin tuyển dụng", toi: "/tin" },
    { chu: "Lịch phỏng vấn", toi: "/lich-phong-van" },
    { chu: "Báo cáo", toi: "/bao-cao" },
    { chu: "Người dùng", toi: "/quan-tri/nguoi-dung" },
    { chu: "Phòng ban", toi: "/quan-tri/phong-ban" },
    { chu: "Kỹ năng đề xuất", toi: "/quan-tri/ky-nang" },
    { chu: "Danh mục kỹ năng", toi: "/quan-tri/danh-muc-ky-nang" },
    { chu: "Tham số", toi: "/quan-tri/tham-so" },
  ],
};

export function trangChu(v: VaiTro | undefined): string {
  return laNoiBo(v) ? "/tin" : "/viec-lam";
}

const NOI_BO: VaiTro[] = ["dis_tuyen_dung", "dis_truong_bo_phan", "dis_quan_tri"];
/** Vai trò nào dùng màn hình nào — một chỗ duy nhất, dùng cho cả chặn trang lẫn quay lại trang cũ sau đăng
 * nhập. Đây chỉ là để không hiện màn hình vô nghĩa: quyền thật do API và RLS giữ. */
const PHAM_VI: [RegExp, VaiTro[]][] = [
  [/^\/tin\/moi$/, ["dis_tuyen_dung"]],
  [/^\/kiem-tra-tay$/, ["dis_tuyen_dung", "dis_truong_bo_phan"]],
  [/^\/(tin|don)(\/|$)/, NOI_BO],
  [/^\/(lich-phong-van|bao-cao)$/, NOI_BO],
  [/^\/quan-tri\//, ["dis_quan_tri"]],
  [/^\/viec-lam\/[^/]+\/ung-tuyen$/, ["dis_ung_vien"]],
  [/^\/ho-so-cua-toi$/, ["dis_ung_vien"]],
  // /viec-lam và /viec-lam/<mã tin>: trang công khai, không thuộc vai trò nào (trả null).
];

export function vaiTroDuocVao(duongDan: string): VaiTro[] | null {
  return PHAM_VI.find(([m]) => m.test(duongDan))?.[1] ?? null;
}

/** Đăng nhập xong thì quay lại trang đang mở dở — chỉ khi vai trò vừa đăng nhập được vào trang đó (có thể là
 * người khác đăng nhập trên cùng máy sau khi phiên trước hết hạn / đăng xuất). */
export function trangSauDangNhap(tu: string | undefined, v: VaiTro): string {
  const tuDuongDan = tu?.split("?")[0];
  if (!tu || !tuDuongDan || ["/dang-nhap", "/dang-ky", "/"].includes(tuDuongDan)) return trangChu(v);
  const duoc = vaiTroDuocVao(tuDuongDan);
  return duoc === null || duoc.includes(v) ? tu : trangChu(v);
}

function MenuNguoiDung() {
  const { toi, dangXuat, doiVaiTro } = usePhien();
  const [mo, setMo] = useState(false);
  const [loi, setLoi] = useState<unknown>(null);
  const ref = useRef<HTMLDivElement>(null);
  const dieuHuong = useNavigate();
  const viTri = useLocation();
  useEffect(() => {
    const dong = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setMo(false);
    };
    document.addEventListener("click", dong);
    return () => document.removeEventListener("click", dong);
  }, []);
  if (!toi) {
    // Khách (bấm link từ TopCV, LinkedIn… sang): đăng nhập / đăng ký xong quay lại trang đang xem.
    return (
      <div className="menu-khach">
        <Link to="/dang-nhap" state={{ tu: viTri.pathname + viTri.search }}>Đăng nhập</Link>
        <Link to="/dang-ky" state={{ tu: viTri.pathname + viTri.search }} className="nut-dang-ky">Đăng ký</Link>
      </div>
    );
  }
  return (
    <div className="menu-nguoi-dung" ref={ref}>
      <button type="button" className="nut-nguoi-dung" onClick={() => setMo(!mo)} aria-expanded={mo}>
        {toi.ho_ten} – {TEN_VAI_TRO[toi.vai_tro]} ▾
      </button>
      {mo && (
        <div className="menu-tha">
          <div className="chu-nhat">{toi.email}</div>
          {toi.cac_vai_tro.length > 1 && (
            <>
              <div className="menu-nhom">Dùng với vai trò</div>
              {toi.cac_vai_tro.map((v) => (
                <button key={v} type="button" disabled={v === toi.vai_tro} onClick={async () => {
                  setMo(false);
                  try {
                    await doiVaiTro(v);
                    dieuHuong(trangChu(v));
                  } catch (e) {
                    setLoi(e);
                  }
                }}>
                  {v === toi.vai_tro ? "✓ " : ""}{TEN_VAI_TRO[v]}
                </button>
              ))}
            </>
          )}
          <button type="button" onClick={async () => {
            await dangXuat();
            dieuHuong("/dang-nhap");
          }}>Đăng xuất</button>
        </div>
      )}
      <ThongBaoLoi loi={loi} />
    </div>
  );
}

/** Chuông thông báo trong ứng dụng (core.thong_bao — sinh từ trigger cùng giao dịch với sự kiện): lời mời / huỷ phỏng
 * vấn, ứng viên xác nhận / xin đổi lịch, nhắc ra quyết định, kết quả hồ sơ. Hỏi lại mỗi phút; bấm một dòng thì đánh
 * dấu đã đọc và mở trang liên quan. */
function ChuongThongBao() {
  const { toi } = usePhien();
  const qc = useQueryClient();
  const dieuHuong = useNavigate();
  const [mo, setMo] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const tb = useQuery({
    queryKey: ["thong-bao", toi?.nguoi_dung_id, toi?.vai_tro],
    queryFn: () => goi<{ chua_doc: number; ds: ThongBao[] }>("/thong-bao"),
    refetchInterval: 60_000,
    enabled: !!toi,
  });
  useEffect(() => {
    const dong = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setMo(false);
    };
    document.addEventListener("click", dong);
    return () => document.removeEventListener("click", dong);
  }, []);
  const mo1 = async (t: ThongBao) => {
    setMo(false);
    if (!t.da_doc) {
      await goi(`/thong-bao/${t.thong_bao_id}/da-doc`, { method: "POST" }).catch(() => undefined);
      qc.invalidateQueries({ queryKey: ["thong-bao"] });
    }
    if (t.lien_ket) dieuHuong(t.lien_ket);
  };
  const n = tb.data?.chua_doc ?? 0;
  return (
    <div className="chuong" ref={ref}>
      <button type="button" className="nut-chuong" onClick={() => setMo(!mo)} aria-expanded={mo}
              aria-label={n ? `${n} thông báo chưa đọc` : "Thông báo"}>
        🔔{n > 0 && <span className="so-chua-doc">{n > 99 ? "99+" : n}</span>}
      </button>
      {mo && (
        <div className="menu-tha ds-thong-bao">
          <div className="dau-muc">
            <b>Thông báo</b>
            {n > 0 && (
              <button type="button" className="nut-chu" onClick={async () => {
                await goi("/thong-bao/da-doc-het", { method: "POST" }).catch(() => undefined);
                qc.invalidateQueries({ queryKey: ["thong-bao"] });
              }}>Đánh dấu đã đọc hết</button>
            )}
          </div>
          {tb.data?.ds.length ? tb.data.ds.map((t) => (
            <button key={t.thong_bao_id} type="button" className={`dong-thong-bao ${t.da_doc ? "" : "chua-doc"}`} onClick={() => mo1(t)}>
              <b>{t.tieu_de}</b>
              <span>{t.noi_dung}</span>
              <span className="chu-nhat nho">{ngay(t.ngay_gui)}</span>
            </button>
          )) : <div className="chu-nhat">Chưa có thông báo nào.</div>}
        </div>
      )}
    </div>
  );
}

/** Ứng viên chưa xác minh email: vẫn dùng được hệ thống, nhưng hồ sơ bộ phận tuyển dụng nhập hộ cùng email chỉ gộp
 * vào tài khoản đã xác minh (ho_so.nhap_cv_ho). */
function NhacXacMinh() {
  const [kq, setKq] = useState<string | null>(null);
  return (
    <div className="hop-bao vang nhac-xac-minh">
      Email của bạn chưa được xác minh — mở thư "Xác minh email" đã gửi lúc đăng ký.{" "}
      {kq ?? (
        <button type="button" className="nut-chu" onClick={async () => {
          try {
            const r = await goi<{ da_gui: boolean }>("/xac-thuc/gui-lai-xac-minh", { method: "POST" });
            setKq(r.da_gui ? "Đã gửi lại thư." : "Thư vừa được gửi gần đây, kiểm tra hộp thư (cả mục thư rác).");
          } catch {
            setKq("Chưa gửi được, thử lại sau.");
          }
        }}>Gửi lại thư xác minh</button>
      )}
    </div>
  );
}

export function KhungTrang() {
  const { toi } = usePhien();
  const { search } = useLocation();
  useEffect(() => ghiNguonTuUrl(search), [search]);
  return (
    <>
      <header className="dau-trang">
        <Link to={trangChu(toi?.vai_tro)} className="ten-he-thong">CV Screening AI</Link>
        <nav className="menu-chinh">
          {(toi ? MENU[toi.vai_tro] : [{ chu: "Việc làm", toi: "/viec-lam" }]).map((m) => (
            <NavLink key={m.toi} to={m.toi}>{m.chu}</NavLink>
          ))}
        </nav>
        {toi && <ChuongThongBao />}
        <MenuNguoiDung />
      </header>
      <main className="than-trang">
        {toi?.vai_tro === "dis_ung_vien" && toi.email_da_xac_minh === false && <NhacXacMinh />}
        <Outlet />
      </main>
    </>
  );
}

/** Bọc các trang cần đăng nhập (route cha trong App.tsx); vai trò được vào lấy từ PHAM_VI theo đường dẫn. */
export function CanVaiTro() {
  const { toi, dangTai } = usePhien();
  const viTri = useLocation();
  if (dangTai) return <DangTai chu="Đang khôi phục phiên đăng nhập…" />;
  if (!toi) return <Navigate to="/dang-nhap" replace state={{ tu: viTri.pathname + viTri.search }} />;
  const duoc = vaiTroDuocVao(viTri.pathname);
  if (duoc && !duoc.includes(toi.vai_tro)) {
    return (
      <div className="hop-bao">
        Vai trò <b>{TEN_VAI_TRO[toi.vai_tro]}</b> không dùng màn hình này.{" "}
        <Link to={trangChu(toi.vai_tro)}>Về trang chính</Link>
      </div>
    );
  }
  return <Outlet />;
}
