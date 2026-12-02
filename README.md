# FairSift

**Hệ thống sàng lọc CV hỗ trợ nhà tuyển dụng có tích hợp AI — AI suggests, people decide.**

FairSift đọc CV (PDF, Word, ảnh chụp, bản scan), trích kỹ năng, kinh nghiệm, học vấn, ngoại ngữ, rồi chấm điểm và xếp
hạng hồ sơ theo tiêu chí do nhà tuyển dụng đặt. AI chỉ **đề xuất** điểm và thứ hạng, kèm giải thích; hệ thống không tự
loại ứng viên nào, mọi quyết định do người. Mọi mô hình chạy ngay trên máy chủ, không gửi CV ra dịch vụ AI bên ngoài.

## Điểm chính

- **Phân quyền ở tận cơ sở dữ liệu:** role PostgreSQL theo vai trò, `GRANT` theo cột, Row Level Security, trigger chặn
  chuyển trạng thái sai. Phần chấm điểm không đọc được họ tên, tuổi, giới tính. 37 phép thử phân quyền.
- **Giải thích được từng điểm số:** công thức trọng số do chuyên viên đặt là cột chính; mô hình học xếp hạng LightGBM
  (`lambdarank`) chạy song song làm gợi ý và chỉ được thay công thức khi qua cổng đo độ chính xác **và** thiên lệch.
- **AI chạy tại chỗ:** PDFium đọc PDF, Tesseract OCR tiếng Việt, embedding `multilingual-e5-base`, trích xuất bằng danh mục
  564 kỹ năng + biểu thức chính quy.
- **Trọn vòng tuyển dụng:** đăng tin đa kênh (link riêng từng kênh, mã QR), ứng tuyển nhanh, nhập CV hàng loạt, nhận CV
  từ hộp thư (IMAP), lịch phỏng vấn kèm tệp `.ics`, phiếu đánh giá, quyết định tuyển dụng, báo cáo xuất Excel.
- **Bảo vệ dữ liệu cá nhân** theo Luật Bảo vệ dữ liệu cá nhân 2025: hạn lưu hồ sơ, ẩn danh tự động, ứng viên tự xoá dữ liệu,
  nhật ký mỗi lần xem CV gốc.

## Kiến trúc

```
Trình duyệt ──HTTPS──▶ web (Caddy) ── giao diện React đã build
                         │ /api/*
                         ▼
  api (FastAPI) ── SET LOCAL ROLE <vai trò> ──▶ PostgreSQL 18 + pgvector
  worker AI    ── SET LOCAL ROLE dis_dich_vu_ai ─▶   (RLS, trigger, hàng đợi việc, hàng đợi thư)
  gui_thu      ── SET LOCAL ROLE dis_gui_thu ───▶
     │ SMTP
     ▼
  hộp thư (Mailpit khi chạy thử)
```

Hàng đợi việc và hàng đợi thư nằm ngay trong PostgreSQL (`FOR UPDATE SKIP LOCKED`), không cần Redis hay RabbitMQ.

## Công nghệ

| Tầng | Công nghệ |
|---|---|
| Giao diện | React 19, TypeScript 7, Vite 8, React Router 7, TanStack Query 5 |
| Backend | Python 3.14, FastAPI, Pydantic 2, SQLAlchemy Core, psycopg 3, Alembic |
| Cơ sở dữ liệu | PostgreSQL 18, pgvector 0.8, RLS |
| AI | pypdfium2, Tesseract 5, sentence-transformers (`multilingual-e5-base`), LightGBM |
| Triển khai | Docker Compose (7 dịch vụ), Caddy (HTTPS tự động), systemd |
| Kiểm thử | pytest, Vitest, Playwright, kịch bản SQL |

Giải thích từng công nghệ (vì sao chọn, phương án thay thế, điểm mạnh / yếu): [`docs/tech-stack.md`](docs/tech-stack.md).

## Chạy thử

```bash
cp .env.example .env              # đặt mật khẩu các role, khoá JWT, SMTP
docker compose up -d --build      # db → trien_khai (dựng / nâng database) → api, worker, gui_thu, web
tools/trinh_dien/chay.sh          # (tuỳ chọn) nạp 10 tin tuyển dụng và 37 ứng viên hư cấu qua API
```

Giao diện ở http://localhost:18080, hộp thư giả Mailpit ở http://localhost:18025 (profile `mailpit`). Tài khoản thử và các
kịch bản dùng thử: [`docs/huong-dan-su-dung.md`](docs/huong-dan-su-dung.md). Cài trên máy chủ, nâng cấp, sao lưu:
[`docs/huong-dan-trien-khai.md`](docs/huong-dan-trien-khai.md).

## Cấu trúc

```
db/            models (bảng, ràng buộc), ddl (role, hàm, trigger, view, GRANT, RLS), alembic (19 migration), tests
backend/       sang_loc/ (api, worker AI, gửi thư), mo_hinh/ (gói mô hình xếp hạng), tests/
frontend/      giao diện React + TypeScript, e2e/ (kịch bản đầu-cuối bằng Playwright)
deploy/        Dockerfile nhiều target, Caddyfile, triển khai, sao lưu / khôi phục, systemd
tools/         sinh sơ đồ / SQL / tài liệu, pipeline dữ liệu huấn luyện (du_lieu_local/), dữ liệu trình diễn (trinh_dien/)
diagrams/      tệp draw.io của mọi sơ đồ (sinh từ tools/build_diagrams.py)
assets/        ảnh sơ đồ và ảnh giao diện
docs/          tổng quan, tech stack, hướng dẫn, kế hoạch, rà soát nghiệp vụ
```

## Tài liệu

- [`docs/tong-quan-du-an.md`](docs/tong-quan-du-an.md): kiến trúc, cơ sở dữ liệu, bảo mật, phần AI, huấn luyện, kiểm thử,
  hạn chế.
- [`docs/tech-stack.md`](docs/tech-stack.md): từng công nghệ và lý do chọn.
- [`docs/Ra_soat_nghiep_vu.md`](docs/Ra_soat_nghiep_vu.md): đối chiếu nghiệp vụ với quy trình tuyển dụng thực tế và luật
  hiện hành.
- [`db/README.md`](db/README.md), [`backend/README.md`](backend/README.md), [`frontend/README.md`](frontend/README.md).

## Dữ liệu

Kho **không** chứa CV thật của người thật. Bộ CV trong `tools/trinh_dien/` và mọi tên người, công ty, số điện thoại trong
dữ liệu thử đều hư cấu. Mô hình được huấn luyện ngoại tuyến trên CV tổng hợp và CV thật đã che danh tính; dữ liệu đó không
rời máy của tác giả.

## Tác giả

**Trần Đăng Khôi** ([@panno1vn](https://github.com/panno1vn)): phân tích, thiết kế, cơ sở dữ liệu, backend, phần AI,
giao diện và triển khai. Dự án thực hiện trong môn Phân tích và Thiết kế Hệ thống Thông tin, Học viện Công nghệ Bưu chính
Viễn thông.
