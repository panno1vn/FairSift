# Backend — hệ thống sàng lọc CV

FastAPI + SQLAlchemy Core (psycopg 3) trên lược đồ `db/`. Hai tiến trình dùng chung package `sang_loc`:

| Tiến trình | Lệnh | Việc |
|---|---|---|
| API | `uvicorn sang_loc.api.ung_dung:app` | Xác thực, tin tuyển dụng, tiêu chí, CV, đơn, bảng xếp hạng; trang việc làm công khai; nhập CV hàng loạt; lịch phỏng vấn, phiếu đánh giá, quyết định; thông báo; báo cáo (CSV) |
| Worker AI | `python -m sang_loc.worker` | Đọc hộp thư tuyển dụng nếu đặt `SANG_LOC_IMAP_HOST` (mỗi 2 phút; thư có mã tin trong tiêu đề → lô nhập nguồn email, `worker/doc_hop_thu.py`) → đọc liên hệ cho lô nhập CV → bóc tách CV → trích xuất → chấm hai nguồn → xếp hạng; mỗi 24 giờ dọn hồ sơ hết hạn lưu (ẩn danh, bỏ qua dòng lô nhập quá hạn), mỗi 10 phút xoá tệp CV đã ẩn danh và tệp lô nhập hết hạn giữ (`worker/don_dep.py`) |
| Gửi thư | `python -m sang_loc.gui_thu` | Xếp thư nhắc phỏng vấn (còn 1 – 24 giờ), gửi thư từ hàng đợi `core.thu_cho_gui` qua SMTP (role `dis_gui_thu`); chưa đặt `SANG_LOC_SMTP_HOST` thì không gửi |
| Quản lý | `python -m sang_loc.quan_ly dang-ky-mo-hinh <gói>` | Đăng ký / bật gói mô hình (job triển khai) |

Triển khai: `docs/huong-dan-trien-khai.md`. Kế hoạch và lý do thiết kế: `docs/ke-hoach-backend.md`,
nhật ký mục 29.

## Cấu trúc

```
sang_loc/
  cau_hinh.py      biến môi trường SANG_LOC_* (production từ chối cấu hình yếu)
  csdl.py          ĐƯỜNG DUY NHẤT mở kết nối: giao_dich(role, nguoi_dung_id) = SET LOCAL ROLE + set_config
  bao_mat.py       argon2id / bcrypt, JWT 15 phút, refresh token chỉ lưu SHA-256
  trang_thai.py    mũi tên Hình 10, 11 theo role (đơn, tin, lịch phỏng vấn) — trigger database lặp lại đúng bảng này
  luu_tru.py       tệp CV trên đĩa (khoá cv/<uuid>.<đuôi>)
  xlsx.py          ghi .xlsx tối thiểu bằng zipfile (báo cáo Excel, không thêm thư viện)
  api/             router FastAPI; phu_thuoc.Csdl(...) mở giao dịch (scope="function")
                   phong_van (lịch, phiếu, quyết định), thong_bao (chuông), bao_cao (phễu, kênh, AI so với người, CSV),
                   quan_tri (người dùng, phòng ban, kỹ năng đề xuất, danh mục kỹ năng / từ đồng nghĩa / nhóm, tham số —
                   thao tác tài khoản qua hàm SECURITY DEFINER); xac_thuc còn có POST /xac-thuc/xoa-du-lieu (ứng viên tự xoá)
                   sso: đăng nhập một lần cho nhân viên (OpenID Connect, Google / Entra; /xac-thuc/sso/bat-dau → callback)
  ai/              trich_xuat, che_danh_tinh (chép nguyên văn bộ thử), dac_trung, ngu_nghia (e5),
                   mo_hinh (gói LightGBM), doc_van_ban (PDF / DOCX / Tesseract),
                   lien_he (họ tên / email / SĐT cho lô nhập — KHÔNG thuộc bản chép, không đi vào bước chấm)
  worker/          doc_hop_thu (IMAP → lô nhập), doc_lien_he (lô nhập), boc_tach, cham_diem, tai_nguyen, __main__ (vòng lặp)
  gui_thu/         hàng đợi thư → SMTP; mau.py: mẫu thư (văn bản + HTML, thư mời / huỷ phỏng vấn kèm .ics);
                   mã trong đường dẫn sinh lúc gửi
mo_hinh/cham-diem-v3/   mo_hinh.txt + meta.json (scripts/dong_goi_mo_hinh.py)
tests/
```

