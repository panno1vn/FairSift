"""Đặc trưng cho mô hình xếp hạng, điểm công thức (Bảng 9), lọc cứng (giai đoạn 1) và câu giải thích.

**Khớp huấn luyện.** ``dac_trung_mo_hinh`` phải ra đúng con số mà
``tools/du_lieu_local/b7_huan_luyen.py::dac_trung`` đã tính lúc huấn luyện mô hình vòng 3, chỉ khác
nguồn dữ liệu: ở đây kỹ năng là ``ky_nang_id`` đọc qua ``ho_so.v_ho_so_khuyet_danh`` (CLAUDE.md:
không đọc bảng gốc), yêu cầu lấy từ tiêu chí chuyên viên khai thay vì trích từ chữ của tin. Phép thử
``tests/test_khop_huan_luyen.py`` đưa cùng đầu vào qua cả hai hàm và đòi trùng từng đặc trưng.

Hai chỗ cố ý giống bản huấn luyện dù trông lạ:

- Đặc trưng ``diem_cong_thuc`` tính bằng trọng số MẶC ĐỊNH 40/30/20/10, vì lúc huấn luyện mô hình
  chỉ thấy trọng số đó. Dòng ``nguon_cham = 'cong_thuc'`` ghi xuống database thì dùng trọng số chuyên
  viên khai cho vị trí (đúng mục 6.5).
- Không có kỹ năng ưu tiên thì phần 30% của kỹ năng ưu tiên tính đủ (``diem_ut = 1``) — Bảng 9 đọc
  đúng chữ, và mô hình đã học như thế. Thứ hạng không đổi vì mọi hồ sơ cùng được cộng như nhau.
"""
from __future__ import annotations

import re
import unicodedata
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

TRONG_SO_MAC_DINH = {"kn": 0.4, "nam": 0.3, "hoc": 0.2, "nn": 0.1}   # Bảng 9
TY_LE_BAT_BUOC = 0.7
TEN_THANH_PHAN = {"kn": "Kỹ năng", "nam": "Kinh nghiệm", "hoc": "Học vấn", "nn": "Ngoại ngữ"}


def bo_dau(s: str) -> str:
    """Như ``tools/du_lieu_local/b2_tu_dien.bo_dau``."""
    s = unicodedata.normalize("NFD", s).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def khoa(s: str) -> str:
    """Như ``b2_tu_dien.khoa``: chuỗi CV gặp có cùng khoá với tên chuẩn thì là khớp tên chuẩn (1,0),
    khác khoá là khớp qua từ đồng nghĩa (0,9)."""
    s = re.sub(r"\s+", " ", bo_dau(s)).strip()
    return re.sub(r"\s*([/\-.&+])\s*", r"\1", s)


@dataclass(frozen=True)
class YeuCau:
    """Yêu cầu của một vị trí, dựng từ ``tieu_chi_sang_loc``."""
    bb: frozenset          # kỹ năng bắt buộc (ky_nang_id)
    ut: frozenset          # kỹ năng ưu tiên
    nam: float             # số năm kinh nghiệm yêu cầu, 0 = không yêu cầu
    bac: float             # điểm quy đổi của bậc học yêu cầu (bac_hoc_van.diem_quy_doi), 0 = không yêu cầu
    trong_so: dict = field(default_factory=lambda: dict(TRONG_SO_MAC_DINH))   # khai cho vị trí, cộng = 1
    nam_bat_buoc: bool = False
    bac_bat_buoc: bool = False
    ten_bac: str | None = None
    nn_bat_buoc: bool = False
    diem_nn_toi_thieu: float = 0.0


@dataclass(frozen=True)
class HoSo:
    """Một dòng của ``ho_so.v_ho_so_khuyet_danh`` (đã quy đổi bậc học sang điểm)."""
    ky_nang: frozenset              # cac_ky_nang
    dong_nghia: frozenset           # cac_ky_nang_dong_nghia (khớp qua từ đồng nghĩa)
    so_nam: float | None            # NULL = không đọc được
    bac_cv: float                   # diem_quy_doi của bậc cao nhất, 0 = không rõ
    diem_nn: float                  # điểm ngoại ngữ quy đổi thang 100, 0 = không có
    co_chung_chi: bool


