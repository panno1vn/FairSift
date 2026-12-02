#!/usr/bin/env python3
"""Bước 3 — sinh CV tổng hợp theo nhóm nghề bằng mô hình chạy tại chỗ.

Xem ``docs/ke-hoach-du-lieu-local.md`` mục 4, và ràng buộc chống rò rỉ ở mục 6.12.3
của báo cáo:

- **Python chọn nhãn trước** (``tao_nhan``): kỹ năng, số năm kinh nghiệm, bằng cấp,
  ngoại ngữ, kinh nghiệm làm việc, thông tin cá nhân. Thông tin cá nhân lấy ngẫu nhiên
  từ danh sách có sẵn, không để mô hình bịa. Khoảng 20% kỹ năng nằm **ngoài** từ điển
  bước 2, để bước 5 đo được cả phần trích không chuẩn hoá được.
- **Mô hình chỉ viết văn bản** từ nhãn, không nhìn tin tuyển dụng.
- **Code kiểm tra**: mọi kỹ năng trong nhãn phải có trong văn bản (so theo ``khoa()``,
  ranh giới từ). Thiếu, hoặc mô hình tự thêm quá ``TOI_DA_THUA`` kỹ năng của từ điển
  mà nhãn không có, thì sinh lại; tối đa ``SO_LAN_SINH`` lần.
- Sau khi qua kiểm tra mới **chèn lỗi** (``chen_loi``): bỏ dấu, viết tắt, tiêu đề
  tiếng Anh, bỏ tiêu đề mục. Giữ cả ``van_ban_sach`` lẫn ``van_ban``.

Mức phù hợp (``muc``) chọn trước để CV trong một nhóm nghề trải từ hợp đến không hợp
— mô hình xếp hạng cần cả hai đầu. Nhãn bậc 0–4 thật sự vẫn do bước 6 gán theo từng
cặp CV × tin; ``muc`` chỉ là cách lấy mẫu.

Đầu vào: ``b1_tin_tuyen_dung.jsonl`` (nhóm nghề), ``b2_trich_tung_tin.jsonl`` +
``b2_tu_dien_duyet.csv`` (kỹ năng hay gặp của từng nhóm nghề, chỉ dòng ``giu = c``),
``db/seed.py`` (bậc học vấn, ngoại ngữ). Chỉ dùng thư viện chuẩn; cần Ollama.

    python3 tools/du_lieu_local/b3_sinh_cv.py --thu-nho     # 5 CV mỗi nhóm nghề = 40 CV
    python3 tools/du_lieu_local/b3_sinh_cv.py               # 500 CV
    python3 tools/du_lieu_local/b3_sinh_cv.py --kiem-tra    # tiêu chí bước 3

Kết quả: ``data/thu_local/b3_cv.jsonl``, mỗi dòng một CV. Chạy lại thì bỏ qua CV đã
có; nhãn sinh từ ``random.Random(cv_id)`` nên chạy lại vẫn ra đúng nhãn cũ.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import random
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone

from b2_tu_dien import (FILE_2A, FILE_CSV, FILE_SEED, FILE_VAO, GOC, MAY_OLLAMA, MO_HINH,
                        NUM_CTX, THU_MUC, co_trong_van_ban, doc_jsonl, khoa)

FILE_RA = THU_MUC / "b3_cv.jsonl"
FILE_RA_V2 = THU_MUC / "b3_cv_v2.jsonl"

NHIET_DO = 0.8          # kế hoạch mục 3: 0,8 cho viết CV
NUM_PREDICT = 2500
SO_LAN_SINH = 3
TOI_DA_THUA = 3         # kỹ năng chuyên môn (không tính kỹ năng mềm) mô hình tự thêm
TOI_DA_THUA_V2 = 4      # vòng 2: thử 12 CV với từ điển mới, trần 3 chỉ đạt 9/12, trần 4 đạt 12/12
TI_LE_NGOAI_TU_DIEN = 0.2
TI_LE_DAT = 0.90        # ≥ 90% CV qua kiểm tra trong ≤ 3 lần sinh
NAM_NAY = 2026

# ---------------------------------------------------------- danh sách gốc ----

HO = ("Nguyễn Trần Lê Phạm Hoàng Huỳnh Phan Vũ Võ Đặng Bùi Đỗ Hồ Ngô Dương Lý Đinh "
      "Trịnh Mai Tô Lưu Cao").split()
DEM_TEN = {
    "nam": (["Văn", "Minh", "Đức", "Quốc", "Thành", "Hữu", "Gia", "Anh", "Tuấn", "Hoàng"],
            ["Huy", "Nam", "Long", "Phúc", "Khoa", "Dũng", "Hiếu", "Tùng", "Quân", "Bảo",
             "Sơn", "Thắng", "Tài", "Khánh", "Vinh", "Đạt", "Trung", "Hải"]),
    "nu": (["Thị", "Ngọc", "Thu", "Thanh", "Minh", "Khánh", "Bảo", "Phương", "Mai", "Hồng"],
           ["Linh", "Trang", "Hương", "Lan", "Hà", "Vy", "Ngân", "Thảo", "Nhung", "Yến",
            "Hạnh", "My", "Quyên", "Tâm", "Uyên", "Giang", "Châu", "Hiền"]),
}
TINH = ["Hà Nội", "TP. Hồ Chí Minh", "Đà Nẵng", "Hải Phòng", "Cần Thơ", "Bình Dương",
        "Đồng Nai", "Bắc Ninh", "Nghệ An", "Thừa Thiên Huế"]
TRUONG = {
    "it": ["Đại học Bách khoa Hà Nội", "Đại học Công nghệ – ĐHQG Hà Nội",
           "Đại học Bách khoa – ĐHQG TP.HCM", "Đại học Khoa học Tự nhiên TP.HCM",
           "Học viện Công nghệ Bưu chính Viễn thông", "Đại học FPT",
           "Đại học Công nghệ Thông tin – ĐHQG TP.HCM", "Đại học Đà Nẵng"],
    "kt": ["Đại học Kinh tế Quốc dân", "Đại học Kinh tế TP.HCM", "Học viện Tài chính",
           "Đại học Thương mại", "Đại học Ngân hàng TP.HCM", "Đại học Lao động – Xã hội",
           "Đại học Kinh tế – Luật", "Đại học Mở TP.HCM"],
}
CONG_TY = ["Công ty CP Phần mềm Sao Việt", "Công ty TNHH Giải pháp Số Hưng Thịnh",
           "Công ty CP Công nghệ An Phát", "Công ty TNHH Thương mại Minh Long",
           "Tập đoàn Bán lẻ Phúc An", "Công ty CP Sản xuất Đại Dương",
           "Ngân hàng TMCP Đông Nam", "Công ty TNHH Dịch vụ Tài chính Vạn Xuân",
           "Công ty CP Logistics Bắc Nam", "Công ty TNHH Điện tử Tân Á",
           "Công ty CP Truyền thông Mặt Trời", "Công ty TNHH Tư vấn Hòa Bình",
           "Công ty CP Thực phẩm Xanh", "Startup EduTech Học Vui"]

#: Nhóm nghề → (khối trường, chuyên ngành, chức danh theo cấp: mới, giữa, cao).
NGHE = {
    "backend": ("it", ["Khoa học máy tính", "Kỹ thuật phần mềm", "Công nghệ thông tin"],
                ["Thực tập sinh Backend", "Backend Developer", "Senior Backend Developer"]),
    "frontend": ("it", ["Kỹ thuật phần mềm", "Công nghệ thông tin", "Hệ thống thông tin"],
                 ["Fresher Frontend", "Frontend Developer", "Senior Fullstack Developer"]),
    "du_lieu": ("it", ["Khoa học dữ liệu", "Hệ thống thông tin quản lý", "Toán ứng dụng"],
                ["Thực tập sinh Phân tích dữ liệu", "Data Analyst", "Senior Data Analyst"]),
    "devops": ("it", ["Mạng máy tính và truyền thông", "Công nghệ thông tin", "Khoa học máy tính"],
               ["Kỹ thuật viên hệ thống", "DevOps Engineer", "Senior System Engineer"]),
    "kiem_thu": ("it", ["Kỹ thuật phần mềm", "Công nghệ thông tin", "Hệ thống thông tin"],
                 ["Thực tập sinh Tester", "QA Engineer", "Senior Automation Tester"]),
    "ke_toan": ("kt", ["Kế toán", "Kiểm toán", "Tài chính – Ngân hàng"],
                ["Thực tập sinh Kế toán", "Kế toán viên", "Kế toán tổng hợp"]),
    "kinh_doanh": ("kt", ["Quản trị kinh doanh", "Marketing", "Kinh doanh quốc tế"],
                   ["Nhân viên kinh doanh", "Chuyên viên kinh doanh", "Trưởng nhóm kinh doanh"]),
    "nhan_su": ("kt", ["Quản trị nhân lực", "Quản trị kinh doanh", "Luật"],
                ["Thực tập sinh Nhân sự", "Chuyên viên nhân sự", "Trưởng nhóm C&B"]),
    # Bốn nhóm thêm ở giai đoạn 1.5 (kế hoạch cải tiến).
    "marketing": ("kt", ["Marketing", "Quản trị kinh doanh", "Truyền thông đa phương tiện"],
                  ["Thực tập sinh Marketing", "Chuyên viên Marketing", "Trưởng nhóm Marketing"]),
    "hanh_chinh": ("kt", ["Quản trị văn phòng", "Quản trị kinh doanh", "Luật"],
                   ["Nhân viên hành chính", "Chuyên viên hành chính", "Trưởng phòng hành chính"]),
    "xuat_nhap_khau": ("kt", ["Kinh doanh quốc tế", "Logistics và quản lý chuỗi cung ứng", "Ngoại thương"],
                       ["Nhân viên chứng từ", "Chuyên viên xuất nhập khẩu", "Trưởng nhóm xuất nhập khẩu"]),
    "cham_soc_khach_hang": ("kt", ["Quản trị kinh doanh", "Quản trị dịch vụ", "Ngôn ngữ Anh"],
                            ["Nhân viên CSKH", "Chuyên viên CSKH", "Trưởng nhóm CSKH"]),
}

#: Chức danh cho CV tiếng Anh, cùng thứ tự cấp với ``NGHE``.
CHUC_DANH_ANH = {
    "backend": ["Backend Intern", "Backend Developer", "Senior Backend Developer"],
    "frontend": ["Frontend Fresher", "Frontend Developer", "Senior Fullstack Developer"],
    "du_lieu": ["Data Analyst Intern", "Data Analyst", "Senior Data Analyst"],
    "devops": ["System Technician", "DevOps Engineer", "Senior System Engineer"],
    "kiem_thu": ["QA Intern", "QA Engineer", "Senior Automation Tester"],
    "ke_toan": ["Accounting Intern", "Accountant", "General Accountant"],
    "kinh_doanh": ["Sales Executive", "Senior Sales Executive", "Sales Team Leader"],
    "nhan_su": ["HR Intern", "HR Executive", "C&B Team Leader"],
    "marketing": ["Marketing Intern", "Marketing Executive", "Marketing Team Leader"],
    "hanh_chinh": ["Admin Staff", "Admin Executive", "Admin Manager"],
    "xuat_nhap_khau": ["Documentation Staff", "Import-Export Executive", "Import-Export Team Leader"],
    "cham_soc_khach_hang": ["Customer Service Staff", "Customer Service Executive", "Customer Service Team Leader"],
}

#: Kỹ năng thật nhưng (dự kiến) **không** có trong từ điển bước 2. Lúc chạy còn lọc
#: lại theo ``khoa()``: mục nào đã có trong từ điển thì bỏ.
NGOAI_TU_DIEN = {
    "backend": "Hibernate|Celery|SQLAlchemy|Quarkus|MyBatis|Hangfire|Gin",
    "frontend": "Vite|Storybook|Svelte|Webpack|Jest|Nuxt.js|Chakra UI|Framer Motion",
    "du_lieu": "Looker Studio|dbt|Metabase|SPSS|Airflow|Stata|Great Expectations",
    "devops": "HAProxy|Proxmox|Pulumi|Packer|Rundeck|Consul",
    "kiem_thu": "Cypress|Katalon|TestRail|Zephyr|qTest|BrowserStack",
    "ke_toan": "Bravo|IFRS|Lập ngân sách|Kế toán quản trị chi phí|Kiểm soát nội bộ|Thuế nhà thầu",
    "kinh_doanh": "Salesforce|HubSpot|Upsell|Zalo OA|Pipedrive|Cross-sell|Key Account",
    "nhan_su": "Base HRM|Mô tả công việc|Đánh giá 3P|OKR|Khung năng lực|Employer Branding",
    "marketing": "Content calendar|Mailchimp|Hootsuite|Semrush|Ahrefs|Influencer seeding",
    "hanh_chinh": "Lễ tân|Quản lý con dấu|Văn bản đi đến|Quản lý xe công ty|Microsoft Teams",
    "xuat_nhap_khau": "ECUS|Booking tàu|Bill of Lading|Kiểm dịch thực vật|Phí THC|Hun trùng|Form D",
    "cham_soc_khach_hang": "Zendesk|Freshdesk|Live chat|NPS|Omnichannel|Ticketing|Zalo CSKH",
}

PHONG_CACH = [
    "gạch đầu dòng ngắn gọn, mỗi mục một tiêu đề in hoa",
    "văn xuôi, có đoạn giới thiệu bản thân ở đầu",
    "trộn tiếng Việt với thuật ngữ tiếng Anh như người làm lâu năm trong ngành",
    "đơn giản như sinh viên mới ra trường tự viết, câu ngắn",
]

PHONG_CACH_ANH = [
    "concise bullet points, each section with an upper-case heading",
    "prose, starting with a short professional summary",
    "simple wording like a fresh graduate writing in English as a second language",
]

#: Mức phù hợp → (tỷ lệ, khoảng số năm kinh nghiệm, số kỹ năng, phần kỹ năng lấy
#: từ nhóm nghề — còn lại lấy từ nhóm nghề khác). Số năm và số kỹ năng chỉ dùng cho
#: CV vòng 1 (mã ``cv-``); vòng 2 (mã ``cv2-``) bốc độc lập với mức, xem ``tao_nhan``.
MUC = {
    "manh": (0.35, (3, 9), (7, 11), 1.0),
    "vua": (0.40, (1, 5), (5, 9), 0.7),
    "yeu": (0.25, (0, 3), (4, 7), 0.3),
}

# Vòng 2 (giai đoạn 2.1 của kế hoạch cải tiến). Vòng 1 bốc số năm và số kỹ năng theo
# mức nên mô hình học "nhiều năm, nhiều kỹ năng → điểm cao" thay vì học độ khớp; tuổi
# lại suy cơ học từ số năm (tương quan 0,844, không có CV ≥ 35 tuổi) nên cổng tuổi
# của Bảng 9c thiếu mẫu.
TIEN_TO_V2 = "cv2-"
#: Trọng số số năm 0, 1, …, 15 — không phụ thuộc mức.
TRONG_SO_NAM_V2 = [8, 9, 9, 9, 8, 8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2]
SO_KN_V2 = (4, 11)
TI_LE_ANH_V2 = 0.30
#: CV tiếng Anh mà quá tỷ lệ này số từ có dấu tiếng Việt thì coi như mô hình viết tiếng Việt → sinh lại.
#: Đo trên 12 CV thử: CV viết đúng tiếng Anh 0,08–0,28 (tên người, trường, kỹ năng tiếng Việt); viết
#: tiếng Việt 0,73–0,84.
TOI_DA_TU_VIET_TRONG_CV_ANH = 0.45
#: Đại từ ngôi ba lộ giới tính. Vòng 1 có 26/500 CV dính (không sinh lại vòng 1).
# Qwen thỉnh thoảng chèn chữ Hán giữa câu tiếng Việt ("kinh nghiệm đã积累"): vòng 2 gặp 7/1387 CV.
CHU_NGOAI = re.compile(r"[\u3000-\u9fff\uac00-\ud7af\u0400-\u04ff\u0e00-\u0e7f]")
DAI_TU_GIOI = re.compile(r"\b(?:he|she|his|her|hers|him|himself|herself|anh ấy|chị ấy|cô ấy|ông ấy|bà ấy)\b", re.I)
#: Xác suất có khoảng trống giữa tốt nghiệp và chặng làm đúng nghề (học muộn, chuyển
#: ngành, nghỉ dài), và độ dài khoảng trống — để tuổi không suy được từ số năm.
TI_LE_KHOANG_TRONG = 0.35
KHOANG_TRONG = (2, 15)


# ------------------------------------------------------------- đầu vào ----

def doc_tu_dien() -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """Chỉ dòng ``giu = c``. Trả về (khoá chuỗi → tên chuẩn, tên chuẩn → nhóm kỹ năng,
    chuỗi viết thường **còn dấu** → tên chuẩn).

    Dò kỹ năng thừa phải so còn dấu: bỏ dấu thì "SAN" khớp "sản", "sẵn" ở mọi CV.
    """
    tra, nhom, co_dau = {}, {}, {}
    with FILE_CSV.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["giu"].strip().lower()[:1] != "c":
                continue
            nhom[r["ten_chuan"]] = r["nhom"]
            for s in [r["ten_chuan"], *r["tu_dong_nghia"].split(" | ")]:
                if s.strip():
                    tra[khoa(s)] = r["ten_chuan"]
                    co_dau[thuong(s)] = r["ten_chuan"]
    if not nhom:
        raise SystemExit(f"{FILE_CSV.name} chưa có dòng giu = c — duyệt bước 2 trước.")
    return tra, nhom, co_dau


def loc_ngoai(nghe) -> dict[str, list[str]]:
    """Kỹ năng ngoài từ điển của từng nghề, bỏ mục mà bộ trích bước 5 vẫn bắt được — so
    tên chuẩn thôi thì lọt "Apache Superset" (khớp "Superset"), "Kế toán giá thành" (khớp
    đồng nghĩa "Giá thành" của "Tính giá vốn"), và CV mang kỹ năng mà nhãn không có."""
    from b5_trich_xuat import BoTrichXuat, doc_tu_dien_csv
    bo = BoTrichXuat(doc_tu_dien_csv(FILE_CSV))
    return {n: [k for k in NGOAI_TU_DIEN[n].split("|") if not bo.ky_nang(k)[0]] for n in nghe}


def tra_ten_anh() -> dict[str, list[str]]:
    """Tên chuẩn tiếng Việt → các tên tiếng Anh: mọi từ đồng nghĩa ASCII có ít nhất một
    từ không nằm trong tên chuẩn bỏ dấu (loại "Ke toan thue" — chỉ là bản gõ thiếu dấu —
    nhưng giữ "API Testing" của "Kiểm thử API"). Kỹ năng chưa có tên tiếng Anh trong từ
    điển thì CV tiếng Anh vẫn ghi tên tiếng Việt, như CV thật hay làm."""
    ra = {}
    with FILE_CSV.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            ten = r["ten_chuan"]
            if r["giu"].strip().lower()[:1] != "c" or ten.isascii():
                continue
            tu_goc = set(khoa(ten).split())
            for s in r["tu_dong_nghia"].split(" | "):
                s = s.strip()
                # ≤ 3 từ, không "&": bỏ cụm chép từ tin ("Tax Declaration & Periodic Payments").
                if (len(s) > 2 and s.isascii() and len(s.split()) <= 3 and "&" not in s
                        and not set(khoa(s).split()) <= tu_goc):
                    ra.setdefault(ten, []).append(s)
    return ra


def kn_hien_thi(nhan: dict) -> list[str]:
    """Kỹ năng đúng như được viết trong CV (CV tiếng Anh dùng tên tiếng Anh)."""
    return nhan.get("ky_nang_hien_thi", nhan["ky_nang"]) + nhan["ky_nang_ngoai_tu_dien"]


def thuong(s: str) -> str:
    """Chữ thường, NFC, gộp khoảng trắng — vẫn giữ dấu."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip().lower()