## Chạy trên máy phát triển

```bash
# từ gốc repo
.venv/bin/pip install -r backend/requirements-dev.txt --extra-index-url https://download.pytorch.org/whl/cpu
DB=sang_loc_cv_thu ./db/install.sh --lam-lai --co-du-lieu-mau      # database thử riêng
cd backend
SANG_LOC_CSDL_URL=postgresql+psycopg://dis_app:doi_mat_khau_nay_khi_trien_khai@127.0.0.1/sang_loc_cv_thu \
SANG_LOC_COOKIE_AN_TOAN=false SANG_LOC_LOG_JSON=false SANG_LOC_THU_MUC_TEP=/tmp/sang_loc_tep \
  ../.venv/bin/uvicorn sang_loc.api.ung_dung:app --reload            # http://127.0.0.1:8000/api/docs
```

Mọi endpoint nằm dưới `/api` (`app` bọc `ung_dung_api`, cùng tiền tố với Caddy và giao diện). Phép thử
gọi thẳng `ung_dung_api` nên đường dẫn trong phép thử không có `/api`. Giao diện trỏ vào bản chạy tay:
`cd frontend && SANG_LOC_API=http://127.0.0.1:8000 npm run dev`.

## Phép thử

```bash
cd backend && /đường/dẫn/tuyệt/đối/.venv/bin/python -m pytest -q     # database sang_loc_cv_thu
```

| Tệp | Kiểm gì |
|---|---|
| `test_csdl.py` | role / danh tính không rò sang request sau trên cùng kết nối pool |
| `test_xac_thuc.py` | đăng nhập, phiên xoay vòng, token dùng lại, khoá sau 5 lần sai |
| `test_luong_nghiep_vu.py` | một vòng nghiệp vụ qua API; commit hỏng thì không trả 200 |
| `test_worker.py` | CV đi hết luồng ra hai dòng điểm; đổi tiêu chí thì chấm lại; CV ảnh không OCR được → kiểm tra tay |
| `test_trang_thai.py` | 440 cặp (role, từ, đến): bảng Python và trigger database cho phép đúng cùng tập mũi tên của đơn |
| `test_hieu_nang.py` | bảng xếp hạng 1.000 hồ sơ dưới RLS < 2 giây (chỉ chạy khi `SANG_LOC_THU_HIEU_NANG=1`) |
| `test_khop_huan_luyen.py` | bộ trích, hàm che, 21 đặc trưng trùng bản huấn luyện trên toàn bộ dữ liệu tổng hợp (~2 phút; cần `data/thu_local`) |
| `test_cong_khai.py` | khách xem tin đang đăng không cần token; đơn ghi nguồn từ link `?nguon=`; nhãn nguồn của API khớp `ENUM` database |
| `test_nhap_cv.py` | lô nhập → tải từng tệp → worker đọc liên hệ → xác nhận (gộp cùng email, dòng thiếu email báo lỗi riêng) → tài khoản chờ kích hoạt không đăng nhập được → worker chấm, bảng xếp hạng đánh dấu "nhập hộ"; bộ đọc họ tên; dòng quá hạn chưa xác nhận tự bỏ qua, tệp bị xoá |
| `test_thu.py` | mẫu thư; xác minh email; quên mật khẩu (không lộ email, thu hồi phiên cũ); ứng tuyển nhanh (email đã có không tạo gì, đơn chỉ có khi bấm đường dẫn, giới hạn 5 lần / giờ); kích hoạt hồ sơ nhập hộ cần đồng ý; thư kết quả chỉ khi chọn gửi; gửi lỗi thì thử lại rồi `loi` — SMTP thay bằng hộp thư giả |
| `test_doc_van_ban.py` | PDF tiếng Việt xuất từ trình duyệt / Canva đọc ra chữ liền (PDFium, không pypdf) |
| `test_sua_trich_xuat.py` | ứng viên sửa → bản mới, bản AI giữ, đơn chấm lại và đạt tiêu chí; chuyên viên bổ sung (so với bản AI gốc, người sửa đứng tên); CV hệ thống không đọc được → chuyên viên khai → được chấm; ứng viên khác / trưởng bộ phận / đơn đã phỏng vấn bị chặn; bộ trích đọc lại thì bản AI mới thắng |
| `test_quan_tri.py` | mời nhân viên → thư mời → trang đặt mật khẩu nhận ra nhân viên → đăng nhập đúng vai trò; đổi vai trò thu hồi phiên cũ; khoá / mở khoá; tài khoản ứng viên không nhận vai trò nội bộ; không tự gỡ quyền / tự khoá; phòng ban ngừng không làm phạm vi được; đề xuất kỹ năng → duyệt / gộp thành từ đồng nghĩa; sửa danh mục kỹ năng (một cách viết chỉ thuộc một kỹ năng, ngừng dùng, nhóm, nhật ký); tham số; dọn hồ sơ hết hạn xoá tệp thật |
| `test_xac_thuc.py` (thêm) | ứng viên tự xoá dữ liệu: mật khẩu + XOA, còn đơn chưa khép thì 409, xong thì ẩn danh, nhật ký không còn email, worker xoá tệp |
| `test_hop_thu.py` | tách thư (mã tin trong / ngoài ngoặc, bỏ logo chữ ký, tệp trùng, tệp không phải CV); hộp thư giả thay IMAP: thư có mã → lô nguồn email đứng tên người tạo tin + thông báo, thư thiếu mã / mã lạ / không có CV → thư mục không nhập, thư gửi lại không sinh lô mới, tệp trùng bị xoá khỏi kho; worker đọc liên hệ rồi xác nhận như lô tải lên; thư lỗi 3 lượt liền thì chuyển đi |
| `test_sso.py` | đăng nhập một lần với nhà cung cấp OpenID giả: tắt khi chưa cấu hình; PKCE, redirect_uri, phiên chuyên viên sau làm mới; từ chối tài khoản ứng viên / email lạ / email chưa xác minh / nonce, aud, iss sai / token hết hạn / state giả / người dùng huỷ / ngoài tên miền / tài khoản bị khoá; cookie trạng thái dùng một lần; không chuyển hướng ra ngoài |
| `test_phong_van.py` | 126 cặp (role, từ, đến) của lịch: bảng Python = trigger; đặt lịch → thư mời có .ics → ứng viên xin đổi → xếp lại (SEQUENCE 2) → xác nhận → phiếu (chỉ sau giờ) → xong → quyết định của trưởng bộ phận (điểm do database chụp, phiếu khoá) → ứng viên đồng ý nhận việc, không thấy điểm; trùng giờ báo tên người; huỷ trả giờ, gửi thư huỷ, đặt lại được vòng; báo cáo + CSV; dự phòng → ứng viên không thấy → chốt thành trúng tuyển; phễu đếm dự phòng; Excel `.xlsx` hai trang tính |

