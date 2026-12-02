# Kế hoạch cải tiến mô hình xếp hạng (vòng 2)

> Trạng thái (2026-10-15): giai đoạn 0, 1, 2 xong; vòng 2 (3.1–3.5 trên dữ liệu cũ) đạt 4/6 tiêu chí.
> 2.4 xong (6.666 cặp, 0 hỏng). **Vòng 3** (chốt trước ở mục 4b) đã chấm một lần: **3/6 tiêu chí**
> (đạt 1, 2, 4; trượt 3, 5, 6) — nhật ký mục 28. Đường học phẳng: thêm dữ liệu tổng hợp không giúp
> cặp thật. 3.5 xong (báo cáo mục 6.12.8); cột gợi ý dùng mô hình vòng 3. Hướng tiếp: báo cáo mục 6.12.9.
> **Vòng 4** (2026-11-28 → 29, việc C3): CV thật mới + nhãn người — chốt trước ở mục 4c; **xong, 2/6**, giữ nguyên hệ thống.
>
> Bản gốc: chốt ngày 2026-10-12 từ các thảo luận sau mục 15 của
> `docs/Nhat_ky_cong_viec.md`. Số liệu "hiện tại" lấy từ mô hình `data/thu_local/b7_mo_hinh.txt`
> (nhãn `qwen3:14b` đọc toàn văn) đo trên 78 cặp CV thật, nhãn Claude.

## 1. Hiện tại đang ở đâu

| Chỉ số trên CV thật (31 CV, 12 tin, 78 cặp) | Mô hình | Công thức |
|---|---|---|
| Cặp xếp đúng thứ tự (CV tốt hơn đứng trên) | **84%** | 71% |
| Người tốt nhất nằm trong top 2 | 11/12 tin | 10/12 |
| CV trái ngành lọt top 2 | 8/24 | 9/24 |
| NDCG@20 | 0,913 | 0,880 |
| Chênh mức nâng tổng hợp − thật (tiêu chí ≤ 0,1) | +0,152 — chưa đạt | — |

Theo ngôn ngữ CV (22 CV tiếng Việt, 9 CV tiếng Anh):

| | Tiếng Việt | Tiếng Anh |
|---|---|---|
| Trích được số năm kinh nghiệm | 18/22 (82%) | **5/9 (56%)** |
| Cặp cùng ngôn ngữ xếp đúng thứ tự | 85% | **67%** (21 cặp) |
| Cặp khác ngôn ngữ xếp đúng thứ tự | 88–91% | 88–91% |
| `cos_cv_tin` trung bình | 0,833 | 0,833 |

Những gì đang **giới hạn** mô hình, xếp theo mức ảnh hưởng:

1. **Bộ trích xuất trên CV thật.** Luật đọc khoảng thời gian không hiểu tháng đứng trước năm
   (`Jan 2020 – Dec 2022`, `06/2021 – 03/2023`, `T6.2021 - T12.2022`), nên không trích được số
   năm ở 24/78 cặp. Lỗi có ở cả hai ngôn ngữ, nhưng CV tiếng Anh bị nặng hơn.
2. **Thiếu đặc trưng liên quan chức danh và chuyên ngành** (một nhóm của Bảng 9b). Đây là lý do CV
   trái ngành còn lọt top.
3. **Chỉ có 50 tin tuyển dụng** (50 nhóm để học xếp hạng), tất cả bằng tiếng Việt.
4. **Mức trần của nhãn.** Mô hình bắt chước `qwen3:14b`, mà bộ gán này khớp nhãn Claude ở kappa
   0,842. Chính nhãn Claude cũng chưa phải nhãn người.
5. **Tập kiểm tra quá nhỏ** (12 tin): chưa phân biệt được hai mô hình chênh nhau dưới khoảng 0,03.

## 2. Đã cân nhắc và không làm

