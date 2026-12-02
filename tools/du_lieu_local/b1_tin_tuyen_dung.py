#!/usr/bin/env python3
"""Bước 1 — thu 50 tin tuyển dụng công khai, kèm nhóm nghề.

Xem ``docs/ke-hoach-du-lieu-local.md`` mục 4 và mục 6.12.3 của báo cáo. Bước này
**không dùng mô hình** và chỉ thu *tin tuyển dụng*, không thu CV: CV là dữ liệu cá
nhân (Nghị định 13/2023/NĐ-CP), sẽ được sinh tổng hợp ở bước 3.

Nguồn: CareerViet (careerviet.vn). ``robots.txt`` cho phép các đường dẫn
``/viec-lam/`` và ``/vi/tim-viec-lam/``, trang chi tiết có dữ liệu cấu trúc
``JobPosting`` (schema.org). Script:

- đọc ``robots.txt`` trước mỗi yêu cầu, tôn trọng ``Crawl-delay`` nếu có;
- giới hạn tần suất (mặc định ≥ 3 giây giữa hai yêu cầu);
- lưu đệm mọi trang đã tải ở ``data/thu_local/.cache/b1/`` — chạy lại không tải lại;
- ghi JSONL từng dòng và bỏ qua tin đã có, nên bị ngắt thì chạy lại là tiếp tục.

Chỉ dùng thư viện chuẩn.

    python3 tools/du_lieu_local/b1_tin_tuyen_dung.py              # đủ 50 tin
    python3 tools/du_lieu_local/b1_tin_tuyen_dung.py --thu-nho    # 5 tin, chạy thử
    python3 tools/du_lieu_local/b1_tin_tuyen_dung.py --kiem-tra   # chỉ kiểm tra file đã có

Kết quả: ``data/thu_local/b1_tin_tuyen_dung.jsonl``, mỗi dòng một tin.
"""

from __future__ import annotations

import argparse
import hashlib
import gzip
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

GOC = Path(__file__).resolve().parents[2]
THU_MUC_RA = GOC / "data" / "thu_local"
FILE_RA = THU_MUC_RA / "b1_tin_tuyen_dung.jsonl"
THU_MUC_DEM = THU_MUC_RA / ".cache" / "b1"

NGUON = "careerviet"
MIEN = "https://careerviet.vn"
USER_AGENT = ("DeTai70-SangLocCV/0.1 (nghien cuu hoc thuat; thu tin tuyen dung "
              "cong khai; +https://careerviet.vn/robots.txt)")