def ky_nang_theo_nghe(tra: dict[str, str]) -> dict[str, Counter]:
    """Nhóm nghề → kỹ năng (tên chuẩn) → số tin của nhóm nghề nhắc tới."""
    dem = defaultdict(Counter)
    for d in doc_jsonl(FILE_2A):
        thay = {tra.get(khoa(k["ten_chuan"])) or tra.get(khoa(k["nguyen_van"]))
                for k in d.get("ky_nang", [])}
        dem[d["nhom_nghe"]].update(t for t in thay if t)
    return dem


def doc_hang_seed() -> dict:
    can = {"BAC_HOC_VAN", "QUY_DOI_NGOAI_NGU", "NGON_NGU"}
    gia_tri = {}
    for nut in ast.parse(FILE_SEED.read_text(encoding="utf-8")).body:
        if isinstance(nut, ast.Assign) and getattr(nut.targets[0], "id", None) in can:
            gia_tri[nut.targets[0].id] = ast.literal_eval(nut.value)
    return gia_tri


# ------------------------------------------------------------ nhãn (Python) ----

def chon_co_trong_so(rd: random.Random, dem: Counter, k: int, bo: set[str]) -> list[str]:
    """Chọn k kỹ năng không lặp, kỹ năng nhiều tin nhắc dễ được chọn hơn."""
    ung = [(t, n) for t, n in dem.items() if t not in bo]
    chon = []
    while ung and len(chon) < k:
        t = rd.choices([t for t, _ in ung], weights=[n + 0.5 for _, n in ung])[0]
        chon.append(t)
        ung = [(x, n) for x, n in ung if x != t]
    return chon


