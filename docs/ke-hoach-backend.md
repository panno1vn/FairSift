# Kế hoạch backend (bản nháp)

> Trạng thái (2026-10-15): người dùng **chốt theo đề xuất** cả 5 mục ở phần 7 (FastAPI, hàng đợi
> PostgreSQL, chỉ làm API, có bảng bản chụp hiển thị, tạm tính cosine bằng Python), thêm yêu cầu
> "sau này deploy dễ và lên production được". Đang làm — tiến độ ở nhật ký mục 29. Code ở `backend/`.
> Viết lần đầu ngày 2026-10-13; thời gian ghi ở đây là **ước đoán, chưa đo**.

## 1. Vì sao làm backend ngay bây giờ

- Lược đồ đã sẵn sàng cho chạy song song hai cách chấm. `ket_qua_cham_diem.nguon_cham` phân biệt
  `cong_thuc` với `mo_hinh`, và bảng `phien_ban_mo_hinh` quản lý phiên bản. Vì vậy backend có thể
  chạy **công thức làm cột chính** ngay, còn mô hình thì gắn vào sau chỉ bằng cách thay tệp.
- Mỗi lần chuyên viên bấm "vào vòng phỏng vấn" hoặc "không đạt" là **một nhãn người thật**. Theo
  đường học ở mục 20 của nhật ký, thêm dữ liệu tổng hợp không còn giúp mô hình nhiều nữa. Nhãn người
  là nguồn cải thiện lớn nhất còn lại, và phải ghi đúng cách ngay từ ngày đầu chạy (xem phần 5).

## 2. Phạm vi đợt 1 (bản chạy được tối thiểu)

| Màn hình / chức năng | Vai trò | Ghi chú |
|---|---|---|
| Đăng nhập, phiên làm việc | mọi vai trò | JWT ngắn hạn + `core.phien_dang_nhap` |
| Xem tin, nộp CV (tải tệp) | ứng viên | Ứng viên không thấy điểm (Bảng 10b) |
| Tạo / sửa vị trí, tiêu chí | chuyên viên | `vi_tri_tuyen_dung`, `tieu_chi_sang_loc` |
| Bảng xếp hạng của một vị trí | chuyên viên, trưởng bộ phận | Cột chính: công thức; cột "Gợi ý của mô hình" (mục 6.5) |
| Chuyển trạng thái đơn | chuyên viên | Mọi chuyển trạng thái ngoài phần của AI đều do người bấm (`TrangThaiDon`) |
| "Báo sai kết quả" | chuyên viên | `phan_hoi_ket_qua` |
| Dịch vụ chấm nền | `dis_dich_vu_ai` | Phần 4 |

Chưa làm ở đợt 1: lịch phỏng vấn, thông báo thư, báo cáo BI, trang quản trị.

## 3. Công nghệ đề xuất

| Thành phần | Đề xuất | Lý do |
|---|---|---|
| API | Python 3 + FastAPI | Dùng lại thẳng `BoTrichXuat`, LightGBM, e5 và model SQLAlchemy trong `db/models/`, không phải viết lại bằng ngôn ngữ khác |
| Truy cập CSDL | SQLAlchemy 2 + psycopg 3 | Model đã có. Kết nối bằng `dis_app` (NOINHERIT) |
| Hàng đợi chấm | **Bảng / view trong PostgreSQL** (`v_hang_doi_boc_tach`, `SELECT … FOR UPDATE SKIP LOCKED`) | Ít thành phần hơn Redis/RabbitMQ, mà việc chấm vẫn được ghi trong giao dịch và chịu RLS. Báo cáo (Bảng 5) đang ghi Redis Queue / RabbitMQ, nên chọn cách này thì phải sửa Bảng 5 |
| Vector | pgvector (`15_pgvector_tuy_chon.sql`) | Cài cần `sudo apt install postgresql-18-pgvector`. Chưa có thì tính cosine trong Python |
| Lưu tệp CV | Thư mục cục bộ quyền 0700 ở đợt 1, kho đối tượng ở bản triển khai | |
| Giao diện | React + TypeScript (Bảng 5) | Có thể làm sau API, thử API trước bằng trang `/docs` của FastAPI |

## 4. Lớp truy cập dữ liệu

Mỗi yêu cầu HTTP là **một giao dịch**, mở đầu bằng:

```sql
SET LOCAL ROLE dis_tuyen_dung;                              -- theo vai trò trong JWT
SELECT set_config('app.nguoi_dung_id', :nguoi_dung_id, true); -- core.nguoi_dung_hien_tai() đọc giá trị này
```

