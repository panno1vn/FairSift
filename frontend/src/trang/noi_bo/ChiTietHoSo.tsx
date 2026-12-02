/** Chi tiết hồ sơ ứng viên (Hình 15, UC-10): hai cột điểm, bốn thanh thành phần, cách khớp từng kỹ năng,
 * thông tin AI trích xuất, và các nút chuyển trạng thái mà vai trò hiện tại được phép (backend trả về). */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";

import { goi } from "../../api/client";
import type { ChiTietDon, KetQuaCham, TrangThaiDon } from "../../api/kieu";
import { KHOA, moCvGoc } from "../../api/truy_van";
import { CanhBaoAI, DangTai, DuongDan, HopThoai, ThongBaoLoi } from "../../components/chung";
import { SoVoiBanAI, SuaThongTin, TEN_NGUON_THONG_TIN } from "../../components/SuaThongTin";
import { CACH_KHOP, ngay, NUT_CHUYEN, so, TEN_NGUON, TRANG_THAI_DON, type NhomTrongSo } from "../../nhan";
import { usePhien } from "../../phien";
import BaoSai from "./BaoSai";
import { KhungPhongVan, usePhongVan } from "./PhongVan";

const THANH: { k: NhomTrongSo; ten: string; cot: keyof KetQuaCham; nhan: string }[] = [
  { k: "kn", ten: "Kỹ năng", cot: "diem_ky_nang", nhan: "Kỹ năng" },
  { k: "nam", ten: "Kinh nghiệm", cot: "diem_kinh_nghiem", nhan: "Kinh nghiệm" },
  { k: "hoc", ten: "Học vấn", cot: "diem_hoc_van", nhan: "Học vấn" },
  { k: "nn", ten: "Ngoại ngữ", cot: "diem_ngoai_ngu", nhan: "Ngoại ngữ" },
];
/** Chuyển cần xác nhận và cho ghi chú: các quyết định khép đơn lại. */
const CAN_XAC_NHAN: TrangThaiDon[] = ["khong_trung_tuyen", "trung_tuyen", "khong_phan_hoi", "ung_vien_tu_choi"];
/** Chỉ hai kết cục này có thư báo kết quả — và chỉ khi người bấm chọn gửi (API mặc định không gửi). */
const CO_THU_KET_QUA: TrangThaiDon[] = ["khong_trung_tuyen", "trung_tuyen"];

/** Câu giải thích worker sinh ra có một dòng "• Kỹ năng (40%): …" cho mỗi thành phần — lấy phần sau dấu ":". */
function dongGiaiThich(giaiThich: string | undefined, nhan: string): string {
  const d = giaiThich?.split("\n").find((x) => x.replace(/^•\s*/, "").startsWith(nhan));
  return d ? d.slice(d.indexOf(":") + 1).trim() : "";
}

