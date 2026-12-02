/** Phiên đăng nhập: ai đang dùng, vai trò nào. Tải lại trang thì khôi phục phiên bằng cookie refresh. */
import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { datToken, goi, khiPhienHetHan, lamMoi, type Token } from "./api/client";
import type { ToiLa, VaiTro } from "./api/kieu";

interface Phien {
  toi: ToiLa | null;
  dangTai: boolean;
  dangNhap: (email: string, matKhau: string) => Promise<ToiLa>;
  dangKy: (hoTen: string, email: string, matKhau: string) => Promise<ToiLa>;
  dangXuat: () => Promise<void>;
  doiVaiTro: (v: VaiTro) => Promise<void>;
  /** Nhận phiên do API cấp ngoài đăng nhập (đặt mật khẩu bằng đường dẫn trong thư). */
  nhanPhien: (t: Token) => Promise<ToiLa>;
  /** Đọc lại /xac-thuc/toi (vd. sau khi xác minh email). */
  taiLaiToi: () => Promise<void>;
}

const NguCanh = createContext<Phien | null>(null);

export function usePhien(): Phien {
  const p = useContext(NguCanh);
  if (!p) throw new Error("usePhien phải nằm trong <NhaCungCapPhien>");
  return p;
}

export function laNoiBo(v: VaiTro | undefined): boolean {
  return v === "dis_tuyen_dung" || v === "dis_truong_bo_phan" || v === "dis_quan_tri";
}

export function NhaCungCapPhien({ children }: { children: ReactNode }) {
  const [toi, setToi] = useState<ToiLa | null>(null);
  const [dangTai, setDangTai] = useState(true);
  const qc = useQueryClient();

  const napToi = useCallback(async (t: Token) => {
    datToken(t);
    const ai = await goi<ToiLa>("/xac-thuc/toi");
    setToi(ai);
    return ai;
  }, []);

  useEffect(() => {
    khiPhienHetHan(() => {
      setToi(null);
      qc.clear();
    });
    lamMoi()
      .then((t) => (t ? napToi(t) : null))
      .catch(() => null)
      .finally(() => setDangTai(false));
  }, [napToi, qc]);

  const dangNhap = useCallback(async (email: string, matKhau: string) => {
    const t = await goi<Token>("/xac-thuc/dang-nhap", { body: { email, mat_khau: matKhau }, khongXacThuc: true });
    qc.clear();
    return napToi(t);
  }, [napToi, qc]);

  const dangKy = useCallback(async (hoTen: string, email: string, matKhau: string) => {
    const t = await goi<Token>("/xac-thuc/dang-ky", {
      body: { ho_ten: hoTen, email, mat_khau: matKhau, dong_y_xu_ly_dlcn: true }, khongXacThuc: true,
    });
    qc.clear();
    return napToi(t);
  }, [napToi, qc]);

  const dangXuat = useCallback(async () => {
    try {
      await goi("/xac-thuc/dang-xuat", { method: "POST", khongXacThuc: true });
    } finally {
      datToken(null);
      setToi(null);
      qc.clear();
    }
  }, [qc]);

  const nhanPhien = useCallback(async (t: Token) => {
    qc.clear();
    return napToi(t);
  }, [napToi, qc]);

  const taiLaiToi = useCallback(async () => {
    setToi(await goi<ToiLa>("/xac-thuc/toi"));
  }, []);

  const doiVaiTro = useCallback(async (v: VaiTro) => {
    const t = await goi<Token>("/xac-thuc/doi-vai-tro", { body: { vai_tro: v } });
    qc.clear();
    await napToi(t);
  }, [napToi, qc]);

  return (
    <NguCanh.Provider value={{ toi, dangTai, dangNhap, dangKy, dangXuat, doiVaiTro, nhanPhien, taiLaiToi }}>
      {children}
    </NguCanh.Provider>
  );
}
