---
name: nhat-ky
description: Ghi nhật ký công việc của dự án vào một file duy nhất docs/Nhat_ky_cong_viec.md. Dùng mỗi khi xong một việc hoặc chuyển sang việc mới (viết/sửa script, sửa lược đồ, sửa báo cáo, sơ đồ, slide, tư vấn thiết kế có quyết định), hoặc khi người dùng gõ /nhat-ky, nói "ghi lại", "cập nhật nhật ký", "lưu lại những gì đã làm".
---

# Nhật ký công việc

Một file duy nhất: `docs/Nhat_ky_cong_viec.md`. Không tạo file nhật ký khác.

## Khi nào ghi

- **Chuyển sang việc mới** → thêm một mục mới ở **cuối** file và một dòng vào bảng
  mục lục ở đầu file.
- **Vẫn là việc cũ** (sửa tiếp, chạy lại, bổ sung) → cập nhật mục đang có, không
  tạo mục trùng. Thêm dòng vào phần *Diễn biến* của mục đó.
- Câu hỏi thuần tuý (hỏi đáp, không đổi file, không chốt quyết định) thì **không** ghi.
  Tư vấn có chốt hướng làm hoặc phát hiện quan trọng thì ghi, loại `Tư vấn`.

Một "việc" là một đơn vị người dùng giao, ví dụ "bước 1: thu 50 tin tuyển dụng".
Không tách nhỏ theo từng lần sửa lỗi.

## Cách ghi

1. Đọc file (nếu chưa có thì tạo theo khung ở dưới). Lấy số mục lớn nhất, mục mới
   là số tiếp theo.
2. Lấy ngày hôm nay (`date +%F`). Chỉ ghi những gì **thật sự đã xảy ra** trong phiên:
   lệnh đã chạy, kết quả đã thấy. Chưa kiểm tra thì ghi rõ "chưa kiểm tra".
3. Viết tiếng Việt, câu ngắn. Đường dẫn file để trong backtick, kèm số dòng khi có ích.
4. Cập nhật bảng mục lục: số, ngày, tên việc, loại, trạng thái.
5. Không chép nguyên nội dung file hay output dài — tóm lại con số và kết luận.

Loại: `Script` · `Lược đồ` · `Báo cáo` · `Sơ đồ` · `Slide` · `Tư vấn` · `Cấu hình`.
Trạng thái: `Xong` · `Đang làm` · `Chờ quyết định` · `Bỏ`.

## Khung file

```markdown
# Nhật ký công việc — Đề tài 70

> File do Claude Code cập nhật qua skill `nhat-ky`. Mỗi việc một mục, mới nhất ở cuối.

## Mục lục

| # | Ngày | Việc | Loại | Trạng thái |
|---|---|---|---|---|
| 1 | 2026-09-26 | [Tên việc](#1-ten-viec) | Script | Xong |

---
```

## Khung một mục

```markdown
## 1. Tên việc

- **Ngày:** 2026-09-26 · **Loại:** Script · **Trạng thái:** Xong
- **Yêu cầu:** người dùng muốn gì, một hai câu.

### Đã làm
- ...

### File thay đổi
| File | Thay đổi |
|---|---|
| `đường/dẫn` | tạo mới / sửa gì |

### Kiểm tra
- Lệnh đã chạy và kết quả (con số, ĐẠT/CHƯA ĐẠT).

### Quyết định và lý do
- Chọn X thay vì Y vì ...

### Còn mở
- Việc chưa xong, điều cần người dùng chốt. Không có thì ghi "Không".

### Diễn biến
- 2026-09-26: tạo mục.

---
```

Neo liên kết trong mục lục theo cách GitHub sinh: chữ thường, bỏ dấu câu, khoảng
trắng thành `-` (giữ nguyên chữ có dấu tiếng Việt).
