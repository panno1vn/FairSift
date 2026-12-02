# Bộ dữ liệu trình diễn

Dữ liệu để trình diễn hệ thống trông như đang chạy thật: 10 tin tuyển dụng của một công ty phần mềm giả định
(CNTT, Kinh doanh, Kế toán) và 37 ứng viên **hư cấu** với CV PDF / DOCX / ảnh chụp / bản scan như ngoài đời. Mọi tên người,
tên công ty, số điện thoại đều bịa. **Không** đưa CV thật của người thật vào đây (Luật Bảo vệ dữ liệu cá nhân 2025).

```bash
tools/trinh_dien/chay.sh --dung-lai    # XOÁ database + tệp CV của stack Docker dev, dựng lại, nạp
tools/trinh_dien/chay.sh               # nạp vào stack đang chạy (database phải trống, CO_DU_LIEU_MAU=0)
tools/trinh_dien/chay.sh --dung-tep    # chỉ dựng lại tệp CV vào tep_cv/ (cần Docker, không cần stack)
.venv/bin/python tools/trinh_dien/kiem_doc.py   # cho từng CV qua đúng bộ đọc + bộ trích của worker
```

| Tệp | Nội dung |
|---|---|
| `noi_dung.py` | tài khoản nội bộ, 10 JD đầy đủ (mô tả, yêu cầu, quyền lợi, lương, tiêu chí, trọng số, trạng thái) |
| `ung_vien.py` | 37 ứng viên: lý lịch, tin nộp vào, trạng thái cuối mà người sẽ bấm tới; độ dài bám theo 174 CV thật (chỉ đo số chữ, số trang) |
| `mau_cv.py` | 5 mẫu trình bày (cổ điển, hai cột, tối giản, kiểu Canva, kiểu trang tạo CV) + DOCX tự gõ và DOCX chữ trơn tiếng Anh |
| `dung_tep.py` | dựng `tep_cv/` trong container Playwright (Chromium in PDF, chụp ảnh, giả bản chụp điện thoại) |
| `nap.py` | nạp qua API như người dùng thật — chỉ dùng thư viện chuẩn, chạy được trên máy chủ không có `.venv` |
| `kiem_doc.py` | kiểm hệ thống đọc CV đúng như người viết định nói (số năm, bậc học, chứng chỉ, kỹ năng) |

`nap.py` không ghi điểm nào: ứng viên tự đăng ký, tải CV, nộp — riêng 6 người (`NHAP_HO` trong `nap.py`) là CV
chuyên viên tải về từ TopCV / VietnamWorks / email rồi **nhập hộ** qua lô nhập, đúng màn hình "Nhập CV" (tài khoản
chờ kích hoạt, không đăng nhập được); worker đọc và chấm như với hồ sơ thật; mọi thư (xác minh email, đã nhận hồ sơ,
kích hoạt nhập hộ, kết quả, thư mời / phân công / huỷ phỏng vấn kèm `.ics`) vào Mailpit của stack dev
(`http://127.0.0.1:18025`); sau đó chuyên viên, trưởng bộ phận, ứng viên bấm chuyển trạng thái theo đúng mũi tên của
Hình 10, 11: mời phỏng vấn kèm lịch (chuyên viên chủ trì + trưởng bộ phận của phòng), ứng viên xác nhận / xin đổi lịch
/ chưa trả lời (hồ sơ nhập hộ: chuyên viên ghi nhận thay), phiếu đánh giá của hai người phỏng vấn, quyết định của
trưởng bộ phận. Buổi phỏng vấn "đã diễn ra" được đặt ở tương lai như thật rồi lùi giờ bằng SQL trước khi viết phiếu
(phiếu chỉ viết được sau giờ phỏng vấn). Bước cuối chỉ lùi mốc thời gian (ngày đăng, ngày nộp, ngày chấm, mốc vào
phỏng vấn, ngày phiếu, ngày quyết định) để trông như hệ thống đã chạy vài tuần — trang Báo cáo có số ngày tuyển thật.

Tài khoản (mật khẩu chung `MatKhau@123`): `cvtuyendung@congty.vn` (chuyên viên tuyển dụng của cả công ty), `truongbp.cntt@congty.vn`, `truongbp.kinhdoanh@congty.vn`, `truongbp.ketoan@congty.vn`,
`quantri@congty.vn`; ứng viên — email trong `ung_vien.py`, ví dụ `ha.pham@email.vn`.

## Khi viết thêm CV

Bộ trích của worker (`backend/sang_loc/ai/trich_xuat.py`) có vài điểm phải tránh, nếu không CV đẹp mà hệ
thống đọc sai:

- Khoảng năm học nằm riêng một dòng bị cộng vào kinh nghiệm → học vấn chỉ ghi "Tốt nghiệp năm …".
- "X năm kinh nghiệm" ghi rõ thì thắng cách cộng mốc thời gian → con số phải đúng với các mốc.
- Chữ "Master", "MBA", "college" bị đọc thành bậc học; ký hiệu N1 – N5 bị đọc thành JLPT.
- Kỹ năng chỉ được nhận khi trùng tên chuẩn hoặc từ đồng nghĩa trong danh mục (`db/du_lieu/tu_dien_ky_nang.sql`)
  — ví dụ phải viết "Apache Spark", "bán hàng B2B".

Viết xong chạy `kiem_doc.py`: cột "năm" phải khớp cột "(ghi)", không dòng nào báo "không nhận ra là CV".
