# Hướng dẫn dùng MCP draw.io trong project

Project đã cấu hình sẵn **MCP server chính thức của draw.io** (`@drawio/mcp`, do JGraph phát hành).
Nhờ đó có thể sinh, đọc và sửa sơ đồ trực tiếp bằng câu lệnh, rồi mở bản vẽ trên
https://app.diagrams.net/ để chỉnh tay.

## 1. Cấu hình

Cấu hình nằm ở `.mcp.json` tại thư mục gốc:

```json
{
  "mcpServers": {
    "drawio": {
      "command": "npx",
      "args": ["-y", "@drawio/mcp@latest"],
      "env": { "DRAWIO_BASE_URL": "https://app.diagrams.net/" }
    }
  }
}
```

`DRAWIO_BASE_URL` trỏ tới bản draw.io trực tuyến. Nếu trường dùng bản tự dựng thì đổi lại địa chỉ đó.

## 2. Kích hoạt

MCP server chỉ được nạp khi Claude Code khởi động. Sau khi có `.mcp.json`:

1. Thoát và mở lại Claude Code trong thư mục project.
2. Claude Code sẽ hỏi có tin tưởng MCP server trong `.mcp.json` không → chọn **Yes**.
3. Kiểm tra bằng lệnh `/mcp` — server `drawio` phải ở trạng thái *connected*.

Yêu cầu: đã cài Node.js (>= 18) và có mạng để `npx` tải gói lần đầu.

## 3. Các tool có sẵn

| Tool | Công dụng |
|---|---|
| `open_drawio_xml` | Mở nội dung XML mxGraph trong trình soạn thảo draw.io trên trình duyệt |
| `open_drawio_csv` | Mở sơ đồ sinh từ dữ liệu CSV (tiện cho sơ đồ tổ chức, danh sách) |
| `open_drawio_mermaid` | Chuyển cú pháp Mermaid thành sơ đồ draw.io có thể chỉnh sửa |
| `list_pages` | Liệt kê các trang trong một tệp `.drawio` cục bộ |
| `get_page` | Đọc XML của một trang cụ thể |
| `set_page` | Ghi đè nội dung một trang, các trang khác giữ nguyên |
| `search_shapes` | Tìm hình trong thư viện draw.io (AWS, Azure, Cisco, BPMN…) và trả về chuỗi style |

## 4. Cách dùng thường gặp

**Xem có những trang nào trong tệp sơ đồ:**

> Dùng `list_pages` trên `diagrams/he-thong-sang-loc-cv.drawio`

**Mở một trang lên app.diagrams.net để chỉnh tay:**

> Dùng `get_page` lấy trang "4. Sơ đồ thực thể – liên kết (ERD)" rồi `open_drawio_xml` để mở trong trình duyệt

**Sửa một trang bằng lệnh:**

> Thêm thực thể `KyNangUuTien` vào trang ERD của `diagrams/he-thong-sang-loc-cv.drawio`
> (Claude sẽ `get_page` → sửa XML → `set_page`, các trang khác không bị ảnh hưởng)

> **Lưu ý:** `set_page` ghi đè cả trang. Nếu đã chỉnh tay trên app.diagrams.net thì nhớ tải bản mới
> về đè lên `diagrams/he-thong-sang-loc-cv.drawio` trước, tránh mất công sửa.

## 5. Sinh lại toàn bộ sơ đồ từ mã nguồn

Ngoài MCP, project còn giữ bộ sinh sơ đồ bằng Python để dựng lại tệp `.drawio` từ đầu:

```bash
python3 tools/build_diagrams.py
```

Script đọc định nghĩa trong `tools/build_diagrams.py` (dùng chung tiện ích ở `tools/drawio_lib.py`)
và ghi đè `diagrams/he-thong-sang-loc-cv.drawio`.

Hai cách bổ trợ nhau: sửa nhanh và sửa lặt vặt thì dùng MCP; thay đổi lớn có tính hệ thống
(đổi bảng màu, thêm hàng loạt thực thể) thì sửa script rồi sinh lại.

> **Cảnh báo:** chạy `build_diagrams.py` sẽ **ghi đè** mọi chỉnh sửa tay trong tệp `.drawio`.

## 6. Xuất ảnh cho báo cáo

```bash
python3 tools/render_diagrams.py    # .drawio  ->  assets/exports/*.png
python3 tools/build_docx.py         # nhúng ảnh vào bản Word
```

`render_diagrams.py` tải viewer chính thức của draw.io (lưu cache ở `.cache/`), mở từng trang
trong Chrome ở chế độ không giao diện, chụp màn hình ở độ phân giải gấp đôi rồi tự cắt viền trắng.
Hình thu được giống hệt khi mở bản vẽ trên app.diagrams.net.

Yêu cầu: có Chrome hoặc Edge trên máy Windows (script gọi qua WSL). Muốn đổi độ nét thì sửa
biến `SCALE` trong script.

Vẫn có thể xuất tay nếu muốn: trên https://app.diagrams.net/ chọn **File → Export as → PNG…**,
lưu vào `assets/exports/` theo đúng tên `hinh-<số>-<tên>.png` rồi chạy `tools/build_docx.py`.
Hình nào thiếu ảnh thì bản Word để lại một dòng giữ chỗ.
