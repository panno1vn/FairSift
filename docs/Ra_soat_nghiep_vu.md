# Rà soát nghiệp vụ — hệ thống đã làm đúng nghiệp vụ tuyển dụng chưa?

Đề tài 70 · Rà ngày 30/11/2026 · Dùng chuẩn bị buổi bảo vệ thứ Sáu 04/12/2026 · Đọc kèm `docs/Kich_ban_BaoVe.md`
(mục "Phần riêng — Nghiệp vụ").

---

## 1. Kết luận

**Nghiệp vụ cốt lõi đúng.** Quy trình 7 bước ở chương II của cuốn đồ án khớp với quy trình tuyển dụng phổ biến ở doanh
nghiệp: xác định nhu cầu → đăng tin → nhận hồ sơ → sàng lọc → phỏng vấn → quyết định → mời nhận việc. Nguyên tắc
"AI chỉ đề xuất, không tự loại ứng viên" khớp đúng chữ với Luật Trí tuệ nhân tạo 2025 (AI "không thay thế thẩm quyền và
trách nhiệm của con người"). Việc không dùng tuổi, giới tính khi chấm khớp với Bộ luật Lao động 2019 (cấm phân biệt đối xử
theo giới tính, độ tuổi).

**Nhưng có 4 chỗ cần sửa hoặc phải nói trước khi bị hỏi:**

| # | Chỗ lệch | Mức | Sửa mất / tình trạng |
|---|---|---|---|
| L1 | Báo cáo, slide 15 và giao diện vẫn dựa vào **Nghị định 13/2023**. Từ 01/01/2026 văn bản này đã được thay bằng Luật Bảo vệ dữ liệu cá nhân 2025 và Nghị định 356/2025 | Cao — dễ bị hỏi nhất | **Đã sửa 30/11** (chỉ sửa chữ) |
| L2 | Hồ sơ người **không trúng tuyển** được giữ 24 tháng, trong khi Điều 25 của luật mới đòi phải xoá, trừ khi có thoả thuận khác — và hệ thống chưa có thoả thuận rõ ràng | Cao | ~nửa ngày, có migration |
| L3 | Chuyên viên **loại ứng viên sau phỏng vấn** chỉ bằng một nút, không cần quyết định tuyển dụng. Trưởng bộ phận thì lại bị bắt đi qua quyết định | Trung bình | **Đã sửa 30/11** (migration 0019) |
| L4 | **Đóng tin** không xử lý các đơn còn mở: ứng viên chờ mãi, và dữ liệu của họ không bao giờ tới hạn xoá | Trung bình | ~1 ngày (phải thiết kế thêm mũi tên trạng thái) |

Ngoài ra còn 6 điểm nhỏ (mục 5.2) và 5 chỗ đơn giản hoá có chủ đích, không phải lỗi (mục 6).

---

## 2. Rà bằng gì

Lần rà này đối chiếu ba nguồn:

1. **Quy trình tuyển dụng phổ biến ở doanh nghiệp**, từ lúc có đề xuất tuyển dụng tới lúc người được tuyển đi làm.
2. **Pháp luật còn hiệu lực tại ngày 30/11/2026:** Bộ luật Lao động 2019; Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 và
   Nghị định 356/2025/NĐ-CP; Luật Trí tuệ nhân tạo số 134/2025/QH15. Đạo luật AI của châu Âu chỉ dùng để tham khảo.
3. **Hệ thống đang chạy**, không chỉ báo cáo: đọc trigger `tuyen_dung.kiem_tra_trang_thai_don()`, bảng mũi tên
   `backend/sang_loc/trang_thai.py`, các endpoint và giao diện. Lý do: báo cáo có thể mô tả đúng trong khi code cho làm
   khác — L3 là một ví dụ như vậy.

---

## 3. Đối chiếu từng bước với quy trình tuyển dụng thực tế

