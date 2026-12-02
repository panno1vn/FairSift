"""Bóc tách một tệp CV (UC-22): hàng đợi → đọc chữ → trích xuất → ghi ``thong_tin_trich_xuat``.

Chạy bằng ``dis_dich_vu_ai``. Ba giao dịch ngắn, không giữ giao dịch mở trong lúc OCR / mã hoá (database
đặt ``idle_in_transaction_session_timeout = 60s``):

1. Nhận việc: ``FOR UPDATE SKIP LOCKED`` → ``dang_xu_ly``, tăng ``so_lan_thu``. Nhiều worker chạy song
   song không nhận trùng tệp.
2. Đọc tệp, kiểm SHA-256 với ``ma_bam_tep``, đọc chữ, trích (ngoài giao dịch).
3. Ghi bản trích + kỹ năng + ngoại ngữ, đặt ``thanh_cong``. Lỗi thì ``cho_xu_ly_lai`` (thử tối đa 3 lần,
   ``v_hang_doi_boc_tach``) hoặc ``that_bai`` kèm ``loi_gan_nhat``.

Văn bản gốc của CV KHÔNG được ghi xuống database hay log; chỉ ghi kết quả đã trích.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid

import numpy as np
import sqlalchemy as sa

from ..ai import doc_van_ban
from ..ai.che_danh_tinh import che, la_cv
from ..ai.dac_trung import _so, khoa
from ..csdl import ROLE_DICH_VU_AI, giao_dich
from ..luu_tru import kho_tep
from ..nhat_ky import log
from .tai_nguyen import TaiNguyen

_log = log("worker.boc_tach")
NGON_NGU_CHUNG_CHI = {"TOEIC": "en", "IELTS": "en"}     # JLPT → ja (xem _ma_ngon_ngu)
_EMAIL_HOP_LE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")   # như domain core.d_email
_SDT_HOP_LE = re.compile(r"^[0-9+][0-9 .()-]{7,19}$")            # như domain core.d_dien_thoai
TEN_BAC = {"tien_si": "Tiến sĩ", "thac_si": "Thạc sĩ", "dai_hoc": "Đại học", "cao_dang": "Cao đẳng",
           "trung_cap": "Trung cấp"}


def _ma_ngon_ngu(chung_chi: str) -> str:
    return "ja" if chung_chi.startswith("JLPT") else NGON_NGU_CHUNG_CHI.get(chung_chi, "en")


def tra_lai_qua_han(phut: int) -> int:
    """Tệp nằm ở ``dang_xu_ly`` quá lâu (worker chết giữa chừng) thì trả lại hàng đợi."""
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        n = kn.execute(sa.text("""
            UPDATE ho_so.ho_so_cv
               SET trang_thai_boc_tach = CASE WHEN so_lan_thu >= 3 THEN 'that_bai' ELSE 'cho_xu_ly_lai' END
                                         ::ho_so.e_trang_thai_boc_tach,
                   loi_gan_nhat = 'Quá thời gian xử lý (worker dừng giữa chừng)'
             WHERE trang_thai_boc_tach = 'dang_xu_ly'
               AND ngay_cap_nhat < now() - make_interval(mins => :p)"""), {"p": phut}).rowcount
    if n:
        _log.warning("trả lại hàng đợi %d tệp quá hạn", n)
    return n


def nhan_viec() -> dict | None:
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        r = kn.execute(sa.text("""
            UPDATE ho_so.ho_so_cv cv
               SET trang_thai_boc_tach = 'dang_xu_ly', so_lan_thu = cv.so_lan_thu + 1
             WHERE cv.cv_id = (SELECT h.cv_id FROM ho_so.ho_so_cv h
                                WHERE h.trang_thai_boc_tach IN ('cho_xu_ly', 'cho_xu_ly_lai')
                                  AND h.so_lan_thu < 3 AND h.ngay_xoa IS NULL
                                ORDER BY h.ngay_tai_len
                                LIMIT 1 FOR UPDATE SKIP LOCKED)
            RETURNING cv.cv_id, cv.khoa_luu_tru, cv.dinh_dang, cv.ma_bam_tep, cv.so_lan_thu""")).mappings().first()
        return dict(r) if r else None


def _danh_dau_loi(cv_id: uuid.UUID, loi: str, vinh_vien: bool) -> None:
    with giao_dich(ROLE_DICH_VU_AI) as kn:
        kn.execute(sa.text("""
            UPDATE ho_so.ho_so_cv
               SET trang_thai_boc_tach = CASE WHEN :vv OR so_lan_thu >= 3 THEN 'that_bai' ELSE 'cho_xu_ly_lai' END
                                         ::ho_so.e_trang_thai_boc_tach,
                   loi_gan_nhat = :loi
             WHERE cv_id = :id"""), {"id": cv_id, "loi": loi[:500], "vv": vinh_vien})


def danh_gia_do_tin_cay(van_ban: str, nguon: str, kq) -> tuple[float, list[str]]:
    """Độ tin cậy của lần trích (0–1) và lý do trừ điểm. Dưới ngưỡng ``ai.nguong_do_tin_cay`` thì gắn cờ
    kiểm tra tay — KHÔNG loại hồ sơ."""
    tru, ly_do = 0.0, []
    if len(van_ban) < 200:
        tru += 0.5
        ly_do.append("đọc được quá ít chữ")
    if not la_cv(van_ban):
        tru += 0.3
        ly_do.append("không nhận ra các mục quen thuộc của CV")
    if not kq.ky_nang:
        tru += 0.25
        ly_do.append("không khớp được kỹ năng nào trong danh mục")
    if kq.so_nam_kinh_nghiem is None:
        tru += 0.15
        ly_do.append("không đọc được số năm kinh nghiệm")
    if kq.bac_hoc is None:
        tru += 0.05
    if nguon == "ocr":
        tru += 0.1
    return round(max(0.0, 1.0 - tru), 3), ly_do


def tom_tat(kq) -> str:
    """Tóm tắt dựng từ số đã trích — không có tên, tuổi, nơi ở (cột này đi qua view khuyết danh)."""
    phan = [f"{_so(kq.so_nam_kinh_nghiem)} năm kinh nghiệm" if kq.so_nam_kinh_nghiem is not None
            else "chưa rõ số năm kinh nghiệm",
            TEN_BAC.get(kq.bac_hoc or "", "chưa rõ bậc học")]
    if kq.ky_nang:
        phan.append(f"{len(kq.ky_nang)} kỹ năng: " + ", ".join(kq.ky_nang[:8]) + ("…" if len(kq.ky_nang) > 8 else ""))
    return " · ".join(phan)


def xu_ly(tn: TaiNguyen, viec: dict) -> bool:
    cv_id = viec["cv_id"]
    bat_dau = time.perf_counter()
    try:
        du_lieu = kho_tep().doc(viec["khoa_luu_tru"])
    except (OSError, ValueError) as e:
        _danh_dau_loi(cv_id, f"Không đọc được tệp đã lưu: {type(e).__name__}", vinh_vien=False)
        _log.error("cv %s: không đọc được tệp", cv_id)
        return False
    if hashlib.sha256(du_lieu).digest() != bytes(viec["ma_bam_tep"]):
        _danh_dau_loi(cv_id, "Tệp đã lưu không khớp mã băm lúc tải lên", vinh_vien=True)
        _log.error("cv %s: sai mã băm", cv_id)
        return False
    try:
        vb = doc_van_ban.doc(du_lieu, viec["dinh_dang"], tn.ch.lenh_tesseract, tn.ch.ngon_ngu_ocr)
    except doc_van_ban.LoiDocVanBan as e:
        _danh_dau_loi(cv_id, str(e), vinh_vien=not e.tam_thoi)
        _log.warning("cv %s: %s", cv_id, e)
        return False

    # Vector CV đã che danh tính — tính ngoài giao dịch, dùng lại ở bước chấm.
    vec = tn.ma_hoa_an_toan(["passage: " + che(vb.noi_dung)])
    try:
        with giao_dich(ROLE_DICH_VU_AI) as kn:
            td = tn.tu_dien(kn)
            kq = td.bo.trich(vb.noi_dung)
            pb = tn.phien_ban(kn, "trich_xuat")
            if pb is None:
                raise RuntimeError("chưa có phiên bản 'trich_xuat' đang dùng trong danh_muc.phien_ban_mo_hinh")
            nguong = float(kn.execute(sa.text(
                "SELECT (gia_tri #>> '{}')::numeric FROM danh_muc.tham_so_he_thong "
                "WHERE ma_tham_so = 'ai.nguong_do_tin_cay'")).scalar() or 0.75)
            tin_cay, ly_do = danh_gia_do_tin_cay(vb.noi_dung, vb.nguon, kq)
            can_tay = tin_cay < nguong
            du_lieu_tho = {
                "bo_trich": pb[1], "nguon_van_ban": vb.nguon, "so_trang": vb.so_trang, "so_ky_tu": len(vb.noi_dung),
                "la_cv": la_cv(vb.noi_dung), "so_nam_kinh_nghiem": kq.so_nam_kinh_nghiem,
                "cach_tinh_nam": kq.cach_tinh_nam, "bac_hoc": kq.bac_hoc,
                "ky_nang": [{"ten_chuan": t, "chuoi_gap": kq.vi_tri_ky_nang[t]} for t in kq.ky_nang],
                "ngoai_ngu": kq.ngoai_ngu,
            }
            tx = kn.execute(sa.text("""
                INSERT INTO ho_so.thong_tin_trich_xuat
                       (cv_id, phien_ban_mo_hinh_id, email_lien_he, dien_thoai, tom_tat, do_tin_cay,
                        can_kiem_tra_tay, ly_do_kiem_tra_tay, du_lieu_tho)
                VALUES (:cv, :pb, :email, :sdt, :tt, :tc, :ktt, :ld, CAST(:tho AS jsonb))
                RETURNING trich_xuat_id"""), {
                "cv": cv_id, "pb": pb[0],
                "email": kq.email if kq.email and _EMAIL_HOP_LE.match(kq.email) else None,
                "sdt": kq.dien_thoai if kq.dien_thoai and _SDT_HOP_LE.match(kq.dien_thoai) else None,
                "tt": tom_tat(kq), "tc": tin_cay, "ktt": can_tay,
                "ld": ("Độ tin cậy " + str(tin_cay) + ": " + "; ".join(ly_do)) if can_tay else None,
                "tho": json.dumps(du_lieu_tho, ensure_ascii=False)}).scalar_one()
            # Kỹ năng: khớp tên chuẩn = 1,0, qua từ đồng nghĩa = 0,9 (như lúc huấn luyện, Bảng 9).
            dong = [{"tx": tx, "kn": td.id_theo_ten[t], "tho": kq.vi_tri_ky_nang[t][:200],
                     "khop": 1.0 if khoa(kq.vi_tri_ky_nang[t]) == khoa(t) else 0.9}
                    for t in kq.ky_nang if t in td.id_theo_ten]
            if dong:
                kn.execute(sa.text("INSERT INTO ho_so.cv_ky_nang (trich_xuat_id, ky_nang_id, ten_tho, do_khop_danh_muc) "
                                   "VALUES (:tx, :kn, :tho, :khop)"), dong)
            _ghi_ngoai_ngu(kn, tx, kq.ngoai_ngu)
            kn.execute(sa.text("UPDATE ho_so.ho_so_cv SET trang_thai_boc_tach = 'thanh_cong', loi_gan_nhat = NULL "
                               "WHERE cv_id = :cv"), {"cv": cv_id})
            kn.execute(sa.text("INSERT INTO audit.nhat_ky_truy_cap_cv (cv_id, muc_dich) VALUES (:cv, 'boc_tach_ai')"),
                       {"cv": cv_id})
            if vec:
                v = next(iter(vec.values()))
                tn.nho_vector_cv(tx, v)
                _ghi_vector_pgvector(kn, tn, tx, v)
    except Exception as e:   # noqa: BLE001 — lỗi gì cũng phải trả tệp về hàng đợi, không kẹt dang_xu_ly
        _danh_dau_loi(cv_id, f"Lỗi khi ghi kết quả trích xuất: {type(e).__name__}", vinh_vien=False)
        _log.exception("cv %s: lỗi khi ghi kết quả", cv_id)
        return False
    _log.info("bóc tách xong cv %s", cv_id, extra={"them": {
        "nguon_van_ban": vb.nguon, "so_ky_nang": len(kq.ky_nang), "do_tin_cay": tin_cay, "kiem_tra_tay": can_tay,
        "ms": round((time.perf_counter() - bat_dau) * 1000)}})
    return True


def _ghi_ngoai_ngu(kn, tx: uuid.UUID, ngoai_ngu: list[dict]) -> None:
    """Mỗi ngôn ngữ một dòng (ràng buộc duy nhất theo ngôn ngữ): giữ chứng chỉ quy đổi cao nhất — đúng
    như điểm ngoại ngữ lúc huấn luyện lấy max."""
    if not ngoai_ngu:
        return
    qd = kn.execute(sa.text("""
        SELECT n.ma_ngon_ngu, n.ngon_ngu_id, q.ten_chung_chi, q.diem_tu, q.diem_den, q.diem_thang_100
          FROM danh_muc.quy_doi_ngoai_ngu q JOIN danh_muc.ngon_ngu n USING (ngon_ngu_id)""")).mappings().all()
    id_ngon_ngu = {r["ma_ngon_ngu"]: r["ngon_ngu_id"] for r in qd}
    id_ngon_ngu.update(kn.execute(sa.text("SELECT ma_ngon_ngu, ngon_ngu_id FROM danh_muc.ngon_ngu")).all())

    def diem(x: dict) -> float:
        tot = 0.0
        for r in qd:
            if r["ten_chung_chi"].lower() == x["chung_chi"].lower() and (
                    r["diem_tu"] is None or float(r["diem_tu"]) <= x.get("diem", -1) <= float(r["diem_den"])):
                tot = max(tot, float(r["diem_thang_100"]))
        return tot

    tot_nhat: dict[str, dict] = {}
    for x in ngoai_ngu:
        ma = _ma_ngon_ngu(x["chung_chi"])
        if ma in id_ngon_ngu and (ma not in tot_nhat or diem(x) > diem(tot_nhat[ma])):
            tot_nhat[ma] = x
    kn.execute(sa.text("INSERT INTO ho_so.ngoai_ngu_cv (trich_xuat_id, ngon_ngu_id, ten_chung_chi, diem_chung_chi) "
                       "VALUES (:tx, :nn, :ten, :diem)"),
               [{"tx": tx, "nn": id_ngon_ngu[ma], "ten": x["chung_chi"], "diem": x.get("diem")}
                for ma, x in tot_nhat.items()])


def co_pgvector(kn) -> bool:
    return bool(kn.execute(sa.text("SELECT to_regclass('ho_so.vector_ho_so') IS NOT NULL")).scalar())


def _ghi_vector_pgvector(kn, tn: TaiNguyen, tx: uuid.UUID, v: np.ndarray) -> None:
    if not co_pgvector(kn):
        return
    pb = tn.phien_ban(kn, "embedding")
    if pb:
        kn.execute(sa.text("INSERT INTO ho_so.vector_ho_so (trich_xuat_id, phien_ban_id, vector_ngu_nghia) "
                           "VALUES (:tx, :pb, CAST(:v AS ext.vector))"),
                   {"tx": tx, "pb": pb[0], "v": "[" + ",".join(f"{x:.7g}" for x in v) + "]"})