#: Nhóm nghề: mã → tên, từ khoá tìm kiếm (slug của CareerViet), biểu thức chọn
#: và loại theo *tiêu đề tin*. Kết quả tìm kiếm của trang khá lỏng (tìm "tester"
#: ra cả QC nhà máy), nên tiêu đề phải khớp ``chon`` và không khớp ``bo``.
#: Tiêu đề được so sau khi bỏ dấu và viết thường. ``nganh`` (nếu có) phải khớp
#: trường ``industry`` của tin: chức danh chung chung như "System Engineer" hay
#: "QA Manager" có cả ở nhà máy, chỉ trường ngành mới tách được.
NHOM_NGHE: dict[str, dict] = {
    "backend": {
        "ten": "Lập trình backend",
        "nganh": r"cntt",
        "tu_khoa": ["backend", "java-developer", "php-developer", "net-developer"],
        "chon": r"back[\s-]?end|java|php|\.net|golang|node\.?js|python dev",
        "bo": r"front[\s-]?end|full[\s-]?stack|tester|\bqa\b|\bqc\b|sales|kinh doanh",
    },
    # CareerViet có rất ít tin frontend thuần, nên gộp cả fullstack: phía giao
    # diện (React, Vue, Angular) vẫn là phần kỹ năng phân biệt nhóm này với backend.
    "frontend": {
        "ten": "Lập trình frontend / fullstack",
        "nganh": r"cntt",
        "tu_khoa": ["frontend", "reactjs", "angular", "fullstack", "full-stack"],
        "chon": r"front[\s-]?end|full[\s-]?stack|react|vue|angular",
        "bo": r"tester|\bqa\b|designer|sales|kinh doanh|\bai\b",
    },
    "du_lieu": {
        "ten": "Phân tích dữ liệu",
        "tu_khoa": ["data-analyst", "data-engineer", "phan-tich-du-lieu"],
        "chon": r"\bdata\b|du lieu|\bbi\b|business intelligence",
        "bo": r"nhap lieu|data entry|trung tam du lieu|data center",
    },
    "devops": {
        "ten": "DevOps và hạ tầng",
        "nganh": r"cntt",
        "tu_khoa": ["devops", "cloud-engineer", "system-engineer", "quan-tri-he-thong"],
        "chon": r"devops|\bsre\b|cloud|quan tri he thong|system (engineer|admin)"
                r"|ha tang|infrastructure|linux|network",
        # "System Engineer" ở nhà máy, kho vận, tự động hoá không phải CNTT.
        "bo": r"sales|kinh doanh|dien|bao tri|may|control|warehouse|process|kho"
              r"|automation|tu dong hoa|plc|scada|back[\s-]?end|developer",
    },
    "kiem_thu": {
        "ten": "Kiểm thử phần mềm",
        "nganh": r"cntt",
        "tu_khoa": ["tester", "kiem-thu-phan-mem", "qa-engineer"],
        "chon": r"tester|kiem thu|\bqa\b|quality assurance|test engineer|automation test",
        "bo": r"\bqc\b|\bqp\b|san xuat|manufactur|nha may|thuc pham|seafood"
              r"|quan ly chat luong|chat luong san pham",
    },
    "ke_toan": {
        "ten": "Kế toán",
        "nganh": r"ke toan",
        # Vòng 2: từ khoá tiếng Anh đứng trước để lấy thêm tin viết bằng tiếng Anh.
        "tu_khoa": ["accountant", "ke-toan"],
        "chon": r"ke toan|accountant|accounting",
        # Bỏ cấp quản lý: kế toán trưởng chiếm quá nửa kết quả tìm kiếm, làm
        # nhóm lệch hẳn về một mức kinh nghiệm.
        "bo": r"kiem toan vien|ke toan truong|truong phong|giam doc|manager|chief",
    },
    "kinh_doanh": {
        "ten": "Kinh doanh",
        "nganh": r"kinh doanh|ban hang",
        "tu_khoa": ["sales-executive", "nhan-vien-kinh-doanh"],
        "chon": r"kinh doanh|sales|ban hang",
        "bo": r"giam doc|director|truong phong|manager",
    },
    "nhan_su": {
        "ten": "Nhân sự",
        "nganh": r"nhan su",
        "tu_khoa": ["hr-executive", "nhan-su", "tuyen-dung"],
        "chon": r"nhan su|tuyen dung|\bhr\b|recruit|hrbp|c&b|luong",
        "bo": r"giam doc|director|kinh doanh|sales",
    },
    # Vòng 2 (kế hoạch cải tiến, 1.5): bốn nhóm nghề có nhiều trong CV thật đợt 2 mà
    # 8 nhóm trên không có tin nào — CV marketing bị ép ghép với tin kinh doanh.
    # Không lọc ngành: CareerViet ghi ngành của các nghề này rất rải rác.
    "marketing": {
        "ten": "Marketing và truyền thông",
        "tu_khoa": ["marketing-executive", "content-marketing", "digital-marketing", "marketing"],
        "chon": r"marketing|content|\bseo\b|social media|truyen thong|brand|digital",
        "bo": r"giam doc|director|truong phong|truong nhom|manager|head|\blead|sales|kinh doanh"
              r"|designer|thiet ke|editor|quay|dung phim",
    },
    "hanh_chinh": {
        "ten": "Hành chính, thư ký, trợ lý",
        "tu_khoa": ["nhan-vien-hanh-chinh", "thu-ky", "tro-ly-giam-doc", "admin"],
        "chon": r"hanh chinh|thu ky|tro ly|secretary|assistant|\badmin\b|le tan|receptionist",
        "bo": r"truong phong|pho phong|manager|head|\bkho\b|ky thuat|du an|kinh doanh|sales"
              r"|marketing|xuat nhap khau|logistic|system|ke toan|nganh hang|\bpr\b|it admin",
    },
    "xuat_nhap_khau": {
        "ten": "Xuất nhập khẩu, logistics, mua hàng",
        "tu_khoa": ["xuat-nhap-khau", "logistics", "mua-hang", "purchasing"],
        "chon": r"xuat nhap khau|import|export|logistic|mua hang|purchas|chung tu|thu mua"
                r"|procurement|forward|\bxnk\b",
        "bo": r"truong phong|pho phong|manager|head|giam doc|director|ke toan|ky su|tai xe|lai xe",
    },
    "cham_soc_khach_hang": {
        "ten": "Chăm sóc khách hàng",
        "tu_khoa": ["cham-soc-khach-hang", "customer-service", "tong-dai-vien"],
        "chon": r"cham soc khach hang|\bcskh\b|customer (service|care|support|success)|tong dai"
                r"|call ?center",
        "bo": r"truong phong|manager|head|supervisor|giam doc|director|ky thuat|sale",
    },
}

