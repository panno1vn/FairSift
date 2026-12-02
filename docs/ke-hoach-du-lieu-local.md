# Kế hoạch thử: dựng dữ liệu huấn luyện bằng mô hình ngôn ngữ chạy tại chỗ

> Trạng thái: **đang thử nghiệm**. Hướng chính trong báo cáo (mục 6.12, gọi API qua
> Message Batches) **giữ nguyên**. Chỉ khi hướng này đạt tiêu chí ở mục 5 mới chuyển
> nội dung vào `docs/BaoCao_TienDo_DeTai70.md`.

## 1. Mục tiêu

Làm lại đúng quy trình 8 bước và 3 ràng buộc chống rò rỉ ở mục 6.12.3 của báo cáo,
nhưng thay API bằng mô hình Qwen chạy trên máy (RTX 4060 8 GB). Mục tiêu là chi phí
bằng 0, còn chất lượng chỉ cần đủ để huấn luyện mô hình xếp hạng.

## 2. Nguyên tắc tách biệt

- Script nằm riêng ở `tools/du_lieu_local/`, kết quả ở `data/thu_local/`. Không ghi
  vào database, không sửa báo cáo, sơ đồ hay slide.
- Có thể dùng API cho riêng một bước (xem mục 6). Mỗi bước ghi kết quả ra file
  JSONL, nên thay nguồn ở một bước không làm hỏng các bước còn lại.
- Dữ liệu cá nhân trong CV tổng hợp (họ tên, số điện thoại, email) do Python sinh
  ngẫu nhiên từ danh sách có sẵn, **không** để mô hình tự bịa.

## 3. Chuẩn bị (bước 0)

Máy chạy là **máy chủ Linux có GPU 4 GB VRAM và 32 GB RAM**.

| Việc | Chi tiết |
|---|---|
| Cài Ollama | Chạy dưới dạng dịch vụ `systemd`, chỉ lắng nghe `127.0.0.1:11434`. Ollama **không có xác thực**, nên không mở cổng ra ngoài; máy khác truy cập qua đường hầm `ssh -L 11434:localhost:11434` |
| Mô hình chính | `qwen3.5:4b-q4_K_M` (4,66B tham số, file 3,4 GB, Apache 2.0). Thế hệ mới nhất vừa 4 GB VRAM, thinking tắt sẵn ở dòng Small, nhưng vẫn truyền `"think": false` cho chắc. File đã gồm bộ mã hoá ảnh nên **sát giới hạn VRAM**: phải đo trước (mục 3.1) |
| Dự phòng | `qwen3:4b-instruct-2507` bản Q4_K_M (khoảng 2,5 GB, Apache 2.0). Dùng khi bản 3.5 không nằm trọn trên GPU. Bản này dư VRAM để chạy `OLLAMA_NUM_PARALLEL=2` |
| Đã loại | `qwen2.5:3b` (giấy phép *Qwen Research*, chỉ phi thương mại; kém bản 3.5 cùng cỡ). `gemma4:e4b` (cần khoảng 5 GB VRAM trở lên, không vừa). Llama 3.2 3B, Phi-4-mini (tiếng Việt yếu). Bản 7–9B (không vừa 4 GB; nếu cần thì chạy trên laptop RTX 4060) |
| Ngữ cảnh | `num_ctx = 8192` là đủ (một CV và mô tả vị trí). Bộ nhớ đệm KV của mô hình 3–4B với 8k ngữ cảnh chỉ vài trăm MB, vẫn vừa VRAM. Kiểm tra `ollama ps`: cột PROCESSOR phải là `100% GPU` |
| Chế độ suy nghĩ | Dùng bản *instruct* của Qwen3 (không có khối `<think>`). Nếu dùng bản lai thì phải tắt suy nghĩ, không thì chậm gấp nhiều lần và làm hỏng JSON |
| Song song | `OLLAMA_NUM_PARALLEL=2`. Nhiều hơn thì bộ nhớ đệm KV tràn ra RAM và tốc độ tụt |
| Thư viện Python | `lightgbm`, `requests`. Bước 7 có thể chạy trên máy chủ (32 GB RAM là thoải mái) hoặc trên laptop |
| Cấu hình gọi | `temperature=0` cho từ điển và nhãn, `0.8` cho viết CV; ép đầu ra JSON bằng tham số `format` (JSON schema) của Ollama |
| Chạy dài | Chạy bằng `tmux` hoặc `nohup`. Script ghi JSONL từng dòng và bỏ qua mục đã có, để bị ngắt thì chạy lại tiếp được |

