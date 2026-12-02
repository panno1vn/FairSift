"""Ghi tệp Excel ``.xlsx`` tối thiểu bằng ``zipfile`` — không thêm thư viện cho một chức năng xuất báo cáo.

Mỗi trang tính: một dòng tiêu đề (chữ đậm, cố định khi cuộn, có bộ lọc) và các dòng dữ liệu. Ô số ghi kiểu số (Excel
cộng / sắp xếp được), ô ``TyLe`` ghi số thập phân định dạng phần trăm, ô ngày ghi số sê-ri ngày định dạng dd/mm/yyyy,
còn lại là chuỗi (inline string — không cần bảng sharedStrings). Độ rộng cột ước theo độ dài chữ dài nhất.
"""
from __future__ import annotations

import datetime as dt
import decimal
import io
import re
import zipfile
from dataclasses import dataclass
from xml.sax.saxutils import escape

__all__ = ["TyLe", "TrangTinh", "ghi_xlsx"]

_KIEU_DAU_DE, _KIEU_PHAN_TRAM, _KIEU_NGAY = 1, 2, 3
_GOC_NGAY = dt.date(1899, 12, 30)
# Ký tự điều khiển XML 1.0 không cho phép (trừ tab, xuống dòng).
_KY_TU_CAM = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


@dataclass(frozen=True)
class TyLe:
    """Tỷ lệ 0..1, hiện dạng phần trăm trong Excel."""
    gia_tri: float


@dataclass
class TrangTinh:
    ten: str
    tieu_de: list[str]
    dong: list[list]


def _ten_cot(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _o(ref: str, v) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, TyLe):
        return f'<c r="{ref}" s="{_KIEU_PHAN_TRAM}"><v>{v.gia_tri!r}</v></c>'
    if isinstance(v, bool):
        return f'<c r="{ref}" t="b"><v>{int(v)}</v></c>'
    if isinstance(v, (int, float, decimal.Decimal)):
        return f'<c r="{ref}"><v>{v}</v></c>'
    if isinstance(v, dt.datetime):
        v = v.date()
    if isinstance(v, dt.date):
        return f'<c r="{ref}" s="{_KIEU_NGAY}"><v>{(v - _GOC_NGAY).days}</v></c>'
    chu = escape(_KY_TU_CAM.sub("", str(v)))
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{chu}</t></is></c>'


def _do_rong(v) -> int:
    if v is None:
        return 0
    if isinstance(v, (dt.date, TyLe)):
        return 10
    return len(str(v))


def _trang(t: TrangTinh) -> str:
    so_cot = len(t.tieu_de)
    rong = [max([_do_rong(t.tieu_de[c])] + [_do_rong(d[c]) for d in t.dong if c < len(d)]) for c in range(so_cot)]
    cot = "".join(f'<col min="{c + 1}" max="{c + 1}" width="{min(max(w, 6), 60) + 2}" customWidth="1"/>'
                  for c, w in enumerate(rong))
    dong = ['<row r="1">' + "".join(
        f'<c r="{_ten_cot(c)}1" s="{_KIEU_DAU_DE}" t="inlineStr"><is><t>{escape(h)}</t></is></c>'
        for c, h in enumerate(t.tieu_de)) + "</row>"]
    for i, d in enumerate(t.dong, start=2):
        dong.append(f'<row r="{i}">' + "".join(_o(f"{_ten_cot(c)}{i}", v) for c, v in enumerate(d)) + "</row>")
    cuoi = f"{_ten_cot(so_cot - 1)}{len(t.dong) + 1}"
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" '
            'state="frozen"/></sheetView></sheetViews>'
            f'<cols>{cot}</cols><sheetData>{"".join(dong)}</sheetData>'
            f'<autoFilter ref="A1:{cuoi}"/></worksheet>')


_STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
           '<numFmts count="1"><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts>'
           '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
           '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
           '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
           '<fill><patternFill patternType="solid"><fgColor rgb="FFDAE8FC"/></patternFill></fill></fills>'
           '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
           '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
           '<cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
           '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
           '<xf numFmtId="9" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
           '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
           '</styleSheet>')


def ghi_xlsx(trang: list[TrangTinh]) -> bytes:
    """Các trang tính → nội dung tệp ``.xlsx``. Tên trang cắt còn 31 ký tự, bỏ ký tự Excel cấm."""
    ten = [re.sub(r"[\[\]:*?/\\]", "", t.ten)[:31] or f"Trang {i + 1}" for i, t in enumerate(trang)]
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
                             'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                             for i in range(len(trang)))
                   + "</Types>")
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                   'officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{escape(t)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, t in enumerate(ten))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i + 1}" '
                             'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                             f'Target="worksheets/sheet{i + 1}.xml"/>' for i in range(len(trang)))
                   + f'<Relationship Id="rId{len(trang) + 1}" '
                     'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
                     'Target="styles.xml"/></Relationships>')
        z.writestr("xl/styles.xml", _STYLES)
        for i, t in enumerate(trang):
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", _trang(t))
    return b.getvalue()