*Bảng 1. Quy trình thực tế so với hệ thống*

| Bước trong thực tế | Hệ thống làm gì | Đánh giá |
|---|---|---|
| Trưởng bộ phận đề xuất nhu cầu; ban giám đốc hoặc phòng nhân sự duyệt định biên, ngân sách | Chuyên viên tạo tin tuyển dụng, trưởng bộ phận duyệt hoặc từ chối kèm lý do | **Đơn giản hoá có chủ đích.** Gộp "phiếu đề xuất" với "tin đăng" làm một. Trưởng bộ phận vẫn là người chốt yêu cầu chuyên môn. Duyệt ngân sách thuộc hệ thống nhân sự (HRM), nằm ngoài phạm vi theo Bảng 1.1 |
| Viết mô tả công việc, tiêu chí | Tiêu chí bắt buộc / ưu tiên, trọng số tổng 100%; đổi tiêu chí thì chấm lại toàn bộ | **Khớp**, chặt hơn thực tế (tiêu chí có cấu trúc) |
| Đăng tin trên nhiều kênh | Trang việc làm công khai, mỗi kênh một link `?nguon=` riêng, mã QR | **Khớp**, đo được kênh nào hiệu quả |
| Nhận hồ sơ | Ứng viên tự nộp, ứng tuyển nhanh không cần tài khoản, nhập ZIP CV tải từ trang tuyển dụng, CV gửi tới hộp thư tuyển dụng | **Khớp** với cách doanh nghiệp thật nhận CV (TopCV, LinkedIn, email) |
| Sàng lọc hồ sơ | AI chấm và xếp thứ tự đọc; chuyên viên chọn ai vào phỏng vấn, ai bị loại | **Khớp.** Chưa bắt buộc ghi lý do khi loại (điểm nhỏ N1) |
| Phỏng vấn, có thể nhiều vòng | Lịch phỏng vấn tối đa 5 vòng, chặn trùng giờ người phỏng vấn, thư mời kèm `.ics`, ứng viên xác nhận hoặc xin đổi lịch, thư nhắc trước giờ | **Khớp** |
| Đánh giá sau phỏng vấn | Phiếu đánh giá của từng người phỏng vấn (điểm 1 – 10, nhận xét) | **Khớp** |
| Ra quyết định tuyển | Trúng tuyển / dự phòng: trưởng bộ phận ra quyết định có lý do, mức lương, ngày nhận việc; điểm được chụp lại | **Khớp** với trúng tuyển. **Lệch** với loại sau phỏng vấn (L3) |
| Mời nhận việc, ứng viên trả lời | Thư kết quả chỉ gửi khi người quyết định chọn; ứng viên đồng ý hoặc từ chối trên hệ thống | **Khớp** |
| Ứng viên từ chối → mời người dự phòng | Quyết định "dự phòng" giữ đơn ở trạng thái đã phỏng vấn, chốt sau thành trúng tuyển | **Khớp.** Mục II.I lại ghi "mời ứng viên xếp hạng kế tiếp", dễ bị hiểu là chọn theo điểm AI (N5) |
| Đóng vị trí, báo kết quả cho người còn lại | Đóng tin chỉ đổi trạng thái tin | **Lệch** (L4) |
| Thẩm tra lý lịch, ký hợp đồng, thử việc, hội nhập | Không có | **Ngoài phạm vi** (mục 6) |
| Lưu trữ / xoá hồ sơ | Ẩn danh sau 24 tháng không hoạt động; ứng viên tự xoá được | Đúng hướng, **lệch** luật mới ở trường hợp người không trúng tuyển (L2) |

---

## 4. Đối chiếu với pháp luật hiện hành

### 4.1 Dữ liệu cá nhân: Nghị định 13 đã được thay

