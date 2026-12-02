/** Tải CV lên (PDF, DOCX, JPG, PNG; tối đa 5 MB). Kiểm ở trình duyệt chỉ để báo sớm — backend kiểm lại theo nội dung tệp. */
import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { goi } from "../../api/client";
import type { HoSoCV } from "../../api/kieu";
import { ThongBaoLoi } from "../../components/chung";

const DUOI = [".pdf", ".docx", ".jpg", ".jpeg", ".png"];
export const TOI_DA_MB = 5;

export default function TaiCv({ onXong, chu = "⤒ Tải CV mới lên" }: { onXong?: (cv: HoSoCV) => void; chu?: string }) {
  const qc = useQueryClient();
  const ref = useRef<HTMLInputElement>(null);
  const [loi, setLoi] = useState<unknown>(null);
  const [dangTai, setDangTai] = useState(false);

  async function chon(tep: File | undefined) {
    if (!tep) return;
    setLoi(null);
    const ten = tep.name.toLowerCase();
    if (ten.endsWith(".doc")) return setLoi(new Error("Tệp .doc (Word 97–2003) chưa đọc được; hãy lưu lại thành .docx hoặc PDF"));
    if (!DUOI.some((d) => ten.endsWith(d))) return setLoi(new Error("Chỉ nhận PDF, DOCX, JPG hoặc PNG"));
    if (tep.size > TOI_DA_MB * 1024 * 1024) return setLoi(new Error(`Tệp vượt quá ${TOI_DA_MB} MB`));
    setDangTai(true);
    try {
      const cv = await goi<HoSoCV>("/ho-so-cv", { tep: { ten: tep.name, duLieu: tep } });
      qc.invalidateQueries({ queryKey: ["ho-so-cv"] });
      onXong?.(cv);
    } catch (e) {
      setLoi(e);
    } finally {
      setDangTai(false);
      if (ref.current) ref.current.value = "";
    }
  }

  return (
    <div className="tai-cv">
      <input ref={ref} type="file" accept={DUOI.join(",")} hidden onChange={(e) => chon(e.target.files?.[0])} />
      <button type="button" className="nut" disabled={dangTai} onClick={() => ref.current?.click()}>
        {dangTai ? "Đang tải lên…" : chu}
      </button>
      <span className="chu-nhat nho"> PDF, DOCX, JPG, PNG — tối đa {TOI_DA_MB} MB</span>
      <ThongBaoLoi loi={loi} />
    </div>
  );
}
