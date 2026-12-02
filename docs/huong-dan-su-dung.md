# Hướng dẫn sử dụng — Hệ thống sàng lọc CV (bản trình diễn)

Hướng dẫn này đi qua hệ thống theo từng vai trò, dùng đúng dữ liệu đang có trong bản trình diễn (10 tin tuyển dụng, 37
ứng viên hư cấu). Làm lần lượt từ kịch bản 1 tới 10 là thấy đủ một vòng tuyển dụng: đăng tin → nhận CV → AI chấm → người
chọn → phỏng vấn → quyết định → báo cáo.

## 1. Mở hệ thống

| Trang | Địa chỉ | Dùng để |
|---|---|---|
| Web của hệ thống | http://localhost:18080 | Mọi chức năng |
| Hộp thư giả (Mailpit) | http://localhost:18025 | Xem mọi thư hệ thống gửi (xác minh, đặt mật khẩu, thư mời phỏng vấn, kết quả). Bản trình diễn không gửi thư thật ra ngoài |

Không mở được thì: bật **Docker Desktop**, chờ biểu tượng cá voi đứng yên, rồi trong thư mục dự án chạy
`docker compose up -d`. Chờ khoảng 30 giây cho các dịch vụ khởi động.

## 2. Tài khoản thử

Mật khẩu chung: **`MatKhau@123`**. Sai 5 lần liền thì tài khoản bị khoá 15 phút.

Bản trên máy chủ (`https://devbox.tail5c8292.ts.net`, mở công khai qua Tailscale Funnel) có cùng các tài khoản nhưng
**mật khẩu khác** — hỏi người quản lý máy chủ, không ghi ở đây. Hộp thư Mailpit của bản đó chỉ mở được từ máy đã đăng
nhập Tailscale của chủ máy, nên người ngoài thử "Ứng tuyển nhanh" sẽ không thấy thư đặt mật khẩu; họ dùng "Đăng ký"
(vào được ngay, không cần thư) hoặc tài khoản thử.

| Vai trò | Email | Ghi chú |
|---|---|---|
| Chuyên viên tuyển dụng | `cvtuyendung@congty.vn` | Người dùng chính: đăng tin, xem bảng xếp hạng, mời và đặt lịch phỏng vấn |
| Trưởng bộ phận CNTT | `truongbp.cntt@congty.vn` | Duyệt tin, viết phiếu phỏng vấn, ra quyết định tuyển (phòng CNTT) |
| Trưởng bộ phận Kinh doanh / Kế toán | `truongbp.kinhdoanh@congty.vn`, `truongbp.ketoan@congty.vn` | Như trên, cho phòng của mình |
| Quản trị viên | `quantri@congty.vn` | Người dùng (mời nhân viên, vai trò, khoá), phòng ban, duyệt kỹ năng đề xuất, tham số |
| Ứng viên có lịch phỏng vấn chờ xác nhận | `duc.tranminh@email.vn` | Trần Minh Đức — tin "Lập trình viên Backend (Java/Spring Boot)" |
| Ứng viên đã xác nhận lịch | `ha.pham@email.vn` | Phạm Thu Hà |
| Ứng viên đã trúng tuyển | `phuonglinh.ngo@email.vn` | Ngô Thị Phương Linh — thấy ngày nhận việc, nút "Đồng ý nhận việc" |

Đổi vai trò / đăng xuất: bấm tên người dùng ở góc phải thanh đầu trang.

## 3. Ai thấy gì

| Vai trò | Menu | Không thấy |
|---|---|---|
| Khách (chưa đăng nhập) | Việc làm | Mọi thứ khác |
| Ứng viên | Việc làm, Hồ sơ của tôi | **Điểm, thứ hạng**, tên người phỏng vấn, phiếu đánh giá |
| Chuyên viên tuyển dụng | Tin tuyển dụng, Lịch phỏng vấn, Cần kiểm tra tay, Báo cáo | Tin của phòng ngoài phạm vi được gán |
| Trưởng bộ phận | Như chuyên viên | Tin của phòng khác |
| Quản trị viên | Tin tuyển dụng, Lịch phỏng vấn, Báo cáo | — (chỉ xem, không sửa dữ liệu tuyển dụng) |

