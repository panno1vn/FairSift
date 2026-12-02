"""Mẫu thư (kế hoạch cải tiến đợt 2, giai đoạn 2). Mỗi loại thư → tiêu đề, văn bản thuần, HTML.

Tham số lấy từ ``du_lieu`` của dòng hàng đợi (họ tên, tên tin… chụp lúc xếp thư) và cấu hình (tên công ty, gốc đường
dẫn, email liên hệ). Thư nào cần đường dẫn có mã thì nhận ``ma`` sinh lúc gửi — mã không bao giờ nằm trong database.

Giọng thư: nói rõ ai gửi, vì sao người nhận có thư này, bấm gì; không thư nào nói "bạn bị loại" — kết quả chỉ gửi khi
người của bộ phận tuyển dụng bấm, và hệ thống không tự loại hồ sơ.
"""
from __future__ import annotations

import datetime as dt
import html
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from ..cau_hinh import CauHinh

#: Loại thư cần đường dẫn có mã → trang trên giao diện nhận mã.
DUONG_DAN_MA = {"xac_minh_email": "/xac-minh-email", "dat_lai_mat_khau": "/dat-mat-khau",
                "kich_hoat_nhap_ho": "/dat-mat-khau", "ung_tuyen_nhanh": "/dat-mat-khau",
                "moi_nhan_vien": "/dat-mat-khau"}
#: Đúng nhãn ENUM tuyen_dung.e_nguon_ung_tuyen (như frontend TEN_NGUON).
TEN_KENH = {"trang_cong_ty": "trang tuyển dụng của công ty", "topcv": "TopCV", "vietnamworks": "VietnamWorks",
            "linkedin": "LinkedIn", "facebook": "Facebook", "email": "email", "gioi_thieu": "người giới thiệu",
            "khac": "một kênh khác"}
HINH_THUC = {"truc_tiep": "Trực tiếp", "truc_tuyen": "Trực tuyến", "dien_thoai": "Qua điện thoại"}
VAI_TRO_PV = {"chu_tri": "chủ trì", "nguoi_phong_van": "tham gia phỏng vấn", "quan_sat": "dự quan sát"}


@dataclass(frozen=True)
class Thu:
    tieu_de: str
    doan: tuple[str, ...]          # các đoạn văn
    nut: tuple[str, str] | None    # (chữ trên nút, đường dẫn)
    ghi_chu: tuple[str, ...] = ()  # đoạn nhỏ cuối thư
    lich: str | None = None        # nội dung tệp .ics (thư mời / huỷ phỏng vấn)
    phuong_thuc_lich: str = "REQUEST"

    def van_ban(self) -> str:
        phan = list(self.doan)
        if self.nut:
            phan.append(f"{self.nut[0]}: {self.nut[1]}")
        phan.extend(self.ghi_chu)
        return "\n\n".join(phan) + "\n"

    def html(self) -> str:
        e = html.escape
        than = "".join(f"<p>{e(d)}</p>" for d in self.doan)
        if self.nut:
            than += (f'<p><a href="{e(self.nut[1], quote=True)}" style="display:inline-block;padding:10px 18px;'
                     f'background:#1565c0;color:#fff;border-radius:4px;text-decoration:none">{e(self.nut[0])}</a></p>'
                     f'<p style="color:#555;font-size:13px">Nút không bấm được thì chép đường dẫn này vào trình duyệt:'
                     f'<br>{e(self.nut[1])}</p>')
        than += "".join(f'<p style="color:#555;font-size:13px">{e(d)}</p>' for d in self.ghi_chu)
        return ('<!doctype html><html lang="vi"><body style="font-family:Arial,sans-serif;line-height:1.5;'
                f'color:#222;max-width:600px">{than}</body></html>')


def _ics_chu(x: str) -> str:
    """Escape TEXT theo RFC 5545 (mục 3.3.11)."""
    return x.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")


def _ics_tham_so(x: str) -> str:
    """Giá trị tham số (CN=…) có dấu phẩy / chấm phẩy / hai chấm phải nằm trong ngoặc kép, không escape (mục 3.2)."""
    return '"' + x.replace('"', "'") + '"'


def _ics_gap(dong: str) -> str:
    """Gấp dòng dài hơn 75 octet (RFC 5545, mục 3.1) — cắt theo ký tự, không cắt giữa một chữ UTF-8 nhiều byte."""
    ra, hien, dai = [], "", 0
    for c in dong:
        n = len(c.encode())
        if dai + n > (75 if not ra else 74):
            ra.append(hien)
            hien, dai = "", 0
        hien += c
        dai += n
    ra.append(hien)
    return "\r\n ".join(ra)


