/** Một tin tuyển dụng, ba thẻ như Hình 14: Thông tin tin / Tiêu chí / Ứng viên. */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { goi } from "../../api/client";
import type { TrangThaiViTri, ViTri } from "../../api/kieu";
import { KHOA, usePhongBan, useThongKe, useViTri } from "../../api/truy_van";
import { DangTai, DuongDan, HopThoai, Nhan, ThongBaoLoi } from "../../components/chung";
import { luong, ngay, TRANG_THAI_VI_TRI } from "../../nhan";
import { usePhien } from "../../phien";
import BangXepHang from "./BangXepHang";
import DangKenhKhac from "./DangKenhKhac";
import { MAU_TIN } from "./DanhSachTin";
import FormTin from "./FormTin";
import NhapCV from "./NhapCV";
import TieuChi from "./TieuChi";

const NUT_TIN: Partial<Record<TrangThaiViTri, string>> = {
  cho_duyet: "Gửi trưởng bộ phận duyệt",
  nhap: "Sửa lại (đưa về nháp)",
  tam_dung: "Tạm dừng nhận hồ sơ",
  da_dong: "Đóng tin",
};

export default function ChiTietTin() {
  const { id = "", the = "thong-tin" } = useParams();
  const { toi } = usePhien();
  const vt = useViTri(id);
  const tk = useThongKe(id, the === "ung-vien");
  const pb = usePhongBan();
  const qc = useQueryClient();
  const [tuChoi, setTuChoi] = useState(false);
  const [lyDo, setLyDo] = useState("");

  const doi = useMutation({
    mutationFn: (d: { duyet?: boolean; lyDo?: string; trangThai?: TrangThaiViTri }) =>
      d.duyet !== undefined
        ? goi<ViTri>(`/vi-tri/${id}/duyet`, { body: { dong_y: d.duyet, ly_do: d.lyDo } })
        : goi<ViTri>(`/vi-tri/${id}/trang-thai`, { body: { trang_thai: d.trangThai } }),
    onSuccess: () => {
      setTuChoi(false);
      qc.invalidateQueries({ queryKey: ["vi-tri"] });
    },
  });

  if (vt.isPending) return <DangTai />;
  if (vt.error) return <ThongBaoLoi loi={vt.error} />;
  const t = vt.data;
  const tenPb = pb.data?.find((p) => p.phong_ban_id === t.phong_ban_id)?.ten_phong_ban;
  const chuyen = t.chuyen_duoc ?? [];
  const laTruong = toi?.vai_tro === "dis_truong_bo_phan";

  const nut = [];
  if (laTruong && t.trang_thai === "cho_duyet") {
    nut.push(<button key="duyet" className="nut nut-chinh" disabled={doi.isPending}
                     onClick={() => doi.mutate({ duyet: true })}>✓ Duyệt và đăng tin</button>);
    nut.push(<button key="tc" className="nut nut-nguy-hiem" onClick={() => setTuChoi(true)}>Từ chối</button>);
  } else {
    for (const den of chuyen) {
      if (den === "dang_dang") {
        nut.push(<button key={den} className="nut nut-chinh" disabled={doi.isPending}
                         onClick={() => doi.mutate({ trangThai: den })}>Đăng lại</button>);
      } else if (NUT_TIN[den]) {
        nut.push(<button key={den} className={`nut ${den === "da_dong" ? "nut-nguy-hiem" : den === "cho_duyet" ? "nut-chinh" : ""}`}
                         disabled={doi.isPending}
                         onClick={() => (den !== "da_dong" || confirm("Đóng tin? Tin đã đóng không mở lại được."))
                           && doi.mutate({ trangThai: den })}>{NUT_TIN[den]}</button>);
      }
    }
  }

  return (
    <>
      <DuongDan cac={[{ chu: "Tin tuyển dụng", toi: "/tin" }, { chu: `${t.tieu_de} (${t.ma_vi_tri})` }]} />
      <div className="dau-muc">
        <div>
          <h1>{t.tieu_de}</h1>
          <p className="chu-nhat">
            {tenPb && <>{tenPb} • </>}
            <Nhan mau={MAU_TIN[t.trang_thai]}>{TRANG_THAI_VI_TRI[t.trang_thai]}</Nhan>
            {tk.data && <> • {tk.data.tong} hồ sơ đã nộp</>}
          </p>
        </div>
        <div className="hang-nut">{nut}</div>
      </div>
      <ThongBaoLoi loi={doi.error} />
      {t.trang_thai === "bi_tu_choi" && t.ly_do_tu_choi && (
        <div className="hop-bao loi">Trưởng bộ phận từ chối tin: “{t.ly_do_tu_choi}”. Sửa lại rồi gửi duyệt lần nữa.</div>
      )}
      <div className="the-tab" role="tablist">
        <Link role="tab" aria-selected={the === "thong-tin"} to={`/tin/${id}`}>Thông tin tin</Link>
        <Link role="tab" aria-selected={the === "tieu-chi"} to={`/tin/${id}/tieu-chi`}>Tiêu chí ({t.tieu_chi?.length ?? 0})</Link>
        <Link role="tab" aria-selected={the === "ung-vien"} to={`/tin/${id}/ung-vien`}>Ứng viên ({tk.data?.tong ?? "…"})</Link>
        {toi?.vai_tro !== "dis_quan_tri" && (
          <Link role="tab" aria-selected={the === "nhap-cv"} to={`/tin/${id}/nhap-cv`}>Nhập CV</Link>
        )}
      </div>
      {the === "thong-tin" && <ThongTinTin t={t} />}
      {the === "tieu-chi" && <TieuChi vt={t} soHoSo={tk.data?.tong ?? 0} />}
      {the === "ung-vien" && <BangXepHang vt={t} />}
      {the === "nhap-cv" && <NhapCV vt={t} />}

      <HopThoai mo={tuChoi} tieuDe="Từ chối tin tuyển dụng" onDong={() => setTuChoi(false)}>
        <form onSubmit={(e) => { e.preventDefault(); doi.mutate({ duyet: false, lyDo }); }}>
          <label>Lý do (chuyên viên tuyển dụng sẽ thấy)
            <textarea required rows={4} value={lyDo} onChange={(e) => setLyDo(e.target.value)} />
          </label>
          <ThongBaoLoi loi={doi.error} />
          <div className="hang-nut">
            <button type="submit" className="nut nut-nguy-hiem" disabled={doi.isPending || !lyDo.trim()}>Từ chối tin</button>
            <button type="button" className="nut" onClick={() => setTuChoi(false)}>Huỷ</button>
          </div>
        </form>
      </HopThoai>
    </>
  );
}