@dataclass
class KhopNguNghia:
    """Kỹ năng yêu cầu chưa có trong CV nhưng gần nghĩa với một kỹ năng của CV."""
    muc: float                      # cosine, chặn trên ``tran``
    gan_voi: object                 # ky_nang_id của CV gần nhất


def khop_ngu_nghia(yeu_cau: set, cv: set, cosine: Callable[[object, object], float | None],
                   nguong: float, tran: float) -> dict:
    """Như ``b7_ngu_nghia.NguNghia.khop_kn``: với mỗi kỹ năng yêu cầu chưa khớp, lấy cosine lớn nhất
    với các kỹ năng của CV; dưới ngưỡng thì bỏ."""
    ra = {}
    for t in yeu_cau - cv:
        tot, gan = None, None
        for k in cv:
            c = cosine(t, k)
            if c is not None and (tot is None or c > tot):
                tot, gan = c, k
        if tot is not None and tot >= nguong:
            ra[t] = KhopNguNghia(min(tot, tran), gan)
    return ra


@dataclass
class KetQuaDacTrung:
    dac_trung: dict                 # đủ đặc trưng của bản huấn luyện (kể cả cái mô hình không dùng)
    diem_bb: float
    diem_ut: float
    ti_le_nam: float
    ngu_nghia: dict                 # ky_nang_id yêu cầu → KhopNguNghia


def tinh(hs: HoSo, yc: YeuCau, ngu_nghia: dict | None, cos_cv_tin: float | None) -> KetQuaDacTrung:
    """``ngu_nghia`` = kết quả ``khop_ngu_nghia`` (None nếu không có vector — bỏ nhóm ngữ nghĩa, như
    ``--khong-ngu-nghia`` của bản huấn luyện)."""
    cv_kn = set(hs.ky_nang)
    muc = {t: (0.9 if t in hs.dong_nghia else 1.0) for t in cv_kn}
    bb, ut = set(yc.bb), set(yc.ut)
    khop_bb, khop_ut = cv_kn & bb, cv_kn & ut
    nn_kn = {t: v for t, v in (ngu_nghia or {}).items() if v.muc > 0}
    diem_bb = ((sum(muc[t] for t in khop_bb) + sum(v.muc for t, v in nn_kn.items() if t in bb)) / len(bb)
               if bb else 1.0)
    diem_ut = ((sum(muc[t] for t in khop_ut) + sum(v.muc for t, v in nn_kn.items() if t in ut)) / len(ut)
               if ut else 1.0)
    nam = hs.so_nam
    nam0 = nam if nam is not None else 0.0
    ti_le_nam = min(nam0 / yc.nam, 1.0) if yc.nam else 1.0
    tp_kn = TY_LE_BAT_BUOC * diem_bb + (1 - TY_LE_BAT_BUOC) * diem_ut
    ts = TRONG_SO_MAC_DINH
    cong_thuc = 100 * (ts["kn"] * tp_kn + ts["nam"] * ti_le_nam + ts["hoc"] * hs.bac_cv / 100
                       + ts["nn"] * hs.diem_nn / 100)
    dt = {
        "kn_yc_bb": len(bb), "kn_yc_ut": len(ut), "kn_cv": len(cv_kn),
        "kn_khop_bb": len(khop_bb), "kn_khop_ut": len(khop_ut),
        "kn_thieu_bb": len(bb - cv_kn),
        "ti_le_khop_bb": diem_bb if bb else -1, "ti_le_khop_ut": diem_ut if ut else -1,
        "ti_le_cv_lien_quan": len(khop_bb | khop_ut) / len(cv_kn) if cv_kn else 0.0,
        "kn_khop_dong_nghia": sum(1 for t in khop_bb | khop_ut if muc[t] < 1),
        "nam_cv": nam0, "nam_khong_ro": int(nam is None), "nam_yc": yc.nam,
        "ti_le_nam": ti_le_nam, "thieu_nam": max(yc.nam - nam0, 0.0),
        "bac_cv": hs.bac_cv, "bac_yc": yc.bac, "dat_bac": int(hs.bac_cv >= yc.bac),
        "diem_nn": hs.diem_nn, "co_chung_chi": int(hs.co_chung_chi),
        "diem_cong_thuc": round(cong_thuc, 3),
    }
    if ngu_nghia is not None:
        dt["cos_cv_tin"] = cos_cv_tin if cos_cv_tin is not None else 0.0
        dt["kn_khop_ngu_nghia"] = len(nn_kn)
    return KetQuaDacTrung(dt, diem_bb, diem_ut, ti_le_nam, nn_kn)


