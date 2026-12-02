#!/usr/bin/env python3
"""Xuất từng trang của diagrams/he-thong-sang-loc-cv.drawio ra PNG.

Cách làm: dùng chính viewer chính thức của draw.io (viewer-static.min.js) chạy
trong Chrome ở chế độ headless, nên hình ra giống hệt khi mở trên app.diagrams.net.
Sau đó tự cắt bỏ viền trắng thừa.

Chạy:  python3 tools/render_diagrams.py
"""
import os, sys, json, html, zlib, struct, shutil, subprocess, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = os.path.join(ROOT, "diagrams", "he-thong-sang-loc-cv.drawio")
OUT_DIR = os.path.join(ROOT, "assets", "exports")
CACHE = os.path.join(ROOT, ".cache")
VIEWER_URL = "https://viewer.diagrams.net/js/viewer-static.min.js"
SCALE = 2          # độ phân giải: 2 = gấp đôi, đủ nét khi in
PAD = 24           # viền trắng giữ lại quanh hình (px)

# trang trong tệp .drawio  ->  số hình trong báo cáo + tên tệp
FIGURES = {
    0: (1, "hinh-1-quy-trinh"),
    5: (2, "hinh-2-hoat-dong-nop-cv"),
    4: (3, "hinh-3-tuan-tu-sang-loc"),
    1: (4, "hinh-4-use-case"),
    2: (5, "hinh-5-kien-truc"),
    3: (6, "hinh-6-erd"),
    7: (7, "hinh-7-phan-quyen"),
    6: (8, "hinh-8-giao-dien-xep-hang"),
    8: (9, "hinh-9-luong-chay"),
    9: (10, "hinh-10-trang-thai-don"),
    10: (11, "hinh-11-trang-thai-phu"),
    11: (12, "hinh-12-dfd-muc0"),
    12: (13, "hinh-13-dfd-muc1"),
    13: (14, "hinh-14-giao-dien-tieu-chi"),
    14: (15, "hinh-15-giao-dien-chi-tiet"),
    15: (16, "hinh-16-giao-dien-kiem-tra"),
    16: (17, "hinh-17-giao-dien-ho-so-cua-toi"),
    17: (18, "hinh-18-so-do-lop"),
}

WIN_TMP = "/mnt/c/Users/Admin/AppData/Local/Temp/dio-render"
WIN_TMP_DOS = r"C:\Users\Admin\AppData\Local\Temp\dio-render"
WIN_PROFILE = r"C:\Users\Admin\AppData\Local\Temp\dio-profile"
CHROME = ["/mnt/c/Program Files/Google/Chrome/Application/chrome.exe",
          "/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"]


# ------------------------------------------------------------------ tiện ích
def find_chrome():
    for p in CHROME:
        if os.path.exists(p):
            return p
    sys.exit("Không tìm thấy Chrome hoặc Edge trên Windows để render.")