- **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**: Quốc hội thông qua ngày 26/6/2025, có hiệu lực từ 01/01/2026.
- **Nghị định 356/2025/NĐ-CP** (ban hành 31/12/2025, hiệu lực 01/01/2026) hướng dẫn Luật này và **thay Nghị định
  13/2023/NĐ-CP**.

Luật mới có hẳn một điều cho tuyển dụng, **Điều 25 — Bảo vệ dữ liệu cá nhân trong tuyển dụng, quản lý, sử dụng người lao
động**. Khoản 1 nói về tuyển dụng:

> a) Chỉ được yêu cầu cung cấp các thông tin phục vụ cho mục đích tuyển dụng (…); thông tin chỉ dùng cho mục đích tuyển
> dụng và mục đích khác theo thoả thuận.
>
> b) Thông tin cung cấp phải được xử lý theo quy định của pháp luật và phải được sự đồng ý của người dự tuyển.
>
> c) Phải xóa, hủy thông tin đã cung cấp của người dự tuyển trong trường hợp không tuyển dụng, trừ trường hợp có thỏa
> thuận khác với người dự tuyển.

*Bảng 2. Yêu cầu của luật mới so với hệ thống*

| Yêu cầu | Căn cứ | Hệ thống | Đánh giá |
|---|---|---|---|
| Chỉ thu thông tin phục vụ tuyển dụng | Đ.25 k.1 a | Không có trường giới tính; ngày sinh không bắt buộc; AI chỉ đọc qua view đã che danh tính | **Đạt** |
| Có sự đồng ý của người dự tuyển | Đ.25 k.1 b | Bắt buộc tích ô đồng ý khi đăng ký và khi ứng tuyển nhanh. Hồ sơ nhập hộ: gửi thư báo đã nhận CV qua kênh nào, dùng vào việc gì, có chấm điểm gợi ý; tích đồng ý khi kích hoạt | **Đạt**, xem lưu ý ở L2 |
| Xoá thông tin người không trúng tuyển, trừ khi có thoả thuận khác | Đ.25 k.1 c | Giữ 24 tháng kể từ lần hoạt động cuối rồi mới ẩn danh | **Lệch** — L2 |
| Quyền được biết về việc xử lý | Đ.4 k.1 a | Câu đồng ý nêu mục đích; thư nhập hộ nêu rõ có chấm điểm | **Đạt.** Câu đồng ý khi đăng ký nên nói thêm là có chấm điểm tự động (N4) |
| Xem, sửa dữ liệu | Đ.4 k.1 c | Ứng viên xem và sửa thông tin hệ thống đọc từ CV; bản sửa lưu thành bản mới | **Đạt** |
| Yêu cầu xoá, rút lại đồng ý | Đ.4 k.1 b, d | Tự xoá trên màn hình: ẩn danh ngay, tệp CV bị xoá sau vài phút | **Đạt** |
| Yêu cầu cung cấp (bản sao) dữ liệu | Đ.4 k.1 d | Chưa có — đã ghi ở hướng mở rộng VI.III.4 | **Chưa** |
| Hạn chế xử lý, phản đối xử lý | Đ.4 k.1 d | Chỉ qua liên hệ thủ công (địa chỉ ghi trong thư) | Tạm được |
| Thông báo khi có vi phạm | Đ.23 | Là quy trình của doanh nghiệp; nhật ký chỉ ghi thêm và nhật ký mở CV giúp xác định ai đã xem gì | Hệ thống **hỗ trợ** |

### 4.2 Luật Trí tuệ nhân tạo 2025

**Luật Trí tuệ nhân tạo số 134/2025/QH15** được thông qua ngày 10/12/2025 và có hiệu lực từ 01/3/2026. Luật chia hệ thống
AI thành ba mức rủi ro: cao, trung bình và thấp (Điều 9). Danh mục hệ thống rủi ro cao do Thủ tướng quy định (Điều 13
khoản 4).