- Cả hai lệnh đều có hiệu lực **trong giao dịch**. Khi trả kết nối về pool thì role và người dùng tự
  hết hiệu lực, nên hai yêu cầu dùng chung một kết nối không lẫn quyền của nhau. Cần một phép thử chứng
  minh điều này: yêu cầu A (ứng viên Hà) rồi yêu cầu B (ứng viên Nam) trên cùng một kết nối, B không
  được thấy đơn của Hà.
- Không có đường nào trong mã API chạy câu lệnh mà chưa `SET LOCAL ROLE`. Đặt việc này trong
  dependency của FastAPI và cấm mở phiên CSDL ở chỗ khác.
- Worker chấm điểm cũng kết nối bằng `dis_app`, rồi `SET LOCAL ROLE dis_dich_vu_ai`. Bước dựng đặc
  trưng **chỉ đọc qua `ho_so.v_ho_so_khuyet_danh`**, đúng như CLAUDE.md quy định. Quyền của
  `dis_dich_vu_ai` trong `12_phan_quyen.sql` đã chặn việc đọc bảng gốc.
- Mỗi lần ghi `ket_qua_cham_diem` gồm **hai dòng** (`cong_thuc`, `mo_hinh`). Mọi câu `JOIN` theo
  `la_ban_moi_nhat` phải kèm điều kiện `nguon_cham`.

## 5. Ghi quyết định của chuyên viên để làm nhãn

**Đã có:** trigger `trg_nhat_ky_don` ghi mọi lần đổi trạng thái đơn vào `audit.nhat_ky_hoat_dong`, gồm
người làm, thời điểm, dữ liệu cũ và dữ liệu mới. Nhãn "gọi phỏng vấn / không" lấy được từ đây.

**Còn thiếu: lúc quyết định, chuyên viên đã thấy gì.** Hồ sơ đứng đầu bảng được xem và được gọi nhiều
hơn chỉ vì đứng đầu (thiên lệch theo vị trí). Nếu không biết thứ hạng và cột điểm đã hiển thị, thì
nhãn người chỉ dạy mô hình bắt chước chính thứ tự cũ. Đề xuất ghi một bản chụp mỗi lần mở bảng xếp
hạng: `don_id`, thứ hạng hiển thị, cột đang sắp xếp, phiên bản mô hình, thời điểm. Đây là thay đổi
lược đồ, nên phải đi đủ quy trình trong CLAUDE.md: model → `build_sql.py` → migration → `GRANT` →
RLS → mục 6.3 / 6.4 của báo cáo → sơ đồ. **Cần chốt trước khi chạy với người dùng thật.**

## 6. Thứ tự làm và kiểm thử

| # | Việc | Kiểm bằng | Ước đoán |
|---|---|---|---|
| 1 | Khung FastAPI, cấu hình, dependency `phien_csdl(vai_tro)` | Phép thử pool ở phần 4 | 1 ngày |
| 2 | Đăng nhập, JWT, `core.phien_dang_nhap` | Đăng nhập sai / hết hạn / bị khoá | 1 ngày |
| 3 | API tin, nộp CV, lưu tệp | Ứng viên không đọc được đơn người khác (dùng lại các phép thử RLS) | 1–2 ngày |
| 4 | Worker: hàng đợi → bóc tách → `BoTrichXuat` → `thong_tin_trich_xuat` → chấm hai nguồn | Một CV mẫu đi hết luồng, ra hai dòng điểm | 2–3 ngày |
| 5 | API bảng xếp hạng, chuyển trạng thái, báo sai | Đo thời gian màn hình xếp hạng khi bật / tắt RLS (việc còn treo ở mục 9 của báo cáo) | 1–2 ngày |
| 6 | Ghi bản chụp hiển thị (phần 5), nếu được chốt | Mở bảng → có bản chụp; đổi trạng thái → khớp được với bản chụp | 1 ngày |

Tổng cộng khoảng **7–10 ngày làm**, chưa tính giao diện React.

## 7. Cần người dùng chốt

1. FastAPI (đề xuất), hay framework khác?
2. Hàng đợi trong PostgreSQL (đề xuất; phải sửa Bảng 5), hay giữ Redis / RabbitMQ như báo cáo?
3. Đợt 1 làm luôn giao diện React, hay chỉ làm API rồi trình bày qua trang `/docs`?
4. Có thêm bảng bản chụp hiển thị ở phần 5 không? Nên chốt trước khi có người dùng thật.
5. Cài pgvector (cần `sudo`), hay tạm tính cosine trong Python?
