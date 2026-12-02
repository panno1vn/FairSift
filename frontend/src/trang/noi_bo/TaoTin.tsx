import { useNavigate } from "react-router-dom";

import { goi } from "../../api/client";
import type { ViTri } from "../../api/kieu";
import { DuongDan } from "../../components/chung";
import FormTin from "./FormTin";

export default function TaoTin() {
  const dieuHuong = useNavigate();
  return (
    <>
      <DuongDan cac={[{ chu: "Tin tuyển dụng", toi: "/tin" }, { chu: "Tạo tin mới" }]} />
      <h1>Tạo tin tuyển dụng</h1>
      <p className="chu-nhat">Tin được lưu ở trạng thái <b>Nháp</b>. Bước tiếp theo: khai tiêu chí và trọng số, rồi gửi trưởng bộ phận duyệt.</p>
      <FormTin coPhongBan nutLuu="Lưu nháp và khai tiêu chí ›" onLuu={async (d) => {
        const vt = await goi<ViTri>("/vi-tri", { body: d });
        dieuHuong(`/tin/${vt.vi_tri_id}/tieu-chi`);
      }} />
    </>
  );
}
