# Giao diện web — hệ thống sàng lọc CV

React 19 + TypeScript + Vite, react-router, @tanstack/react-query. CSS tự viết (`src/styles.css`) theo
các phác thảo Hình 8, 14 – 17 của báo cáo; màu lấy từ bảng màu chung của sơ đồ.

## Chạy trên máy phát triển

```bash
cd frontend
npm ci
npm run dev            # http://localhost:5173 — /api chuyển sang backend
```

Mặc định `/api` chuyển tới bản Docker (`http://127.0.0.1:18090`, biến `CONG_API` trong `.env`). Chạy
uvicorn tay (`backend/README.md`) thì: `SANG_LOC_API=http://127.0.0.1:8000 npm run dev`.

| Lệnh | Việc |
|---|---|
| `npm run kiem-kieu` | kiểm kiểu TypeScript |
| `npm test` | phép thử (Vitest): chia trọng số, nhãn trạng thái, làm mới phiên, quay lại trang sau đăng nhập, giờ phỏng vấn |
| `npm run build` | kiểm kiểu rồi build ra `dist/` |
| `e2e/chay.sh` | kịch bản đầu-cuối bằng trình duyệt thật trên stack Docker — **có ghi dữ liệu**, chỉ chạy trên stack dev |

Triển khai: image `web` trong `deploy/Dockerfile` build thư mục này rồi để Caddy phục vụ `dist/`
(`docs/huong-dan-trien-khai.md`).

## Cấu trúc

```
src/api/client.ts      gọi API: access token chỉ trong bộ nhớ, tự làm mới một lần khi 401 (nhiều request
                       cùng hết hạn chỉ làm mới MỘT lần — refresh token xoay vòng, dùng lại là bị thu hồi)
src/api/kieu.ts        kiểu dữ liệu API trả về (tên trường giữ nguyên như backend)
src/api/truy_van.ts    truy vấn dùng chung, khoá bộ nhớ đệm, mở CV gốc
src/phien.tsx          phiên đăng nhập, đổi vai trò, đăng xuất
src/nhan.ts            nhãn trạng thái (nội bộ / ứng viên), chia trọng số nhóm cho từng tiêu chí, nhãn nguồn,
                       link theo kênh (linkKenh)
src/nguon.ts           nhớ ?nguon=topcv… trong sessionStorage từ lúc bấm link tới lúc nộp đơn
src/nhap_cv.ts         lô nhập CV: giải nén ZIP trên trình duyệt (fflate), lọc định dạng / 5 MB / 50 tệp
src/trang/DuongDanThu  ba trang mở từ thư: quên mật khẩu, đặt mật khẩu (đặt lại / kích hoạt / xác nhận ứng tuyển
                       nhanh — đăng nhập luôn), xác minh email
src/components/        khung trang, chặn trang theo vai trò (PHAM_VI), thành phần chung; SuaThongTin.tsx: form sửa thông tin
                       hệ thống đọc từ CV (ứng viên bước 2 Hình 16, chuyên viên khung phải Hình 15) + bảng so với bản AI
src/trang/noi_bo/      chuyên viên / trưởng bộ phận / quản trị (DangKenhKhac.tsx: link từng kênh, JD văn bản, QR;
                       NhapCV.tsx: thẻ "Nhập CV" — tải lô, xem / sửa họ tên email đọc được, xác nhận;
                       PhongVan.tsx: khung "Phỏng vấn" của chi tiết hồ sơ — đặt / đổi lịch, phiếu, quyết định;
                       LichPhongVan.tsx, BaoCao.tsx)
src/trang/quan_tri/    quản trị viên: NguoiDung.tsx (mời, vai trò, khoá, gửi lại thư), DanhMuc.tsx (phòng ban, kỹ năng đề xuất,
                       danh mục kỹ năng — tên chuẩn / nhóm / từ đồng nghĩa, tham số)
src/trang/ung_vien/    ứng viên; ViecLam / ChiTietViecLam mở được khi chưa đăng nhập (ChiTietViecLam có biểu mẫu
                       "ứng tuyển nhanh" cho khách); HoSoCuaToi có mục "Dữ liệu của tôi" (tự xoá tài khoản và dữ liệu)
e2e/                   kịch bản Playwright + bộ chuyển cổng
```

## Quy tắc

