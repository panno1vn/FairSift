#!/usr/bin/env python3
"""Dựng trang "Tech stack" — giải thích từng công nghệ của hệ thống (khái niệm, vai trò, lý do, phương án thay thế,
mạnh / yếu, câu hỏi "nếu đổi / thêm X thì sao").

Nguồn (sửa ở đây rồi chạy lại script, đừng sửa tệp HTML):
  docs/tech-stack.md   ## = tầng, ### = một công nghệ, #### = nhãn (Là gì, Làm gì…, Điểm mạnh, Điểm yếu, Nếu bị hỏi);
                       hỏi đáp viết thành hai đoạn "**Hỏi:** …" rồi "**Đáp:** …".

Chạy:  .venv/bin/python tools/build_tech_stack.py   → docs/Tech_stack.html (trang artifact, không có <!doctype>;
       tools/chep_ban_giao.sh bọc thêm doctype + charset khi chép sang thư mục bàn giao để mở thẳng bằng trình duyệt).
"""
from __future__ import annotations

import html
import re
import unicodedata
from pathlib import Path

from markdown_it import MarkdownIt

GOC = Path(__file__).resolve().parent.parent
NGUON = GOC / "docs" / "tech-stack.md"
RA = GOC / "docs" / "Tech_stack.html"

md = MarkdownIt("commonmark", {"html": False}).enable("table")

# Màu tầng theo bảng màu sơ đồ của báo cáo (tools/drawio_lib.py, biến C): xanh dương = người dùng, xanh lá = xử lý
# nghiệp vụ, tím = AI, cam = dữ liệu; tầng còn lại dùng màu trung tính.
MAU_TANG = [("Giao diện", "gd"), ("Backend", "be"), ("Cơ sở dữ liệu", "db"), ("AI", "ai")]


def ma_tang(ten: str) -> str:
    return next((m for k, m in MAU_TANG if ten.startswith(k)), "tl")


