import { afterEach, describe, expect, it, vi } from "vitest";

import { datToken, goi, khiPhienHetHan, LoiApi } from "../api/client";

function phanHoi(status: number, body?: unknown): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status, headers: { "Content-Type": "application/json" },
  });
}
const TOKEN = { access_token: "moi", vai_tro: "dis_tuyen_dung", cac_vai_tro: ["dis_tuyen_dung"], het_han_sau_giay: 900 };

afterEach(() => {
  vi.unstubAllGlobals();
  datToken(null);
});

describe("goi()", () => {
  it("401 thì làm mới bằng cookie một lần rồi gửi lại với token mới", async () => {
    datToken({ ...TOKEN, access_token: "cu" });
    const f = vi.fn()
      .mockResolvedValueOnce(phanHoi(401, { loi: { ma: "token_het_han", thong_diep: "hết hạn" } }))
      .mockResolvedValueOnce(phanHoi(200, TOKEN))
      .mockResolvedValueOnce(phanHoi(200, { ok: 1 }));
    vi.stubGlobal("fetch", f);
    expect(await goi("/vi-tri")).toEqual({ ok: 1 });
    expect(f.mock.calls[1][0]).toBe("/api/xac-thuc/lam-moi");
    expect(f.mock.calls[2][1].headers.Authorization).toBe("Bearer moi");
  });

  it("nhiều request cùng hết hạn chỉ làm mới MỘT lần (refresh token xoay vòng, dùng lại là bị thu hồi)", async () => {
    datToken({ ...TOKEN, access_token: "cu" });
    let lamMoi = 0;
    vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
      if (url.endsWith("/lam-moi")) {
        lamMoi++;
        await new Promise((r) => setTimeout(r, 10));
        return phanHoi(200, TOKEN);
      }
      const h = init.headers as Record<string, string>;
      return h.Authorization === "Bearer moi" ? phanHoi(200, { url }) : phanHoi(401, {});
    }));
    const kq = await Promise.all([goi("/a"), goi("/b"), goi("/c")]);
    expect(kq).toEqual([{ url: "/api/a" }, { url: "/api/b" }, { url: "/api/c" }]);
    expect(lamMoi).toBe(1);
  });

  it("làm mới thất bại thì báo hết phiên và ném lỗi của backend", async () => {
    datToken({ ...TOKEN, access_token: "cu" });
    const hetPhien = vi.fn();
    khiPhienHetHan(hetPhien);
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(phanHoi(401, { loi: { ma: "token_het_han", thong_diep: "Phiên hết hạn" }, ma_yeu_cau: "abc" }))
      .mockResolvedValueOnce(phanHoi(401, {})));
    const loi = (await goi("/vi-tri").catch((e: unknown) => e)) as LoiApi;
    expect(loi).toBeInstanceOf(LoiApi);
    expect([loi.maHttp, loi.ma, loi.message, loi.maYeuCau]).toEqual([401, "token_het_han", "Phiên hết hạn", "abc"]);
    expect(hetPhien).toHaveBeenCalledOnce();
  });

  it("đăng nhập không đính token và không thử làm mới khi sai mật khẩu", async () => {
    datToken({ ...TOKEN, access_token: "cu" });
    const f = vi.fn().mockResolvedValue(phanHoi(401, { loi: { ma: "sai_thong_tin", thong_diep: "Email hoặc mật khẩu không đúng" } }));
    vi.stubGlobal("fetch", f);
    await expect(goi("/xac-thuc/dang-nhap", { body: {}, khongXacThuc: true })).rejects.toThrow("Email hoặc mật khẩu không đúng");
    expect(f).toHaveBeenCalledOnce();
    expect(f.mock.calls[0][1].headers.Authorization).toBeUndefined();
  });
});