def lich_ics(du_lieu: dict, ch: CauHinh, den: str | None, huy: bool = False) -> str:
    """Tệp .ics cho buổi phỏng vấn: UID theo lich_id, SEQUENCE = số lần mời (gửi lại sau khi đổi giờ thì lịch
    Outlook / Google thay sự kiện cũ; thư huỷ tăng thêm một). Giờ ghi UTC. RSVP=FALSE: xác nhận trên trang tuyển
    dụng, không trả lời thư (địa chỉ gửi có thể không nhận thư)."""
    bd = dt.datetime.fromisoformat(du_lieu["bat_dau"].replace("Z", "+00:00")).astimezone(dt.UTC)
    mien = ch.email_gui_tu.rsplit("@", 1)[-1]
    tin = du_lieu.get("tieu_de") or "phỏng vấn"
    tieu_de = (f"Phỏng vấn {du_lieu.get('ung_vien')} — {tin}" if du_lieu.get("noi_bo")
               else f"Phỏng vấn vòng {du_lieu.get('vong', 1)} — {tin} ({ch.ten_cong_ty})")
    mo_ta = f"{HINH_THUC.get(du_lieu.get('hinh_thuc'), '')}. " + (du_lieu.get("loi_nhan") or "")
    dong = ["BEGIN:VCALENDAR", f"PRODID:-//{_ics_chu(ch.ten_cong_ty)}//He thong tuyen dung//VI", "VERSION:2.0",
            "CALSCALE:GREGORIAN", f"METHOD:{'CANCEL' if huy else 'REQUEST'}", "BEGIN:VEVENT",
            f"UID:{du_lieu['lich_id']}@{mien}",
            f"SEQUENCE:{int(du_lieu.get('lan_moi') or 0) + (1 if huy else 0)}",
            f"DTSTAMP:{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}",
            f"DTSTART:{bd:%Y%m%dT%H%M%SZ}", f"DURATION:PT{int(du_lieu.get('thoi_luong_phut') or 60)}M",
            f"SUMMARY:{_ics_chu(tieu_de)}", f"DESCRIPTION:{_ics_chu(mo_ta.strip())}",
            f"ORGANIZER;CN={_ics_tham_so(ch.ten_cong_ty)}:mailto:{ch.email_gui_tu}",
            f"STATUS:{'CANCELLED' if huy else 'CONFIRMED'}"]
    if du_lieu.get("dia_diem"):
        dong.append(f"LOCATION:{_ics_chu(du_lieu['dia_diem'])}")
    if den:
        dong.append(f"ATTENDEE;CN={_ics_tham_so(du_lieu.get('ho_ten') or den)};ROLE=REQ-PARTICIPANT;"
                    f"PARTSTAT=NEEDS-ACTION;RSVP=FALSE:mailto:{den}")
    dong += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(_ics_gap(d) for d in dong) + "\r\n"


def _cach_den(du_lieu: dict) -> str:
    ht, dd = du_lieu.get("hinh_thuc"), du_lieu.get("dia_diem")
    if ht == "truc_tiep":
        return f"Hình thức: trực tiếp tại {dd}."
    if ht == "truc_tuyen":
        return f"Hình thức: trực tuyến — link họp: {dd}"
    return "Hình thức: qua điện thoại" + (f" ({dd})." if dd else " — người phỏng vấn gọi tới số điện thoại trong hồ sơ.")


