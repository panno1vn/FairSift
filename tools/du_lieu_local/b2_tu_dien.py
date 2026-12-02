#!/usr/bin/env python3
"""Bước 2 — dựng từ điển kỹ năng từ 50 tin tuyển dụng bằng mô hình chạy tại chỗ.

Xem ``docs/ke-hoach-du-lieu-local.md`` mục 4. Mô hình chỉ đọc **tin tuyển dụng**
(kết quả bước 1), không đọc CV. Bước này dùng mô hình ngôn ngữ **ngoại tuyến** để
dựng dữ liệu; hệ thống lúc vận hành không gọi mô hình này (mục 6.12 của báo cáo).

Ba phần:

- **2a** — mỗi tin một lần gọi Ollama, ép đầu ra theo JSON schema: danh sách
  ``{nguyen_van, ten_chuan, nhom}``. ``nhom`` là ``enum`` lấy từ ``NHOM_KY_NANG``
  của ``db/seed.py`` (thêm ``null``). Code kiểm ``nguyen_van`` có thật trong văn
  bản tin; không có thì loại (chống bịa). Ghi JSONL từng tin, chạy lại thì bỏ qua
  tin đã xong.
- **2b** — áp luật trong ``b2_luat.py`` (loại tính cách, phúc lợi, nhiệm vụ…; gộp và
  đổi tên chuẩn; ấn định nhóm), rồi gộp trùng theo ``bo_dau`` + chữ thường, giống chỉ mục
  ``ky_nang_ten_chuan_uq`` / ``tu_dong_nghia_uq``. Đếm số tin, đánh dấu chuỗi bị gán
  cho hai kỹ năng chuẩn và kỹ năng có nhiều nhóm.
- **2c** — xuất CSV để duyệt tay. **Không ghi database**: kỹ năng nạp vào sau khi
  duyệt mang ``da_duyet = false``, từ đồng nghĩa mang ``nguon = 'ai_de_xuat'``.

Chỉ dùng thư viện chuẩn. Cần Ollama đang chạy ở ``127.0.0.1:11434``.

    python3 tools/du_lieu_local/b2_tu_dien.py                 # 50 tin
    python3 tools/du_lieu_local/b2_tu_dien.py --thu-nho       # 8 tin (mỗi nhóm nghề một tin)
    python3 tools/du_lieu_local/b2_tu_dien.py --chi-tong-hop  # chỉ làm lại 2b, 2c
    python3 tools/du_lieu_local/b2_tu_dien.py --kiem-tra      # tiêu chí sau khi duyệt tay

Kết quả:

- ``data/thu_local/b2_trich_tung_tin.jsonl`` — đầu ra 2a, mỗi dòng một tin;
- ``data/thu_local/b2_tu_dien_duyet.csv`` — bảng duyệt tay. Điền cột ``giu``
  (``c`` = giữ, ``k`` = bỏ), sửa ``ten_chuan`` / ``nhom`` / ``tu_dong_nghia`` nếu cần.
  Chạy lại 2c sẽ **không** ghi đè file đã có cột ``giu`` được điền.
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from b2_luat import tao_bo_luat

GOC = Path(__file__).resolve().parents[2]
THU_MUC = GOC / "data" / "thu_local"
FILE_VAO = THU_MUC / "b1_tin_tuyen_dung.jsonl"
FILE_2A = THU_MUC / "b2_trich_tung_tin.jsonl"
FILE_CSV = THU_MUC / "b2_tu_dien_duyet.csv"
FILE_BI_LOC = THU_MUC / "b2_bi_loc.csv"
FILE_SEED = GOC / "db" / "seed.py"

MAY_OLLAMA = "http://127.0.0.1:11434"
MO_HINH = "qwen3:8b"
NUM_CTX = 8192
#: Trần token ra mỗi lần gọi. 48 tin đầu trung bình 1.072, nên 3000 là rộng; tin nào
#: chạm trần là mô hình đang sinh lặp (tin 35C862A0 lặp tới hết 300 s).
NUM_PREDICT = 3000
#: Lần gọi đầu 0 cho ổn định; gọi lại phải khác 0, vì với 0 mô hình lặp y hệt lần trước.
NHIET_DO = (0.0, 0.4)
TI_LE_GIU_TOI_THIEU = 0.85   # mục 5 của kế hoạch: ≥ 85% mục giữ lại sau duyệt tay

COT_BI_LOC = ["ten_chuan", "ly_do", "so_tin", "nguyen_van", "vi_du_tin"]
COT_CSV = ["giu", "ten_chuan", "nhom", "so_tin", "tu_dong_nghia", "da_co_trong_seed",
           "canh_bao", "vi_du_tin", "ghi_chu"]


# ---------------------------------------------------------------- tiện ích ----

def bo_dau(s: str) -> str:
    """Bỏ dấu tiếng Việt, viết thường — cùng ý với hàm ``bo_dau`` trong database."""
    s = unicodedata.normalize("NFD", s).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def khoa(s: str) -> str:
    """Khoá gộp trùng: bỏ dấu, chữ thường, gộp khoảng trắng.

    Bỏ cả dấu cách quanh ``/ - . & +``: tin viết "CI / CD", mô hình trả "CI/CD".
    """
    s = re.sub(r"\s+", " ", bo_dau(s)).strip()
    return re.sub(r"\s*([/\-.&+])\s*", r"\1", s)


def doc_seed() -> tuple[list[tuple[str, str, int]], list[tuple[str, str]],
                        list[tuple[str, str]]]:
    """Lấy ``NHOM_KY_NANG``, ``KY_NANG``, ``TU_DONG_NGHIA`` từ ``db/seed.py``.

    Đọc bằng ``ast`` thay vì ``import``: ``seed.py`` kéo theo SQLAlchemy và models,
    còn ở đây chỉ cần ba hằng. Một nguồn duy nhất cho danh sách nhóm.
    """
    can = {"NHOM_KY_NANG", "KY_NANG", "TU_DONG_NGHIA"}
    gia_tri = {}
    for nut in ast.parse(FILE_SEED.read_text(encoding="utf-8")).body:
        if isinstance(nut, ast.Assign) and len(nut.targets) == 1:
            ten = getattr(nut.targets[0], "id", None)
            if ten in can:
                gia_tri[ten] = ast.literal_eval(nut.value)
    thieu = can - gia_tri.keys()
    if thieu:
        raise SystemExit(f"Không tìm thấy {', '.join(sorted(thieu))} trong {FILE_SEED}")
    return gia_tri["NHOM_KY_NANG"], gia_tri["KY_NANG"], gia_tri["TU_DONG_NGHIA"]


def doc_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    return [json.loads(d) for d in p.read_text(encoding="utf-8").splitlines() if d.strip()]


# ------------------------------------------------------------------- 2a ----

def schema(ma_nhom: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "ky_nang": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "nguyen_van": {"type": "string"},
                        "ten_chuan": {"type": "string"},
                        "nhom": {"type": ["string", "null"], "enum": ma_nhom + [None]},
                    },
                    "required": ["nguyen_van", "ten_chuan", "nhom"],
                },
            },
        },
        "required": ["ky_nang"],
    }


#: Gợi ý thêm cho từng nhóm, ngoài ví dụ lấy từ ``KY_NANG`` của seed. Lượt thử đầu
#: chỉ đưa tên nhóm thì mô hình xếp OOP vào "phần mềm nghiệp vụ", Figma vào "tin học
#: văn phòng".
GOI_Y_NHOM = {
    "ngon_ngu_lt": "ngôn ngữ lập trình và truy vấn",
    "framework": "framework, thư viện, kiến trúc và nguyên lý lập trình (OOP, SOLID, "
                 "Design Pattern, Microservices, RESTful API)",
    "csdl": "hệ quản trị cơ sở dữ liệu, thiết kế dữ liệu",
    "devops": "hạ tầng, đám mây, container, CI/CD, giám sát, bảo mật hệ thống, Git",
    "kiem_thu": "kỹ thuật và công cụ kiểm thử (Selenium, Postman, JMeter, test case)",
    "du_lieu_bi": "phân tích dữ liệu, BI, ETL, kho dữ liệu, thống kê",
    "ai_hoc_may": "học máy, học sâu, mô hình ngôn ngữ lớn, NLP, thị giác máy tính, "
                  "RAG, prompt engineering, LangChain",
    "thiet_ke": "thiết kế đồ họa và giao diện: Figma, Photoshop, Illustrator, UI/UX",
    "ke_toan_tai_chinh": "nghiệp vụ kế toán, thuế, tài chính, kiểm toán",
    "kinh_doanh": "bán hàng, chăm sóc khách hàng, marketing, đàm phán",
    "nhan_su": "nghiệp vụ nhân sự: tuyển dụng, C&B, BHXH, luật lao động, đào tạo",
    "phan_mem_nghiep_vu": "phần mềm doanh nghiệp đóng gói: MISA, SAP, Fast, ERP, CRM, "
                          "HRM. KHÔNG gồm công cụ lập trình hay thiết kế",
    "tin_hoc_van_phong": "Word, Excel, PowerPoint, Google Sheets",
    "ky_nang_mem": "giao tiếp, làm việc nhóm, lãnh đạo, quản lý thời gian, giải quyết "
                   "vấn đề. Chỉ kỹ năng, không lấy tính cách (cẩn thận, trung thực)",
}

#: Ngoại ngữ đi bảng ``ngon_ngu`` riêng (mục 6.3), không phải kỹ năng.
_NGOAI_NGU = re.compile(
    r"\b(tieng (anh|nhat|trung|han|phap|duc)|english|japanese|chinese|korean|"
    r"ngoai ngu|toeic|ielts|jlpt)\b")
DAI_NGUYEN_VAN = 60   # ký tự; dài hơn là mô hình chép cả câu
DAI_TEN_CHUAN = 40


def loi_dan(nhom: list[tuple[str, str, int]], ky_nang_seed: list[tuple[str, str]]) -> str:
    vi_du = defaultdict(list)
    for ten, ma in ky_nang_seed:
        vi_du[ma].append(ten)
    ds_nhom = "\n".join(
        f"- {ma} ({ten}): {GOI_Y_NHOM.get(ma, '')}. Ví dụ: {', '.join(vi_du[ma][:5])}"
        for ma, ten, _ in nhom)
    return f"""Bạn trích kỹ năng từ một tin tuyển dụng tiếng Việt hoặc tiếng Anh.

