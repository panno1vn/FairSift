/** "Hồ sơ của tôi" (Hình 17, UC-05/06): theo dõi đơn bằng nhãn rút gọn và kỹ năng khớp / còn thiếu; lịch phỏng vấn
 * (xác nhận / xin đổi lịch) và phản hồi nhận việc (giai đoạn 3).
 * Không có điểm, thứ hạng hay số người ứng tuyển — ứng viên đọc v_ket_qua_cua_toi, không đọc được cột điểm. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { goi } from "../../api/client";
import type { DonCuaToi, HoSoCV, LichCuaToi, TrangThaiDon } from "../../api/kieu";
import { moCvGoc } from "../../api/truy_van";
import { DangTai, HopThoai, Nhan, ThongBaoLoi } from "../../components/chung";
import { usePhien } from "../../phien";
import {
  buocUngVien, DON_CON_XU_LY, gioPhongVan, HINH_THUC_PV, MAU_LICH, ngay, TRANG_THAI_DON_UNG_VIEN,
  TRANG_THAI_LICH_UNG_VIEN,
} from "../../nhan";
import TaiCv from "./TaiCv";

function mauUngVien(t: TrangThaiDon): string {
  if (t === "moi_nop") return "xanh-duong";
  if (buocUngVien(t) === 1) return "vang";
  if (t === "vao_vong_phong_van" || t === "da_phong_van" || t === "trung_tuyen") return "xanh-la";
  return "xam";
}

const BUOC = ["Đã nộp", "Đang xem xét", "Phỏng vấn", "Kết quả"];

export default function HoSoCuaToi() {
  const qc = useQueryClient();
  const ds = useQuery({
    queryKey: ["don-cua-toi"],
    queryFn: () => goi<DonCuaToi[]>("/don/cua-toi"),
    refetchInterval: (q) => (q.state.data?.some((d) => d.trang_thai === "moi_nop" || d.trang_thai === "dang_sang_loc") ? 5000 : false),
  });
  const [chon, setChon] = useState<string | null>(null);
  useEffect(() => {
    if (ds.data?.length && !ds.data.some((d) => d.don_id === chon)) setChon(ds.data[0].don_id);
  }, [ds.data, chon]);
  const lich = useQuery({ queryKey: ["lich-cua-toi"], queryFn: () => goi<LichCuaToi[]>("/lich-phong-van/cua-toi") });
  const hanhDong = useMutation({
    mutationFn: ({ id, viec }: { id: string; viec: "rut" | "tu-choi-nhan-viec" | "nhan-viec" }) =>
      goi(`/don/${id}/${viec}`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["don-cua-toi"] }),
  });

  const d = ds.data?.find((x) => x.don_id === chon);
  const choXacNhan = lich.data?.filter((l) => l.trang_thai === "cho_xac_nhan").length ?? 0;
  return (
    <>
      <h1>Hồ sơ của tôi</h1>
      <p className="chu-nhat">
        {ds.data?.length ?? 0} đơn ứng tuyển{choXacNhan > 0 && <> • <b>{choXacNhan} lời mời phỏng vấn chờ bạn xác nhận</b></>}
      </p>
      <ThongBaoLoi loi={ds.error ?? hanhDong.error} />
      <div className="hai-cot rong-trai">
        <div>
          {ds.isPending ? <DangTai /> : (
            <table className="bang">
              <thead><tr><th>Vị trí</th><th>Ngày nộp</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
              <tbody>
                {ds.data?.map((x) => (
                  <tr key={x.don_id} className={x.don_id === chon ? "dang-chon" : ""} onClick={() => setChon(x.don_id)}>
                    <td>{x.vi_tri ?? "(tin đã gỡ)"}</td>
                    <td>{ngay(x.ngay_nop)}</td>
                    <td className={`o-trang-thai nen-${mauUngVien(x.trang_thai)}`}>● {TRANG_THAI_DON_UNG_VIEN[x.trang_thai]}</td>
                    <td><button className="nut-chu" onClick={() => setChon(x.don_id)}>Xem</button></td>
                  </tr>
                ))}
                {ds.data?.length === 0 && (
                  <tr><td colSpan={4} className="o-trong">Bạn chưa nộp đơn nào. <Link to="/viec-lam">Xem việc làm đang tuyển</Link></td></tr>
                )}
              </tbody>
            </table>
          )}
          {d && (
            <div className="the">
              <h3>{d.vi_tri}</h3>
              <ol className="tien-trinh">
                {BUOC.map((b, i) => {
                  const hienTai = buocUngVien(d.trang_thai);
                  return (
                    <li key={b} className={i < hienTai || (i === hienTai && i === 3) ? "xong" : i === hienTai ? "dang" : ""}>
                      <span className="cham">{i < hienTai || (i === 3 && hienTai === 3) ? "✓" : ""}</span>
                      <span>{i === 3 && hienTai === 3 ? TRANG_THAI_DON_UNG_VIEN[d.trang_thai] : b}</span>
                      {i === 0 && <span className="chu-nhat nho">{ngay(d.ngay_nop)}</span>}
                    </li>
                  );
                })}
              </ol>
              {lich.data?.filter((l) => l.don_id === d.don_id).map((l) => <TheLichUngVien key={l.lich_id} l={l} />)}
              {d.trang_thai === "trung_tuyen" && (
                <div className="hop-bao xanh">
                  <b>Chúc mừng, bạn đã trúng tuyển.</b>
                  {d.ngay_du_kien_nhan_viec && <> Ngày dự kiến nhận việc: <b>{ngay(d.ngay_du_kien_nhan_viec)}</b>.</>}
                  {d.ung_vien_phan_hoi === "dong_y"
                    ? <div>Bạn đã đồng ý nhận việc — người phụ trách sẽ liên hệ về thủ tục.</div>
                    : <div className="hang-nut">
                        <button className="nut nut-chinh" disabled={hanhDong.isPending}
                                onClick={() => hanhDong.mutate({ id: d.don_id, viec: "nhan-viec" })}>Đồng ý nhận việc</button>
                      </div>}
                </div>
              )}
              <SoKhop d={d} />
              <div className="hang-nut">
                {DON_CON_XU_LY.includes(d.trang_thai) && (
                  <button className="nut nut-nguy-hiem" disabled={hanhDong.isPending}
                          onClick={() => confirm("Rút hồ sơ khỏi vị trí này? Sau này bạn vẫn nộp lại được.")
                            && hanhDong.mutate({ id: d.don_id, viec: "rut" })}>Rút hồ sơ</button>
                )}
                {d.trang_thai === "trung_tuyen" && d.ung_vien_phan_hoi !== "dong_y" && (
                  <button className="nut nut-nguy-hiem" disabled={hanhDong.isPending}
                          onClick={() => confirm("Từ chối lời mời nhận việc?") && hanhDong.mutate({ id: d.don_id, viec: "tu-choi-nhan-viec" })}>
                    Từ chối nhận việc
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
        <aside className="the khung-ben"><CvCuaToi /><XoaDuLieu conDon={(ds.data ?? []).filter((x) =>
          DON_CON_XU_LY.includes(x.trang_thai) || x.trang_thai === "trung_tuyen").length} /></aside>
      </div>
    </>
  );
}

/** Một buổi phỏng vấn phía ứng viên: giờ, hình thức, địa điểm / link, lời nhắn; nút xác nhận / xin đổi lấy từ
 * chuyen_duoc (đúng hai mũi tên của ứng viên trên Hình 11). Không có người phỏng vấn, phiếu hay điểm. */
