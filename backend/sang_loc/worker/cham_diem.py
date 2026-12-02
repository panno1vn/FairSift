"""Chấm điểm và xếp hạng các đơn của một vị trí (UC-23) — hai nguồn chạy song song (mục 6.5).

- ``cong_thuc``: công thức trọng số Bảng 9 với trọng số chuyên viên khai — cột chính.
- ``mo_hinh``: mô hình xếp hạng (gói ``mo_hinh/``) — cột gợi ý. Chỉ ghi khi gói nạp được, e5 chạy
  được, và gói trùng phiên bản ``cham_diem`` đang ``dang_su_dung`` (cổng thăng cấp).

Đặc trưng gốc lấy từ ``tuyen_dung.dac_trung_xep_hang()`` và ``ho_so.v_ho_so_khuyet_danh`` (chỉ đọc
hồ sơ đã che — CLAUDE.md, phép thử phân quyền 14); phần khớp từ đồng nghĩa / ngữ nghĩa tính thêm ở
``sang_loc.ai.dac_trung``. Hai nguồn số đó được đối chiếu với nhau mỗi lần chấm.

Một vị trí chỉ một worker chấm tại một thời điểm (advisory lock). Ba bước: đọc (giao dịch ngắn) →
mã hoá vector (ngoài giao dịch, có thể phải đọc lại tệp) → ghi (giao dịch ngắn, kiểm lại tiêu chí không
đổi giữa chừng). AI chỉ đi ba mũi tên ``moi_nop → dang_sang_loc → da_cham_diem / can_kiem_tra_tay``.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid

import numpy as np
import sqlalchemy as sa

from ..ai import dac_trung as dtr
from ..ai import doc_van_ban
from ..ai.che_danh_tinh import che
from ..csdl import ROLE_DICH_VU_AI, dong_co, giao_dich
from ..luu_tru import kho_tep
from ..nhat_ky import log
from .boc_tach import co_pgvector
from .tai_nguyen import TaiNguyen

_log = log("worker.cham_diem")
DANG_CHO = ("moi_nop", "dang_sang_loc")
#: Đặc trưng có ở cả hàm SQL lẫn bản Python — đối chiếu mỗi lần chấm.
DOI_CHIEU = ("kn_yc_bb", "kn_yc_ut", "kn_khop_bb", "kn_khop_ut", "kn_thieu_bb", "ti_le_cv_lien_quan",
             "nam_khong_ro", "nam_yc", "ti_le_nam", "thieu_nam", "bac_cv", "bac_yc", "dat_bac", "diem_nn",
             "co_chung_chi")


def vi_tri_can_cham(gioi_han: int = 20) -> list[uuid.UUID]:
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        return kn.execute(sa.text("""
            SELECT d.vi_tri_id FROM tuyen_dung.don_ung_tuyen d
              JOIN ho_so.ho_so_cv cv ON cv.cv_id = d.cv_id
             WHERE d.trang_thai IN ('moi_nop', 'dang_sang_loc')
               AND (cv.trang_thai_boc_tach IN ('thanh_cong', 'that_bai') OR cv.ngay_xoa IS NOT NULL)
             GROUP BY d.vi_tri_id ORDER BY min(d.ngay_nop) LIMIT :n"""), {"n": gioi_han}).scalars().all()


def _dau_van_tay_tieu_chi(kn, vi_tri_id) -> str:
    return kn.execute(sa.text("""
        SELECT md5(coalesce(string_agg(concat_ws('|', tieu_chi_id, loai_tieu_chi, ky_nang_id, ngon_ngu_id, bac_id,
                                                 muc_yeu_cau, bat_buoc, trong_so), ',' ORDER BY tieu_chi_id), ''))
          FROM tuyen_dung.tieu_chi_sang_loc WHERE vi_tri_id = :v"""), {"v": vi_tri_id}).scalar_one()


def _doc(vi_tri_id) -> dict:
    """Bước 1: mọi thứ cần để chấm, trong một giao dịch đọc ngắn."""
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        don = [dict(r) for r in kn.execute(sa.text("""
            SELECT d.don_id, d.cv_id, d.trang_thai, cv.trang_thai_boc_tach, cv.ngay_xoa,
                   cv.khoa_luu_tru, cv.dinh_dang
              FROM tuyen_dung.don_ung_tuyen d JOIN ho_so.ho_so_cv cv ON cv.cv_id = d.cv_id
             WHERE d.vi_tri_id = :v AND d.trang_thai IN ('moi_nop', 'dang_sang_loc')
               AND (cv.trang_thai_boc_tach IN ('thanh_cong', 'that_bai') OR cv.ngay_xoa IS NOT NULL)"""),
            {"v": vi_tri_id}).mappings()]
        if not don:
            return {"don": []}
        vt = kn.execute(sa.text("SELECT tieu_de, mo_ta_cong_viec, yeu_cau FROM tuyen_dung.vi_tri_tuyen_dung "
                                "WHERE vi_tri_id = :v"), {"v": vi_tri_id}).mappings().one()
        tc = [dict(r) for r in kn.execute(sa.text("""
            SELECT t.tieu_chi_id, t.loai_tieu_chi::text AS loai, t.ky_nang_id, t.muc_yeu_cau, t.bat_buoc,
                   t.trong_so, b.diem_quy_doi, b.ten_bac
              FROM tuyen_dung.tieu_chi_sang_loc t LEFT JOIN danh_muc.bac_hoc_van b ON b.bac_id = t.bac_id
             WHERE t.vi_tri_id = :v"""), {"v": vi_tri_id}).mappings()]
        cv_ids = [d["cv_id"] for d in don]
        hs = {r["cv_id"]: dict(r) for r in kn.execute(sa.text("""
            SELECT h.cv_id, h.trich_xuat_id, h.cac_ky_nang, h.cac_ky_nang_dong_nghia, h.so_nam_kinh_nghiem,
                   coalesce(b.diem_quy_doi, 0) AS bac_cv, coalesce(h.diem_ngoai_ngu, 0) AS diem_nn,
                   h.co_chung_chi, h.can_kiem_tra_tay
              FROM ho_so.v_ho_so_khuyet_danh h
              LEFT JOIN danh_muc.bac_hoc_van b ON b.thu_bac = h.bac_hoc_cao_nhat
             WHERE h.cv_id = ANY(:cvs)"""), {"cvs": cv_ids}).mappings()}
        sql_dt = {r["don_id"]: dict(r) for r in kn.execute(
            sa.text("SELECT * FROM tuyen_dung.dac_trung_xep_hang(:v)"), {"v": vi_tri_id}).mappings()}
        ky_nang_ids = {t["ky_nang_id"] for t in tc if t["ky_nang_id"]}
        for h in hs.values():
            ky_nang_ids |= set(h["cac_ky_nang"] or ())
        ten = dict(kn.execute(sa.text("SELECT ky_nang_id, ten_chuan FROM danh_muc.ky_nang WHERE ky_nang_id = ANY(:ids)"),
                              {"ids": list(ky_nang_ids)}).all())
        vec_cv = {}
        if co_pgvector(kn):
            for tx, v in kn.execute(sa.text("SELECT trich_xuat_id, vector_ngu_nghia::text FROM ho_so.vector_ho_so "
                                            "WHERE trich_xuat_id = ANY(:ids)"),
                                    {"ids": [h["trich_xuat_id"] for h in hs.values()]}).all():
                vec_cv[tx] = np.array(json.loads(v), dtype=np.float32)
        return {"don": don, "vi_tri": dict(vt), "tieu_chi": tc, "ho_so": hs, "sql": sql_dt, "ten": ten,
                "vec_cv_db": vec_cv, "van_tay": _dau_van_tay_tieu_chi(kn, vi_tri_id)}


def _yeu_cau(tc: list[dict]) -> dtr.YeuCau:
    ts = {"kn": 0.0, "nam": 0.0, "hoc": 0.0, "nn": 0.0}
    khoa_ts = {"ky_nang": "kn", "kinh_nghiem": "nam", "hoc_van": "hoc", "ngoai_ngu": "nn"}
    bb, ut, nam, bac, nam_bb, bac_bb, ten_bac, nn_bb, nn_min = set(), set(), 0.0, 0.0, False, False, None, False, 0.0
    for t in tc:
        ts[khoa_ts[t["loai"]]] += float(t["trong_so"])
        if t["loai"] == "ky_nang":
            (bb if t["bat_buoc"] else ut).add(t["ky_nang_id"])
        elif t["loai"] == "kinh_nghiem":
            nam = max(nam, float(t["muc_yeu_cau"] or 0))
            nam_bb |= t["bat_buoc"]
        elif t["loai"] == "hoc_van":
            if float(t["diem_quy_doi"] or 0) >= bac:
                bac, ten_bac = float(t["diem_quy_doi"] or 0), t["ten_bac"]
            bac_bb |= t["bat_buoc"]
        elif t["loai"] == "ngoai_ngu":
            nn_bb |= t["bat_buoc"]
    return dtr.YeuCau(frozenset(bb), frozenset(ut - bb), nam, bac, ts, nam_bb, bac_bb, ten_bac, nn_bb, nn_min)


def _mo_ta_tieu_chi(yc: dtr.YeuCau) -> tuple[str | None, str | None]:
    """Hai dòng "Kinh nghiệm yêu cầu" / "Bằng cấp yêu cầu" của mô tả vị trí đưa vào e5."""
    return (f"{dtr._so(yc.nam)} năm" if yc.nam else None), yc.ten_bac


def _vector_cv(tn: TaiNguyen, don: dict, h: dict, vec_db: dict) -> np.ndarray | None:
    tx = h["trich_xuat_id"]
    if tx in vec_db:
        return vec_db[tx]
    if tx in tn.vector_cv:
        return tn.vector_cv[tx]
    # Chưa có pgvector và worker khác bóc tách CV này: đọc lại tệp để mã hoá (ngoài giao dịch).
    try:
        vb = doc_van_ban.doc(kho_tep().doc(don["khoa_luu_tru"]), don["dinh_dang"], tn.ch.lenh_tesseract,
                             tn.ch.ngon_ngu_ocr)
    except (OSError, ValueError, doc_van_ban.LoiDocVanBan) as e:
        _log.warning("cv %s: không đọc lại được tệp để mã hoá (%s)", don["cv_id"], e)
        return None
    v = tn.ma_hoa_an_toan(["passage: " + che(vb.noi_dung)])
    if v is None:
        return None
    vec = next(iter(v.values()))
    tn.nho_vector_cv(tx, vec)
    return vec


def cham_vi_tri(tn: TaiNguyen, vi_tri_id: uuid.UUID) -> int:
    """Chấm các đơn đang chờ của một vị trí. Trả số đơn đã xử lý (0 nếu worker khác đang giữ vị trí)."""
    khoa = int.from_bytes(hashlib.sha256(f"cham:{vi_tri_id}".encode()).digest()[:8], "big", signed=True)
    with dong_co().connect().execution_options(isolation_level="AUTOCOMMIT") as kn_khoa:
        if not kn_khoa.execute(sa.text("SELECT pg_try_advisory_lock(:k)"), {"k": khoa}).scalar():
            return 0
        try:
            return _cham(tn, vi_tri_id)
        finally:
            kn_khoa.execute(sa.text("SELECT pg_advisory_unlock(:k)"), {"k": khoa})


def _cham(tn: TaiNguyen, vi_tri_id: uuid.UUID) -> int:
    bat_dau = time.perf_counter()
    d = _doc(vi_tri_id)
    if not d["don"]:
        return 0
    yc = _yeu_cau(d["tieu_chi"])
    ten = d["ten"]
    goi = tn.goi

    # ---- Bước 2: vector (ngoài giao dịch).
    ngu_nghia_ok = goi is not None
    vec_kn, vec_tin = {}, None
    if ngu_nghia_ok:
        ky_nang = sorted(ten, key=str)
        mh = tn.ma_hoa_an_toan([f"query: {ten[k]}" for k in ky_nang], co_dem=True)
        kn_mo_ta, bang_cap = _mo_ta_tieu_chi(yc)
        mo_ta = dtr.mo_ta_vi_tri(d["vi_tri"]["tieu_de"], d["vi_tri"]["mo_ta_cong_viec"], d["vi_tri"]["yeu_cau"],
                                 kn_mo_ta, bang_cap)
        vt = tn.ma_hoa_an_toan(["query: " + mo_ta])
        if mh is None or vt is None:
            ngu_nghia_ok = False
        else:
            vec_kn = {k: mh[f"query: {ten[k]}"] for k in ky_nang}
            vec_tin = next(iter(vt.values()))
    vec_cv = {}
    if ngu_nghia_ok:
        for don in d["don"]:
            h = d["ho_so"].get(don["cv_id"])
            if h:
                vec_cv[don["don_id"]] = _vector_cv(tn, don, h, d["vec_cv_db"])

    def cosine(a, b):
        va, vb = vec_kn.get(a), vec_kn.get(b)
        return None if va is None or vb is None else float(va @ vb)

    # ---- Bước 3: tính và ghi (giao dịch ngắn).
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        if _dau_van_tay_tieu_chi(kn, vi_tri_id) != d["van_tay"]:
            _log.info("vị trí %s: tiêu chí vừa đổi, để vòng sau chấm lại", vi_tri_id)
            return 0
        con_cho = {r[0]: r[1] for r in kn.execute(sa.text("""
            SELECT don_id, trang_thai::text FROM tuyen_dung.don_ung_tuyen
             WHERE don_id = ANY(:ids) AND trang_thai IN ('moi_nop', 'dang_sang_loc') FOR UPDATE"""),
            {"ids": [x["don_id"] for x in d["don"]]}).all()}
        pb_ct = tn.phien_ban(kn, "giai_thich")
        pb_mh = tn.phien_ban(kn, "cham_diem")
        dung_mo_hinh = ngu_nghia_ok and goi is not None and pb_mh is not None and pb_mh[1] == goi.ma_phien_ban
        if goi is not None and pb_mh is not None and pb_mh[1] != goi.ma_phien_ban:
            _log.warning("gói mô hình %s khác phiên bản đang dùng %s — chỉ chấm công thức", goi.ma_phien_ban, pb_mh[1])
        if pb_ct is None:
            raise RuntimeError("chưa có phiên bản 'giai_thich' đang dùng (dòng công thức trỏ về đó)")

        ket_qua, so = [], 0
        for don in d["don"]:
            if don["don_id"] not in con_cho:
                continue          # đã bị người khác đổi trạng thái (rút hồ sơ…) giữa chừng
            _doi(kn, don["don_id"], con_cho[don["don_id"]], "dang_sang_loc")
            h = d["ho_so"].get(don["cv_id"])
            if h is None:         # bóc tách thất bại hoặc CV đã xoá: chuyên viên xử lý tay
                _doi(kn, don["don_id"], "dang_sang_loc", "can_kiem_tra_tay")
                so += 1
                continue
            hs = dtr.HoSo(frozenset(h["cac_ky_nang"] or ()), frozenset(h["cac_ky_nang_dong_nghia"] or ()),
                          float(h["so_nam_kinh_nghiem"]) if h["so_nam_kinh_nghiem"] is not None else None,
                          float(h["bac_cv"]), float(h["diem_nn"]), bool(h["co_chung_chi"]))
            v_cv = vec_cv.get(don["don_id"])
            ngu = (dtr.khop_ngu_nghia(set(yc.bb | yc.ut), set(hs.ky_nang), cosine, goi.nguong_ngu_nghia,
                                      goi.tran_ngu_nghia) if ngu_nghia_ok else None)
            cos = float(v_cv @ vec_tin) if (ngu_nghia_ok and v_cv is not None) else None
            kq = dtr.tinh(hs, yc, ngu, cos)
            _doi_chieu_sql(d["sql"].get(don["don_id"]), kq.dac_trung, don["don_id"])
            ket_qua.append((don, h, hs, kq, cos is not None))
            so += 1

        # Mô hình: dự đoán cả lô (một vị trí) một lần.
        diem_mh, dong_gop = {}, {}
        lo = [x for x in ket_qua if dung_mo_hinh and x[4]]
        if lo:
            X = np.array([[float(x[3].dac_trung[k]) for k in goi.dac_trung] for x in lo], dtype=float)
            tho, sh = goi.du_doan(X), goi.dong_gop(X)
            for x, t, s in zip(lo, tho, sh):
                diem_mh[x[0]["don_id"]] = float(goi.thang_100(np.array([t]))[0])
                dong_gop[x[0]["don_id"]] = dict(zip(goi.dac_trung, map(float, s[:-1])))

        for don, h, hs, kq, _ in ket_qua:
            d_ct = dtr.cong_thuc(kq, hs, yc)
            ly_do = dtr.loc_cung(kq, hs, yc, ten)
            ms = round((time.perf_counter() - bat_dau) * 1000 / max(len(ket_qua), 1))
            cd = _ghi_ket_qua(kn, don["don_id"], h["trich_xuat_id"], "cong_thuc", pb_ct[0], d_ct, d_ct.diem_tong,
                              ly_do, {**{k: round(v, 4) for k, v in d_ct.trong_so.items()},
                                      "ty_le_ky_nang_bat_buoc": dtr.TY_LE_BAT_BUOC,
                                      "nguong_ngu_nghia": goi.nguong_ngu_nghia if (goi and ngu_nghia_ok) else None},
                              dtr.giai_thich_cong_thuc(d_ct, kq, hs, yc, ten, ly_do), ms)
            tieu_chi = {t["ky_nang_id"]: t["tieu_chi_id"] for t in d["tieu_chi"] if t["ky_nang_id"]}
            ct = dtr.chi_tiet_ky_nang(kq, hs, yc, d_ct, tieu_chi, ten)
            if ct:
                kn.execute(sa.text("""
                    INSERT INTO tuyen_dung.chi_tiet_diem_ky_nang
                           (cham_diem_id, tieu_chi_id, ky_nang_id, cach_khop, muc_khop, diem_dong_gop, ghi_chu)
                    VALUES (:cd, :tieu_chi_id, :ky_nang_id, :cach_khop, :muc_khop, :diem_dong_gop, :ghi_chu)"""),
                    [{"cd": cd, **x} for x in ct])
            if don["don_id"] in diem_mh:
                dm = round(diem_mh[don["don_id"]], 2)
                _ghi_ket_qua(kn, don["don_id"], h["trich_xuat_id"], "mo_hinh", pb_mh[0], d_ct, dm, ly_do,
                             {"trong_so_vi_tri": {k: round(v, 4) for k, v in d_ct.trong_so.items()},
                              "ma_phien_ban": goi.ma_phien_ban,
                              "dac_trung": {k: kq.dac_trung[k] for k in goi.dac_trung}},
                             dtr.giai_thich_mo_hinh(dm, goi.ma_phien_ban, dong_gop[don["don_id"]]), ms)
            _doi(kn, don["don_id"], "dang_sang_loc", "can_kiem_tra_tay" if h["can_kiem_tra_tay"] else "da_cham_diem")
        kn.execute(sa.text("SELECT tuyen_dung.xep_hang_vi_tri(:v)"), {"v": vi_tri_id})
    _log.info("chấm xong vị trí %s", vi_tri_id, extra={"them": {
        "so_don": so, "co_mo_hinh": bool(diem_mh), "ms": round((time.perf_counter() - bat_dau) * 1000)}})
    return so


def _doi(kn, don_id, tu: str, den: str) -> None:
    if tu == den:
        return
    kn.execute(sa.text("UPDATE tuyen_dung.don_ung_tuyen SET trang_thai = CAST(:den AS tuyen_dung.e_trang_thai_don) "
                       "WHERE don_id = :id AND trang_thai = CAST(:tu AS tuyen_dung.e_trang_thai_don)"),
               {"id": don_id, "tu": tu, "den": den})


def _ghi_ket_qua(kn, don_id, trich_xuat_id, nguon: str, phien_ban_id, d: dtr.DiemCongThuc, diem_tong: float,
                 ly_do: list[str], trong_so: dict, giai_thich: str, ms: int) -> uuid.UUID:
    return kn.execute(sa.text("""
        INSERT INTO tuyen_dung.ket_qua_cham_diem
               (don_id, trich_xuat_id, phien_ban_cham, nguon_cham, dat_tieu_chi_bat_buoc, ly_do_khong_dat,
                diem_ky_nang, diem_kinh_nghiem, diem_hoc_van, diem_ngoai_ngu, diem_tong, trong_so_da_dung,
                giai_thich, phien_ban_mo_hinh_id, thoi_gian_xu_ly_ms)
        SELECT :don, :tx, coalesce(max(k.phien_ban_cham), 0) + 1, CAST(:nguon AS text), :dat, CAST(:ly_do AS text[]),
               :kn, :nam, :hoc, :nn, :tong, CAST(:ts AS jsonb), :gt, :pb, :ms
          FROM tuyen_dung.ket_qua_cham_diem k WHERE k.don_id = :don AND k.nguon_cham = :nguon
        RETURNING cham_diem_id"""), {
        "don": don_id, "tx": trich_xuat_id, "nguon": nguon, "dat": not ly_do, "ly_do": ly_do,
        "kn": d.diem_ky_nang, "nam": d.diem_kinh_nghiem, "hoc": d.diem_hoc_van, "nn": d.diem_ngoai_ngu,
        "tong": diem_tong, "ts": json.dumps(trong_so, ensure_ascii=False, default=str), "gt": giai_thich,
        "pb": phien_ban_id, "ms": ms}).scalar_one()


def _doi_chieu_sql(sql: dict | None, py: dict, don_id) -> None:
    """Hàm SQL ``dac_trung_xep_hang`` và bản Python phải ra cùng số ở phần chung — lệch là có một bên
    đọc dữ liệu khác bên kia (ví dụ ai đó sửa view mà quên Python)."""
    if sql is None:
        _log.error("đơn %s: dac_trung_xep_hang không trả dòng nào", don_id)
        return
    lech = {k: (float(sql[k]), float(py[k])) for k in DOI_CHIEU if abs(float(sql[k]) - float(py[k])) > 1e-6}
    if lech:
        _log.error("đơn %s: đặc trưng SQL và Python lệch nhau", don_id, extra={"them": {"lech": lech}})
