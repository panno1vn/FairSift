# Kế hoạch cải tiến đợt 2 — đưa hệ thống tới tay doanh nghiệp

Lập ngày 2026-10-16. Khách hàng mục tiêu (đánh giá kiến trúc hiện tại): doanh nghiệp Việt Nam 200 – 2.000 nhân sự, có
phòng nhân sự riêng, tuyển đều các vị trí kỹ thuật / văn phòng, mỗi vị trí vài chục đến vài trăm CV, cần dữ liệu ứng viên
không rời khỏi công ty. Năm khoảng trống khiến khách khó dùng thật, xếp theo thứ tự làm:

| # | Khoảng trống | Giai đoạn |
|---|---|---|
| 1 | CV phần lớn đến từ TopCV, VietnamWorks, LinkedIn, email — hệ thống chỉ nhận ứng viên tự nộp | 1 |
| 2 | Chưa gửi email (xác nhận, mời phỏng vấn, kết quả, quên mật khẩu) | 2 |
| 4 | Chưa có lịch phỏng vấn và báo cáo tuyển dụng | 3 |
| 3 | Tài khoản nội bộ tạo bằng SQL; chưa đăng nhập một lần (SSO) | 4 |
| 5 | Chưa sửa được thông tin hệ thống trích từ CV | 5 |

## Nguyên tắc cho mọi giai đoạn

- **AI chỉ đề xuất, không tự loại.** CV nhập hàng loạt đi qua đúng luồng chấm như hồ sơ tự nộp; không có bộ lọc tự
  động nào, không có thư "chưa phù hợp" nào gửi đi mà không do người bấm.
- **Không gọi dịch vụ AI bên ngoài.** Email đi qua SMTP do khách cấu hình; không dùng dịch vụ đọc CV của bên thứ ba.
- **Mỗi tính năng đi đủ vòng của dự án:** `db/models` / `db/ddl` → `tools/build_sql.py` → migration Alembic (thử trên bản
  sao: nâng, hạ, nâng lại, `alembic check` rỗng) → `GRANT` + RLS + phép thử phân quyền → API + phép thử → giao diện +
  kịch bản đầu-cuối → báo cáo, sơ đồ, nhật ký (theo `CLAUDE.md`).
- **Dữ liệu cá nhân (Nghị định 13/2023):** mọi hồ sơ ghi rõ nguồn thu thập; ứng viên được báo và có cách xem / xoá.

---

## Giai đoạn 1 — Kênh tuyển dụng (làm trước)

Hai cách đưa CV từ bên ngoài vào, dùng song song:

```
(a) Đăng tin kèm link                         (b) Chuyên viên nhập hàng loạt
TopCV / LinkedIn / VietnamWorks / Facebook     CV tải về từ TopCV, VietnamWorks (PDF, ZIP), đính kèm email
  "Ứng tuyển tại: tuyendung.congty.vn/            │
   viec-lam/CNTT-2026-001?nguon=topcv"            ▼
        │                                     Tin tuyển dụng → "Nhập CV" → kéo thả nhiều tệp / ZIP, chọn nguồn
        ▼                                         │
Trang tin công khai (không cần đăng nhập)          ▼
        │ Ứng tuyển → đăng ký / đăng nhập      Worker đọc CV, lấy họ tên / email / SĐT, gộp hồ sơ trùng
        ▼                                         │
Đơn ứng tuyển ghi nguon = topcv  ─────────────────┴──▶ chấm điểm như mọi đơn → bảng xếp hạng
```

### 1a. Trang tuyển dụng công khai và link theo kênh

**Đã xong 2026-10-16** (migration 0009; nhật ký mục 33).

- **Lược đồ:** `don_ung_tuyen.nguon_ung_tuyen` (ENUM `e_nguon_ung_tuyen`: `trang_cong_ty`, `topcv`, `vietnamworks`,
  `linkedin`, `facebook`, `email`, `gioi_thieu`, `khac`). Đơn cũ nhận `trang_cong_ty`.
- **Database:** role mới `dis_khach` (người chưa đăng nhập) chỉ đọc được view `tuyen_dung.v_tin_cong_khai` — tin đang
  đăng, còn hạn, đúng các cột công khai và tiêu chí công khai. Phép thử phân quyền: khách không thấy tin nháp / chờ duyệt
  / đã đóng, không đọc được bảng nào khác.
- **API:** `GET /api/cong-khai/viec-lam`, `GET /api/cong-khai/viec-lam/{ma_vi_tri}` (không cần token, có giới hạn tần
  suất); `POST /api/don` nhận thêm `nguon`.
