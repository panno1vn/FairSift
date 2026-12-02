"""Gửi thư từ hàng đợi ``core.thu_cho_gui`` qua SMTP (kế hoạch cải tiến đợt 2, giai đoạn 2).

Chạy bằng role ``dis_gui_thu``: chỉ đọc / cập nhật hàng đợi, không đọc bảng người dùng (họ tên đã chụp vào
``du_lieu`` lúc xếp thư). Một thư:

1. Nhận việc: ``FOR UPDATE SKIP LOCKED`` → ``dang_gui``, tăng ``so_lan_thu`` (nhiều bản sao chạy song song không gửi trùng).
2. Thư cần đường dẫn có mã: sinh mã ``secrets.token_urlsafe(32)``, ghi SHA-256 qua ``core.ghi_ma_cho_thu`` (giao dịch
   riêng, commit trước khi gửi — người nhận bấm ngay vẫn chạy). Mã thô chỉ nằm trong thư.
3. Gửi SMTP ngoài giao dịch. Được → ``da_gui``. Lỗi → ``cho_gui`` với ``gui_sau`` lùi dần (1, 5, 15, 60 phút); lần thứ 5
   vẫn lỗi → ``loi`` kèm lý do. Gửi lỗi sau khi đã ghi mã thì mã đó vô dụng (không ai biết), lần thử sau sinh mã mới.

Chưa cấu hình ``SANG_LOC_SMTP_HOST`` thì không nhận việc nào: thư nằm lại hàng đợi, cấu hình xong là gửi.
"""
from __future__ import annotations

import hashlib
import secrets
import smtplib
import ssl
from collections.abc import Callable
from email.message import EmailMessage

import sqlalchemy as sa

from ..cau_hinh import CauHinh
from ..csdl import ROLE_GUI_THU, giao_dich
from ..nhat_ky import log
from . import mau

_log = log("gui_thu")
SO_LAN_TOI_DA = 5
CHO_LAI_PHUT = (1, 5, 15, 60)


def tra_lai_qua_han(phut: int = 10) -> int:
    """Thư kẹt ở dang_gui (tiến trình chết giữa chừng) thì trả lại hàng đợi."""
    with giao_dich(ROLE_GUI_THU) as kn:
        return kn.execute(sa.text("""
            UPDATE core.thu_cho_gui SET trang_thai = 'cho_gui', gui_sau = now()
             WHERE trang_thai = 'dang_gui' AND ngay_cap_nhat < now() - make_interval(mins => :p)"""),
            {"p": phut}).rowcount


def nhan_thu() -> dict | None:
    with giao_dich(ROLE_GUI_THU) as kn:
        r = kn.execute(sa.text("""
            UPDATE core.thu_cho_gui t SET trang_thai = 'dang_gui', so_lan_thu = t.so_lan_thu + 1
             WHERE t.thu_id = (SELECT x.thu_id FROM core.thu_cho_gui x
                                WHERE x.trang_thai = 'cho_gui' AND x.gui_sau <= now() AND x.so_lan_thu < :toi_da
                                ORDER BY x.gui_sau LIMIT 1 FOR UPDATE SKIP LOCKED)
            RETURNING t.thu_id, t.email_nhan, t.loai_thu, t.du_lieu, t.so_lan_thu"""),
            {"toi_da": SO_LAN_TOI_DA}).mappings().first()
        return dict(r) if r else None


def gui_smtp(ch: CauHinh, m: EmailMessage) -> None:
    if ch.smtp_bao_mat == "ssl":
        may = smtplib.SMTP_SSL(ch.smtp_host, ch.smtp_cong, timeout=30, context=ssl.create_default_context())
    else:
        may = smtplib.SMTP(ch.smtp_host, ch.smtp_cong, timeout=30)
    with may:
        if ch.smtp_bao_mat == "starttls":
            may.starttls(context=ssl.create_default_context())
        if ch.smtp_nguoi_dung:
            may.login(ch.smtp_nguoi_dung, ch.smtp_mat_khau.get_secret_value())
        may.send_message(m)


def gui_mot(ch: CauHinh, thu: dict, gui: Callable[[CauHinh, EmailMessage], None] = gui_smtp) -> bool:
    try:
        ma = None
        if thu["loai_thu"] in mau.DUONG_DAN_MA:
            ma = secrets.token_urlsafe(32)
            with giao_dich(ROLE_GUI_THU) as kn:
                kn.execute(sa.text("SELECT core.ghi_ma_cho_thu(:id, :bam)"),
                           {"id": thu["thu_id"], "bam": hashlib.sha256(ma.encode()).digest()})
        gui(ch, mau.thanh_email(mau.dung(thu["loai_thu"], thu["du_lieu"], ch, ma, thu["email_nhan"]),
                               thu["email_nhan"], ch))
    except Exception as e:   # noqa: BLE001 — lỗi gì cũng phải trả thư về hàng đợi, không kẹt dang_gui
        het_luot = thu["so_lan_thu"] >= SO_LAN_TOI_DA
        cho = CHO_LAI_PHUT[min(thu["so_lan_thu"], len(CHO_LAI_PHUT)) - 1]
        with giao_dich(ROLE_GUI_THU) as kn:
            kn.execute(sa.text("""
                UPDATE core.thu_cho_gui
                   SET trang_thai = CAST(:tt AS core.e_trang_thai_thu), loi_gan_nhat = :loi,
                       gui_sau = now() + make_interval(mins => :cho)
                 WHERE thu_id = :id"""),
                {"id": thu["thu_id"], "tt": "loi" if het_luot else "cho_gui", "cho": cho,
                 "loi": f"{type(e).__name__}: {e}"[:500]})
        # Không ghi địa chỉ email vào log — chỉ mã thư và loại thư.
        _log.warning("gửi thư %s (%s) lỗi lần %d: %s", thu["thu_id"], thu["loai_thu"], thu["so_lan_thu"],
                     type(e).__name__)
        return False
    with giao_dich(ROLE_GUI_THU) as kn:
        kn.execute(sa.text("UPDATE core.thu_cho_gui SET trang_thai = 'da_gui', ngay_gui = now(), loi_gan_nhat = NULL "
                           "WHERE thu_id = :id"), {"id": thu["thu_id"]})
    _log.info("đã gửi thư %s (%s)", thu["thu_id"], thu["loai_thu"])
    return True


def xep_thu_nhac() -> int:
    """Nhắc lịch phỏng vấn còn 1 – 24 giờ (0016): database chọn buổi, xếp thư cho ứng viên và người phỏng vấn — mỗi lần
    mời một thư nhắc. Gọi mỗi vòng, rẻ; lỗi thì vòng sau thử lại, không chặn việc gửi thư khác."""
    try:
        with giao_dich(ROLE_GUI_THU) as kn:
            return kn.execute(sa.text("SELECT core.xep_thu_nhac_phong_van()")).scalar_one()
    except Exception:   # noqa: BLE001
        _log.exception("lỗi khi xếp thư nhắc phỏng vấn")
        return 0


def mot_vong(ch: CauHinh, gui: Callable[[CauHinh, EmailMessage], None] = gui_smtp, dung=lambda: False) -> int:
    """Gửi hết thư đến hạn; trả số thư đã xử lý (kể cả lỗi)."""
    if not ch.smtp_host:
        return 0
    tra_lai_qua_han()
    xep_thu_nhac()
    n = 0
    while not dung():
        thu = nhan_thu()
        if thu is None:
            break
        gui_mot(ch, thu, gui)
        n += 1
    return n