function TheLichUngVien({ l }: { l: LichCuaToi }) {
  const qc = useQueryClient();
  const [xinDoi, setXinDoi] = useState(false);
  const [loiNhan, setLoiNhan] = useState("");
  const gui = useMutation({
    mutationFn: (viec: "xac-nhan" | "xin-doi") =>
      goi(`/lich-phong-van/${l.lich_id}/${viec}`, { body: { loi_nhan: loiNhan || null } }),
    onSuccess: () => {
      setXinDoi(false);
      setLoiNhan("");
      qc.invalidateQueries({ queryKey: ["lich-cua-toi"] });
      qc.invalidateQueries({ queryKey: ["thong-bao"] });
    },
  });
  const laLink = !!l.dia_diem_hoac_link && /^https?:\/\//.test(l.dia_diem_hoac_link);
  return (
    <div className={`the the-lich ${l.trang_thai === "da_huy" ? "mo" : ""}`}>
      <div className="dau-muc">
        <b>Phỏng vấn vòng {l.vong_phong_van}{l.thoi_gian_bat_dau && <> — {gioPhongVan(l.thoi_gian_bat_dau)}</>}</b>
        <Nhan mau={MAU_LICH[l.trang_thai]}>{TRANG_THAI_LICH_UNG_VIEN[l.trang_thai]}</Nhan>
      </div>
      {l.thoi_gian_bat_dau ? (
        <div className="nho">
          <div>Khoảng {l.thoi_luong_phut} phút • {HINH_THUC_PV[l.hinh_thuc]}
            {l.dia_diem_hoac_link && <>: {laLink
              ? <a href={l.dia_diem_hoac_link} target="_blank" rel="noreferrer">{l.dia_diem_hoac_link}</a>
              : l.dia_diem_hoac_link}</>}
            {l.hinh_thuc === "dien_thoai" && !l.dia_diem_hoac_link && " — người phỏng vấn sẽ gọi số điện thoại trong hồ sơ"}
          </div>
          {l.ghi_chu && <div>Lời nhắn: {l.ghi_chu}</div>}
        </div>
      ) : <div className="chu-nhat nho">Bộ phận tuyển dụng đang xếp lịch mới — bạn sẽ nhận thư mời khác.</div>}
      {l.phan_hoi_ung_vien && <div className="chu-nhat nho">Bạn đã nhắn: “{l.phan_hoi_ung_vien}”</div>}
      <ThongBaoLoi loi={gui.error} />
      {l.chuyen_duoc.length > 0 && (
        <div className="hang-nut">
          {l.chuyen_duoc.includes("da_xac_nhan") && (
            <button className="nut nut-chinh" disabled={gui.isPending} onClick={() => gui.mutate("xac-nhan")}>Xác nhận tham dự</button>
          )}
          {l.chuyen_duoc.includes("doi_lich") && (
            <button className="nut" disabled={gui.isPending} onClick={() => setXinDoi(true)}>Xin đổi lịch</button>
          )}
        </div>
      )}
      <HopThoai mo={xinDoi} tieuDe="Xin đổi lịch phỏng vấn" onDong={() => setXinDoi(false)}>
        <form onSubmit={(e) => { e.preventDefault(); gui.mutate("xin-doi"); }}>
          <label>Lý do và thời gian bạn có thể tham gia
            <textarea rows={3} required minLength={5} maxLength={1000} value={loiNhan}
                      placeholder="Ví dụ: tuần này tôi đi công tác, có thể phỏng vấn từ thứ Hai tuần sau, buổi chiều."
                      onChange={(e) => setLoiNhan(e.target.value)} />
          </label>
          <ThongBaoLoi loi={gui.error} />
          <button type="submit" className="nut nut-chinh" disabled={gui.isPending}>Gửi yêu cầu</button>
        </form>
      </HopThoai>
    </div>
  );
}