- **Sinh 10.000 CV tổng hợp.** Đo đường học trên dữ liệu hiện có: 826 → 1.653 cặp chỉ làm tỷ lệ cặp
  đúng tăng từ 80,8% lên 83,2%. Gấp khoảng 21 lần dữ liệu thì ước được thêm khoảng 4–8 điểm, nhưng
  không vượt được mức trần của nhãn. Chi phí: sinh CV khoảng 37 giờ laptop, gán nhãn khoảng
  35.000 cặp, tức khoảng 170 giờ GPU, khoảng 6 tuần hạn mức Kaggle. Chỉ xét lại nếu đường học ở
  bước 3.4 vẫn còn dốc rõ.
- **Gán nhãn 3 lần mỗi cặp.** Bộ đọc toàn văn không xáo thứ tự, `temperature 0`, nên 3 lần gần
  như trùng nhau (xem nhật ký mục 15).

## 3. Các việc cần làm

Ký hiệu người làm: **N** = người dùng, **C** = Claude. Thời gian là **ước đoán, chưa đo**.

### Giai đoạn 0 — sửa ngay, chưa cần dữ liệu mới

| # | Việc | Người | Thời gian | Cải thiện gì |
|---|---|---|---|---|
| 0.1 | `b5_trich_xuat.py`: luật khoảng thời gian hiểu `Jan 2020`, `06/2021`, `T6.2021`, `tháng 6/2021`, `Present` / `Current` / `Hiện tại`; thêm ca kiểm tra cho từng dạng | C | nửa ngày | Số năm trích được trên CV thật, nhất là CV tiếng Anh |
| 0.2 | Đặc trưng liên quan chức danh: cosine giữa chức danh gần nhất trong CV và tiêu đề tin; chuyên ngành học so với nhóm nghề | C | 1 ngày | Đẩy CV trái ngành xuống |
| 0.3 | Từ điển: thêm tên tiếng Anh làm từ đồng nghĩa cho kỹ năng ngoài IT (kế toán, nhân sự, kinh doanh) | C đề xuất, N duyệt | nửa ngày | CV tiếng Anh ngoài IT |
| 0.4 | Chạy lại bước 5 → 7, chấm bước 8 | C | vài phút | — |

**Lưu ý ở 0.4:** lỗi 0.1 được phát hiện **nhờ nhìn vào CV của tập kiểm tra**, nên điểm bước 8 sau
khi sửa sẽ hơi lạc quan. Kết quả này chỉ để tham khảo; kết luận chính thức lấy ở giai đoạn 3 trên
CV mới.

### Giai đoạn 1 — dữ liệu thật mới

| # | Việc | Người | Thời gian | Ghi chú |
|---|---|---|---|---|
| 1.1 | Thu 100 CV thật được phép tải. Mục tiêu: khoảng một nửa tiếng Anh, có cả ngành ngoài IT | N | tuỳ nguồn | Gửi link và giấy phép cho C kiểm trước khi tải |
| 1.2 | Kiểm giấy phép: được tải, được xử lý cho mục đích này; ghi lại nguồn | C | 1 giờ | "Đã che tên" chưa phải ẩn danh: lịch sử làm việc, tên trường vẫn có thể nhận ra người |
| 1.3 | OCR + che danh tính tại máy (`b8_ocr.py`). **Không** đưa lên Kaggle trừ khi giấy phép cho phép | C | 1–2 giờ máy | |
| 1.4 | **Chia trước khi ai nhìn vào nội dung**, ngẫu nhiên theo CV, phân tầng theo ngôn ngữ: nhóm H (50 CV) cho huấn luyện và làm mẫu văn phong; nhóm K (50 CV) cộng 31 CV cũ làm tập kiểm tra (khoảng 81 CV) | C | — | CV nhóm K không được dùng để sửa luật, chọn đặc trưng hay làm mẫu sinh |
| 1.5 | Cào thêm 100–150 tin tuyển dụng, có tin tiếng Anh, thêm nhóm nghề → khoảng 150–200 tin | C | nửa ngày + thời gian cào | Tin là nội dung công khai, không dính dữ liệu cá nhân |
| 1.6 | Mở rộng từ điển từ tin mới (bước 2), duyệt | C đề xuất, N duyệt | 1 ngày | |

### Giai đoạn 2 — dữ liệu tổng hợp lần 2

