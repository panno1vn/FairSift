/** Trang tuyển dụng công khai: ai cũng xem được, không cần đăng nhập (link đăng trên TopCV, LinkedIn… dẫn về đây). */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { goi } from "../../api/client";
import type { TinCongKhai } from "../../api/kieu";
import { DangTai, ThongBaoLoi } from "../../components/chung";
import { luong, ngay } from "../../nhan";

export default function ViecLam() {
  const [q, setQ] = useState("");
  const { search } = useLocation();
  const ts = new URLSearchParams({ gioi_han: "100" });
  if (q.trim()) ts.set("q", q.trim());
  const ds = useQuery({
    queryKey: ["cong-khai", "viec-lam", q.trim()],
    queryFn: () => goi<TinCongKhai[]>(`/cong-khai/viec-lam?${ts}`, { khongXacThuc: true }),
  });
  return (
    <>
      <h1>Việc làm đang tuyển</h1>
      <div className="thanh-loc">
        <input type="search" placeholder="🔍 Tìm theo tên vị trí…" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <ThongBaoLoi loi={ds.error} />
      {ds.isPending ? <DangTai /> : (
        <div className="luoi-the">
          {ds.data?.map((t) => (
            <Link key={t.vi_tri_id} to={`/viec-lam/${encodeURIComponent(t.ma_vi_tri)}${search}`} className="the the-viec">
              <h3>{t.tieu_de}</h3>
              <div className="chu-nhat">{t.ten_phong_ban} • {t.dia_diem ?? "Địa điểm: thoả thuận"}</div>
              <div>💰 {luong(t.muc_luong_tu, t.muc_luong_den)}</div>
              <div className="chu-nhat nho">Số lượng {t.so_luong_can_tuyen} • Hạn nộp {ngay(t.han_nop_ho_so)}</div>
            </Link>
          ))}
          {ds.data?.length === 0 && <p className="o-trong">Hiện chưa có vị trí nào đang tuyển.</p>}
        </div>
      )}
    </>
  );
}