# --------------------------------------------------------------- công thức ----

@dataclass
class DiemCongThuc:
    diem_ky_nang: float
    diem_kinh_nghiem: float
    diem_hoc_van: float
    diem_ngoai_ngu: float
    diem_tong: float
    trong_so: dict


def cong_thuc(kq: KetQuaDacTrung, hs: HoSo, yc: YeuCau) -> DiemCongThuc:
    """Điểm Bảng 9 với trọng số chuyên viên khai cho vị trí — dòng ``nguon_cham = 'cong_thuc'``."""
    tp = {
        "kn": 100 * (TY_LE_BAT_BUOC * kq.diem_bb + (1 - TY_LE_BAT_BUOC) * kq.diem_ut),
        "nam": 100 * kq.ti_le_nam,
        "hoc": float(hs.bac_cv),
        "nn": float(hs.diem_nn),
    }
    tong_ts = sum(yc.trong_so.values()) or 1.0
    ts = {k: yc.trong_so.get(k, 0.0) / tong_ts for k in TRONG_SO_MAC_DINH}
    tong = sum(ts[k] * tp[k] for k in tp)
    return DiemCongThuc(*(round(min(max(tp[k], 0.0), 100.0), 2) for k in ("kn", "nam", "hoc", "nn")),
                        round(min(max(tong, 0.0), 100.0), 2), ts)


# ---------------------------------------------------------------- lọc cứng ----

def loc_cung(kq: KetQuaDacTrung, hs: HoSo, yc: YeuCau, ten_ky_nang: dict) -> list[str]:
    """Giai đoạn 1 (mục 6.5): lý do không đạt tiêu chí bắt buộc, viết thành câu cụ thể để chuyên
    viên đối chiếu. Hồ sơ không đạt VẪN được chấm và vẫn nằm trong bảng xếp hạng."""
    ly_do = []
    thieu = sorted((ten_ky_nang.get(t, str(t)) for t in yc.bb - hs.ky_nang - set(kq.ngu_nghia)), key=str.lower)
    if thieu:
        ly_do.append("Thiếu kỹ năng bắt buộc: " + ", ".join(thieu))
    if yc.nam_bat_buoc and yc.nam > 0:
        if hs.so_nam is None:
            ly_do.append(f"Không đọc được số năm kinh nghiệm (yêu cầu {_so(yc.nam)} năm)")
        elif hs.so_nam < yc.nam:
            ly_do.append(f"Yêu cầu {_so(yc.nam)} năm kinh nghiệm, hồ sơ có {_so(hs.so_nam)} năm")
    if yc.bac_bat_buoc and yc.bac > 0 and hs.bac_cv < yc.bac:
        ly_do.append(f"Yêu cầu bậc học từ {yc.ten_bac or 'mức đã khai'} trở lên"
                     + ("" if hs.bac_cv else ", hồ sơ không ghi rõ bậc học"))
    if yc.nn_bat_buoc and hs.diem_nn < max(yc.diem_nn_toi_thieu, 1e-9):
        ly_do.append("Chưa có chứng chỉ ngoại ngữ đạt mức yêu cầu" if hs.co_chung_chi
                     else "Không có chứng chỉ ngoại ngữ")
    return ly_do


# --------------------------------------------------------------- giải thích ----