def fetch_viewer():
    os.makedirs(CACHE, exist_ok=True)
    dst = os.path.join(CACHE, "viewer-static.min.js")
    if os.path.exists(dst) and os.path.getsize(dst) > 1_000_000:
        return dst
    print("Tải viewer của draw.io …")
    req = urllib.request.Request(VIEWER_URL, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/126 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    if len(data) < 1_000_000:
        sys.exit("Tệp viewer tải về không hợp lệ.")
    with open(dst, "wb") as f:
        f.write(data)
    return dst


def page_bbox(model):
    """Khung bao của toàn bộ hình trên một trang."""
    xs, ys, xe, ye = [], [], [], []
    for cell in model.find("root"):
        g = cell.find("mxGeometry")
        if g is None:
            continue
        if cell.get("vertex") == "1":
            x, y = float(g.get("x", 0)), float(g.get("y", 0))
            w, h = float(g.get("width", 0)), float(g.get("height", 0))
            xs.append(x); ys.append(y); xe.append(x + w); ye.append(y + h)
        for p in g.iter("mxPoint"):
            x, y = float(p.get("x", 0)), float(p.get("y", 0))
            xs.append(x); ys.append(y); xe.append(x); ye.append(y)
    return min(xs), min(ys), max(xe), max(ye)


# ------------------------------------------------------------------ cắt viền PNG
def png_read(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "không phải tệp PNG"
    pos, idat, ihdr = 8, b"", None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            idat += body
        elif typ == b"IEND":
            break
        pos += 12 + ln
    w, h, depth, ctype = ihdr[0], ihdr[1], ihdr[2], ihdr[3]
    assert depth == 8 and ctype in (2, 6), f"chưa hỗ trợ PNG depth={depth} type={ctype}"
    nch = 4 if ctype == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * nch
    rows, prev = [], bytearray(stride)
    p = 0
    for _ in range(h):
        ft = raw[p]; p += 1
        line = bytearray(raw[p:p + stride]); p += stride
        if ft == 1:
            for i in range(nch, stride):
                line[i] = (line[i] + line[i - nch]) & 0xFF
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(stride):
                a = line[i - nch] if i >= nch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ft == 4:
            for i in range(stride):
                a = line[i - nch] if i >= nch else 0
                b = prev[i]
                c = prev[i - nch] if i >= nch else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        rows.append(line)
        prev = line
    return w, h, nch, rows


def png_write(path, w, h, nch, rows):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    ctype = 6 if nch == 4 else 2
    def chunk(typ, body):
        return (struct.pack(">I", len(body)) + typ + body +
                struct.pack(">I", zlib.crc32(typ + body) & 0xFFFFFFFF))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        f.write(chunk(b"IEND", b""))


def trim(path, pad=PAD):
    """Cắt bỏ phần trắng thừa quanh hình."""
    w, h, nch, rows = png_read(path)
    def row_has_ink(r):
        for i in range(0, len(r), nch):
            if r[i] < 250 or r[i + 1] < 250 or r[i + 2] < 250:
                return True
        return False
    top = next((y for y in range(h) if row_has_ink(rows[y])), None)
    if top is None:
        return None
    bot = next(y for y in range(h - 1, -1, -1) if row_has_ink(rows[y]))
    left, right = w, 0
    for y in range(top, bot + 1):
        r = rows[y]
        for x in range(w):
            i = x * nch
            if r[i] < 250 or r[i + 1] < 250 or r[i + 2] < 250:
                if x < left:
                    left = x
                break
        for x in range(w - 1, -1, -1):
            i = x * nch
            if r[i] < 250 or r[i + 1] < 250 or r[i + 2] < 250:
                if x > right:
                    right = x
                break
    x0, y0 = max(0, left - pad), max(0, top - pad)
    x1, y1 = min(w - 1, right + pad), min(h - 1, bot + pad)
    nw, nh = x1 - x0 + 1, y1 - y0 + 1
    crop = [rows[y][x0 * nch:(x1 + 1) * nch] for y in range(y0, y1 + 1)]
    png_write(path, nw, nh, nch, crop)
    return nw, nh


# ------------------------------------------------------------------ render
HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>render</title>
<style>
  html,body{{margin:0;padding:0;background:#ffffff;}}
  .mxgraph{{max-width:none !important;}}
</style></head><body>
<div class="mxgraph" style="background:#ffffff;width:{w}px;height:{h}px;"
     data-mxgraph="{cfg}"></div>
<script src="viewer-static.min.js"></script>
</body></html>"""


def main():
    chrome = find_chrome()
    viewer = fetch_viewer()
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(WIN_TMP, exist_ok=True)
    shutil.copy(viewer, os.path.join(WIN_TMP, "viewer-static.min.js"))

    tree = ET.parse(SRC)
    pages = list(tree.getroot())
    done = []

    for idx, diagram in enumerate(pages):
        if idx not in FIGURES:
            continue
        fig_no, name = FIGURES[idx]
        model = diagram.find("mxGraphModel")
        x0, y0, x1, y1 = page_bbox(model)
        w, h = int(x1 - x0) + 80, int(y1 - y0) + 80

        one = ET.Element("mxfile", {"host": "app.diagrams.net", "type": "device"})
        one.append(diagram)
        xml = ET.tostring(one, encoding="unicode")

        cfg = json.dumps({"highlight": "#ffffff", "nav": False, "resize": False,
                          "center": True, "zoom": 1, "border": 20,
                          "lightbox": False, "xml": xml}, ensure_ascii=False)
        page_html = HTML.format(w=w, h=h, cfg=html.escape(cfg, quote=True))

        base = f"page{idx}"
        with open(os.path.join(WIN_TMP, base + ".html"), "w", encoding="utf-8") as f:
            f.write(page_html)

        cmd = [chrome, "--headless", "--disable-gpu", "--no-sandbox",
               "--hide-scrollbars", "--disable-lcd-text",
               f"--user-data-dir={WIN_PROFILE}",
               f"--screenshot={WIN_TMP_DOS}\\{base}.png",
               f"--window-size={w + 40},{h + 40}",
               f"--force-device-scale-factor={SCALE}",
               "--virtual-time-budget=15000",
               f"file:///C:/Users/Admin/AppData/Local/Temp/dio-render/{base}.html"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        png = os.path.join(WIN_TMP, base + ".png")
        if not os.path.exists(png):
            print(f"  ✗ Hình {fig_no}: render lỗi\n{r.stderr[-500:]}")
            continue

        dst = os.path.join(OUT_DIR, f"{name}.png")
        shutil.copy(png, dst)
        size = trim(dst)
        kb = os.path.getsize(dst) // 1024
        print(f"  ✓ Hình {fig_no}  {name}.png  {size[0]}×{size[1]}px  {kb} KB"
              if size else f"  ✗ Hình {fig_no}: ảnh trắng")
        done.append(fig_no)

    print(f"\nĐã xuất {len(done)}/{len(FIGURES)} hình vào assets/exports/")
    print("Chạy tiếp:  python3 tools/build_docx.py  để nhúng vào bản Word.")


if __name__ == "__main__":
    main()