def slug(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def render(text: str) -> str:
    h = md.render(text)
    h = h.replace("<table>", '<div class="bang"><table>').replace("</table>", "</table></div>")
    # Điểm mạnh / Điểm yếu đứng cạnh nhau.
    h = re.sub(r"<h4>Điểm mạnh</h4>\s*<ul>(.*?)</ul>\s*<h4>Điểm yếu</h4>\s*<ul>(.*?)</ul>",
               r'<div class="my"><div class="manh"><h4>Điểm mạnh</h4><ul>\1</ul></div>'
               r'<div class="yeu"><h4>Điểm yếu</h4><ul>\2</ul></div></div>', h, flags=re.S)
    # Một cặp hỏi đáp thành một khối.
    h = re.sub(r"<p><strong>Hỏi:</strong>\s*(.*?)</p>\s*<p><strong>Đáp:</strong>\s*(.*?)</p>",
               r'<div class="hd"><p class="hoi"><span class="nhan-hd">Hỏi</span>\1</p>'
               r'<p class="dap"><span class="nhan-hd">Đáp</span>\2</p></div>', h, flags=re.S)
    return h


def chia(text: str, muc: str) -> list[tuple[str, str]]:
    """Tách theo tiêu đề ``muc`` (ví dụ "## ") → [(tiêu đề, thân)]; phần trước tiêu đề đầu có tiêu đề rỗng."""
    phan, ten, dong = [], "", []
    for d in text.splitlines():
        if d.startswith(muc):
            phan.append((ten, "\n".join(dong)))
            ten, dong = d[len(muc):].strip(), []
        else:
            dong.append(d)
    phan.append((ten, "\n".join(dong)))
    return phan


nguon = NGUON.read_text(encoding="utf-8")
tieu_de = nguon.splitlines()[0].removeprefix("# ").strip()
cac_tang = chia(nguon, "## ")
mo_dau = cac_tang[0][1].strip()
doc_nhanh = cac_tang[1]
assert doc_nhanh[0] == "Đọc nhanh", "mục ## đầu tiên phải là Đọc nhanh"

muc_luc: list[str] = []
than: list[str] = []
so_cong_nghe = 0
for ten_tang, noi_dung in cac_tang[2:]:
    ma = ma_tang(ten_tang)
    id_tang = slug(ten_tang)
    cong_nghe = chia(noi_dung, "### ")
    truoc = cong_nghe[0][1].strip()
    muc_con, khoi = [], []
    for ten_cn, than_cn in cong_nghe[1:]:
        so_cong_nghe += 1
        id_cn = f"{id_tang}--{slug(ten_cn)}"
        muc_con.append(f'<li><a href="#{id_cn}">{html.escape(ten_cn)}</a></li>')
        khoi.append(f'<section class="cn" id="{id_cn}"><h3><a class="neo" href="#{id_cn}">{html.escape(ten_cn)}</a>'
                    f'</h3>{render(than_cn)}</section>')
    muc_luc.append(f'<li class="t-{ma}"><a class="ml-tang" href="#{id_tang}"><span class="cham"></span>'
                   f'{html.escape(ten_tang)}</a><ul>{"".join(muc_con)}</ul></li>')
    than.append(f'<section class="tang t-{ma}" id="{id_tang}"><h2><span class="cham"></span>{html.escape(ten_tang)}'
                f'<span class="dem-tang">{len(khoi)}</span></h2>{render(truoc) if truoc else ""}{"".join(khoi)}</section>')

doc_nhanh_html = render(doc_nhanh[1])   # ### trong "Đọc nhanh" là tiêu đề con, ra <h3>
MUC_LUC = f'<ul class="ml">{"".join(muc_luc)}</ul>'

TRANG = f'''<title>Tech stack Đề tài 70</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:ital,wght@0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
/* Bố cục: mục lục theo tầng dính bên trái (màn rộng), cột đọc ~72 ký tự bên phải; mỗi tầng mang màu của bảng màu sơ đồ
   trong báo cáo (xanh dương giao diện, xanh lá backend, cam dữ liệu, tím AI). */
:root {{
  --nen: #f5f7fa; --mat: #ffffff; --mat-2: #eef1f6; --chu: #1a2130; --chu-nhat: #5b6577; --vien: #dfe4ec;
  --navy: #1f3a68; --tot: #2e7d4f; --nguy: #b23b32;
  --gd: #3d6db5; --gd-nen: #e7eefb; --be: #3f8a4a; --be-nen: #e4f2e6; --db: #a96500; --db-nen: #fdf0dc;
  --ai: #7a4f96; --ai-nen: #f0e8f5; --tl: #5f6b7d; --tl-nen: #eceff4;
  --f-chu: "Be Vietnam Pro", "Segoe UI", system-ui, sans-serif;
  --f-ma: "JetBrains Mono", ui-monospace, Consolas, monospace;
  color-scheme: light;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --nen: #10151f; --mat: #171e2b; --mat-2: #1f2838; --chu: #e4e8f0; --chu-nhat: #9ba6b8; --vien: #2b3547;
  --navy: #a9c1f0; --tot: #7fd19f; --nguy: #f08f86;
  --gd: #8fb0ec; --gd-nen: #1c2a45; --be: #86c98f; --be-nen: #18301e; --db: #f0b45c; --db-nen: #3a2a12;
  --ai: #c3a3dc; --ai-nen: #2d2238; --tl: #a3adbd; --tl-nen: #232b39; color-scheme: dark; }} }}
:root[data-theme="dark"] {{
  --nen: #10151f; --mat: #171e2b; --mat-2: #1f2838; --chu: #e4e8f0; --chu-nhat: #9ba6b8; --vien: #2b3547;
  --navy: #a9c1f0; --tot: #7fd19f; --nguy: #f08f86;
  --gd: #8fb0ec; --gd-nen: #1c2a45; --be: #86c98f; --be-nen: #18301e; --db: #f0b45c; --db-nen: #3a2a12;
  --ai: #c3a3dc; --ai-nen: #2d2238; --tl: #a3adbd; --tl-nen: #232b39; color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--nen); color: var(--chu); font-family: var(--f-chu); font-size: 15.5px; line-height: 1.65; }}
.t-gd {{ --mau: var(--gd); --mau-nen: var(--gd-nen); }} .t-be {{ --mau: var(--be); --mau-nen: var(--be-nen); }}
.t-db {{ --mau: var(--db); --mau-nen: var(--db-nen); }} .t-ai {{ --mau: var(--ai); --mau-nen: var(--ai-nen); }}
.t-tl {{ --mau: var(--tl); --mau-nen: var(--tl-nen); }}
a {{ color: var(--navy); text-underline-offset: 2px; }}
a:focus-visible, input:focus-visible, summary:focus-visible {{ outline: 2px solid var(--navy); outline-offset: 2px; border-radius: 3px; }}
code {{ font-family: var(--f-ma); font-size: .85em; background: var(--mat-2); padding: .05em .35em; border-radius: 4px; overflow-wrap: anywhere; }}
h1, h2, h3, h4 {{ text-wrap: balance; line-height: 1.3; }}
.khung {{ max-width: 1180px; margin: 0 auto; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); padding-block: 28px 64px;
  display: grid; grid-template-columns: 250px minmax(0, 1fr); gap: 40px; align-items: start; }}
.ben {{ position: sticky; top: calc(env(safe-area-inset-top, 0px) + 16px); max-height: calc(100vh - 32px); overflow-y: auto; padding-right: 6px; font-size: 13.5px; }}
.ben .nhan-ben {{ font-size: 11.5px; letter-spacing: .08em; text-transform: uppercase; color: var(--chu-nhat); margin: 0 0 8px; font-weight: 600; }}
.ml, .ml ul {{ list-style: none; margin: 0; padding: 0; }}
.ml > li {{ margin-bottom: 10px; }}
.ml-tang {{ display: flex; align-items: center; gap: 8px; font-weight: 600; color: var(--chu); text-decoration: none; padding: 2px 0; }}
.ml ul {{ margin: 2px 0 0 4px; padding-left: 12px; border-left: 1px solid var(--vien); }}
.ml ul a {{ display: block; color: var(--chu-nhat); text-decoration: none; padding: 2px 0; line-height: 1.4; }}
.ml ul a:hover, .ml-tang:hover {{ color: var(--mau); }}
.cham {{ width: 9px; height: 9px; border-radius: 50%; background: var(--mau); flex: none; display: inline-block; }}
.gon {{ display: none; }}
.chinh {{ min-width: 0; max-width: 780px; }}
.dau h1 {{ font-size: clamp(1.7rem, 1.2rem + 1.8vw, 2.35rem); margin: 0 0 10px; letter-spacing: -.02em; color: var(--navy); }}
.dau .mo {{ color: var(--chu-nhat); margin: 0 0 18px; max-width: 68ch; }}
.tim {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin: 0 0 8px; }}
.tim input {{ flex: 1 1 260px; min-width: 0; font: inherit; font-size: 15px; padding: 10px 14px; border-radius: 10px; border: 1px solid var(--vien); background: var(--mat); color: var(--chu); }}
.tim .ket {{ font-size: 13px; color: var(--chu-nhat); font-variant-numeric: tabular-nums; }}
.chu-thich {{ display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 12.5px; color: var(--chu-nhat); margin: 10px 0 0; }}
.chu-thich span {{ display: inline-flex; align-items: center; gap: 6px; }}
.doc-nhanh {{ background: var(--mat); border: 1px solid var(--vien); border-radius: 14px; padding: 6px 22px 10px; margin: 26px 0 8px; }}
.doc-nhanh h3 {{ font-size: 1.05rem; margin: 20px 0 8px; color: var(--navy); }}
.doc-nhanh ol {{ padding-left: 1.3em; }} .doc-nhanh li {{ margin-bottom: 6px; }}
.tang {{ margin-top: 44px; }}
.tang > h2 {{ display: flex; align-items: center; gap: 10px; font-size: 1.45rem; margin: 0 0 4px; padding-bottom: 10px; border-bottom: 2px solid var(--mau); color: var(--chu); }}
.tang > h2 .cham {{ width: 12px; height: 12px; }}
.dem-tang {{ margin-left: auto; font-size: 12px; font-weight: 600; color: var(--mau); background: var(--mau-nen); padding: 2px 9px; border-radius: 99px; font-variant-numeric: tabular-nums; }}
.cn {{ padding: 26px 0 8px; border-bottom: 1px solid var(--vien); scroll-margin-top: 16px; }}
.cn:last-child {{ border-bottom: 0; }}
.cn h3 {{ font-size: 1.28rem; margin: 0 0 6px; letter-spacing: -.01em; }}
.cn h3 .neo {{ color: var(--chu); text-decoration: none; }}
.cn h3 .neo:hover {{ color: var(--mau); }}
.cn h4 {{ font-size: 11.5px; letter-spacing: .09em; text-transform: uppercase; color: var(--mau); margin: 18px 0 4px; font-weight: 700; }}
.cn p {{ margin: 0 0 10px; }}
.cn ul {{ margin: 0 0 10px; padding-left: 1.2em; }} .cn li {{ margin-bottom: 4px; }}
.bang {{ overflow-x: auto; margin: 6px 0 14px; border: 1px solid var(--vien); border-radius: 10px; background: var(--mat); }}
table {{ border-collapse: collapse; width: 100%; font-size: 13.8px; line-height: 1.5; }}
th, td {{ text-align: left; vertical-align: top; padding: 8px 12px; border-bottom: 1px solid var(--vien); }}
th {{ background: var(--mat-2); font-weight: 600; font-size: 12.5px; color: var(--chu-nhat); white-space: nowrap; }}
tr:last-child td {{ border-bottom: 0; }}
td:first-child {{ font-weight: 600; min-width: 9em; }}
.my {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin: 14px 0 6px; }}
.my > div {{ background: var(--mat); border: 1px solid var(--vien); border-radius: 10px; padding: 4px 16px 6px; min-width: 0; }}
.my h4 {{ margin-top: 10px; }}
.my ul {{ list-style: none; padding-left: 0; }}
.my li {{ position: relative; padding-left: 18px; }}
.my li::before {{ position: absolute; left: 0; top: 0; font-weight: 700; }}
.manh h4 {{ color: var(--tot); }} .manh li::before {{ content: "+"; color: var(--tot); }}
.yeu h4 {{ color: var(--nguy); }} .yeu li::before {{ content: "−"; color: var(--nguy); }}
.hd {{ margin: 10px 0 14px; border-left: 3px solid var(--mau); background: var(--mau-nen); border-radius: 0 10px 10px 0; padding: 10px 16px 4px; }}
.hd p {{ margin: 0 0 8px; }}
.hoi {{ font-weight: 600; }}
.nhan-hd {{ display: inline-block; min-width: 2.6em; font-size: 11px; letter-spacing: .08em; text-transform: uppercase; color: var(--mau); font-weight: 700; margin-right: 6px; }}
.khong-khop {{ color: var(--chu-nhat); padding: 24px 0; }}
.cuoi {{ margin-top: 48px; font-size: 13px; color: var(--chu-nhat); }}
@media (max-width: 980px) {{
  .khung {{ grid-template-columns: minmax(0, 1fr); gap: 0; padding-block: 20px 48px; }}
  .ben {{ display: none; }}
  .gon {{ display: block; margin: 16px 0 0; background: var(--mat); border: 1px solid var(--vien); border-radius: 12px; padding: 10px 16px; font-size: 14px; }}
  .gon summary {{ cursor: pointer; font-weight: 600; }}
  .gon .ml {{ margin-top: 10px; }}
}}
@media (prefers-reduced-motion: no-preference) {{ html {{ scroll-behavior: smooth; }} }}
</style>

<div class="khung">
  <nav class="ben" aria-label="Mục lục"><p class="nhan-ben">Theo tầng</p>{MUC_LUC}</nav>
  <main class="chinh">
    <header class="dau">
      <h1>{html.escape(tieu_de)}</h1>
      <div class="mo">{render(mo_dau)}</div>
      <div class="tim">
        <input id="tim" type="search" placeholder="Tìm công nghệ hoặc từ khoá, ví dụ: redis, rls, ocr, bao mat" aria-label="Tìm trong tài liệu">
        <span class="ket" id="ket">{so_cong_nghe} mục</span>
      </div>
      <div class="chu-thich" aria-label="Màu theo tầng">
        <span class="t-gd"><span class="cham"></span>Giao diện</span><span class="t-be"><span class="cham"></span>Backend</span>
        <span class="t-db"><span class="cham"></span>Cơ sở dữ liệu</span><span class="t-ai"><span class="cham"></span>AI</span>
        <span class="t-tl"><span class="cham"></span>Hạ tầng, kiểm thử, chung</span>
      </div>
      <details class="gon"><summary>Mục lục theo tầng</summary>{MUC_LUC}</details>
    </header>
    <section class="doc-nhanh" id="doc-nhanh">{doc_nhanh_html}</section>
    {"".join(than)}
    <p class="khong-khop" id="khong-khop" hidden>Không có mục nào khớp. Thử từ khác, hoặc xoá ô tìm.</p>
    <p class="cuoi">Sinh từ <code>docs/tech-stack.md</code> bằng <code>tools/build_tech_stack.py</code>. Phiên bản ghi theo
    <code>requirements*.txt</code>, <code>package.json</code>, <code>compose.yaml</code> của dự án.</p>
  </main>
</div>

<script>
(() => {{
  const o = document.getElementById("tim"), ket = document.getElementById("ket"), rong = document.getElementById("khong-khop");
  const bo = (s) => s.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").replace(/[đĐ]/g, "d").toLowerCase();
  const muc = [...document.querySelectorAll("section.cn")].map((el) => ({{ el, t: bo(el.textContent) }}));
  const tang = [...document.querySelectorAll("section.tang")];
  const docNhanh = document.getElementById("doc-nhanh");
  const tong = muc.length;
  o.addEventListener("input", () => {{
    const q = bo(o.value.trim());
    let n = 0;
    for (const m of muc) {{ const ok = !q || m.t.includes(q); m.el.hidden = !ok; if (ok) n++; }}
    for (const t of tang) t.hidden = !!q && !t.querySelector("section.cn:not([hidden])");
    docNhanh.hidden = !!q;
    rong.hidden = n > 0;
    ket.textContent = q ? n + " / " + tong + " mục khớp" : tong + " mục";
  }});
}})();
</script>
'''

RA.write_text(TRANG, encoding="utf-8")
print(f"{RA.relative_to(GOC)}: {so_cong_nghe} mục, {len(cac_tang) - 2} tầng, {len(TRANG) // 1024} KB")