- **Giao diện ứng viên:** `/viec-lam` và `/viec-lam/{ma}` mở được khi chưa đăng nhập; bấm "Ứng tuyển" thì đăng ký /
  đăng nhập rồi quay lại đúng tin, giữ nguyên `nguon` từ link.
- **Giao diện chuyên viên:** thẻ "Đăng lên kênh khác" trong chi tiết tin — sao chép link riêng cho từng kênh, sao chép
  nội dung JD dạng văn bản thuần (dán thẳng vào ô mô tả của TopCV / LinkedIn), mã QR để in poster tuyển dụng.
- **Tuỳ chọn:** thẻ Open Graph (tiêu đề, mô tả) để link hiện đẹp khi dán lên LinkedIn / Facebook — giao diện là SPA nên
  cần một trang HTML nhỏ do API sinh cho `/viec-lam/{ma}`.
- **Không làm:** tự động đăng tin lên TopCV / LinkedIn qua API — LinkedIn Job Posting API chỉ mở cho đối tác ATS có hợp
  đồng, TopCV / VietnamWorks không có API công khai cho nhà tuyển dụng. Đăng tay + link theo dõi nguồn cho ra cùng giá
  trị (biết hồ sơ đến từ kênh nào) mà không phụ thuộc bên thứ ba.

### 1b. Nhập CV hàng loạt

**Đã xong 2026-10-16** (migration 0010; nhật ký mục 33). Khác bản kế hoạch ở bốn chỗ, đều để giữ dữ liệu cá nhân an toàn
hoặc tránh nới hạ tầng:

- **Có bước chuyên viên xác nhận.** Worker chỉ đọc họ tên / email / SĐT rồi dừng; tài khoản + CV + đơn chỉ sinh ra khi
  chuyên viên bấm xác nhận (hàm `ho_so.nhap_cv_ho`). Tạo tài khoản cho người khác phải có người chịu trách nhiệm, và
  bộ đọc tên sai thì sửa trước khi thành hồ sơ.
- **Không gộp vào tài khoản ứng viên tự đăng ký chỉ vì trùng email** — email lúc đăng ký chưa xác minh, ai đăng ký trước
  bằng email người khác sẽ nhận được CV của họ. Gộp khi trùng mã băm tệp, hoặc trùng email / SĐT với hồ sơ cũng nhập hộ;
  trùng email tự đăng ký thì bỏ qua kèm lý do. Gộp hai loại tài khoản để giai đoạn 2 (sau khi có xác minh email).
- **Tải từng tệp một request, ZIP giải nén trên trình duyệt** (thay vì một request nhiều tệp / ZIP lên server): vừa
  giới hạn 6 MB của Caddy, có tiến độ từng tệp, server không phải bung ZIP.
- **Bộ đọc họ tên** là module riêng `backend/sang_loc/ai/lien_he.py`, không sửa bộ trích (bản chép của bộ huấn luyện).

- **Luồng:** chuyên viên mở tin → "Nhập CV" → kéo thả nhiều tệp hoặc một ZIP (tối đa 50 tệp, mỗi tệp ≤ 5 MB), chọn
  nguồn → hệ thống tạo lô nhập, mỗi tệp thành một hồ sơ "do chuyên viên nhập" → worker đọc như mọi CV, lấy họ tên /
  email / số điện thoại → gộp trùng (cùng email, cùng SĐT hoặc cùng mã băm tệp) → tạo đơn, chấm điểm → màn hình kết quả lô:
  bao nhiêu hồ sơ mới, bao nhiêu trùng, bao nhiêu không đọc được email (chuyên viên nhập tay).
- **Lược đồ:**
  - `core.nguoi_dung.mat_khau_hash` cho phép NULL + cột `nguon_tai_khoan` (`tu_dang_ky`, `chuyen_vien_nhap`, `sso`,
    `quan_tri_tao`); ràng buộc: tài khoản đang hoạt động đăng nhập bằng mật khẩu thì phải có mật khẩu. Ứng viên được
    nhập ở trạng thái `cho_kich_hoat` (giá trị ENUM đã có).
  - `tuyen_dung.lo_nhap_cv` (ai nhập, khi nào, tin, nguồn, số tệp, trạng thái) và `tuyen_dung.dong_lo_nhap` (từng tệp:
    trạng thái, lý do lỗi, `cv_id`, `don_id`); `don_ung_tuyen.nguoi_nhap_id`.
  - Bộ trích cần thêm hàm lấy **họ tên** từ CV (hiện đã lấy được email, SĐT) — dòng đầu / dòng to nhất; chuyên viên sửa
    được trong màn hình kết quả.