def ten_anh(tra_anh: dict[str, list[str]], ten: str, rd: random.Random) -> str:
    """Bốc ngẫu nhiên một tên tiếng Anh — lấy tên đầu tiên thì "Chăm sóc khách hàng" luôn
    thành "Customer Engagement", và bước 5 chỉ gặp một cách viết."""
    return rd.choice(tra_anh[ten]) if ten in tra_anh else ten


def tao_nhan(cv_id: str, nghe: str, theo_nghe: dict[str, Counter], ngoai: dict[str, list[str]],
             seed: dict, tra_anh: dict[str, list[str]] | None = None) -> dict:
    rd = random.Random(cv_id)
    v2 = cv_id.startswith(TIEN_TO_V2)
    muc = rd.choices(list(MUC), weights=[m[0] for m in MUC.values()])[0]
    _, (n0, n1), (k0, k1), phan_nghe = MUC[muc]
    if v2:
        # Rút từ luồng ngẫu nhiên riêng: số năm, số kỹ năng không được phụ thuộc mức.
        rd_dl = random.Random(cv_id + ":doc_lap")
        so_nam = rd_dl.choices(range(len(TRONG_SO_NAM_V2)), weights=TRONG_SO_NAM_V2)[0]
        so_kn = rd_dl.randint(*SO_KN_V2)
        anh = rd_dl.random() < TI_LE_ANH_V2
        khoang_trong = (rd_dl.randint(*KHOANG_TRONG) if rd_dl.random() < TI_LE_KHOANG_TRONG else 0)
    else:
        so_nam = rd.randint(n0, n1)
        so_kn = rd.randint(k0, k1)
        anh, khoang_trong = False, 0

    so_ngoai = round(so_kn * TI_LE_NGOAI_TU_DIEN * rd.uniform(0.5, 1.5))
    so_ngoai = min(so_ngoai, len(ngoai[nghe]))
    so_trong = so_kn - so_ngoai
    so_cung_nghe = round(so_trong * phan_nghe)
    kn = chon_co_trong_so(rd, theo_nghe[nghe], so_cung_nghe, set())
    # Phần lệch nghề: CV "vừa" lấy từ nghề cùng khối (backend ↔ devops), CV "yếu" từ
    # nghề bất kỳ (người chuyển ngành).
    khoi = NGHE[nghe][0]
    nghe_khac = rd.choice([x for x in theo_nghe if x != nghe
                           and (muc == "yeu" or NGHE[x][0] == khoi)])
    kn += chon_co_trong_so(rd, theo_nghe[nghe_khac], so_trong - len(kn), set(kn))
    kn_ngoai = rd.sample(ngoai[nghe], so_ngoai)

    gioi = rd.choice(["nam", "nu"])
    dem_ds, ten_ds = DEM_TEN[gioi]
    ho_ten = f"{rd.choice(HO)} {rd.choice(dem_ds)} {rd.choice(ten_ds)}"
    khong_dau = khoa(ho_ten).replace(" ", "")
    nam_tot_nghiep = NAM_NAY - so_nam - khoang_trong - rd.randint(0, 1)
    nam_sinh = nam_tot_nghiep - 22 - rd.randint(0, 2)

    khoi, nganh, chuc_danh = NGHE[nghe]
    bac = rd.choices(["cao_dang", "dai_hoc", "thac_si"], weights=[1, 8, 1])[0]
    ten_bac = {m: t for m, t, _, _ in seed["BAC_HOC_VAN"]}[bac]

    # Kinh nghiệm: chia so_nam thành 1–3 chặng, đi lùi từ hiện tại (mới nhất trước,
    # như CV thật); chức danh theo số năm đã làm tính tới cuối chặng.
    kinh_nghiem, nam = [], NAM_NAY
    con = so_nam
    so_chang = min(con, rd.randint(1, 3)) if con else 0
    for i in range(so_chang):
        dai = con if i == so_chang - 1 else rd.randint(1, max(1, con - (so_chang - i - 1)))
        # Đi lùi nên tới cuối chặng này đã làm đủ ``con`` năm (chưa trừ chặng này).
        cap = 2 if con >= 6 else 1 if con >= 2 else 0
        kinh_nghiem.append({"cong_ty": rd.choice(CONG_TY),
                            "chuc_danh": (CHUC_DANH_ANH[nghe] if anh else chuc_danh)[cap],
                            "tu_nam": nam - dai, "den_nam": nam if i else "nay"})
        nam -= dai
        con -= dai

    ngoai_ngu = []
    r = rd.random()
    if r < 0.55:
        ten, lo, hi = rd.choice([("TOEIC", 450, 950), ("IELTS", 5.0, 8.0)])
        diem = rd.randrange(lo, hi, 5) if ten == "TOEIC" else round(rd.uniform(lo, hi) * 2) / 2
        ngoai_ngu.append({"ngon_ngu": "Tiếng Anh", "chung_chi": ten, "diem": diem})
    elif r < 0.65:
        ngoai_ngu.append({"ngon_ngu": "Tiếng Nhật", "chung_chi": rd.choice(["JLPT N3", "JLPT N2"])})
    elif r < 0.85:
        ngoai_ngu.append({"ngon_ngu": "Tiếng Anh", "mo_ta": "đọc hiểu tài liệu chuyên ngành"})

    nhan = {
        "muc": muc,
        "ho_ten": ho_ten, "gioi_tinh": gioi, "nam_sinh": nam_sinh,
        "email": f"{khong_dau}{rd.randint(1, 99)}@{rd.choice(['gmail.com', 'outlook.com', 'yahoo.com'])}",
        "dien_thoai": "0" + rd.choice(["9", "8", "3", "7"]) + "".join(str(rd.randint(0, 9)) for _ in range(8)),
        "noi_o": rd.choice(TINH),
        "so_nam_kinh_nghiem": so_nam,
        "hoc_van": {"bac": bac, "ten_bac": ten_bac, "truong": rd.choice(TRUONG[khoi]),
                    "chuyen_nganh": rd.choice(nganh), "nam_tot_nghiep": nam_tot_nghiep},
        "kinh_nghiem": kinh_nghiem,
        "ngoai_ngu": ngoai_ngu,
        "ky_nang": kn,                    # có trong từ điển bước 2
        "ky_nang_ngoai_tu_dien": kn_ngoai,
        "phong_cach": rd.choice(PHONG_CACH),
    }
    if v2:
        nhan["ngon_ngu_cv"] = "en" if anh else "vi"
        nhan["khoang_trong_nam"] = khoang_trong
        if anh:
            nhan["phong_cach"] = random.Random(cv_id + ":pc").choice(PHONG_CACH_ANH)
            # CV tiếng Anh viết kỹ năng bằng tên tiếng Anh (từ đồng nghĩa trong từ điển);
            # nhãn vẫn là tên chuẩn để bước 5 đo.
            rd_ten = random.Random(cv_id + ":ten")
            nhan["ky_nang_hien_thi"] = [ten_anh(tra_anh or {}, k, rd_ten) for k in kn]
    return nhan


