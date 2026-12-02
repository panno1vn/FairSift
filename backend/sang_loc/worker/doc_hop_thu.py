"""Đọc hộp thư tuyển dụng (IMAP) → lô nhập CV (kế hoạch cải tiến đợt 2, hướng mở rộng 2; migration 0018).

Mỗi ``imap_chu_ky_giay`` giây (mặc định 2 phút) worker mở hộp thư, đọc tối đa ``SO_THU_MOT_LUOT`` thư trong
``imap_thu_muc``:

* tiêu đề có mã tin (``[BE-01]`` trong ngoặc vuông, hoặc mã dạng hệ thống sinh ``CNTT-2026-1438`` không cần ngoặc) và có tệp CV đính kèm (PDF, DOCX, JPG, PNG — nhận
  theo chữ ký tệp, không theo đuôi tên) → lưu tệp vào kho, gọi ``tuyen_dung.nhan_cv_tu_hop_thu``: một thư thành một lô nhập
  nguồn ``email`` đứng tên người tạo tin, người đó nhận thông báo. Từ đây đi đúng luồng lô nhập tay: worker đọc liên hệ →
  chuyên viên xem, sửa, xác nhận. Không bước nào tự tạo hồ sơ hay loại ai.
* thư đã thành lô (hoặc mọi tệp đã nhận trước đó) → chuyển sang ``imap_thu_muc_da_nhap``;
  thư không nhập được (không có mã tin, mã không khớp tin nào, tin đã đóng, không có tệp CV) → ``imap_thu_muc_khong_nhap``
  để người kiểm tay. Không xoá thư nào; không tự trả lời thư nào.

Thứ tự: ghi database rồi mới chuyển thư. Chuyển lỗi thì lượt sau đọc lại thư đó — hàm database bỏ tệp đã nhận nên không
sinh lô thứ hai. Thư lỗi bất ngờ ``SO_LAN_LOI_TOI_DA`` lượt liền thì chuyển sang thư mục không nhập.

Không ghi người gửi hay tiêu đề thư vào database hay nhật ký (có thể chứa họ tên ứng viên); nhật ký chỉ ghi UID thư.
"""
from __future__ import annotations

import datetime as dt
import email
import hashlib
import imaplib
import json
import re
import time
from dataclasses import dataclass, field
from email import policy
from email.utils import parsedate_to_datetime

import sqlalchemy as sa

from ..cau_hinh import CauHinh, cau_hinh
from ..csdl import ROLE_DICH_VU_AI, giao_dich
from ..luu_tru import dinh_dang_tep, khoa_moi, kho_tep
from ..nhat_ky import log

_log = log("worker.doc_hop_thu")

#: Mã tin trong ngoặc vuông — mọi mã tin hợp lệ (kể cả mã chuyên viên tự đặt, cùng mẫu với ``TaoViTri.ma_vi_tri``).
MA_TIN_NGOAC = re.compile(r"\[\s*([A-Za-z0-9_\-]{3,40})\s*\]")
#: Không có ngoặc thì chỉ nhận mã đúng dạng hệ thống sinh: <mã phòng ban>-<năm>-<4 ký tự hex>.
MA_TIN = re.compile(r"(?<![0-9A-Za-z])([A-Za-z]{2,10}-\d{4}-[0-9A-Fa-f]{4})(?![0-9A-Za-z])")
#: Ảnh nhỏ hơn mức này là logo / biểu tượng trong chữ ký thư, không phải CV chụp.
ANH_TOI_THIEU_BYTE = 30 * 1024
SO_THU_MOT_LUOT = 20
SO_TEP_TOI_DA = 50          # khớp tuyen_dung.lo_nhap_cv (SO_TEP_TOI_DA_MOT_LO)
SO_LAN_LOI_TOI_DA = 3


@dataclass
class TepDinhKem:
    ten: str
    du_lieu: bytes
    dinh_dang: str


@dataclass
class ThuDaTach:
    #: Các mã có thể là mã tin, theo thứ tự thử: trong ngoặc vuông trước, rồi mã dạng hệ thống sinh.
    cac_ma: list[str]
    ngay: dt.datetime
    tep: list[TepDinhKem] = field(default_factory=list)
    #: Tệp đính kèm không nhận (định dạng lạ, quá lớn…) — chỉ để ghi nhật ký số lượng.
    so_tep_bo: int = 0

    @property
    def ma_vi_tri(self) -> str | None:
        return self.cac_ma[0] if self.cac_ma else None