| Quy định | Hệ thống | Đánh giá |
|---|---|---|
| Đ.4 k.2: AI "phục vụ con người, không thay thế thẩm quyền và trách nhiệm của con người", phải "duy trì sự kiểm soát và khả năng can thiệp của con người" | AI chỉ có ba mũi tên trạng thái, không mũi tên nào tới "không trúng tuyển"; điều này cài bằng trigger trong cơ sở dữ liệu | **Đạt** — đây là điểm mạnh nhất để nói khi bảo vệ |
| Đ.14 k.2 b (bên triển khai hệ thống rủi ro cao): bảo đảm "khả năng can thiệp của con người" | Người sửa được thông tin AI đọc rồi chấm lại; báo sai kết quả; công thức do chuyên viên tự đặt là cột chính | **Đạt** |
| Đ.14 k.2 đ: cung cấp thông tin cho người sử dụng và người bị ảnh hưởng (chức năng, cách vận hành, cảnh báo rủi ro) | Mọi điểm có câu giải thích; dòng cảnh báo trên bảng xếp hạng; thư nhập hộ nói rõ có chấm điểm | **Đạt.** Thiếu một câu trong ô đồng ý khi đăng ký (N4) |
| Đ.10: nhà cung cấp tự phân loại rủi ro và thông báo Bộ Khoa học và Công nghệ trước khi đưa vào sử dụng | Chưa làm (bản trình diễn, không cung cấp ra thị trường) | Việc phải làm **khi triển khai thật** |

**Chưa rõ AI tuyển dụng có thuộc nhóm rủi ro cao ở Việt Nam hay không.** Phần văn bản luật đọc được (Điều 1 – 18) không
nhắc tới tuyển dụng; một bài phân tích liệt kê danh mục gồm giáo dục, y tế, ngân hàng, tố tụng, giao thông, dân tộc và tôn
giáo. Ở châu Âu thì rõ ràng: Đạo luật AI của EU (Quy định 2024/1689) xếp AI dùng để "phân tích, lọc hồ sơ ứng tuyển, đánh
giá ứng viên" vào nhóm rủi ro cao (Phụ lục III, mục 4) và đòi hỏi con người giám sát (Điều 14). Hệ thống đã được thiết kế theo mức
khắt khe đó, nên nếu sau này Việt Nam đưa tuyển dụng vào danh mục thì hệ thống vẫn đáp ứng.

### 4.3 Bộ luật Lao động 2019: không phân biệt đối xử

- **Điều 3 khoản 8** định nghĩa phân biệt đối xử trong lao động: phân biệt, loại trừ hoặc ưu tiên dựa trên chủng tộc,
  giới tính, độ tuổi, tình trạng thai sản, tình trạng hôn nhân, tôn giáo, khuyết tật… làm ảnh hưởng tới bình đẳng về cơ
  hội việc làm. Yêu cầu đặc thù của công việc thì không bị coi là phân biệt đối xử. **Điều 8** cấm hành vi này.
- **Nghị định 12/2022/NĐ-CP, Điều 8** phạt 1 – 3 triệu đồng với cá nhân, gấp đôi với tổ chức. Nghị định 283/2026/NĐ-CP có
  sửa Nghị định 12; lần rà này chưa kiểm mức phạt mới.

**Hệ thống:** tiêu chí chỉ có bốn loại (kỹ năng, kinh nghiệm, học vấn, ngoại ngữ), không có tiêu chí tuổi hay giới tính.
Họ tên, tuổi, giới tính và ảnh bị che bằng quyền cơ sở dữ liệu. Số năm kinh nghiệm thô bị bỏ vì nó tương quan với tuổi.
Trước khi cho mô hình chạy còn có cổng đo thiên lệch. → **Đạt**, và làm tốt hơn mức luật đòi hỏi.

**Kẽ hở:** phần mô tả và yêu cầu của tin là chữ gõ tự do. Chuyên viên vẫn gõ được "Nam, dưới 30 tuổi" — kiểu tin tuyển
dụng vẫn gặp ở Việt Nam — và hệ thống không cảnh báo (N3).