- **Không tự suy ra quyền chuyển trạng thái.** Nút chuyển trạng thái đơn / tin lấy từ `chuyen_duoc` mà API
  trả về (cùng bảng `backend/sang_loc/trang_thai.py` mà trigger database kiểm lại). Thêm mũi tên mới thì
  chỉ cần thêm nhãn nút ở `NUT_CHUYEN` (`src/nhan.ts`).
- **Ứng viên không thấy điểm, thứ hạng.** Nhãn phía ứng viên ở `TRANG_THAI_DON_UNG_VIEN`; có phép thử chặn
  chữ "điểm", "chấm", "kiểm tra tay" lọt vào nhãn.
- **Không tải lại bảng xếp hạng định kỳ.** Mỗi lần đọc bảng là một bản ghi `audit.lan_xem_xep_hang`; bảng chỉ
  tải lại khi số đếm `/vi-tri/{id}/thong-ke` đổi. `refetchOnWindowFocus` tắt vì cùng lý do.
- **Trang công khai.** `/viec-lam`, `/viec-lam/:ma` (theo mã tin, không theo uuid) không nằm trong `PHAM_VI`,
  gọi `/cong-khai/viec-lam…` không token. Link đăng lên TopCV, LinkedIn… là link này kèm `?nguon=`; nguồn
  phải sống qua đăng nhập / đăng ký tới `POST /don` — kịch bản đầu-cuối bước 3 đi đúng đường đó.
- **Một đích sau đăng nhập / đăng ký:** mọi chỗ điều hướng sau khi có phiên (kể cả `<Navigate>` khi `toi`
  vừa có giá trị) dùng `trangSauDangNhap(tu, …)`. Một chỗ dùng `trangChu()` là nó chạy sau và đè mất `tu`
  — đã xảy ra ở `DangKy.tsx`: người từ TopCV đăng ký xong bị đưa về danh sách việc làm.
- **Đăng nhập một lần (nhân viên):** nút trên `DangNhap.tsx` là thẻ `<a>` điều hướng cả trang tới
  `/api/xac-thuc/sso/bat-dau` (không fetch). Backend xong thì chuyển về `/dang-nhap?tu=…` (cookie refresh đã đặt, phiên
  tự làm mới khi tải trang) hoặc `/dang-nhap?sso_loi=<mã>` — câu tương ứng ở `LOI_SSO`.
- **Nhập CV: mỗi tệp một request.** ZIP giải nén ở trình duyệt, từng tệp (≤ 5 MB) tải lên riêng — vừa giới hạn 6 MB
  của Caddy, không nới proxy. Xác nhận lô gửi một lần; API trả kết quả từng dòng (dòng lỗi không làm hỏng dòng khác).
- **Thư:** không màn hình nào tự gửi thư kết quả — hộp xác nhận "không trúng tuyển / trúng tuyển" có ô "Gửi thư báo
  kết quả" (API mặc định `gui_thu: false`). Trang mở từ thư không lưu mã vào trình duyệt; `XacMinhEmail` chặn gọi hai lần
  (StrictMode) vì mã chỉ dùng được một lần.
- **Phỏng vấn:** nút của từng buổi lấy từ `chuyen_duoc` của `/don/{id}/phong-van` (bảng `CHUYEN_LICH`). Trúng tuyển
  không có nút đổi trạng thái — đi qua "Ra quyết định tuyển dụng" (`POST /don/{id}/quyet-dinh`); "Dự phòng" (0017) giữ đơn
  ở "đã phỏng vấn", nút đổi thành "Chốt quyết định dự phòng" (cùng endpoint). Giờ phỏng vấn nhập và hiện
  theo **giờ Việt Nam** (`gioPhongVan`, `sangODatetime` / `tuODatetime` trong `nhan.ts`), không theo múi giờ máy, để khớp
  thư mời. Phía ứng viên không có tên người phỏng vấn, phiếu hay điểm.
- **Thông báo:** chuông (`KhungTrang.tsx`) hỏi lại mỗi phút — rẻ, không ghi nhật ký như bảng xếp hạng.
- **Trọng số:** thanh trượt là phần trăm của nhóm; `chiaTrongSo` chia đều cho tiêu chí trong nhóm, 4 chữ số,
  phần dư dồn vào dòng đầu để tổng đúng 1,0000 (trigger `trg_tong_trong_so`).