def tach_thu(tho: bytes, kich_thuoc_toi_da: int = 5 * 1024 * 1024) -> ThuDaTach:
    """Nội dung thư (RFC 822) → mã tin trong tiêu đề, ngày gửi, các tệp CV đính kèm (bỏ trùng nội dung)."""
    thu = email.message_from_bytes(tho, policy=policy.default)
    tieu_de = str(thu.get("subject", ""))
    cac_ma = list(dict.fromkeys(x.upper() for x in MA_TIN_NGOAC.findall(tieu_de) + MA_TIN.findall(tieu_de)))
    try:
        ngay = parsedate_to_datetime(str(thu["date"]))
        if ngay.tzinfo is None:
            ngay = ngay.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        ngay = dt.datetime.now(dt.timezone.utc)
    kq = ThuDaTach(cac_ma=cac_ma[:5], ngay=ngay)
    da_co: set[bytes] = set()
    for phan in thu.walk():
        if phan.is_multipart():
            continue
        cach_dinh_kem = phan.get_content_disposition()      # 'attachment' | 'inline' | None
        ten = phan.get_filename()
        if cach_dinh_kem != "attachment" and not ten:
            continue                                        # thân thư
        du_lieu = phan.get_payload(decode=True) or b""
        dd = dinh_dang_tep(du_lieu)
        if dd is None or not du_lieu:
            kq.so_tep_bo += 1
            continue
        if dd in ("png", "jpg") and (cach_dinh_kem != "attachment" or len(du_lieu) < ANH_TOI_THIEU_BYTE):
            continue                                        # ảnh trong chữ ký thư
        if len(du_lieu) > kich_thuoc_toi_da or len(kq.tep) >= SO_TEP_TOI_DA:
            kq.so_tep_bo += 1
            continue
        bam = hashlib.sha256(du_lieu).digest()
        if bam in da_co:
            continue
        da_co.add(bam)
        ten = (ten or f"cv.{dd}").replace("\x00", "")[-200:]
        kq.tep.append(TepDinhKem(ten=ten, du_lieu=du_lieu, dinh_dang=dd))
    return kq


_LY_DO = {"khong_tim_thay_tin": "mã tin không khớp tin nào",
          "tin_khong_nhan_ho_so": "tin không còn nhận hồ sơ",
          "khong_co_tep": "không có tệp CV đính kèm"}


def nhap_thu(tho: bytes, ch: CauHinh) -> tuple[bool, str]:
    """Một thư → (đã nhập?, mô tả cho nhật ký). Đã nhập = chuyển sang thư mục đã nhập."""
    thu = tach_thu(tho, ch.kich_thuoc_tep_toi_da)
    if thu.ma_vi_tri is None:
        return False, "không có mã tin trong tiêu đề"
    if not thu.tep:
        return False, f"{thu.ma_vi_tri}: không có tệp CV đính kèm (PDF, DOCX, JPG, PNG)"
    kho = kho_tep()
    da_luu: list[str] = []
    try:
        mo_ta = []
        for t in thu.tep:
            khoa = khoa_moi(t.dinh_dang)
            kho.luu(khoa, t.du_lieu)
            da_luu.append(khoa)
            mo_ta.append({"ten_tep": t.ten, "khoa_luu_tru": khoa, "dinh_dang": t.dinh_dang,
                          "kich_thuoc_byte": len(t.du_lieu), "ma_bam_tep": hashlib.sha256(t.du_lieu).hexdigest()})
        for ma in thu.cac_ma:       # "[GẤP] [CNTT-2026-1438]": mã đầu không khớp tin nào thì thử mã sau
            with giao_dich(ROLE_DICH_VU_AI) as kn:
                kq = kn.execute(sa.text("SELECT tuyen_dung.nhan_cv_tu_hop_thu(:ma, :ngay, CAST(:tep AS jsonb))"),
                                {"ma": ma, "ngay": thu.ngay, "tep": json.dumps(mo_ta)}).scalar_one()
            kq = kq if isinstance(kq, dict) else json.loads(kq)
            if kq.get("loi") != "khong_tim_thay_tin":
                break
    except BaseException:
        for khoa in da_luu:
            kho.xoa(khoa)
        raise
    if kq.get("loi") and kq["loi"] != "trung_tep":
        for khoa in da_luu:
            kho.xoa(khoa)
        return False, f"{ma}: {_LY_DO.get(kq['loi'], kq['loi'])}"
    for khoa in kq.get("tep_trung", []):
        kho.xoa(khoa)
    if kq.get("loi") == "trung_tep":
        return True, f"{ma}: mọi tệp đã nhận trước đó"
    return True, f"{ma}: lô {kq['lo_id']}, {kq['so_tep']} tệp" + (
        f", bỏ {len(kq['tep_trung'])} tệp đã nhận" if kq.get("tep_trung") else "")


def _ten_thu_muc(ten: str) -> str:
    return '"' + ten.replace("\\", "\\\\").replace('"', '\\"') + '"'