| # | Việc | Người | Thời gian | Ghi chú |
|---|---|---|---|---|
| 2.1 | Sửa bước 3: bốc số năm và số kỹ năng **độc lập** với mức hồ sơ (chặn rò rỉ qua tham số sinh); khoảng 30% CV viết tiếng Anh; dùng **bố cục và văn phong** của CV nhóm H làm mẫu, không chép nội dung | C | 1 ngày | Mục tiêu là qua tiêu chí chênh ≤ 0,1 |
| 2.2 | Sinh 1.500–2.500 CV (gấp 3–5 lần hiện tại) | C chạy | khoảng 6–9 giờ laptop | |
| 2.3 | Ghép (bước 4), trích (bước 5), đóng gói Kaggle | C | 1 giờ | |
| 2.4 | Gán nhãn `qwen3:14b` trên Kaggle, khoảng 6.000–9.000 cặp | N chạy notebook | khoảng 30–45 giờ GPU, tức 1–2 tuần hạn mức | |
| 2.5 | Gán nhãn cặp thật của nhóm H bằng `qwen3:14b` **trên laptop** (CV thật không lên Kaggle), khoảng 300 cặp | C chạy | khoảng 2 giờ | Cặp thật đáng giá hơn cặp tổng hợp vì không rò rỉ qua tham số sinh |

### Giai đoạn 3 — huấn luyện và đánh giá

| # | Việc | Người | Thời gian |
|---|---|---|---|
| 3.1 | Huấn luyện trên tổng hợp + cặp thật nhóm H. Chọn đặc trưng và tham số **chỉ** bằng kiểm định chéo trên dữ liệu này | C | 1 giờ |
| 3.2 | Claude gán mù các cặp của tập kiểm tra (khoảng 81 CV, khoảng 500 cặp) | C | nửa ngày |
| 3.3 | Chấm bước 8 **một lần** theo tiêu chí ở mục 4, kèm tách theo ngôn ngữ và đo lại thiên lệch (Bảng 9c) | C | 1 giờ |
| 3.4 | Vẽ lại đường học (10% → 100% dữ liệu). Còn dốc rõ thì mới tính sinh thêm | C | 30 phút |
| 3.5 | Cập nhật báo cáo mục 6.12, slide, kịch bản; ghi nhật ký | C | nửa ngày |

## 4. Tiêu chí chốt trước (cho bước 3.3)

Đo trên tập kiểm tra mới (nhóm K + 31 CV cũ), nhãn Claude:

1. Chênh mức nâng tổng hợp − thật **≤ 0,1** (giữ nguyên tiêu chí gốc).
2. Mô hình hơn công thức, khoảng tin cậy 95% (bootstrap theo tin) không chứa 0.
3. Mô hình mới không kém mô hình hiện tại (cận dưới khoảng tin cậy của hiệu ≥ −0,01).
4. Trích được số năm trên CV tiếng Anh **≥ 80%** (hiện 56%).
5. Cặp cùng tiếng Anh xếp đúng **≥ 80%** (hiện 67%); chênh tiếng Việt − tiếng Anh ≤ 5 điểm.
6. Cổng thiên lệch Bảng 9c vẫn đạt (đo trên tổng hợp, so trong cùng số năm).

Đạt cả 6 thì mô hình được đề xuất lên cột chính. Trượt tiêu chí 1 hoặc 2 thì công thức vẫn là cột
chính, mô hình chỉ chạy song song làm gợi ý (đúng mục 6.5 của báo cáo).

## 4b. Chốt trước vòng 3 (ghi 2026-10-13 23:30, trước khi có nhãn 2.4)

Vòng 3 = huấn luyện lại sau khi có nhãn `qwen3:14b` của 6.666 cặp CV tổng hợp lần 2, rồi chấm **một
lần** trên tập kiểm tra. Mọi điều dưới đây chốt khi chưa có nhãn nào của 2.4, và không sửa sau khi
thấy kết quả. Người dùng đã đồng ý (nhật ký mục 26).

**Dữ liệu huấn luyện — một cấu hình duy nhất:**
- Cặp tổng hợp lần 1 (1.653 cặp) + cặp tổng hợp lần 2 (cặp của `b4_cap_v2.jsonl` có nhãn hợp lệ) + cặp
  CV thật nhóm H như vòng 2. Cặp nhãn hỏng thì bỏ, không gán lại bằng cách khác.