Trả về JSON. Mỗi kỹ năng gồm:
- nguyen_van: CỤM TỪ NGẮN (1–5 từ) gọi tên kỹ năng, chép đúng từng chữ trong tin.
  KHÔNG chép cả câu. Câu "Thành thạo MS Excel và Power BI" cho hai mục với
  nguyen_van là "MS Excel" và "Power BI".
- ten_chuan: tên chuẩn của MỘT kỹ năng, tối đa 4 từ, không có dấu phẩy. Công nghệ,
  công cụ giữ tên gốc (ReactJS, Power BI, MISA). Kỹ năng nghiệp vụ viết tiếng Việt,
  viết hoa chữ đầu (Kế toán tổng hợp, Chăm sóc khách hàng).
- nhom: một mã nhóm dưới đây, hoặc null nếu không hợp nhóm nào.

Nhóm:
{ds_nhom}

Quy tắc:
- Kỹ năng là thứ ứng viên CÓ (công nghệ, công cụ, nghiệp vụ, phương pháp), không
  phải việc họ sẽ LÀM. "Thiết kế pipeline CI/CD" → kỹ năng là "CI/CD".
  "Hướng dẫn kỹ thuật cho kiểm thử viên" là nhiệm vụ, không lấy.
- Liệt kê nhiều thứ trong một câu thì tách: "Kubernetes, Docker, Ansible" là ba mục.
- KHÔNG lấy: ngoại ngữ (tiếng Anh, tiếng Nhật…), bằng cấp, chuyên ngành học, số năm
  kinh nghiệm, tuổi, giới tính, ngoại hình, tính cách, nơi làm việc, lương, phúc
  lợi, tên công ty, tên sản phẩm của công ty.