SO_TRANG_TOI_DA = 3          # trang kết quả tìm kiếm mỗi từ khoá
DO_DAI_TOI_THIEU = 400       # ký tự; tin ngắn hơn thì không đủ cho bước 2


# ---------------------------------------------------------------- tiện ích ----

def bo_dau(s: str) -> str:
    """Bỏ dấu tiếng Việt, viết thường — cùng ý với hàm ``bo_dau`` trong database."""
    s = unicodedata.normalize("NFD", s).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


_KHOI = re.compile(r"<\s*(br|/p|/div|/li|/h[1-6]|/tr)\b[^>]*>", re.I)
_LI = re.compile(r"<\s*li\b[^>]*>", re.I)
_THE = re.compile(r"<[^>]+>")


def html_sang_van_ban(h: str) -> str:
    """Đổi đoạn HTML thành văn bản thuần, giữ xuống dòng theo khối."""
    h = re.sub(r"<(script|style)\b.*?</\1>", "", h, flags=re.S | re.I)
    h = _LI.sub("\n- ", h)
    h = _KHOI.sub("\n", h)
    h = html.unescape(_THE.sub("", h)).replace("\xa0", " ")
    dong = [re.sub(r"[ \t]+", " ", d).strip() for d in h.splitlines()]
    return re.sub(r"\n{2,}", "\n", "\n".join(dong)).strip()


# ------------------------------------------------------------ tải có kiểm soát

