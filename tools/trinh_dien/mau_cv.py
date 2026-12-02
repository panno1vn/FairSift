"""Năm mẫu trình bày CV (HTML → PDF / ảnh bằng Chromium) và hai kiểu DOCX — đủ các dạng hay gặp ngoài đời.

    a  cổ điển, một cột, chữ có chân ở tiêu đề          d  kiểu Canva: dải màu đầu trang, ô ảnh, hai cột
    b  hiện đại, thanh bên màu, hai cột                   e  kiểu trang tạo CV (TopCV…): thanh tiêu đề màu
    c  tối giản, một cột                                  docx: kiểu tự gõ trong Word; "ats": Word chữ trơn

Mẫu viết để bộ đọc của worker (PDFium / python-docx + ``trich_xuat.py``) đọc đúng như người đọc:
- tiêu đề mục là một khối riêng nằm trên nội dung, không đứng cạnh (PDFium ghép hai khối cùng dòng thành một
  dòng: "Kinh nghiệm 03/2021" bị đọc thành "3 năm kinh nghiệm");
- không dùng ``letter-spacing`` / ``text-transform`` cho chữ cần đọc; tắt ligature (fi, fl);
- khoảng năm chỉ xuất hiện ở mục kinh nghiệm (xem docstring của ``ung_vien.py``).
"""
from __future__ import annotations

import hashlib
import html

NHAN = {
    "vi": dict(muc_tieu="Mục tiêu nghề nghiệp", kinh_nghiem="Kinh nghiệm làm việc", du_an="Dự án tiêu biểu",
               hoc_van="Học vấn", ky_nang="Kỹ năng", chung_chi="Chứng chỉ", ngoai_ngu="Ngoại ngữ",
               lien_he="Thông tin liên hệ", ngay_sinh="Ngày sinh", tot_nghiep="Tốt nghiệp năm",
               hoat_dong="Hoạt động", giai_thuong="Giải thưởng", so_thich="Sở thích",
               tham_chieu="Người tham chiếu", noi_bat="Thành tích nổi bật", vai_tro="Vai trò",
               cong_nghe="Công nghệ", quy_mo="Quy mô"),
    "en": dict(muc_tieu="Summary", kinh_nghiem="Work experience", du_an="Projects", hoc_van="Education",
               ky_nang="Skills", chung_chi="Certifications", ngoai_ngu="Languages", lien_he="Contact",
               ngay_sinh="Date of birth", tot_nghiep="Graduated", hoat_dong="Activities",
               giai_thuong="Awards", so_thich="Interests", tham_chieu="References", noi_bat="Key achievements",
               vai_tro="Role", cong_nghe="Tech stack", quy_mo="Team"),
}