function ThongTinTin({ t }: { t: ViTri }) {
  const { toi } = usePhien();
  const [sua, setSua] = useState(false);
  const qc = useQueryClient();
  const suaDuoc = toi?.vai_tro === "dis_tuyen_dung" && (t.trang_thai === "nhap" || t.trang_thai === "bi_tu_choi");
  if (sua) {
    return (
      <FormTin ban={t} coPhongBan={false} nutLuu="Lưu thay đổi" onHuy={() => setSua(false)} onLuu={async (d) => {
        const moi = await goi<ViTri>(`/vi-tri/${t.vi_tri_id}`, { method: "PATCH", body: d });
        qc.setQueryData(KHOA.viTri(t.vi_tri_id), { ...moi, chuyen_duoc: t.chuyen_duoc });
        qc.invalidateQueries({ queryKey: ["vi-tri"] });
        setSua(false);
      }} />
    );
  }
  return (
    <>
    <div className="the">
      <dl className="bang-mo-ta">
        <dt>Mã tin</dt><dd>{t.ma_vi_tri}</dd>
        <dt>Số lượng</dt><dd>{t.so_luong_can_tuyen}</dd>
        <dt>Mức lương</dt><dd>{luong(t.muc_luong_tu, t.muc_luong_den)}</dd>
        <dt>Địa điểm</dt><dd>{t.dia_diem ?? "—"}</dd>
        <dt>Hạn nộp</dt><dd>{ngay(t.han_nop_ho_so)}</dd>
        <dt>Ngày đăng</dt><dd>{ngay(t.ngay_dang)}</dd>
      </dl>
      <h3>Mô tả công việc</h3>
      <p className="giu-dong">{t.mo_ta_cong_viec}</p>
      {t.yeu_cau && <><h3>Yêu cầu</h3><p className="giu-dong">{t.yeu_cau}</p></>}
      {t.quyen_loi && <><h3>Quyền lợi</h3><p className="giu-dong">{t.quyen_loi}</p></>}
      {suaDuoc && <button className="nut" onClick={() => setSua(true)}>Sửa nội dung tin</button>}
      {!suaDuoc && toi?.vai_tro === "dis_tuyen_dung" && (
        <p className="chu-nhat">Tin đã gửi duyệt hoặc đã đăng thì không sửa nội dung được nữa; tiêu chí vẫn sửa được ở thẻ Tiêu chí.</p>
      )}
    </div>
    {t.trang_thai !== "da_dong" && <DangKenhKhac t={t} />}
    </>
  );
}