## Bốn quy tắc dễ quên

1. **Không mở kết nối ngoài `csdl.giao_dich`.** Endpoint lấy giao dịch qua `Csdl(ROLE…)`; endpoint không cần
   đăng nhập (`api/cong_khai.py`) dùng `CsdlKhach()` — role `dis_khach`, chỉ đọc được `v_tin_cong_khai`,
   `v_tieu_chi_cong_khai`. Đọc hồ sơ để chấm điểm chỉ qua `ho_so.v_ho_so_khuyet_danh` / `dac_trung_xep_hang()`
   (CLAUDE.md).
2. **Code AI phải khớp lúc huấn luyện.** `ai/trich_xuat.py`, `ai/che_danh_tinh.py`, `ai/dac_trung.py`
   là bản chép của `tools/du_lieu_local/b5_trich_xuat.py`, `b8_ocr.py`, `b7_huan_luyen.dac_trung`. Sửa
   một bên thì sửa cả bên kia và chạy `test_khop_huan_luyen.py`; huấn luyện lại thì đóng gói lại bằng
   `scripts/dong_goi_mo_hinh.py`.
3. **Sửa thông tin trích xuất chỉ qua `ho_so.sua_trich_xuat`** (``PUT /ho-so-cv/{id}/trich-xuat``): hàm tạo bản mới,
   không ghi đè bản AI, đưa đơn đã chấm về chấm lại. Không cấp lại quyền ghi thẳng bảng trích xuất cho role nào.
4. **Chuyển trạng thái** sửa ở cả `trang_thai.py` lẫn trigger trong `db/ddl/10_ham_trigger.sql` (mục 9)
   — `test_trang_thai.py` (đơn) và `test_phong_van.py` (lịch) bắt chỗ lệch. Thư mời / huỷ phỏng vấn và thông báo do
   trigger `bao_tin_lich` xếp theo mũi tên lịch — endpoint không tự xếp thư.