- Từ điển 563 kỹ năng (`b2_tu_dien_duyet.csv`, sha256 `8968df65e3a32082…`) và bộ trích hiện tại
  (`b5_trich_xuat.py`, sha256 `b68b064fecac8e2f…`). **Trích lại mọi CV** bằng bộ này: CV tổng hợp lần 1,
  lần 2, CV thật H và K (`b8_danh_gia.py --trich-lai`, giữ nguyên chia H/K; không chạy
  `b8_mo_rong.py --chuan-bi`).
- Đặc trưng, `BO_DAC_TRUNG`, `THAM_SO`, `SO_VONG` giữ nguyên như vòng 2. Không chọn tham số hay đặc
  trưng theo tập kiểm tra.
- Nhóm xếp hạng theo tin: cặp tổng hợp của cả hai lần cùng tin vào chung một nhóm (cùng bộ gán, cùng
  digest nên nhãn so được); cặp thật H vẫn nhóm riêng `that:<tin>`. Kiểm định chéo chia theo tin.

**Tập kiểm tra:** y như 3.3 — 448 cặp, 32 tin, nhãn Claude (cột "mọi CV"); 389 cặp khi bỏ CV lỗi trong
`cv_loai.csv` (cột "bỏ CV lỗi"). **Điểm yếu, ghi vào báo cáo:** tập này đã dùng chấm một lần ở 3.3,
và cách sinh dữ liệu lần 2 có tham khảo kết quả đó (tiêu chí 5, 6), nên kết quả vòng 3 trên tập này
**hơi lạc quan**. Không sửa được nếu không có CV thật mới.

**Tiêu chí:** 6 tiêu chí ở mục 4, giữ nguyên ngưỡng (`TC_*` trong `b8_mo_rong.py`), với ba điểm làm rõ:
- **Tiêu chí 1:** "tổng hợp" là toàn bộ cặp tổng hợp dùng huấn luyện (lần 1 + lần 2), lấy mẫu cùng cỡ
  với tập kiểm tra như 3.3.
- **Tiêu chí 3:** "mô hình hiện tại" là mô hình vòng 2 chạy với **bộ đồ của nó** (từ điển 332 kỹ năng,
  bản trích xuất cũ). Điểm từng cặp đã đóng băng ở `data/cv_that/b8_diem_mo_hinh_vong2.json`
  (`b8_dong_bang.py`; tái lập khớp NDCG@20 đã báo: 0,885771 / 0,903338). So cả hệ thống, vì chấm mô
  hình cũ bằng đặc trưng của từ điển mới sẽ làm nó thiệt oan.
- **Tiêu chí 6:** chia tầng theo **số năm kinh nghiệm thật** (`nhan.so_nam_kinh_nghiem` của bước 3, làm
  tròn), thay cho số năm trích được. Lý do (nhật ký mục 19): tầng "0 năm" theo số năm trích được trộn
  CV trích hỏng với người mới đi làm, nên đo cả lỗi trích chứ không chỉ thiên lệch. Đo trên toàn bộ cặp
  tổng hợp, điểm ngoài mẫu, top 20, biên 5 điểm % như cũ. Cách chia cũ vẫn in ra để so với vòng 2,
  không dùng quyết định.

**Quy tắc kết luận:** một tiêu chí (1–5) chỉ **đạt khi đạt ở cả hai cột** (mọi CV và bỏ CV lỗi). Đạt cả 6
→ đề xuất mô hình lên cột chính; không thì công thức vẫn là cột chính, mô hình chạy song song làm gợi ý.

## 4c. Chốt trước vòng 4 — nhãn người trên CV thật mới (ghi 2026-11-28, trước khi có CV mới nào)

Việc C3 của danh sách việc còn lại. Vòng 3 đạt 3/6 (trượt 3, 5, 6) và có hai điểm yếu đã ghi: tập kiểm tra đã dùng
nhiều lần, nhãn kiểm tra do Claude gán. Vòng 4 sửa cả hai: **CV thật mới** và **nhãn người làm tuyển dụng**. Mọi điều
dưới đây chốt khi chưa có CV mới, chưa có nhãn nào; không sửa sau khi thấy kết quả. **Chờ người dùng đồng ý.**