class TrinhTai:
    """Tải trang: kiểm tra robots.txt, giới hạn tần suất, lưu đệm ra đĩa."""

    def __init__(self, khoang_cach: float, dung_dem: bool = True):
        self.khoang_cach = khoang_cach
        self.dung_dem = dung_dem
        self._lan_cuoi = 0.0
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self.so_lan_tai = 0
        THU_MUC_DEM.mkdir(parents=True, exist_ok=True)

    def _robot(self, url: str) -> urllib.robotparser.RobotFileParser:
        mien = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
        if mien not in self._robots:
            rp = urllib.robotparser.RobotFileParser(mien + "/robots.txt")
            noi_dung = self._tai_that(mien + "/robots.txt", kiem_robots=False)
            rp.parse(noi_dung.splitlines())
            tre = rp.crawl_delay(USER_AGENT)
            if tre and tre > self.khoang_cach:
                print(f"  robots.txt yêu cầu Crawl-delay {tre}s", file=sys.stderr)
                self.khoang_cach = float(tre)
            self._robots[mien] = rp
        return self._robots[mien]

    def duoc_phep(self, url: str) -> bool:
        return self._robot(url).can_fetch(USER_AGENT, url)

    def tai(self, url: str) -> str:
        if not self.duoc_phep(url):
            raise PermissionError(f"robots.txt không cho phép: {url}")
        # Nén gzip: trang chi tiết của CareerViet nặng ~1,5 MB mỗi trang.
        dem = THU_MUC_DEM / (hashlib.sha1(url.encode()).hexdigest() + ".html.gz")
        if self.dung_dem and dem.exists():
            return gzip.decompress(dem.read_bytes()).decode("utf-8")
        noi_dung = self._tai_that(url)
        dem.write_bytes(gzip.compress(noi_dung.encode("utf-8")))
        return noi_dung

    def _tai_that(self, url: str, kiem_robots: bool = True, so_lan: int = 3) -> str:
        for lan in range(1, so_lan + 1):
            cho = self.khoang_cach - (time.monotonic() - self._lan_cuoi)
            if cho > 0:
                time.sleep(cho)
            self._lan_cuoi = time.monotonic()
            self.so_lan_tai += 1
            yc = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept-Language": "vi,en;q=0.5",
            })
            try:
                with urllib.request.urlopen(yc, timeout=30) as r:
                    return r.read().decode(r.headers.get_content_charset() or "utf-8",
                                           errors="replace")
            except urllib.error.HTTPError as e:
                # 4xx (trừ 429) là lỗi thật, thử lại không có ích.
                if e.code == 404 or (e.code < 500 and e.code != 429) or lan == so_lan:
                    raise
                self.khoang_cach *= 2   # bị chặn tần suất hoặc máy chủ lỗi: lùi lại
            except urllib.error.URLError:
                if lan == so_lan:
                    raise
            print(f"  thử lại ({lan}/{so_lan}) sau {self.khoang_cach:.0f}s: {url}",
                  file=sys.stderr)
        raise RuntimeError("không tới được đây")


# ----------------------------------------------------------------- bóc tách ----

_JOB_LINK = re.compile(
    r'<a[^>]*class="job_link"[^>]*data-id="([0-9A-F]+)"[^>]*title="([^"]*)"[^>]*'
    r'href="([^"]+)"', re.I)
_LD_JSON = re.compile(
    r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S | re.I)
_TIEU_DE_MUC = re.compile(
    r'<h[2-4][^>]*class="detail-title"[^>]*>\s*([^<]+?)\s*</h[2-4]\s*>', re.I)


def url_tim_kiem(tu_khoa: str, trang: int) -> str:
    if trang == 1:
        return f"{MIEN}/viec-lam/{tu_khoa}-k-vi.html"
    return f"{MIEN}/viec-lam/{tu_khoa}-k-trang-{trang}-vi.html"


def boc_danh_sach(h: str) -> list[tuple[str, str, str]]:
    """Trả về [(ma_tin, tieu_de, url)] theo thứ tự xuất hiện, không trùng."""
    thay, kq = set(), []
    for ma, tieu_de, href in _JOB_LINK.findall(h):
        if ma in thay:
            continue
        thay.add(ma)
        kq.append((ma, html.unescape(tieu_de), urllib.parse.urljoin(MIEN, href)))
    return kq


def _job_posting(h: str) -> dict:
    for m in _LD_JSON.finditer(h):
        try:
            d = json.loads(m.group(1), strict=False)
        except json.JSONDecodeError:
            continue
        for muc in d if isinstance(d, list) else [d]:
            if isinstance(muc, dict) and muc.get("@type") == "JobPosting":
                return muc
    return {}


