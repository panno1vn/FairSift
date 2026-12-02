/** Thẻ "Nhập CV" của một tin (kế hoạch cải tiến đợt 2, giai đoạn 1b): chuyên viên nhập CV tải về từ TopCV,
 * VietnamWorks, đính kèm email… Tải lên → hệ thống đọc họ tên / email / SĐT → chuyên viên xem, sửa, xác nhận → mỗi
 * dòng thành hồ sơ chờ kích hoạt + đơn ghi nguồn, chấm điểm như đơn tự nộp. Không bước nào tự loại hồ sơ. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { goi, LoiApi } from "../../api/client";
import type {
  DongLoNhap, KetQuaXacNhan, LoNhap, LoNhapTomTat, NguonUngTuyen, TrangThaiDongNhap, ViTri,
} from "../../api/kieu";
import { DangTai, Nhan, ThongBaoLoi, type MauNhan } from "../../components/chung";
import { chuanBiTep, SO_TEP_TOI_DA, type TepBiLoai } from "../../nhap_cv";
import { ngay, TEN_NGUON, TRANG_THAI_DONG_NHAP } from "../../nhan";
import { usePhien } from "../../phien";

const KENH_NHAP: NguonUngTuyen[] = ["topcv", "vietnamworks", "linkedin", "email", "facebook", "gioi_thieu", "khac"];
const MAU_DONG: Record<TrangThaiDongNhap, MauNhan> = {
  cho_doc: "xam", dang_doc: "tim", da_doc: "vang", loi_doc: "cam", da_nhap: "xanh-la", da_co_don: "xanh-duong",
  bo_qua: "xam",
};
const CHO_XAC_NHAN: TrangThaiDongNhap[] = ["da_doc", "loi_doc"];

function thongDiep(e: unknown): string {
  return e instanceof LoiApi || e instanceof Error ? e.message : "Lỗi không rõ";
}

export default function NhapCV({ vt }: { vt: ViTri }) {
  const { toi } = usePhien();
  const [ts, setTs] = useSearchParams();
  const [boLoai, setBoLoai] = useState<TepBiLoai[]>([]);
  const loId = ts.get("lo");
  const laChuyenVien = toi?.vai_tro === "dis_tuyen_dung";
  const nhanHoSo = vt.trang_thai === "dang_dang" || vt.trang_thai === "tam_dung";

  if (loId) {
    return (
      <>
        {boLoai.length > 0 && (
          <div className="hop-bao vang">
            <b>{boLoai.length} tệp không tải lên:</b>
            <ul className="nho">{boLoai.map((l, i) => <li key={i}>{l.ten} — {l.lyDo}</li>)}</ul>
          </div>
        )}
        <ChiTietLo loId={loId} sua={laChuyenVien} onVe={() => { setBoLoai([]); setTs({}); }} />
      </>
    );
  }
  return (
    <>
      {laChuyenVien && nhanHoSo && (
        <TaiLo viTriId={vt.vi_tri_id} maViTri={vt.ma_vi_tri} onXong={(id, loai) => { setBoLoai(loai); setTs({ lo: id }); }} />
      )}
      {laChuyenVien && !nhanHoSo && <div className="hop-bao">Chỉ nhập CV được vào tin đang đăng hoặc tạm dừng.</div>}
      <DanhSachLo viTriId={vt.vi_tri_id} onMo={(id) => setTs({ lo: id })} />
    </>
  );
}

function TaiLo({ viTriId, maViTri, onXong }: {
  viTriId: string; maViTri: string; onXong: (loId: string, loai: TepBiLoai[]) => void;
}) {
  const qc = useQueryClient();
  const [tep, setTep] = useState<File[]>([]);
  const [nguon, setNguon] = useState<NguonUngTuyen>("topcv");
  const [ghiChu, setGhiChu] = useState("");
  const [tienDo, setTienDo] = useState<{ da: number; tong: number } | null>(null);
  const [loi, setLoi] = useState<unknown>(null);
  const [keo, setKeo] = useState(false);

  async function gui() {
    setLoi(null);
    const { nhan, loai } = await chuanBiTep(tep);
    if (nhan.length === 0) {
      setLoi(new Error(loai.length ? `Không có tệp nào nhận được (${loai[0].ten}: ${loai[0].lyDo})` : "Chưa chọn tệp"));
      return;
    }
    try {
      const lo = await goi<LoNhap>(`/vi-tri/${viTriId}/lo-nhap`, {
        body: { nguon, so_tep: nhan.length, ghi_chu: ghiChu.trim() || null },
      });
      setTienDo({ da: 0, tong: nhan.length });
      // Tuần tự từng tệp: mỗi request ≤ 5 MB; một tệp lỗi (chữ ký lạ, trùng nội dung) không chặn tệp khác.
      for (const [i, t] of nhan.entries()) {
        try {
          await goi(`/lo-nhap/${lo.lo_id}/tep`, { tep: { ten: t.ten, duLieu: t.duLieu }, truong: { thu_tu: String(i + 1) } });
        } catch (e) {
          loai.push({ ten: t.ten, lyDo: thongDiep(e) });
        }
        setTienDo({ da: i + 1, tong: nhan.length });
      }
      qc.invalidateQueries({ queryKey: ["vi-tri", viTriId, "lo-nhap"] });
      onXong(lo.lo_id, loai);
    } catch (e) {
      setLoi(e);
    } finally {
      setTienDo(null);
    }
  }

  return (
    <div className="the">
      <h3>Nhập CV từ kênh khác</h3>
      <p className="chu-nhat nho">
        CV tải về từ TopCV, VietnamWorks, LinkedIn hay đính kèm email: chọn nhiều tệp hoặc một tệp ZIP (PDF, DOCX, JPG,
        PNG; tối đa {SO_TEP_TOI_DA} tệp, mỗi tệp 5 MB). Hệ thống đọc họ tên, email, số điện thoại để bạn kiểm lại trước
        khi nhập; sau đó hồ sơ được chấm như hồ sơ tự nộp — <b>không hồ sơ nào bị tự động loại</b>.
      </p>
      <p className="chu-nhat nho">
        Thư gửi tới hộp thư tuyển dụng có mã tin <b>[{maViTri}]</b> trong tiêu đề tự thành một lô nguồn “email” ở
        danh sách dưới (vài phút một lần, khi hộp thư đã được cấu hình); người tạo tin nhận thông báo.
      </p>
      <div
        className={`vung-tha${keo ? " dang-keo" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setKeo(true); }}
        onDragLeave={() => setKeo(false)}
        onDrop={(e) => { e.preventDefault(); setKeo(false); setTep([...tep, ...Array.from(e.dataTransfer.files)]); }}
      >
        <label className="nut">
          Chọn tệp…
          <input type="file" multiple hidden accept=".pdf,.docx,.jpg,.jpeg,.png,.zip"
                 onChange={(e) => { setTep([...tep, ...Array.from(e.target.files ?? [])]); e.target.value = ""; }} />
        </label>
        <span className="chu-nhat"> hoặc kéo thả vào đây</span>
        {tep.length > 0 && (
          <p className="nho">
            Đã chọn {tep.length} tệp: {tep.map((t) => t.name).join(", ")}{" "}
            <button type="button" className="nut-chu" onClick={() => setTep([])}>Bỏ chọn</button>
          </p>
        )}
      </div>
      <div className="hang-nut">
        <label>Nguồn của các CV này{" "}
          <select aria-label="Nguồn" value={nguon} onChange={(e) => setNguon(e.target.value as NguonUngTuyen)}>
            {KENH_NHAP.map((k) => <option key={k} value={k}>{TEN_NGUON[k]}</option>)}
          </select>
        </label>
        <input aria-label="Ghi chú lô" placeholder="Ghi chú (vd. tải về từ TopCV ngày 16/10)" value={ghiChu}
               maxLength={1000} onChange={(e) => setGhiChu(e.target.value)} />
        <button type="button" className="nut nut-chinh" disabled={!tep.length || tienDo !== null} onClick={gui}>
          {tienDo ? `Đang tải ${tienDo.da}/${tienDo.tong}…` : "Tải lên và đọc thông tin"}
        </button>
      </div>
      <ThongBaoLoi loi={loi} />
    </div>
  );
}

function DanhSachLo({ viTriId, onMo }: { viTriId: string; onMo: (id: string) => void }) {
  const ds = useQuery({
    queryKey: ["vi-tri", viTriId, "lo-nhap"],
    queryFn: () => goi<LoNhapTomTat[]>(`/vi-tri/${viTriId}/lo-nhap`),
  });
  if (ds.isPending) return <DangTai />;
  if (ds.error) return <ThongBaoLoi loi={ds.error} />;
  if (!ds.data.length) return <p className="chu-nhat">Chưa có lô nhập nào cho tin này.</p>;
  return (
    <table className="bang bang-lo-nhap">
      <thead>
        <tr><th>Ngày</th><th>Nguồn</th><th>Người nhập</th><th className="so">Tệp</th><th>Tình trạng</th><th /></tr>
      </thead>
      <tbody>
        {ds.data.map((l) => (
          <tr key={l.lo_id}>
            <td>{ngay(l.ngay_tao)}</td>
            <td>{TEN_NGUON[l.nguon_ung_tuyen]}</td>
            <td>{l.nguoi_nhap ?? "—"}</td>
            <td className="so">{l.so_dong}</td>
            <td className="nho">
              {l.dang_doc > 0 && <>{l.dang_doc} đang đọc · </>}
              {l.cho_xac_nhan > 0 && <b>{l.cho_xac_nhan} chờ xác nhận · </b>}
              {l.da_nhap} đã nhập{l.da_co_don > 0 && <> · {l.da_co_don} đã có đơn</>}
              {l.bo_qua > 0 && <> · {l.bo_qua} bỏ qua</>}
            </td>
            <td><button type="button" className="nut" onClick={() => onMo(l.lo_id)}>Mở</button></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

type Sua = { ho_ten: string; email: string; so_dien_thoai: string };

function ChiTietLo({ loId, sua, onVe }: { loId: string; sua: boolean; onVe: () => void }) {
  const qc = useQueryClient();
  const [nhap, setNhap] = useState<Record<string, Sua>>({});
  const [ketQua, setKetQua] = useState<Record<string, KetQuaXacNhan>>({});
  const lo = useQuery({
    queryKey: ["lo-nhap", loId],
    queryFn: () => goi<LoNhap>(`/lo-nhap/${loId}`),
    refetchInterval: (q) => (q.state.data?.dong?.some((d) => d.trang_thai === "cho_doc" || d.trang_thai === "dang_doc")
      ? 2000 : false),
  });

  const giaTri = (d: DongLoNhap): Sua => nhap[d.dong_id] ?? {
    ho_ten: d.ho_ten_doc_duoc ?? "", email: d.email_doc_duoc ?? "", so_dien_thoai: d.sdt_doc_duoc ?? "",
  };
  const doi = (d: DongLoNhap, k: keyof Sua, v: string) => setNhap({ ...nhap, [d.dong_id]: { ...giaTri(d), [k]: v } });
  const lamMoi = () => {
    qc.invalidateQueries({ queryKey: ["lo-nhap", loId] });
    if (lo.data) qc.invalidateQueries({ queryKey: ["vi-tri", lo.data.vi_tri_id] });
  };

  const xacNhan = useMutation({
    mutationFn: (dong: DongLoNhap[]) => goi<{ ket_qua: KetQuaXacNhan[] }>(`/lo-nhap/${loId}/xac-nhan`, {
      body: {
        dong: dong.map((d) => {
          const g = giaTri(d);
          return { dong_id: d.dong_id, ho_ten: g.ho_ten.trim() || null, email: g.email.trim() || null,
                   so_dien_thoai: g.so_dien_thoai.trim() || null };
        }),
      },
    }),
    onSuccess: (r) => {
      setKetQua({ ...ketQua, ...Object.fromEntries(r.ket_qua.map((k) => [k.dong_id, k])) });
      lamMoi();
    },
  });
  const boQua = useMutation({
    mutationFn: (d: { dong_id: string; ly_do: string }) =>
      goi(`/lo-nhap/${loId}/dong/${d.dong_id}/bo-qua`, { body: { ly_do: d.ly_do } }),
    onSuccess: lamMoi,
  });

  if (lo.isPending) return <DangTai />;
  if (lo.error) return <ThongBaoLoi loi={lo.error} />;
  const dong = lo.data.dong ?? [];
  const choXacNhan = dong.filter((d) => CHO_XAC_NHAN.includes(d.trang_thai));
  const dangDoc = dong.filter((d) => d.trang_thai === "cho_doc" || d.trang_thai === "dang_doc").length;

  return (
    <div className="the">
      <div className="hang-nut giua-hai-ben">
        <h3>Lô nhập {ngay(lo.data.ngay_tao)} — {TEN_NGUON[lo.data.nguon_ung_tuyen]}, {dong.length} tệp</h3>
        <button type="button" className="nut" onClick={onVe}>← Các lô nhập</button>
      </div>
      {lo.data.ghi_chu && <p className="chu-nhat">{lo.data.ghi_chu}</p>}
      <p className="chu-nhat nho">
        {dangDoc > 0 ? <b>Đang đọc {dangDoc} tệp… </b> : null}
        Kiểm lại họ tên và email hệ thống đọc được, sửa nếu sai, điền nếu thiếu (bắt buộc có email). Hồ sơ nhập hộ ở
        trạng thái <b>chờ kích hoạt</b>: ứng viên chưa đăng nhập được cho tới khi nhận thư kích hoạt. Hồ sơ trùng (cùng
        tệp, hoặc cùng email / số điện thoại với hồ sơ đã nhập trước) được gộp; email trùng tài khoản ứng viên tự đăng ký
        thì không gộp tự động — mời ứng viên nộp qua link của tin. Tệp không thành hồ sơ (bỏ qua, trùng, đã có đơn) bị xoá sau
        thời hạn giữ tệp lô nhập (tham số, mặc định 30 ngày); dòng để quá hạn mà chưa xác nhận thì tự bỏ qua.
      </p>
      <table className="bang bang-lo-nhap">
        <thead>
          <tr><th className="so">#</th><th>Tệp</th><th>Trạng thái</th><th>Họ tên</th><th>Email</th><th>Số điện thoại</th>
            <th>Kết quả</th>{sua && <th />}</tr>
        </thead>
        <tbody>
          {dong.map((d) => {
            const g = giaTri(d);
            const moSua = sua && CHO_XAC_NHAN.includes(d.trang_thai);
            const kq = ketQua[d.dong_id];
            return (
              <tr key={d.dong_id}>
                <td className="so">{d.thu_tu}</td>
                <td className="nho o-ten-tep">{d.ten_tep}
                  {d.ngay_xoa_tep && <div className="chu-nhat" title="Hết hạn giữ tệp lô nhập — tệp và liên hệ đọc được đã xoá">tệp đã xoá {ngay(d.ngay_xoa_tep)}</div>}</td>
                <td><Nhan mau={MAU_DONG[d.trang_thai]}>{TRANG_THAI_DONG_NHAP[d.trang_thai]}</Nhan></td>
                {moSua ? (
                  <>
                    <td><input aria-label={`Họ tên dòng ${d.thu_tu}`} value={g.ho_ten} maxLength={150}
                               onChange={(e) => doi(d, "ho_ten", e.target.value)} /></td>
                    <td><input aria-label={`Email dòng ${d.thu_tu}`} type="email" value={g.email} maxLength={254}
                               className={g.email ? "" : "o-thieu"} onChange={(e) => doi(d, "email", e.target.value)} /></td>
                    <td><input aria-label={`SĐT dòng ${d.thu_tu}`} value={g.so_dien_thoai} maxLength={20}
                               onChange={(e) => doi(d, "so_dien_thoai", e.target.value)} /></td>
                  </>
                ) : (
                  <>
                    <td>{d.ung_vien ?? d.ho_ten_doc_duoc ?? "—"}</td>
                    <td className="nho">{d.email_doc_duoc ?? "—"}</td>
                    <td className="nho">{d.sdt_doc_duoc ?? "—"}</td>
                  </>
                )}
                <td className="nho">
                  {kq?.trang_thai === "loi" ? <span className="chu-do">{kq.loi}</span> : kq?.ghi_chu ?? d.loi ?? ""}
                  {d.don_id && <> <Link to={`/don/${d.don_id}`}>Xem hồ sơ</Link></>}
                </td>
                {sua && (
                  <td>
                    {moSua && (
                      <button type="button" className="nut-chu" disabled={boQua.isPending} onClick={() => {
                        const ly = window.prompt("Lý do bỏ qua tệp này (vd. CV gửi nhầm, không phải CV):");
                        if (ly && ly.trim().length >= 3) boQua.mutate({ dong_id: d.dong_id, ly_do: ly.trim() });
                      }}>Bỏ qua</button>
                    )}
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
      <ThongBaoLoi loi={xacNhan.error ?? boQua.error} />
      {sua && choXacNhan.length > 0 && (
        <div className="hang-nut">
          <button type="button" className="nut nut-chinh" disabled={xacNhan.isPending}
                  onClick={() => xacNhan.mutate(choXacNhan)}>
            {xacNhan.isPending ? "Đang nhập…" : `Nhập ${choXacNhan.length} hồ sơ vào tin`}
          </button>
        </div>
      )}
    </div>
  );
}
