/** Sửa thông tin hệ thống đọc từ CV (giai đoạn 5 của kế hoạch đợt 2; UC-04, UC-26): bốn thứ bước chấm dùng — số năm
 * kinh nghiệm, bậc học, kỹ năng trong danh mục, ngoại ngữ. Dùng chung cho ứng viên (bước 2 của Hình 16) và chuyên viên
 * (khung bên phải Hình 15). Gửi PUT /ho-so-cv/{id}/trich-xuat: server tạo bản MỚI đứng tên người sửa, bản AI giữ nguyên,
 * đơn đã chấm quay về hàng đợi chấm lại. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { goi } from "../api/client";
import type { BanTrich, KyNangDanhMuc, NoiDungTrich } from "../api/kieu";
import { useBacHoc, useNgonNgu } from "../api/truy_van";
import { so } from "../nhan";
import { NutDeXuatKyNang, ThongBaoLoi } from "./chung";

type DongNgoaiNgu = { ma_ngon_ngu: string; ten_chung_chi: string; diem: string };

export function SuaThongTin({ cvId, banDau, chuyenVien, onXong, onHuy }: {
  cvId: string;
  banDau: NoiDungTrich | null;
  chuyenVien?: boolean;
  onXong: (kq: { so_don_cham_lai: number; ban_moi: BanTrich }) => void;
  onHuy: () => void;
}) {
  const bac = useBacHoc();
  const nn = useNgonNgu();
  const [khongRo, setKhongRo] = useState(banDau?.so_nam_kinh_nghiem == null);
  const [soNam, setSoNam] = useState(banDau?.so_nam_kinh_nghiem != null ? String(banDau.so_nam_kinh_nghiem) : "");
  const [bacHoc, setBacHoc] = useState(banDau?.bac_hoc ?? "");
  const [kyNang, setKyNang] = useState(banDau?.ky_nang.map(({ ky_nang_id, ten_chuan }) => ({ ky_nang_id, ten_chuan })) ?? []);
  const [ngoaiNgu, setNgoaiNgu] = useState<DongNgoaiNgu[]>(banDau?.ngoai_ngu.map((n) => ({
    ma_ngon_ngu: n.ma_ngon_ngu, ten_chung_chi: n.ten_chung_chi, diem: n.diem_chung_chi != null ? String(n.diem_chung_chi) : "",
  })) ?? []);
  const [ghiChu, setGhiChu] = useState("");
  const [q, setQ] = useState("");
  const [qTre, setQTre] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setQTre(q.trim()), 250);
    return () => clearTimeout(t);
  }, [q]);
  const tim = useQuery({
    queryKey: ["danh-muc", "ky-nang", qTre],
    queryFn: () => goi<KyNangDanhMuc[]>(`/danh-muc/ky-nang?q=${encodeURIComponent(qTre)}&gioi_han=12`),
    enabled: qTre.length > 0,
  });
  const luu = useMutation({
    mutationFn: () => goi<{ so_don_cham_lai: number; ban_moi: BanTrich }>(`/ho-so-cv/${cvId}/trich-xuat`, {
      method: "PUT",
      body: {
        so_nam_kinh_nghiem: khongRo || soNam.trim() === "" ? null : Number(soNam.replace(",", ".")),
        bac_hoc: bacHoc || null,
        ky_nang: kyNang.map((k) => k.ky_nang_id),
        ngoai_ngu: ngoaiNgu.filter((n) => n.ten_chung_chi.trim()).map((n) => ({
          ma_ngon_ngu: n.ma_ngon_ngu, ten_chung_chi: n.ten_chung_chi.trim(),
          diem: n.diem.trim() ? Number(n.diem.replace(",", ".")) : null,
        })),
        ghi_chu: ghiChu.trim() || null,
      },
    }),
    onSuccess: onXong,
  });
  const nnDaChon = new Set(ngoaiNgu.map((n) => n.ma_ngon_ngu));

  return (
    <form className="sua-thong-tin" onSubmit={(e) => { e.preventDefault(); luu.mutate(); }}>
      <div>
        <b>Số năm kinh nghiệm</b>
        <div className="hang-nut">
          <input type="number" className="o-so" min={0} max={60} step="any" value={soNam} disabled={khongRo}
                 onChange={(e) => setSoNam(e.target.value)} aria-label="Số năm kinh nghiệm" />
          <label className="dong-chon">
            <input type="checkbox" checked={khongRo} onChange={(e) => setKhongRo(e.target.checked)} />
            <span>Không rõ (khác 0 năm)</span>
          </label>
        </div>
      </div>
      <label>Bậc học cao nhất
        <select value={bacHoc} onChange={(e) => setBacHoc(e.target.value)}>
          <option value="">(không rõ)</option>
          {bac.data?.map((b) => <option key={b.ma_bac} value={b.ma_bac}>{b.ten_bac}</option>)}
        </select>
      </label>

      <div>
        <b>Kỹ năng</b> <span className="chu-nhat nho">— chỉ kỹ năng trong danh mục mới được tính khi xét hồ sơ</span>
        <div className="ds-chip">
          {kyNang.map((k) => (
            <span key={k.ky_nang_id} className="chip">
              {k.ten_chuan}{" "}
              <button type="button" className="nut-x" aria-label={`Bỏ ${k.ten_chuan}`}
                      onClick={() => setKyNang(kyNang.filter((x) => x.ky_nang_id !== k.ky_nang_id))}>×</button>
            </span>
          ))}
          {!kyNang.length && <span className="chu-nhat">(chưa có)</span>}
        </div>
        <input type="search" className="o-tim" placeholder="🔍 Thêm kỹ năng… (tra danh mục + từ đồng nghĩa)"
               value={q} onChange={(e) => setQ(e.target.value)} />
        {qTre && (
          <div className="goi-y">
            {tim.data?.filter((k) => !kyNang.some((x) => x.ky_nang_id === k.ky_nang_id)).map((k) => (
              <button key={k.ky_nang_id} type="button" className="the-goi-y"
                      onClick={() => { setKyNang([...kyNang, { ky_nang_id: k.ky_nang_id, ten_chuan: k.ten_chuan }]); setQ(""); }}>
                + {k.ten_chuan}
              </button>
            ))}
            {tim.data?.length === 0 && (chuyenVien
              ? <NutDeXuatKyNang key={qTre} ten={qTre} onDaCo={(k) => { setKyNang([...kyNang, k]); setQ(""); }} />
              : <span className="chu-nhat nho">Không có trong danh mục — ghi vào ô ghi chú để nhà tuyển dụng biết.</span>)}
          </div>
        )}
      </div>

      <div>
        <b>Chứng chỉ ngoại ngữ</b>
        {ngoaiNgu.map((n, i) => (
          <div key={n.ma_ngon_ngu} className="hang-nut">
            <span>{nn.data?.find((x) => x.ma_ngon_ngu === n.ma_ngon_ngu)?.ten_ngon_ngu ?? n.ma_ngon_ngu}</span>
            <input placeholder="Chứng chỉ (IELTS, TOEIC, JLPT N2…)" maxLength={50} value={n.ten_chung_chi}
                   onChange={(e) => setNgoaiNgu(ngoaiNgu.map((x, j) => (j === i ? { ...x, ten_chung_chi: e.target.value } : x)))} />
            <input className="o-so" placeholder="Điểm" inputMode="decimal" value={n.diem}
                   onChange={(e) => setNgoaiNgu(ngoaiNgu.map((x, j) => (j === i ? { ...x, diem: e.target.value } : x)))} />
            <button type="button" className="nut" onClick={() => setNgoaiNgu(ngoaiNgu.filter((_, j) => j !== i))}>Bỏ</button>
          </div>
        ))}
        <select value="" aria-label="Thêm ngôn ngữ"
                onChange={(e) => e.target.value && setNgoaiNgu([...ngoaiNgu, { ma_ngon_ngu: e.target.value, ten_chung_chi: "", diem: "" }])}>
          <option value="">+ Thêm ngôn ngữ…</option>
          {nn.data?.filter((x) => !nnDaChon.has(x.ma_ngon_ngu)).map((x) => (
            <option key={x.ma_ngon_ngu} value={x.ma_ngon_ngu}>{x.ten_ngon_ngu}</option>
          ))}
        </select>
      </div>

      <label>{chuyenVien ? "Ghi chú (vì sao sửa — lưu kèm bản sửa)" : "Ghi chú cho nhà tuyển dụng (tuỳ chọn)"}
        <textarea rows={2} maxLength={500} value={ghiChu} onChange={(e) => setGhiChu(e.target.value)} />
      </label>
      <p className="chu-nhat nho">
        {chuyenVien
          ? "Lưu thành bản mới đứng tên bạn — bản hệ thống đọc vẫn giữ để đối chiếu. Hồ sơ được chấm lại theo thông tin này."
          : "Thông tin bạn sửa được lưu riêng, kèm bản hệ thống đọc, và nhà tuyển dụng sẽ đối chiếu với CV gốc."}
      </p>
      <ThongBaoLoi loi={luu.error} />
      <div className="hang-nut">
        <button type="submit" className="nut nut-chinh" disabled={luu.isPending}>{luu.isPending ? "Đang lưu…" : "Lưu thông tin"}</button>
        <button type="button" className="nut" onClick={onHuy}>Huỷ</button>
      </div>
    </form>
  );
}

/** Nhãn của nguồn thông tin — dùng ở bảng xếp hạng và chi tiết hồ sơ (phía nội bộ). */
export const TEN_NGUON_THONG_TIN: Record<string, string> = {
  ai_trich_xuat: "Hệ thống đọc",
  ung_vien_sua: "Ứng viên tự sửa",
  chuyen_vien_bo_sung: "Chuyên viên bổ sung",
};