Chuông 🔔 trên thanh đầu trang (mọi vai trò đã đăng nhập) báo việc mới: lời mời phỏng vấn, ứng viên xác nhận / xin đổi
lịch, đơn chờ quyết định, kết quả. Bấm một dòng là mở đúng trang liên quan.

## 4. Các kịch bản thử

### Kịch bản 1 — Khách xem tin và ứng tuyển nhanh (không cần tài khoản)

1. Chưa đăng nhập, mở http://localhost:18080/viec-lam. Chọn một tin, ví dụ "Kỹ sư dữ liệu (Data Engineer)".
2. Kéo xuống khung **"Ứng tuyển nhanh"**: nhập họ tên, một email **bịa ra** (ví dụ `thu.nghiem1@email.vn`), chọn tệp CV
   (PDF / DOCX / ảnh, tối đa 5 MB — lấy một CV trong `E:\Design-in4-sys\5_DuLieu\cv_trinh_dien\`), tick ô đồng ý → "Gửi hồ sơ".
3. Mở **Mailpit** → thư "Xác nhận nộp hồ sơ" → bấm nút trong thư → đặt mật khẩu (ít nhất 10 ký tự).
4. Hệ thống tự đăng nhập và đưa về **Hồ sơ của tôi**: đơn mới ở "Đang xem xét". Chờ khoảng nửa phút, worker AI đọc CV và
   chấm điểm — ứng viên vẫn **không** thấy điểm, chỉ thấy kỹ năng khớp / còn thiếu.

Muốn xem hồ sơ đến từ kênh nào: mở tin bằng link có `?nguon=topcv` (ví dụ
`http://localhost:18080/viec-lam/CNTT-2026-C4B8?nguon=topcv`) rồi nộp — chuyên viên sẽ thấy nhãn "TopCV".

### Kịch bản 2 — Ứng viên xác nhận hoặc xin đổi lịch phỏng vấn

1. Đăng nhập `duc.tranminh@email.vn` → **Hồ sơ của tôi**.
2. Chọn đơn "Lập trình viên Backend (Java/Spring Boot)": thẻ buổi phỏng vấn có giờ, hình thức, địa điểm / link họp.
3. Bấm **"Xác nhận tham dự"**, hoặc **"Xin đổi lịch"** (phải ghi lý do).
4. Đăng xuất, đăng nhập `cvtuyendung@congty.vn`: chuông 🔔 có thông báo "Ứng viên xác nhận phỏng vấn" / "xin đổi lịch".

### Kịch bản 3 — Chuyên viên xem bảng xếp hạng do AI đề xuất

1. Đăng nhập `cvtuyendung@congty.vn` → **Tin tuyển dụng** → "Lập trình viên Backend (Java/Spring Boot)" → thẻ **Ứng viên**.
2. Bảng xếp hạng: **cột điểm theo công thức là cột chính** (chuyên viên điều khiển bằng trọng số), cột "Gợi ý của mô hình"
   bên cạnh chỉ để đối chiếu. Mỗi dòng có điểm 4 thành phần, kỹ năng khớp / thiếu, nhãn kênh nộp (TopCV, LinkedIn…),
   nhãn "Nhập hộ" nếu chuyên viên nhập CV thay ứng viên.
3. Bấm **"Xem hồ sơ"** ở một dòng: trang chi tiết có hai cột điểm, thanh từng thành phần kèm câu giải thích, cách khớp từng
   kỹ năng, thông tin AI đọc được, nút **"Xem CV gốc"** (mỗi lần mở được ghi nhật ký).
4. Thấy điểm vô lý thì bấm **"Báo sai kết quả"** — phản hồi được lưu làm dữ liệu cho lần huấn luyện mô hình sau.

> AI chỉ đề xuất điểm và thứ hạng. Không hồ sơ nào bị hệ thống tự loại: hồ sơ không đạt tiêu chí bắt buộc chỉ bị đánh dấu
> kèm lý do và vẫn nằm trong danh sách.

### Kịch bản 4 — Chuyên viên mời phỏng vấn và đặt lịch

1. Ở bảng xếp hạng, bấm **"Mời phỏng vấn"** ở một hồ sơ đang "Đã chấm điểm" (hoặc tick nhiều hồ sơ rồi bấm nút ở cuối bảng).
2. Mở **"Xem hồ sơ"** của người đó → khung **Phỏng vấn** ở cuối trang → **"Đặt lịch phỏng vấn"**.
3. Chọn giờ (**giờ Việt Nam, phải ở tương lai**), thời lượng, hình thức (trực tiếp → nhập địa điểm; trực tuyến → nhập
   link họp), tick người phỏng vấn (ví dụ thêm "Lê Minh Trưởng"), lời nhắn cho ứng viên. Để nguyên ô **"Gửi thư mời ngay"**
   → **"Đặt lịch"**.
4. Mở **Mailpit**: có thư "Mời phỏng vấn" gửi ứng viên và thư "Phân công phỏng vấn" gửi từng người phỏng vấn, mỗi thư
   kèm tệp **`.ics`** (mở tệp này là thêm được vào lịch Outlook / Google).
5. Thử chọn **trùng giờ** với một buổi khác của cùng người phỏng vấn → hệ thống báo tên người bị trùng, không cho đặt.

Đổi giờ: bấm **"Đổi giờ / địa điểm"** trên thẻ buổi phỏng vấn → lưu với ô "Gửi thư mời" → ứng viên nhận thư "Lịch phỏng
vấn mới", tệp `.ics` mới thay sự kiện cũ. Huỷ: **"Huỷ buổi phỏng vấn"** → ứng viên và người phỏng vấn nhận thư huỷ.

### Kịch bản 5 — Trưởng bộ phận viết phiếu và ra quyết định tuyển dụng

Bản trình diễn đã có sẵn buổi phỏng vấn đã diễn ra (phiếu chỉ viết được **sau** giờ phỏng vấn, nên buổi vừa đặt ở kịch bản 4
chưa viết phiếu được).

1. Đăng nhập `truongbp.cntt@congty.vn` → **Lịch phỏng vấn**: danh sách theo ngày, ô "Chỉ buổi tôi là người phỏng vấn".
2. Bấm **"Nguyễn Hoàng Long"** (đơn "Lập trình viên Backend", đã phỏng vấn xong, có hai phiếu).
3. Ở khung Phỏng vấn, bấm **"Ra quyết định tuyển dụng"**: hộp thoại hiện đủ phiếu đánh giá của hai người phỏng vấn. Chọn
   Trúng tuyển / Không trúng tuyển, ghi lý do (ít nhất 10 ký tự — nội bộ, ứng viên không thấy), mức lương đề xuất và ngày
   nhận việc nếu trúng tuyển. Ô **"Gửi thư báo kết quả"**: bỏ chọn nếu muốn báo sau → **"Ra quyết định"**.
4. Mở Mailpit xem thư kết quả (chỉ có khi đã chọn gửi). Thư không có điểm, lý do hay thứ hạng.
5. Đăng nhập ứng viên trúng tuyển (`phuonglinh.ngo@email.vn`) → Hồ sơ của tôi: thấy ngày dự kiến nhận việc, nút
   **"Đồng ý nhận việc"** / "Từ chối nhận việc".

### Kịch bản 6 — Chuyên viên tạo tin, trưởng bộ phận duyệt

1. `cvtuyendung@congty.vn` → **Tin tuyển dụng** → **"+ Tạo tin mới"**: tiêu đề, phòng ban, mô tả, lương, hạn nộp →
   **"Lưu nháp và khai tiêu chí ›"** (tin ở trạng thái Nháp).
2. Thẻ **Tiêu chí**: thêm kỹ năng (chọn từ danh mục 564 kỹ năng), kinh nghiệm (số năm), học vấn (bậc), ngoại ngữ; đánh dấu
   tiêu chí **bắt buộc**; kéo thanh trượt trọng số 4 nhóm — **tổng phải đúng 100%** thì mới lưu được.
3. Bấm **"Gửi trưởng bộ phận duyệt"**.
4. Đăng nhập `truongbp.cntt@congty.vn` → mở tin vừa gửi (hoặc tin có sẵn "Thực tập sinh Lập trình Backend (Python)" đang
   Chờ duyệt) → **"✓ Duyệt và đăng tin"** hoặc **"Từ chối"** (phải ghi lý do).
5. Tin đã đăng: thẻ **Thông tin tin** có phần **"Đăng lên kênh khác"** — link riêng cho TopCV, LinkedIn…, nội dung tin dạng
   văn bản để dán, mã QR.

Đổi tiêu chí của tin đã có hồ sơ thì mọi hồ sơ của tin được **chấm lại** theo bộ tiêu chí mới.

### Kịch bản 7 — Nhập CV hàng loạt (CV tải về từ TopCV, VietnamWorks, email)

1. `cvtuyendung@congty.vn` → mở một tin đang đăng → thẻ **Nhập CV**.
2. Chọn kênh (ví dụ VietnamWorks), kéo thả vài CV hoặc một tệp ZIP (tối đa 50 tệp, mỗi tệp 5 MB) →
   **"Tải lên và đọc thông tin"**.
3. Chờ hệ thống đọc họ tên, email, số điện thoại; ô đọc thiếu tô đỏ — sửa ngay trên bảng.
4. Bấm **"Nhập … hồ sơ vào tin"**. Hồ sơ trùng (cùng tệp, cùng email) được gộp; hồ sơ mới thành tài khoản "chờ kích hoạt",
   ứng viên nhận thư kích hoạt (xem ở Mailpit). Hồ sơ nhập hộ được chấm như hồ sơ tự nộp, có nhãn "Nhập hộ" trên bảng xếp hạng.

### Kịch bản 8 — Hồ sơ cần kiểm tra tay

1. `cvtuyendung@congty.vn` → **Cần kiểm tra tay**: hồ sơ AI đọc không chắc (ví dụ Bùi Đức Mạnh — CV ảnh chụp).
2. Mở hồ sơ, bấm **"Xem CV gốc"** để đối chiếu. Hệ thống đọc sai hoặc thiếu (kể cả CV ảnh không đọc được chữ nào) thì bấm
   **"Sửa / bổ sung thông tin"** ở khung bên phải, sửa số năm, bậc học, kỹ năng, chứng chỉ rồi **"Lưu thông tin"** — hồ sơ tự
   về hàng đợi và được chấm lại theo thông tin đó. Đọc đúng rồi thì bấm **"Đã kiểm tra — chấm lại"**. Hồ sơ kiểu này không
   bao giờ bị loại tự động, và luôn hiện trên bảng xếp hạng kèm cờ ⚑.
3. Phía ứng viên: ở bước **"Kiểm tra thông tin trước khi nộp"**, bấm **"Sửa thông tin"** để tự sửa những gì hệ thống đọc. Bảng
   xếp hạng đánh dấu hồ sơ đó **"✎ Tự khai"**; chi tiết hồ sơ có bảng "hệ thống đọc → sau khi sửa" để chuyên viên đối chiếu.

### Kịch bản 9 — Báo cáo

1. `cvtuyendung@congty.vn` (hoặc trưởng bộ phận) → **Báo cáo**.
2. Ô tổng hợp: hồ sơ → AI chấm xong → vào phỏng vấn → phỏng vấn xong → trúng tuyển; số ngày tuyển trung bình.
3. Bảng **Phễu theo tin**, **Hiệu quả theo kênh** (TopCV, LinkedIn…: bao nhiêu hồ sơ, bao nhiêu vào phỏng vấn, trúng tuyển),
   **AI so với người** (người được mời phỏng vấn có nằm trong nhóm đầu của AI không).
4. **"Xuất CSV (Excel)"** — mở thẳng bằng Excel, không lỗi dấu tiếng Việt.

### Kịch bản 10 — Quên mật khẩu

1. Trang Đăng nhập → **"Quên mật khẩu?"** → nhập email của một tài khoản thử.
2. Mailpit → thư "Đặt mật khẩu" → đặt mật khẩu mới (đường dẫn có hạn 1 giờ, dùng một lần; đặt xong mọi phiên cũ bị đăng xuất).

Nhập email không có tài khoản thì hệ thống vẫn trả lời y như vậy — để không ai dò được email nào đã đăng ký.

### Kịch bản 11 — Quản trị viên mời nhân viên, duyệt kỹ năng đề xuất

1. `cvtuyendung@congty.vn` → mở một tin → **Tiêu chí** → gõ một kỹ năng chưa có (ví dụ "Airflow") → bấm **"+ Đề xuất thêm
   … vào danh mục"**.
2. `quantri@congty.vn` → **Kỹ năng đề xuất** → **"Duyệt thành kỹ năng mới"**, hoặc gộp vào một kỹ năng có sẵn (thành cách
   viết khác của nó), hoặc từ chối.
3. **Người dùng** → **"+ Mời nhân viên"** → họ tên, email, phòng ban, vai trò (phạm vi phòng ban, hạn nếu có) → **"Gửi thư
   mời"**. Mailpit → thư "Mời tham gia" → đặt mật khẩu → người đó vào thẳng màn hình nội bộ.
4. **Tham số**: sửa ngưỡng độ tin cậy, ngưỡng tô màu điểm, số tháng lưu hồ sơ; các tham số cố định hiện kèm lý do.
5. Trên danh sách: **Vai trò** để đổi (người đó bị đăng xuất, đăng nhập lại thấy vai trò mới), **Khoá** / **Mở khoá**,
   **Gửi lại thư mời** / **Gửi thư đặt mật khẩu**.

## 5. Những điều hệ thống cố ý không làm

| Có thể bạn nghĩ là lỗi | Thật ra là thiết kế |
|---|---|
| Ứng viên không thấy điểm hay thứ hạng | Điểm là đề xuất cho chuyên viên, không phải kết quả gửi ứng viên |
| Không có nút "Loại hàng loạt" | Loại phải làm từng hồ sơ, có xác nhận — AI không tự loại, người cũng không loại theo danh sách máy xếp |
| Chuyên viên không có nút "Trúng tuyển" | Trúng tuyển chỉ qua "Ra quyết định tuyển dụng" của trưởng bộ phận, có lý do |
| Chuyên viên không loại được người đã phỏng vấn | Kết quả sau phỏng vấn (trúng hay không trúng tuyển) chỉ qua quyết định của trưởng bộ phận (migration 0019); chuyên viên chỉ loại được ở vòng hồ sơ |
| Đổi trạng thái sang "Không trúng tuyển" không tự gửi thư | Thư kết quả chỉ gửi khi người bấm chọn ô "Gửi thư báo kết quả" |
| Không viết được phiếu cho buổi vừa đặt | Phiếu chỉ viết sau giờ phỏng vấn; "Đã phỏng vấn xong" cần ít nhất một phiếu |
| Nút "Đã phỏng vấn xong" của đơn chưa hiện | Chỉ hiện khi đơn có buổi phỏng vấn đã xong |
| Quản trị viên không tự gỡ quyền hay tự khoá được mình | Luôn phải còn một quản trị viên; nhờ quản trị viên khác làm |
| Không gán được vai trò nội bộ cho tài khoản ứng viên | Nhân viên muốn ứng tuyển dùng tài khoản ứng viên riêng |
| Sửa thông tin hệ thống đọc mà bản cũ vẫn còn trong database | Bản sửa lưu thành bản mới; bản hệ thống đọc giữ lại để so ai sửa gì, và làm nhãn cho lần huấn luyện sau |
| Ứng viên không sửa được thông tin CV của đơn đã vào phỏng vấn | Đơn đó đã được xét trên thông tin lúc ấy; muốn đổi thì tải CV mới |
| Không sửa được giờ của buổi đã gửi thư mời ngay trên thẻ | Phải bấm "Đổi giờ / địa điểm" để hệ thống gửi lại thư (tệp `.ics` mới) |

## 6. Làm mới dữ liệu trình diễn

Thử xong muốn quay về dữ liệu ban đầu: trong thư mục dự án chạy `tools/trinh_dien/chay.sh --dung-lai` (khoảng 5 phút).
Lệnh này **xoá toàn bộ** database và tệp CV của bản Docker trình diễn rồi nạp lại 10 tin, 37 ứng viên qua API — chỉ dùng
cho bản trình diễn, không bao giờ dùng trên hệ thống có dữ liệu thật.