export default function ChiTietHoSo() {
  const { id = "" } = useParams();
  const { toi } = usePhien();
  const qc = useQueryClient();
  const ct = useQuery({
    queryKey: KHOA.don(id),
    queryFn: () => goi<ChiTietDon>(`/don/${id}`),
    refetchInterval: (q) => (q.state.data && ["moi_nop", "dang_sang_loc"].includes(q.state.data.don.trang_thai_don) ? 5000 : false),
  });
  const pv = usePhongVan(id);
  const [xacNhan, setXacNhan] = useState<TrangThaiDon | null>(null);
  const [guiThu, setGuiThu] = useState(true);
  const [ghiChu, setGhiChu] = useState("");
  const [baoSai, setBaoSai] = useState(false);
  const [loiCv, setLoiCv] = useState<unknown>(null);
  const [dangSua, setDangSua] = useState(false);
  const chuyen = useMutation({
    mutationFn: ({ den, ghiChu, guiThu }: { den: TrangThaiDon; ghiChu?: string; guiThu?: boolean }) =>
      den === "dang_sang_loc"
        ? goi(`/don/${id}/cham-lai`, { method: "POST" })
        : goi(`/don/${id}/trang-thai`, { body: { trang_thai: den, ghi_chu: ghiChu || null, gui_thu: !!guiThu } }),
    onSuccess: () => {
      setXacNhan(null);
      setGhiChu("");
      setGuiThu(true);
      qc.invalidateQueries({ queryKey: KHOA.don(id) });
      if (ct.data) qc.invalidateQueries({ queryKey: ["vi-tri", ct.data.don.vi_tri_id] });
      qc.invalidateQueries({ queryKey: ["kiem-tra-tay"] });
    },
  });

  if (ct.isPending) return <DangTai />;
  if (ct.error) return <ThongBaoLoi loi={ct.error} />;
  const d = ct.data;
  const ctDon = d.don;
  const congThuc = d.ket_qua.find((k) => k.nguon_cham === "cong_thuc");
  const moHinh = d.ket_qua.find((k) => k.nguon_cham === "mo_hinh");
  const ts = (congThuc?.trong_so_da_dung ?? {}) as Record<string, number>;
  const knCongThuc = d.chi_tiet_ky_nang.filter((k) => k.nguon_cham === "cong_thuc" && k.ky_nang);
  const tx = d.trich_xuat;
  const coGhiChu = knCongThuc.some((k) => k.ghi_chu);

  return (
    <>
      <DuongDan cac={[
        { chu: "Tin tuyển dụng", toi: "/tin" },
        { chu: ctDon.vi_tri, toi: `/tin/${ctDon.vi_tri_id}` },
        { chu: "Bảng xếp hạng", toi: `/tin/${ctDon.vi_tri_id}/ung-vien` },
        { chu: ctDon.ung_vien },
      ]} />
      <div className="dau-muc">
        <div>
          <h1>{ctDon.ung_vien} – {ctDon.vi_tri}</h1>
          <p className="chu-nhat">
            Nộp {ngay(ctDon.ngay_nop)} qua {TEN_NGUON[ctDon.nguon_ung_tuyen] ?? "trang công ty"} • Trạng thái:{" "}
            {ctDon.trang_thai_don === "can_kiem_tra_tay"
              ? <span className="co-kiem-tra">⚑ Cần kiểm tra tay{tx?.ly_do_kiem_tra_tay ? ` — ${tx.ly_do_kiem_tra_tay}` : ""}</span>
              : <b>{TRANG_THAI_DON[ctDon.trang_thai_don]}</b>}
            {ctDon.trang_thai_don === "da_phong_van" && toi?.vai_tro === "dis_tuyen_dung"
              && <> — chờ trưởng bộ phận ra quyết định tuyển dụng</>}
          </p>
        </div>
        <div className="hang-nut">
          <button className="nut" onClick={() => moCvGoc(d.cv_id).catch(setLoiCv)}>Xem CV gốc</button>
          {d.chuyen_duoc.map((den) => {
            const n = NUT_CHUYEN[den];
            // Kết quả sau phỏng vấn (trúng tuyển, không trúng tuyển) đi qua "Ra quyết định tuyển dụng" ở khung Phỏng
            // vấn bên dưới: quyết định của trưởng bộ phận, có lý do, đứng tên, có phiếu đánh giá trước mặt — API và
            // trigger cũng chặn đường tắt (0019). "Đã phỏng vấn xong" chỉ khi có buổi phỏng vấn đã xong (API cũng kiểm).
            if (!n || den === "trung_tuyen"
                || (den === "khong_trung_tuyen" && ctDon.trang_thai_don === "da_phong_van")
                || (den === "da_phong_van" && !pv.data?.lich.some((l) => l.trang_thai === "hoan_thanh"))) {
              return null;
            }
            return (
              <button key={den} className={`nut ${n.kieu === "chinh" ? "nut-chinh" : n.kieu === "nguy_hiem" ? "nut-nguy-hiem" : ""}`}
                      disabled={chuyen.isPending}
                      onClick={() => (CAN_XAC_NHAN.includes(den) ? setXacNhan(den) : chuyen.mutate({ den }))}>
                {n.nhan}
              </button>
            );
          })}
        </div>
      </div>
      <ThongBaoLoi loi={chuyen.error ?? loiCv} />

      <div className="hai-cot rong-trai">
        <div>
          <div className="hai-the">
            <div className={`the the-diem ${congThuc ? "" : "mo"}`}>
              <div className="nhan-the">ĐIỂM THEO CÔNG THỨC (cột chính)</div>
              {congThuc ? (
                <>
                  <div><span className="diem-lon">{so(congThuc.diem_tong, 0)}</span> / 100 &nbsp; hạng <b>{congThuc.thu_hang ?? "—"}</b></div>
                  {congThuc.dat_tieu_chi_bat_buoc
                    ? <div className="chu-xanh">Đạt mọi tiêu chí bắt buộc</div>
                    : <ul className="chu-do nho">{(congThuc.ly_do_khong_dat ?? []).map((x) => <li key={x}>{x}</li>)}</ul>}
                </>
              ) : <div className="chu-nhat">Chưa có điểm — {ctDon.trang_thai_don === "can_kiem_tra_tay" ? "cần kiểm tra tay" : "đang chấm"}.</div>}
            </div>
            <div className="the the-mo-hinh">
              <div className="nhan-the">GỢI Ý CỦA MÔ HÌNH XẾP HẠNG</div>
              {moHinh ? (
                <>
                  <div className="diem-nhat">hạng {moHinh.thu_hang ?? "—"} <span className="nho">({so(moHinh.diem_tong, 1)} điểm)</span></div>
                  <div className="chu-nhat nho">Chỉ để đối chiếu — chuyên viên điều khiển cột công thức bằng trọng số.</div>
                </>
              ) : <div className="chu-nhat nho">Mô hình chưa bật hoặc chưa chấm hồ sơ này.</div>}
            </div>
          </div>

          {/* Thành phần trọng số 0 không đóng góp gì — vẽ thanh cho nó chỉ gây hiểu nhầm. */}
          {congThuc && THANH.filter((t) => Number(ts[t.k] ?? 0) > 0).map((t) => {
            const w = Number(ts[t.k] ?? 0);
            const diem = Number(congThuc[t.cot] ?? 0);
            return (
              <div key={t.k} className="dong-thanh">
                <b>{t.ten} ({so(w * 100, 0)}%)</b>
                <div className="thanh"><div style={{ width: `${Math.min(100, diem)}%` }} /></div>
                <span className="so">{so(diem * w, 1)} / {so(w * 100, 0)}</span>
                <span className="chu-nhat">{dongGiaiThich(congThuc.giai_thich, t.nhan)}</span>
              </div>
            );
          })}

          {knCongThuc.length > 0 && (
            <table className="bang">
              <thead><tr><th>Kỹ năng yêu cầu</th><th>Loại</th><th>Cách khớp</th><th>Mức khớp</th><th>Đóng góp</th>{coGhiChu && <th>Ghi chú</th>}</tr></thead>
              <tbody>
                {knCongThuc.map((k) => (
                  <tr key={k.ky_nang}>
                    <td>{k.ky_nang}</td>
                    <td>{k.bat_buoc ? "Bắt buộc" : "Ưu tiên"}</td>
                    <td className={k.cach_khop === "khong_khop" ? "chu-do" : ""}>{CACH_KHOP[k.cach_khop] ?? k.cach_khop}</td>
                    <td className="so">{so(k.muc_khop, 2)}</td>
                    <td className="so">{k.diem_dong_gop > 0 ? "+" : ""}{so(k.diem_dong_gop, 1)}</td>
                    {coGhiChu && <td className="chu-nhat nho">{k.ghi_chu}</td>}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {moHinh?.giai_thich && <p className="chu-nhat nho giu-dong">{moHinh.giai_thich}</p>}
        </div>

        <aside className="the khung-ben">
          <h3>
            Thông tin dùng để chấm{" "}
            {tx && (tx.nguon_trich_xuat === "ai_trich_xuat"
              ? <span className="chu-nhat nho">(hệ thống đọc, độ tin cậy {so(tx.do_tin_cay, 2)})</span>
              : <span className="nhan-sua">✎ {TEN_NGUON_THONG_TIN[tx.nguon_trich_xuat]}</span>)}
          </h3>
          {dangSua ? (
            <SuaThongTin cvId={d.cv_id} banDau={d.ban_trich} chuyenVien onHuy={() => setDangSua(false)}
                         onXong={() => {
                           setDangSua(false);
                           qc.invalidateQueries({ queryKey: KHOA.don(id) });
                           qc.invalidateQueries({ queryKey: ["vi-tri", ctDon.vi_tri_id] });
                           qc.invalidateQueries({ queryKey: ["kiem-tra-tay"] });
                         }} />
          ) : !tx || !d.ban_trich ? (
            <p className="chu-nhat">Hệ thống {ctDon.trang_thai_don === "can_kiem_tra_tay" ? "không đọc được" : "chưa đọc xong"} CV
              này{d.sua_trich_duoc ? " — mở CV gốc rồi bổ sung thông tin để hồ sơ được chấm." : "."}</p>
          ) : (
            <>
              <p><b>Kinh nghiệm:</b> {d.ban_trich.so_nam_kinh_nghiem != null ? `${so(d.ban_trich.so_nam_kinh_nghiem, 1)} năm` : "(không rõ)"}
                {" • "}<b>Học vấn:</b> {d.ban_trich.ten_bac ?? "(không rõ)"}</p>
              <p><b>Kỹ năng:</b> {d.ky_nang.map((k) => k.ten_chuan ?? k.ten_tho).join(", ") || "(không thấy)"}</p>
              <p><b>Ngoại ngữ:</b> {d.ngoai_ngu.length
                ? d.ngoai_ngu.map((n) => [n.ten_ngon_ngu, n.ten_chung_chi, n.diem_chung_chi].filter(Boolean).join(" ")).join("; ")
                : "(không có)"}</p>
              {d.ban_trich.nguon_trich_xuat !== "ai_trich_xuat" && (
                <div className="hop-bao nho">
                  ✎ <b>{d.nguoi_sua}</b> sửa{d.ban_trich.ngay_sua ? ` ngày ${ngay(d.ban_trich.ngay_sua)}` : ""}
                  {d.ban_trich.ghi_chu_sua && <> — “{d.ban_trich.ghi_chu_sua}”</>}
                  {d.ban_trich.nguon_trich_xuat === "ung_vien_sua" && <div>Thông tin ứng viên tự khai — đối chiếu với CV gốc.</div>}
                  <SoVoiBanAI ai={d.ban_ai} moi={d.ban_trich} />
                </div>
              )}
              {tx.can_kiem_tra_tay && (
                <div className="hop-bao vang nho">
                  ⚑ {tx.ly_do_kiem_tra_tay ?? "Độ tin cậy trích xuất thấp"}. Mở CV gốc để đối chiếu: thông tin sai hoặc thiếu thì
                  bấm “Sửa / bổ sung thông tin” (hồ sơ tự chấm lại); đúng rồi thì bấm “Đã kiểm tra — chấm lại”.
                </div>
              )}
              <p className="chu-nhat nho">Ngày trích xuất: {ngay(tx.ngay_trich_xuat)}</p>
            </>
          )}
          <div className="hang-nut">
            {d.sua_trich_duoc && !dangSua && (
              <button className="nut" onClick={() => setDangSua(true)}>Sửa / bổ sung thông tin</button>
            )}
            {toi?.vai_tro === "dis_tuyen_dung" && d.ket_qua.length > 0 && (
              <button className="nut nut-nguy-hiem" onClick={() => setBaoSai(true)}>Báo sai kết quả</button>
            )}
          </div>
          <p className="chu-nhat nho">Bấm “Xem CV gốc” được ghi vào <i>audit.nhat_ky_truy_cap_cv</i> (ai xem, lúc nào).</p>
        </aside>
      </div>
      <KhungPhongVan donId={id} viTriId={ctDon.vi_tri_id} ungVien={ctDon.ung_vien} />
      <CanhBaoAI />

      <BaoSai ketQua={d.ket_qua} mo={baoSai} onDong={() => setBaoSai(false)} />
      <HopThoai mo={!!xacNhan} tieuDe={xacNhan ? NUT_CHUYEN[xacNhan]?.nhan ?? "" : ""} onDong={() => setXacNhan(null)}>
        {xacNhan && (
          <form onSubmit={(e) => {
            e.preventDefault();
            chuyen.mutate({ den: xacNhan, ghiChu, guiThu: CO_THU_KET_QUA.includes(xacNhan) && guiThu });
          }}>
            <p>Chuyển hồ sơ của <b>{ctDon.ung_vien}</b> sang “{TRANG_THAI_DON[xacNhan]}”?</p>
            {CO_THU_KET_QUA.includes(xacNhan) && (
              <label className="dong-chon">
                <input type="checkbox" checked={guiThu} onChange={(e) => setGuiThu(e.target.checked)} />
                <span>
                  Gửi thư báo kết quả cho ứng viên (“{xacNhan === "trung_tuyen" ? "trúng tuyển" : "chưa phù hợp lần này"}”).
                  Thư không có điểm hay thứ hạng; bỏ chọn nếu muốn báo sau.
                </span>
              </label>
            )}
            {toi?.vai_tro === "dis_tuyen_dung" && (
              <label>Ghi chú nội bộ (tuỳ chọn)
                <textarea rows={3} maxLength={2000} value={ghiChu} onChange={(e) => setGhiChu(e.target.value)} />
              </label>
            )}
            <ThongBaoLoi loi={chuyen.error} />
            <div className="hang-nut">
              <button type="submit" className={`nut ${xacNhan === "trung_tuyen" ? "nut-chinh" : "nut-nguy-hiem"}`} disabled={chuyen.isPending}>Xác nhận</button>
              <button type="button" className="nut" onClick={() => setXacNhan(null)}>Huỷ</button>
            </div>
          </form>
        )}
      </HopThoai>
    </>
  );
}
