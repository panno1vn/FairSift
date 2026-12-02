# Tổng quan dự án — Đề tài 70: Hệ thống sàng lọc CV hỗ trợ nhà tuyển dụng có tích hợp AI

> Bản để **review**: gom kiến trúc, tech stack, phần AI, bảo mật, kiểm thử, triển khai và những điểm đáng giá nhất của đồ
> án vào một chỗ. Viết ngày 2026-10-20 từ mã nguồn, cuốn đồ án (`docs/BaoCao_DoAn_DeTai70.md`), các README và nhật ký
> công việc. Muốn đọc chi tiết hơn thì xem cột "Ở đâu" trong từng bảng.
>
> FairSift — dự án cá nhân của Trần Đăng Khôi, môn Phân tích và Thiết kế Hệ thống Thông tin (PTIT).

---

## Mục lục

0. [Đọc nhanh trong 5 phút](#0-đọc-nhanh-trong-5-phút)
1. [Bài toán và người dùng](#1-bài-toán-và-người-dùng)
2. [Những thứ có giá trị nhất](#2-những-thứ-có-giá-trị-nhất)
3. [Kiến trúc](#3-kiến-trúc)
4. [Tech stack](#4-tech-stack)
5. [Cơ sở dữ liệu](#5-cơ-sở-dữ-liệu)
6. [Bảo mật và phân quyền](#6-bảo-mật-và-phân-quyền)
7. [Phần AI lúc vận hành](#7-phần-ai-lúc-vận-hành)
8. [Dữ liệu và huấn luyện mô hình (ngoại tuyến)](#8-dữ-liệu-và-huấn-luyện-mô-hình-ngoại-tuyến)
9. [Mã nguồn](#9-mã-nguồn)
10. [Triển khai và vận hành](#10-triển-khai-và-vận-hành)
11. [Kiểm thử](#11-kiểm-thử)
12. [Tài liệu, sơ đồ và sản phẩm bàn giao](#12-tài-liệu-sơ-đồ-và-sản-phẩm-bàn-giao)
13. [Hạn chế đã biết](#13-hạn-chế-đã-biết)
14. [Chỗ báo cáo đang lệch với hệ thống — nên sửa trước khi nộp](#14-chỗ-báo-cáo-đang-lệch-với-hệ-thống--nên-sửa-trước-khi-nộp)
15. [Việc còn dở và lộ trình](#15-việc-còn-dở-và-lộ-trình)
16. [Câu hỏi có thể gặp khi bảo vệ](#16-câu-hỏi-có-thể-gặp-khi-bảo-vệ)
17. [Bản đồ tệp: muốn xem X thì mở Y](#17-bản-đồ-tệp-muốn-xem-x-thì-mở-y)

---

## 0. Đọc nhanh trong 5 phút

**Là gì.** Ứng dụng web giúp phòng nhân sự của doanh nghiệp Việt Nam (200 – 2.000 nhân sự) đọc CV (PDF, Word, ảnh chụp /
bản quét), trích học vấn – kinh nghiệm – kỹ năng – ngoại ngữ, đối chiếu với tiêu chí của tin tuyển dụng, **xếp hạng kèm
giải thích**, rồi đi tiếp tới lịch phỏng vấn, phiếu đánh giá và quyết định tuyển dụng.

**Ba nguyên tắc xuyên suốt** — mọi quyết định thiết kế đều quay về đây:

1. **AI chỉ đề xuất điểm và thứ hạng, không tự động loại ứng viên.** Được bảo đảm ở tầng cơ sở dữ liệu (trigger máy trạng
   thái), không chỉ ở giao diện.
2. **Không gọi dịch vụ AI bên ngoài lúc vận hành.** OCR, embedding, mô hình xếp hạng đều chạy tại chỗ trên CPU; dữ liệu
   ứng viên không rời máy chủ.
3. **Phân quyền nằm trong cơ sở dữ liệu.** Role PostgreSQL + `GRANT` theo cột + Row Level Security; dịch vụ AI chỉ đọc
   được hồ sơ đã che danh tính.

**Trạng thái (2026-10-20).**

| Hạng mục | Tình trạng |
|---|---|
| Phân tích – thiết kế | Xong: 28 use case, 18 trang sơ đồ, cuốn đồ án 6 chương (152 trang) theo mẫu giảng viên, bìa đã điền |
| Hệ thống | Chạy được đủ luồng cho ứng viên, chuyên viên tuyển dụng, trưởng bộ phận; 25/28 use case hoàn thành 100%; danh mục kỹ năng 90%, tham số 90%, nhật ký / sao lưu 70% |
| Đợt cải tiến 2 | Giai đoạn 1 – 3 xong (trang công khai + link theo kênh, nhập CV hàng loạt, email + ứng tuyển nhanh, lịch phỏng vấn + `.ics`, quyết định, báo cáo). Giai đoạn 5 (sửa thông tin trích xuất, 0014) và phần màn hình quản trị của giai đoạn 4 (0015) xong 2026-11-26; 0016 – 0017 (tham số, dọn hồ sơ hết hạn và tệp lô nhập, ứng viên tự xoá dữ liệu, quyết định dự phòng, sửa danh mục kỹ năng, xuất `.xlsx`) xong 2026-11-27; 0018 nhập CV từ hộp thư (IMAP) và đăng nhập một lần cho nhân viên (OpenID Connect, không đổi lược đồ) xong cùng ngày |
| Mô hình AI | Huấn luyện 3 vòng; hơn công thức đối chứng có ý nghĩa thống kê trên CV thật, nhưng **mới qua 3/6 tiêu chí** của cổng thăng cấp → công thức vẫn là cột chính, mô hình là cột "gợi ý". Vòng 4 (14 CV thật mới, nhãn của 2 người làm tuyển dụng): mô hình 0,929 / công thức 0,891, chưa có ý nghĩa thống kê, qua 2/6 → giữ nguyên |
| Triển khai | Docker Compose; đang chạy trên máy chủ riêng (devbox, Ubuntu) với HTTPS công khai qua Tailscale Funnel, sao lưu mã hoá hằng ngày kéo về ổ E: |

**Số liệu nhanh.**

| | |
|---|---|
| Cơ sở dữ liệu | 42 bảng / 5 schema, 14 view, 130 chỉ mục, 93 `CHECK`, 71 khoá ngoại, 42 trigger, 81 chính sách RLS, 19 migration |
| Phân quyền | 8 role nghiệp vụ + role kỹ thuật; 37 phép thử phân quyền SQL, đều đạt |
| Kiểm thử | 37 phép thử SQL + 70 pytest + 24 Vitest + kịch bản đầu-cuối Playwright 9 bước |
| Mã nguồn | Backend ~5.200 dòng Python (+1.400 dòng test), giao diện ~5.000 dòng TS/TSX, lược đồ ~5.800 dòng, công cụ ~14.000 dòng |
| AI | Từ điển 564 kỹ năng / 782 từ đồng nghĩa; e5 768 chiều; LightGBM lambdarank 21 đặc trưng; chấm 1.000 hồ sơ 0,19 giây |
| Dữ liệu huấn luyện | 199 tin tuyển dụng (12 nhóm nghề), 1.856 CV tổng hợp, 174 CV thật (có đồng ý), 8.551 cặp huấn luyện |

---

## 1. Bài toán và người dùng

| Đối tượng | Role PostgreSQL | Làm gì |
|---|---|---|
| Ứng viên | `dis_ung_vien` | Xem tin, tải CV, kiểm tra thông tin hệ thống đọc được, nộp đơn, theo dõi trạng thái (không thấy điểm), xác nhận lịch phỏng vấn, đồng ý / từ chối nhận việc |
| Chuyên viên tuyển dụng | `dis_tuyen_dung` | Tạo tin, khai tiêu chí + trọng số, đăng lên kênh khác, nhập CV hàng loạt, xem bảng xếp hạng + giải thích, xử lý hồ sơ "cần kiểm tra tay", đặt lịch phỏng vấn, báo cáo |
| Trưởng bộ phận | `dis_truong_bo_phan` | Duyệt tin, viết phiếu đánh giá, ra quyết định tuyển dụng |
| Quản trị viên | `dis_quan_tri` | Tài khoản, danh mục, tham số, nhật ký (chỉ **đọc** dữ liệu tuyển dụng) |
| Dịch vụ AI (tự động) | `dis_dich_vu_ai` | Bóc tách, trích xuất, chấm hai nguồn, xếp hạng, sinh giải thích |
| Khách (chưa đăng nhập) | `dis_khach` | Chỉ đọc 2 view tin công khai (người bấm link từ TopCV, LinkedIn…) |

**Quy trình 7 bước:** chuyên viên tạo tin + tiêu chí → trưởng bộ phận duyệt → ứng viên nộp CV → AI bóc tách, trích xuất →
AI chấm, xếp hạng, giải thích → chuyên viên rà và mời phỏng vấn → phỏng vấn, phiếu, quyết định (người quyết định).

**Ngoài phạm vi (có chủ đích):** tự động loại / tuyển; gọi AI bên ngoài; tính lương, HRM, ERP; app di động gốc.

---

## 2. Những thứ có giá trị nhất

Đây là phần nên nhấn khi trình bày / bảo vệ — mỗi điểm đều có bằng chứng chạy được, không chỉ nằm trên giấy.

| # | Điểm | Vì sao đáng giá | Bằng chứng |
|---|---|---|---|
| 1 | **"AI không tự loại" là ràng buộc của database** | Trigger `kiem_tra_trang_thai_don` kiểm mũi tên trạng thái theo role đang `SET ROLE`. Dịch vụ AI chỉ có 3 mũi tên (`moi_nop → dang_sang_loc → da_cham_diem / can_kiem_tra_tay`), không mũi tên nào tới `khong_trung_tuyen`. Kết quả sau phỏng vấn (trúng tuyển, và từ 0019 cả không trúng tuyển) bắt buộc có dòng `quyet_dinh_tuyen_dung` của trưởng bộ phận | Phép thử SQL 20; `test_trang_thai.py` so **440 cặp (role, từ, đến)** giữa bảng Python và trigger |
| 2 | **Che danh tính bằng quyền, không bằng `if`** | `dis_dich_vu_ai` không đọc được bảng tài khoản, chỉ đọc vài cột kỹ thuật; bước trích đặc trưng và chấm điểm chỉ đọc qua `ho_so.v_ho_so_khuyet_danh` (bỏ tên, tuổi, giới tính, ảnh, tên công ty cũ). Lỗi lập trình cũng không làm lộ nhân khẩu học vào mô hình | Phép thử 6, 7, 14 — phép thử 14 đọc `pg_depend` để chắc hàm `dac_trung_xep_hang()` chỉ phụ thuộc view khuyết danh |
| 3 | **Phân quyền hai tầng, có thử từng ranh giới** | Pool đăng nhập bằng `dis_app` (`NOINHERIT`, trắng quyền), mỗi giao dịch `SET LOCAL ROLE` + `app.nguoi_dung_id`; 81 chính sách RLS; quyền theo cột (ứng viên không đọc được cột điểm). Đã vấp đúng bẫy `INHERIT` mặc định của PostgreSQL và có phép thử chặn | 37 phép thử `db/tests/kiem_thu_rls.sql`; `test_csdl.py` (quyền không rò sang request sau trên cùng kết nối pool) |
| 4 | **AI chạy 100% tại chỗ** | Không phụ thuộc mạng / hạn mức, chi phí AI vận hành bằng 0, cùng hồ sơ + cùng phiên bản mô hình luôn ra cùng điểm (tái lập, tra soát được). Worker đặt `HF_HUB_OFFLINE=1`, trọng số e5 nạp lúc build image | `deploy/Dockerfile`, `compose.yaml`; DFD mức 0 không có luồng nào mang nội dung CV ra ngoài |
| 5 | **Hai nguồn chấm song song + cổng thăng cấp** | Mỗi đơn có 2 dòng điểm (`nguon_cham = cong_thuc / mo_hinh`). Mô hình chỉ lên cột chính khi: NDCG@20 hơn công thức, **không thiên lệch hơn** công thức (cận trên khoảng tin cậy 95% ≤ 5 điểm %, so trong cùng số năm kinh nghiệm), chấm 1.000 hồ sơ < 2 giây. Mô hình chưa qua → hệ thống tự giữ công thức làm cột chính | Bảng 3.32, `tuyen_dung.v_doi_chung_xep_hang`, chỉ mục `phien_ban_dang_dung_uq` |
| 6 | **Giải thích không thể lệch với điểm** | Câu giải thích dựng theo mẫu từ đóng góp đặc trưng đã lưu (`chi_tiet_diem_ky_nang.diem_dong_gop`), không sinh tự do. Mỗi kỹ năng ghi rõ khớp bằng tên chuẩn (1,0), từ đồng nghĩa (0,9) hay ngữ nghĩa (cosine) | Màn hình chi tiết hồ sơ; mục III.VIII.3 |
| 7 | **Phương pháp đánh giá mô hình nghiêm túc** | Tiêu chí và ngưỡng chốt **trước** khi có nhãn; bước chấm chỉ chạy **một lần**; đóng băng dữ liệu bằng sha256; kiểm định chéo theo tin; khoảng tin cậy bootstrap theo tin; tập kiểm tra CV thật chia trước khi ai đọc; ghi trung thực "KHÔNG ĐẠT" thay vì chỉnh ngưỡng | Mục III.VIII.4.d – h, Bảng 3.36 – 3.48 |
| 8 | **Chống rò rỉ nhãn khi dùng LLM sinh dữ liệu** | Thứ tự 8 bước + 3 ràng buộc: CV sinh theo nhóm nghề không nhìn tin cụ thể; từ điển dựng từ tin chứ không từ CV; bộ gán nhãn chạy phiên mới, đọc CV đã che. Tự phát hiện và báo cáo rò rỉ qua tham số sinh (2 tham số đã cho NDCG 0,830), rồi sửa ở vòng 3 | Bảng 3.35, 3.38 |
| 9 | **Bản chụp hiển thị chống thiên lệch vị trí** | Mỗi lần chuyên viên mở bảng xếp hạng, ghi lại họ thấy đơn nào ở hạng mấy, sắp theo cột nào, mô hình nào (`audit.lan_xem_xep_hang`). Quyết định "mời phỏng vấn" sau này thành nhãn người đã trừ được thiên lệch "đứng đầu nên được gọi" | Phép thử 23; giao diện không tự tải lại bảng định kỳ để không ghi rác |
| 10 | **Hàng đợi và thư nằm trong PostgreSQL** | Worker lấy việc bằng `FOR UPDATE SKIP LOCKED` (nhiều worker không nhận trùng, chịu RLS như mọi dữ liệu) — bỏ Redis/RabbitMQ. Thư xếp vào `core.thu_cho_gui` **trong cùng giao dịch** với sự kiện (outbox): thay đổi không thành thì không có thư, SMTP hỏng thì không mất thư; tiến trình gửi riêng với role riêng | `worker/__main__.py`, `gui_thu/__init__.py`, phép thử 27 |
| 11 | **Thiết kế và hệ thống không lệch nhau** | Tên trạng thái / bảng / hàm trên sơ đồ là tên thật trong code; sơ đồ sinh bằng code (`build_diagrams.py`), xuất PNG bằng viewer thật của draw.io; báo cáo build bằng script; mỗi migration thử trên bản sao DB thật: nâng, hạ, nâng lại, **so toàn bộ định nghĩa** với bản dựng mới | `tools/`, `db/tests/so_dinh_nghia.sql` |
| 12 | **Luật Bảo vệ dữ liệu cá nhân 2025 thành chức năng** (thiết kế theo Nghị định 13/2023, luật mới thay từ 01/01/2026) | Ô đồng ý khi đăng ký / kích hoạt; thời hạn lưu + hàm ẩn danh hoá hồ sơ hết hạn; nhật ký mỗi lần mở CV gốc; hồ sơ nhập hộ ghi nguồn thu thập; không cào CV thật trên mạng; dữ liệu trình diễn hoàn toàn hư cấu; CV thật không bao giờ lên máy chủ / Kaggle | `audit.nhat_ky_truy_cap_cv`, `core.an_danh_ho_so_het_han()`, `tools/trinh_dien/` |
| 13 | **Bảo mật tài khoản và đường không đăng nhập** | argon2id; JWT 15 phút; refresh token chỉ lưu SHA-256, xoay vòng, dùng lại là thu hồi mọi phiên; khoá 15 phút sau 5 lần sai; quên mật khẩu / ứng tuyển nhanh trả lời **như nhau** dù email có tài khoản hay không; mã trong thư dùng một lần, chỉ lưu băm; giới hạn tần suất theo IP | `bao_mat.py`, `test_xac_thuc.py`, `test_thu.py`, phép thử 17, 27 |
| 14 | **Vận hành như hệ thống thật** | Container `read_only`, không root, `no-new-privileges`; Caddy HTTPS + CSP + HSTS, chỉ tin `X-Forwarded-For` từ dải Docker; mọi cổng bind `127.0.0.1`; systemd tự lên khi bật máy; sao lưu gpg hằng ngày, **đã thử khôi phục thật** và so số đếm | `compose.yaml`, `deploy/` |
| 15 | **Lỗi được tìm ra và chặn lại bằng phép thử** | Các lỗi lược đồ chỉ lộ ra khi có code thật chạy qua hoặc khi rà soát nghiệp vụ (trigger đọc `NEW` ở mức câu lệnh, khoá ngoại không chịu RLS, ứng viên tự đặt lịch thành "hoàn thành", bảng xếp hạng 11 giây → < 2 giây…); mỗi lỗi có migration sửa + phép thử riêng | Bảng 5.5 của cuốn đồ án |

---

## 3. Kiến trúc

### 3.1. Sơ đồ khi chạy

```
  Trình duyệt ──HTTPS──▶ web (Caddy 2.10)  ── phục vụ React đã build (dist/)
                           │ /api/*  (cùng nguồn gốc → không cần CORS)
                           ▼
  ┌──────────────────┐  dis_app + SET LOCAL ROLE <role>    ┌─────────────────────────────────┐
  │ api  (FastAPI)   ├────────────────────────────────────▶│ db: PostgreSQL 18 + pgvector    │
  └───────┬──────────┘                                     │  role, GRANT theo cột, RLS,     │
          │ volume "tep" (CV gốc)                          │  trigger, view, hàng đợi        │
  ┌───────┴──────────┐  SET LOCAL ROLE dis_dich_vu_ai      │                                 │
  │ worker (AI)      ├────────────────────────────────────▶│                                 │
  │ PDFium · DOCX ·  │                                     │                                 │
  │ Tesseract · e5 · │  ← không gọi ra mạng                │                                 │
  │ LightGBM (CPU)   │                                     │                                 │
  └──────────────────┘                                     │                                 │
  ┌──────────────────┐  SET LOCAL ROLE dis_gui_thu         │                                 │
  │ gui_thu          ├────────────────────────────────────▶│  core.thu_cho_gui               │
  └───────┬──────────┘                                     └─────────────────────────────────┘
          │ SMTP (của khách hàng; máy dev / trình diễn: Mailpit)
          ▼
  trien_khai: job chạy một lần mỗi lần cài / cập nhật (cài mới hoặc alembic upgrade, nạp danh mục, đăng ký mô hình)
```

### 3.2. Các tầng

| Tầng | Thành phần | Ghi chú |
|---|---|---|
| Trình bày | SPA React + TypeScript | Access token chỉ trong bộ nhớ; refresh token trong cookie `httpOnly`, `SameSite=Strict`, chỉ gửi tới `/api/xac-thuc` |
| Cổng vào | Caddy | HTTPS tự động (Let's Encrypt khi có tên miền), header bảo mật, giới hạn thân request 6 MB |
| Nghiệp vụ | Một ứng dụng FastAPI chia router theo nghiệp vụ | Xác thực, tin, tiêu chí, CV, đơn, xếp hạng, công khai, nhập CV, phỏng vấn, thông báo, báo cáo |
| Hàng đợi | Chính các bảng PostgreSQL | `SELECT … FOR UPDATE SKIP LOCKED`; mỗi vị trí một worker chấm tại một thời điểm (advisory lock) |
| AI | Worker (tiến trình riêng, image riêng) | Mô hình nạp một lần lúc khởi động; tăng tải bằng `--scale worker=N` |
| Dữ liệu | PostgreSQL 18, pgvector 0.8, volume tệp CV | Phân quyền ngay trong CSDL |
| Bên ngoài | Chỉ SMTP | Lời mời lịch đi bằng tệp `.ics` đính kèm thư — không gọi API lịch nào |

### 3.3. Các tiến trình

| Tiến trình | Lệnh | Việc |
|---|---|---|
| API | `uvicorn sang_loc.api.ung_dung:app` | Mọi endpoint dưới `/api` |
| Worker AI | `python -m sang_loc.worker` | Đọc liên hệ cho lô nhập → bóc tách → trích xuất → chấm hai nguồn → xếp hạng |
| Gửi thư | `python -m sang_loc.gui_thu` | Hàng đợi thư → SMTP; thử lại sau 1, 5, 15, 60 phút, tối đa 5 lần |
| Quản lý | `python -m sang_loc.quan_ly dang-ky-mo-hinh <gói>` | Đăng ký / bật gói mô hình |
| Triển khai | `deploy/trien_khai.sh` (container `trien_khai`) | Dựng / nâng database, nạp từ điển kỹ năng, đặt mật khẩu role, đăng ký mô hình, tạo phân mảnh nhật ký, ẩn danh hồ sơ quá hạn |

### 3.4. Một CV đi qua hệ thống (rút gọn từ 12 bước của Hình 3.5)

1. Ứng viên tải CV → API kiểm định dạng bằng **chữ ký tệp** (không theo đuôi), ≤ 5 MB, lưu volume, ghi `ho_so_cv`.
2. Ứng viên xem thông tin hệ thống đọc được (trường không chắc tô vàng) rồi nộp → `don_ung_tuyen` ở `moi_nop`, thư xác
   nhận xếp hàng đợi cùng giao dịch. **Trả lời ngay** — phần AI chạy nền (ranh giới bất đồng bộ).
3. Worker nhận việc (`SKIP LOCKED`) → đọc tệp: PDF bằng PDFium, DOCX, ảnh bằng Tesseract (tiếng Việt).
4. Trích xuất: chia khối theo tiêu đề, khớp từ điển + biểu thức chính quy → `thong_tin_trich_xuat` (+ độ tin cậy). Dưới
   0,75 → cờ `can_kiem_tra_tay`, **không loại**.
5. Sinh vector e5 cho CV đã che danh tính (pgvector).
6. Trích 21 đặc trưng qua `tuyen_dung.dac_trung_xep_hang()` — **chỉ** qua view khuyết danh.
7. Chấm hai nguồn → hai dòng `ket_qua_cham_diem` + `chi_tiet_diem_ky_nang`; đơn sang `da_cham_diem`.
8. Chuyên viên mở bảng xếp hạng (ghi bản chụp hiển thị) → quyết định của **người**.

### 3.5. Quyết định kiến trúc và lý do

| Chọn | Thay cho | Lý do |
|---|---|---|
| Hàng đợi bằng bảng PostgreSQL | Redis Queue / RabbitMQ (bản thiết kế đầu) | Bớt một thành phần phải vận hành; việc nằm trong giao dịch và chịu RLS |
| SQLAlchemy **Core**, SQL tường minh | ORM | Nhiều bảng chỉ cấp quyền theo cột; `INSERT … RETURNING` của ORM đọc lại mọi cột nên vấp quyền |
| Một đường mở kết nối duy nhất `csdl.giao_dich(role, …)` | Mỗi chỗ tự mở | Hết giao dịch thì role + danh tính tự hết; code lỡ `commit()` giữa chừng thì chạy bằng `dis_app` trắng quyền → hỏng theo hướng an toàn |
| Dependency `scope="function"` | Mặc định | COMMIT xong mới trả response — commit hỏng thì không trả 200 |
| Outbox thư trong DB + tiến trình gửi riêng | Gửi SMTP từ API | Không mất thư, không gửi thư cho thay đổi bị rollback; role gửi thư khác role AI (AI không được biết ứng viên là ai) |
| Image `api` không có torch | Một image chung | API nhẹ, khởi động nhanh; nặng nằm ở `worker` |
| Lời mời lịch bằng `.ics` | API Google / Outlook Calendar | Không có tích hợp ngoài nào phải giữ khoá; `SEQUENCE` = `lan_moi` để đổi giờ thì lịch người nhận thay sự kiện cũ |
| LightGBM lambdarank | Tinh chỉnh mô hình ngôn ngữ | Học từ vài trăm mẫu, chạy CPU vài giây, **phân rã được điểm thành đóng góp đặc trưng** (cần cho giải thích) |
| Trích xuất bằng từ điển + luật | Mô hình học sâu / LLM | Giải thích được từng kết quả, tự biết chỗ không chắc, nhanh, không gọi ra ngoài |
| Nút chuyển trạng thái lấy từ `chuyen_duoc` của API | Chép bảng mũi tên sang TypeScript | Một nguồn sự thật (bảng Python = trigger DB) |

---

## 4. Tech stack

Phiên bản ghim đúng bản đã chạy phép thử.

| Tầng | Công nghệ |
|---|---|
| Cơ sở dữ liệu | PostgreSQL 18, pgvector 0.8.1 (image `pgvector/pgvector:0.8.1-pg18`), `citext`, `unaccent` (schema `ext`) |
| Lược đồ, migration | SQLAlchemy 2.0.54 (khai báo bảng), psycopg 3.3.5, Alembic 1.20.0 |
| API | Python 3.14, FastAPI 0.143.1, Uvicorn 0.54 (uvloop, httptools), Pydantic 2.14, pydantic-settings, argon2-cffi, bcrypt, PyJWT |
| Worker AI | pypdfium2 5.14 (PDF), python-docx 1.2, Tesseract 5 + gói tiếng Việt (OCR), Pillow, sentence-transformers 6.1 + `intfloat/multilingual-e5-base`, torch 2.14 CPU, LightGBM 4.7, NumPy 2.5 |
| Giao diện | React 19.3, TypeScript 7.0, Vite 8.3, React Router 7.18, TanStack Query 5.104, fflate (giải nén ZIP trên trình duyệt), qrcode; CSS tự viết |
| Cổng vào | Caddy 2.10 (HTTPS tự động, reverse proxy, phục vụ tĩnh) |
| Triển khai | Docker Compose (7 dịch vụ), Dockerfile nhiều target, systemd, Tailscale Serve / Funnel, Mailpit 1.31 (hộp thư giả) |
| Sao lưu | `pg_dump` / `pg_restore`, gpg AES256, PowerShell + Task Scheduler (kéo về Windows) |
| Kiểm thử | pytest 9.1 + httpx, Vitest 5, Playwright (trình duyệt thật), kịch bản SQL |
| Huấn luyện (ngoại tuyến) | Ollama + `qwen3:8b` (laptop RTX 4060 8 GB), `qwen3:14b` trên Kaggle (2 × T4), `qwen2.5vl:7b` (đọc ảnh CV thật), LightGBM, e5 |
| Tài liệu, sơ đồ | draw.io / diagrams.net + MCP server `@drawio/mcp`; script Python thuần sinh `.drawio`, `.docx`, `.pptx`; LibreOffice (Docker `gotenberg/gotenberg:8`) xuất PDF |

---

## 5. Cơ sở dữ liệu

### 5.1. Nguồn duy nhất và cách dựng

```
db/models/*.py   bảng, cột, ràng buộc, chỉ mục, ENUM, domain (SQLAlchemy)
db/ddl/*.sql     role, hàm, trigger, view, GRANT, RLS, phân mảnh
        │  python3 tools/build_sql.py
        ▼
db/sql/*.sql     KẾT QUẢ SINH RA — thứ psql chạy (không sửa tay)
        │  ./db/install.sh --lam-lai --co-du-lieu-mau
        ▼
PostgreSQL       psql -f db/tests/kiem_thu_rls.sql   (33 phép thử)
```

Database đã cài thì nâng bằng Alembic. Autogenerate chỉ thấy bảng / chỉ mục nên hàm, RLS, `GRANT` viết tay vào revision và
so bằng `db/tests/so_dinh_nghia.sql`.

### 5.2. Năm schema

| Schema | Nội dung |
|---|---|
| `core` | Tài khoản, phiên, vai trò – quyền (RBAC có phạm vi phòng ban + thời hạn), thông báo, hàng đợi thư, mã xác thực |
| `danh_muc` | Kỹ năng, từ đồng nghĩa, nhóm kỹ năng, quy đổi bậc học / chứng chỉ ngoại ngữ, tham số hệ thống, phiên bản mô hình |
| `ho_so` | CV, thông tin trích xuất (1 – N, cờ `la_ban_moi_nhat`), học vấn, kinh nghiệm, ngoại ngữ, kỹ năng CV, vector |
| `tuyen_dung` | Tin, tiêu chí, đơn, kết quả chấm (2 dòng / đơn), chi tiết điểm kỹ năng, lịch phỏng vấn, người phỏng vấn, phiếu, quyết định, lô nhập CV |
| `audit` | Nhật ký hoạt động (phân mảnh theo tháng, chỉ ghi thêm), nhật ký truy cập CV, bản chụp bảng xếp hạng, thống kê thiên lệch, phản hồi "báo sai" |

### 5.3. Mười sáu migration

| # | Nội dung | # | Nội dung |
|---|---|---|---|
| 0001 | Khởi tạo | 0008 | Hiệu năng RLS (bảng xếp hạng 11 s → < 2 s) |
| 0002 | Hai nguồn chấm (công thức / mô hình) | 0009 | Trang tuyển dụng công khai, `dis_khach`, kênh ứng tuyển |
| 0003 | Hàm trích đặc trưng qua view khuyết danh | 0010 | Nhập CV hàng loạt |
| 0004 | Ứng viên không thấy điểm (quyền theo cột) | 0011 | Email, hàng đợi thư, mã xác thực, ứng tuyển nhanh |
| 0005 | Ứng viên đọc được tin đã nộp sau khi đóng | 0012 | Lịch phỏng vấn, phiếu, quyết định, báo cáo |
| 0006 | Backend: xác thực, trích xuất | 0013 | Role sao lưu `BYPASSRLS` (để `pg_dump` chạy) |
| 0007 | Siết ràng buộc, bản chụp hiển thị | 0014 | Sửa thông tin trích xuất: bản mới đứng tên người sửa, giữ bản AI |
| | | 0015 | Quản trị người dùng (mời, vai trò, khoá), đề xuất kỹ năng |
| | | 0016 | Tham số có hiệu lực, dọn hồ sơ hết hạn lưu (xoá tệp), thư nhắc phỏng vấn |

Vị trí hiện tại (2026-11-26): stack Docker dev ở 0016; database thật trên máy dev và devbox ở 0015 (nâng phải hỏi trước).

### 5.4. Ràng buộc nghiệp vụ nằm trong database (chọn lọc)

- Một ứng viên một đơn đang xử lý cho mỗi vị trí — chỉ mục duy nhất từng phần.
- Tổng trọng số tiêu chí = 100% — `CONSTRAINT TRIGGER` hoãn tới `COMMIT`.
- Đổi tiêu chí → mọi đơn đã chấm của tin tự quay về `dang_sang_loc` để chấm lại.
- Một người phỏng vấn không ngồi hai buổi trùng giờ — `EXCLUDE` trên khoảng thời gian (lịch huỷ / xong thì trả giờ).
- Chỉ người được phân công mới viết được phiếu — khoá ngoại ghép `(lich_id, nguoi_danh_gia_id)`.
- Hồ sơ "không đạt tiêu chí bắt buộc" phải kèm lý do — `CHECK` trên mảng `ly_do_khong_dat`; hồ sơ **vẫn ở trong danh sách**.
- Điểm trong quyết định tuyển dụng do trigger chụp, ứng dụng không gửi lên được.

> **Bẫy cần nhớ:** `ket_qua_cham_diem` có **hai dòng cho mỗi đơn**. Mọi `JOIN` theo `la_ban_moi_nhat` phải kèm điều kiện
> `nguon_cham`, nếu không số dòng nhân đôi.

---

## 6. Bảo mật và phân quyền

### 6.1. Hai tầng

- **Tầng ứng dụng** — "thấy menu / nút nào": `VaiTro`, `Quyen`, `VaiTro_Quyen`, `NguoiDung_VaiTro` (một người nhiều vai
  trò, có phạm vi phòng ban và thời hạn hiệu lực → uỷ quyền tạm không phải sửa dữ liệu gốc).
- **Tầng cơ sở dữ liệu** — "đụng được bảng, cột, dòng nào": mỗi request chạy

  ```sql
  SET LOCAL ROLE dis_tuyen_dung;
  SELECT set_config('app.nguoi_dung_id', '<uuid>', true);
  ```

  `dis_app` phải `NOINHERIT` và mọi membership cấp `WITH INHERIT FALSE` — mặc định của PostgreSQL ngược lại, khi đó
  `dis_app` gom quyền của cả 5 vai trò (phép thử 13).

### 6.2. Role kỹ thuật

| Role | Vai trò |
|---|---|
| `dis_owner` | Chủ mọi đối tượng, chủ các hàm `SECURITY DEFINER` (không phải superuser) |
| `dis_app` | Role đăng nhập của pool; tự nó chỉ gọi được 6 hàm xác thực + vài hàm đường không đăng nhập |
| `dis_gui_thu` | Chỉ thấy hàng đợi thư; không đọc bảng người dùng / bảng mã; chỉ ghi mã băm cho thư đang gửi |
| `dis_bao_cao` / `dis_bi` | Chỉ đọc qua view tổng hợp |
| `dis_sao_luu` | Chỉ đọc mọi thứ (kể cả bảng có RLS) để `pg_dump`; không ghi được gì (phép thử 29) |

### 6.3. Sáu chỗ siết chặt nhất

1. Dịch vụ AI không biết ứng viên là ai (view khuyết danh, quyền theo cột).
2. Không role nào ngoài AI sửa được điểm — muốn đổi thì đổi tiêu chí rồi chấm lại (có nhật ký).
3. Nhật ký chỉ ghi thêm, ghi bằng trigger `SECURITY DEFINER`, lọc bỏ mã băm mật khẩu / token.
4. Phạm vi phòng ban lọc bằng RLS ngay lúc truy vấn.
5. Máy trạng thái kiểm theo vai trò ở trigger.
6. Bản chụp hiển thị chỉ ghi qua hàm, người xem lấy từ phiên.

### 6.4. Các đường nhạy cảm

| Đường | Cách khoá |
|---|---|
| Khách chưa đăng nhập | `dis_khach` không có quyền trên bảng nào; chỉ đọc 2 view `security definer` (tin đang đăng, còn hạn, không có trọng số); 120 yêu cầu / phút / IP |
| Nhập CV hộ ứng viên | Chuyên viên chỉ thêm lô vào tin trong phạm vi, chỉ đổi dòng sang "bỏ qua"; worker chỉ **ghi** họ tên / email / SĐT, không đọc lại; tạo tài khoản + CV + đơn chỉ qua `ho_so.nhap_cv_ho`; không gộp vào tài khoản tự đăng ký chưa xác minh email (tránh chiếm CV người khác) |
| Thư và mã một lần | Mã sinh lúc gửi, DB chỉ giữ SHA-256 (`CHECK octet_length = 32`), có hạn, dùng một lần; đặt lại mật khẩu thu hồi mọi phiên |
| Ứng tuyển nhanh | Email đã có tài khoản thì không tạo gì; đơn chỉ có khi bấm link trong thư; 5 lần / giờ / IP |
| Ứng viên và kết quả | Không đọc được cột điểm, thứ hạng, câu giải thích có số, điểm / lý do của quyết định — cấp quyền theo cột (phép thử 15, 28) |
| Mở CV gốc | Endpoint có xác thực, lọc bằng RLS, mỗi lần tải ghi `audit.nhat_ky_truy_cap_cv`, `Cache-Control: no-store` |

### 6.5. Hạ tầng

- Container `api`, `worker`, `gui_thu`, `web`: hệ thống tệp chỉ đọc, chạy uid 10001, `no-new-privileges`.
- Chỉ job `trien_khai` biết mật khẩu superuser; `db` không mở cổng ra ngoài; mọi cổng publish bind `127.0.0.1`.
- Caddy: HSTS, CSP chặt (`default-src 'self'`, `frame-ancestors 'none'`), `nosniff`, `X-Frame-Options DENY`, ẩn header
  `Server`; chỉ tin `X-Forwarded-For` từ dải mạng Docker để giới hạn tần suất tính đúng IP người dùng.
- Cấu hình production từ chối giá trị yếu (`cau_hinh.py`).

---

## 7. Phần AI lúc vận hành

### 7.1. Ba mô hình chạy tại chỗ (+ hai thành phần đánh phiên bản)

| Thành phần | Vai trò | `loai_mo_hinh` |
|---|---|---|
| Tesseract 5 `vie` | OCR CV dạng ảnh / bản quét | `ocr` |
| `multilingual-e5-base` (768 chiều) | Vector ngữ nghĩa cho kỹ năng, CV, mô tả công việc | `embedding` |
| `lightgbm-lambdarank-v3` (gói `cham-diem-v3`) | Chấm điểm, đề xuất thứ hạng | `cham_diem` |
| Từ điển + biểu thức chính quy | Trích xuất | `trich_xuat` |
| Mẫu câu từ đóng góp đặc trưng | Giải thích | `giai_thich` |

Mọi kết quả chấm trỏ về `phien_ban_mo_hinh` → tra ngược được hồ sơ nào chấm bằng phiên bản nào; mỗi loại chỉ một
phiên bản đang dùng (`phien_ban_dang_dung_uq`), quay lại bản cũ bằng một câu `UPDATE`.

### 7.2. Đọc tệp và trích xuất

- PDF đọc bằng **PDFium** (`pypdfium2`), không dùng pypdf: pypdf chèn dấu cách quanh chữ có dấu với PDF xuất từ trình
  duyệt / Canva ("Kinh nghi ệ m") → mọi CV PDF tiếng Việt bị chấm như CV trống (`test_doc_van_ban.py`).
- Trích xuất: chia khối theo tiêu đề → từ điển 564 kỹ năng / 782 từ đồng nghĩa → biểu thức chính quy cho mốc thời gian
  (`Jan 2020`, `06/2021`, `T6.2021`, `Hiện tại`…), bậc học, chứng chỉ. Kỹ năng lạ ghi vào `ten_tho` để quản trị duyệt.
- Đo trên văn bản tổng hợp đã chèn lỗi: kỹ năng F1 98,3% (lạc quan — chấm bằng cùng từ điển), số năm đúng 89,8%, bậc học
  89,6%, email 97%, điện thoại 100%. Trên CV tiếng Anh thật: trích được số năm 93,3%.

### 7.3. Chấm điểm: lọc cứng rồi chấm mềm

- **Giai đoạn 1 (tất định):** kiểm tiêu chí bắt buộc → đánh dấu "không đạt" kèm lý do bằng câu chữ ("thiếu Docker", "yêu
  cầu 3 năm, hồ sơ có 1 năm"). Không ẩn, không loại.
- **Công thức đối chứng (cột chính):** `Điểm = Σ trọng số_i × điểm thành phần_i`; mặc định kỹ năng 40 / kinh nghiệm 30 /
  học vấn 20 / ngoại ngữ 10 (chuyên viên tự đặt, tổng 100%). Kỹ năng: tên chuẩn 1,0 · đồng nghĩa 0,9 · ngữ nghĩa = cosine
  (≥ ngưỡng 0,919, chặn trên 0,9); bắt buộc 70% / ưu tiên 30%.
- **Mô hình (cột gợi ý):** LightGBM `lambdarank`, nhóm theo tin, 200 vòng, **21 đặc trưng**:
  - kỹ năng: số yêu cầu / khớp / thiếu (bắt buộc, ưu tiên), tỷ lệ khớp, khớp qua đồng nghĩa, khớp qua ngữ nghĩa, tỷ lệ
    kỹ năng CV liên quan;
  - kinh nghiệm: số năm yêu cầu, tỷ lệ năm / yêu cầu, thiếu năm, không rõ số năm;
  - học vấn: bậc CV, bậc yêu cầu, đạt bậc; ngoại ngữ: điểm quy đổi, có chứng chỉ;
  - điểm công thức; cosine ngữ nghĩa toàn CV – mô tả tin.
  - **Cố ý loại** số năm thô và số kỹ năng thô (lý do công bằng: thưởng người lớn tuổi / CV nhồi từ khoá) — chỉ mất
    0,021 NDCG.
- **Hiệu chuẩn:** điểm thô → thang 0 – 100 bằng hàm đơn điệu theo 101 mốc phân vị trong `meta.json` (thứ hạng không đổi).
- **Hiệu năng:** < 5 ms / hồ sơ; 1.000 hồ sơ 0,19 giây; worker trên devbox chấm 37 CV trình diễn trong 16 giây.
- **Ngưỡng hiển thị** ≥ 80 xanh, 60 – 79 vàng, < 60 xám (không đỏ) — chỉ là màu, không dùng để loại.

### 7.4. Cổng thăng cấp (Bảng 3.32)

| Nhóm | Điều kiện |
|---|---|
| Xếp hạng | NDCG@20 trên tập kiểm tra cao hơn công thức |
| Thiên lệch | Chênh lệch tỷ lệ lọt top 20 theo nhóm tuổi / giới tính, **so trong cùng số năm kinh nghiệm**, không kém công thức: cận trên khoảng tin cậy 95% (bootstrap theo tin) của (mô hình − công thức) ≤ 5 điểm % |
| Vận hành | 1.000 hồ sơ < 2 giây |

Chênh lệch thô (không chia tầng) vẫn được báo cáo cạnh đó để người duyệt thấy cả hai — chia theo số năm là **một lựa chọn
chính sách**, có ghi rõ trong báo cáo.

---

## 8. Dữ liệu và huấn luyện mô hình (ngoại tuyến)

Chạy **một lần, tách hẳn** khỏi luồng vận hành. Mã ở `tools/du_lieu_local/` (`b1_…` → `b8_…`), kết quả ở
`data/thu_local/` (mỗi bước một JSONL, làm lại một bước không ảnh hưởng bước trước).

### 8.1. Tám bước và chỗ dùng LLM

| Bước | Việc | Ghi chú |
|---|---|---|
| 1 | Cào tin tuyển dụng CareerViet (tôn trọng `robots.txt`, giãn ≥ 3 s) | 50 tin / 8 nhóm nghề, sau mở rộng 199 tin / 12 nhóm |
| 2 | Dựng từ điển kỹ năng **từ tin** (LLM đề xuất, code lọc chống bịa: kỹ năng phải có nguyên văn trong tin) | 330 → 563 → 564 kỹ năng |
| 3 | Sinh CV tổng hợp: **Python chọn hồ sơ JSON**, LLM chỉ viết văn; code kiểm rồi chèn lỗi (bỏ tiêu đề, viết tắt, bỏ dấu, gõ nhầm) | 469 + 1.387 CV đạt kiểm tra |
| 4 | Ghép CV × tin (cùng nghề + ~10% trái ngành) | 1.653 + 6.666 cặp |
| 5 | Chạy bộ trích xuất của hệ thống lên mọi CV | |
| 6 | Gán nhãn 0 – 4: `qwen3:14b` đọc **toàn văn CV đã che**, phiên mới, `temperature 0` (Kaggle 2 × T4) | Kappa 0,842 với nhãn đối chứng |
| 7 | Huấn luyện LightGBM, kiểm định chéo 5 phần **theo tin** | |
| 8 | Đo trên CV thật: ảnh → `qwen2.5vl:7b` tại chỗ, che danh tính **trong bộ nhớ** trước khi ghi đĩa | 174 CV thật, chia H (huấn luyện) / K (kiểm tra) trước khi đọc |

Nhãn kiểm chứng của tập K do Claude gán mù trên văn bản đã che (quét lại trước khi gửi: không còn email / SĐT / số căn
cước) — dự án không có chuyên gia tuyển dụng, nên kappa đo **đồng thuận giữa hai mô hình**, không phải với người.

### 8.2. Ba ràng buộc chống rò rỉ nhãn

1. Bước 3 không nhìn tin cụ thể → độ phù hợp CV – tin phải **nảy sinh** từ việc ghép hai thứ tạo độc lập.
2. Từ điển dựng từ tin, CV chứa ~20% kỹ năng ngoài từ điển → không che lỗi ngoài từ điển.
3. Bộ gán nhãn chạy phiên mới, đọc CV đã che → không thấy nhân khẩu học, không "nhận ra" văn của chính mình.

### 8.3. Kết quả ba vòng (tập kiểm tra CV thật K: 32 tin, 448 cặp, nhãn Claude)

| | Vòng 1 | Vòng 2 | Vòng 3 (đang dùng) |
|---|---|---|---|
| Dữ liệu huấn luyện | 1.653 cặp tổng hợp | + 232 cặp thật H | + 6.666 cặp tổng hợp mới (8.551 cặp) |
| NDCG@20 mô hình / công thức / ngẫu nhiên | — (chỉ 12 tin) | 0,886 / 0,737 / 0,652 | 0,879 / 0,762 / 0,652 |
| Mô hình hơn công thức (95%) | | +0,149 [+0,091; +0,210] | +0,117 [+0,075; +0,164] |
| Tiêu chí đạt (chốt trước) | | 4/6 | 3/6 |
| Trượt | | CV tiếng Anh (75,9% < 80%); thiên lệch tuổi | Không hơn vòng 2 (khoảng tin cậy rộng); CV tiếng Anh (73,4%); thiên lệch tuổi (cận trên +5,9% > 5%) |

**Kết luận đã ghi trong báo cáo:**

- Mô hình **hơn công thức rõ ràng** ở cả hai vòng, kể cả khi bỏ CV lỗi.
- **Dữ liệu tổng hợp đã bão hoà** — gấp 5 lần số cặp không đổi kết quả trên CV thật; đường học nằm ngang từ 50% → dừng
  sinh thêm.
- Công thức vẫn là cột chính; cột "gợi ý" chuyển sang mô hình vòng 3 (dùng đúng từ điển 563 kỹ năng đã nạp vào DB).
- Hướng tiếp: CV thật mới (ưu tiên tiếng Anh) cho một tập kiểm tra chưa dùng; nhãn của người làm tuyển dụng; ghép quyết
  định của chuyên viên với bản chụp hiển thị.

---

## 9. Mã nguồn

### 9.1. Backend — `backend/sang_loc/`

```
cau_hinh.py   biến môi trường SANG_LOC_* (production từ chối cấu hình yếu)
csdl.py       ĐƯỜNG DUY NHẤT mở kết nối: giao_dich(role, nguoi_dung_id)
bao_mat.py    argon2id / bcrypt, JWT 15 phút, refresh token chỉ lưu SHA-256
trang_thai.py mũi tên trạng thái đơn / tin / lịch theo role (trigger DB lặp lại đúng bảng này)
luu_tru.py    kho tệp CV (cv/<uuid>.<đuôi>)
api/          xac_thuc, vi_tri, ho_so, don, xep_hang, cong_khai, nhap_cv, phong_van, thong_bao, bao_cao, tan_suat…
ai/           doc_van_ban, trich_xuat, che_danh_tinh, dac_trung, ngu_nghia (e5), mo_hinh (LightGBM), lien_he
worker/       doc_lien_he, boc_tach, cham_diem, tai_nguyen, __main__ (vòng lặp)
gui_thu/      hàng đợi thư → SMTP; mau.py: mẫu thư văn bản + HTML, .ics
mo_hinh/cham-diem-v3/   mo_hinh.txt + meta.json (đặc trưng, ngưỡng, phân vị, sha256)
```

**Ba quy tắc dễ quên:** (1) không mở kết nối ngoài `csdl.giao_dich`; (2) `ai/trich_xuat.py`, `che_danh_tinh.py`,
`dac_trung.py` là bản chép của bộ huấn luyện — sửa một bên phải sửa bên kia và chạy `test_khop_huan_luyen.py`;
(3) chuyển trạng thái sửa ở cả `trang_thai.py` lẫn trigger.

### 9.2. Giao diện — `frontend/src/`

- `api/client.ts`: access token chỉ trong bộ nhớ; 401 thì làm mới **một lần** dù nhiều request cùng hết hạn (refresh
  xoay vòng — dùng lại là bị thu hồi).
- `trang/ung_vien/`: ViecLam, ChiTietViecLam (có "ứng tuyển nhanh" cho khách), TaiCv, UngTuyen, HoSoCuaToi.
- `trang/noi_bo/`: DanhSachTin, TaoTin / FormTin, TieuChi, ChiTietTin, DangKenhKhac (link từng kênh, JD văn bản, QR),
  NhapCV, BangXepHang, ChiTietHoSo, BaoSai, KiemTraTay, PhongVan, LichPhongVan, BaoCao.
- Quy tắc: ứng viên không thấy điểm (có phép thử chặn chữ "điểm", "chấm" lọt vào nhãn); bảng xếp hạng không tự tải lại
  (mỗi lần đọc là một bản chụp); `?nguon=` sống qua đăng nhập / đăng ký tới lúc nộp (`trangSauDangNhap`); giờ phỏng vấn
  luôn theo giờ Việt Nam; ZIP giải nén trên trình duyệt, mỗi tệp một request ≤ 5 MB.

### 9.3. Công cụ — `tools/`

| Script | Sinh ra |
|---|---|
| `build_sql.py` | `db/sql/` từ models + ddl |
| `build_diagrams.py` + `drawio_lib.py` | `diagrams/he-thong-sang-loc-cv.drawio` (18 trang, bảng màu chung) |
| `render_diagrams.py` | PNG từng trang bằng viewer thật của draw.io trong Chrome không giao diện |
| `build_do_an.py --pdf` | Cuốn đồ án `.docx` + `.pdf` theo mẫu PTIT (bìa, mục lục có số trang, hình / bảng đánh số theo chương) |
| `build_docx.py` | Báo cáo tiến độ cũ, kịch bản thuyết trình |
| `build_slides*.py` | 3 bộ `.pptx`, tự dựng OOXML bằng `zipfile` |
| `xuat_tu_dien_ky_nang.py` | `db/du_lieu/tu_dien_ky_nang.sql` (đi kèm mọi bản cài) |
| `trinh_dien/` | 10 tin + 37 ứng viên **hư cấu** với CV PDF / DOCX / ảnh / scan trông như thật, nạp qua đúng API |
| `chep_ban_giao.sh` | Thư mục bàn giao `E:\Design-in4-sys\` |

---

## 10. Triển khai và vận hành

### 10.1. Docker Compose — 7 dịch vụ

| Dịch vụ | Vai trò |
|---|---|
| `db` | PostgreSQL 18 + pgvector, không mở cổng |
| `trien_khai` | Chạy một lần: cài mới hoặc `alembic upgrade`, nạp từ điển kỹ năng, đặt mật khẩu role, đăng ký mô hình |
| `api` | FastAPI, chỉ đọc, không root |
| `worker` | AI; `stop_grace_period: 2m` để xong CV đang dở; nhân bản bằng `--scale worker=N` |
| `gui_thu` | Gửi thư; chưa cấu hình SMTP thì thư nằm lại hàng đợi |
| `web` | Caddy: giao diện + `/api` + HTTPS |
| `mailpit` | Hộp thư giả (profile `mailpit`) — không thư nào ra ngoài |

```bash
cp .env.example .env            # đặt mọi mật khẩu, khoá JWT, SMTP
docker compose up -d --build    # db → trien_khai → api + worker + gui_thu + web
tools/trinh_dien/chay.sh        # (tuỳ chọn) nạp dữ liệu trình diễn qua API
```

Cập nhật phiên bản: chép code mới rồi `docker compose up -d --build` — `trien_khai` tự nâng database trước.

### 10.2. Máy chủ devbox (đang chạy)

- Ubuntu 26.04, Xeon 24 luồng, RAM 32 GB; stack ở `~/projects/sang-loc-cv`, chép lên bằng `deploy/day_len_may_chu.sh`
  (danh sách trắng — `data/` và `.env` không bao giờ rời máy dev).
- Unit systemd `sang-loc-cv` tự lên đúng thứ tự khi bật máy.
- Tailscale Funnel: `https://devbox.tail5c8292.ts.net` công khai; Mailpit chỉ trong tailnet. Mật khẩu tài khoản trình diễn
  trên máy chủ **khác** bản local và không ghi trong tài liệu nào.
- Sao lưu: `deploy/sao_luu.sh` (`pg_dump` bằng `dis_sao_luu` + volume CV + số đếm, mã hoá gpg AES256) → Task Scheduler
  Windows kéo về `E:\SaoLuu_devbox` (giữ 30 bản). `deploy/khoi_phuc.sh --kiem` dựng vào PostgreSQL tạm và so số đếm; đã
  khôi phục thật trên một stack thử. `pg_restore` phải chạy hai lượt (chỉ mục biểu thức gọi `ext.unaccent`).

---

## 11. Kiểm thử

| Lớp | Công cụ | Số lượng | Kiểm gì |
|---|---|---|---|
| Phân quyền DB | `db/tests/kiem_thu_rls.sql` | 29 | Mọi ranh giới RLS / `GRANT` / trigger, mô phỏng đúng cách ứng dụng kết nối; sai một là dừng |
| Backend | pytest trên database thử riêng `sang_loc_cv_thu` | 48 (+1 hiệu năng) | Xác thực, luồng nghiệp vụ, worker, máy trạng thái đơn (440 cặp) và lịch (126 cặp) khớp trigger, thư, nhập CV, phỏng vấn, báo cáo, bản chép AI khớp bản huấn luyện |
| Giao diện | Vitest | 24 | Chia trọng số, nhãn trạng thái, làm mới phiên, đích sau đăng nhập, giờ phỏng vấn |
| Đầu-cuối | Playwright trên stack Docker | 8 bước, 18 ảnh | Tạo tin → duyệt → khách mở link TopCV → sửa thông tin hệ thống đọc → nộp → xếp hạng → nhập CV hàng loạt → ứng tuyển nhanh → lịch phỏng vấn → báo cáo; không lỗi trang, không lỗi HTTP |
| Migration | `so_dinh_nghia.sql` | mỗi migration | Nâng → hạ → nâng lại trên bản sao DB thật, so toàn bộ định nghĩa với bản dựng mới |

Lỗi đáng kể đã tìm ra nhờ các lớp này (Bảng 5.5): trigger "chấm lại" khai mức câu lệnh nên không bao giờ chạy; trigger
"bản mới nhất" chạy sau `INSERT` nên chấm lại lần hai luôn hỏng; khoá ngoại `cv_id` không chịu RLS (đoán mã CV là nộp hộ
được); so email `citext` sai vì `search_path`; ứng viên tự đặt lịch phỏng vấn thành "hoàn thành"; ứng viên đọc được điểm
trong quyết định; bảng xếp hạng 1.000 hồ sơ mất 11 giây; ứng viên sửa thẳng được bản trích của AI (mất bản gốc); hàm
sửa thông tin không ghi được bảng pgvector (chỉ kịch bản đầu-cuối trên Docker bắt được).

---

## 12. Tài liệu, sơ đồ và sản phẩm bàn giao

**Cuốn đồ án** (`docs/BaoCao_DoAn_DeTai70.md` → `.docx` + `.pdf`, ~125 trang): I. Tổng quan · II. Phân tích yêu cầu ·
III. Phân tích thiết kế (use case, trạng thái, tuần tự, hoạt động, lớp, CSDL, phân quyền, giao diện, kiến trúc, DFD, thuật
toán, huấn luyện) · IV. Phát triển (11 màn hình) · V. Triển khai và thử nghiệm · VI. Kết luận · 13 tài liệu tham khảo.

**18 trang sơ đồ** (`diagrams/he-thong-sang-loc-cv.drawio`): quy trình swimlane, use case (28 UC, 5 tác nhân), kiến trúc,
ERD (chân chim), tuần tự nộp CV, hoạt động nộp CV, phác thảo 5 màn hình, phân quyền RBAC + RLS, luồng chạy 12 bước, 4 máy
trạng thái (đơn, CV, vị trí, lịch phỏng vấn), DFD mức 0 và 1 (kho dữ liệu ghi đúng tên bảng thật), sơ đồ lớp. Bảng màu
chung: xanh dương = người dùng, xanh lá = nghiệp vụ, tím = AI, cam = dữ liệu, vàng = điểm quyết định, đỏ = ngoài / ngoại lệ.

**Khác:** slide giữa kỳ 14 trang + kịch bản thuyết trình; 2 bộ slide giới thiệu draw.io / Visual Paradigm;
`huong-dan-su-dung.md` (tài khoản thử, 10 kịch bản); `huong-dan-trien-khai.md`; các kế hoạch; nhật ký công việc (mỗi việc một mục).

**Thư mục bàn giao `E:\Design-in4-sys\`:**

| Thư mục | Có gì |
|---|---|
| `0_MucLuc.md`, `0_TongQuan_DuAn.md` | Mục lục bàn giao; tệp này |
| `1_BaoCao/` | Cuốn đồ án `.docx` + `.pdf` (bản nộp), báo cáo tiến độ cũ, `So_do/` 18 PNG + `.drawio` |
| `2_Slide_ThuyetTrinh/` | 3 bộ slide + kịch bản |
| `3_KeHoach_TrienKhai/` | Hướng dẫn sử dụng, triển khai, các kế hoạch |
| `4_AnhGiaoDien/` | Ảnh giao diện thật (từ kịch bản đầu-cuối + bộ trình diễn) |
| `5_DuLieu/` | 37 CV hư cấu; CV thật + nhãn + gói Kaggle (dữ liệu cá nhân — không đưa đi đâu) |

**Tài khoản trình diễn (chỉ bản local):** `ha.pham@email.vn` (ứng viên), `cvtuyendung@congty.vn` (chuyên viên),
`truongbp.cntt@congty.vn` (trưởng bộ phận), `quantri@congty.vn` (quản trị) — mật khẩu `MatKhau@123`.

---

## 13. Hạn chế đã biết

| Hạn chế | Ảnh hưởng / cách đỡ hiện tại |
|---|---|
| Mô hình mới qua 3/6 tiêu chí; CV tiếng Anh xếp đúng 73 – 77% (ngưỡng 80%); cổng thiên lệch nhóm tuổi chưa qua | Công thức là cột chính — đúng trường hợp cổng thăng cấp được thiết kế để chặn |
| Nhãn kiểm chứng tập K do LLM gán; tập K đã dùng hai lần; nhãn người (vòng 4) mới có 14 CV | Kết quả vòng 3 có phần lạc quan; vòng 4 chưa đủ mẫu để kết luận — cần thêm CV thật + nhãn người |
| CV thật không ghi giới tính / năm sinh | Chưa đo được thiên lệch trên dữ liệu thật (chỉ đo trên tổng hợp) |
| Bộ trích theo luật đọc sai với CV trình bày lạ; chưa nhận dạng chức danh / tên công ty; mức liên quan chức danh chưa vào mô hình | Ứng viên đối chiếu trước khi nộp; cờ "cần kiểm tra tay" |
| Trọng số chuyên viên khai chưa là đặc trưng của mô hình (lúc huấn luyện mọi tin dùng mặc định) | Công thức vẫn theo trọng số; mô hình chưa |
| Chưa có màn hình xem nhật ký | Người dùng / phòng ban / kỹ năng đề xuất / tham số / SSO đã có (0015, 0016) |
| Bản sửa thông tin đã lưu (0014) nhưng chưa dùng làm nhãn (sửa luật bộ trích, huấn luyện) | Việc của vòng huấn luyện sau |
| Chưa thử với người dùng thật tại doanh nghiệp | Bản trình diễn công khai trên devbox |
| Máy chủ một ổ, không UPS, sau router nhà | Sao lưu mã hoá ra ngoài máy; systemd tự lên |

---

## 14. Chỗ báo cáo đang lệch với hệ thống — nên sửa trước khi nộp

Phát hiện khi đối chiếu cuốn đồ án với mã nguồn hiện tại (2026-10-20). **Đã sửa dòng 1 – 7 ngày 2026-11-26** (nhật ký
mục 41); còn dòng 8 (bìa — chờ thông tin) và dòng 9 (slide).

| # | Ở đâu trong cuốn đồ án | Báo cáo ghi | Thực tế | Gợi ý |
|---|---|---|---|---|
| 1 | Chương I, mục I.1, ý 1 | "chức danh, tên công ty do một **mô hình nhận dạng thực thể** nhỏ tự huấn luyện đảm nhiệm" | Không có mô hình NER nào; Chương VI cũng tự nhận "chưa có mô hình nhận dạng chức danh, tên công ty" | Bỏ câu này hoặc ghi là hướng mở rộng |
| 2 | Bảng 3.29 | Số đặc trưng "khoảng 40" | Gói đang chạy có **21** đặc trưng (`meta.json`) | Ghi 21, giữ "khoảng 40" làm thiết kế ban đầu nếu muốn |
| 3 | Bảng 3.27 | `lightgbm-lambdarank-v1` | Đang dùng `lightgbm-lambdarank-v3` (gói `cham-diem-v3`) | Đổi tên |
| 4 | Bảng 2.8 (Bảo mật), Bảng 2.9 (Rò rỉ dữ liệu) | "mã hoá dữ liệu khi lưu trữ"; "tệp CV chỉ truy cập qua đường dẫn có thời hạn" | CV tải qua endpoint có xác thực + RLS + nhật ký truy cập, **không** có đường dẫn hết hạn; volume database / tệp không mã hoá (chỉ bản sao lưu được mã hoá gpg); HTTPS khi truyền thì có | Sửa câu cho khớp, hoặc ghi là yêu cầu chưa làm |
| 5 | Chương V.I.1, Chương VI.I | "12 migration" | 13 (0013 — role sao lưu) | Cập nhật số |
| 6 | Chương V.II.5, Bảng 5.3, 5.4, Chương VI | "28 phép thử phân quyền" | 29 (phép thử 29: role sao lưu chỉ đọc) | Thêm dòng 29 vào Bảng 5.3 |
| 7 | Chương VI.II (khuyết điểm), Bảng 5.2 dòng UC-21 | "chưa triển khai lên máy chủ công khai"; sao lưu "theo hướng dẫn triển khai" | Từ 2026-10-19 chạy trên devbox, HTTPS công khai qua Tailscale Funnel; có script sao lưu mã hoá + kiểm khôi phục | Cập nhật; có thể nâng mức hoàn thành UC-21 |
| 8 | Bìa | `<Tên giảng viên>`, `<Họ tên>`, `<MSSV>` | Chưa điền | Điền khối `---bia` rồi `build_do_an.py --pdf` |
| 9 | Slide giữa kỳ | Chưa có phần đợt cải tiến 2 | — | Cập nhật nếu còn dùng để thuyết trình |

Số liệu lược đồ của báo cáo (42 bảng, 129 chỉ mục, 80 RLS, 70 khoá ngoại…) đã đếm lại 2026-11-26 và khớp, khi đếm theo
bảng gốc, bỏ `alembic_version` và ba bảng pgvector tuỳ chọn. Đếm thô (như phép kiểm sao lưu devbox) ra 46 bảng, 151 chỉ
mục, 81 chính sách vì tính cả phân mảnh nhật ký và bảng vector — báo cáo đã ghi chú dưới Bảng 3.10.

---

## 15. Việc còn dở và lộ trình

**Đồ án:** điền bìa → build lại PDF → chép bàn giao (các dòng lệch ở mục 14 đã sửa 2026-11-26).

**Cải tiến đợt 2 (`docs/ke-hoach-cai-tien-dot-2.md`):**

| Giai đoạn | Nội dung | Trạng thái |
|---|---|---|
| 1 | Trang tuyển dụng công khai + link theo kênh; nhập CV hàng loạt | Xong |
| 2 | Email, xác minh, quên mật khẩu, ứng tuyển nhanh | Xong |
| 3 | Lịch phỏng vấn + `.ics`, phiếu, quyết định, thông báo, báo cáo CSV | Xong |
| 4 | Màn hình quản trị người dùng, mời nhân viên, SSO (Entra ID / Google Workspace), nhập CV từ hộp thư IMAP | Màn hình quản trị xong 2026-11-26 (0015); IMAP xong 2026-11-27 (0018); SSO xong 2026-11-27 |
| 5 | Sửa thông tin trích xuất (lưu thành bản mới, thành nhãn người cho vòng sau) | Xong 2026-11-26 (0014) |

**Vận hành devbox:** cài timer sao lưu (cần sudo); dọn 5 volume thử; nâng database thật trên máy dev (đang 0012) và devbox lên 0014, tắt mật
khẩu giữ chỗ của `dis_sao_luu` / `dis_bi`.

**Mô hình:** CV thật mới (ưu tiên tiếng Anh) + nhãn người cho một tập kiểm tra chưa dùng; tìm nguồn chênh theo tuổi của
nhãn; đưa trọng số khai báo vào đặc trưng.

**Nghiệp vụ nhỏ:** kết quả "dự phòng", xuất `.xlsx` (thư nhắc phỏng vấn, dọn hồ sơ hết hạn lưu: xong 0016).

---

## 16. Câu hỏi có thể gặp khi bảo vệ

**"AI tích hợp ở đâu, hay chỉ là từ khoá?"** — Ba chỗ: OCR Tesseract cho ảnh / scan; embedding e5 đối sánh ngữ nghĩa
("quản trị CSDL" ≈ "database administration"; khớp kỹ năng bằng cosine với ngưỡng chọn theo dữ liệu); mô hình học xếp
hạng LightGBM lambdarank huấn luyện trên dữ liệu tự dựng, đo bằng NDCG@20 trên CV thật.

**"Sao không dùng ChatGPT / LLM để chấm?"** — Dữ liệu cá nhân phải ở lại máy chủ (Luật Bảo vệ dữ liệu cá nhân 2025, và vì AI đã bị DB chặn
không thấy danh tính — gửi CV ra ngoài thì mất hết ý nghĩa); chi phí; tái lập được kết quả; giải thích được từng điểm.
LLM chỉ dùng ngoại tuyến để dựng dữ liệu huấn luyện.

**"Mô hình chưa qua cổng thì có ích gì?"** — Đó chính là thiết kế: hai cách chấm chạy song song, chỉ thăng cấp khi đạt
cả độ chính xác **lẫn** công bằng. Mô hình đã hơn công thức có ý nghĩa thống kê (+0,117 NDCG@20), nhưng trượt điều kiện
thiên lệch tuổi và CV tiếng Anh → hệ thống giữ công thức, cột mô hình làm gợi ý để chuyên viên đối chiếu.

**"Làm sao chắc AI không phân biệt tuổi / giới tính?"** — Ba lớp: DB chặn AI đọc nhân khẩu học (phép thử 14 kiểm cả phụ
thuộc của hàm trích đặc trưng); bỏ đặc trưng tương quan tuổi (số năm thô); cổng thiên lệch đo trước khi cho chạy. Và
quyết định cuối luôn là của người.

**"Dữ liệu huấn luyện lấy đâu, có vi phạm dữ liệu cá nhân không?"** — Tin tuyển dụng công khai (tôn trọng `robots.txt`);
CV tổng hợp; CV thật có đồng ý, che danh tính trong bộ nhớ trước khi ghi đĩa, không rời máy; dữ liệu trình diễn hư cấu.

**"Sao phân quyền ở DB mà không ở code?"** — Code có thể quên một dòng `if`; DB thì không. Ví dụ thật: khoá ngoại không
chịu RLS (đoán mã CV là nộp hộ được), ứng viên có quyền sửa cột trạng thái để rút đơn nên về lý thuyết tự đặt
`trung_tuyen` — chỉ trigger theo role mới chặn được, và mỗi chỗ có phép thử.

**"Nhiều CV cùng lúc thì sao?"** — Nộp chỉ ghi DB rồi trả lời ngay; AI chạy nền qua hàng đợi `SKIP LOCKED`, thêm worker
bằng `--scale`. Bảng xếp hạng 1.000 hồ sơ dưới RLS < 2 giây (có phép thử hiệu năng).

**"Sơ đồ có khớp hệ thống không?"** — Tên trên sơ đồ là tên thật; DFD mức 1 ghi đúng tên bảng; sơ đồ sinh bằng script và
xuất ảnh tự động, nên sửa hệ thống thì sửa sơ đồ cùng lúc.

---

## 17. Bản đồ tệp: muốn xem X thì mở Y

| Muốn xem | Mở |
|---|---|
| Toàn bộ thiết kế, lý do, kết quả | `docs/BaoCao_DoAn_DeTai70.md` (nguồn) / `1_BaoCao/*.pdf` |
| Quy ước của dự án, những bẫy đã gặp | `CLAUDE.md` |
| Lịch sử từng việc, quyết định, số liệu gốc | `docs/Nhat_ky_cong_viec.md` |
| Dùng thử hệ thống | `docs/huong-dan-su-dung.md` |
| Cài đặt, cập nhật, devbox, sao lưu | `docs/huong-dan-trien-khai.md`, `compose.yaml`, `deploy/` |
| Lược đồ, phân quyền | `db/README.md`, `db/models/`, `db/ddl/12_phan_quyen.sql`, `db/ddl/13_rls.sql` |
| Trigger máy trạng thái | `db/ddl/10_ham_trigger.sql` (mục 9) + `backend/sang_loc/trang_thai.py` |
| Phép thử phân quyền | `db/tests/kiem_thu_rls.sql` |
| Backend | `backend/README.md`, `backend/sang_loc/` |
| Giao diện | `frontend/README.md`, `frontend/src/` |
| Pipeline huấn luyện | `tools/du_lieu_local/`, `docs/ke-hoach-du-lieu-local.md`, `docs/ke-hoach-cai-tien-mo-hinh.md` |
| Gói mô hình đang chạy | `backend/mo_hinh/cham-diem-v3/meta.json` |
| Sơ đồ | `diagrams/he-thong-sang-loc-cv.drawio` (sửa bằng `tools/build_diagrams.py`) |
| Lộ trình tiếp | `docs/ke-hoach-cai-tien-dot-2.md` |