class HopThuImap:
    """Bọc ``imaplib`` đủ ba việc: liệt kê UID, đọc một thư (không đánh dấu đã đọc), chuyển thư sang thư mục khác."""

    def __init__(self, ch: CauHinh):
        self.ch = ch
        self.m: imaplib.IMAP4_SSL | None = None
        self._da_tao: set[str] = set()

    def __enter__(self) -> HopThuImap:
        self.m = imaplib.IMAP4_SSL(self.ch.imap_host, self.ch.imap_cong, timeout=60)
        self.m.login(self.ch.imap_user, self.ch.imap_mat_khau.get_secret_value())
        typ, _ = self.m.select(_ten_thu_muc(self.ch.imap_thu_muc))
        if typ != "OK":
            raise RuntimeError(f"không mở được thư mục {self.ch.imap_thu_muc}")
        return self

    def __exit__(self, *_):
        try:
            self.m.logout()
        except Exception:   # noqa: BLE001 — đóng kết nối lỗi thì thôi
            pass

    def uid_thu(self, toi_da: int) -> list[bytes]:
        typ, du_lieu = self.m.uid("SEARCH", None, "ALL")
        return du_lieu[0].split()[:toi_da] if typ == "OK" and du_lieu and du_lieu[0] else []

    def doc(self, uid: bytes) -> bytes:
        typ, du_lieu = self.m.uid("FETCH", uid, "(BODY.PEEK[])")
        for phan in du_lieu or []:
            if isinstance(phan, tuple):
                return phan[1]
        raise RuntimeError(f"không đọc được thư UID {uid!r}")

    def chuyen(self, uid: bytes, thu_muc: str) -> None:
        ten = _ten_thu_muc(thu_muc)
        if thu_muc not in self._da_tao:
            self.m.create(ten)      # đã có thì máy chủ trả NO — bỏ qua
            self._da_tao.add(thu_muc)
        if "MOVE" in self.m.capabilities:
            typ, _ = self.m.uid("MOVE", uid, ten)
        else:
            typ, _ = self.m.uid("COPY", uid, ten)
            if typ == "OK":
                self.m.uid("STORE", uid, "+FLAGS", r"(\Deleted)")
                self.m.expunge()
        if typ != "OK":
            raise RuntimeError(f"không chuyển được thư UID {uid!r} sang {thu_muc}")


_so_lan_loi: dict[bytes, int] = {}


def chay(ch: CauHinh | None = None, hop_thu=None) -> dict:
    """Một lượt đọc hộp thư. ``hop_thu`` để phép thử thay IMAP thật."""
    ch = ch or cau_hinh()
    dem = {"da_nhap": 0, "khong_nhap": 0, "loi": 0}
    with (hop_thu or HopThuImap(ch)) as ht:
        for uid in ht.uid_thu(SO_THU_MOT_LUOT):
            try:
                da_nhap, mo_ta = nhap_thu(ht.doc(uid), ch)
            except Exception:   # noqa: BLE001 — một thư lỗi không chặn các thư sau
                _so_lan_loi[uid] = _so_lan_loi.get(uid, 0) + 1
                _log.exception("thư UID %s lỗi (lần %d)", uid.decode(), _so_lan_loi[uid])
                dem["loi"] += 1
                if _so_lan_loi[uid] < SO_LAN_LOI_TOI_DA:
                    continue
                da_nhap, mo_ta = False, f"lỗi {SO_LAN_LOI_TOI_DA} lần liền"
            ht.chuyen(uid, ch.imap_thu_muc_da_nhap if da_nhap else ch.imap_thu_muc_khong_nhap)
            _so_lan_loi.pop(uid, None)
            dem["da_nhap" if da_nhap else "khong_nhap"] += 1
            _log.info("thư UID %s → %s: %s", uid.decode(), "đã nhập" if da_nhap else "không nhập", mo_ta)
    return dem


_lan_cuoi: float | None = None


def chay_neu_den_han() -> None:
    """Gọi mỗi vòng worker; chỉ chạy khi đã cấu hình hộp thư và đủ ``imap_chu_ky_giay`` từ lượt trước. Lỗi kết nối /
    đăng nhập chỉ ghi nhật ký — worker vẫn bóc tách, chấm điểm bình thường."""
    global _lan_cuoi
    ch = cau_hinh()
    if not ch.imap_host:
        return
    bay_gio = time.monotonic()
    if _lan_cuoi is not None and bay_gio - _lan_cuoi < ch.imap_chu_ky_giay:
        return
    _lan_cuoi = bay_gio
    try:
        dem = chay(ch)
    except (imaplib.IMAP4.error, OSError) as e:
        _log.warning("không đọc được hộp thư %s: %s", ch.imap_host, e)
        return
    except Exception:   # noqa: BLE001
        _log.exception("lượt đọc hộp thư lỗi")
        return
    if any(dem.values()):
        _log.info("hộp thư: %s", dem)