def _so(x: float) -> str:
    """3.5 → "3,5"; 3.0 → "3"."""
    return f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def giai_thich_cong_thuc(d: DiemCongThuc, kq: KetQuaDacTrung, hs: HoSo, yc: YeuCau,
                         ten_ky_nang: dict, ly_do: list[str]) -> str:
    """Mẫu câu ở mục 6.5 — mỗi dòng đọc thẳng số đã tính, không có chữ sinh tự do."""
    pt = {k: f"{round(v * 100):d}%" for k, v in d.trong_so.items()}
    dong = [f"Điểm theo công thức trọng số: {_so(d.diem_tong)}/100. Đây là đề xuất để chuyên viên "
            f"xem xét, hệ thống không tự loại hồ sơ."]
    khop_bb = len(hs.ky_nang & yc.bb) + sum(1 for t in kq.ngu_nghia if t in yc.bb)
    cau = f"• {TEN_THANH_PHAN['kn']} ({pt['kn']}): "
    cau += f"khớp {khop_bb}/{len(yc.bb)} kỹ năng bắt buộc" if yc.bb else "không khai kỹ năng bắt buộc"
    if yc.ut:
        khop_ut = len(hs.ky_nang & yc.ut) + sum(1 for t in kq.ngu_nghia if t in yc.ut)
        cau += f", {khop_ut}/{len(yc.ut)} kỹ năng ưu tiên"
    thieu = sorted((ten_ky_nang.get(t, "?") for t in yc.bb - hs.ky_nang - set(kq.ngu_nghia)), key=str.lower)
    if thieu:
        cau += ". Thiếu: " + ", ".join(thieu)
    gan = [f"{ten_ky_nang.get(t, '?')} ≈ {ten_ky_nang.get(v.gan_voi, '?')}" for t, v in kq.ngu_nghia.items()]
    if gan:
        cau += ". Gần nghĩa: " + "; ".join(sorted(gan))
    dong.append(cau + ".")
    if hs.so_nam is None:
        nam = "không đọc được số năm kinh nghiệm"
    else:
        nam = f"{_so(hs.so_nam)} năm"
    dong.append(f"• {TEN_THANH_PHAN['nam']} ({pt['nam']}): {nam}"
                + (f", yêu cầu {_so(yc.nam)} năm." if yc.nam else ", vị trí không yêu cầu số năm."))
    dong.append(f"• {TEN_THANH_PHAN['hoc']} ({pt['hoc']}): điểm quy đổi bậc học {_so(hs.bac_cv)}/100"
                + (f", yêu cầu {yc.ten_bac}." if yc.ten_bac else "."))
    dong.append(f"• {TEN_THANH_PHAN['nn']} ({pt['nn']}): "
                + (f"điểm quy đổi {_so(hs.diem_nn)}/100." if hs.co_chung_chi else "không ghi chứng chỉ ngoại ngữ."))
    if ly_do:
        dong.append("Chưa đạt tiêu chí bắt buộc: " + "; ".join(ly_do) + ". Hồ sơ vẫn nằm trong danh sách.")
    return "\n".join(dong)


#: Tên đặc trưng đọc được, cho câu giải thích của dòng mô hình.
TEN_DAC_TRUNG = {
    "ti_le_khop_bb": "mức khớp kỹ năng bắt buộc", "ti_le_khop_ut": "mức khớp kỹ năng ưu tiên",
    "kn_khop_bb": "số kỹ năng bắt buộc khớp", "kn_khop_ut": "số kỹ năng ưu tiên khớp",
    "kn_thieu_bb": "số kỹ năng bắt buộc còn thiếu", "kn_yc_bb": "số kỹ năng bắt buộc của vị trí",
    "kn_yc_ut": "số kỹ năng ưu tiên của vị trí", "ti_le_cv_lien_quan": "tỷ lệ kỹ năng của CV liên quan vị trí",
    "kn_khop_dong_nghia": "kỹ năng khớp qua từ đồng nghĩa", "kn_khop_ngu_nghia": "kỹ năng gần nghĩa",
    "nam_khong_ro": "không đọc được số năm kinh nghiệm", "nam_yc": "số năm vị trí yêu cầu",
    "ti_le_nam": "mức đáp ứng số năm kinh nghiệm", "thieu_nam": "số năm kinh nghiệm còn thiếu",
    "bac_cv": "bậc học", "bac_yc": "bậc học vị trí yêu cầu", "dat_bac": "đạt bậc học yêu cầu",
    "diem_nn": "điểm ngoại ngữ quy đổi", "co_chung_chi": "có chứng chỉ ngoại ngữ",
    "diem_cong_thuc": "điểm công thức", "cos_cv_tin": "độ gần giữa nội dung CV và mô tả công việc",
}