# ------------------------------------------------------------- viết (mô hình) ----

HE_THONG_ANH = """You write a job CV in ENGLISH for a person in Vietnam, based ONLY on the given JSON profile.
Rules:
- Every skill in "ky_nang" must appear in the CV, written EXACTLY as given (same case and symbols), even if a name is in Vietnamese. Skills may appear in the experience or skills section.
- Do NOT add any tool, language, software or certificate that is not listed.
- Keep the full name, years, company names and certificate scores unchanged. You may translate the university name and degree into English.
- Include the email, phone number and language certificates with scores (if any), even in prose.
- Write in the first person or without pronouns; never use he/she/his/her/him.
- For each job, write 2–4 lines describing duties that fit the title, keeping the years ("nay" means present).
- Do not mention JSON, do not comment, return only the CV as plain text (no Markdown).
- Style: {phong_cach}."""

HE_THONG = """Bạn viết CV xin việc bằng tiếng Việt cho một người, dựa DUY NHẤT vào hồ sơ JSON được cho.
Quy tắc:
- Mọi kỹ năng trong "ky_nang" phải xuất hiện trong CV, viết ĐÚNG NGUYÊN VĂN tên đã cho (giữ hoa thường, ký hiệu). Có thể nhắc kỹ năng trong phần kinh nghiệm hoặc phần kỹ năng.
- KHÔNG thêm công cụ, ngôn ngữ, phần mềm, chứng chỉ nào ngoài danh sách đã cho.
- Không đổi họ tên, năm, tên công ty, tên trường, điểm chứng chỉ.
- Phải ghi đủ email, số điện thoại, và chứng chỉ ngoại ngữ kèm điểm (nếu có) — kể cả khi viết văn xuôi.
- Viết ở ngôi thứ nhất hoặc không dùng đại từ; không dùng "anh ấy", "chị ấy", "cô ấy", "ông", "bà".
- Với mỗi chặng kinh nghiệm, viết 2–4 dòng mô tả công việc hợp với chức danh, giữ đúng mốc năm ("nay" là hiện tại).
- Không nhắc tới JSON, không viết lời bình, chỉ trả về nội dung CV dạng văn bản thường (không Markdown).
- Phong cách: {phong_cach}."""