/** Hệ thống đọc gì → người sửa thành gì (chỉ những chỗ khác nhau). */
export function SoVoiBanAI({ ai, moi }: { ai: BanTrich | null; moi: BanTrich }) {
  if (!ai) return <p className="chu-nhat nho">Hệ thống không đọc được CV — toàn bộ thông tin do người khai.</p>;
  const tenKn = (b: BanTrich) => new Set(b.ky_nang.map((k) => k.ten_chuan));
  const knAi = tenKn(ai), knMoi = tenKn(moi);
  const them = [...knMoi].filter((k) => !knAi.has(k));
  const bo = [...knAi].filter((k) => !knMoi.has(k));
  const nam = (x: number | null) => (x == null ? "không rõ" : `${so(x, 1)} năm`);
  const nnChu = (b: BanTrich) => b.ngoai_ngu.map((n) => [n.ten_chung_chi, n.diem_chung_chi].filter((x) => x != null).join(" ")).join("; ") || "không có";
  const dong: [string, string, string][] = [];
  if (ai.so_nam_kinh_nghiem !== moi.so_nam_kinh_nghiem) dong.push(["Kinh nghiệm", nam(ai.so_nam_kinh_nghiem), nam(moi.so_nam_kinh_nghiem)]);
  if (ai.bac_hoc !== moi.bac_hoc) dong.push(["Bậc học", ai.ten_bac ?? "không rõ", moi.ten_bac ?? "không rõ"]);
  if (nnChu(ai) !== nnChu(moi)) dong.push(["Ngoại ngữ", nnChu(ai), nnChu(moi)]);
  if (!dong.length && !them.length && !bo.length) return <p className="chu-nhat nho">Không khác bản hệ thống đọc.</p>;
  return (
    <table className="bang nho">
      <thead><tr><th /><th>Hệ thống đọc</th><th>Sau khi sửa</th></tr></thead>
      <tbody>
        {dong.map(([ten, a, b]) => <tr key={ten}><td>{ten}</td><td>{a}</td><td><b>{b}</b></td></tr>)}
        {(them.length > 0 || bo.length > 0) && (
          <tr>
            <td>Kỹ năng</td>
            <td>{bo.length ? <span className="chu-do">bỏ {bo.join(", ")}</span> : "—"}</td>
            <td>{them.length ? <b className="chu-xanh">thêm {them.join(", ")}</b> : "—"}</td>
          </tr>
        )}
      </tbody>
    </table>
  );
}
