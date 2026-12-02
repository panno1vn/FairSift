"""Dựng tệp CV (PDF, DOCX, ảnh chụp) từ ``ung_vien.py`` — chạy TRONG container Playwright (chay.sh gọi).

    /td  = tools/trinh_dien (chỉ đọc)      /ra = tools/trinh_dien/tep_cv (ghi)
"""
from __future__ import annotations

import io
import random
import sys
from pathlib import Path

sys.path.insert(0, "/td")

from mau_cv import docx_cv, html_cv  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
from ung_vien import UNG_VIEN  # noqa: E402

RA = Path("/ra")


def anh_chup(png: bytes, kieu: str) -> tuple[bytes, str]:
    """Giả một bản chụp / scan: 'ro' = scan sạch (PNG); 'nhieu' = chụp điện thoại hơi nghiêng, nhiễu, JPEG."""
    from PIL import Image, ImageFilter, ImageOps

    im = Image.open(io.BytesIO(png)).convert("L")
    if kieu == "ro":
        b = io.BytesIO()
        im.save(b, format="PNG", optimize=True)
        return b.getvalue(), "png"
    rng = random.Random(7)
    im = ImageOps.autocontrast(im, cutoff=1).rotate(1.3, resample=Image.BICUBIC, expand=True, fillcolor=236)
    nhieu = Image.effect_noise(im.size, 18).convert("L")
    im = Image.blend(im, nhieu, 0.10).filter(ImageFilter.GaussianBlur(0.6))
    # Nền hơi ngả xám không đều như giấy chụp dưới đèn.
    nen = Image.linear_gradient("L").resize(im.size).point(lambda v: 225 + v // 12)
    im = Image.composite(im, nen, im.point(lambda v: 255 if v < 200 else 0))
    im = im.resize((int(im.width * 0.8), int(im.height * 0.8)))
    b = io.BytesIO()
    im.convert("RGB").save(b, format="JPEG", quality=55 + rng.randint(0, 5))
    return b.getvalue(), "jpg"


def pdf_scan(png: bytes, cao_trang: int) -> bytes:
    """Bản CV giấy được scan: cắt ảnh dài thành từng trang A4, xám, hơi nghiêng, ghép thành PDF không có lớp chữ."""
    from PIL import Image, ImageFilter, ImageOps

    im = Image.open(io.BytesIO(png)).convert("L")
    trang = []
    for i, y in enumerate(range(0, im.height, cao_trang)):
        t = im.crop((0, y, im.width, min(y + cao_trang, im.height)))
        if t.height < cao_trang:   # trang cuối: thêm lề trắng cho đủ khổ giấy
            nen = Image.new("L", (im.width, cao_trang), 255)
            nen.paste(t, (0, 0))
            t = nen
        t = ImageOps.autocontrast(t, cutoff=1).rotate(0.6 if i % 2 else -0.5, resample=Image.BICUBIC,
                                                       expand=False, fillcolor=245)
        t = Image.blend(t, Image.effect_noise(t.size, 12).convert("L"), 0.06).filter(ImageFilter.GaussianBlur(0.4))
        # Trang chỉ có lề trắng (nội dung tràn vài điểm ảnh) thì máy scan đã không có tờ đó.
        if i and t.point(lambda v: 255 if v < 160 else 0).getbbox() is None:
            continue
        trang.append(t.convert("RGB"))
    b = io.BytesIO()
    trang[0].save(b, format="PDF", save_all=True, append_images=trang[1:], resolution=150)
    return b.getvalue()


def main() -> None:
    RA.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        trang = b.new_page(viewport={"width": 794, "height": 1123})
        for uv in UNG_VIEN:
            dich = RA / uv["tep"]
            duoi = dich.suffix.lower()
            if duoi == ".docx":
                docx_cv(uv, str(dich))
            else:
                trang.set_content(html_cv(uv), wait_until="networkidle")
                trang.evaluate("document.fonts.ready")
                if duoi == ".pdf" and uv.get("anh") != "scan_pdf":
                    trang.pdf(path=str(dich), format="A4", print_background=True, prefer_css_page_size=True)
                else:
                    ti_le = {"ro": 2, "nhieu": 1.5, "scan_pdf": 1.6}[uv.get("anh", "ro")]
                    p2 = b.new_page(viewport={"width": 794, "height": 1123}, device_scale_factor=ti_le)
                    p2.set_content(html_cv(uv), wait_until="networkidle")
                    p2.evaluate("document.fonts.ready")
                    png = p2.screenshot(full_page=True)
                    p2.close()
                    if uv.get("anh") == "scan_pdf":
                        dich.write_bytes(pdf_scan(png, int(1123 * ti_le)))
                    else:
                        dich.write_bytes(anh_chup(png, uv.get("anh", "ro"))[0])
            print(f"{uv['tep']:40s} {dich.stat().st_size // 1024:5d} KB")
        b.close()


if __name__ == "__main__":
    main()