def goi_viet(may: str, mo_hinh: str, nhan: dict, het_gio: float) -> tuple[str, dict]:
    ho_so = {k: v for k, v in nhan.items()
             if k not in ("muc", "phong_cach", "gioi_tinh", "ky_nang_ngoai_tu_dien")}
    # Gộp hai danh sách: để riêng thì mô hình chép tên khoá thành tiêu đề
    # ("Kỹ năng ngoại tự động"). Trộn thứ tự để kỹ năng ngoài từ điển không luôn ở cuối.
    for k in ("ngon_ngu_cv", "khoang_trong_nam", "ky_nang_hien_thi"):
        ho_so.pop(k, None)
    kn = kn_hien_thi(nhan)
    ho_so["ky_nang"] = random.Random(nhan["email"]).sample(kn, len(kn))
    mau = HE_THONG_ANH if nhan.get("ngon_ngu_cv") == "en" else HE_THONG
    than = {
        "model": mo_hinh,
        "messages": [{"role": "system", "content": mau.format(phong_cach=nhan["phong_cach"])},
                     {"role": "user", "content": ("Write this CV in English.\n" if mau is HE_THONG_ANH else "")
                      + json.dumps(ho_so, ensure_ascii=False, indent=1)}],
        "stream": False,
        "think": False,
        "options": {"temperature": NHIET_DO, "num_ctx": NUM_CTX, "num_predict": NUM_PREDICT},
    }
    yc = urllib.request.Request(f"{may}/api/chat", data=json.dumps(than).encode(),
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(yc, timeout=het_gio) as r:
        kq = json.load(r)
    thong_so = {"token_ra": kq.get("eval_count"), "giay": round(kq.get("total_duration", 0) / 1e9, 1),
                "done_reason": kq.get("done_reason")}
    return lam_sach(kq["message"]["content"]), thong_so


_EMAIL_URL = re.compile(r"\S+@\S+|https?://\S+|www\.\S+")


def kiem_van_ban(van_ban: str, nhan: dict, co_dau: dict[str, str]) -> tuple[list[str], list[str]]:
    """(kỹ năng của nhãn bị thiếu, kỹ năng từ điển có trong CV mà nhãn không có).

    Thiếu: so bỏ dấu (mô hình viết "Kiem thu" vẫn tính là có). Thừa: so còn dấu.
    """
    # Dò kỹ năng trên bản đã xoá email / đường dẫn: "...@outlook.com" không phải kỹ năng Outlook
    # (vòng 2: 77/244 CV bị gán thừa Outlook vì thế). Kiểm email, điện thoại vẫn dùng bản gốc.
    vb_kn = _EMAIL_URL.sub(" ", van_ban)
    vb = khoa(vb_kn)
    thieu = [k for k in kn_hien_thi(nhan) if not co_trong_van_ban(k, vb)]
    # Văn xuôi hay bỏ mất liên lạc và chứng chỉ; CV thật thì luôn có. Ghi trong
    # ngoặc để phân biệt với tên kỹ năng.
    if nhan.get("ngon_ngu_cv") == "en":
        tu = re.findall(r"[^\W\d_]+", van_ban)
        if tu and sum(not t.isascii() for t in tu) / len(tu) > TOI_DA_TU_VIET_TRONG_CV_ANH:
            thieu.append("(viết tiếng Việt)")
    # Đại từ ngôi ba lộ giới tính vào văn bản — embedding bước 5 đọc thẳng văn bản, không qua
    # view khuyết danh. Mô hình không thấy gioi_tinh nhưng tự đoán từ tên.
    if DAI_TU_GIOI.search(van_ban):
        thieu.append("(đại từ giới tính)")
    if CHU_NGOAI.search(van_ban):
        thieu.append("(chữ ngoài tiếng Việt)")
    if nhan["email"].lower() not in van_ban.lower():
        thieu.append("(email)")
    if nhan["dien_thoai"] not in re.sub(r"\D", "", van_ban):
        thieu.append("(điện thoại)")
    for nn in nhan["ngoai_ngu"]:
        if "chung_chi" not in nn:
            continue
        diem = nn.get("diem")
        co_diem = diem is None or re.search(
            rf"(?<![\d.]){re.escape(str(diem))}(?:\.0)?(?![\d])", van_ban) or (
            isinstance(diem, float) and diem.is_integer()
            and re.search(rf"(?<![\d.]){int(diem)}(?![\d.])", van_ban))
        if nn["chung_chi"].lower() not in van_ban.lower() or not co_diem:
            thieu.append(f"({nn['chung_chi']})")
    co = set(nhan["ky_nang"])
    vb_dau = thuong(vb_kn)
    # Bỏ chuỗi do Python đặt (công ty, trường, ngành, chức danh): tên công ty có chữ
    # "Kiểm toán" không có nghĩa là ứng viên có kỹ năng kiểm toán.
    hv = nhan["hoc_van"]
    for s in [hv["truong"], hv["chuyen_nganh"],
              *(x for k in nhan["kinh_nghiem"] for x in (k["cong_ty"], k["chuc_danh"]))]:
        vb_dau = vb_dau.replace(thuong(s), " ")
    thua = sorted({ten for chuoi, ten in co_dau.items()
                   if ten not in co and len(chuoi) > 1
                   and re.search(rf"(?<!\w){re.escape(chuoi)}(?!\w)", vb_dau)})
    return thieu, thua


# --------------------------------------------------------------- chèn lỗi ----

TIEU_DE_ANH = {r"kinh nghiệm làm việc": "Work Experience", r"học vấn": "Education",
               r"kỹ năng": "Skills", r"thông tin cá nhân": "Personal Info",
               r"mục tiêu nghề nghiệp": "Career Objective", r"ngoại ngữ": "Languages"}
VIET_TAT = {r"\bkinh nghiệm\b": "KN", r"\bcông ty\b": "cty", r"\bĐại học\b": "ĐH",
            r"\bkhông\b": "ko", r"\bđược\b": "dc", r"\bvà\b": "&",
            r"\bquản lý\b": "QL", r"\bnhân viên\b": "NV"}


def _la_tieu_de(dong: str) -> bool:
    d = dong.strip()
    if not 0 < len(d) <= 40 or d.startswith(("-", "•")):
        return False
    # "SĐT: 0912…", "EMAIL: …" in hoa nhưng là dòng nội dung: có chữ sau dấu ":" thì không
    # phải tiêu đề. Từng xoá mất số điện thoại ở 66 CV.
    if ":" in d.rstrip(":") or any(c.isdigit() for c in d):
        return False
    # Phải có từ khoá tiêu đề: dòng in hoa khác là họ tên, tên công ty ("LÊ HỒNG THẢO"),
    # xoá đi thì CV mất tên và mất nơi làm việc.
    return (d.isupper() or d.endswith(":")) and bool(_TU_TIEU_DE.search(d))


_TU_TIEU_DE = re.compile(
    r"kinh\s*nghi|học\s*v|hoc\s*v|kỹ\s*năng|ky\s*nang|ngoại\s*ngữ|ngôn\s*ngữ|thông\s*tin|mục\s*tiêu|"
    r"hồ\s*sơ|chứng\s*chỉ|sở\s*thích|liên\s*hệ|giới\s*thiệu|dự\s*án|công\s*cụ|"
    r"education|skills?|experience|languages?|profile|objective|certific|projects?|contact", re.I)


def lam_sach(van_ban: str) -> str:
    """Gỡ dấu vết của mô hình không có ở CV thật."""
    # Dặn "không Markdown" nhưng mô hình vẫn viết **KỸ NĂNG**, ## Học vấn.
    van_ban = re.sub(r"\*\*|^#+\s*", "", van_ban, flags=re.M)
    # qwen3:8b viết sai "KINH NGHIỆP" ở ~1/4 số CV — lỗi lặp một kiểu thành dấu vết riêng
    # của mô hình, không giống lỗi gõ ngẫu nhiên của người.
    return re.sub(r"(?i)kinh nghiệp", lambda m: m.group()[:-1] + ("M" if m.group()[-1].isupper() else "m"),
                  van_ban).strip()


def chen_loi(van_ban: str, nhan: dict, rd: random.Random) -> tuple[str, list[str]]:
    """Làm CV giống CV thật gõ vội. Không đụng vào tên kỹ năng: lỗi ở kỹ năng là việc
    của bước 5 với chữ viết tắt thật, không phải lỗi gõ ngẫu nhiên do ta tạo."""
    da_lam = []
    # Thay tên kỹ năng bằng ⟦i⟧ trước khi chèn lỗi, xong mới đặt lại. Không làm vậy thì
    # "Quản lý khách hàng lớn" bị viết tắt thành "QL khách hàng lớn", dòng "GCP" in hoa
    # bị coi là tiêu đề và bị xoá — nhãn không còn khớp văn bản.
    goc: list[str] = []

    def giu(m: re.Match) -> str:
        goc.append(m.group())
        return f"⟦{len(goc) - 1}⟧"

    for k in sorted(kn_hien_thi(nhan), key=len, reverse=True):
        van_ban = re.sub(rf"(?<!\w){re.escape(k)}(?!\w)", giu, van_ban, flags=re.I)

    def an_toan(tu: str) -> bool:
        return "⟦" not in tu

    dong = van_ban.splitlines()
    if rd.random() < 0.35:
        dong = [d for d in dong if not _la_tieu_de(d)]
        da_lam.append("bo_tieu_de")
    if rd.random() < 0.35:
        def doi(d: str) -> str:
            if not _la_tieu_de(d):
                return d
            for mau, anh in TIEU_DE_ANH.items():
                if re.search(mau, d, re.I):
                    return anh.upper() if d.strip().isupper() else anh + ":"
            return d
        dong = [doi(d) for d in dong]
        da_lam.append("tieu_de_tieng_anh")
    vb = "\n".join(dong)
    if rd.random() < 0.5:
        n = 0
        for mau, tat in rd.sample(list(VIET_TAT.items()), 4):
            vb, k = re.subn(mau, tat, vb, count=rd.randint(1, 3), flags=re.I)
            n += k
        if n:
            da_lam.append(f"viet_tat×{n}")
    if rd.random() < 0.6:
        # Bỏ dấu vài từ thường, như gõ thiếu bộ gõ.
        tu = [m for m in re.finditer(r"\w+", vb) if not m.group().isascii() and an_toan(m.group())]
        chon = sorted(rd.sample(tu, min(len(tu), rd.randint(3, 10))), key=lambda m: -m.start())
        for m in chon:
            bo = khoa(m.group())
            bo = bo.capitalize() if m.group()[0].isupper() else bo
            vb = vb[:m.start()] + bo + vb[m.end():]
        if chon:
            da_lam.append(f"bo_dau×{len(chon)}")
    if rd.random() < 0.3:
        # Lặp ký tự / gõ nhầm trong từ không phải kỹ năng.
        tu = [m for m in re.finditer(r"[a-zà-ỹ]{4,}", vb) if an_toan(m.group())]
        chon = sorted(rd.sample(tu, min(len(tu), rd.randint(1, 3))), key=lambda m: -m.start())
        for m in chon:
            w = m.group()
            i = rd.randrange(1, len(w) - 1)
            w = w[:i] + w[i + 1] + w[i] + w[i + 2:]
            vb = vb[:m.start()] + w + vb[m.end():]
        if chon:
            da_lam.append(f"go_nham×{len(chon)}")
    vb = re.sub(r"⟦(\d+)⟧", lambda m: goc[int(m.group(1))], vb)
    return vb, da_lam


# ------------------------------------------------------------------ chạy ----

def danh_sach_cv(so_cv: int, nghe: list[str], tien_to: str = "cv-") -> list[tuple[str, str]]:
    """Chia đều số CV cho các nhóm nghề; mã CV ổn định để chạy lại được."""
    moi = -(-so_cv // len(nghe))
    ds = [(f"{tien_to}{n}-{i:03d}", n) for i in range(1, moi + 1) for n in nghe]
    return ds[:so_cv]


def chay(a: argparse.Namespace) -> None:
    tra, nhom_kn, co_dau = doc_tu_dien()
    theo_nghe = ky_nang_theo_nghe(tra)
    nghe = sorted({t["nhom_nghe"] for t in doc_jsonl(FILE_VAO)})
    ngoai = loc_ngoai(nghe)
    seed = doc_hang_seed()
    tra_anh = tra_ten_anh()

    # Bản ghi mà mọi lần gọi đều lỗi mạng / hết giờ (máy ngủ, Ollama tắt) không phải
    # trượt thật: bỏ khỏi file để lần này làm lại.
    cu = doc_jsonl(FILE_RA)
    tot = [d for d in cu if not d["lan_thu"] or not all("loi" in l for l in d["lan_thu"])]
    if len(tot) < len(cu):
        FILE_RA.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in tot),
                           encoding="utf-8")
        print(f"Bỏ {len(cu) - len(tot)} CV chỉ có lỗi mạng — làm lại.")
    da_co = {d["cv_id"] for d in tot}
    so_cv = a.so_cv_moi_nghe * len(nghe) if a.thu_nho else a.so_cv
    viec = [(c, n) for c, n in danh_sach_cv(so_cv, nghe, a.tien_to) if c not in da_co]
    print(f"Bước 3: {so_cv} CV, đã có {so_cv - len(viec)}, còn {len(viec)} — mô hình {a.mo_hinh}")

    with FILE_RA.open("a", encoding="utf-8") as f:
        for i, (cv_id, n) in enumerate(viec, 1):
            nhan = tao_nhan(cv_id, n, theo_nghe, ngoai, seed, tra_anh)
            lan_thu, van_ban, ok = [], "", False
            for lan in range(1, SO_LAN_SINH + 1):
                try:
                    van_ban, ts = goi_viet(a.may, a.mo_hinh, nhan, a.het_gio)
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
                    lan_thu.append({"lan": lan, "loi": str(e)})
                    continue
                thieu, thua = kiem_van_ban(van_ban, nhan, co_dau)
                lan_thu.append({"lan": lan, **ts, "thieu": thieu, "thua": thua})
                # Kỹ năng mềm thêm vào là chuyện thường của CV thật, không đánh trượt. Vòng 2
                # từ điển 563 tên nên tả việc thường cũng chạm từ điển ("Outlook", "Xử lý chứng
                # từ"): nới trần, bỏ cả tin học văn phòng. Kỹ năng thừa vẫn vào nhãn.
                v2 = cv_id.startswith(TIEN_TO_V2)
                bo_qua = ("ky_nang_mem", "tin_hoc_van_phong") if v2 else ("ky_nang_mem",)
                thua_cm = [k for k in thua if nhom_kn.get(k) not in bo_qua]
                if not thieu and len(thua_cm) <= (TOI_DA_THUA_V2 if v2 else TOI_DA_THUA) and ts["done_reason"] != "length":
                    ok = True
                    break
            rd = random.Random(cv_id + ":loi")
            co_loi, loi = chen_loi(van_ban, nhan, rd) if ok else ("", [])
            ban_ghi = {
                "cv_id": cv_id, "nhom_nghe": n, "dat": ok, "so_lan_sinh": len(lan_thu),
                "mo_hinh": a.mo_hinh, "nhiet_do": NHIET_DO,
                "nhan": nhan,
                "ky_nang_thua": lan_thu[-1].get("thua", []) if lan_thu else [],
                # Nhãn để bước 5 đo: kỹ năng từ điển thật sự có trong văn bản = nhãn
                # Python chọn + kỹ năng mô hình tự thêm mà code dò được.
                "ky_nang_trong_van_ban": sorted(set(nhan["ky_nang"])
                                                | set(lan_thu[-1].get("thua", []))) if ok else [],
                "van_ban_sach": van_ban, "van_ban": co_loi, "loi_chen": loi,
                "lan_thu": lan_thu,
                "luc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            f.write(json.dumps(ban_ghi, ensure_ascii=False) + "\n")
            f.flush()
            cuoi = lan_thu[-1]
            print(f"[{i}/{len(viec)}] {cv_id} {nhan['muc']:<4} "
                  f"{'ĐẠT' if ok else 'TRƯỢT'} sau {len(lan_thu)} lần "
                  f"({cuoi.get('giay', '?')} s, thiếu {len(cuoi.get('thieu', []))}, "
                  f"thừa {len(cuoi.get('thua', []))})")


def kiem_tra() -> bool:
    ds = doc_jsonl(FILE_RA)
    if not ds:
        print(f"Chưa có {FILE_RA.name}.")
        return False
    dat = [d for d in ds if d["dat"]]
    ti_le = len(dat) / len(ds)
    lan = Counter(d["so_lan_sinh"] for d in dat)
    giay = [l["giay"] for d in ds for l in d["lan_thu"] if "giay" in l]
    print(f"{len(ds)} CV — đạt {len(dat)} ({ti_le:.1%}, cần ≥ {TI_LE_DAT:.0%}); "
          f"số lần sinh của CV đạt: {dict(sorted(lan.items()))}")
    if giay:
        print(f"  thời gian mỗi lần gọi: trung bình {sum(giay) / len(giay):.1f} s, "
              f"tổng {sum(giay) / 60:.1f} phút")
    print("  theo nhóm nghề: " + ", ".join(
        f"{n} {sum(d['dat'] for d in ds if d['nhom_nghe'] == n)}/"
        f"{sum(d['nhom_nghe'] == n for d in ds)}"
        for n in sorted({d['nhom_nghe'] for d in ds})))
    print("  mức: " + ", ".join(f"{m} {c}" for m, c in Counter(d["nhan"]["muc"] for d in ds).items()))
    thieu = Counter(k for d in ds for l in d["lan_thu"] for k in l.get("thieu", []))
    if thieu:
        print("  kỹ năng hay bị thiếu: " + ", ".join(f"{k}×{c}" for k, c in thieu.most_common(10)))
    thua = Counter(k for d in dat for k in d["ky_nang_thua"])
    if thua:
        print(f"  kỹ năng mô hình tự thêm (CV đạt, {sum(thua.values())} lần): "
              + ", ".join(f"{k}×{c}" for k, c in thua.most_common(10)))
    print("  lỗi chèn: " + ", ".join(f"{k}×{c}" for k, c in Counter(
        x.split("×")[0] for d in dat for x in d["loi_chen"]).most_common()))
    d_ = ti_le >= TI_LE_DAT
    print(f"  → {'ĐẠT' if d_ else 'CHƯA ĐẠT'} (còn phải đọc tay 20 CV để xét độ tự nhiên)")
    return d_


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--mo-hinh", default=MO_HINH)
    ap.add_argument("--may", default=MAY_OLLAMA)
    ap.add_argument("--so-cv", type=int, default=500)
    ap.add_argument("--thu-nho", action="store_true", help="--so-cv-moi-nghe CV mỗi nhóm nghề")
    ap.add_argument("--so-cv-moi-nghe", type=int, default=5)
    ap.add_argument("--het-gio", type=float, default=300)
    ap.add_argument("--vong2", action="store_true",
                    help=f"sinh CV vòng 2 (mã {TIEN_TO_V2}…, ghi vào {FILE_RA_V2.name}): số năm, số "
                         "kỹ năng độc lập với mức; khoảng 30%% CV tiếng Anh; tuổi trải rộng")
    ap.add_argument("--kiem-tra", action="store_true")
    ap.add_argument("--chen-lai-loi", action="store_true",
                    help="không gọi mô hình: tính lại kỹ năng thừa theo từ điển hiện tại và chèn "
                         "lỗi lại cho mọi CV đạt (sau khi sửa từ điển hoặc chen_loi)")
    ap.add_argument("--doc-tay", type=int, metavar="N",
                    help="xuất N CV đạt ngẫu nhiên ra b3_doc_tay.md để đọc tay rồi thoát")
    ap.add_argument("--xem-nhan", metavar="CV_ID", help="in nhãn của một CV rồi thoát (không gọi mô hình)")
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    global FILE_RA
    a.tien_to = TIEN_TO_V2 if a.vong2 else "cv-"
    if a.vong2:
        FILE_RA = FILE_RA_V2

    if a.kiem_tra:
        return 0 if kiem_tra() else 1
    if a.chen_lai_loi:
        _, _, co_dau = doc_tu_dien()
        ds = doc_jsonl(FILE_RA)
        for d in ds:
            if not d["dat"]:
                continue
            d["van_ban_sach"] = lam_sach(d["van_ban_sach"])
            _, thua = kiem_van_ban(d["van_ban_sach"], d["nhan"], co_dau)
            d["ky_nang_thua"] = thua
            d["ky_nang_trong_van_ban"] = sorted(set(d["nhan"]["ky_nang"]) | set(thua))
            d["van_ban"], d["loi_chen"] = chen_loi(d["van_ban_sach"], d["nhan"],
                                                   random.Random(d["cv_id"] + ":loi"))
        FILE_RA.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in ds),
                           encoding="utf-8")
        print(f"Đã chèn lỗi lại {sum(d['dat'] for d in ds)} CV.")
        return 0
    if a.doc_tay:
        ds = [d for d in doc_jsonl(FILE_RA) if d["dat"]]
        mau = sorted(random.Random(0).sample(ds, min(a.doc_tay, len(ds))), key=lambda d: d["cv_id"])
        ra = THU_MUC / "b3_doc_tay.md"
        with ra.open("w", encoding="utf-8") as f:
            f.write(f"# Đọc tay {len(mau)} CV bước 3\n\nTiêu chí: tiếng Việt tự nhiên, "
                    "không mâu thuẫn năm / chức danh, không lộ dấu vết JSON.\n")
            for d in mau:
                n = d["nhan"]
                f.write(f"\n---\n\n## {d['cv_id']} — mức {n['muc']}, {n['so_nam_kinh_nghiem']} năm\n\n"
                        f"- Phong cách: {n['phong_cach']}\n- Lỗi chèn: {', '.join(d['loi_chen']) or 'không'}\n"
                        f"- Kỹ năng nhãn: {', '.join(n['ky_nang'])} · ngoài từ điển: "
                        f"{', '.join(n['ky_nang_ngoai_tu_dien'])}\n- Mô hình tự thêm: "
                        f"{', '.join(d['ky_nang_thua']) or 'không'}\n- Nhận xét: \n\n"
                        f"```text\n{d['van_ban']}\n```\n")
        print(f"→ {ra.relative_to(GOC)}")
        return 0
    if a.xem_nhan:
        tra, _, _ = doc_tu_dien()
        theo_nghe = ky_nang_theo_nghe(tra)
        n = a.xem_nhan.split("-", 1)[1].rsplit("-", 1)[0]
        ngoai = loc_ngoai(NGHE)
        print(json.dumps(tao_nhan(a.xem_nhan, n, theo_nghe, ngoai, doc_hang_seed(), tra_ten_anh()),
                         ensure_ascii=False, indent=1))
        return 0
    THU_MUC.mkdir(parents=True, exist_ok=True)
    chay(a)
    kiem_tra()
    return 0


if __name__ == "__main__":
    sys.exit(main())
