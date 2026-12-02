import { strToU8, zipSync } from "fflate";
import { describe, expect, it } from "vitest";

import { chuanBiTep, KICH_THUOC_TOI_DA, lyDoLoai, SO_TEP_TOI_DA } from "../nhap_cv";

const tep = (ten: string, noiDung = "%PDF-1.7 cv") => new File([noiDung], ten);

describe("chuẩn bị tệp cho lô nhập CV", () => {
  it("nhận PDF / DOCX / ảnh, loại .doc cũ, định dạng lạ, tệp rỗng, tệp quá 5 MB", () => {
    expect(lyDoLoai("CV Nguyen Van A.PDF", 1000)).toBeNull();
    expect(lyDoLoai("anh.jpeg", 1000)).toBeNull();
    expect(lyDoLoai("cu.doc", 1000)).toContain(".docx");
    expect(lyDoLoai("ghi-chu.txt", 1000)).not.toBeNull();
    expect(lyDoLoai("a.pdf", 0)).toBe("Tệp rỗng");
    expect(lyDoLoai("a.pdf", KICH_THUOC_TOI_DA + 1)).toBe("Vượt quá 5 MB");
  });

  it("giải nén ZIP ngay trên trình duyệt, bỏ tệp ẩn của macOS, báo tệp quá lớn mà không bung", async () => {
    const zip = zipSync({
      "TopCV/CV_A.pdf": strToU8("%PDF-1.7 a"),
      "TopCV/CV_B.docx": strToU8("PK docx"),
      "TopCV/cu.doc": strToU8("doc"),
      "__MACOSX/TopCV/._CV_A.pdf": strToU8("rac"),
      "TopCV/.DS_Store": strToU8("rac"),
      "TopCV/to.pdf": new Uint8Array(KICH_THUOC_TOI_DA + 10),
    });
    const { nhan, loai } = await chuanBiTep([new File([zip as BlobPart], "tu-topcv.zip"), tep("CV_C.pdf")]);
    expect(nhan.map((t) => t.ten).sort()).toEqual(["CV_A.pdf", "CV_B.docx", "CV_C.pdf"]);
    expect(loai.map((l) => l.ten).sort()).toEqual(["cu.doc", "to.pdf"]);
  });

  it("bỏ tệp trùng tên, không quá 50 tệp một lô, ZIP hỏng thì báo", async () => {
    const nhieu = Array.from({ length: SO_TEP_TOI_DA + 2 }, (_, i) => tep(`cv_${i}.pdf`));
    const { nhan, loai } = await chuanBiTep([tep("a.pdf"), tep("A.pdf"), ...nhieu, tep("hong.zip", "khong phai zip")]);
    expect(nhan).toHaveLength(SO_TEP_TOI_DA);
    expect(loai.find((l) => l.ten === "A.pdf")?.lyDo).toContain("Trùng tên");
    expect(loai.filter((l) => l.lyDo.includes("tối đa"))).toHaveLength(3);
    expect(loai.find((l) => l.ten === "hong.zip")?.lyDo).toContain("ZIP");
  });
});
