/** Nút "Báo sai kết quả" (mục 6.5): phản hồi của chuyên viên là một nguồn nhãn người cho vòng huấn luyện sau. */
import { useState } from "react";

import { goi } from "../../api/client";
import type { KetQuaCham } from "../../api/kieu";
import { HopThoai, ThongBaoLoi } from "../../components/chung";

const LOAI_LOI: Record<string, string> = {
  trich_xuat_sai: "Hệ thống đọc CV sai",
  thieu_ky_nang: "Bỏ sót kỹ năng có trong CV",
  khop_sai_ky_nang: "Khớp nhầm kỹ năng",
  diem_khong_hop_ly: "Điểm không hợp lý",
  khac: "Khác",
};

export default function BaoSai({ ketQua, mo, onDong }: { ketQua: KetQuaCham[]; mo: boolean; onDong: () => void }) {
  const [nguon, setNguon] = useState<"cong_thuc" | "mo_hinh">("cong_thuc");
  const [loai, setLoai] = useState("trich_xuat_sai");
  const [moTa, setMoTa] = useState("");
  const [loi, setLoi] = useState<unknown>(null);
  const [xong, setXong] = useState(false);
  const kq = ketQua.find((k) => k.nguon_cham === nguon) ?? ketQua[0];

  async function gui() {
    if (!kq) return;
    setLoi(null);
    try {
      await goi(`/ket-qua/${kq.cham_diem_id}/bao-sai`, { body: { loai_loi: loai, mo_ta: moTa.trim() } });
      setXong(true);
      setMoTa("");
    } catch (e) {
      setLoi(e);
    }
  }

  return (
    <HopThoai mo={mo} tieuDe="Báo sai kết quả" onDong={() => { setXong(false); onDong(); }}>
      {xong ? (
        <>
          <p className="chu-xanh">Đã ghi nhận. Phản hồi này được dùng để cải thiện bộ đọc CV và mô hình ở vòng sau.</p>
          <button className="nut" onClick={() => { setXong(false); onDong(); }}>Đóng</button>
        </>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); gui(); }}>
          {ketQua.length > 1 && (
            <label>Kết quả bị sai
              <select value={nguon} onChange={(e) => setNguon(e.target.value as "cong_thuc" | "mo_hinh")}>
                <option value="cong_thuc">Điểm theo công thức (cột chính)</option>
                <option value="mo_hinh">Gợi ý của mô hình</option>
              </select>
            </label>
          )}
          <label>Loại lỗi
            <select value={loai} onChange={(e) => setLoai(e.target.value)}>
              {Object.entries(LOAI_LOI).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>Mô tả (ví dụ: “CV có Kubernetes ở mục Dự án nhưng hệ thống không thấy”)
            <textarea required minLength={3} maxLength={2000} rows={4} value={moTa} onChange={(e) => setMoTa(e.target.value)} />
          </label>
          <ThongBaoLoi loi={loi} />
          <div className="hang-nut">
            <button type="submit" className="nut nut-nguy-hiem" disabled={moTa.trim().length < 3 || !kq}>Gửi báo sai</button>
            <button type="button" className="nut" onClick={onDong}>Huỷ</button>
          </div>
        </form>
      )}
    </HopThoai>
  );
}
