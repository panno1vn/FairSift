"""Đăng nhập một lần (SSO, OpenID Connect) cho nhân viên. Nhà cung cấp thay bằng bản giả: ``_kham_pha`` trả tài liệu
khám phá, ``_doi_ma`` trả ID token do phép thử ký — phần gọi Google / Entra thật thử tay (nhật ký mục 48)."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import urllib.parse

import jwt
import pytest
import sqlalchemy as sa
from pydantic import SecretStr

from sang_loc.api import sso
from sang_loc.cau_hinh import cau_hinh

ISS = "https://nha-cung-cap.thu"
CLIENT = "client-thu.apps"


class NhaCungCapGia:
    def __init__(self):
        self.claims: dict = {}
        self.yeu_cau: list[dict] = []

    def doi_ma(self, token_endpoint, du_lieu):
        assert token_endpoint == f"{ISS}/token"
        self.yeu_cau.append(du_lieu)
        return {"access_token": "x", "id_token": jwt.encode(self.claims, "khoa-cua-nha-cung-cap-gia-dai-it-nhat-32-byte", algorithm="HS256")}


@pytest.fixture
def ncc(monkeypatch):
    gia = NhaCungCapGia()
    ch = cau_hinh().model_copy(update={"sso_client_id": CLIENT, "sso_client_secret": SecretStr("bi-mat"),
                                       "dia_chi_giao_dien": "https://cv.congty.vn"})
    monkeypatch.setattr(sso, "cau_hinh", lambda: ch)
    monkeypatch.setattr(sso, "_kham_pha", lambda issuer: {
        "issuer": ISS, "authorization_endpoint": f"{ISS}/auth", "token_endpoint": f"{ISS}/token"})
    monkeypatch.setattr(sso, "_doi_ma", gia.doi_ma)
    gia.ch = ch
    return gia


def _bat_dau(client, tu="/tin"):
    r = client.get("/xac-thuc/sso/bat-dau", params={"tu": tu}, follow_redirects=False)
    assert r.status_code == 303, r.text
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
    assert r.headers["location"].startswith(f"{ISS}/auth?")
    return q


def _dang_nhap_sso(client, ncc, email, tu="/tin", **them):
    q = _bat_dau(client, tu)
    ncc.claims = {"iss": ISS, "aud": CLIENT, "sub": "123", "email": email, "email_verified": True,
                  "nonce": q["nonce"], "exp": int(dt.datetime.now(dt.UTC).timestamp()) + 300, **them}
    return client.get("/xac-thuc/sso/callback", params={"code": "ma-cap-quyen", "state": q["state"]},
                      follow_redirects=False), q


def _loi(r) -> str | None:
    return dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query)).get("sso_loi")


def test_chua_cau_hinh_thi_tat(client):
    assert client.get("/xac-thuc/sso/trang-thai").json() == {"bat": False, "nha_cung_cap": None}
    assert client.get("/xac-thuc/sso/bat-dau", follow_redirects=False).status_code == 404


def test_nhan_vien_dang_nhap_bang_sso(client, ncc, quan_tri):
    assert client.get("/xac-thuc/sso/trang-thai").json() == {"bat": True, "nha_cung_cap": "Google"}
    r, q = _dang_nhap_sso(client, ncc, "CVTuyenDung@congty.vn", tu="/tin/moi")   # email khác hoa thường vẫn khớp
    assert r.status_code == 303 and r.headers["location"] == "/dang-nhap?tu=%2Ftin%2Fmoi", r.headers
    # PKCE: verifier gửi lúc đổi mã băm ra đúng challenge gửi lúc bắt đầu; redirect_uri trùng hai lần.
    gui = ncc.yeu_cau[-1]
    assert base64.urlsafe_b64encode(hashlib.sha256(gui["code_verifier"].encode()).digest()).rstrip(b"=").decode() \
        == q["code_challenge"]
    assert gui["redirect_uri"] == q["redirect_uri"] == "https://cv.congty.vn/xac-thuc/sso/callback"
    assert gui["client_secret"] == "bi-mat" and q["code_challenge_method"] == "S256"
    # Giao diện làm mới bằng cookie refresh vừa đặt → phiên chuyên viên.
    t = client.post("/xac-thuc/lam-moi")
    assert t.status_code == 200 and t.json()["vai_tro"] == "dis_tuyen_dung", t.text
    with quan_tri.connect() as k:
        tb = k.execute(sa.text("SELECT thiet_bi FROM core.phien_dang_nhap p JOIN core.nguoi_dung n USING (nguoi_dung_id) "
                               "WHERE n.email = 'cvtuyendung@congty.vn' ORDER BY p.ngay_tao DESC LIMIT 1")).scalar()
    assert tb.startswith("SSO Google")
    # Cookie trạng thái dùng một lần: gọi lại callback cùng state thì bị từ chối.
    client.cookies.clear()
    r = client.get("/xac-thuc/sso/callback", params={"code": "x", "state": q["state"]}, follow_redirects=False)
    assert _loi(r) == "phien_sso"


def test_sso_tu_choi(client, ncc, quan_tri):
    # Tài khoản ứng viên, email không có tài khoản: SSO chỉ cho nhân viên, không tạo tài khoản.
    assert _loi(_dang_nhap_sso(client, ncc, "ha.pham@email.vn")[0]) == "khong_co_tai_khoan_noi_bo"
    assert _loi(_dang_nhap_sso(client, ncc, "nguoi.la.sso@congty.vn")[0]) == "khong_co_tai_khoan_noi_bo"
    # Email chưa xác minh ở Google, nonce / aud / iss sai, token hết hạn.
    assert _loi(_dang_nhap_sso(client, ncc, "cvtuyendung@congty.vn", email_verified=False)[0]) == "email_chua_xac_minh"
    assert _loi(_dang_nhap_sso(client, ncc, "cvtuyendung@congty.vn", nonce="khac")[0]) == "nha_cung_cap"
    assert _loi(_dang_nhap_sso(client, ncc, "cvtuyendung@congty.vn", aud="client-khac")[0]) == "nha_cung_cap"
    assert _loi(_dang_nhap_sso(client, ncc, "cvtuyendung@congty.vn", iss="https://gia-mao.vn")[0]) == "nha_cung_cap"
    assert _loi(_dang_nhap_sso(client, ncc, "cvtuyendung@congty.vn", exp=1)[0]) == "nha_cung_cap"
    # State giả, người dùng bấm huỷ ở trang Google.
    q = _bat_dau(client)
    assert _loi(client.get("/xac-thuc/sso/callback", params={"code": "x", "state": "gia"}, follow_redirects=False)) \
        == "phien_sso"
    q = _bat_dau(client)
    assert _loi(client.get("/xac-thuc/sso/callback", params={"error": "access_denied", "state": q["state"]},
                           follow_redirects=False)) == "huy"
    # Chỉ nhận tên miền công ty.
    ncc.ch.sso_ten_mien = "congty.vn"
    assert _loi(_dang_nhap_sso(client, ncc, "cvtuyendung@gmail.com")[0]) == "ten_mien"
    ncc.ch.sso_ten_mien = ""
    # Tài khoản bị khoá tạm thì SSO cũng không vào được.
    with quan_tri.begin() as k:
        k.execute(sa.text("UPDATE core.nguoi_dung SET khoa_den = now() + interval '5 minutes' "
                          "WHERE email = 'truongbp.cntt@congty.vn'"))
    try:
        assert _loi(_dang_nhap_sso(client, ncc, "truongbp.cntt@congty.vn")[0]) == "bi_khoa"
    finally:
        with quan_tri.begin() as k:
            k.execute(sa.text("UPDATE core.nguoi_dung SET khoa_den = NULL WHERE email = 'truongbp.cntt@congty.vn'"))


def test_khong_chuyen_huong_ra_ngoai(client, ncc):
    for tu in ("//ke-gian.vn/x", "https://ke-gian.vn", "/\\ke-gian.vn"):
        r, _ = _dang_nhap_sso(client, ncc, "cvtuyendung@congty.vn", tu=tu)
        assert r.headers["location"] == "/dang-nhap?tu=%2F", (tu, r.headers["location"])