def _cac_muc(h: str) -> dict[str, str]:
    """Cắt trang chi tiết theo các tiêu đề ``detail-title`` → {tên mục: HTML}."""
    moc = [(m.start(), m.end(), html.unescape(m.group(1)).strip())
           for m in _TIEU_DE_MUC.finditer(h)]
    kq = {}
    for i, (_, cuoi, ten) in enumerate(moc):
        ket = moc[i + 1][0] if i + 1 < len(moc) else min(len(h), cuoi + 30000)
        kq[ten] = h[cuoi:ket]
    return kq


def _tim_muc(muc: dict[str, str], *goi_y: str) -> str:
    for ten, doan in muc.items():
        if any(g in bo_dau(ten) for g in goi_y):
            return doan
    return ""


def boc_chi_tiet(h: str, ma: str, url: str) -> dict:
    jp = _job_posting(h)
    muc = _cac_muc(h)
    mo_ta_html = _tim_muc(muc, "mo ta cong viec") or jp.get("description", "")
    yeu_cau_html = _tim_muc(muc, "yeu cau cong viec")
    phuc_loi_html = _tim_muc(muc, "phuc loi")
    thong_tin_khac_html = _tim_muc(muc, "thong tin khac")

    mo_ta = html_sang_van_ban(mo_ta_html)
    yeu_cau = html_sang_van_ban(yeu_cau_html)
    tieu_de = html.unescape(jp.get("title", "")).strip()

    dia_diem = []
    noi_lam = jp.get("jobLocation") or []
    for noi in noi_lam if isinstance(noi_lam, list) else [noi_lam]:
        dc = noi.get("address") if isinstance(noi, dict) else None
        if not isinstance(dc, dict):
            continue
        tinh = dc.get("addressLocality") or dc.get("addressRegion")
        if tinh and tinh not in dia_diem:
            dia_diem.append(tinh)

    kn = jp.get("experienceRequirements") or {}
    bc = jp.get("educationRequirements") or {}
    luong = ((jp.get("baseSalary") or {}).get("value") or {})

    # Văn bản gốc là thứ bước 2 đọc: đủ các mục mà người đọc tin thấy.
    van_ban = "\n\n".join(p for p in [
        tieu_de,
        "MÔ TẢ CÔNG VIỆC\n" + mo_ta if mo_ta else "",
        "YÊU CẦU CÔNG VIỆC\n" + yeu_cau if yeu_cau else "",
        ("PHÚC LỢI\n" + html_sang_van_ban(phuc_loi_html)) if phuc_loi_html else "",
        ("THÔNG TIN KHÁC\n" + html_sang_van_ban(thong_tin_khac_html))
        if thong_tin_khac_html else "",
    ] if p)

    return {
        "tieu_de": tieu_de,
        "cong_ty": ((jp.get("hiringOrganization") or {}).get("name") or "").strip(),
        "dia_diem": dia_diem,
        "ngay_dang": jp.get("datePosted"),
        "han_nop": jp.get("validThrough"),
        "nganh_nguon": jp.get("industry"),
        "kinh_nghiem_thang": kn.get("monthsOfExperience"),
        "kinh_nghiem_mo_ta": kn.get("description"),
        "bang_cap": bc.get("alternateName") or bc.get("credentialCategory"),
        "luong": luong.get("value") if isinstance(luong, dict) else luong,
        "the_nguon": jp.get("skills"),
        "mo_ta": mo_ta,
        "yeu_cau": yeu_cau,
        "van_ban_goc": van_ban,
        "html_goc": {"mo_ta": mo_ta_html.strip(), "yeu_cau": yeu_cau_html.strip(),
                     "phuc_loi": phuc_loi_html.strip()},
    }


# ------------------------------------------------------------------ luồng chính

def van_tay(tin: dict) -> str:
    """Dấu vân tay nội dung: cùng một tin đăng lại dưới mã khác vẫn bị coi là trùng."""
    goc = " ".join(bo_dau(tin.get(k) or "") for k in ("cong_ty", "tieu_de", "yeu_cau"))
    return hashlib.sha1(re.sub(r"\W+", "", goc).encode()).hexdigest()