### 3.1. Chọn giữa mô hình chính và dự phòng

Chạy cả hai mô hình với cùng 10 CV và 20 cặp gán nhãn, rồi chọn theo thứ tự sau:

1. `ollama ps` phải báo `100% GPU` khi `num_ctx = 8192`. Nếu bản 3.5 bị đẩy một phần
   sang CPU thì chỉ giữ nó khi tốc độ vẫn ≥ 15 token/giây.
2. Tỷ lệ JSON hợp lệ ≥ 98%.
3. Đọc tay 10 CV để so độ tự nhiên của tiếng Việt, rồi so độ nhất quán nhãn giữa 3 lần gán.

Nếu hai bản ngang nhau thì chọn bản nhanh hơn.

## 4. Các bước

Chạy **thử nhỏ trước**: 5 tin tuyển dụng, 50 CV. Đạt tiêu chí ở mục 5 mới chạy đủ
50 tin tuyển dụng và 500 CV.

| # | Bước | Script | Cách làm | Kiểm tra |
|---|---|---|---|---|
| 1 | Thu 50 tin tuyển dụng | `b1_tin_tuyen_dung.py` | Không dùng mô hình. Lưu văn bản gốc kèm nhóm nghề | Đủ số lượng, mỗi nhóm nghề ≥ 5 tin |
| 2 | Từ điển kỹ năng từ tin tuyển dụng | `b2_tu_dien.py` | Mô hình đọc **chỉ tin tuyển dụng**, trả JSON `{ten_chuan, nhom, tu_dong_nghia[]}`. Gộp trùng bằng `bo_dau` + chữ thường, giống chỉ mục `tu_dong_nghia_uq` | Duyệt tay toàn bộ (~200 mục). Kết quả đánh dấu `nguon = 'ai_de_xuat'` |
| 3 | Sinh CV theo nhóm nghề | `b3_sinh_cv.py` | **Python** chọn ngẫu nhiên JSON nhãn trước: kỹ năng (~20% nằm ngoài từ điển), số năm kinh nghiệm, bằng cấp, ngoại ngữ. Mô hình chỉ **viết văn bản** từ JSON đó, không nhìn tin tuyển dụng. Sau đó code chèn lỗi: sai chính tả, viết tắt, lẫn Việt – Anh, bỏ tiêu đề mục | Kiểm tra bằng code: từng kỹ năng trong JSON phải xuất hiện trong văn bản (trước khi chèn lỗi), sai thì sinh lại, tối đa 3 lần |
| 4 | Ghép CV × tin tuyển dụng | `b4_ghep.py` | Trong cùng nhóm nghề, mỗi tin 20–40 CV. Thêm ~10% CV trái ngành | Phân bố số CV mỗi vị trí |
| 5 | Chạy bộ trích xuất | `b5_trich_xuat.py` | **Chưa có sẵn trong repo.** Viết bản tối giản bằng từ điển + regex. Bản này dùng lại được cho hệ thống thật | Đo precision/recall theo từng trường, so với JSON nhãn ở bước 3 |
| 6 | Gán nhãn xếp hạng | `b6_gan_nhan.py` | Mỗi yêu cầu là một phiên mới, chỉ gửi mô tả vị trí và **đầu ra bước 5**. Trả về bậc 0–4. Gán **3 lần mỗi cặp** (đổi thứ tự trình bày), lấy trung vị | Độ nhất quán giữa 3 lần; so với 50 cặp gán tay |
| 7 | Huấn luyện | `b7_huan_luyen.py` | LightGBM `lambdarank`, nhóm theo `vi_tri_id` | NDCG@20 trên tập kiểm định tổng hợp |
| 8 | Đo trên 30 CV thật | `b8_danh_gia.py` | Như mục 6.12.4 của báo cáo | Chênh NDCG tổng hợp − thật ≤ 0,1 |

