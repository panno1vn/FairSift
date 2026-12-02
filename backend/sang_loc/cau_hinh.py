"""Cấu hình đọc từ biến môi trường (tiền tố ``SANG_LOC_``), theo kiểu 12-factor.

Không có bí mật nào nằm trong mã nguồn. Ở môi trường ``production`` mà thiếu khoá JWT hay
còn dùng mật khẩu giữ chỗ của ``db/ddl/00_cum_role.sql`` thì tiến trình từ chối khởi động,
thay vì chạy với cấu hình yếu mà không ai hay.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

#: Mật khẩu giữ chỗ trong db/ddl/00_cum_role.sql — production mà còn dùng thì dừng.
MAT_KHAU_GIU_CHO = "doi_mat_khau_nay_khi_trien_khai"
KHOA_JWT_THU = "khoa-chi-dung-khi-phat-trien-khong-dung-cho-production"


class CauHinh(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SANG_LOC_", env_file=".env", extra="ignore")

    moi_truong: Literal["phat_trien", "kiem_thu", "production"] = "phat_trien"
    #: Chuỗi kết nối của dis_app. Ví dụ: postgresql+psycopg://dis_app:matkhau@db:5432/sang_loc_cv
    csdl_url: SecretStr = SecretStr("postgresql+psycopg://dis_app@/sang_loc_cv")
    csdl_pool: int = 10
    csdl_pool_them: int = 10

    khoa_jwt: SecretStr = SecretStr(KHOA_JWT_THU)
    jwt_phut: int = Field(15, description="Thời hạn access token (phút)")
    lam_moi_ngay: int = Field(14, description="Thời hạn refresh token (ngày)")
    #: Cookie refresh token chỉ gửi qua HTTPS. Tắt được khi chạy thử trên http://localhost.
    cookie_an_toan: bool = True

    #: Nguồn gốc được gọi API từ trình duyệt (CORS), cách nhau dấu phẩy.
    cors: str = ""
    #: Nhận X-Forwarded-For từ reverse proxy phía trước (nginx, Caddy…).
    sau_proxy: bool = False

    thu_muc_tep: Path = Path("/var/lib/sang_loc/tep")
    kich_thuoc_tep_toi_da: int = 5 * 1024 * 1024   # khớp ho_so.KICH_THUOC_TOI_DA

    # ---- worker
    thu_muc_mo_hinh: Path = Path("mo_hinh/cham-diem-v3")
    #: Thư mục đệm vector e5 (tên kỹ năng); xoá đi thì worker mã hoá lại.
    thu_muc_dem: Path = Path("/var/cache/sang_loc")
    worker_nghi_giay: float = 2.0
    #: Tệp nằm ở 'dang_xu_ly' quá lâu (worker chết giữa chừng) thì trả lại hàng đợi.
    worker_qua_han_phut: int = 15
    lenh_tesseract: str = "tesseract"
    ngon_ngu_ocr: str = "vie+eng"

    # ---- thư (tiến trình gui_thu; kế hoạch cải tiến đợt 2, giai đoạn 2)
    #: Bỏ trống = chưa cấu hình SMTP: thư nằm lại hàng đợi, không mất (máy dev / trình diễn dùng Mailpit).
    smtp_host: str = ""
    smtp_cong: int = 587
    smtp_nguoi_dung: str = ""
    smtp_mat_khau: SecretStr = SecretStr("")
    #: starttls (cổng 587), ssl (cổng 465), khong (Mailpit trong mạng nội bộ của compose).
    smtp_bao_mat: Literal["starttls", "ssl", "khong"] = "starttls"
    email_gui_tu: str = "tuyendung@congty.vn"
    #: Địa chỉ ứng viên gửi yêu cầu xem / sửa / xoá dữ liệu (Luật Bảo vệ dữ liệu cá nhân 2025); bỏ trống = email_gui_tu.
    email_lien_he: str = ""
    ten_cong_ty: str = "Công ty"
    #: Gốc của đường dẫn trong thư — đúng tên miền người dùng mở hệ thống (vd. https://cv.congty.vn).
    dia_chi_giao_dien: str = "http://localhost"
    gui_thu_nghi_giay: float = 3.0

    # ---- hộp thư tuyển dụng (worker đọc thư có mã tin trong tiêu đề → lô nhập CV; migration 0018)
    #: Bỏ trống = không đọc hộp thư. Gmail: imap.gmail.com + App Password (không dùng mật khẩu đăng nhập).
    imap_host: str = ""
    imap_cong: int = 993
    imap_user: str = ""
    imap_mat_khau: SecretStr = SecretStr("")
    imap_thu_muc: str = "INBOX"
    #: Thư đã thành lô / thư không nhập được chuyển sang hai thư mục này (Gmail: nhãn), không xoá thư nào.
    imap_thu_muc_da_nhap: str = "SangLoc/DaNhap"
    imap_thu_muc_khong_nhap: str = "SangLoc/KhongNhap"
    imap_chu_ky_giay: int = 120

    # ---- đăng nhập một lần (SSO, OpenID Connect) cho nhân viên — đặt sso_client_id thì bật
    sso_nha_cung_cap: Literal["google", "entra"] = "google"
    sso_client_id: str = ""
    sso_client_secret: SecretStr = SecretStr("")
    #: Microsoft Entra ID: mã tenant (GUID) hoặc tên miền của tổ chức.
    sso_tenant_id: str = ""
    #: Chỉ nhận email thuộc các tên miền này (cách nhau dấu phẩy, vd. "congty.vn"); bỏ trống = mọi tên miền.
    sso_ten_mien: str = ""

    #: Mở /docs (tài liệu API tự sinh) cả ở production — dùng khi trình diễn, mặc định tắt.
    mo_docs: bool = False

    muc_log: str = "INFO"
    log_json: bool = True

    @model_validator(mode="after")
    def _chan_cau_hinh_yeu(self) -> "CauHinh":
        if self.moi_truong != "production":
            return self
        loi = []
        if self.khoa_jwt.get_secret_value() == KHOA_JWT_THU or len(self.khoa_jwt.get_secret_value()) < 32:
            loi.append("SANG_LOC_KHOA_JWT phải đặt, dài ít nhất 32 ký tự")
        if MAT_KHAU_GIU_CHO in self.csdl_url.get_secret_value():
            loi.append("SANG_LOC_CSDL_URL còn dùng mật khẩu giữ chỗ của 00_cum_role.sql")
        if not self.cookie_an_toan:
            loi.append("SANG_LOC_COOKIE_AN_TOAN phải bật ở production")
        if loi:
            raise ValueError("Cấu hình production không an toàn: " + "; ".join(loi))
        return self

    @property
    def ds_cors(self) -> list[str]:
        return [x.strip() for x in self.cors.split(",") if x.strip()]


@lru_cache
def cau_hinh() -> CauHinh:
    return CauHinh()