def doc_da_co() -> list[dict]:
    if not FILE_RA.exists():
        return []
    with FILE_RA.open(encoding="utf-8") as f:
        return [json.loads(d) for d in f if d.strip()]


def lam_sach(ds: list[dict]) -> list[dict]:
    """Bỏ bản ghi không còn khớp luật hiện tại (sau khi sửa ``NHOM_NGHE``) hoặc trùng."""
    giu, thay = [], set()
    for t in ds:
        nhom = NHOM_NGHE.get(t["nhom_nghe"])
        vt = van_tay(t)
        if nhom is None or not tin_hop(nhom, t) or vt in thay:
            print(f"  loại: [{t['nhom_nghe']}] {t['tieu_de'][:70]}")
            continue
        thay.add(vt)
        t["ten_nhom_nghe"] = nhom["ten"]
        giu.append(t)
    return giu


def chia_chi_tieu(so_tin: int) -> dict[str, int]:
    """Chia đều ``so_tin`` cho các nhóm, phần dư dồn vào các nhóm đầu."""
    ma = list(NHOM_NGHE)
    thuong, du = divmod(so_tin, len(ma))
    return {m: thuong + (1 if i < du else 0) for i, m in enumerate(ma)}


def tieu_de_hop(nhom: dict, tieu_de: str) -> bool:
    t = bo_dau(tieu_de)
    return bool(re.search(nhom["chon"], t)) and not re.search(nhom["bo"], t)


def tin_hop(nhom: dict, tin: dict) -> bool:
    """Tiêu đề khớp và (nếu nhóm yêu cầu) ngành của tin khớp."""
    if not tin.get("tieu_de") or not tieu_de_hop(nhom, tin["tieu_de"]):
        return False
    return "nganh" not in nhom or bool(
        re.search(nhom["nganh"], bo_dau(tin.get("nganh_nguon") or "")))