def dung(loai: str, du_lieu: dict, ch: CauHinh, ma: str | None = None, den: str | None = None) -> Thu:
    goc = ch.dia_chi_giao_dien.rstrip("/")
    cty = ch.ten_cong_ty
    lien_he = ch.email_lien_he or ch.email_gui_tu
    chao = f"Chào {du_lieu.get('ho_ten') or 'bạn'},"
    tin = du_lieu.get("tieu_de") or "vị trí bạn ứng tuyển"
    ma_tin = du_lieu.get("ma_vi_tri")
    link = f"{goc}{DUONG_DAN_MA[loai]}?ma={ma}" if loai in DUONG_DAN_MA else None
    if loai in DUONG_DAN_MA and not ma:
        raise ValueError(f"thư {loai} cần mã")
    cuoi = (f"Thư tự động từ hệ thống tuyển dụng của {cty}. Cần hỗ trợ: {lien_he}.",)

    if loai == "xac_minh_email":
        return Thu(f"Xác minh email của bạn — {cty}",
                   (chao, f"Bạn vừa tạo tài khoản ứng viên trên trang tuyển dụng của {cty}. Bấm nút dưới đây để xác "
                          "minh địa chỉ email này. Đường dẫn có hiệu lực 7 ngày."),
                   ("Xác minh email", link),
                   ("Nếu không phải bạn đăng ký, hãy bỏ qua thư này.", *cuoi))
    if loai == "dat_lai_mat_khau":
        return Thu(f"Đặt mật khẩu cho tài khoản — {cty}",
                   (chao, "Có yêu cầu đặt mật khẩu cho tài khoản dùng email này. Đường dẫn có hiệu lực 1 giờ và chỉ dùng "
                          "được một lần; đặt xong, mọi phiên đăng nhập cũ của tài khoản bị đăng xuất."),
                   ("Đặt mật khẩu", link),
                   ("Nếu không phải bạn yêu cầu, hãy bỏ qua thư này — mật khẩu hiện tại không đổi.", *cuoi))
    if loai == "moi_nhan_vien":
        nguoi_moi = du_lieu.get("nguoi_moi") or "Quản trị viên"
        vai_tro = du_lieu.get("vai_tro") or "nhân viên"
        return Thu(f"Mời tham gia hệ thống tuyển dụng — {cty}",
                   (chao, f"{nguoi_moi} đã tạo cho bạn tài khoản trên hệ thống tuyển dụng của {cty} với vai trò: "
                          f"{vai_tro}.",
                    "Bấm nút dưới đây để đặt mật khẩu và bắt đầu dùng. Đường dẫn có hiệu lực 7 ngày và chỉ dùng được một "
                    "lần; hết hạn thì nhờ quản trị viên gửi lại thư mời."),
                   ("Đặt mật khẩu", link),
                   ("Nếu bạn không phải nhân viên của công ty, hãy bỏ qua thư này.", *cuoi))
    if loai == "kich_hoat_nhap_ho":
        kenh = TEN_KENH.get(du_lieu.get("kenh") or "", "một kênh tuyển dụng")
        return Thu(f"{cty} đã nhận CV của bạn — {tin}",
                   (chao,
                    f"Bộ phận tuyển dụng của {cty} đã nhận CV bạn gửi qua {kenh} cho vị trí {tin}"
                    + (f" (mã tin {ma_tin})" if ma_tin else "") + " và đưa vào hệ thống tuyển dụng của công ty.",
                    "Hồ sơ được người của bộ phận tuyển dụng xem xét như mọi hồ sơ khác. Hệ thống có chấm điểm mức độ phù "
                    "hợp để gợi ý thứ tự xem, nhưng không tự loại hồ sơ nào; khi chấm không dùng họ tên, tuổi, giới tính "
                    "hay ảnh của bạn.",
                    "Dữ liệu được dùng: nội dung CV (học vấn, kinh nghiệm, kỹ năng, chứng chỉ, thông tin liên hệ), chỉ "
                    "cho việc xét tuyển vào công ty.",
                    "Bạn có thể kích hoạt tài khoản để theo dõi trạng thái hồ sơ. Đường dẫn có hiệu lực 30 ngày."),
                   ("Kích hoạt tài khoản", link),
                   (f"Muốn xem, sửa hoặc xoá dữ liệu của bạn, hoặc không muốn công ty lưu hồ sơ: trả lời thư này hoặc "
                    f"viết tới {lien_he}.", *cuoi))
    if loai == "ung_tuyen_nhanh":
        return Thu(f"Xác nhận nộp hồ sơ — {tin}",
                   (chao, f"Bạn vừa gửi hồ sơ vào vị trí {tin} trên trang tuyển dụng của {cty}. Bấm nút dưới đây để xác "
                          "nhận email và đặt mật khẩu theo dõi hồ sơ. Hồ sơ chỉ được chuyển tới bộ phận tuyển dụng sau khi "
                          "bạn xác nhận. Đường dẫn có hiệu lực 7 ngày."),
                   ("Xác nhận và nộp hồ sơ", link),
                   ("Nếu không phải bạn, hãy bỏ qua thư này — hồ sơ sẽ không được nộp.", *cuoi))
    if loai == "email_da_co_tai_khoan":
        return Thu(f"Bạn đã có tài khoản tại {cty}",
                   (chao, f"Có người vừa dùng email này để ứng tuyển nhanh vào vị trí {tin}. Email này đã có tài khoản "
                          "nên hồ sơ chưa được nộp. Nếu là bạn, hãy đăng nhập rồi nộp hồ sơ ở trang của tin; quên mật khẩu "
                          f"thì đặt lại tại {goc}/quen-mat-khau."),
                   ("Mở tin tuyển dụng", f"{goc}/viec-lam/{ma_tin}" if ma_tin else f"{goc}/viec-lam"),
                   ("Nếu không phải bạn, hãy bỏ qua thư này.", *cuoi))
    if loai == "da_nhan_ho_so":
        return Thu(f"Đã nhận hồ sơ — {tin}",
                   (chao, f"{cty} đã nhận hồ sơ của bạn cho vị trí {tin}. Hồ sơ được người của bộ phận tuyển dụng xem "
                          "xét; hệ thống không tự loại hồ sơ nào. Bạn theo dõi trạng thái ở trang Hồ sơ của tôi."),
                   ("Xem hồ sơ của tôi", f"{goc}/ho-so-cua-toi"), cuoi)
    if loai == "ket_qua_chua_phu_hop":
        return Thu(f"Kết quả hồ sơ — {tin}",
                   (chao, f"Cảm ơn bạn đã quan tâm tới vị trí {tin} tại {cty}. Sau khi xem xét, bộ phận tuyển dụng thấy "
                          "hồ sơ chưa phù hợp với vị trí ở thời điểm này.",
                    "Bạn vẫn có thể ứng tuyển các vị trí khác, hoặc vị trí này ở lần tuyển sau."),
                   ("Xem các vị trí đang tuyển", f"{goc}/viec-lam"), cuoi)
    if loai == "ket_qua_trung_tuyen":
        return Thu(f"Chúc mừng — kết quả tuyển dụng {tin}",
                   (chao, f"Bộ phận tuyển dụng của {cty} vui mừng báo bạn đã trúng tuyển vị trí {tin}. Người phụ trách sẽ "
                          "liên hệ với bạn về các bước tiếp theo."),
                   ("Xem hồ sơ của tôi", f"{goc}/ho-so-cua-toi"), cuoi)
    gio = f"Thời gian: {du_lieu.get('bat_dau_hien_thi')} (khoảng {du_lieu.get('thoi_luong_phut', 60)} phút)."
    vong = du_lieu.get("vong", 1)
    if loai == "moi_phong_van":
        moi_lai = int(du_lieu.get("lan_moi") or 1) > 1
        return Thu((f"Lịch phỏng vấn mới — {tin}" if moi_lai else f"Mời phỏng vấn — {tin}"),
                   (chao,
                    f"Bộ phận tuyển dụng của {cty} mời bạn phỏng vấn vòng {vong} cho vị trí {tin}."
                    + (" Lịch này thay cho lịch đã gửi trước đó." if moi_lai else ""),
                    gio, _cach_den(du_lieu),
                    *((f"Lời nhắn: {du_lieu['loi_nhan']}",) if du_lieu.get("loi_nhan") else ()),
                    "Tệp đính kèm (.ics) thêm buổi phỏng vấn vào lịch Outlook / Google của bạn. Hãy xác nhận tham dự "
                    "hoặc xin đổi lịch ở trang Hồ sơ của tôi."),
                   ("Xác nhận tham dự", f"{goc}/ho-so-cua-toi"),
                   (f"Chưa có mật khẩu (hồ sơ do bộ phận tuyển dụng nhập hộ)? Đặt mật khẩu tại {goc}/quen-mat-khau "
                    "bằng chính email này rồi đăng nhập.", *cuoi),
                   lich=lich_ics(du_lieu, ch, den))
    if loai == "nhac_phong_van":
        if du_lieu.get("noi_bo"):
            return Thu(f"Nhắc lịch: phỏng vấn {du_lieu.get('ung_vien')} — {tin}",
                       (chao, f"Nhắc bạn buổi phỏng vấn vòng {vong} của ứng viên {du_lieu.get('ung_vien')}, vị trí {tin}.",
                        gio, _cach_den(du_lieu),
                        "Sau buổi phỏng vấn, viết phiếu đánh giá ở trang Lịch phỏng vấn."),
                       ("Mở lịch phỏng vấn", f"{goc}/lich-phong-van"), cuoi)
        return Thu(f"Nhắc lịch phỏng vấn — {tin}",
                   (chao, f"Nhắc bạn buổi phỏng vấn vòng {vong} cho vị trí {tin} tại {cty}.",
                    gio, _cach_den(du_lieu),
                    *((f"Lời nhắn: {du_lieu['loi_nhan']}",) if du_lieu.get("loi_nhan") else ()),
                    "Không tham dự được? Hãy xin đổi lịch ở trang Hồ sơ của tôi càng sớm càng tốt."),
                   ("Xem lịch phỏng vấn", f"{goc}/ho-so-cua-toi"), cuoi)
    if loai == "phan_cong_phong_van":
        return Thu(f"Phân công phỏng vấn: {du_lieu.get('ung_vien')} — {tin}",
                   (chao,
                    f"Bạn được phân công {VAI_TRO_PV.get(du_lieu.get('vai_tro_phong_van'), 'tham gia phỏng vấn')} "
                    f"buổi phỏng vấn vòng {vong} của ứng viên {du_lieu.get('ung_vien')}, vị trí {tin}"
                    + (" — lịch này thay cho lịch đã gửi trước đó." if int(du_lieu.get("lan_moi") or 1) > 1 else "."),
                    gio, _cach_den(du_lieu),
                    "Sau buổi phỏng vấn, viết phiếu đánh giá ở trang Lịch phỏng vấn — trưởng bộ phận ra quyết định "
                    "dựa trên các phiếu này."),
                   ("Mở hồ sơ ứng viên", f"{goc}/don/{du_lieu.get('don_id')}"), cuoi,
                   lich=lich_ics({**du_lieu, "noi_bo": True}, ch, den))
    if loai == "huy_phong_van":
        if du_lieu.get("noi_bo"):
            return Thu(f"Huỷ phỏng vấn: {du_lieu.get('ung_vien')} — {tin}",
                       (chao, f"Buổi phỏng vấn vòng {vong} của ứng viên {du_lieu.get('ung_vien')} (vị trí {tin}) lúc "
                              f"{du_lieu.get('bat_dau_hien_thi')} đã huỷ, hoặc bạn không còn trong danh sách người phỏng "
                              "vấn. Tệp đính kèm gỡ sự kiện khỏi lịch của bạn."),
                       ("Mở trang lịch phỏng vấn", f"{goc}/lich-phong-van"), cuoi,
                       lich=lich_ics(du_lieu, ch, den, huy=True), phuong_thuc_lich="CANCEL")
        return Thu(f"Huỷ lịch phỏng vấn — {tin}",
                   (chao, f"Buổi phỏng vấn vòng {vong} cho vị trí {tin} lúc {du_lieu.get('bat_dau_hien_thi')} đã được "
                          "huỷ. Bộ phận tuyển dụng sẽ liên hệ với bạn nếu có lịch mới. Tệp đính kèm gỡ sự kiện khỏi lịch "
                          "của bạn."),
                   ("Xem hồ sơ của tôi", f"{goc}/ho-so-cua-toi"), cuoi,
                   lich=lich_ics(du_lieu, ch, den, huy=True), phuong_thuc_lich="CANCEL")
    raise ValueError(f"chưa có mẫu cho loại thư {loai}")


def thanh_email(thu: Thu, den: str, ch: CauHinh) -> EmailMessage:
    m = EmailMessage()
    m["Subject"] = thu.tieu_de
    m["From"] = formataddr((ch.ten_cong_ty, ch.email_gui_tu))
    m["To"] = den
    m["Reply-To"] = ch.email_lien_he or ch.email_gui_tu
    m["Date"] = formatdate(localtime=True)
    m["Message-ID"] = make_msgid(domain=ch.email_gui_tu.rsplit("@", 1)[-1])
    m.set_content(thu.van_ban())
    m.add_alternative(thu.html(), subtype="html")
    if thu.lich:
        # Phần text/calendar trong multipart/alternative: Outlook / Gmail hiện thẻ sự kiện; bản đính kèm .ics cho
        # trình đọc thư khác.
        m.add_alternative(thu.lich, subtype="calendar", params={"method": thu.phuong_thuc_lich})
        m.add_attachment(thu.lich.encode(), maintype="text", subtype="calendar",
                         filename="huy-phong-van.ics" if thu.phuong_thuc_lich == "CANCEL" else "phong-van.ics",
                         params={"method": thu.phuong_thuc_lich})
    return m
