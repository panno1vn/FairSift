#!/usr/bin/env python3
"""Dựng cuốn báo cáo đồ án theo mẫu của giảng viên ("Mau Cuon Bao Cao Do An PT&TKHTTT.docx", nhật ký mục 38).

    python3 tools/build_do_an.py                 # docs/BaoCao_DoAn_DeTai70.md → docs/BaoCao_DoAn_DeTai70.docx
    .venv/bin/python tools/build_do_an.py --pdf  # thêm: xuất PDF bằng LibreOffice (image Docker gotenberg/gotenberg:8),
                                                 # đọc số trang của từng tiêu đề / chú thích rồi dựng lại để mục lục và
                                                 # danh sách hình, bảng có sẵn số trang; ghi kèm .pdf cạnh .docx

Định dạng chép từ mẫu: A4, lề 2,54 cm; Times New Roman 13; bìa Học viện Công nghệ Bưu chính Viễn thông (không header /
footer); tên chương (Heading 1) đậm 16 giữa, sang trang mới; mục "I." đậm 15; ý "1)" đậm 13; đoạn thân thụt 1,25 cm,
canh đều; chú thích "Hình 3.1 …" dưới hình, "Bảng 3.1 …" trên bảng, đánh số theo chương; header "Báo cáo Đồ án <môn
học>", số trang giữa ở chân trang.

Cú pháp nguồn (.md): khối ---bia … --- đầu tệp (thông tin bìa); # / ## / ### / #### là chương / mục / ý / ý nhỏ;
[[MUC_LUC]], [[DANH_SACH_HINH]], [[DANH_SACH_BANG]] là chỗ đặt mục lục và hai danh sách; hình viết
![Hình 3.1 Tên hình](đường/dẫn.png); chú thích bảng là một dòng *Bảng 3.1 Tên bảng* đặt NGAY TRƯỚC bảng.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import uuid
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_docx as bd  # noqa: E402  — dùng lại run / runs / esc / png_size / drawing / col_widths

ROOT = bd.ROOT
MD = os.path.join(ROOT, "docs", "BaoCao_DoAn_DeTai70.md")
OUT = os.path.join(ROOT, "docs", "BaoCao_DoAn_DeTai70.docx")
LOGO = os.path.join(ROOT, "assets", "mau_do_an", "logo-ptit.png")

TEXT_W = 9026                     # twips: 21 cm − 2 × 2,54 cm
IMG_W = int(15.9 * 360000)        # EMU, bề rộng vùng chữ
IMG_H = int(17.5 * 360000)        # EMU, chừa chỗ cho chú thích
STY_HINH, STY_BANG = "ChuThichHinh", "ChuThichBang"


# ---------------------------------------------------------------- đoạn văn
def p(content, style=None, align=None, before=None, after=None, line=None, ind=None, keep=False, page_break=False,
      tabs=None):
    ppr = ""
    if style:
        ppr += f'<w:pStyle w:val="{style}"/>'
    if keep:
        ppr += "<w:keepNext/>"
    if page_break:
        ppr += "<w:pageBreakBefore/>"
    if tabs:
        ppr += "<w:tabs>" + "".join(f'<w:tab w:val="{v}" w:pos="{pos}"{l}/>' for v, pos, l in tabs) + "</w:tabs>"
    if before is not None or after is not None or line is not None:
        ppr += "<w:spacing" + (f' w:before="{before}"' if before is not None else "") \
            + (f' w:after="{after}"' if after is not None else "") \
            + (f' w:line="{line}" w:lineRule="auto"' if line is not None else "") + "/>"
    if ind:
        ppr += "<w:ind " + " ".join(f'w:{k}="{v}"' for k, v in ind.items()) + "/>"
    if align:
        ppr += f'<w:jc w:val="{align}"/>'
    return f"<w:p><w:pPr>{ppr}</w:pPr>{content}</w:p>"


def r(text, size=26, bold=False, italic=False):
    return bd.run(text, size=size, bold=bold, italic=italic)


def tab():
    return "<w:r><w:tab/></w:r>"


# ---------------------------------------------------------------- bìa (như mẫu)
def doc_bia(md: str) -> tuple[dict, str]:
    m = re.match(r"\s*---bia\n(.*?)\n---\n", md, re.S)
    if not m:
        raise SystemExit("Thiếu khối ---bia … --- ở đầu tệp nguồn")
    bia = {"thanh_vien": []}
    for dong in m.group(1).splitlines():
        if ":" in dong:
            k, v = dong.split(":", 1)
            k, v = k.strip(), v.strip()
            if k == "thanh_vien":
                bia["thanh_vien"].append([x.strip() for x in v.split("|")])
            else:
                bia[k] = v
    return bia, md[m.end():]


def xuong_dong(chu, size=32):
    """Dòng bìa đậm 16; "<br>" trong giá trị là chỗ xuống dòng chủ động (tránh ngắt kiểu "THÔNG / TIN")."""
    return "<w:r><w:br/></w:r>".join(r(x.strip(), size, True) for x in chu.split("<br>"))


def trang_bia(bia: dict) -> str:
    giua = dict(align="center", after=0, line=240)
    rong = p("", **giua)
    x = [
        p(r("BỘ KHOA HỌC VÀ CÔNG NGHỆ", 32, True), **giua),
        p(r("HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG", 32, True), align="center", after=120, line=240),
        p(r("-----------------------------", 32), align="center", after=120, line=240),
        p(bd.drawing(9001, 1195070, 1194435, "Logo PTIT"), align="center", after=120, line=240),
        p("", align="center", after=120, line=240),
        p(r("BÁO CÁO", 72, True) + "<w:r><w:br/></w:r>" + r("ĐỒ ÁN MÔN HỌC", 72, True), **giua),
        rong, rong,
        p(xuong_dong(f"MÔN HỌC: {bia['mon_hoc']}"), align="center", before=120, after=0, line=240),
        p(xuong_dong(f"ĐỀ TÀI: {bia['de_tai']}"), align="center", before=120, after=0, line=240),
        rong, rong, rong, rong, rong,
        p(r("Giảng viên hướng dẫn: ", 26, True) + r(bia.get("giang_vien", ""), 26), after=120),
        p(r("Thực hiện bởi nhóm sinh viên, bao gồm:", 26, True), after=120),
    ]
    for i, tv in enumerate(bia["thanh_vien"], 1):
        o = (tv + ["", "", "", ""])[:4]
        x.append(p(r(f"{i}.", 26, True) + tab() + r(o[0]) + tab() + r(o[1]) + tab() + r(o[2]) + tab() + r(o[3]),
                   after=0, tabs=[("left", 720, ""), ("left", 3200, ""), ("left", 5200, ""), ("left", 7300, "")],
                   ind={"left": 720, "hanging": 360}))
    x += [rong, rong, rong, p(r(bia.get("noi_ngay", "TP.HCM, tháng … /20…"), 26, True), **giua)]
    return "".join(x)


# ---------------------------------------------------------------- mục lục, danh sách hình / bảng
def truong_toc(lenh: str, muc: list[tuple[str, str, str]]) -> str:
    """Trường TOC của Word, kết quả dựng sẵn (``muc``: (style, chữ, số trang)) — mở bằng Word bấm "Update field" là
    tính lại; bản dựng có --pdf đã điền đúng số trang."""
    if not muc:
        muc = [("TOC1", "(cập nhật trường để hiện danh sách)", "")]
    out = []
    for i, (sty, chu, so) in enumerate(muc):
        dau = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
               f'<w:r><w:instrText xml:space="preserve"> {bd.esc(lenh)} </w:instrText></w:r>'
               '<w:r><w:fldChar w:fldCharType="separate"/></w:r>') if i == 0 else ""
        cuoi = '<w:r><w:fldChar w:fldCharType="end"/></w:r>' if i == len(muc) - 1 else ""
        out.append(p(dau + r(chu) + tab() + r(so), style=sty,
                     tabs=[("right", TEXT_W, ' w:leader="dot"')]) .replace("</w:p>", cuoi + "</w:p>"))
    return "".join(out)


# ---------------------------------------------------------------- chữ nội dòng
def runs(text, size=26, bold=False, italic=False):
    """Như build_docx.runs nhưng đọc được mã / nghiêng nằm TRONG chữ đậm (**`ten_bang` là …**)."""
    out = []
    for tok in bd.INLINE.split(text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
            out.append(runs(tok[2:-2], size, True, italic))
        elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
            out.append(bd.run(tok[1:-1], size=size - 3, mono=True, bold=bold, color="1F3864"))
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            out.append(runs(tok[1:-1], size, bold, True))
        else:
            out.append(bd.run(tok, size=size, bold=bold, italic=italic))
    return "".join(out)


# ---------------------------------------------------------------- bảng
def be_rong_cot(rows, tong=TEXT_W):
    """Bề rộng cột: không hẹp hơn từ dài nhất của cột (để không ngắt giữa một từ hay một tên bảng), phần còn lại chia
    theo độ dài dòng trung bình."""
    n = len(rows[0])
    toi_thieu, nang = [], []
    for c in range(n):
        o = [r[c] if c < len(r) else "" for r in rows]
        dai_nhat = max((len(t.strip("`*")) for x in o for t in re.split(r"[\s<>]+|br", x) if t), default=4)
        toi_thieu.append(min(2600, 240 + 118 * dai_nhat))
        dong = [max((len(d) for d in x.split("<br>")), default=0) for x in o]
        nang.append(max(4.0, sum(dong) / len(dong)))
    if sum(toi_thieu) > tong:
        k = tong / sum(toi_thieu)
        return [int(x * k) for x in toi_thieu]
    du = tong - sum(toi_thieu)
    w = [int(t + du * x / sum(nang)) for t, x in zip(toi_thieu, nang)]
    w[-1] += tong - sum(w)
    return w


def bang(rows, ti_le=None):
    """``ti_le``: phần trăm bề rộng từng cột, khai bằng dòng <!-- cot: 26 22 14 38 --> ngay trước bảng."""
    widths = [int(TEXT_W * x / sum(ti_le)) for x in ti_le] if ti_le and len(ti_le) == len(rows[0]) else be_rong_cot(rows)
    vien = ('<w:tblBorders>' + "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
                                       for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
            + '</w:tblBorders>')
    xml = (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/>{vien}<w:tblLayout w:type="fixed"/>'
           '<w:tblCellMar><w:left w:w="100" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr>'
           '<w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + '</w:tblGrid>')
    for k, cells in enumerate(rows):
        dau = k == 0
        xml += "<w:tr>" + ('<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' if dau else '<w:trPr><w:cantSplit/></w:trPr>')
        for i, cell in enumerate(cells + [""] * (len(widths) - len(cells))):
            noi = "".join(p(runs(d, size=24, bold=dau), align="center" if dau else "left", before=60, after=60,
                            line=264) for d in (cell.split("<br>") if cell else [""]))
            nen = '<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/>' if dau else ""
            xml += f'<w:tc><w:tcPr><w:tcW w:w="{widths[i]}" w:type="dxa"/>{nen}</w:tcPr>{noi}</w:tc>'
        xml += "</w:tr>"
    return xml + "</w:tbl>"


# ---------------------------------------------------------------- thân
def dau_khoi(dong: str) -> bool:
    """Dòng mở đầu một khối mới (không gộp vào đoạn văn đang đọc)."""
    s = dong.strip()
    return bool(not s or s == "---" or s.startswith(("#", "|", "```", ">", "![", "[[", "<!--")) or re.match(r"^(-|\d+\.)\s", s)
                or re.match(r"^\*Bảng \d+\.\d+", s))


def dung_than(md: str, trang: dict[str, int]):
    dong = md.split("\n")
    out, anh, muc_luc, ds_hinh, ds_bang = [], [], [], [], []
    rid, i = 200, 0
    giu_cho = {}
    ti_le_cot = None

    def so_trang(chu):
        return str(trang.get(khoa(chu), "")) if trang else ""

    while i < len(dong):
        s = dong[i].strip()
        if not s or s == "---":
            i += 1
            continue
        mc = re.match(r"^<!--\s*cot:\s*([\d\s]+)-->$", s)
        if mc:
            ti_le_cot = [int(x) for x in mc.group(1).split()]
            i += 1
            continue
        if s in ("[[MUC_LUC]]", "[[DANH_SACH_HINH]]", "[[DANH_SACH_BANG]]"):
            giu_cho[s] = len(out)
            out.append(s)
            i += 1
            continue
        # bảng (chú thích bảng đã xuất ngay trước)
        if s.startswith("|") and i + 1 < len(dong) and re.match(r"^\|[\s:|-]+\|$", dong[i + 1].strip()):
            rows = [bd.split_row(s)]
            i += 2
            while i < len(dong) and dong[i].strip().startswith("|"):
                rows.append(bd.split_row(dong[i].strip()))
                i += 1
            out.append(bang(rows, ti_le_cot))
            ti_le_cot = None
            out.append(p("", after=60))
            continue
        if s.startswith("```"):
            i += 1
            while i < len(dong) and not dong[i].strip().startswith("```"):
                out.append(p(bd.run(dong[i] if dong[i].strip() else " ", size=20, mono=True), align="left",
                             before=0, after=0, line=240, ind={"left": 426}))
                i += 1
            i += 1
            out.append(p("", after=60))
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            cap, chu = len(m.group(1)), m.group(2).strip()
            if cap == 1:
                out.append(p(runs(chu, size=32, bold=True), style="Heading1"))
                muc_luc.append(("TOC1", chu, so_trang(chu)))
            elif cap == 2:
                so, _, ten = chu.partition(" ")
                out.append(p(r(so, 30, True) + tab() + runs(ten, size=30, bold=True), style="Heading2"))
                muc_luc.append(("TOC2", f"{so} {ten}", so_trang(chu)))
            elif cap == 3:
                so, _, ten = chu.partition(" ")
                out.append(p(r(so, 26, True) + tab() + runs(ten, size=26, bold=True), style="Heading3"))
            else:
                out.append(p(runs(chu, size=26, bold=True, italic=True), style="Heading4"))
            i += 1
            continue
        # hình: ![Hình 3.1 Tên](đường/dẫn)
        mh = re.match(r"^!\[(.+?)\]\((.+?)\)$", s)
        if mh:
            chu, duong = mh.group(1), os.path.join(ROOT, mh.group(2))
            if os.path.exists(duong):
                rid += 1
                w, h = bd.png_size(duong)
                cx = min(IMG_W, w * bd.EMU_PER_PX * 0.75)
                cy = cx * h / w
                if cy > IMG_H:
                    cx, cy = cx * IMG_H / cy, IMG_H
                anh.append((rid, duong))
                out.append(p(bd.drawing(rid, int(cx), int(cy), chu), align="center", before=120, after=0, line=240,
                             keep=True))
            else:
                out.append(p(r(f"[thiếu ảnh {mh.group(2)}]", 22, italic=True), align="center", keep=True))
            out.append(p(runs(chu, size=26), style=STY_HINH))
            ds_hinh.append(("TOC1", chu, so_trang(chu)))
            i += 1
            continue
        mb = re.match(r"^\*(Bảng \d+\.\d+.*)\*$", s)
        if mb:
            chu = mb.group(1)
            out.append(p(runs(chu, size=26), style=STY_BANG))
            ds_bang.append(("TOC1", chu, so_trang(chu)))
            i += 1
            continue
        if s.startswith(">"):
            doan = []
            while i < len(dong) and dong[i].strip().startswith(">"):
                doan.append(dong[i].strip().lstrip(">").strip())
                i += 1
            out.append(p(runs(" ".join(x for x in doan if x), size=26, italic=True),
                         align="both", before=60, after=60, line=288, ind={"left": 720, "right": 360}))
            continue
        ml = re.match(r"^(-|\d+\.)\s+(.*)$", s)
        if ml:
            # Dòng tiếp theo thụt vào là phần tiếp của cùng mục danh sách (Markdown ngắt dòng cứng).
            noi = [ml.group(2)]
            i += 1
            while i < len(dong) and dong[i].strip() and dong[i][:1] in (" ", "\t") and not dau_khoi(dong[i]):
                noi.append(dong[i].strip())
                i += 1
            dau = "-" if ml.group(1) == "-" else ml.group(1)
            noi = " ".join(noi)
            out.append(p(r(dau) + tab() + runs(noi), align="left" if "http" in noi else "both", before=40, after=40,
                         line=288, ind={"left": 993, "hanging": 284 if dau == "-" else 360}))
            continue
        # Đoạn văn: gộp các dòng liền nhau (ngắt dòng cứng trong nguồn) thành MỘT đoạn.
        noi = [s]
        i += 1
        while i < len(dong) and dong[i].strip() and not dau_khoi(dong[i]):
            noi.append(dong[i].strip())
            i += 1
        s = " ".join(noi)
        if s.startswith("*") and s.endswith("*") and not s.startswith("**"):
            out.append(p(runs(s[1:-1], italic=True), align="both", before=60,
                         after=60, line=288, ind={"firstLine": 709}))
            continue
        out.append(p(runs(s), align="both", before=60, after=60, line=288, ind={"firstLine": 709}))

    thay = {"[[MUC_LUC]]": truong_toc('TOC \\o "1-2" \\h \\z \\u', muc_luc),
            "[[DANH_SACH_HINH]]": truong_toc(f'TOC \\h \\z \\t "{STY_HINH},1"', ds_hinh),
            "[[DANH_SACH_BANG]]": truong_toc(f'TOC \\h \\z \\t "{STY_BANG},1"', ds_bang)}
    for k, vt in giu_cho.items():
        out[vt] = thay[k]
    return "".join(out), anh, {"muc_luc": muc_luc, "hinh": ds_hinh, "bang": ds_bang}


# ---------------------------------------------------------------- gói OOXML
NS = bd.NS
STYLES = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles {NS}>
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:eastAsia="Times New Roman"
 w:hAnsi="Times New Roman" w:cs="Times New Roman"/><w:sz w:val="26"/><w:szCs w:val="26"/>
 <w:lang w:val="vi-VN" w:eastAsia="vi-VN"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="200" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>
 <w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/><w:pageBreakBefore/>
 <w:spacing w:before="360" w:after="80" w:line="480" w:lineRule="auto"/><w:jc w:val="center"/><w:outlineLvl w:val="0"/></w:pPr>
 <w:rPr><w:b/><w:bCs/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/>
 <w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/><w:tabs><w:tab w:val="left" w:pos="720"/></w:tabs>
 <w:spacing w:before="240" w:after="80" w:line="276" w:lineRule="auto"/><w:ind w:left="720" w:hanging="720"/>
 <w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:bCs/><w:sz w:val="30"/><w:szCs w:val="30"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/>
 <w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/><w:tabs><w:tab w:val="left" w:pos="851"/></w:tabs>
 <w:spacing w:before="160" w:after="60" w:line="276" w:lineRule="auto"/><w:ind w:left="851" w:hanging="425"/>
 <w:outlineLvl w:val="2"/></w:pPr><w:rPr><w:b/><w:bCs/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading4"><w:name w:val="heading 4"/><w:basedOn w:val="Normal"/>
 <w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/>
 <w:spacing w:before="120" w:after="40" w:line="276" w:lineRule="auto"/><w:ind w:left="851"/><w:outlineLvl w:val="3"/></w:pPr>
 <w:rPr><w:b/><w:i/></w:rPr></w:style>
<w:style w:type="paragraph" w:customStyle="1" w:styleId="{STY_HINH}"><w:name w:val="{STY_HINH}"/><w:basedOn w:val="Normal"/>
 <w:qFormat/><w:pPr><w:spacing w:before="60" w:after="200" w:line="264" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr></w:style>
<w:style w:type="paragraph" w:customStyle="1" w:styleId="{STY_BANG}"><w:name w:val="{STY_BANG}"/><w:basedOn w:val="Normal"/>
 <w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="160" w:after="80" w:line="264" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
 <w:uiPriority w:val="39"/><w:pPr><w:spacing w:after="100"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="TOC2"><w:name w:val="toc 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
 <w:uiPriority w:val="39"/><w:pPr><w:spacing w:after="100"/><w:ind w:left="260"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/>
 <w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr><w:rPr><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/>
 <w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>
 <w:rPr><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:style>
</w:styles>'''


def header_xml(chu):
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:hdr {NS}><w:p><w:pPr><w:pStyle w:val="Header"/>'
            f'</w:pPr><w:r><w:t xml:space="preserve">{bd.esc(chu)}</w:t></w:r></w:p></w:hdr>')


FOOTER = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}><w:p><w:pPr><w:pStyle w:val="Footer"/>'
          '</w:pPr><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText>'
          '</w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r>'
          '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')
TRONG = {"hdr": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:hdr {NS}><w:p/></w:hdr>',
         "ftr": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}><w:p/></w:ftr>'}
SECT = ('<w:sectPr><w:headerReference w:type="default" r:id="rIdH1"/><w:headerReference w:type="first" r:id="rIdH0"/>'
        '<w:footerReference w:type="default" r:id="rIdF1"/><w:footerReference w:type="first" r:id="rIdF0"/>'
        '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" '
        'w:header="720" w:footer="720" w:gutter="0"/><w:pgNumType w:start="1"/><w:cols w:space="720"/><w:titlePg/>'
        '</w:sectPr>')


def dung(md_path: str, out_path: str, trang: dict[str, int] | None = None) -> dict:
    with open(md_path, encoding="utf-8") as f:
        bia, md = doc_bia(f.read())
    than, anh, ds = dung_than(md, trang or {})
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {NS}><w:body>'
           f'{trang_bia(bia)}{than}{SECT}</w:body></w:document>')
    goc = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rels = [f'<Relationship Id="rIdStyles" Type="{goc}/styles" Target="styles.xml"/>',
            f'<Relationship Id="rIdSettings" Type="{goc}/settings" Target="settings.xml"/>',
            f'<Relationship Id="rIdH1" Type="{goc}/header" Target="header1.xml"/>',
            f'<Relationship Id="rIdH0" Type="{goc}/header" Target="header0.xml"/>',
            f'<Relationship Id="rIdF1" Type="{goc}/footer" Target="footer1.xml"/>',
            f'<Relationship Id="rIdF0" Type="{goc}/footer" Target="footer0.xml"/>',
            f'<Relationship Id="rId9001" Type="{goc}/image" Target="media/logo.png"/>']
    rels += [f'<Relationship Id="rId{k}" Type="{goc}/image" Target="media/hinh{k}.png"/>' for k, _ in anh]
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
          '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
          + "".join(f'<Override PartName="/word/{x}.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                    f'wordprocessingml.{"header" if x.startswith("h") else "footer"}+xml"/>'
                    for x in ("header1", "header0", "footer1", "footer0"))
          + '</Types>')
    # Không có số trang dựng sẵn thì nhờ Word tính lại mục lục khi mở.
    settings = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:settings {NS}><w:defaultTabStop w:val="720"/>'
                + ("" if trang else '<w:updateFields w:val="true"/>') + '</w:settings>')
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://'
                   'schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.'
                   'openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                   '</Relationships>')
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", STYLES)
        z.writestr("word/settings.xml", settings)
        z.writestr("word/header1.xml", header_xml(bia.get("header", "Báo cáo Đồ án")))
        z.writestr("word/header0.xml", TRONG["hdr"])
        z.writestr("word/footer1.xml", FOOTER)
        z.writestr("word/footer0.xml", TRONG["ftr"])
        z.writestr("word/_rels/document.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships '
                   'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(rels)
                   + "</Relationships>")
        z.write(LOGO, "word/media/logo.png")
        for k, duong in anh:
            z.write(duong, f"word/media/hinh{k}.png")
    return ds


# ---------------------------------------------------------------- PDF (LibreOffice trong Docker) và số trang
def xuat_pdf(docx: str, pdf: str) -> None:
    ten = f"gotenberg-do-an-{uuid.uuid4().hex[:6]}"
    subprocess.run(["docker", "run", "-d", "--rm", "--name", ten, "-p", "127.0.0.1:3999:3000", "gotenberg/gotenberg:8"],
                   check=True, capture_output=True)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen("http://127.0.0.1:3999/health", timeout=2)
                break
            except OSError:
                time.sleep(1)
        ranh = uuid.uuid4().hex
        than = (f"--{ranh}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"bao_cao.docx\"\r\n"
                "Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document\r\n\r\n").encode()
        than += open(docx, "rb").read() + f"\r\n--{ranh}--\r\n".encode()
        yc = urllib.request.Request("http://127.0.0.1:3999/forms/libreoffice/convert", data=than, method="POST",
                                    headers={"Content-Type": f"multipart/form-data; boundary={ranh}"})
        with urllib.request.urlopen(yc, timeout=300) as kq:
            open(pdf, "wb").write(kq.read())
    finally:
        subprocess.run(["docker", "stop", ten], capture_output=True)


def khoa(chu: str) -> str:
    return re.sub(r"\s+", "", re.sub(r"[*`]", "", chu))


def doc_so_trang(pdf: str, ds: dict) -> dict[str, int]:
    """Số trang của từng tiêu đề / chú thích: tìm lần lượt theo thứ tự trong văn bản, bắt đầu SAU các trang mục lục
    (để không khớp nhầm dòng trong mục lục)."""
    import pypdfium2
    tai_lieu = pypdfium2.PdfDocument(pdf)
    trang = [re.sub(r"\s+", "", tai_lieu[k].get_textpage().get_text_range()) for k in range(len(tai_lieu))]
    bat_dau = next((k for k, t in enumerate(trang) if t.startswith("Báocáo") and "CHƯƠNGI." in t
                    and "...." not in t), 1)
    kq = {"MỤCLỤC": next((k + 1 for k, t in enumerate(trang) if "MỤCLỤC" in t), 2)}
    for loai in ("muc_luc", "hinh", "bang"):
        k = 1 if loai == "muc_luc" else bat_dau
        for _, chu, _ in ds[loai]:
            k_ = khoa(chu)
            for j in range(k, len(trang)):
                if k_[:60] in trang[j] and not re.search(re.escape(k_[:40]) + r"\.{3,}", trang[j]):
                    kq[k_] = j + 1
                    k = j
                    break
    return kq


def main() -> None:
    a = sys.argv[1:]
    pdf = "--pdf" in a
    a = [x for x in a if x != "--pdf"]
    nguon = os.path.abspath(a[0]) if a else MD
    dich = os.path.abspath(a[1]) if len(a) > 1 else (OUT if not a else os.path.splitext(nguon)[0] + ".docx")
    ds = dung(nguon, dich)
    print(f"Đã ghi {dich}: {len(ds['muc_luc'])} mục, {len(ds['hinh'])} hình, {len(ds['bang'])} bảng")
    if pdf:
        tep_pdf = os.path.splitext(dich)[0] + ".pdf"
        xuat_pdf(dich, tep_pdf)
        trang = doc_so_trang(tep_pdf, ds)
        dung(nguon, dich, trang)
        xuat_pdf(dich, tep_pdf)
        thieu = [c for loai in ds.values() for _, c, _ in loai if khoa(c) not in trang]
        print(f"Đã ghi {tep_pdf}; số trang điền vào mục lục: {len(trang)}"
              + (f"; không tìm thấy {len(thieu)}: {thieu[:5]}" if thieu else ""))


if __name__ == "__main__":
    main()