---

## 5. Các chỗ lệch và cách sửa

### 5.1 Bốn chỗ chính

**L1. Căn cứ pháp lý đã cũ** — *đã sửa 30/11/2026: cuốn đồ án (mục I.II.5 thêm Điều 4, Điều 25, Luật AI, Bộ luật Lao
động; tài liệu tham khảo [11], [14], [15]), tiêu đề slide 15, ô đồng ý ở ba màn hình (thêm câu "hệ thống chấm điểm để gợi ý
thứ tự xem hồ sơ, không tự loại hồ sơ nào" — tức N4), chú thích cột `ngay_xoa_tep` (0019), ghi chú trong code và tài liệu.
Giữ nguyên các migration cũ và một ghi chú nằm trong thân hàm `ho_so.nhap_cv_ho` (sửa nó phải tạo lại hàm).*

- *Hiện trạng:* cuốn đồ án ghi Nghị định 13/2023 ở 11 chỗ (mục I.II.5, Bảng 2.7, Bảng 2.8, tài liệu tham khảo [11]…).
  Tiêu đề slide 15 cũng ghi Nghị định 13. Ô đồng ý ở `frontend/src/trang/DangKy.tsx` và ghi chú trong code còn 12 chỗ.
- *Vì sao cần sửa:* bảo vệ ngày 04/12/2026, Nghị định 13 đã hết hiệu lực 11 tháng. Hội đồng hỏi "căn cứ còn hiệu lực
  không?" là mất điểm. Phần chức năng vẫn đúng, vì luật mới giữ các quyền cũ. Chỉ cần thay căn cứ và trích thêm Điều 25.
- *Sửa:* thay trích dẫn bằng "Luật Bảo vệ dữ liệu cá nhân 2025 (91/2025/QH15) và Nghị định 356/2025/NĐ-CP". Thêm Điều 25
  vào mục I.II.5. Sửa câu trong ô đồng ý rồi build lại web. Không đổi lược đồ.

**L2. Giữ hồ sơ người không trúng tuyển 24 tháng mà chưa có thoả thuận**

- *Hiện trạng:* `core.cap_nhat_han_luu()` đặt hạn lưu bằng lần hoạt động cuối cộng `luu_tru.so_thang_luu_ho_so` (24 tháng)
  cho ứng viên không còn đơn mở. Ô đồng ý chỉ ghi "hồ sơ được ẩn danh khi hết thời hạn lưu": không nói 24 tháng, không
  nói giữ lại để xét vị trí khác. Với hồ sơ nhập hộ chưa kích hoạt, thư chỉ cho cách "trả lời thư nếu không muốn công ty
  lưu hồ sơ". Đó là cho người ta từ chối, chưa phải thoả thuận.
- *Vì sao cần sửa:* Điều 25 khoản 1 điểm c — không tuyển thì phải xoá, trừ khi có **thoả thuận khác với người dự tuyển**.
  Giữ hồ sơ 24 tháng để mời ứng tuyển vị trí khác (kho ứng viên) là việc hợp pháp, nhưng phải có thoả thuận thật. Nghị
  định 356 còn siết thêm yêu cầu về sự đồng ý.
- *Sửa:*
  1. Thêm một ô đồng ý **riêng, không bắt buộc**: "Giữ hồ sơ của tôi tối đa 24 tháng để công ty mời ứng tuyển vị trí phù
     hợp khác." Lưu thành một cột trên `core.ung_vien`, kèm ngày đồng ý.
  2. Người không tích ô đó, cùng hồ sơ nhập hộ / ứng tuyển nhanh chưa kích hoạt: hạn lưu = ngày đơn cuối cùng khép + N
     ngày. N là tham số mới (để còn thời gian giải quyết khiếu nại), doanh nghiệp tự đặt cùng pháp chế. Thêm vào danh
     sách `THAM_SO` và đọc bằng `danh_muc.tham_so`.
  3. Worker dọn dữ liệu hằng ngày và hàm `core.an_danh_ung_vien` đã có sẵn, chỉ đổi cách tính hạn. Cần migration 0019,
     phép thử 32 thêm trường hợp mới, và sửa mục III.VI của cuốn đồ án.

**L3. Chuyên viên loại ứng viên sau phỏng vấn mà không qua quyết định** — *đã sửa 30/11/2026 bằng migration 0019:
bỏ mũi tên khỏi quyền chuyên viên (trigger + `trang_thai.py`), trigger đòi dòng quyết định `khong_trung_tuyen`, API trả
409 `can_quyet_dinh` khi trưởng bộ phận đổi thẳng trạng thái, giao diện nhắc chuyên viên "chờ trưởng bộ phận ra quyết
định"; phép thử 20 thêm hai ca, `test_phong_van.py` thêm một phép thử; Hình 3.2, Bảng 2.1, 2.4, 5.3, 5.5 của cuốn đồ án.*

- *Hiện trạng:* mũi tên `da_phong_van → khong_trung_tuyen` có trong quyền của chuyên viên ở cả hai nơi: `CHUYEN_DON_CHUYEN_VIEN`
  (`backend/sang_loc/trang_thai.py`) và mảng `v_chuyen_vien` của trigger `tuyen_dung.kiem_tra_trang_thai_don()`. Giao
  diện `ChiTietHoSo.tsx` chỉ giấu nút này với **trưởng bộ phận**. Kết quả: trưởng bộ phận muốn loại thì phải ra quyết định
  (lý do ≥ 10 ký tự, phiếu đánh giá trước mặt, điểm được chụp lại). Chuyên viên thì bấm một nút là xong, lý do không bắt
  buộc (`DoiTrangThaiDon.ghi_chu` tuỳ chọn). Cấp dưới có đường tắt mà cấp trên không có.
- *Vì sao cần sửa:* Bảng 2.5 ghi ra quyết định là việc của trưởng bộ phận. Trên thực tế, kết quả sau phỏng vấn là một
  quyết định tuyển dụng. Loại sau phỏng vấn lại là lúc ứng viên dễ khiếu nại phân biệt đối xử nhất, nên càng cần lý do và
  người đứng tên.
- *Sửa:* bỏ mũi tên này khỏi quyền chuyên viên ở cả hai nơi. Mọi kết quả sau phỏng vấn — trúng tuyển, không trúng tuyển,
  dự phòng — đều đi qua `POST /don/{id}/quyet-dinh`. Cần migration 0019 (`CREATE OR REPLACE FUNCTION`); phép thử 440 cặp
  tự bắt lệch nếu chỉ sửa một nơi; phép thử 20 thêm một ca. Rà lại Hình 3.2 (trang 10 của `.drawio`) nếu sơ đồ có ghi vai
  trò trên mũi tên.

**L4. Đóng tin không khép các đơn còn mở**

- *Hiện trạng:* `POST /vi-tri/{id}/trang-thai` (`backend/sang_loc/api/vi_tri.py`) chỉ đổi trạng thái tin. Đơn còn ở
  `moi_nop`, `da_cham_diem`, `vao_vong_phong_van`, `da_phong_van`… vẫn nằm nguyên đó.
- *Hệ quả:*
  1. Ứng viên thấy "đang xét" mãi mà không nhận được kết quả.
  2. Ứng viên còn đơn chưa khép thì **không có hạn lưu**, nên dữ liệu của họ không bao giờ bị ẩn danh — trái Điều 25.
  3. Phễu báo cáo có đơn treo.
- *Sửa:*
  1. Khi đóng tin, hộp xác nhận cho biết "còn N đơn đang xử lý" và có nút khép hàng loạt thành "không trúng tuyển". Người
     bấm nút này và chọn có gửi thư cảm ơn hay không, nên vẫn đúng nguyên tắc AI không loại ai.
  2. Hiện chỉ có `da_cham_diem` và `da_phong_van` đi được tới `khong_trung_tuyen`. Vì vậy cần thêm một đường khép riêng
     cho tin đã đóng: một hàm `SECURITY DEFINER` chỉ chạy khi tin ở `da_dong`.
  3. Cách tạm nếu chưa kịp làm: tính hạn lưu của đơn thuộc tin đã đóng từ ngày đóng tin.

### 5.2 Điểm nhỏ

| # | Điểm | Đề xuất |
|---|---|---|
| N1 | Loại ở vòng hồ sơ không bắt buộc ghi lý do | Chọn lý do từ một danh sách ngắn (thiếu kỹ năng bắt buộc, thiếu kinh nghiệm…), dùng để kiểm tra thiên lệch và làm nhãn |
| N2 | Có `so_luong_can_tuyen` nhưng không ràng buộc: số trúng tuyển vượt chỉ tiêu cũng không có cảnh báo | Cảnh báo khi ra quyết định trúng tuyển thứ N + 1 |
| N3 | Mô tả tin gõ tự do có thể chứa yêu cầu giới tính, tuổi | Cảnh báo mềm khi gửi duyệt nếu gặp "nam", "nữ", "tuổi", "ngoại hình"; trưởng bộ phận vẫn là người quyết định |
| N4 | Ô đồng ý khi đăng ký chưa nói hệ thống có chấm điểm tự động (thư nhập hộ thì có) | Thêm một câu: "Hệ thống chấm điểm để gợi ý thứ tự xem hồ sơ; mọi quyết định do người của công ty đưa ra." (Luật AI Đ.14 k.2 đ; Luật 91 Đ.4 k.1 a) |
| N5 | Mục II.I (ngoại lệ dưới Hình 2.1) ghi "mời ứng viên xếp hạng kế tiếp"; trên sơ đồ ghi "mời người kế tiếp" | Đổi thành "chốt ứng viên dự phòng" cho khớp chức năng dự phòng và để không bị hiểu là chọn theo điểm AI |
| N6 | Không hỏi tuổi khi đăng ký; người dưới 16 tuổi thuộc Điều 24 của luật mới (dữ liệu trẻ em) | Rủi ro thấp vì vị trí của doanh nghiệp mục tiêu đều tuyển người trưởng thành; nếu cần thì thêm câu "Tôi đủ 18 tuổi" vào ô đồng ý |

---

## 6. Những chỗ đơn giản hoá có chủ đích — không phải lỗi

Khi bị hỏi, trả lời "nằm ngoài phạm vi theo Bảng 1.1" kèm lý do:

- **Duyệt định biên, ngân sách trước khi tuyển:** thuộc hệ thống nhân sự (HRM). Ở doanh nghiệp vừa và nhỏ, trưởng bộ phận
  duyệt tin là đủ để chốt yêu cầu chuyên môn.
- **Bài kiểm tra năng lực, thi kỹ thuật:** Bảng 1.1 ghi rõ ngoài phạm vi. Kết quả bài test có thể ghi vào nhận xét của
  phiếu đánh giá.
- **Thẩm tra lý lịch, gọi người tham chiếu:** làm ngoài hệ thống, sau khi đã có quyết định.
- **Ký hợp đồng lao động và thử việc:** nghĩa vụ cung cấp thông tin khi giao kết hợp đồng (Bộ luật Lao động Điều 16) và
  thử việc (Điều 24 – 27) thuộc HRM. Hệ thống dừng ở quyết định tuyển, có mức lương đề xuất và ngày dự kiến nhận việc.
- **Một quy trình cho mọi vị trí:** chưa có quy trình riêng cho tuyển hàng loạt hay vị trí cấp cao. Số vòng phỏng vấn
  (1 – 5) đã đủ linh hoạt cho phần lớn trường hợp.

---

## 7. Thứ tự đề xuất trước thứ Sáu

1. **L1** — đã sửa 30/11.
2. **L3** — đã sửa 30/11 (migration 0019). Còn phải nâng database Docker dev và devbox, sao lưu trước.
3. **L2, L4** — cần thiết kế thêm. Nếu không kịp thì **nói thẳng khi bảo vệ**: đã tự rà, thấy lệch ở đâu, sẽ sửa thế
   nào. Hội đồng thường đánh giá cao việc tự tìm ra chỗ lệch hơn là để bị hỏi trúng.

---

## 8. Nguồn

Các điều luật dưới đây được đọc qua trang tổng hợp văn bản và bài phân tích. Trang thuvienphapluat.vn chặn truy cập tự
động, nên **mở văn bản gốc kiểm lại trước khi trích vào cuốn đồ án**.

- Luật 91/2025/QH15, Điều 25: https://hethongphapluat.com/luat-bao-ve-du-lieu-ca-nhan-2025/dieu-25
- Luật 91/2025/QH15, Điều 4 (quyền của chủ thể dữ liệu): https://hethongphapluat.com/luat-bao-ve-du-lieu-ca-nhan-2025/dieu-4
- Luật 91/2025/QH15, Điều 24 (dữ liệu trẻ em): https://hethongphapluat.com/luat-bao-ve-du-lieu-ca-nhan-2025/dieu-24
- Bài phân tích Điều 25: https://lsvn.vn/nha-tuyen-dung-chi-thu-thap-du-lieu-ung-vien-phuc-vu-cho-muc-dich-tuyen-dung-a160496.html
- Dữ liệu doanh nghiệp không được thu khi tuyển dụng: https://lsvn.vn/nhung-du-lieu-doanh-nghiep-khong-duoc-thu-thap-khi-tuyen-dung-quan-ly-nhan-su-a169304.html
- Nghị định 356/2025/NĐ-CP thay Nghị định 13/2023: https://thuvienphapluat.vn/phap-luat-nha-dat/toan-van-nghi-dinh-3562025ndcp-huong-dan-luat-bao-ve-du-lieu-ca-nhan-13670.html
- So sánh Nghị định 356 với Nghị định 13: https://luatvietan.vn/diem-moi-cua-nghi-dinh-356-2025-so-voi-nghi-dinh-13-2023-ve-huong-dan-bao-ve-du-lieu-ca-nhan.html
- Luật Trí tuệ nhân tạo 134/2025/QH15 (Điều 4, 9, 10, 13, 14): https://hethongphapluat.com/law-no-134-2025-qh15-dated-december-10-2025-on-artificial-intelligence.html
- Quốc hội thông qua Luật Trí tuệ nhân tạo: https://daibieunhandan.vn/quoc-hoi-thong-qua-luat-tri-tue-nhan-tao-10399959.html
- Danh mục rủi ro cao (bài phân tích): https://quasa.io/vi/media/luat-ai-viet-nam-he-thong-rui-ro-cao-phai-chuan-bi-ho-so-truoc-khi-chay
- Phân biệt đối xử trong lao động, Bộ luật Lao động 2019 Điều 3 khoản 8: https://thuvienphapluat.vn/lao-dong-tien-luong/phan-biet-doi-xu-trong-lao-dong-la-gi-5535.html
- Xử phạt phân biệt đối xử, Nghị định 12/2022 Điều 8: https://thuvienphapluat.vn/lao-dong-tien-luong/phan-biet-doi-xu-trong-lao-dong-co-bi-xu-phat-khong-175615-17191.html
- Đạo luật AI của EU, Quy định (EU) 2024/1689, Phụ lục III mục 4 và Điều 14: https://eur-lex.europa.eu/eli/reg/2024/1689/oj
