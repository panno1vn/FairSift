"""Tiện ích sinh file .drawio (mxGraph XML) cho đề tài 70.

Sinh XML không nén để mở trực tiếp bằng https://app.diagrams.net/
hoặc bằng MCP draw.io (tool list_pages / get_page / set_page).
"""
from xml.sax.saxutils import escape

# ----- Bảng màu dùng chung cho toàn bộ sơ đồ -----
C = {
    "actor":   "fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "process": "fillColor=#d5e8d4;strokeColor=#82b366;",
    "ai":      "fillColor=#e1d5e7;strokeColor=#9673a6;",
    "data":    "fillColor=#ffe6cc;strokeColor=#d79b00;",
    "decide":  "fillColor=#fff2cc;strokeColor=#d6b656;",
    "extern":  "fillColor=#f8cecc;strokeColor=#b85450;",
    "plain":   "fillColor=#ffffff;strokeColor=#666666;",
    "note":    "fillColor=#f5f5f5;strokeColor=#999999;fontColor=#333333;",
}

BASE = "rounded=1;whiteSpace=wrap;html=1;fontSize=13;arcSize=12;"
BOX = "rounded=0;whiteSpace=wrap;html=1;fontSize=13;"
TERM = "ellipse;whiteSpace=wrap;html=1;fontSize=13;"
DIAMOND = "rhombus;whiteSpace=wrap;html=1;fontSize=12;"
UC = "ellipse;whiteSpace=wrap;html=1;fontSize=12;"
ACTOR = ("shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;"
         "html=1;outlineConnect=0;fontSize=13;fontStyle=1;")
LANE_V = "swimlane;html=1;whiteSpace=wrap;startSize=40;fontSize=14;fontStyle=1;"
EDGE = ("edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;fontSize=11;"
        "jettySize=auto;orthogonalLoop=1;endArrow=blockThin;endFill=1;")
EDGE_STRAIGHT = "html=1;fontSize=11;endArrow=blockThin;endFill=1;rounded=0;"
EDGE_ER = ("edgeStyle=entityRelationEdgeStyle;fontSize=11;html=1;rounded=0;"
           "exitX=1;exitY=0.5;entryX=0;entryY=0.5;")


def esc(s):
    return escape(str(s), {'"': "&quot;"})


def node(nid, label, x, y, w, h, style=BASE, parent="1"):
    return (f'<mxCell id="{nid}" value="{esc(label)}" style="{esc(style)}" '
            f'vertex="1" parent="{parent}">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
            f'</mxCell>')


def edge(eid, src, tgt, label="", style=EDGE, parent="1", points=None,
         lpos=None, loff=None):
    """Cạnh nối hai đỉnh.

    lpos: vị trí nhãn dọc theo cạnh, -1 = sát đầu nguồn, 0 = giữa, 1 = sát đầu đích.
    loff: (dx, dy) dịch nhãn thêm bấy nhiêu điểm ảnh, dùng khi hai nhãn đè nhau.
    """
    geo = '<mxGeometry relative="1"'
    if lpos is not None:
        geo += f' x="{lpos}"'
    geo += ' as="geometry">'
    if points:
        geo += '<Array as="points">'
        geo += "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points)
        geo += "</Array>"
    if loff:
        geo += f'<mxPoint x="{loff[0]}" y="{loff[1]}" as="offset"/>'
    geo += "</mxGeometry>"
    return (f'<mxCell id="{eid}" value="{esc(label)}" style="{esc(style)}" '
            f'edge="1" parent="{parent}" source="{src}" target="{tgt}">{geo}</mxCell>')


def entity(nid, name, fields, x, y, w=250, line_h=16, head=32, color=C["plain"]):
    """Thực thể ERD: hộp chữ nhật, dòng đầu là tên thực thể."""
    body = "<br>".join(fields)
    label = f"<b>{name}</b><hr size=\"1\">{body}"
    h = head + line_h * len(fields) + 8
    style = ("rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;"
             "spacingLeft=8;spacingTop=4;fontSize=11;" + color)
    return node(nid, label, x, y, w, h, style)


def page(name, pid, cells, dx=1600, dy=1200):
    body = "".join(cells)
    return (f'  <diagram id="{pid}" name="{esc(name)}">\n'
            f'    <mxGraphModel dx="{dx}" dy="{dy}" grid="1" gridSize="10" guides="1" '
            f'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
            f'pageWidth="1169" pageHeight="826" math="0" shadow="0">\n'
            f'      <root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}</root>\n'
            f'    </mxGraphModel>\n'
            f'  </diagram>\n')


def mxfile(pages):
    return ('<mxfile host="app.diagrams.net" agent="claude-code" type="device" '
            'version="24.7.17">\n' + "".join(pages) + "</mxfile>\n")