def thu_nhom(tai: TrinhTai, ma_nhom: str, can: int, da_co_ma: set[str],
             da_co_vt: set[str], ghi) -> int:
    nhom = NHOM_NGHE[ma_nhom]
    them = 0
    for tu_khoa in nhom["tu_khoa"]:
        for trang in range(1, SO_TRANG_TOI_DA + 1):
            if them >= can:
                return them
            url = url_tim_kiem(tu_khoa, trang)
            try:
                ds = boc_danh_sach(tai.tai(url))
            except (urllib.error.URLError, PermissionError) as e:
                print(f"  bỏ trang tìm kiếm {url}: {e}", file=sys.stderr)
                break
            if not ds:
                break
            for ma, tieu_de, url_tin in ds:
                if them >= can:
                    return them
                if ma in da_co_ma or not tieu_de_hop(nhom, tieu_de):
                    continue
                try:
                    tin = boc_chi_tiet(tai.tai(url_tin), ma, url_tin)
                except (urllib.error.URLError, PermissionError) as e:
                    print(f"  bỏ tin {url_tin}: {e}", file=sys.stderr)
                    continue
                # Kiểm lại bằng tiêu đề thật và ngành trên trang chi tiết.
                if not tin_hop(nhom, tin):
                    continue
                if len(tin["mo_ta"]) + len(tin["yeu_cau"]) < DO_DAI_TOI_THIEU:
                    continue
                vt = van_tay(tin)
                if vt in da_co_vt:
                    continue
                ban_ghi = {
                    "tin_id": f"{NGUON}:{ma}",
                    "nguon": NGUON,
                    "url": url_tin,
                    "nhom_nghe": ma_nhom,
                    "ten_nhom_nghe": nhom["ten"],
                    "tu_khoa_tim": tu_khoa,
                    **tin,
                    "thu_luc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                }
                ghi(ban_ghi)
                da_co_ma.add(ma)
                da_co_vt.add(vt)
                them += 1
                print(f"  [{ma_nhom}] {them}/{can}  {tin['tieu_de'][:70]}")
    return them


def kiem_tra(ds: list[dict], so_tin: int, toi_thieu: int) -> bool:
    """Tiêu chí của bước 1: đủ số lượng, mỗi nhóm nghề ≥ ``toi_thieu`` tin."""
    dem = Counter(t["nhom_nghe"] for t in ds)
    trung = len(ds) - len({t["tin_id"] for t in ds})
    rong = sum(1 for t in ds if not t.get("van_ban_goc"))
    print(f"\nTổng: {len(ds)} tin (cần {so_tin}); trùng: {trung}; thiếu văn bản: {rong}")
    dat = len(ds) >= so_tin and trung == 0 and rong == 0
    for ma, nhom in NHOM_NGHE.items():
        ok = dem[ma] >= toi_thieu
        dat &= ok
        print(f"  {'✓' if ok else '✗'} {ma:<11} {nhom['ten']:<32} {dem[ma]:>3} tin")
    la = set(dem) - set(NHOM_NGHE)
    if la:
        print(f"  ✗ nhóm nghề lạ: {sorted(la)}")
        dat = False
    print("ĐẠT" if dat else "CHƯA ĐẠT")
    return dat


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--so-tin", type=int, default=50)
    ap.add_argument("--toi-thieu-moi-nhom", type=int, default=5)
    ap.add_argument("--thu-nho", action="store_true",
                    help="lượt thử nhỏ: 5 tin, không xét tiêu chí mỗi nhóm")
    ap.add_argument("--khoang-cach", type=float, default=3.0,
                    help="số giây tối thiểu giữa hai yêu cầu (mặc định 3)")
    ap.add_argument("--khong-dem", action="store_true",
                    help="bỏ qua bộ đệm, tải lại trang")
    ap.add_argument("--kiem-tra", action="store_true",
                    help="chỉ kiểm tra file kết quả đã có, không tải gì")
    a = ap.parse_args()

    if a.thu_nho:
        a.so_tin, a.toi_thieu_moi_nhom = 5, 0
    if a.so_tin < a.toi_thieu_moi_nhom * len(NHOM_NGHE):
        a.toi_thieu_moi_nhom = 0

    da_co = doc_da_co()
    if a.kiem_tra:
        return 0 if kiem_tra(da_co, a.so_tin, a.toi_thieu_moi_nhom) else 1

    THU_MUC_RA.mkdir(parents=True, exist_ok=True)
    sach = lam_sach(da_co)
    if len(sach) != len(da_co):
        FILE_RA.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n"
                                   for t in sach), encoding="utf-8")
    da_co = sach

    chi_tieu = chia_chi_tieu(a.so_tin)
    dem = Counter(t["nhom_nghe"] for t in da_co)
    da_co_ma = {t["tin_id"].split(":", 1)[1] for t in da_co}
    da_co_vt = {van_tay(t) for t in da_co}
    print(f"Đã có {len(da_co)} tin trong {FILE_RA.relative_to(GOC)}")

    tai = TrinhTai(a.khoang_cach, dung_dem=not a.khong_dem)
    with FILE_RA.open("a", encoding="utf-8") as f:
        def ghi(bg: dict) -> None:
            f.write(json.dumps(bg, ensure_ascii=False) + "\n")
            f.flush()

        for ma_nhom, can in chi_tieu.items():
            con = can - dem[ma_nhom]
            if con <= 0:
                continue
            print(f"\n== {ma_nhom}: cần thêm {con}")
            duoc = thu_nhom(tai, ma_nhom, con, da_co_ma, da_co_vt, ghi)
            if duoc < con:
                print(f"  ! chỉ thu được {duoc}/{con} — thêm từ khoá vào NHOM_NGHE",
                      file=sys.stderr)

    print(f"\nSố lần tải thật: {tai.so_lan_tai}")
    return 0 if kiem_tra(doc_da_co(), a.so_tin, a.toi_thieu_moi_nhom) else 1


if __name__ == "__main__":
    sys.exit(main())