**Dữ liệu vào.** Người dùng gửi 2026-11-28: `E:\cv_that\cv_eng\` — **37 ảnh `.jpg`, tất cả CV tiếng Anh** (theo người
dùng), chép ngày 2026-11-27; so mã băm MD5: 0/37 trùng ảnh của bộ cũ (`cv_1`, `_trung_lap`, `5_DuLieu\cv_that`), tên tệp
không có trong `b8_ocr.jsonl`. Ít hơn mục tiêu 60–100 nhưng đủ phần "≥ 30 CV tiếng Anh". Chỉ dùng CV có đồng ý của chủ
CV (người dùng xác nhận). Tệp gốc ở ngoài repo, không lên devbox / GitHub / Kaggle. Đọc chữ + che danh tính tại máy như
`b8_ocr.py`, kết quả để riêng ở `data/cv_that_v4/` (không trộn vào `data/cv_that/`). Số CV sau khi gộp trang có thể < 37.

**Chia trước khi ai đọc nội dung.** Sau OCR + gộp trang, chia CV mới ngẫu nhiên (hạt giống cố định, phân tầng theo
nhóm nghề đoán từ kỹ năng): **K4** = 60% (kiểm tra), **H4** = 40% (huấn luyện). CV K4 không được dùng để sửa luật trích,
từ điển, chọn đặc trưng hay tham số. Sửa bộ trích (nếu cần) chỉ nhìn CV H4.

**Nhãn kiểm tra = nhãn người.** Ghép cặp như đợt 2 (mỗi nhóm nghề vài tin, mỗi tin ghép CV K4 cùng nhóm + vài CV trái
ngành), số tin / số CV trái ngành chọn **chỉ theo số đếm** để tổng ≤ 450 cặp. Hai người có kinh nghiệm tuyển dụng gán
**độc lập, mù** (không thấy điểm mô hình, công thức hay nhãn của nhau), thang 0–4 của bước 6, nhìn CV đã che + tin.
Nhãn kiểm tra = trung bình hai người. Báo độ đồng thuận (kappa trọng số bậc hai); kappa < 0,4 thì vẫn chấm nhưng ghi
"nhãn người không đủ nhất quán để kết luận". Chỉ có một người gán thì dùng nhãn người đó, không có kappa. Claude cũng gán
mù cùng các cặp (như 3.2) — **chỉ để đo** Claude khớp người tới đâu, không dùng làm nhãn kiểm tra.

**Huấn luyện vòng 4 — một cấu hình duy nhất.** Dữ liệu của vòng 3 + cặp H4 gán bằng `qwen3:14b` tại máy + 448 cặp K cũ
(nhãn Claude) chuyển sang huấn luyện (tập đó đã hết giá trị kiểm tra). Đặc trưng, tham số giữ như vòng 3 trừ khi kiểm
định chéo trên dữ liệu huấn luyện chọn khác; không nhìn K4.

**Tiêu chí.** 6 tiêu chí ở mục 4, giữ ngưỡng (`TC_*`), đo trên **K4, nhãn người**:
- Tiêu chí 1: tổng hợp lấy mẫu cùng cỡ với K4 như vòng 3.
- Tiêu chí 3: "mô hình hiện tại" = `cham-diem-v3` đang đóng gói ở `backend/mo_hinh/` (sha256 `300eef73…`), chạy với bộ đồ
  của nó.
- Tiêu chí 4, 5: trên K4 (toàn CV tiếng Anh), ghi "cỡ mẫu nhỏ" nếu K4 < 20 CV. K4 không có CV tiếng Việt nên vế "chênh
  tiếng Việt − tiếng Anh ≤ 5 điểm" của tiêu chí 5 **không đo được** trên nhãn người: tiêu chí 5 xét vế "≥ 80%"; chênh
  ngôn ngữ chỉ in tham khảo (tiếng Việt lấy từ cặp K cũ, nhãn Claude — khác nguồn nhãn, không dùng kết luận).
- Tiêu chí 6: như vòng 3 (tầng theo số năm thật của CV tổng hợp).
- Hai cột: mọi CV và bỏ CV lỗi (CV mẫu / OCR hỏng, đánh dấu **trước** khi có nhãn người); tiêu chí 1–5 chỉ đạt khi đạt cả
  hai cột. Chấm **một lần**.

**Kết luận.** Đạt cả 6 → đề xuất mô hình vòng 4 lên cột chính (người dùng quyết, mục 6.5 của báo cáo). Không đạt → công
thức vẫn là cột chính; nếu mô hình vòng 4 không kém `cham-diem-v3` (tiêu chí 3) thì thay gói mô hình gợi ý, không thì
giữ `cham-diem-v3`. Kết quả nào cũng ghi vào báo cáo mục 6.12, kể cả trượt.

**Ghi chú triển khai (2026-11-28, trước khi có nhãn người; không đổi tiêu chí).** (1) Lúc Claude gán mù phát hiện 4 lỗi
gộp trang (một người nằm ở cả K4 và H4) → sửa, chia lại cùng hạt giống: 25 CV, K4 = 14 CV / 196 cặp, H4 = 11 CV / 161
cặp (nhật ký mục 49). (2) "448 cặp K cũ" vào huấn luyện bỏ CV trong `cv_loai.csv` như cặp H của vòng 3 (10 CV gộp nhầm,
3 trùng người) → 389 cặp. (3) Tiêu chí 6 "như vòng 3" học điểm ngoài mẫu **chỉ trên cặp tổng hợp**; đặc trưng và tham
số không đổi nên kết quả trùng vòng 3 (nhóm tuổi trượt, cận trên 5,9%) — vòng 4 tối đa 5/6 nếu giữ cách đo này.

**Kết quả (2026-11-29, chấm một lần).** 2/6: đạt 1 (−0,006), 4 (14/14); trượt 2 (+0,038 [−0,006; +0,088]), 3 (−0,008
[−0,027; +0,012] so với `cham-diem-v3`), 5 (72,2%), 6 (như vòng 3). Kappa hai người 0,743. Công thức vẫn là cột chính,
giữ `cham-diem-v3` làm gợi ý. Chi tiết: báo cáo mục III.VIII.4.i, nhật ký mục 49.

## 5. Lịch dự kiến

| Tuần | Việc | Chờ ai |
|---|---|---|
| 1 | Giai đoạn 0; bắt đầu 1.1 (thu CV), 1.5 (cào tin) | N thu CV |
| 2 | 1.2 – 1.6; 2.1 – 2.3 | N duyệt từ điển |
| 2 – 3 | 2.4 trên Kaggle (chạy nền); song song 2.5, 3.2 | Hạn mức Kaggle |
| 3 – 4 | 3.1 – 3.5 | — |

Tổng khoảng **3–4 tuần lịch**, phần lớn là thời gian chờ (thu CV, Kaggle). Thời gian làm thật
khoảng 6–8 ngày. Khâu dễ trễ nhất là 1.1.

## 6. Đường song song: backend

Không cần chờ mô hình xong mới làm backend. Lược đồ đã có `nguon_cham` (`cong_thuc` / `mo_hinh`)
và bảng phiên bản mô hình, nên backend chạy công thức làm cột chính trước, gắn mô hình sau bằng cách
thay file.

Đòn bẩy lớn nhất về lâu dài nằm ở đây, không nằm ở dữ liệu tổng hợp. Khi chạy song song với người
dùng thật, mỗi quyết định của chuyên viên (gọi phỏng vấn, không gọi) là **một nhãn người thật**.
Vì vậy backend cần ghi lại các quyết định này ngay từ đầu, để vài tuần đến vài tháng sau có dữ liệu
huấn luyện lại và đo bằng người thật.

Backend cần kế hoạch riêng: chọn framework (đề xuất Python + FastAPI để dùng lại bộ trích xuất,
LightGBM, e5), lớp truy cập dữ liệu theo `SET LOCAL ROLE`, pgvector cho `cos_cv_tin`.
