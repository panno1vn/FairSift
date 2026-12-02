"""Khớp huấn luyện: code lúc chấm thật phải ra đúng con số mà mô hình đã thấy lúc học.

Chạy bản gốc (``tools/du_lieu_local``) và bản backend (``sang_loc.ai``) trên cùng dữ liệu: toàn bộ CV
tổng hợp lần 1 + lần 2 và mọi cặp đã dùng huấn luyện mô hình vòng 3. Lệch ở đâu là mô hình chấm sai
mà không báo lỗi gì — nên phép thử đòi trùng TỪNG trường.

Cần dữ liệu ``data/thu_local`` (không nằm trong image Docker) — thiếu thì bỏ qua.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import pytest

GOC = Path(__file__).resolve().parents[2]
BO_THU = GOC / "tools" / "du_lieu_local"
THU_MUC = GOC / "data" / "thu_local"
GOI = GOC / "backend" / "mo_hinh" / "cham-diem-v3"

#: ``diem_cong_thuc`` được làm tròn 3 chữ số sau khi cộng các mức khớp; hai bản duyệt tập kỹ năng
#: theo thứ tự khác nhau nên tổng số thực lệch ~1e-15, và 2/8.319 cặp rơi đúng ranh làm tròn
#: (chênh 0,001 trên thang 100). Các đặc trưng còn lại phải trùng tuyệt đối.
SAI_SO = {"diem_cong_thuc": 1.1e-3}

pytestmark = pytest.mark.skipif(not (THU_MUC / "b3_cv_v2.jsonl").exists(), reason="không có dữ liệu bộ thử")


@pytest.fixture(scope="module")
def goc():
    sys.path.insert(0, str(BO_THU))
    import b2_tu_dien
    import b5_trich_xuat
    import b8_ocr
    return b2_tu_dien, b5_trich_xuat, b8_ocr


@pytest.fixture(scope="module")
def cac_cv(goc):
    b2 = goc[0]
    ds = list(b2.doc_jsonl(THU_MUC / "b3_cv.jsonl")) + list(b2.doc_jsonl(THU_MUC / "b3_cv_v2.jsonl"))
    return [c for c in ds if c.get("dat")]


def test_bo_trich_trung_tung_truong(goc, cac_cv):
    b2, b5, _ = goc
    from sang_loc.ai.trich_xuat import BoTrichXuat
    tu_dien = b5.doc_tu_dien_csv(b2.FILE_CSV)
    cu, moi = b5.BoTrichXuat(tu_dien), BoTrichXuat(tu_dien, hom_nay=dt.date(b5.NAM_NAY, b5.THANG_NAY, 1))
    lech = [c["cv_id"] for c in cac_cv if cu.trich(c["van_ban"]).dict() != moi.trich(c["van_ban"]).dict()]
    assert len(cac_cv) > 1800 and not lech, f"{len(lech)} CV trích khác bản huấn luyện: {lech[:5]}"


def test_che_danh_tinh_trung_tung_ky_tu(goc, cac_cv):
    from sang_loc.ai.che_danh_tinh import che, la_cv
    b8 = goc[2]
    lech = [c["cv_id"] for c in cac_cv if b8.che(c["van_ban"]) != che(c["van_ban"])]
    assert not lech, f"{len(lech)} CV che khác bản huấn luyện: {lech[:5]}"
    assert all(b8.la_cv(c["van_ban"]) == la_cv(c["van_ban"]) for c in cac_cv[:300])


def test_dac_trung_trung_ban_huan_luyen_tren_moi_cap(goc):
    """Đưa từng cặp đã huấn luyện qua ``b7_huan_luyen.dac_trung`` và ``sang_loc.ai.dac_trung.tinh``."""
    sys.path.insert(0, str(BO_THU))
    import b7_huan_luyen as b7
    import b7_ngu_nghia as b7n
    from b2_tu_dien import doc_jsonl, khoa as khoa_goc
    from b5_trich_xuat import BoTrichXuat as BoGoc, doc_tu_dien_csv
    from b2_tu_dien import FILE_CSV, FILE_VAO

    from sang_loc.ai import dac_trung as dtr
    from sang_loc.ai.mo_hinh import nap_goi

    goi = nap_goi(GOI)
    bo = BoGoc(doc_tu_dien_csv(FILE_CSV))
    seed = b7.hang_seed()
    bac_diem = {m: d for m, _, _, d in seed["BAC_HOC_VAN"]}
    yc_tin = {t["tin_id"]: b7.yeu_cau_tin(t, bo) for t in doc_jsonl(FILE_VAO)}
    vec = b7n._nap_dem()
    nn = b7n.NguNghia(vec, goi.nguong_ngu_nghia)
    trich = {d["cv_id"]: d for f in ("b5_trich_xuat.jsonl", "b5_trich_xuat_v2.jsonl")
             for d in doc_jsonl(THU_MUC / f)}
    cap = [json.loads(x) for x in (THU_MUC / "b7_dac_trung.vong3.jsonl").open(encoding="utf-8")]

    def cosine(a, b):
        va, vb = vec.get(f"kn:{a}"), vec.get(f"kn:{b}")
        return None if va is None or vb is None else float(va @ vb)

    lech = 0
    for c in cap:
        tx, yc = trich[c["cv_id"]], yc_tin[c["tin_id"]]
        cu = b7.dac_trung(tx, yc, seed, nn)
        kn = frozenset(tx["ky_nang"])
        hs = dtr.HoSo(kn, frozenset(t for t in kn if khoa_goc(tx["vi_tri_ky_nang"].get(t, t)) != khoa_goc(t)),
                      tx["so_nam_kinh_nghiem"], bac_diem.get(tx["bac_hoc"] or "", 0),
                      b7.diem_nn(tx["ngoai_ngu"], seed["QUY_DOI_NGOAI_NGU"]), bool(tx["ngoai_ngu"]))
        y = dtr.YeuCau(frozenset(yc["bb"]), frozenset(yc["ut"]), yc["nam"], bac_diem.get(yc["bac"] or "", 0))
        ngu = dtr.khop_ngu_nghia(set(y.bb | y.ut), set(kn), cosine, goi.nguong_ngu_nghia, goi.tran_ngu_nghia)
        moi = dtr.tinh(hs, y, ngu, nn.cos_cv_tin(c["cv_id"], c["tin_id"])).dac_trung
        if any(abs(float(cu[k]) - float(moi[k])) > SAI_SO.get(k, 1e-9) for k in goi.dac_trung):
            lech += 1
        # Và cũng trùng với tệp đặc trưng đã đưa vào huấn luyện.
        assert all(abs(float(c[k]) - float(moi[k])) <= SAI_SO.get(k, 1e-9) for k in goi.dac_trung), c["cap_id"]
    assert len(cap) == 8319 and lech == 0


def test_dong_khoa_trung_nhau():
    sys.path.insert(0, str(BO_THU))
    from b2_tu_dien import khoa as khoa_goc
    from sang_loc.ai.dac_trung import khoa
    for s in ("CI / CD", "Node.js", "ReactJS", "Kiểm thử tự động", "C#", "  Python  3 ", "Đồ họa"):
        assert khoa(s) == khoa_goc(s)