- **Quyền:** chuyên viên không được ghi thẳng vào bảng hồ sơ của người khác. Việc tạo hồ sơ hộ đi qua hàm
  `SECURITY DEFINER` (`ho_so.nhap_cv_ho`) kiểm phạm vi phòng ban của tin. Phép thử phân quyền: chuyên viên phòng A không
  nhập được vào tin phòng B; ứng viên không gọi được hàm; dịch vụ AI vẫn chỉ đọc qua view khuyết danh.
- **Dữ liệu cá nhân:** hồ sơ nhập hộ ghi nguồn và lô nhập làm căn cứ thu thập (ứng viên đã tự gửi CV cho công ty qua
  kênh đó). Khi có email (giai đoạn 2): gửi thư báo cho ứng viên, kèm thông báo xử lý dữ liệu, link kích hoạt tài khoản
  để theo dõi đơn, và link yêu cầu xoá. Cách diễn giải căn cứ này nên hỏi lại giảng viên hướng dẫn.
- **Để sau (giai đoạn 4):** tự đọc hộp thư tuyển dụng (IMAP) — cần quyền hộp thư của khách.

**Ước lượng giai đoạn 1:** 5 – 7 buổi làm việc (1a: 2 – 3, 1b: 3 – 4).

---

## Giai đoạn 2 — Email

**Đã xong 2026-10-17** (migration 0011; nhật ký mục 35). Khác bản kế hoạch ở ba chỗ:

- **Tiến trình gửi thư riêng** (role `dis_gui_thu`), không gộp vào worker AI: dịch vụ AI không được biết ứng viên là ai,
  còn gửi thư thì phải biết địa chỉ. Mã trong đường dẫn sinh lúc gửi, database chỉ giữ mã băm.
- **Ứng tuyển nhanh tạo đơn khi người nộp bấm đường dẫn**, không phải lúc gửi biểu mẫu — hồ sơ chưa xác nhận email không
  lọt vào bảng xếp hạng; email đã có tài khoản thì chỉ gửi thư nhắc đăng nhập (không lộ email nào đã đăng ký).
- **Chưa làm thông báo trong ứng dụng** (`core.thong_bao`): chưa có màn hình nào hiện chúng; để giai đoạn 3 cùng lịch
  phỏng vấn.

- **Hàng đợi thư trong database**, cùng cách với hàng đợi chấm điểm: sự kiện (nộp đơn, đổi trạng thái, nhập hộ…) ghi
  thư vào bảng trong **cùng giao dịch** với thay đổi nghiệp vụ; worker gửi qua SMTP, thử lại khi lỗi, ghi lý do. Dùng
  lại `core.thong_bao` (đã có cột `da_gui_email`) cho thông báo trong ứng dụng.
- **Mẫu thư:** xác minh email khi đăng ký; quên mật khẩu; xác nhận đã nhận hồ sơ; thông báo cho hồ sơ được nhập hộ (kèm
  quyền riêng tư, kích hoạt tài khoản); mời phỏng vấn (giai đoạn 3); kết quả — "chưa phù hợp lần này" / trúng tuyển, chỉ
  gửi khi người bấm.
- **Ứng tuyển nhanh** từ link TopCV / LinkedIn: chỉ cần họ tên, email, CV, đồng ý xử lý dữ liệu → nhận email kích hoạt
  để theo dõi đơn. Bớt bước đăng ký đầy đủ — chỗ ứng viên từ kênh ngoài hay bỏ ngang nhất.
- **Cấu hình:** `SMTP_HOST`, `SMTP_PORT`, `SMTP_NGUOI_DUNG`, `SMTP_MAT_KHAU`, `EMAIL_GUI_TU` trong `.env`. Máy dev và
  bản trình diễn dùng **Mailpit** (một container nhận mọi thư, xem trên web) để không gửi nhầm ra ngoài.

**Ước lượng:** 2 – 3 buổi.

---

## Giai đoạn 3 — Lịch phỏng vấn và báo cáo tuyển dụng

**Đã xong 2026-10-17** (migration 0012; nhật ký mục 36). Khác bản kế hoạch ở các chỗ:

- **Không thêm bảng.** Bốn bảng phỏng vấn có từ đợt 1; thêm `lan_moi` (SEQUENCE của `.ics`), `phan_hoi_ung_vien`, mốc
  `don_ung_tuyen.ngay_vao_phong_van` cho phễu. Khi làm phát hiện bốn lỗi lược đồ có từ đợt 1 (báo cáo, Bảng 6d): ứng viên
  tự đặt được lịch thành "xong", lịch đã huỷ vẫn giữ giờ người phỏng vấn, ứng viên đọc được điểm / lý do trong quyết định,
  huỷ lịch rồi không đặt lại được vòng đó.