def giai_thich_mo_hinh(diem: float, ma_phien_ban: str, dong_gop: dict[str, float], so_y: int = 3) -> str:
    len_ = sorted(((v, k) for k, v in dong_gop.items() if v > 0), reverse=True)[:so_y]
    xuong = sorted((v, k) for k, v in dong_gop.items() if v < 0)[:so_y]
    dong = [f"Gợi ý của mô hình xếp hạng ({ma_phien_ban}): {_so(diem)}/100 — vị trí tương đối so với dữ "
            f"liệu huấn luyện, chỉ để tham khảo; cột chính vẫn là điểm công thức."]
    if len_:
        dong.append("• Đẩy lên: " + "; ".join(TEN_DAC_TRUNG.get(k, k) for _, k in len_) + ".")
    if xuong:
        dong.append("• Kéo xuống: " + "; ".join(TEN_DAC_TRUNG.get(k, k) for _, k in xuong) + ".")
    return "\n".join(dong)


def chi_tiet_ky_nang(kq: KetQuaDacTrung, hs: HoSo, yc: YeuCau, d: DiemCongThuc,
                     tieu_chi: dict[object, uuid.UUID], ten_ky_nang: dict) -> list[dict]:
    """Một dòng ``chi_tiet_diem_ky_nang`` cho mỗi tiêu chí kỹ năng: khớp bằng cách nào, góp bao
    nhiêu điểm vào điểm tổng."""
    ra = []
    for nhom, ty_le in ((yc.bb, TY_LE_BAT_BUOC), (yc.ut, 1 - TY_LE_BAT_BUOC)):
        for t in nhom:
            if t in hs.ky_nang:
                cach, muc, ghi = ("tu_dong_nghia", 0.9, None) if t in hs.dong_nghia else ("ten_chuan", 1.0, None)
            elif t in kq.ngu_nghia:
                v = kq.ngu_nghia[t]
                cach, muc, ghi = "ngu_nghia", v.muc, f"gần nghĩa với {ten_ky_nang.get(v.gan_voi, '?')}"
            else:
                cach, muc, ghi = "khong_khop", 0.0, None
            gop = d.trong_so["kn"] * ty_le * muc / len(nhom) * 100
            ra.append({"tieu_chi_id": tieu_chi[t], "ky_nang_id": t, "cach_khop": cach,
                       "muc_khop": round(muc, 4), "diem_dong_gop": round(gop, 2), "ghi_chu": ghi})
    return ra


# ------------------------------------------------------- mô tả vị trí cho e5 ----

#: Như ``b6_gan_nhan``: câu nhắc tuổi / giới tính bị bỏ trước khi mã hoá mô tả vị trí.
_NHAY_CAM = re.compile(r"\btuổi\b|độ\s*tuổi|giới\s*tính|\bnam\s*/\s*nữ\b|\bnữ\s*/\s*nam\b|\bage\b|\bgender\b",
                       re.I)
DAI_TIN = 3000


def mo_ta_vi_tri(tieu_de: str, mo_ta: str | None, yeu_cau: str | None,
                 kinh_nghiem_mo_ta: str | None, bang_cap: str | None) -> str:
    """Chép từ ``b6_gan_nhan.mo_ta_vi_tri``. Lúc huấn luyện hai dòng kinh nghiệm / bằng cấp lấy từ
    chữ của tin cào về; ở hệ thống thật dựng từ tiêu chí chuyên viên khai (``mo_ta_tieu_chi``)."""
    def sach(s: str | None) -> str:
        cau = re.split(r"(?<=[.;!?])\s+|\n|(?=\s[-•]\s)", s or "")
        return " ".join(c.strip() for c in cau if c.strip() and not _NHAY_CAM.search(c))

    than = f"Mô tả công việc: {sach(mo_ta)}\nYêu cầu: {sach(yeu_cau)}"
    return (f"VỊ TRÍ: {tieu_de}\n"
            f"Kinh nghiệm yêu cầu: {kinh_nghiem_mo_ta or 'không ghi'}\n"
            f"Bằng cấp yêu cầu: {bang_cap or 'không ghi'}\n"
            f"{than[:DAI_TIN]}")