function SoKhop({ d }: { d: DonCuaToi }) {
  const khop = (d.ky_nang_khop ?? []).filter((x): x is string => !!x);
  const thieu = (d.ky_nang_con_thieu ?? []).filter((x): x is string => !!x);
  if (!d.ngay_cham) return <p className="chu-nhat">Hệ thống đang đối chiếu CV của bạn với tiêu chí của tin.</p>;
  return (
    <div>
      <b>So khớp kỹ năng với tiêu chí của tin</b>
      <div><span className="chu-xanh">✓ Đã có:</span> {khop.join(", ") || "—"}</div>
      <div><span className="chu-do">✕ Còn thiếu:</span> {thieu.join(", ") || "—"}</div>
      <p className="chu-nhat nho">
        Đây là so khớp tự động giữa CV của bạn và tiêu chí công khai, <b>không phải điểm đánh giá</b>. Quyết định mời
        phỏng vấn do chuyên viên tuyển dụng đưa ra.
      </p>
    </div>
  );
}

function CvCuaToi() {
  const qc = useQueryClient();
  const ds = useQuery({ queryKey: ["ho-so-cv"], queryFn: () => goi<HoSoCV[]>("/ho-so-cv") });
  const [loi, setLoi] = useState<unknown>(null);
  const xoa = useMutation({
    mutationFn: (id: string) => goi(`/ho-so-cv/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ho-so-cv"] }),
  });
  return (
    <>
      <h3>CV của tôi</h3>
      {ds.isPending ? <DangTai /> : (
        <ul className="ds-cv doc">
          {ds.data?.map((cv) => (
            <li key={cv.cv_id}>
              <div>📄 {cv.ten_tep}</div>
              <div className="chu-nhat nho">Phiên bản {cv.phien_ban} • {ngay(cv.ngay_tai_len)}</div>
              <div className="hang-nut">
                <button className="nut-chu" onClick={() => moCvGoc(cv.cv_id, cv.dinh_dang).catch(setLoi)}>Xem</button>
                <button className="nut-chu chu-do" disabled={xoa.isPending}
                        onClick={() => confirm(`Xoá ${cv.ten_tep}? Đơn đã nộp bằng CV này vẫn giữ nguyên.`) && xoa.mutate(cv.cv_id)}>Xoá</button>
              </div>
            </li>
          ))}
          {ds.data?.length === 0 && <li className="chu-nhat">Chưa có CV nào.</li>}
        </ul>
      )}
      <ThongBaoLoi loi={loi ?? xoa.error} />
      <TaiCv />
      <p className="chu-nhat nho">
        Cập nhật CV: tải bản mới lên rồi dùng nó cho lần ứng tuyển sau. Đơn đã nộp giữ CV lúc nộp.
      </p>
    </>
  );
}

/** Ứng viên tự yêu cầu xoá dữ liệu (Luật Bảo vệ dữ liệu cá nhân 2025, Điều 4; 0017). Không hoàn tác được: đòi mật khẩu và gõ XOA. Còn đơn chưa khép
 * thì API từ chối (409) — rút hồ sơ trước. */
function XoaDuLieu({ conDon }: { conDon: number }) {
  const { dangXuat } = usePhien();
  const [mo, setMo] = useState(false);
  const [matKhau, setMatKhau] = useState("");
  const [xacNhan, setXacNhan] = useState("");
  const xoa = useMutation({
    mutationFn: () => goi<{ da_xoa: boolean }>("/xac-thuc/xoa-du-lieu", { body: { mat_khau: matKhau, xac_nhan: xacNhan } }),
    onSuccess: async () => {
      window.alert("Đã xoá dữ liệu của bạn: tài khoản, CV và thông tin liên hệ đã được ẩn danh, tệp CV bị xoá trong vài phút.");
      await dangXuat();
    },
  });
  return (
    <div className="xoa-du-lieu">
      <h3>Dữ liệu của tôi</h3>
      <p className="chu-nhat nho">Hồ sơ được giữ tới khi bạn không hoạt động một thời gian rồi tự ẩn danh. Bạn có thể yêu cầu xoá ngay.</p>
      <button className="nut-chu chu-do" onClick={() => setMo(true)}>Xoá tài khoản và dữ liệu…</button>
      <HopThoai mo={mo} tieuDe="Xoá tài khoản và dữ liệu" onDong={() => setMo(false)}>
        <form onSubmit={(e) => { e.preventDefault(); xoa.mutate(); }}>
          <p>Hệ thống sẽ <b>ẩn danh ngay</b> họ tên, email, số điện thoại, ngày sinh, địa chỉ; xoá các CV đã tải lên (tệp gốc bị
            xoá trong vài phút) và đăng xuất mọi thiết bị. Đơn đã khép chỉ còn lại dưới dạng ẩn danh để thống kê. <b>Không hoàn tác
            được</b> — muốn dùng lại phải đăng ký tài khoản mới.</p>
          {conDon > 0 && <div className="hop-bao vang nho">Bạn còn {conDon} đơn chưa khép. Rút hồ sơ trước (đơn đã trúng tuyển: liên hệ
            bộ phận tuyển dụng) rồi mới xoá được.</div>}
          <label>Mật khẩu<input type="password" required autoComplete="current-password" value={matKhau}
                                onChange={(e) => setMatKhau(e.target.value)} /></label>
          <label>Gõ <b>XOA</b> để xác nhận<input required value={xacNhan} onChange={(e) => setXacNhan(e.target.value)} /></label>
          <ThongBaoLoi loi={xoa.error} />
          <button type="submit" className="nut nut-nguy-hiem" disabled={xoa.isPending || xacNhan.trim().toUpperCase() !== "XOA"}>
            Xoá vĩnh viễn</button>
        </form>
      </HopThoai>
    </div>
  );
}