- **Máy trạng thái lịch kiểm ở database theo vai trò** (như đơn, tin). Thêm hai mũi tên cho chuyên viên ngoài Hình 11:
  ghi nhận ứng viên xác nhận qua điện thoại (hồ sơ nhập hộ chưa kích hoạt không tự xác nhận được), mở lại lịch đã xác
  nhận để dời giờ. Hình 11 đã vẽ lại.
- **Trúng tuyển bắt buộc đi qua quyết định** của trưởng bộ phận (database chặn mũi tên nếu thiếu); điểm trong quyết
  định do database chụp. Chưa làm kết quả "dự phòng" (`du_phong` có trong ENUM).
- **Người phỏng vấn cũng nhận thư kèm `.ics`**, không chỉ ứng viên; bỏ một người khỏi lịch đã mời thì người đó nhận thư huỷ.
- **Thông báo trong ứng dụng** (chuông) làm ở đây, như đã dời từ giai đoạn 2.
- **Giờ phỏng vấn cố định theo giờ Việt Nam** ở thư, `.ics` (ghi UTC) và mọi màn hình.
- **Xuất CSV (UTF-8 có BOM)**, Excel mở thẳng — chưa xuất `.xlsx`.
- Chưa làm: thư nhắc trước giờ phỏng vấn; job tự đánh dấu lịch quá giờ chưa ai cập nhật.

- **Lịch phỏng vấn** — bảng đã có từ đợt 1: `lich_phong_van`, `nguoi_phong_van`, `danh_gia_phong_van`,
  `quyet_dinh_tuyen_dung`, vòng đời theo Hình 11. Làm API + giao diện: chuyên viên đặt lịch (người phỏng vấn, hình thức,
  link họp hoặc địa điểm), hệ thống kiểm trùng lịch người phỏng vấn; ứng viên xác nhận / xin đổi lịch ở "Hồ sơ của tôi"
  (khung đã phác trên Hình 17); người phỏng vấn nhập đánh giá; trưởng bộ phận quyết định có đánh giá trước mặt. Thư mời
  kèm tệp `.ics` để thêm vào lịch Outlook / Google.
- **Báo cáo** (mở rộng view `tuyen_dung.v_bao_cao_vi_tri` đã có):
  - phễu tuyển dụng theo tin / phòng ban: nộp → qua sàng lọc → phỏng vấn → trúng tuyển;
  - thời gian tuyển trung bình (từ ngày đăng đến quyết định);
  - hiệu quả theo nguồn (cần 1a): số hồ sơ, tỷ lệ vào phỏng vấn, tỷ lệ trúng tuyển của từng kênh;
  - **AI so với người**: hồ sơ được mời phỏng vấn / trúng tuyển nằm ở thứ hạng nào theo công thức và theo mô hình —
    đúng dữ liệu cổng thăng cấp (mục 6.5) cần, đo trên dữ liệu thật của khách;
  - xuất Excel / CSV.

**Ước lượng:** 3 – 4 buổi.

---

## Giai đoạn 4 — Quản trị người dùng, SSO, hộp thư

**Phần màn hình quản trị đã xong 2026-11-26** (migration 0015; nhật ký mục 43). SSO và nhập từ hộp thư **chưa làm** (tuỳ
chọn). Khác bản kế hoạch ở các chỗ:

- **Mọi thao tác tài khoản qua hàm `SECURITY DEFINER`** (`moi_nhan_vien`, `dat_vai_tro_noi_bo`, `khoa_tai_khoan`,
  `gui_lai_thu_tai_khoan`) dù `dis_quan_tri` có sẵn quyền bảng: ba ràng buộc không viết được bằng GRANT — chỉ gán ba vai trò
  nội bộ, không tự gỡ quyền / tự khoá, luôn còn một quản trị viên. Đổi vai trò / khoá thì thu hồi mọi phiên.
