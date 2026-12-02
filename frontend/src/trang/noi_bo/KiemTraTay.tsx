/** Hàng chờ hồ sơ cần kiểm tra tay (UC-26): CV đọc không chắc chắn hoặc không đọc được. */
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { goi } from "../../api/client";
import type { HangKiemTraTay } from "../../api/kieu";
import { DangTai, ThongBaoLoi } from "../../components/chung";
import { ngay, so } from "../../nhan";

const BOC_TACH: Record<string, string> = {
  thanh_cong: "Đã đọc", that_bai: "Không đọc được", cho_xu_ly_lai: "Chờ đọc lại", cho_xu_ly: "Chờ đọc", dang_xu_ly: "Đang đọc",
};

export default function KiemTraTay() {
  const ds = useQuery({ queryKey: ["kiem-tra-tay"], queryFn: () => goi<HangKiemTraTay[]>("/kiem-tra-tay") });
  return (
    <>
      <h1>Hồ sơ cần kiểm tra tay</h1>
      <p className="chu-nhat">
        Hệ thống không chắc đã đọc đúng các CV này nên <b>không tự kết luận</b>. Mở hồ sơ, đối chiếu CV gốc, rồi đưa về
        hàng đợi chấm. Hồ sơ ở đây vẫn hiện trong bảng xếp hạng, không bị lọc bỏ.
      </p>
      <ThongBaoLoi loi={ds.error} />
      {ds.isPending ? <DangTai /> : (
        <table className="bang">
          <thead>
            <tr><th>Ứng viên</th><th>Vị trí</th><th>Tệp CV</th><th>Độ tin cậy</th><th>Lý do</th><th>Bóc tách</th><th>Ngày nộp</th><th /></tr>
          </thead>
          <tbody>
            {ds.data?.map((h) => (
              <tr key={h.don_id}>
                <td>{h.ung_vien}</td>
                <td><Link to={`/tin/${h.vi_tri_id}/ung-vien`}>{h.vi_tri}</Link></td>
                <td className="chu-nhat">{h.ten_tep}</td>
                <td className="so">{so(h.do_tin_cay, 2)}</td>
                <td>{h.ly_do_kiem_tra_tay ?? "—"}</td>
                <td>{BOC_TACH[h.trang_thai_boc_tach] ?? h.trang_thai_boc_tach}</td>
                <td>{ngay(h.ngay_nop)}</td>
                <td><Link to={`/don/${h.don_id}`}>Mở hồ sơ</Link></td>
              </tr>
            ))}
            {ds.data?.length === 0 && <tr><td colSpan={8} className="o-trong">Không có hồ sơ nào cần kiểm tra tay. ✓</td></tr>}
          </tbody>
        </table>
      )}
    </>
  );
}