Thêm một bước tuỳ chọn cho bước 6: gán nhãn bằng một **họ mô hình khác** (ví dụ
`gemma` hoặc `llama` cỡ 7–9B) để mô hình gán nhãn không cùng thiên lệch với mô hình
đã viết CV ở bước 3.

## 5. Tiêu chí đạt (go / no-go)

Đánh giá sau lượt thử nhỏ, và đánh giá lại sau lượt chạy đủ.

| Bước | Đạt khi | Không đạt thì |
|---|---|---|
| 2 | ≥ 85% mục giữ lại sau khi duyệt tay | Dùng API cho bước 2 (khoảng 0,13 USD) |
| 3 | ≥ 90% CV qua kiểm tra trong ≤ 3 lần sinh; đọc tay 20 CV thấy tiếng Việt tự nhiên | Chạy bước 3 bằng bản 7B trên laptop RTX 4060; vẫn kém thì dùng API |
| 6 | Trùng bậc giữa 3 lần ≥ 70%, lệch ≤ 1 bậc ≥ 95%; weighted kappa với 50 cặp gán tay ≥ 0,6 | Dùng API cho riêng bước 6 (khoảng 1,2 USD). Đây là bước dễ trượt nhất |
| 8 | NDCG@20 trên CV thật ≥ điểm của công thức trọng số (`nguon_cham = 'cong_thuc'`); chênh tổng hợp − thật ≤ 0,1 | Rà lại bước 3 và bước 6 như mục 6.12.4 |

Nếu chưa có 30 CV thật thì chỉ quyết định dựa trên tiêu chí của bước 2, 3 và 6. Ghi
rõ trong kết quả là **chưa kiểm chứng trên dữ liệu thật**.

## 6. Phương án lai

Mỗi bước có thể tự đổi nguồn độc lập. Nếu dự đoán đúng, kết quả có thể là: bước 2 và
bước 3 chạy tại chỗ, bước 6 gọi API. Tổng chi phí khoảng 1–2 USD thay vì 12–15 USD.
Đây cũng là một kết quả **đạt**, và báo cáo sẽ ghi theo phương án lai.

## 7. Thời gian ước tính

| Việc | Thời gian |
|---|---|
| Bước 0 (cài đặt) | 1 buổi |
| Viết script bước 1–6 | 2–3 buổi (bước 5 tốn nhiều nhất) |
| Thử nhỏ + duyệt tay | 1 buổi |
| Chạy đủ trên máy chủ | Mô hình 3–4B trên GPU 4 GB sinh được khoảng 30–50 token/giây (tuỳ loại card). 500 CV mất khoảng 2–3 giờ. Bước 6: khoảng 1.500 cặp × 3 lần = 4.500 lượt gọi, khoảng 4–6 giờ. Nên chạy qua đêm |
| Huấn luyện + đánh giá | 1 buổi |

## 8. Nếu thành công: những chỗ phải sửa trong báo cáo

- Dòng 23 (mở đầu phần AI): nêu tên mô hình chạy tại chỗ.
- Mục 6.12.2, bảng 16: đổi cột "Chi phí ước tính" thành "Mô hình / thời gian chạy";
  bỏ đoạn Message Batches và 6,3 USD, thay bằng số đo thực tế.
- Mục 6.12.3: bổ sung cách làm "Python chọn nhãn trước, mô hình chỉ viết văn bản",
  cùng bước kiểm tra kỹ năng có xuất hiện trong CV.
- Mục 6.12.4: thêm số đo độ nhất quán nhãn (bước 6) và NDCG thực tế.
- Phần hạn chế: nhãn xếp hạng do mô hình nhỏ gán nên nhiễu hơn.
- Rà lại slide báo cáo giữa kỳ và `docs/Kich_ban_Thuyet_Trinh.md` nếu có nhắc chi phí API.