- **Tài khoản ứng viên không kiêm vai trò nội bộ** — nhân viên muốn ứng tuyển dùng tài khoản riêng (RLS "của tôi" và "trong
  phạm vi" không chồng lên nhau trên một người).
- **"Đặt lại mật khẩu" = gửi thư**, quản trị viên không đặt mật khẩu hộ (không ai biết mật khẩu của người khác).
- **Kỹ năng đề xuất cần một nguồn:** trước đây không tiến trình nào đề xuất kỹ năng nên màn hình duyệt sẽ luôn trống — thêm nút
  "Đề xuất thêm … vào danh mục" cho chuyên viên / trưởng bộ phận (hàm `danh_muc.de_xuat_ky_nang`, vì `da_duyet` mặc định
  true). Quản trị viên duyệt, gộp thành từ đồng nghĩa, hoặc từ chối.
- Chưa làm: sửa tay từ đồng nghĩa / nhóm kỹ năng, màn hình tham số (UC-20).

- **Màn hình quản trị:** danh sách người dùng; mời nhân viên (email đặt mật khẩu); gán vai trò + phạm vi phòng ban + thời
  hạn hiệu lực; khoá / mở khoá; đặt lại mật khẩu; quản lý phòng ban; duyệt kỹ năng đề xuất (UC-19).
- **SSO (tuỳ chọn, bật bằng cấu hình):** OpenID Connect với Microsoft Entra ID hoặc Google Workspace cho nhân viên nội
  bộ, khớp theo email; vai trò vẫn quản lý trong hệ thống.
- **Nhập từ hộp thư (IMAP):** đọc thư gửi tới hộp tuyển dụng, đính kèm thành lô nhập; tiêu đề có mã tin (vd.
  `[CNTT-2026-001]`) thì gắn đúng tin.

**Ước lượng:** 3 buổi, thêm 1 – 2 buổi nếu làm SSO.

---

## Giai đoạn 5 — Sửa thông tin trích xuất

**Đã xong 2026-11-26** (migration 0014; nhật ký mục 42). Khác bản kế hoạch ở các chỗ:

- **Thêm hai cột** vào `thong_tin_trich_xuat` (`nguon_trich_xuat`, `sua_tu_id`) thay vì chỉ dùng ENUM nguồn ở `cv_ky_nang` —
  bản trích mới phải biết ai làm ra và sửa từ bản nào. Sửa qua hàm `SECURITY DEFINER` `ho_so.sua_trich_xuat`; thu lại quyền
  ghi thẳng mà ứng viên / chuyên viên có từ đợt 1 (sửa là mất bản AI).
- **Chỉ sửa bốn thứ bước chấm dùng** (số năm, bậc học, kỹ năng trong danh mục, ngoại ngữ), không sửa từng dòng kinh nghiệm /
  học vấn — bộ trích chỉ đọc ra con số, không đọc ra dòng.
- Ứng viên sửa được cả sau khi nộp, trừ khi CV đã dùng cho đơn vào vòng phỏng vấn; giữ cờ kiểm tra tay của bản AI và hiện dấu
  "✎ Tự khai". Chuyên viên sửa thì gỡ cờ, và khai được cho CV hệ thống không đọc được (OCR hỏng).
- **Chưa làm:** dùng các cặp "AI đọc / người sửa" để sửa luật bộ trích và làm nhãn huấn luyện.

- API tạo **bản trích mới** với nguồn `chuyen_vien_bo_sung` / `ung_vien_sua` (ENUM đã có) — không ghi đè bản của AI;
  đơn tự chấm lại. Giao diện: khung bên phải Hình 15 (chuyên viên), bước 2 Hình 16 (ứng viên, trước khi nộp).
- Mỗi lần sửa là một cặp "AI đọc / người sửa" — nhãn người cho bộ trích và cho vòng huấn luyện sau.

**Ước lượng:** 2 buổi.

---

## Tổng thể

| Giai đoạn | Nội dung | Ước lượng | Phụ thuộc |
|---|---|---|---|
| 1 | Trang tuyển dụng công khai, link theo kênh, nhập CV hàng loạt | 5 – 7 buổi | — |
| 2 | Email, ứng tuyển nhanh | 2 – 3 buổi | thư cho hồ sơ nhập hộ cần 1b |
| 3 | Lịch phỏng vấn, báo cáo | 3 – 4 buổi | thư mời cần 2; báo cáo nguồn cần 1a |
| 4 | Quản trị người dùng, SSO, hộp thư | 3 – 5 buổi | thư mời nhân viên cần 2 |
| 5 | Sửa thông tin trích xuất | 2 buổi | — (làm chen được bất cứ lúc nào) |

Mỗi giai đoạn xong: cập nhật lên máy chủ Ubuntu (nhật ký mục 31), mở rộng `frontend/e2e/` và bộ dữ liệu trình diễn
(`tools/trinh_dien/` — thêm hồ sơ nhập từ TopCV, lịch phỏng vấn, thư trong Mailpit), cập nhật báo cáo: use case mới,
ERD (mục 6.3, trang 4 và 8 của sơ đồ), DFD mức 1 (mục 6.10, trang 13), Bảng 5, mục 8 – 9.