- Không lặp lại cùng một kỹ năng."""


class SinhLap(Exception):
    """Mô hình chạm ``NUM_PREDICT`` mà chưa dừng — coi là sinh lặp."""


def goi_ollama(may: str, mo_hinh: str, he_thong: str, van_ban: str, sch: dict,
               het_gio: float, nhiet_do: float) -> tuple[dict, dict]:
    than = {
        "model": mo_hinh,
        "messages": [{"role": "system", "content": he_thong},
                     {"role": "user", "content": van_ban}],
        "format": sch,
        "stream": False,
        "think": False,
        "options": {"temperature": nhiet_do, "num_ctx": NUM_CTX,
                    "num_predict": NUM_PREDICT},
    }
    yc = urllib.request.Request(f"{may}/api/chat", data=json.dumps(than).encode(),
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(yc, timeout=het_gio) as r:
        kq = json.load(r)
    if kq.get("done_reason") == "length":
        raise SinhLap(f"chạm trần {NUM_PREDICT} token ra")
    noi_dung = kq["message"]["content"]
    thong_so = {"token_vao": kq.get("prompt_eval_count"),
                "token_ra": kq.get("eval_count"),
                "giay": round(kq.get("total_duration", 0) / 1e9, 2)}
    return json.loads(noi_dung), thong_so


def co_trong_van_ban(nguyen_van: str, van_ban_khoa: str) -> bool:
    # Theo ranh giới từ, không phải chuỗi con: "Go" không được khớp trong "google".
    # Dùng (?<!\w) / (?!\w) thay cho \b để "C#", ".NET" vẫn khớp.
    k = khoa(nguyen_van)
    return bool(k) and re.search(rf"(?<!\w){re.escape(k)}(?!\w)", van_ban_khoa) is not None


def trich_mot_tin(tin: dict, a: argparse.Namespace, he_thong: str, sch: dict,
                  ma_nhom: set[str]) -> dict:
    vb = tin["van_ban_goc"]
    vb_khoa = khoa(vb)
    loi = None
    for lan in range(1, a.so_lan_thu + 1):
        nhiet_do = NHIET_DO[min(lan, len(NHIET_DO)) - 1]
        try:
            dau_ra, thong_so = goi_ollama(a.may, a.mo_hinh, he_thong, vb, sch, a.het_gio,
                                          nhiet_do)
            break
        except SinhLap as e:
            loi = f"sinh lặp: {e}"
            print(f"  {tin['tin_id']}: lần {lan} {loi}, gọi lại", file=sys.stderr)
        except json.JSONDecodeError as e:
            loi = f"JSON hỏng: {e}"
        except (urllib.error.URLError, TimeoutError) as e:
            loi = f"lỗi gọi Ollama: {e}"
            time.sleep(2 * lan)
    else:
        return {"tin_id": tin["tin_id"], "nhom_nghe": tin["nhom_nghe"],
                "mo_hinh": a.mo_hinh, "loi": loi, "ky_nang": [], "bi_loai": []}

    giu, loai, da_thay = [], [], set()
    for kn in dau_ra.get("ky_nang", []):
        nv, tc = kn.get("nguyen_van", "").strip(), kn.get("ten_chuan", "").strip()
        nhom = kn.get("nhom")
        if nhom not in ma_nhom:
            nhom = None
        if not nv or not tc:
            loai.append({**kn, "ly_do": "rỗng"})
        elif not co_trong_van_ban(nv, vb_khoa):
            loai.append({**kn, "ly_do": "không có trong tin"})
        elif _NGOAI_NGU.search(khoa(tc)):
            loai.append({**kn, "ly_do": "ngoại ngữ"})
        elif len(nv) > DAI_NGUYEN_VAN:
            loai.append({**kn, "ly_do": "nguyên văn quá dài"})
        elif len(tc) > DAI_TEN_CHUAN or "," in tc:
            loai.append({**kn, "ly_do": "tên chuẩn ghép hoặc quá dài"})
        elif (khoa(nv), khoa(tc)) in da_thay:
            continue
        else:
            da_thay.add((khoa(nv), khoa(tc)))
            giu.append({"nguyen_van": nv, "ten_chuan": tc, "nhom": nhom})
    return {"tin_id": tin["tin_id"], "nhom_nghe": tin["nhom_nghe"], "mo_hinh": a.mo_hinh,
            "loi_dan": hashlib.sha1(he_thong.encode()).hexdigest()[:8], **thong_so, "so_lan_goi": lan, "nhiet_do": nhiet_do, "ky_nang": giu, "bi_loai": loai,
            "thoi_diem": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def chay_2a(a: argparse.Namespace, nhom: list[tuple[str, str, int]],
            ky_nang_seed: list[tuple[str, str]]) -> None:
    tin = doc_jsonl(FILE_VAO)
    if not tin:
        raise SystemExit(f"Chưa có {FILE_VAO.relative_to(GOC)} — chạy bước 1 trước")
    if a.thu_nho:
        # Mỗi nhóm nghề một tin, để thử nhỏ vẫn thấy được cả CNTT lẫn nghiệp vụ.
        theo_nhom: dict[str, dict] = {}
        for t in tin:
            theo_nhom.setdefault(t["nhom_nghe"], t)
        tin = list(theo_nhom.values())[:a.so_tin_thu]

    da_xong = {d["tin_id"] for d in doc_jsonl(FILE_2A) if not d.get("loi")}
    con = [t for t in tin if t["tin_id"] not in da_xong]
    print(f"2a: {len(tin)} tin, đã xong {len(tin) - len(con)}, còn {len(con)} "
          f"— mô hình {a.mo_hinh}")
    if not con:
        return

    ma_nhom = [m for m, _, _ in nhom]
    he_thong, sch = loi_dan(nhom, ky_nang_seed), schema(ma_nhom)
    # Bỏ các dòng lỗi cũ: tin đó sẽ được gọi lại và ghi dòng mới.
    cu = [d for d in doc_jsonl(FILE_2A) if not d.get("loi")]
    FILE_2A.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in cu),
                       encoding="utf-8")
    with FILE_2A.open("a", encoding="utf-8") as f:
        for i, t in enumerate(con, 1):
            kq = trich_mot_tin(t, a, he_thong, sch, set(ma_nhom))
            f.write(json.dumps(kq, ensure_ascii=False) + "\n")
            f.flush()
            if kq.get("loi"):
                print(f"  [{i}/{len(con)}] {t['tin_id']}: ! {kq['loi']}", file=sys.stderr)
            else:
                print(f"  [{i}/{len(con)}] {t['tin_id']} ({t['nhom_nghe']}): "
                      f"{len(kq['ky_nang'])} giữ, {len(kq['bi_loai'])} loại, "
                      f"{kq['giay']} s")


# ------------------------------------------------------------------- 2b ----

def tong_hop(nhom: list[tuple[str, str, int]], ky_nang_seed: list[tuple[str, str]],
             tdn_seed: list[tuple[str, str]]) -> tuple[list[dict], list[dict]]:
    """Gộp kết quả 2a thành từ điển; trả về (dòng giữ, dòng bị luật ``b2_luat`` loại)."""
    ket_qua = [d for d in doc_jsonl(FILE_2A) if not d.get("loi")]
    tin_theo_id = {t["tin_id"]: t for t in doc_jsonl(FILE_VAO)}

    ten_hien = defaultdict(Counter)    # khoá tên chuẩn → các cách viết tên chuẩn
    nhom_cua = defaultdict(Counter)    # khoá tên chuẩn → nhóm được gán
    tin_cua = defaultdict(set)         # khoá tên chuẩn → các tin nhắc tới
    bien_the = defaultdict(Counter)    # khoá tên chuẩn → các nguyên văn
    chuan_cua_nv = defaultdict(set)    # khoá nguyên văn → các khoá tên chuẩn
    loc = {}                           # khoá tên chuẩn bị loại → thông tin

    ap_dung, nhom_cho = tao_bo_luat(khoa)
    nhom_seed = {khoa(t): m for t, m in ky_nang_seed}
    for d in ket_qua:
        for kn in d["ky_nang"]:
            ten, ly_do = ap_dung(kn["ten_chuan"], kn["nguyen_van"], d["nhom_nghe"])
            # Nguyên văn là chức danh ("Test Engineer" → Kiểm thử phần mềm): mô hình suy
            # kỹ năng từ tên vị trí, tin không nêu kỹ năng đó.
            _, ly_do_nv = ap_dung(kn["nguyen_van"])
            if ly_do is None and ly_do_nv == "tên vị trí / chức danh":
                ten, ly_do = kn["nguyen_van"], ly_do_nv
            k = khoa(ten)
            if ly_do:
                x = loc.setdefault(k, {"ten_chuan": ten, "ly_do": ly_do, "tin": set(),
                                       "nguyen_van": Counter()})
                x["tin"].add(d["tin_id"])
                x["nguyen_van"][kn["nguyen_van"]] += 1
                continue
            # Nhóm: seed trước, rồi luật, rồi mới tới nhóm mô hình gán.
            luat = nhom_cho(ten)
            n = nhom_seed.get(k) or (luat or None if luat is not None else kn["nhom"])
            ten_hien[k][ten] += 1
            nhom_cua[k][n] += 1
            tin_cua[k].add(d["tin_id"])
            # Tên chuẩn cũ bị gộp ("Golang") cũng là một cách viết của tên mới.
            for nv in {kn["nguyen_van"], kn["ten_chuan"]}:
                bien_the[k][nv] += 1
                chuan_cua_nv[khoa(nv)].add(k)

    # Đối chiếu với từ điển mẫu: một chuỗi đã là tên chuẩn hoặc từ đồng nghĩa.
    seed = {khoa(t): t for t, _ in ky_nang_seed}
    seed.update({khoa(tdn): t for t, tdn in tdn_seed})
    ten_nhom = {m for m, _, _ in nhom}

    dong = []
    for k, cach_viet in ten_hien.items():
        ten = cach_viet.most_common(1)[0][0]
        nhom_chon, _ = nhom_cua[k].most_common(1)[0]
        canh_bao = []
        if len(nhom_cua[k]) > 1:
            canh_bao.append("nhiều nhóm: " + ", ".join(
                f"{n or 'null'}×{c}" for n, c in nhom_cua[k].most_common()))
        tdn = []
        # Cùng khoá thì lấy cách viết có dấu: tin viết "Tinh luong", tên cũ "Tính lương".
        theo_khoa = defaultdict(list)
        for nv, n in bien_the[k].items():
            theo_khoa[khoa(nv)].append((nv, n))
        dai_dien = [(max(ds, key=lambda x: (sum(not c.isascii() for c in x[0]), x[1]))[0],
                     sum(n for _, n in ds)) for ds in theo_khoa.values()]
        for nv, _ in sorted(dai_dien, key=lambda x: -x[1]):
            knv = khoa(nv)
            # Chuỗi đã là tên chuẩn của kỹ năng khác ("Data visualization") thì không
            # làm từ đồng nghĩa cho kỹ năng này: một chuỗi chỉ trỏ tới một kỹ năng.
            if knv == k or knv in ten_hien or knv in {khoa(x) for x in tdn}:
                continue
            if len(chuan_cua_nv[knv]) > 1:
                khac = sorted(ten_hien[x].most_common(1)[0][0]
                              for x in chuan_cua_nv[knv] if x != k)
                canh_bao.append(f"'{nv}' cũng gán cho: {', '.join(khac)}")
            tdn.append(nv)
        da_co = seed.get(k) or next((seed[khoa(x)] for x in tdn if khoa(x) in seed), "")
        if nhom_chon is not None and nhom_chon not in ten_nhom:
            canh_bao.append(f"nhóm lạ: {nhom_chon}")
        vi_du = sorted(tin_cua[k])[:3]
        dong.append({
            "giu": "",
            "ten_chuan": ten,
            "nhom": nhom_chon or "",
            "so_tin": len(tin_cua[k]),
            "tu_dong_nghia": " | ".join(tdn),
            "da_co_trong_seed": da_co,
            "canh_bao": "; ".join(canh_bao),
            "vi_du_tin": " | ".join(
                f"{tin_theo_id[t]['tieu_de']} ({t})" if t in tin_theo_id else t
                for t in vi_du),
            "ghi_chu": "",
        })
    # Nhóm theo thứ tự hiển thị, trong nhóm thì kỹ năng nhiều tin nhắc lên trước.
    thu_tu = {m: tt for m, _, tt in nhom}
    dong.sort(key=lambda r: (thu_tu.get(r["nhom"], 99), -r["so_tin"],
                             khoa(r["ten_chuan"])))
    bi_loc = sorted(({
        "ten_chuan": x["ten_chuan"], "ly_do": x["ly_do"], "so_tin": len(x["tin"]),
        "nguyen_van": " | ".join(nv for nv, _ in x["nguyen_van"].most_common()),
        "vi_du_tin": " | ".join(sorted(x["tin"])[:3]),
    } for x in loc.values()), key=lambda r: (r["ly_do"], -r["so_tin"], khoa(r["ten_chuan"])))
    return dong, bi_loc


# ------------------------------------------------------------------- 2c ----

def da_duyet(p: Path) -> bool:
    if not p.exists():
        return False
    with p.open(encoding="utf-8-sig", newline="") as f:
        return any(r.get("giu", "").strip() for r in csv.DictReader(f))


def ghi_bi_loc(bi_loc: list[dict]) -> None:
    # Không cần giữ công duyệt: file này chỉ để soát lại luật, sinh lại mỗi lần chạy.
    with FILE_BI_LOC.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COT_BI_LOC)
        w.writeheader()
        w.writerows(bi_loc)


def ghi_csv(dong: list[dict]) -> Path:
    dich = FILE_CSV
    if da_duyet(FILE_CSV):
        # Không đè công duyệt tay: ghi sang file bên cạnh để người dùng tự so.
        dich = FILE_CSV.with_name(FILE_CSV.stem + "_moi.csv")
        print(f"! {FILE_CSV.name} đã được duyệt (cột giu đã điền) — ghi sang {dich.name}",
              file=sys.stderr)
    elif FILE_CSV.exists():
        # Chưa duyệt thì đè được, nhưng giữ ghi chú đã viết tay theo tên chuẩn.
        with FILE_CSV.open(encoding="utf-8-sig", newline="") as f:
            cu = {khoa(r["ten_chuan"]): r.get("ghi_chu", "") for r in csv.DictReader(f)}
        for r in dong:
            r["ghi_chu"] = r["ghi_chu"] or cu.get(khoa(r["ten_chuan"]), "")
    # utf-8-sig để Excel mở đúng tiếng Việt.
    with dich.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COT_CSV)
        w.writeheader()
        w.writerows(dong)
    return dich


# ------------------------------------------------------------- kiểm tra ----

def bao_cao_2a() -> None:
    ds = doc_jsonl(FILE_2A)
    if not ds:
        print("Chưa có kết quả 2a.")
        return
    loi = [d for d in ds if d.get("loi")]
    giu = sum(len(d["ky_nang"]) for d in ds)
    loai = Counter(x["ly_do"] for d in ds for x in d["bi_loai"])
    tong = giu + sum(loai.values())
    giay = [d["giay"] for d in ds if d.get("giay")]
    print(f"2a: {len(ds)} tin, lỗi {len(loi)}; {giu} kỹ năng giữ / {tong} mô hình trả về"
          + (f" ({giu / tong:.0%})" if tong else ""))
    for ly_do, n in loai.most_common():
        print(f"    loại vì {ly_do}: {n}")
    if giay:
        print(f"    thời gian mỗi tin: trung bình {sum(giay) / len(giay):.1f} s, "
              f"tổng {sum(giay) / 60:.1f} phút")


def kiem_tra() -> bool:
    bao_cao_2a()
    if not FILE_CSV.exists():
        print(f"Chưa có {FILE_CSV.name}.")
        return False
    with FILE_CSV.open(encoding="utf-8-sig", newline="") as f:
        dong = list(csv.DictReader(f))
    giu = Counter(r["giu"].strip().lower()[:1] for r in dong)
    chua = giu[""]
    co, khong = giu["c"], giu["k"]
    print(f"Duyệt tay: {len(dong)} mục — giữ {co}, bỏ {khong}, chưa duyệt {chua}")
    if chua:
        print("  CHƯA ĐẠT: còn mục chưa duyệt (cột 'giu' để trống)")
        return False
    ti_le = co / len(dong) if dong else 0
    dat = ti_le >= TI_LE_GIU_TOI_THIEU
    print(f"  Tỷ lệ giữ {ti_le:.1%} (cần ≥ {TI_LE_GIU_TOI_THIEU:.0%}) → "
          f"{'ĐẠT' if dat else 'CHƯA ĐẠT — xem mục 5 của kế hoạch'}")
    return dat


# ----------------------------------------------------------------- main ----

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--mo-hinh", default=MO_HINH)
    ap.add_argument("--may", default=MAY_OLLAMA, help="địa chỉ Ollama")
    ap.add_argument("--thu-nho", action="store_true",
                    help="lượt thử nhỏ: mỗi nhóm nghề một tin, tối đa --so-tin-thu")
    # 8 = mỗi nhóm nghề một tin; ít hơn thì chỉ thấy các nhóm CNTT đứng đầu.
    ap.add_argument("--so-tin-thu", type=int, default=8)
    ap.add_argument("--so-lan-thu", type=int, default=3,
                    help="số lần gọi lại khi JSON hỏng hoặc lỗi mạng")
    ap.add_argument("--het-gio", type=float, default=300, help="giây mỗi lần gọi")
    ap.add_argument("--chi-tong-hop", action="store_true",
                    help="không gọi mô hình, chỉ làm lại 2b và 2c từ kết quả 2a")
    ap.add_argument("--kiem-tra", action="store_true",
                    help="báo cáo 2a và tiêu chí duyệt tay, không làm gì khác")
    a = ap.parse_args()
    # Chạy nền với "> log" thì Python đệm cả khối, log trống tới lúc xong.
    sys.stdout.reconfigure(line_buffering=True)

    if a.kiem_tra:
        return 0 if kiem_tra() else 1

    nhom, ky_nang_seed, tdn_seed = doc_seed()
    THU_MUC.mkdir(parents=True, exist_ok=True)
    if not a.chi_tong_hop:
        chay_2a(a, nhom, ky_nang_seed)
    bao_cao_2a()

    dong, bi_loc = tong_hop(nhom, ky_nang_seed, tdn_seed)
    ghi_bi_loc(bi_loc)
    print(f"2b: luật b2_luat loại {len(bi_loc)} tên chuẩn → {FILE_BI_LOC.relative_to(GOC)}")
    for ly_do, n in Counter(r["ly_do"] for r in bi_loc).most_common():
        print(f"    {ly_do}: {n}")
    dich = ghi_csv(dong)
    n_canh_bao = sum(1 for r in dong if r["canh_bao"])
    n_moi = sum(1 for r in dong if not r["da_co_trong_seed"])
    print(f"2b/2c: {len(dong)} kỹ năng chuẩn ({n_moi} chưa có trong seed, "
          f"{n_canh_bao} có cảnh báo) → {dich.relative_to(GOC)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
