/** Ứng tuyển ba bước (Hình 16, UC-04/05): chọn CV → kiểm tra thông tin hệ thống đọc được → nộp. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { goi, LoiApi } from "../../api/client";
import type { HoSoCV } from "../../api/kieu";
import { moCvGoc } from "../../api/truy_van";
import { DangTai, DuongDan, ThongBaoLoi } from "../../components/chung";
import { SuaThongTin } from "../../components/SuaThongTin";
import { ngay, so } from "../../nhan";
import { docNguon } from "../../nguon";
import { useTinCongKhai } from "./ChiTietViecLam";
import TaiCv from "./TaiCv";
import TieuChiCongKhai from "./TieuChiCongKhai";

const DANG_DOC = ["cho_xu_ly", "dang_xu_ly", "cho_xu_ly_lai"];

export default function UngTuyen() {
  const { ma = "" } = useParams();
  const vt = useTinCongKhai(ma);
  const [cvId, setCvId] = useState<string | null>(null);
  const [daNop, setDaNop] = useState(false);
  const buoc = daNop ? 3 : cvId ? 2 : 1;

  if (vt.isPending) return <DangTai />;
  if (vt.error) return <ThongBaoLoi loi={vt.error} />;
  const t = vt.data;
  return (
    <>
      <DuongDan cac={[{ chu: "Việc làm", toi: "/viec-lam" }, { chu: t.tieu_de, toi: `/viec-lam/${encodeURIComponent(ma)}` },
                      { chu: "Ứng tuyển" }]} />
      <h1>{buoc === 2 ? "Kiểm tra thông tin trước khi nộp" : "Ứng tuyển"} – {t.tieu_de}</h1>
      <ol className="cac-buoc">
        {["Chọn CV", "Kiểm tra thông tin", "Nộp hồ sơ"].map((b, i) => (
          <li key={b} className={i + 1 < buoc ? "xong" : i + 1 === buoc ? "dang" : ""}>
            {"①②③"[i]} {b}{i + 1 < buoc && " ✓"}
          </li>
        ))}
      </ol>
      {buoc === 1 && <ChonCv onChon={setCvId} />}
      {buoc === 2 && cvId && (
        <div className="ba-cot">
          <KiemTraCv cvId={cvId} viTriId={t.vi_tri_id} onQuayLai={() => setCvId(null)} onDaNop={() => setDaNop(true)} />
          <aside className="the khung-ben"><TieuChiCongKhai tieuChi={t.tieu_chi ?? []} /></aside>
        </div>
      )}
      {buoc === 3 && (
        <div className="the hop-bao xanh">
          <h3>Đã nhận hồ sơ ✓</h3>
          <p>Hệ thống đang xem xét hồ sơ của bạn. Theo dõi trạng thái ở trang <Link to="/ho-so-cua-toi">Hồ sơ của tôi</Link>.</p>
        </div>
      )}
    </>
  );
}

function ChonCv({ onChon }: { onChon: (id: string) => void }) {
  const ds = useQuery({ queryKey: ["ho-so-cv"], queryFn: () => goi<HoSoCV[]>("/ho-so-cv") });
  return (
    <div className="the">
      <h3>Chọn CV để nộp</h3>
      <ThongBaoLoi loi={ds.error} />
      {ds.isPending ? <DangTai /> : ds.data?.length ? (
        <ul className="ds-cv">
          {ds.data.map((cv) => (
            <li key={cv.cv_id}>
              <span>📄 <b>{cv.ten_tep}</b> <span className="chu-nhat nho">phiên bản {cv.phien_ban} • tải lên {ngay(cv.ngay_tai_len)}</span></span>
              <button className="nut nut-chinh" onClick={() => onChon(cv.cv_id)}>Dùng CV này ›</button>
            </li>
          ))}
        </ul>
      ) : <p className="chu-nhat">Bạn chưa có CV nào trên hệ thống.</p>}
      <TaiCv onXong={(cv) => onChon(cv.cv_id)} />
    </div>
  );
}

function KiemTraCv({ cvId, viTriId, onQuayLai, onDaNop }: {
  cvId: string; viTriId: string; onQuayLai: () => void; onDaNop: () => void;
}) {
  const qc = useQueryClient();
  const [thu, setThu] = useState("");
  const nguon = docNguon();
  const [loiCv, setLoiCv] = useState<unknown>(null);
  const [dangSua, setDangSua] = useState(false);
  const cv = useQuery({
    queryKey: ["ho-so-cv", cvId],
    queryFn: () => goi<HoSoCV>(`/ho-so-cv/${cvId}`),
    refetchInterval: (q) => (q.state.data && DANG_DOC.includes(q.state.data.trang_thai_boc_tach) ? 2000 : false),
  });
  const nop = useMutation({
    mutationFn: () => goi("/don", {
      body: { vi_tri_id: viTriId, cv_id: cvId, thu_tuyen: thu.trim() || null, nguon: nguon ?? "trang_cong_ty" },
    }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["don-cua-toi"] });
      onDaNop();
    },
  });

  if (cv.isPending) return <DangTai />;
  if (cv.error) return <ThongBaoLoi loi={cv.error} />;
  const c = cv.data;
  const tx = c.trich_xuat;
  const dangDoc = DANG_DOC.includes(c.trang_thai_boc_tach);
  const formSua = dangSua && (
    <SuaThongTin cvId={c.cv_id} banDau={tx?.chinh_sua ?? null} onHuy={() => setDangSua(false)}
                 onXong={() => { setDangSua(false); qc.invalidateQueries({ queryKey: ["ho-so-cv", cvId] }); }} />
  );
  return (
    <>
      <div className="the">
        <h3>CV của bạn</h3>
        <p>📄 {c.ten_tep} <span className="chu-nhat nho">• {so(c.kich_thuoc_byte / 1024, 0)} KB</span></p>
        <button className="nut" onClick={() => moCvGoc(c.cv_id, c.dinh_dang).catch(setLoiCv)}>Xem tệp</button>
        <ThongBaoLoi loi={loiCv} />
      </div>
      <div className="the">
        <p className="chu-nhat">Hệ thống đã đọc CV của bạn. Hãy kiểm tra trước khi nộp.</p>
        {dangDoc && <DangTai chu="Hệ thống đang đọc CV… (thường dưới 30 giây)" />}
        {c.trang_thai_boc_tach === "that_bai" && (
          <div className="hop-bao vang">
            Hệ thống chưa đọc được CV này{c.loi_gan_nhat ? ` (${c.loi_gan_nhat})` : ""}. Bạn vẫn nộp được — chuyên viên tuyển
            dụng sẽ xem trực tiếp CV gốc. Nếu có thể, hãy tải lên bản PDF hoặc DOCX — hoặc tự khai thông tin chính.
            {!tx && c.sua_duoc && !dangSua && (
              <div><button className="nut" onClick={() => setDangSua(true)}>Tự khai kinh nghiệm, kỹ năng…</button></div>
            )}
          </div>
        )}
        {!tx && formSua}
        {tx && dangSua && formSua}
        {tx && !dangSua && (
          <>
            <h4>Kỹ năng</h4>
            <div className="ds-chip">
              {tx.ky_nang.length ? tx.ky_nang.map((k) => <span key={k} className="chip">{k}</span>) : <span className="chu-nhat">(không thấy kỹ năng nào trong danh mục)</span>}
            </div>
            <h4>Kinh nghiệm</h4>
            <div className="o-doc">{tx.so_nam_kinh_nghiem != null ? `Khoảng ${so(tx.so_nam_kinh_nghiem, 1)} năm` : "(không xác định được)"}</div>
            <h4>Học vấn</h4>
            <div className="o-doc">{tx.bac_hoc ?? "(không xác định được)"}</div>
            <h4>Ngoại ngữ</h4>
            <div className="o-doc">
              {tx.ngoai_ngu.length
                ? tx.ngoai_ngu.map((n) => [n.ten_ngon_ngu, n.ten_chung_chi, n.diem_chung_chi].filter(Boolean).join(" • ")).join("; ")
                : "(không có)"}
            </div>
            {tx.can_kiem_tra_tay && (
              <div className="hop-bao vang nho">
                ⚠ Một số thông tin hệ thống đọc chưa chắc chắn{tx.ly_do_kiem_tra_tay ? `: ${tx.ly_do_kiem_tra_tay}` : ""}. Hồ sơ vẫn
                được xét bình thường — chuyên viên sẽ đối chiếu với CV gốc.
              </div>
            )}
            {tx.nguon_trich_xuat !== "ai_trich_xuat" && (
              <p className="chu-nhat nho">
                ✎ Thông tin này {tx.nguon_trich_xuat === "ung_vien_sua" ? "bạn đã sửa" : "nhà tuyển dụng đã bổ sung"}
                {tx.ngay_sua ? ` ngày ${ngay(tx.ngay_sua)}` : ""}.
              </p>
            )}
            <p className="chu-nhat nho">
              Thông tin sai hoặc thiếu?{" "}
              {c.sua_duoc
                ? <button className="nut-chu" onClick={() => setDangSua(true)}>Sửa thông tin</button>
                : "CV này đã dùng cho một đơn đang phỏng vấn — tải lên CV mới (Chọn CV khác) nếu cần."}
              {tx.nguon_van_ban === "ocr" && " CV dạng ảnh được đọc bằng nhận dạng ký tự, nên bản PDF/DOCX thường chính xác hơn."}
            </p>
          </>
        )}
        <label>Thư giới thiệu (tuỳ chọn)
          <textarea rows={3} maxLength={5000} value={thu} onChange={(e) => setThu(e.target.value)} />
        </label>
        <p className="nho">
          🔒 Họ tên, ngày sinh, giới tính, ảnh và tên công ty cũ <b>không được dùng</b> khi chấm hồ sơ. Chuyên viên tuyển
          dụng chỉ thấy chúng khi mở hồ sơ của bạn.
        </p>
        <ThongBaoLoi loi={nop.error} />
        {nop.error instanceof LoiApi && nop.error.ma === "da_nop" && (
          <p><Link to="/ho-so-cua-toi">Xem đơn đang có ở Hồ sơ của tôi</Link></p>
        )}
        <div className="hang-nut giua-hai-ben">
          <button className="nut" onClick={onQuayLai}>‹ Chọn CV khác</button>
          <button className="nut nut-chinh" disabled={nop.isPending} onClick={() => nop.mutate()}>
            {nop.isPending ? "Đang nộp…" : dangDoc ? "Nộp ngay, không chờ đọc xong" : "Nộp hồ sơ"}
          </button>
        </div>
      </div>
    </>
  );
}