_CHUNG = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { background: #fff; }
body { font-variant-ligatures: none; font-feature-settings: "liga" 0, "clig" 0; color: #1f2933;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; }
@page { size: A4; margin: 0; }
ul { padding-left: 1.1em; }
li { margin: 0.15em 0; }
.kn, .da, .hv, .tc { break-inside: avoid; }
h2, h3 { break-after: avoid; }
"""

# Ô ảnh chân dung: hình bóng người trung tính (không dùng ảnh người thật, cũng không vẽ khuôn mặt giả).
_ANH = """<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg"><rect width="100" height="100" fill="#dfe5ec"/>
<circle cx="50" cy="38" r="19" fill="#aab6c4"/><path d="M14 100c2-24 17-36 36-36s34 12 36 36z" fill="#aab6c4"/></svg>"""


def e(s) -> str:
    return html.escape(str(s)) if s is not None else ""


def _tg(k: dict) -> str:
    if k.get("thoi_gian_chu"):
        return k["thoi_gian_chu"]
    return f"{k['tu']} – {k['den']}"


def _lien_he(uv: dict, n: dict, bieu_tuong: bool = True) -> list[str]:
    nhan = ("✉ ", "☎ ", "⌂ ") if bieu_tuong else ("Email: ", "Điện thoại: ", "Địa chỉ: ")
    ra = [f"{nhan[0]}{e(uv['email'])}", f"{nhan[1]}{e(uv['sdt'])}", f"{nhan[2]}{e(uv['noi_o'])}"]
    if uv.get("ngay_sinh"):
        ra.append(f"{n['ngay_sinh']}: {e(uv['ngay_sinh'])}")
    if uv.get("gioi_tinh"):
        ra.append(f"{'Giới tính' if n is NHAN['vi'] else 'Gender'}: {e(uv['gioi_tinh'])}")
    if uv.get("lien_ket"):
        ra.append(e(uv["lien_ket"]))
    return ra


def _hoc_van(uv: dict, n: dict) -> str:
    ra = []
    for h in uv["hoc_van"]:
        if h.get("dong_tu_do"):
            ra.append(f'<div class="hv"><div>{e(h["dong_tu_do"])}</div></div>')
            continue
        dong2 = f"{n['tot_nghiep']} {h['nam']}" + (f" · {e(h['ghi_chu'])}" if h.get("ghi_chu") else "")
        mon = f'<div class="phu">{e(h["mon"])}</div>' if h.get("mon") else ""
        ra.append(f'<div class="hv"><div><b>{e(h["bang"])}</b> — {e(h["truong"])}</div>'
                  f'<div class="phu">{dong2}</div>{mon}</div>')
    return "".join(ra)


def _du_an(uv: dict, n: dict) -> str:
    ra = []
    for d in uv.get("du_an", []):
        dong = [f"<b>{e(d['ten'])}</b>"]
        if d.get("vai_tro"):
            dong.append(f'<div class="phu">{n["vai_tro"]}: {e(d["vai_tro"])}'
                        + (f' · {n["quy_mo"]}: {e(d["quy_mo"])}' if d.get("quy_mo") else "") + "</div>")
        dong.append(f"<p>{e(d['mo_ta'])}</p>")
        if d.get("cong_nghe"):
            dong.append(f'<p class="phu">{n["cong_nghe"]}: {e(d["cong_nghe"])}</p>')
        ra.append(f'<div class="da">{"".join(dong)}</div>')
    return "".join(ra)


def _kinh_nghiem(uv: dict, kieu: str) -> str:
    """kieu "dong": chức danh + thời gian trên một dòng (mẫu a, d, e); "khoi": thời gian một dòng riêng (b, c)."""
    ra = []
    for k in uv["kinh_nghiem"]:
        viec = "".join(f"<li>{e(v)}</li>" for v in k["viec"])
        mo_ta = f'<p class="phu">{e(k["mo_ta"])}</p>' if k.get("mo_ta") else ""
        if kieu == "dong":
            ra.append(f'<div class="kn"><div class="kn1"><b>{e(k["chuc_danh"])}</b> — {e(k["cong_ty"])}'
                      f'<span class="tg">{e(_tg(k))}</span></div>{mo_ta}<ul>{viec}</ul></div>')
        else:
            ra.append(f'<div class="kn"><div class="tg">{e(_tg(k))}</div>'
                      f'<div class="cd"><b>{e(k["chuc_danh"])}</b> · {e(k["cong_ty"])}</div>{mo_ta}<ul>{viec}</ul></div>')
    return "".join(ra)


def _muc_phu(uv: dict, n: dict, h2: str, bo: tuple[str, ...] = ()) -> str:
    """Các mục thêm như CV thật hay có: thành tích, dự án, hoạt động, giải thưởng, sở thích, người tham chiếu."""
    ra = []
    if uv.get("noi_bat") and "noi_bat" not in bo:
        ra.append(f"<section>{h2.format(n['noi_bat'])}<ul>{''.join(f'<li>{e(x)}</li>' for x in uv['noi_bat'])}</ul></section>")
    if uv.get("du_an") and "du_an" not in bo:
        ra.append(f"<section>{h2.format(n['du_an'])}{_du_an(uv, n)}</section>")
    if uv.get("hoat_dong") and "hoat_dong" not in bo:
        ra.append(f"<section>{h2.format(n['hoat_dong'])}<ul>{''.join(f'<li>{e(x)}</li>' for x in uv['hoat_dong'])}</ul></section>")
    if uv.get("giai_thuong") and "giai_thuong" not in bo:
        ra.append(f"<section>{h2.format(n['giai_thuong'])}<ul>{''.join(f'<li>{e(x)}</li>' for x in uv['giai_thuong'])}</ul></section>")
    if uv.get("so_thich") and "so_thich" not in bo:
        ra.append(f"<section>{h2.format(n['so_thich'])}<p>{e(uv['so_thich'])}</p></section>")
    if uv.get("tham_chieu") and "tham_chieu" not in bo:
        tc = "".join(f'<div class="tc"><b>{e(t)}</b> — {e(cv)}<div class="phu">{e(lh)}</div></div>'
                     for t, cv, lh in uv["tham_chieu"])
        ra.append(f"<section>{h2.format(n['tham_chieu'])}{tc}</section>")
    return "".join(ra)


def _mau_mau(uv: dict) -> str:
    """Màu nhấn riêng cho từng người, để các CV không giống hệt nhau."""
    bang = ["#1f4e79", "#2e5e4e", "#5b3a6e", "#7a3b2e", "#264653", "#3d405b", "#22577a"]
    return bang[int(hashlib.md5(uv["email"].encode()).hexdigest(), 16) % len(bang)]


def _phong(link: str) -> str:
    return f'<link href="https://fonts.googleapis.com/css2?{link}&display=swap" rel="stylesheet">'


# ----------------------------------------------------------------------------- mẫu A — cổ điển, một cột
def mau_a(uv: dict) -> str:
    n = NHAN[uv.get("ngon_ngu", "vi")]
    mau = _mau_mau(uv)
    ky = "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td></tr>" for a, b in uv["ky_nang"])
    cc = "".join(f"<li>{e(c)}</li>" for c in uv["chung_chi"]) + f"<li>{e(uv['ngoai_ngu'])}</li>"
    return f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
{_phong("family=Source+Serif+4:wght@600;700&family=Source+Sans+3:wght@400;600")}
<style>{_CHUNG}
body {{ font: 10pt/1.4 "Source Sans 3", "Liberation Sans", sans-serif; }}
.trang {{ width: 210mm; min-height: 296mm; padding: 13mm 15mm; }}
header {{ border-bottom: 2.5px solid {mau}; padding-bottom: 8px; margin-bottom: 4px; }}
h1 {{ font: 700 25pt/1.1 "Source Serif 4", serif; color: {mau}; }}
.chuc {{ font-size: 12.5pt; font-weight: 600; margin: 3px 0 6px; color: #3e4c59; }}
.lh {{ color: #52606d; font-size: 9.5pt; }}
.lh span + span::before {{ content: "  |  "; color: #9aa5b1; }}
h2 {{ font: 700 12.5pt/1.2 "Source Serif 4", serif; color: {mau}; border-bottom: 1px solid #cbd2d9;
      padding-bottom: 2px; margin: 10px 0 5px; }}
.kn {{ margin-bottom: 6px; }}
.kn1 {{ display: flex; gap: 8px; }}
.kn1 .tg {{ margin-left: auto; color: #52606d; white-space: nowrap; font-size: 9.5pt; }}
.hv, .da, .tc {{ margin-bottom: 6px; }}
.phu {{ color: #52606d; font-size: 9.5pt; }}
table {{ border-collapse: collapse; width: 100%; }}
td {{ padding: 2px 0; vertical-align: top; }}
td:first-child {{ width: 36mm; font-weight: 600; color: #3e4c59; }}
</style></head><body><div class="trang">
<header><h1>{e(uv['ho_ten'])}</h1><div class="chuc">{e(uv['chuc_danh'])}</div>
<div class="lh">{"".join(f"<span>{x}</span>" for x in _lien_he(uv, n))}</div></header>
<section><h2>{n['muc_tieu']}</h2><p>{e(uv['gioi_thieu'])}</p></section>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("du_an", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<section><h2>{n['kinh_nghiem']}</h2>{_kinh_nghiem(uv, "dong")}</section>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<section><h2>{n['hoc_van']}</h2>{_hoc_van(uv, n)}</section>
<section><h2>{n['ky_nang']}</h2><table>{ky}</table></section>
<section><h2>{n['chung_chi']} &amp; {n['ngoai_ngu'].lower()}</h2><ul>{cc}</ul></section>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "du_an"))}
</div></body></html>"""


# ----------------------------------------------------------------------------- mẫu B — hiện đại, hai cột
def mau_b(uv: dict) -> str:
    n = NHAN[uv.get("ngon_ngu", "vi")]
    mau = _mau_mau(uv)
    chu_cai = "".join(w[0] for w in uv["ho_ten"].split()[-2:]).upper()
    lh = "".join(f"<p>{x}</p>" for x in _lien_he(uv, n))
    ky = "".join(f'<div class="nhom"><div class="tn">{e(a)}</div><p>{e(b)}</p></div>' for a, b in uv["ky_nang"])
    cc = "".join(f"<p>• {e(c)}</p>" for c in uv["chung_chi"])
    st = f"<h3>{n['so_thich']}</h3><p>{e(uv['so_thich'])}</p>" if uv.get("so_thich") else ""
    return f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
{_phong("family=Be+Vietnam+Pro:wght@400;500;600;700")}
<style>{_CHUNG}
body {{ font: 9.3pt/1.45 "Be Vietnam Pro", "Liberation Sans", sans-serif; }}
.khung {{ width: 210mm; min-height: 296mm; display: grid; grid-template-columns: 66mm 1fr; }}
aside {{ background: {mau}; color: #f5f7fa; padding: 16mm 7mm 12mm 9mm; }}
.avatar {{ width: 30mm; height: 30mm; border-radius: 50%; background: rgba(255,255,255,.16);
           border: 2px solid rgba(255,255,255,.55); display: grid; place-items: center;
           font-size: 22pt; font-weight: 600; margin: 0 auto 9mm; }}
aside h3 {{ font-size: 10.5pt; font-weight: 700; border-bottom: 1px solid rgba(255,255,255,.35);
            padding-bottom: 3px; margin: 7mm 0 3mm; }}
aside p {{ margin-bottom: 2.5px; word-break: break-word; }}
aside .lh p {{ white-space: nowrap; font-size: 8.8pt; }}
aside .tn {{ font-weight: 600; opacity: .85; margin-top: 4px; }}
main {{ padding: 13mm 12mm 10mm 10mm; }}
h1 {{ font-size: 23pt; line-height: 1.15; font-weight: 700; color: {mau}; }}
.chuc {{ font-size: 12pt; font-weight: 500; color: #52606d; margin: 2px 0 5mm; }}
h2 {{ font-size: 11pt; font-weight: 700; color: {mau}; margin: 4.5mm 0 2mm; }}
h2::after {{ content: ""; display: block; height: 2px; width: 14mm; background: {mau}; margin-top: 2px; }}
.kn {{ border-left: 2px solid #d9e2ec; padding: 0 0 2.5mm 4mm; margin-left: 1mm; position: relative; }}
.kn::before {{ content: ""; position: absolute; left: -5px; top: 5px; width: 8px; height: 8px;
              border-radius: 50%; background: {mau}; }}
.kn .tg {{ color: #7b8794; font-size: 9pt; font-weight: 500; }}
.hv, .da, .tc {{ margin-bottom: 3mm; }}
.phu {{ color: #7b8794; font-size: 9pt; }}
</style></head><body><div class="khung">
<aside><div class="avatar">{e(chu_cai)}</div>
<h3>{n['lien_he']}</h3><div class="lh">{lh}</div>
<h3>{n['ky_nang']}</h3>{ky}
{f"<h3>{n['chung_chi']}</h3>{cc}" if cc else ""}
<h3>{n['ngoai_ngu']}</h3><p>{e(uv['ngoai_ngu'])}</p>
{st}
</aside>
<main><h1>{e(uv['ho_ten'])}</h1><div class="chuc">{e(uv['chuc_danh'])}</div>
<h2>{n['muc_tieu']}</h2><p>{e(uv['gioi_thieu'])}</p>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("du_an", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<h2>{n['kinh_nghiem']}</h2>{_kinh_nghiem(uv, "khoi")}
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<h2>{n['hoc_van']}</h2>{_hoc_van(uv, n)}
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "du_an", "so_thich"))}
</main></div></body></html>"""


# ----------------------------------------------------------------------------- mẫu C — tối giản
def mau_c(uv: dict) -> str:
    n = NHAN[uv.get("ngon_ngu", "vi")]
    mau = "#0f766e"
    ky = "".join(f"<p><b>{e(a)}:</b> {e(b)}</p>" for a, b in uv["ky_nang"])
    cc = "".join(f"<p>{e(c)}</p>" for c in uv["chung_chi"])
    return f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
{_phong("family=Inter:wght@400;500;600;700")}
<style>{_CHUNG}
body {{ font: 9.3pt/1.45 "Inter", "Liberation Sans", sans-serif; color: #27303a; }}
.trang {{ width: 210mm; min-height: 296mm; padding: 13mm 16mm; }}
header {{ display: grid; grid-template-columns: 1fr auto; gap: 10mm; align-items: end;
          padding-bottom: 6mm; border-bottom: 1px solid #e4e7eb; }}
h1 {{ font-size: 22pt; font-weight: 700; line-height: 1.1; }}
.chuc {{ color: {mau}; font-weight: 600; font-size: 11.5pt; margin-top: 3px; }}
.lh {{ text-align: right; color: #616e7c; font-size: 9pt; }}
h2 {{ color: {mau}; font-size: 10.5pt; font-weight: 700; margin: 5mm 0 2mm; }}
.kn {{ margin-bottom: 3.5mm; }}
.kn .tg {{ color: #7b8794; font-size: 9pt; }}
.hv, .da, .tc {{ margin-bottom: 2.5mm; }}
.phu {{ color: #7b8794; font-size: 9pt; }}
.hai {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10mm; }}
</style></head><body><div class="trang">
<header><div><h1>{e(uv['ho_ten'])}</h1><div class="chuc">{e(uv['chuc_danh'])}</div></div>
<div class="lh">{"".join(f"<div>{x}</div>" for x in _lien_he(uv, n))}</div></header>
<section><h2>{n['muc_tieu']}</h2><p>{e(uv['gioi_thieu'])}</p></section>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("du_an", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<section><h2>{n['kinh_nghiem']}</h2>{_kinh_nghiem(uv, "khoi")}</section>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<section><h2>{n['hoc_van']}</h2>{_hoc_van(uv, n)}</section>
<div class="hai"><section><h2>{n['ky_nang']}</h2>{ky}</section>
<section><h2>{n['chung_chi']} &amp; {n['ngoai_ngu'].lower()}</h2>{cc}<p>{e(uv['ngoai_ngu'])}</p></section></div>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "du_an"))}
</div></body></html>"""


# ----------------------------------------------------------------------------- mẫu D — kiểu Canva
def mau_d(uv: dict) -> str:
    n = NHAN[uv.get("ngon_ngu", "vi")]
    mau = {"#1f4e79": "#e76f51", "#2e5e4e": "#2a9d8f"}.get(_mau_mau(uv), "#f4a261")
    ky = "".join(f'<div class="nhom"><b>{e(a)}</b><div class="chips">'
                 + "".join(f"<span>{e(x.strip())}</span>" for x in b.split(","))
                 + "</div></div>" for a, b in uv["ky_nang"])
    lh = "".join(f"<p>{x}</p>" for x in _lien_he(uv, n))
    cc = "".join(f"<p>• {e(c)}</p>" for c in uv["chung_chi"])
    st = f"<h3>{n['so_thich']}</h3><p>{e(uv['so_thich'])}</p>" if uv.get("so_thich") else ""
    return f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
{_phong("family=Montserrat:wght@500;600;700&family=Nunito+Sans:wght@400;600")}
<style>{_CHUNG}
body {{ font: 9.3pt/1.45 "Nunito Sans", "Liberation Sans", sans-serif; color: #2b2d42; }}
.trang {{ width: 210mm; min-height: 296mm; display: flex; flex-direction: column; }}
.dau {{ background: #264653; color: #fff; display: grid; grid-template-columns: 38mm 1fr; gap: 9mm;
        align-items: center; padding: 11mm 15mm; }}
.anh {{ width: 38mm; height: 38mm; border-radius: 50%; overflow: hidden; border: 3px solid {mau}; }}
.anh svg {{ width: 100%; height: 100%; display: block; }}
h1 {{ font: 700 22pt/1.15 "Montserrat", sans-serif; }}
.chuc {{ font: 600 11.5pt "Montserrat", sans-serif; color: {mau}; margin-top: 4px; }}
.than {{ display: grid; grid-template-columns: 62mm 1fr; flex: 1; }}
.trai {{ background: #f1f4f6; padding: 8mm 7mm 10mm 12mm; }}
.phai {{ padding: 8mm 14mm 10mm 9mm; }}
h2, h3 {{ font: 700 10.5pt "Montserrat", sans-serif; color: #264653; margin: 4.5mm 0 2mm; }}
h2::before, h3::before {{ content: ""; display: inline-block; width: 7px; height: 7px; border-radius: 2px;
                         background: {mau}; margin-right: 7px; vertical-align: 1px; }}
.trai p {{ margin-bottom: 2px; word-break: break-word; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 3px; margin: 3px 0 6px; }}
.chips span {{ background: #fff; border: 1px solid #d5dde3; border-radius: 10px; padding: 0 7px; font-size: 8.8pt; }}
.kn {{ margin-bottom: 4mm; }}
.kn1 {{ display: flex; gap: 6px; }}
.kn1 .tg {{ margin-left: auto; color: {mau}; font-weight: 600; white-space: nowrap; font-size: 9pt; }}
.hv, .da, .tc {{ margin-bottom: 3mm; }}
.phu {{ color: #6c757d; font-size: 9pt; }}
</style></head><body><div class="trang">
<div class="dau"><div class="anh">{_ANH}</div>
<div><h1>{e(uv['ho_ten'])}</h1><div class="chuc">{e(uv['chuc_danh'])}</div></div></div>
<div class="than"><div class="trai">
<h3>{n['lien_he']}</h3>{lh}
<h3>{n['ky_nang']}</h3>{ky}
{f"<h3>{n['chung_chi']}</h3>{cc}" if cc else ""}
<h3>{n['ngoai_ngu']}</h3><p>{e(uv['ngoai_ngu'])}</p>
{st}
</div><div class="phai">
<h2>{n['muc_tieu']}</h2><p>{e(uv['gioi_thieu'])}</p>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("du_an", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<h2>{n['kinh_nghiem']}</h2>{_kinh_nghiem(uv, "dong")}
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<h2>{n['hoc_van']}</h2>{_hoc_van(uv, n)}
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "du_an", "so_thich"))}
</div></div></div></body></html>"""


# ----------------------------------------------------------------------------- mẫu E — kiểu trang tạo CV
def mau_e(uv: dict) -> str:
    n = NHAN[uv.get("ngon_ngu", "vi")]
    mau = "#00b14f"
    ky = "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td></tr>" for a, b in uv["ky_nang"])
    cc = "".join(f"<li>{e(c)}</li>" for c in uv["chung_chi"]) + f"<li>{e(uv['ngoai_ngu'])}</li>"
    lh = "".join(f"<p>{x}</p>" for x in _lien_he(uv, n, bieu_tuong=False))
    return f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
{_phong("family=Roboto:wght@400;500;700")}
<style>{_CHUNG}
body {{ font: 9.3pt/1.45 "Roboto", "Liberation Sans", sans-serif; color: #212f3f; }}
.trang {{ width: 210mm; min-height: 296mm; padding: 10mm 12mm; }}
.dau {{ display: grid; grid-template-columns: 28mm 1fr; gap: 7mm; align-items: start;
        border: 1px solid #e3e8ee; border-radius: 6px; padding: 5mm; }}
.anh {{ width: 28mm; height: 35mm; border-radius: 4px; overflow: hidden; }}
.lhe {{ display: grid; grid-template-columns: 1fr 1fr; column-gap: 6mm; }}
.anh svg {{ width: 100%; height: 100%; display: block; }}
h1 {{ font-size: 20pt; font-weight: 700; color: {mau}; line-height: 1.15; }}
.chuc {{ font-size: 11.5pt; font-weight: 500; margin: 2px 0 2.5mm; }}
.dau p {{ color: #4d5d6d; margin-bottom: 1px; }}
h2 {{ background: {mau}; color: #fff; font-size: 10pt; font-weight: 700; padding: 1.1mm 3.5mm;
      border-radius: 4px; margin: 4.5mm 0 2.5mm; }}
section > *:not(h2) {{ margin-left: 2mm; }}
.kn {{ margin-bottom: 3.5mm; }}
.kn1 {{ display: flex; gap: 6px; }}
.kn1 .tg {{ margin-left: auto; color: #4d5d6d; white-space: nowrap; font-size: 9pt; }}
.hv, .da, .tc {{ margin-bottom: 3mm; }}
.phu {{ color: #6b7a8a; font-size: 9pt; }}
table {{ border-collapse: collapse; width: 100%; }}
td {{ padding: 1.5px 0; vertical-align: top; }}
td:first-child {{ width: 40mm; font-weight: 500; }}
</style></head><body><div class="trang">
<div class="dau"><div class="anh">{_ANH}</div>
<div><h1>{e(uv['ho_ten'])}</h1><div class="chuc">{e(uv['chuc_danh'])}</div><div class="lhe">{lh}</div></div></div>
<section><h2>{n['muc_tieu']}</h2><p>{e(uv['gioi_thieu'])}</p></section>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("du_an", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<section><h2>{n['hoc_van']}</h2>{_hoc_van(uv, n)}</section>
<section><h2>{n['kinh_nghiem']}</h2>{_kinh_nghiem(uv, "dong")}</section>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "hoat_dong", "giai_thuong", "so_thich", "tham_chieu"))}
<section><h2>{n['ky_nang']}</h2><table>{ky}</table></section>
<section><h2>{n['chung_chi']} &amp; {n['ngoai_ngu'].lower()}</h2><ul>{cc}</ul></section>
{_muc_phu(uv, n, "<h2>{}</h2>", bo=("noi_bat", "du_an"))}
</div></body></html>"""


MAU = {"a": mau_a, "b": mau_b, "c": mau_c, "d": mau_d, "e": mau_e}


def html_cv(uv: dict) -> str:
    return MAU[uv["mau"]](uv)


# ----------------------------------------------------------------------------- DOCX
def docx_cv(uv: dict, duong_dan: str) -> None:
    """CV dạng Word. Mặc định như người dùng tự gõ (tên to, tiêu đề mục màu); ``kieu_docx = "ats"`` là Word chữ
    trơn kiểu gửi cho công ty nước ngoài (Times New Roman, không màu). Tiêu đề mục luôn là đoạn riêng."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    n = NHAN[uv.get("ngon_ngu", "vi")]
    ats = uv.get("kieu_docx") == "ats"
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman" if ats else "Calibri"
    st.font.size = Pt(11)
    p = d.add_paragraph()
    r = p.add_run(uv["ho_ten"] if ats else uv["ho_ten"].upper())
    r.bold, r.font.size = True, Pt(18 if ats else 20)
    if not ats:
        r.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = d.add_paragraph(uv["chuc_danh"])
    p.runs[0].italic = True
    if not ats:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = d.add_paragraph("   |   ".join(_lien_he(uv, n, bieu_tuong=False)))
    if not ats:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def muc(ten):
        if ats:
            p = d.add_paragraph()
            r = p.add_run(ten.upper())
            r.bold, r.font.size = True, Pt(12)
        else:
            h = d.add_heading(ten.upper(), level=2)
            h.runs[0].font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)

    def gach(chu):
        d.add_paragraph(chu, style="List Bullet")

    muc(n["muc_tieu"])
    d.add_paragraph(uv["gioi_thieu"])
    if uv.get("noi_bat"):
        muc(n["noi_bat"])
        for x in uv["noi_bat"]:
            gach(x)
    muc(n["kinh_nghiem"])
    for k in uv["kinh_nghiem"]:
        p = d.add_paragraph()
        p.add_run(f"{k['chuc_danh']} — {k['cong_ty']}").bold = True
        p.add_run(f"   ({_tg(k)})")
        if k.get("mo_ta"):
            d.add_paragraph(k["mo_ta"]).runs[0].italic = True
        for v in k["viec"]:
            gach(v)
    if uv.get("du_an"):
        muc(n["du_an"])
        for da in uv["du_an"]:
            d.add_paragraph().add_run(da["ten"]).bold = True
            if da.get("vai_tro"):
                d.add_paragraph(f"{n['vai_tro']}: {da['vai_tro']}" + (f" · {n['quy_mo']}: {da['quy_mo']}" if da.get("quy_mo") else ""))
            d.add_paragraph(da["mo_ta"])
            if da.get("cong_nghe"):
                d.add_paragraph(f"{n['cong_nghe']}: {da['cong_nghe']}")
    muc(n["hoc_van"])
    for h in uv["hoc_van"]:
        if h.get("dong_tu_do"):
            d.add_paragraph(h["dong_tu_do"])
            continue
        p = d.add_paragraph()
        p.add_run(h["bang"]).bold = True
        p.add_run(f" — {h['truong']}")
        d.add_paragraph(f"{n['tot_nghiep']} {h['nam']}" + (f" · {h['ghi_chu']}" if h.get("ghi_chu") else ""))
        if h.get("mon"):
            d.add_paragraph(h["mon"])
    muc(n["ky_nang"])
    for a, b in uv["ky_nang"]:
        p = d.add_paragraph(style="List Bullet")
        p.add_run(f"{a}: ").bold = True
        p.add_run(b)
    muc(f"{n['chung_chi']} & {n['ngoai_ngu'].lower()}")
    for c in uv["chung_chi"]:
        gach(c)
    gach(uv["ngoai_ngu"])
    for khoa in ("hoat_dong", "giai_thuong"):
        if uv.get(khoa):
            muc(n[khoa])
            for x in uv[khoa]:
                gach(x)
    if uv.get("so_thich"):
        muc(n["so_thich"])
        d.add_paragraph(uv["so_thich"])
    if uv.get("tham_chieu"):
        muc(n["tham_chieu"])
        for t, cv, lh in uv["tham_chieu"]:
            d.add_paragraph(f"{t} — {cv} — {lh}")
    d.save(duong_dan)
