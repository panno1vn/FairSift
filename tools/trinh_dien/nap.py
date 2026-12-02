#!/usr/bin/env python3
"""Nạp bộ dữ liệu trình diễn vào hệ thống đang chạy — đi qua đúng API như người dùng thật.

    python3 tools/trinh_dien/nap.py                       # API mặc định http://127.0.0.1:${CONG_WEB_HTTP}/api
    python3 tools/trinh_dien/nap.py --api http://may-chu/api

Chỉ dùng thư viện chuẩn của Python (chạy được trên máy chủ không có .venv). Database phải đang trống (dựng với
CO_DU_LIEU_MAU=0) — dùng ``chay.sh --dung-lai`` để xoá và dựng lại stack Docker dev.

Thứ tự, đúng như ngoài đời:
1. Tài khoản nội bộ: chỉ tạo được bằng SQL (chưa có màn hình quản trị người dùng) — qua ``docker compose exec db``.
2. Chuyên viên tạo tin, khai tiêu chí, gửi duyệt; trưởng bộ phận của đúng phòng duyệt.
3. Ứng viên tự đăng ký, tải CV lên, nộp đơn. Worker đọc CV và chấm điểm — không có điểm nào do script này ghi.
4. Chờ chấm xong, rồi chuyên viên / trưởng bộ phận / ứng viên bấm chuyển trạng thái theo ``ket_cuc``: mời phỏng vấn
   kèm lịch và thư mời (.ics), ứng viên xác nhận / xin đổi lịch, phiếu đánh giá, quyết định tuyển dụng (giai đoạn 3).
   Buổi phỏng vấn "đã diễn ra" được đặt ở tương lai như thật rồi lùi giờ bằng SQL trước khi viết phiếu.
5. Lùi ngày (ngày đăng, ngày nộp, ngày chấm) để trông như hệ thống đã chạy vài tuần — chỉ đổi mốc thời gian.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, timedelta
from pathlib import Path

THU_MUC = Path(__file__).resolve().parent
GOC = THU_MUC.parents[1]
sys.path.insert(0, str(THU_MUC))

from noi_dung import MAT_KHAU, NHAN_VIEN, TIN, TRUONG_BO_PHAN  # noqa: E402
from ung_vien import UNG_VIEN  # noqa: E402

MIME = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".jpg": "image/jpeg", ".png": "image/png"}
#: Kênh của đơn không ghi rõ nguồn: chia lần lượt theo thứ tự đơn (ổn định giữa các lần nạp), nhiều nhất TopCV,
#: LinkedIn, trang công ty — như phân bố hay gặp ở doanh nghiệp tuyển vị trí văn phòng / kỹ thuật.
PHAN_BO_NGUON = ("topcv", "linkedin", "trang_cong_ty", "topcv", "vietnamworks", "linkedin", "topcv",
                 "trang_cong_ty", "facebook", "topcv", "linkedin", "gioi_thieu", "trang_cong_ty", "vietnamworks", "email")


def nguon_cua(thu_tu: int, n: dict) -> str:
    return n.get("nguon") or PHAN_BO_NGUON[thu_tu % len(PHAN_BO_NGUON)]


#: Hồ sơ chuyên viên nhập hộ (giai đoạn 1b): CV tải về từ kênh ngoài, ứng viên không tự đăng ký — tài khoản chờ kích
#: hoạt. Chỉ chọn người nộp một tin, không "rút hồ sơ" (không đăng nhập được để tự rút), và khác ha.pham (tài khoản ví
#: dụ để đăng nhập). Có một bản scan để lô nhập đi qua cả đường OCR.
NHAP_HO = {"VoMinhQuan_TopCV.pdf": "topcv", "Nguyen_Huu_Nhan_Data_Engineer_Resume.docx": "topcv",
           "NguyenThiMai_CV.pdf": "vietnamworks", "DoHaiYen_KeToanThue.docx": "vietnamworks",
           "HoangMyDuyen_CV.pdf": "email", "TruongVanLuc_CV_scan.pdf": "email"}
GHI_CHU_LO = {"topcv": "CV tải về từ trang quản lý tin trên TopCV", "vietnamworks": "Tải từ VietnamWorks (gói tin cơ bản)",
              "email": "Đính kèm thư gửi hộp tuyendung@congty.vn"}


GHI_CHU = {
    "vao_vong_phong_van": "Hồ sơ phù hợp, mời phỏng vấn vòng 1 (đã gửi lịch qua email).",
    "da_phong_van": "Đã phỏng vấn với trưởng bộ phận và một kỹ sư trong nhóm.",
    "khong_trung_tuyen": "Chưa đáp ứng yêu cầu chính của vị trí ở thời điểm này.",
    "khong_phan_hoi": "Đã gọi điện và gửi email hai lần, ứng viên không xác nhận lịch phỏng vấn.",
}


class LoiApi(Exception):
    pass


class Api:
    def __init__(self, goc: str):
        self.goc = goc.rstrip("/")
        self._token: dict[str, tuple[str, float]] = {}
        self._mat_khau: dict[str, str] = {}

    def goi(self, method: str, duong_dan: str, email: str | None = None, body=None, tep: Path | None = None,
            truong: dict[str, str] | None = None):
        headers, data = {}, None
        if tep is not None:
            ranh_gioi = uuid.uuid4().hex
            data = b"".join(f"--{ranh_gioi}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
                            for k, v in (truong or {}).items())
            data += (f"--{ranh_gioi}\r\nContent-Disposition: form-data; name=\"tep\"; filename=\"{tep.name}\"\r\n"
                     f"Content-Type: {MIME[tep.suffix.lower()]}\r\n\r\n").encode() + tep.read_bytes() + \
                f"\r\n--{ranh_gioi}--\r\n".encode()
            headers["Content-Type"] = f"multipart/form-data; boundary={ranh_gioi}"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if email:
            headers["Authorization"] = f"Bearer {self.token(email)}"
        req = urllib.request.Request(self.goc + duong_dan, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            raise LoiApi(f"{method} {duong_dan} → {e.code}: {e.read().decode(errors='replace')[:300]}") from None

    def token(self, email: str) -> str:
        """Access token sống 15 phút; lấy lại sau 10 phút (cả lượt nạp mất vài phút vì chờ worker)."""
        t = self._token.get(email)
        if t and time.time() - t[1] < 600:
            return t[0]
        r = self.goi("POST", "/xac-thuc/dang-nhap",
                     body={"email": email, "mat_khau": self._mat_khau.get(email, MAT_KHAU)})
        self._token[email] = (r["access_token"], time.time())
        return r["access_token"]

    def dang_ky(self, ho_ten: str, email: str) -> None:
        r = self.goi("POST", "/xac-thuc/dang-ky", body={"ho_ten": ho_ten, "email": email, "mat_khau": MAT_KHAU,
                                                         "dong_y_xu_ly_dlcn": True})
        self._token[email] = (r["access_token"], time.time())


def doc_env() -> dict[str, str]:
    ra = {}
    f = GOC / ".env"
    if f.exists():
        for dong in f.read_text().splitlines():
            m = re.match(r"\s*([A-Z_]+)\s*=\s*(.*)\s*$", dong)
            if m:
                ra[m.group(1)] = m.group(2).strip().strip('"')
    return ra


def psql(db: str, sql: str) -> str:
    r = subprocess.run(["docker", "compose", "exec", "-T", "db", "psql", "-U", "postgres", "-d", db, "-X", "-q",
                        "-v", "ON_ERROR_STOP=1", "-At"], input=sql, text=True, cwd=GOC, capture_output=True)
    if r.returncode:
        raise SystemExit(f"Lỗi SQL:\n{r.stderr}")
    return r.stdout


def q(s) -> str:
    return "NULL" if s is None else "'" + str(s).replace("'", "''") + "'"


def tao_nhan_vien(db: str) -> None:
    bam = re.search(r'BAM_MAT_KHAU_MAU = "([^"]+)"', (GOC / "db" / "seed.py").read_text()).group(1)
    cau = ["BEGIN;"]
    for ho_ten, email, ma_pb, vai_tro in NHAN_VIEN:
        cau.append(f"""INSERT INTO core.nguoi_dung (ho_ten, email, mat_khau_hash, thuat_toan_bam, phong_ban_id,
                          trang_thai, nguon_tai_khoan, dong_y_xu_ly_dlcn, ngay_dong_y_dlcn)
            SELECT {q(ho_ten)}, {q(email)}, {q(bam)}, 'bcrypt', phong_ban_id, 'dang_hoat_dong', 'quan_tri_tao',
                   true, now()
              FROM core.phong_ban WHERE ma_phong_ban = {q(ma_pb)};""")
        for ma_vt, pham_vi in vai_tro:
            cau.append(f"""INSERT INTO core.nguoi_dung_vai_tro (nguoi_dung_id, vai_tro_id, pham_vi_phong_ban_id)
                SELECT nd.nguoi_dung_id, vt.vai_tro_id,
                       (SELECT phong_ban_id FROM core.phong_ban WHERE ma_phong_ban = {q(pham_vi)})
                  FROM core.nguoi_dung nd, core.vai_tro vt
                 WHERE nd.email = {q(email)} AND vt.ma_vai_tro = {q(ma_vt)};""")
    cau.append("COMMIT;")
    psql(db, "\n".join(cau))


def chia_trong_so(loai: list[str], phan_tram: dict[str, int]) -> list[str]:
    """Như ``chiaTrongSo`` của giao diện (frontend/src/nhan.ts): chia đều trong nhóm, dư dồn dòng đầu."""
    nhom_cua = {"ky_nang": "kn", "kinh_nghiem": "nam", "hoc_van": "hoc", "ngoai_ngu": "nn"}
    ra = [0] * len(loai)
    for nhom, pt in phan_tram.items():
        vt = [i for i, l in enumerate(loai) if nhom_cua[l] == nhom]
        if not vt:
            continue
        tong = pt * 100
        moi = tong // len(vt)
        for k, i in enumerate(vt):
            ra[i] = moi + (tong - moi * len(vt) if k == 0 else 0)
    return [f"{x / 10000:.4f}" for x in ra]


def tieu_chi(api: Api, tc: dict, ky_nang_id: dict[str, str], bac: dict[str, str], ngon_ngu: dict[str, str]) -> list:
    dong = [dict(loai_tieu_chi="ky_nang", ky_nang_id=ky_nang_id[k], bat_buoc=True, mo_ta=None) for k in tc["kn_bb"]]
    dong += [dict(loai_tieu_chi="ky_nang", ky_nang_id=ky_nang_id[k], bat_buoc=False, mo_ta="Ưu tiên")
             for k in tc["kn_ut"]]
    if tc["nam"]:
        n, bb = tc["nam"]
        dong.append(dict(loai_tieu_chi="kinh_nghiem", muc_yeu_cau=n, bat_buoc=bb, mo_ta=f"Tối thiểu {n} năm"))
    if tc["hoc"]:
        ma, bb = tc["hoc"]
        dong.append(dict(loai_tieu_chi="hoc_van", bac_id=bac[ma], bat_buoc=bb, mo_ta="Tốt nghiệp đại học trở lên"))
    if tc["nn"]:
        ma, bb, mo_ta = tc["nn"]
        dong.append(dict(loai_tieu_chi="ngoai_ngu", ngon_ngu_id=ngon_ngu[ma], bat_buoc=bb, mo_ta=mo_ta))
    kn, nam, hoc, nn = tc["ts"]
    for d, w in zip(dong, chia_trong_so([d["loai_tieu_chi"] for d in dong], {"kn": kn, "nam": nam, "hoc": hoc, "nn": nn})):
        d["trong_so"] = w
    return dong


def nhap_lo(api: Api, cv: str, vi_tri: dict[str, str], don: list) -> list[str]:
    """Mỗi (tin, kênh) một lô; tải từng tệp; chờ worker đọc họ tên / email / SĐT; xác nhận. Dòng nào bộ đọc thiếu thì
    điền lại như một chuyên viên đã đối chiếu CV (in ra để thấy bộ đọc tự đọc được bao nhiêu)."""
    nhom: dict[tuple[str, str], list[dict]] = {}
    for uv in UNG_VIEN:
        if uv["tep"] in NHAP_HO:
            nhom.setdefault((uv["nop"][0]["tin"], NHAP_HO[uv["tep"]]), []).append(uv)
    lo_ids, cua_dong = [], {}
    for (tin, nguon), ds in nhom.items():
        lo = api.goi("POST", f"/vi-tri/{vi_tri[tin]}/lo-nhap", cv,
                     body={"nguon": nguon, "so_tep": len(ds), "ghi_chu": GHI_CHU_LO[nguon]})
        for i, uv in enumerate(ds, 1):
            r = api.goi("POST", f"/lo-nhap/{lo['lo_id']}/tep", cv, tep=THU_MUC / "tep_cv" / uv["tep"],
                        truong={"thu_tu": str(i)})
            cua_dong[r["dong_id"]] = uv
        lo_ids.append(lo["lo_id"])
    bat_dau = time.time()
    while any(d["trang_thai"] in ("cho_doc", "dang_doc")
              for lo_id in lo_ids for d in api.goi("GET", f"/lo-nhap/{lo_id}", cv)["dong"]):
        if time.time() - bat_dau > 600:
            raise SystemExit("Quá 10 phút worker vẫn chưa đọc xong lô nhập — docker compose logs worker")
        time.sleep(3)
    tu_doc = 0
    for lo_id in lo_ids:
        dong = api.goi("GET", f"/lo-nhap/{lo_id}", cv)["dong"]
        gui = []
        for d in dong:
            uv = cua_dong[d["dong_id"]]
            dung = d["ho_ten_doc_duoc"] == uv["ho_ten"] and (d["email_doc_duoc"] or "").lower() == uv["email"]
            tu_doc += dung
            gui.append({"dong_id": d["dong_id"]} if dung else
                       {"dong_id": d["dong_id"], "ho_ten": uv["ho_ten"], "email": uv["email"]})
        for k in api.goi("POST", f"/lo-nhap/{lo_id}/xac-nhan", cv, body={"dong": gui})["ket_qua"]:
            uv = cua_dong[k["dong_id"]]
            if k["trang_thai"] != "da_nhap":
                raise SystemExit(f"Nhập hộ {uv['ho_ten']} không thành: {k}")
            don.append((uv, uv["nop"][0], k["don_id"], k["cv_id"]))
            print(f"   {uv['ho_ten']:24s} {uv['tep']:40s} ← {NHAP_HO[uv['tep']]}")
    print(f"   bộ đọc tự đọc đúng họ tên + email {tu_doc}/{len(cua_dong)} tệp; còn lại chuyên viên điền")
    return lo_ids


def main() -> int:
    env = doc_env()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--api", default=f"http://127.0.0.1:{env.get('CONG_WEB_HTTP', '80').split(':')[-1]}/api")
    ap.add_argument("--db", default=env.get("TEN_CSDL", "sang_loc_cv"))
    a = ap.parse_args()
    api = Api(a.api)
    cv = "cvtuyendung@congty.vn"

    if psql(a.db, "SELECT count(*) FROM tuyen_dung.vi_tri_tuyen_dung").strip() != "0":
        raise SystemExit("Database đã có tin tuyển dụng — bộ trình diễn chỉ nạp vào database trống "
                         "(tools/trinh_dien/chay.sh --dung-lai).")
    thieu = [u["tep"] for u in UNG_VIEN if not (THU_MUC / "tep_cv" / u["tep"]).exists()]
    if thieu:
        raise SystemExit(f"Chưa dựng tệp CV ({len(thieu)} tệp) — chạy tools/trinh_dien/chay.sh --dung-tep")

    print("== 1. Tài khoản nội bộ")
    tao_nhan_vien(a.db)

    print("== 2. Tin tuyển dụng và tiêu chí")
    phong_ban = {p["ma_phong_ban"]: p["phong_ban_id"] for p in api.goi("GET", "/danh-muc/phong-ban", cv)}
    bac = {b["ma_bac"]: b["bac_id"] for b in api.goi("GET", "/danh-muc/bac-hoc", cv)}
    ngon_ngu = {n["ma_ngon_ngu"]: n["ngon_ngu_id"] for n in api.goi("GET", "/danh-muc/ngon-ngu", cv)}
    ky_nang_id = {}
    for t in TIN:
        for ten in t["tieu_chi"]["kn_bb"] + t["tieu_chi"]["kn_ut"]:
            if ten not in ky_nang_id:
                kq = api.goi("GET", f"/danh-muc/ky-nang?q={urllib.request.quote(ten)}&gioi_han=50", cv)
                khop = [k for k in kq if k["ten_chuan"] == ten]
                if not khop:
                    raise SystemExit(f"Kỹ năng '{ten}' không có trong danh mục")
                ky_nang_id[ten] = khop[0]["ky_nang_id"]
    vi_tri = {}
    for t in TIN:
        vt = api.goi("POST", "/vi-tri", cv, body=dict(
            tieu_de=t["tieu_de"], phong_ban_id=phong_ban[t["phong_ban"]], mo_ta_cong_viec=t["mo_ta"],
            yeu_cau=t["yeu_cau"], quyen_loi=t["quyen_loi"], so_luong_can_tuyen=t["so_luong"],
            muc_luong_tu=t["luong"][0] * 1_000_000, muc_luong_den=t["luong"][1] * 1_000_000,
            dia_diem=t["dia_diem"], han_nop_ho_so=str(date.today() + timedelta(days=max(t["han_sau"], 30)))))
        vi_tri[t["khoa"]] = vt["vi_tri_id"]
        api.goi("PUT", f"/vi-tri/{vt['vi_tri_id']}/tieu-chi", cv, body=tieu_chi(api, t["tieu_chi"], ky_nang_id, bac, ngon_ngu))
        if t["trang_thai"] != "nhap":
            api.goi("POST", f"/vi-tri/{vt['vi_tri_id']}/trang-thai", cv, body={"trang_thai": "cho_duyet"})
        if t["trang_thai"] not in ("nhap", "cho_duyet"):
            api.goi("POST", f"/vi-tri/{vt['vi_tri_id']}/duyet", TRUONG_BO_PHAN[t["phong_ban"]], body={"dong_y": True})
        print(f"   {vt['ma_vi_tri']:16s} {t['tieu_de']}")

    print("== 3. Ứng viên đăng ký, tải CV, nộp đơn")
    don = []   # (ứng viên, nộp, don_id)
    for uv in UNG_VIEN:
        if uv["tep"] in NHAP_HO:
            continue
        api.dang_ky(uv["ho_ten"], uv["email"])
        cv_moi = api.goi("POST", "/ho-so-cv", uv["email"], tep=THU_MUC / "tep_cv" / uv["tep"])
        for n in uv["nop"]:
            d = api.goi("POST", "/don", uv["email"], body={"vi_tri_id": vi_tri[n["tin"]], "cv_id": cv_moi["cv_id"],
                                                          "thu_tuyen": n.get("thu"),
                                                          "nguon": nguon_cua(len(don), n)})
            don.append((uv, n, d["don_id"], cv_moi["cv_id"]))
        print(f"   {uv['ho_ten']:24s} {uv['tep']}")

    print("== 3b. Chuyên viên nhập CV tải về từ TopCV / VietnamWorks / email (lô nhập, giai đoạn 1b)")
    lo_ids = nhap_lo(api, cv, vi_tri, don)

    print("== 4. Chờ worker đọc CV và chấm điểm", end="", flush=True)
    bat_dau = time.time()
    while True:
        con = 0
        for khoa, id_ in vi_tri.items():
            tk = api.goi("GET", f"/vi-tri/{id_}/thong-ke", cv)["theo_trang_thai"]
            con += tk.get("moi_nop", 0) + tk.get("dang_sang_loc", 0)
        if con == 0:
            break
        if time.time() - bat_dau > 900:
            raise SystemExit(f"\nQuá 15 phút vẫn còn {con} đơn chưa chấm — worker có chạy không? "
                             "(docker compose logs worker)")
        print(".", end="", flush=True)
        time.sleep(5)
    print(f" xong sau {time.time() - bat_dau:.0f} giây")

    print("== 5. Người bấm chuyển trạng thái; lịch phỏng vấn, phiếu đánh giá, quyết định (giai đoạn 3)")
    nhap_ho = {uv["email"] for uv in UNG_VIEN if uv["tep"] in NHAP_HO}
    id_nv: dict[str, str] = {}
    o = 0                     # ô giờ tương lai kế tiếp: 4 buổi / ngày, mỗi buổi một ô riêng — không trùng người phỏng vấn
    da_dien_ra = []           # (uv, n, don_id, kc, lich_id, truong) — phỏng vấn đã diễn ra, xử lý sau khi lùi giờ
    cho = 0                   # đếm đơn dừng ở "mời phỏng vấn" để chia kiểu phản hồi của ứng viên
    for uv, n, don_id, _ in don:
        kc = n.get("ket_cuc")
        if not kc:
            continue
        tin = next(t for t in TIN if t["khoa"] == n["tin"])
        truong = TRUONG_BO_PHAN[tin["phong_ban"]]
        hien = api.goi("GET", f"/don/{don_id}", cv)["don"]["trang_thai_don"]
        if kc == "rut_ho_so":
            api.goi("POST", f"/don/{don_id}/rut", uv["email"])
            continue
        if hien != "da_cham_diem":
            print(f"   bỏ qua {uv['ho_ten']}: đơn đang ở {hien}, không đi tới {kc} được")
            continue
        if kc == "khong_trung_tuyen":
            # Người bấm chọn gửi thư báo kết quả (giai đoạn 2) — thư vào Mailpit của stack dev.
            api.goi("POST", f"/don/{don_id}/trang-thai", cv, body={
                "trang_thai": kc, "ghi_chu": GHI_CHU[kc], "gui_thu": True})
            print(f"   {uv['ho_ten']:24s} → {kc}")
            continue
        api.goi("POST", f"/don/{don_id}/trang-thai", cv,
                body={"trang_thai": "vao_vong_phong_van", "ghi_chu": GHI_CHU["vao_vong_phong_van"]})
        if n["tin"] not in id_nv:
            id_nv[n["tin"]] = {x["email"]: x["nguoi_dung_id"]
                               for x in api.goi("GET", f"/vi-tri/{vi_tri[n['tin']]}/nguoi-phong-van", cv)}
        nv = id_nv[n["tin"]]
        ngay_pv = date.today() + timedelta(days=2 + o // 4)
        gio = f"{ngay_pv.isoformat()}T{9 + (o % 4) * 2:02d}:00:00+07:00"
        o += 1
        truc_tuyen = o % 2 == 0
        lich = api.goi("POST", f"/don/{don_id}/lich-phong-van", cv, body={
            "thoi_gian_bat_dau": gio, "thoi_luong_phut": 60,
            "hinh_thuc": "truc_tuyen" if truc_tuyen else "truc_tiep",
            "dia_diem_hoac_link": (f"https://meet.google.com/abc-{o:03d}-xyz" if truc_tuyen
                                   else "Phòng họp Sông Hồng, tầng 5, 18 Láng Hạ, Đống Đa, Hà Nội"),
            "ghi_chu": None if truc_tuyen else "Mang theo CCCD, báo lễ tân tầng 1 để nhận thẻ khách.",
            "nguoi_phong_van": [{"nguoi_dung_id": nv[cv], "vai_tro_phong_van": "chu_tri"},
                                {"nguoi_dung_id": nv[truong], "vai_tro_phong_van": "nguoi_phong_van"}],
            "gui_thu_moi": True})
        tu_dang_nhap = uv["email"] not in nhap_ho

        def xac_nhan():
            if tu_dang_nhap:
                api.goi("POST", f"/lich-phong-van/{lich['lich_id']}/xac-nhan", uv["email"], body={})
            else:   # hồ sơ nhập hộ chưa kích hoạt: ứng viên xác nhận qua điện thoại, chuyên viên ghi nhận
                api.goi("POST", f"/lich-phong-van/{lich['lich_id']}/trang-thai", cv, body={"trang_thai": "da_xac_nhan"})

        if kc == "khong_phan_hoi":
            api.goi("POST", f"/lich-phong-van/{lich['lich_id']}/trang-thai", cv, body={"trang_thai": "da_huy"})
            api.goi("POST", f"/don/{don_id}/trang-thai", cv, body={"trang_thai": kc, "ghi_chu": GHI_CHU[kc]})
            print(f"   {uv['ho_ten']:24s} → mời phỏng vấn, không phản hồi, huỷ lịch → {kc}")
            continue
        if kc == "vao_vong_phong_van":
            # Ba kiểu phản hồi: chưa trả lời / xác nhận / xin đổi lịch (chuyên viên thấy ở chuông thông báo).
            cho += 1
            if cho % 3 == 2:
                xac_nhan()
                kieu = "đã xác nhận"
            elif cho % 3 == 0 and tu_dang_nhap:
                api.goi("POST", f"/lich-phong-van/{lich['lich_id']}/xin-doi", uv["email"], body={
                    "loi_nhan": "Hôm đó tôi vướng lịch thi chứng chỉ; tôi có thể phỏng vấn chiều thứ Năm hoặc thứ Sáu."})
                kieu = "xin đổi lịch"
            else:
                kieu = "chưa trả lời"
            print(f"   {uv['ho_ten']:24s} → mời phỏng vấn {gio[:16]} ({kieu})")
            continue
        xac_nhan()
        da_dien_ra.append((uv, n, don_id, kc, lich["lich_id"], truong))

    # Phỏng vấn đã diễn ra: lùi giờ buổi phỏng vấn về giữa ngày nộp và hôm nay (superuser — trigger tự tính lại khoảng
    # thời gian của lịch và người phỏng vấn). Mỗi buổi một ô giờ riêng để không trùng người phỏng vấn.
    lui = []
    for k, (uv, n, don_id, kc, lich_id, _) in enumerate(da_dien_ra):
        ngay_pv = date.today() - timedelta(days=max(2, n["truoc"] // 2))
        lui.append(f"UPDATE tuyen_dung.lich_phong_van SET thoi_gian_bat_dau = "
                   f"'{ngay_pv.isoformat()}T{8 + (k % 5) * 2:02d}:00:00+07' WHERE lich_id = {q(lich_id)};")
    if lui:
        psql(a.db, "\n".join(lui))
    PHIEU = {   # (điểm chuyên môn, thái độ, giao tiếp, nhận xét, đề xuất) — trưởng bộ phận, rồi chuyên viên
        "trung_tuyen": [(9, 9, 8, "Nắm vững kiến thức nền tảng, xử lý tốt các câu hỏi tình huống; hợp với cách làm việc "
                                  "của nhóm.", "tuyen"),
                        (8, 9, 9, "Giao tiếp rõ ràng, chủ động hỏi về quy trình; mức lương mong muốn nằm trong khung "
                                  "của tin.", "tuyen")],
        "da_phong_van": [(8, 8, 7, "Kinh nghiệm thực tế tốt; phần thiết kế hệ thống còn dừng ở mức sử dụng, cần thêm "
                                   "một câu hỏi kiểm tra ở vòng sau.", "can_can_nhac"),
                         (7, 8, 8, "Thái độ cầu thị, trình bày dự án cũ mạch lạc; thời gian nhận việc linh hoạt.",
                          "tuyen")],
        "khong_trung_tuyen_sau_pv": [(5, 7, 6, "Kiến thức nền ở phần kỹ thuật cốt lõi chưa vững, chưa giải được bài "
                                               "tập tình huống.", "khong_tuyen"),
                                     (6, 8, 7, "Thái độ tốt nhưng kinh nghiệm thực tế ít hơn mô tả trong CV.",
                                      "can_can_nhac")],
    }
    for uv, n, don_id, kc, lich_id, truong in da_dien_ra:
        tin = next(t for t in TIN if t["khoa"] == n["tin"])
        for ai, (cm, td, gt, nx, dx) in zip((truong, cv), PHIEU[kc]):
            api.goi("PUT", f"/lich-phong-van/{lich_id}/danh-gia", ai, body={
                "diem_chuyen_mon": cm, "diem_thai_do": td, "diem_giao_tiep": gt, "nhan_xet": nx, "de_xuat": dx})
        api.goi("POST", f"/lich-phong-van/{lich_id}/trang-thai", cv, body={"trang_thai": "hoan_thanh"})
        api.goi("POST", f"/don/{don_id}/trang-thai", cv, body={"trang_thai": "da_phong_van", "ghi_chu": GHI_CHU["da_phong_van"]})
        if kc == "trung_tuyen":
            # Trưởng bộ phận ra quyết định với hai phiếu trước mặt; chọn gửi thư báo kết quả.
            api.goi("POST", f"/don/{don_id}/quyet-dinh", truong, body={
                "ket_qua": "trung_tuyen", "gui_thu": True,
                "ly_do": "Hai phiếu phỏng vấn đều đề xuất tuyển; kỹ năng khớp các yêu cầu chính của vị trí.",
                "muc_luong_de_xuat": (tin["luong"][0] + tin["luong"][1]) // 2 * 1_000_000,
                "ngay_du_kien_nhan_viec": str(date.today() + timedelta(days=14))})
        elif kc == "khong_trung_tuyen_sau_pv":
            api.goi("POST", f"/don/{don_id}/quyet-dinh", truong, body={
                "ket_qua": "khong_trung_tuyen", "gui_thu": True,
                "ly_do": "Phiếu phỏng vấn cho thấy chưa đáp ứng phần kỹ thuật cốt lõi của vị trí ở thời điểm này."})
        print(f"   {uv['ho_ten']:24s} → phỏng vấn xong, 2 phiếu → "
              f"{ {'trung_tuyen': 'quyết định trúng tuyển', 'khong_trung_tuyen_sau_pv': 'quyết định không trúng tuyển'}.get(kc, 'chờ quyết định') }")
    if da_dien_ra:
        # Một ứng viên trúng tuyển đồng ý nhận việc (đơn của tin còn đang đăng).
        dong_y = next((x for x in da_dien_ra if x[3] == "trung_tuyen" and x[0]["email"] not in nhap_ho
                       and next(t for t in TIN if t["khoa"] == x[1]["tin"])["trang_thai"] == "dang_dang"), None)
        if dong_y:
            api.goi("POST", f"/don/{dong_y[2]}/nhan-viec", dong_y[0]["email"])
    # Một phản hồi "báo sai" thật của chuyên viên (nguồn nhãn người cho vòng huấn luyện sau).
    huy = next((d for d in don if d[0]["email"] == "quanghuy.le@email.vn"), None)
    if huy:
        kq = [k for k in api.goi("GET", f"/don/{huy[2]}", cv)["ket_qua"] if k["nguon_cham"] == "cong_thuc"]
        if kq:
            api.goi("POST", f"/ket-qua/{kq[0]['cham_diem_id']}/bao-sai", cv, body={
                "loai_loi": "diem_khong_hop_ly",
                "mo_ta": "Ứng viên mới làm Java khoảng hơn 1 năm, phần lớn kinh nghiệm là .NET; điểm kinh nghiệm "
                         "tối đa chưa phản ánh đúng mức phù hợp với vị trí Java."})
    for t in TIN:
        if t["trang_thai"] in ("tam_dung", "da_dong"):
            api.goi("POST", f"/vi-tri/{vi_tri[t['khoa']]}/trang-thai", TRUONG_BO_PHAN[t["phong_ban"]],
                    body={"trang_thai": t["trang_thai"]})

    print("== 6. Lùi mốc thời gian để trông như hệ thống đã chạy vài tuần")
    cau = ["BEGIN;", "SET LOCAL session_replication_role = replica;"]
    for t in TIN:
        id_ = vi_tri[t["khoa"]]
        cau.append(f"""UPDATE tuyen_dung.vi_tri_tuyen_dung
            SET ngay_tao = now() - interval '{t['dang_truoc'] + 2} days',
                ngay_dang = CASE WHEN ngay_dang IS NULL THEN NULL ELSE now() - interval '{t['dang_truoc']} days' END,
                ngay_duyet = CASE WHEN ngay_duyet IS NULL THEN NULL
                                  ELSE now() - interval '{t['dang_truoc']} days' - interval '2 hours' END,
                han_nop_ho_so = current_date + {t['han_sau']}
          WHERE vi_tri_id = {q(id_)};""")
    for i, (uv, n, don_id, cv_id) in enumerate(don):
        lech = (i * 37) % 600   # phút, để giờ nộp không trùng nhau
        cau.append(f"""UPDATE tuyen_dung.don_ung_tuyen
            SET ngay_nop = now() - interval '{n['truoc']} days' + interval '{lech} minutes' WHERE don_id = {q(don_id)};
          UPDATE ho_so.ho_so_cv SET ngay_tai_len = now() - interval '{n['truoc']} days' + interval '{lech - 25} minutes'
           WHERE cv_id = {q(cv_id)};
          UPDATE ho_so.thong_tin_trich_xuat
            SET ngay_trich_xuat = now() - interval '{n['truoc']} days' + interval '{lech - 24} minutes' WHERE cv_id = {q(cv_id)};
          UPDATE tuyen_dung.ket_qua_cham_diem
            SET ngay_cham = now() - interval '{n['truoc']} days' + interval '{lech + 2} minutes' WHERE don_id = {q(don_id)};""")
    # Lô nhập: tạo và xác nhận ngay trước giờ nộp của đơn sớm nhất trong lô.
    for lo_id in lo_ids:
        cau.append(f"""WITH m AS (SELECT min(d.ngay_nop) AS t FROM tuyen_dung.dong_lo_nhap dl
                                    JOIN tuyen_dung.don_ung_tuyen d ON d.don_id = dl.don_id WHERE dl.lo_id = {q(lo_id)})
          UPDATE tuyen_dung.lo_nhap_cv SET ngay_tao = m.t - interval '20 minutes' FROM m WHERE lo_id = {q(lo_id)};
          WITH m AS (SELECT min(d.ngay_nop) AS t FROM tuyen_dung.dong_lo_nhap dl
                       JOIN tuyen_dung.don_ung_tuyen d ON d.don_id = dl.don_id WHERE dl.lo_id = {q(lo_id)})
          UPDATE tuyen_dung.dong_lo_nhap SET ngay_tao = m.t - interval '20 minutes',
                 ngay_xac_nhan = CASE WHEN ngay_xac_nhan IS NULL THEN NULL ELSE m.t END
            FROM m WHERE lo_id = {q(lo_id)};""")
    # Mốc phễu "vào phỏng vấn" hai ngày sau khi nộp; lịch tạo trước giờ phỏng vấn; phiếu viết ngay sau buổi phỏng vấn;
    # quyết định một ngày sau buổi cuối — để số ngày tuyển trung bình của trang Báo cáo có nghĩa.
    cau.append("""UPDATE tuyen_dung.don_ung_tuyen SET ngay_vao_phong_van = ngay_nop + interval '2 days'
                   WHERE ngay_vao_phong_van IS NOT NULL;
                  UPDATE tuyen_dung.lich_phong_van l SET ngay_tao = d.ngay_vao_phong_van + interval '1 hour'
                    FROM tuyen_dung.don_ung_tuyen d WHERE d.don_id = l.don_id;
                  UPDATE tuyen_dung.danh_gia_phong_van dg SET ngay_danh_gia = l.thoi_gian_bat_dau + interval '2 hours'
                    FROM tuyen_dung.lich_phong_van l WHERE l.lich_id = dg.lich_id;
                  UPDATE tuyen_dung.quyet_dinh_tuyen_dung qd SET ngay_quyet_dinh = x.t + interval '1 day'
                    FROM (SELECT don_id, max(thoi_gian_bat_dau) AS t FROM tuyen_dung.lich_phong_van
                           WHERE trang_thai = 'hoan_thanh' GROUP BY don_id) x WHERE x.don_id = qd.don_id;""")
    cau.append("COMMIT;")
    psql(a.db, "\n".join(cau))

    print("== Xong")
    print(psql(a.db, """SELECT format('   %-16s %-48s %s', vt.ma_vi_tri, vt.tieu_de, vt.trang_thai) ||
                               coalesce(' · ' || string_agg(d.trang_thai::text, ', ' ORDER BY d.trang_thai), '')
                          FROM tuyen_dung.vi_tri_tuyen_dung vt
                          LEFT JOIN tuyen_dung.don_ung_tuyen d USING (vi_tri_id)
                         GROUP BY vt.vi_tri_id, vt.ma_vi_tri, vt.tieu_de, vt.trang_thai ORDER BY vt.ma_vi_tri"""))
    print(f"Đăng nhập (mật khẩu {MAT_KHAU}): {cv}, truongbp.cntt@congty.vn, quantri@congty.vn; "
          "ứng viên ví dụ ha.pham@email.vn")
    return 0


if __name__ == "__main__":
    sys.exit(main())
