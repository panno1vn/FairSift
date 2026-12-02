# Kết nối cơ sở dữ liệu bằng DBeaver

## Tình hình trên máy này

PostgreSQL 18 chạy trong WSL2, lắng nghe ở `127.0.0.1:5432`. WSL2 tự chuyển tiếp
cổng này sang Windows nên DBeaver bên Windows gọi thẳng `127.0.0.1:5432` là được,
**không cần sửa `postgresql.conf` hay `pg_hba.conf`**. File `pg_hba.conf` sẵn có
dòng cho `127.0.0.1` với phương thức `scram-sha-256`.

## Bốn kết nối đã tạo sẵn

Đã thêm vào DBeaver (file cấu hình cũ được sao lưu thành
`data-sources.json.bak-<ngày giờ>` trong cùng thư mục).

| Tên kết nối | Đăng nhập bằng | Dùng để làm gì |
|---|---|---|
| Sàng lọc CV — quản trị (pan) | `pan` | Duyệt toàn bộ lược đồ. Là superuser nên **không bị RLS chặn** |
| Sàng lọc CV — chuyên viên tuyển dụng | `dis_app` | Đi đúng đường của ứng dụng, tự `SET ROLE dis_tuyen_dung` khi mở |
| Sàng lọc CV — dịch vụ AI | `dis_app` | Tự `SET ROLE dis_dich_vu_ai`, để thấy role này bị siết đến đâu |
| Sàng lọc CV — báo cáo (chỉ đọc) | `dis_bi` | Chỉ đọc, chỉ nhìn qua view tổng hợp |

Thông số chung: host `127.0.0.1`, port `5432`, database `sang_loc_cv`.

**Mật khẩu.** Lần đầu mở, DBeaver sẽ hỏi — tích *Save password* để khỏi gõ lại.

- `pan` — mật khẩu tài khoản PostgreSQL của bạn.
- `dis_app`, `dis_bi` — hiện là `doi_mat_khau_nay_khi_trien_khai`, đúng như đặt
  trong `db/ddl/00_cum_role.sql`. Đổi bất cứ lúc nào:

  ```sql
  ALTER ROLE dis_app PASSWORD 'mật_khẩu_mới';
  ```

## Lưu ý quan trọng: `dis_app` tự nó KHÔNG thấy gì

`dis_app` được khai `NOINHERIT`, và quyền chuyển vai trò được cấp bằng
`GRANT ... WITH INHERIT FALSE`. Mở kết nối `dis_app` mà chưa `SET ROLE` thì mọi
câu lệnh đều báo `permission denied` — **đây là đúng, không phải hỏng**. Hai kết
nối "chuyên viên tuyển dụng" và "dịch vụ AI" đã cài sẵn câu `SET ROLE` tương ứng
trong phần *Connection initialization → Bootstrap queries*.

Muốn thêm kết nối cho vai trò khác thì nhân bản một kết nối có sẵn rồi sửa câu
bootstrap thành `SET ROLE dis_ung_vien`, `dis_truong_bo_phan` hoặc `dis_quan_tri`.

## Còn thiếu một bước: danh tính người dùng

`SET ROLE` mới trả lời được *"vai trò nào"*. Row Level Security còn cần biết
*"người nào"*, lấy từ tham số phiên `app.nguoi_dung_id`. Chưa đặt thì phần lớn
truy vấn trả về 0 dòng — cũng là đúng, vì không có ai thì không có dữ liệu của ai.

Trong SQL Editor của kết nối quản trị, tra mã người dùng:

```sql
SELECT nguoi_dung_id, ho_ten, email, ma_vai_tro
  FROM core.v_nguoi_dung_vai_tro ORDER BY ma_vai_tro;
```

Rồi ở kết nối theo vai trò, dán mã đó vào:

```sql
SET app.nguoi_dung_id = '01a09e…';   -- mã lấy ở trên
SELECT * FROM tuyen_dung.v_bang_xep_hang;
```

Ứng dụng thật làm đúng hai bước này ở đầu mỗi request, chỉ khác là dùng
`SET LOCAL` để hết giao dịch là tự mất hiệu lực.

## Xem thử phân quyền hoạt động ra sao

Mở `db/thu_vai_tro.sql` bằng kết nối **quản trị**, chạy từng khối một
(để con trỏ vào câu lệnh rồi `Ctrl+Enter`). Script đi qua bốn vai trò và cho
thấy rõ chỗ nào bị chặn:

| Khối | Nội dung | Kết quả mong đợi |
|---|---|---|
| 1 | Ứng viên | Chỉ thấy 1 tài khoản, 1 đơn, chỉ thấy tin đang đăng |
| 2 | Chuyên viên tuyển dụng | Thấy bảng xếp hạng; câu `UPDATE` điểm **báo lỗi** |
| 3 | Dịch vụ AI | Đọc được hồ sơ khuyết danh; đọc họ tên **báo lỗi** |
| 4 | `dis_app` chưa `SET ROLE` | Mọi câu lệnh **báo lỗi**; bảng cuối cho thấy 5 membership đều `INHERIT FALSE` |

Bốn câu báo lỗi đỏ trong script là **phần kết quả**, không phải sự cố.

## Nếu DBeaver không kết nối được

1. Kiểm tra PostgreSQL còn chạy: `pg_isready` trong WSL.
2. Kiểm tra Windows thấy cổng:
   `Test-NetConnection -ComputerName 127.0.0.1 -Port 5432` trong PowerShell.
3. WSL đổi IP sau khi khởi động lại vẫn không sao, vì dùng `127.0.0.1` chứ không
   dùng IP của WSL.
4. Báo `password authentication failed` thì đặt lại:
   `ALTER ROLE dis_app PASSWORD '…';` bằng kết nối quản trị.
