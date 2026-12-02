# Hướng dẫn triển khai hệ thống sàng lọc CV

Tài liệu này dành cho người đưa hệ thống lên một máy chủ thật. Mã nguồn backend ở `backend/`, giao diện
ở `frontend/`, cấu hình triển khai ở `compose.yaml` và `deploy/`. Kế hoạch backend: `docs/ke-hoach-backend.md`.

## 1. Kiến trúc khi chạy

```
   Trình duyệt ──HTTP(S)──▶ web (Caddy): giao diện React (tệp tĩnh) + HTTPS tự động
                              │ /api/*  (giữ nguyên tiền tố)
                              ▼
   ┌──────────────┐  dis_app + SET LOCAL ROLE  ┌──────────────────────────────┐
   │ api (FastAPI)├───────────────────────────▶│ db: PostgreSQL 18 + pgvector │
   └──────┬───────┘                            │ (role, GRANT, RLS, trigger)  │
          │ volume "tep" (CV gốc)              └───────────▲──────────────────┘
   ┌──────┴───────┐  dis_app + SET LOCAL ROLE dis_dich_vu_ai│
   │ worker (AI)  ├─────────────────────────────────────────┘
   │ Tesseract, e5, LightGBM — chạy tại chỗ, không gọi ra mạng
   └──────────────┘
   trien_khai: job chạy một lần mỗi lần cài / cập nhật (db/install.sh hoặc alembic upgrade)
```

- **Không có Redis / RabbitMQ.** Hàng đợi là chính các bảng PostgreSQL: worker lấy việc bằng
  `SELECT … FOR UPDATE SKIP LOCKED`, nên chạy nhiều worker cùng lúc không bị nhận trùng; mỗi vị trí chỉ
  một worker chấm tại một thời điểm (advisory lock).
- **Không gọi dịch vụ AI bên ngoài.** Trọng số e5 tải lúc build image; lúc chạy worker đặt
  `HF_HUB_OFFLINE=1`.
- api và worker không bao giờ có mật khẩu superuser. Chỉ job `trien_khai` có.
- **Giao diện và API cùng một nguồn gốc**: Caddy phục vụ `frontend/dist` ở `/` và chuyển `/api/*` sang
  api. Không cần CORS; cookie refresh (`httpOnly`, `SameSite=Strict`) chỉ gửi tới `/api/xac-thuc`.
  Image `web` build giao diện trong image Node rồi chỉ chép thư mục `dist/` — lúc chạy không có Node.

## 2. Yêu cầu máy chủ

| | Tối thiểu | Ghi chú |
|---|---|---|
| CPU | 2 lõi | OCR và e5 chạy CPU; nhiều CV cùng lúc thì thêm lõi và tăng số worker |
| RAM | 4 GB | worker nạp e5 (~1,1 GB) + LightGBM; mỗi bản sao worker thêm ~1,5 GB |
| Đĩa | 20 GB | image worker 4,1 GB, trien_khai 4,2 GB (dùng chung tầng với worker), api 0,3 GB, web 0,05 GB; CV tối đa 5 MB mỗi tệp |
| Phần mềm | Docker Engine 24+ với Compose v2 | |

## 3. Cài lần đầu

```bash
git clone <repo> && cd <repo>
cp .env.example .env
# Đặt mọi giá trị trong .env. Sinh chuỗi ngẫu nhiên:  openssl rand -hex 32
docker compose up -d --build
docker compose logs -f trien_khai        # chờ dòng "== Xong: database … ở phiên bản 0013"
curl http://127.0.0.1/api/san-sang       # {"trang_thai":"san_sang"}
```

Mở `http://<máy chủ>/` để vào giao diện.

Thứ tự khởi động do `depends_on` bảo đảm: `db` khoẻ → `trien_khai` chạy xong (thành công) → `api` và
`worker`. `trien_khai` lỗi thì api và worker không chạy — cố ý, để không bao giờ chạy code mới trên
lược đồ cũ.

**Bộ dữ liệu trình diễn** (khuyên dùng để demo): để `CO_DU_LIEU_MAU=0`, cài xong chạy `tools/trinh_dien/chay.sh` —
10 tin tuyển dụng đầy đủ, 37 ứng viên hư cấu với CV PDF / DOCX / ảnh / scan như thật, đi qua đúng API và worker
(`tools/trinh_dien/README.md`). Danh mục 564 kỹ năng đã duyệt được nạp tự động khi cài và mỗi lần cập nhật.

Muốn có tài khoản mẫu tối thiểu thay vào đó: `CO_DU_LIEU_MAU=1` trước lần chạy đầu (mật khẩu mẫu
`MatKhau@123`, xem `db/seed.py`: `cvtuyendung@congty.vn`, `truongbp.cntt@congty.vn`, `quantri@congty.vn`,
ứng viên `ha.pham@email.vn`) — **không dùng ở hệ thống thật**. Trình diễn API qua trang `/api/docs`: đặt
`SANG_LOC_MO_DOCS=true` (production mặc định tắt).

Cổng trên máy đã có dịch vụ khác thì đổi trong `.env`: `CONG_WEB_HTTP` / `CONG_WEB_HTTPS` (giao diện, mặc
định 80 / 443) và `CONG_API` (api, chỉ mở cho `127.0.0.1` để gỡ lỗi, mặc định 8000).

**Bật mô hình chấm điểm.** Gói `backend/mo_hinh/cham-diem-v3` luôn được đăng ký vào
`danh_muc.phien_ban_mo_hinh`, nhưng chỉ chạy (cột "Gợi ý của mô hình") khi đặt `MO_HINH_DUNG_NGAY=1`.
Đây là bước người quyết định của cổng thăng cấp (mục 6.5 của báo cáo). Không bật thì hệ thống chạy đủ
chức năng với công thức trọng số — cột chính.

**HTTPS.** Trỏ tên miền về máy chủ, đặt `DIA_CHI_WEB=cv.congty.vn` (tên miền của bạn) trong `.env`, mở
cổng 80 và 443, rồi `docker compose up -d`. Caddy tự xin và gia hạn chứng chỉ Let's Encrypt, chuyển
`http` sang `https`; chứng chỉ nằm trong volume `caddy_du_lieu`. `DIA_CHI_WEB=:80` (mặc định) là HTTP
thường — chỉ dùng trên máy dev hoặc khi đã có HTTPS ở một proxy khác phía trước.

Cookie refresh có cờ `Secure`. Trình duyệt coi `http://localhost` là an toàn nên máy dev chạy được bằng
HTTP; truy cập HTTP qua IP hay tên máy trong mạng nội bộ thì trình duyệt không lưu cookie (tải lại trang
là phải đăng nhập lại) — khi đó dùng HTTPS, hoặc tạm đặt `SANG_LOC_COOKIE_AN_TOAN=false` để trình diễn.

**Trang tuyển dụng công khai.** `/viec-lam` và `/viec-lam/<mã tin>` mở được khi chưa đăng nhập — đích của link
đăng lên TopCV, LinkedIn… (thẻ "Đăng lên kênh khác" trong chi tiết tin, kèm `?nguon=` để ghi kênh). Hai điều
cần biết khi triển khai:

- Link và mã QR lấy theo **địa chỉ chuyên viên đang mở** trình duyệt. Chuyên viên vào bằng IP nội bộ hay
  `localhost` thì link chép ra cũng là địa chỉ đó, người ngoài không mở được. Muốn đăng tin ra ngoài thì máy
  chủ phải có tên miền công khai (`DIA_CHI_WEB`), và chuyên viên mở hệ thống bằng đúng tên miền đó.
- API công khai giới hạn 120 yêu cầu mỗi phút cho mỗi IP, lấy từ `X-Forwarded-For` do Caddy đặt
  (`SANG_LOC_SAU_PROXY=true`). Có thêm một proxy nữa đứng trước Caddy (đường hầm, CDN) mà không chuyển IP
  thật thì mọi khách chung một IP và chung giới hạn. Kiểm bằng cột `dia_chi_ip` của `audit.nhat_ky_hoat_dong`
  sau vài lần đăng ký / nộp đơn từ máy khác nhau: mọi dòng cùng một IP là proxy chưa chuyển IP thật.

**Thư (email).** Tiến trình `gui_thu` gửi thư từ hàng đợi trong PostgreSQL: xác minh email khi đăng ký, đặt lại
mật khẩu, kích hoạt hồ sơ do chuyên viên nhập hộ (kèm thông báo xử lý dữ liệu), xác nhận ứng tuyển nhanh, xác nhận đã
nhận hồ sơ, và thư kết quả khi người bấm chọn gửi. Cấu hình trong `.env`:

| Biến | Ý nghĩa |
|---|---|
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_BAO_MAT` | Máy chủ thư của công ty; `starttls` (587), `ssl` (465) hoặc `khong` (chỉ trong mạng nội bộ) |
| `SMTP_NGUOI_DUNG`, `SMTP_MAT_KHAU` | Tài khoản gửi thư (bỏ trống nếu máy chủ không cần đăng nhập) |
| `EMAIL_GUI_TU`, `TEN_CONG_TY` | Người gửi hiện trên thư |
| `EMAIL_LIEN_HE` | Địa chỉ nhận yêu cầu xem / sửa / xoá dữ liệu của ứng viên (Luật Bảo vệ dữ liệu cá nhân 2025); trống = `EMAIL_GUI_TU` |
| `DIA_CHI_GIAO_DIEN` | Gốc của đường dẫn trong thư — **đúng** tên miền người dùng mở hệ thống (`https://cv.congty.vn`) |

Bỏ trống `SMTP_HOST` thì thư nằm lại hàng đợi, không mất; cấu hình xong là gửi. Máy dev và bản trình diễn bật Mailpit
(hộp thư giả): `COMPOSE_PROFILES=mailpit`, `SMTP_HOST=mailpit`, `SMTP_PORT=1025`, `SMTP_BAO_MAT=khong` — mọi thư vào
`http://127.0.0.1:8025` (cổng `CONG_MAILPIT`), không thư nào ra ngoài. Thư gửi lỗi được thử lại sau 1, 5, 15, 60 phút;
lần thứ 5 vẫn lỗi thì dừng, lý do nằm ở `core.thu_cho_gui.loi_gan_nhat` (quản trị viên đọc được).

## 4. Cập nhật phiên bản

```bash
git pull
docker compose up -d --build
```

`trien_khai` chạy `alembic upgrade head` trước (database đã có thì không bao giờ dựng lại), rồi mới
khởi động lại api / worker. Worker nhận SIGTERM thì làm xong CV đang dở rồi mới dừng
(`stop_grace_period: 2m`).

Quy tắc khi đổi lược đồ vẫn như `CLAUDE.md`: sửa `db/models` / `db/ddl` → `tools/build_sql.py` →
viết revision Alembic → thử trên bản sao database thật (nâng, hạ, nâng lại, `alembic check` rỗng) →
`db/tests/kiem_thu_rls.sql`.

## 5. Vận hành

| Việc | Lệnh |
|---|---|
| Xem log (JSON, mỗi dòng có `ma_yeu_cau`) | `docker compose logs -f api worker` |
| Tình trạng | `docker compose ps` (có healthcheck cho db, api, worker) |
| Tăng số worker | `docker compose up -d --scale worker=3` |
| Sao lưu database + tệp CV (mã hoá) | `deploy/sao_luu.sh` — một tệp `.tar.gpg`/ngày, giữ 14 bản; timer systemd ở mục 9 |
| Thử khôi phục (không đụng stack đang chạy) | `deploy/khoi_phuc.sh --kiem <tệp.tar.gpg>` |
| Khôi phục thật | `deploy/khoi_phuc.sh <tệp.tar.gpg>` (xoá database + tệp CV hiện tại, hỏi gõ tên database) |
| Ẩn danh hồ sơ quá hạn lưu (Luật Bảo vệ dữ liệu cá nhân 2025) | tự chạy mỗi lần bật stack (`trien_khai`); tay: `docker compose exec db psql -U postgres -d sang_loc_cv -c "SELECT * FROM core.an_danh_ho_so_het_han()"` |
| Phân mảnh nhật ký tháng mới | tự tạo tháng này + 2 tháng tới mỗi lần bật stack; tay: `… -c "SELECT audit.tao_phan_manh_thang(date_trunc('month', now() + interval '1 month')::date)"` |

`/api/suc-khoe` chỉ báo tiến trình còn sống (không chạm database); `/api/san-sang` kiểm kết nối database.

## 6. Bảo mật — rà trước khi mở cho người dùng thật

- [ ] Mọi giá trị trong `.env` là chuỗi ngẫu nhiên mới; `.env` không nằm trong git. Ở production api /
      worker từ chối khởi động nếu khoá JWT ngắn hơn 32 ký tự hoặc còn mật khẩu giữ chỗ của
      `00_cum_role.sql`.
- [ ] Chỉ mở cổng 80 / 443 (web). PostgreSQL và cổng của api không mở ra ngoài.
- [ ] `DIA_CHI_WEB` là tên miền thật (HTTPS), `SANG_LOC_COOKIE_AN_TOAN` không đặt thành `false`.
- [ ] `/api/docs` (tài liệu API tự sinh) tắt ở production.
- [ ] `SMTP_*` trỏ máy chủ thư thật, KHÔNG để `COMPOSE_PROFILES=mailpit`; `DIA_CHI_GIAO_DIEN` là tên miền thật (HTTPS)
      — đường dẫn đặt mật khẩu trong thư đi theo địa chỉ này.
- [ ] Sao lưu database và volume tệp CV được mã hoá, có thử khôi phục.
- [ ] `.dockerignore` dạng danh sách trắng: thư mục `data/` (có CV thật) không bao giờ vào image.
- [ ] Tài khoản quản trị đầu tiên: tạo bằng SQL trong job riêng hoặc qua `psql` với quyền superuser,
      không dùng tài khoản mẫu.

## 7. Đã chạy thử (2026-10-15, Docker Desktop 29 trên WSL2)

| Kiểm | Kết quả |
|---|---|
| `docker compose build` | 3 image build được ngay lần đầu |
| Cài lần đầu | `trien_khai` dựng database (có pgvector), nạp dữ liệu mẫu, lên migration 0008, đăng ký mô hình |
| Cập nhật lại | `trien_khai` đi đường `alembic upgrade`, không dựng lại |
| Trọn vòng qua API | Nộp CV DOCX và CV ảnh PNG → worker xử lý xong sau ~10 giây → hai cột điểm, câu giải thích, bảng xếp hạng |
| OCR | CV ảnh qua Tesseract trong container trích ra đúng như bản DOCX (6 kỹ năng, TOEIC 780) |
| Không gọi ra mạng | Log worker: 0 yêu cầu HTTP ra ngoài; vector CV lưu vào pgvector (768 chiều) |
| Tối thiểu quyền | api và worker chạy uid 10001, hệ thống tệp chỉ đọc, chỉ ghi được volume tệp CV và `/tmp` |
| Image | Không có thư mục `data/`, không có bí mật nào trong biến môi trường của image |
| Dừng worker | SIGTERM → "làm xong việc đang dở rồi thoát", dừng sau 3 giây |
| HTTPS | Image `web` với `DIA_CHI_WEB=localhost` (chứng chỉ nội bộ của Caddy): giao diện, `/api/san-sang` và đường dẫn sâu đều 200 qua HTTPS; HSTS; `http` → `https` (308) |
| Giao diện (2026-10-16) | Image `web`: `/` trả giao diện, đường dẫn của React Router (`/tin/…`) trả `index.html`, `/api/*` tới api; có CSP, `X-Frame-Options`, `nosniff`; `index.html` không giữ đệm, `assets/` giữ một năm |
| CV PDF tiếng Việt (2026-10-16) | PDF xuất từ trình duyệt / Canva: bộ đọc cũ (pypdf) đọc ra "Kinh nghi ệ m" — không nhận ra mục nào, không đọc được bậc học; chuyển sang PDFium, 37 CV trình diễn đọc đúng số năm, bậc học, chứng chỉ (`tools/trinh_dien/kiem_doc.py`) |
| Bộ dữ liệu trình diễn | `tools/trinh_dien/chay.sh --dung-lai`: dựng lại database, nạp 10 tin + 37 ứng viên qua API, worker đọc và chấm hết |
| Kịch bản đầu-cuối bằng trình duyệt | `frontend/e2e/chay.sh` (Playwright trong container, nối vào mạng compose): tạo tin → khai tiêu chí → duyệt → ứng viên đăng ký, tải CV, nộp → worker chấm → mời phỏng vấn → báo sai → ứng viên thấy "Mời phỏng vấn"; không lỗi trang, không lỗi HTTP nào |
| Trang công khai (2026-10-16, migration 0009) | Dựng lại + nạp bộ trình diễn: 37 hồ sơ chấm xong sau 31 giây, đơn có nguồn. Kịch bản đầu-cuối: người lạ mở link `?nguon=topcv` → xem tin không cần đăng nhập → Ứng tuyển → đăng ký → quay lại đúng bước nộp → chuyên viên thấy nhãn "TopCV"; không lỗi trang / HTTP |
| Nhập CV hàng loạt (2026-10-16, migration 0010) | `docker compose up -d --build`: `trien_khai` nâng database dev 0009 → 0010. Kịch bản đầu-cuối bước 6: một ZIP hai CV qua thẻ "Nhập CV" → đọc đúng họ tên / email / SĐT → xác nhận → hai hồ sơ "nhập hộ" được chấm. Bộ trình diễn: 6 hồ sơ nhập hộ (có bản scan qua OCR), bộ đọc tự đọc đúng cả 6 |
| Email (2026-10-17, migration 0011) | `docker compose up -d --build`: database dev 0010 → 0011, thêm `gui_thu` và `mailpit`. Kịch bản đầu-cuối bước 7: khách ứng tuyển nhanh → thư xác nhận vào Mailpit → bấm đường dẫn → đặt mật khẩu → đơn ghi kênh Facebook. Nạp lại bộ trình diễn: 74 thư (31 xác minh, 31 đã nhận hồ sơ, 6 kích hoạt nhập hộ, 6 kết quả) |
| Lịch phỏng vấn, báo cáo (2026-10-17, migration 0012) | `docker compose up -d --build`: `trien_khai` nâng database dev 0011 → 0012. Kịch bản đầu-cuối bước 8: chuyên viên đặt lịch → thư mời kèm `.ics` vào Mailpit → ứng viên xác nhận → chuông thông báo của chuyên viên → trang Báo cáo. Nạp lại bộ trình diễn: 13 buổi phỏng vấn (6 đã diễn ra, lùi giờ bằng SQL), 12 phiếu, 3 quyết định; thư mời / phân công / huỷ đều gửi được, không thư lỗi |

## 8. Giới hạn của đợt 1

- Chuyên viên và ứng viên chưa sửa được thông tin hệ thống trích từ CV (Hình 15, 16 của báo cáo); chuyên
  viên chỉ gỡ cờ kiểm tra tay rồi cho chấm lại.
- ~~Chưa có mô-đun lịch phỏng vấn, báo cáo; chưa có thông báo trong ứng dụng~~ — đã làm ở đợt cải tiến 2 (0012).
- ~~Tài khoản ứng viên tự đăng ký được kích hoạt ngay, chưa xác minh email~~ — đã có thư xác minh từ 0011.
- Tệp CV lưu trên volume của một máy chủ. Nhiều máy chủ thì cần kho đối tượng (S3 / MinIO): viết lớp
  mới theo giao diện `luu`/`doc`/`xoa` của `backend/sang_loc/luu_tru.py`.
- Cài thủ công không có pgvector thì worker giữ vector CV trong bộ nhớ, khởi động lại thì đọc lại tệp
  để mã hoá (chậm hơn, kết quả như nhau). Image `pgvector/pgvector` của compose có sẵn.
- `psql` trong image `trien_khai` là bản của Debian; nếu cũ hơn máy chủ PostgreSQL một phiên bản thì chỉ
  in cảnh báo.

## 9. Máy chủ riêng hay tắt (devbox, đường hầm SSH, Tailscale)

Máy chủ Ubuntu riêng sau router nhà, thường tắt, hôm nào cần mới bật. Mọi cổng compose chỉ mở cho `127.0.0.1` (Docker
đi vòng qua ufw, mở `0.0.0.0` là lộ ra LAN dù ufw chặn); người dùng vào bằng đường hầm SSH hoặc Tailscale.

1. **Chép code** (repo chưa dùng git) — danh sách trắng như `.dockerignore`, `data/` và `.env` không bao giờ rời máy:
   ```bash
   deploy/day_len_may_chu.sh                                              # đích devbox:projects/sang-loc-cv
   SSH=/mnt/c/Windows/System32/OpenSSH/ssh.exe deploy/day_len_may_chu.sh  # từ WSL, dùng khoá SSH của Windows
   ```
2. **`.env` của máy chủ** sinh ngay trên máy chủ (`openssl rand -hex 24` cho từng mật khẩu, `chmod 600`), với
   `CONG_WEB_HTTP=127.0.0.1:8080`, `CONG_WEB_HTTPS=127.0.0.1:8443`. Bản trình diễn: `CO_DU_LIEU_MAU=0`, Mailpit.
3. **Lần đầu** (trong `tmux`, build khoảng 10 phút vì tải torch + e5): `docker compose up -d --build`, rồi nạp bộ trình
   diễn `tools/trinh_dien/chay.sh` (chỉ cần `python3` của máy, không cần `.venv`).
4. **Xem từ máy trong nhà** — đường hầm SSH, giữ cửa sổ mở:
   `ssh -N -L 28080:127.0.0.1:8080 -L 28025:127.0.0.1:8025 devbox` → http://localhost:28080 (web),
   http://localhost:28025 (Mailpit). `DIA_CHI_GIAO_DIEN=http://localhost:28080` để đường dẫn trong thư mở được.
5. **Tự lên khi bật máy** (người có sudo chạy, một lần):
   ```bash
   sudo cp ~/projects/sang-loc-cv/deploy/systemd/sang-loc-cv.service /etc/systemd/system/
   sudo systemctl daemon-reload && sudo systemctl enable --now sang-loc-cv
   ```
   Unit chạy `docker compose up -d --wait` sau `docker.service` (db → `trien_khai` → các dịch vụ còn lại) và
   `docker compose stop` khi tắt máy. `trien_khai` mỗi lần chạy tạo phân mảnh nhật ký tháng này + 2 tháng tới và ẩn danh
   hồ sơ quá hạn lưu — máy tắt qua đầu tháng vẫn không thiếu phân mảnh.
6. **Truy cập từ xa / khác mạng** — Tailscale: `curl -fsSL https://tailscale.com/install.sh | sh`, rồi
   `sudo tailscale up --operator=pan` (mở link đăng nhập in ra). Sau đó, không cần sudo:
   `tailscale serve --bg 8080` (chỉ máy đã đăng nhập Tailscale của mình) hoặc `tailscale funnel --bg 8080` (ai có link
   `https://<máy>.<tailnet>.ts.net` cũng mở được). Lần đầu Tailscale in link để chủ tài khoản bật Serve / Funnel. Mailpit
   chỉ qua tailnet, không bao giờ Funnel: `tailscale serve --bg --https=8025 http://127.0.0.1:8025`. Đổi
   `DIA_CHI_GIAO_DIEN` sang link ts.net rồi `docker compose up -d gui_thu`. Cấu hình `--bg` còn nguyên sau khi khởi động
   lại. Funnel là công khai: đổi mật khẩu các tài khoản nội bộ mẫu trước khi gửi link.
   IP người dùng: Tailscale gửi `X-Forwarded-For` = IP thật và **thay** header người dùng tự gửi; Caddy chỉ tin header
   này từ dải mạng Docker (`trusted_proxies static 172.16.0.0/12`, `deploy/Caddyfile`) — nếu không, mọi người dùng chung
   IP gateway `172.18.0.1` và giới hạn tần suất tính chung.
7. **Cập nhật**: chạy lại bước 1, rồi trên máy chủ `docker compose up -d --build` (`trien_khai` tự nâng database).
8. **Sao lưu hằng ngày** — máy chủ một ổ, không UPS nên phải có bản nằm ngoài máy:
   - Khoá (một lần, trên máy chủ): `mkdir -p ~/.config/sang-loc-cv && (umask 077; openssl rand -base64 32 >
     ~/.config/sang-loc-cv/khoa-sao-luu)`. **Mất khoá là mất mọi bản sao lưu** — chép thêm một bản ra ngoài máy chủ
     (máy Windows: `%USERPROFILE%\.sang-loc-cv\khoa-sao-luu`, KHÔNG để cạnh bản sao lưu) và vào trình quản lý mật khẩu.
   - Timer (người có sudo chạy một lần):
     ```bash
     sudo cp ~/projects/sang-loc-cv/deploy/systemd/sang-loc-cv-sao-luu.{service,timer} /etc/systemd/system/
     sudo systemctl daemon-reload && sudo systemctl enable --now sang-loc-cv-sao-luu.timer
     ```
     12:30 hằng ngày, `Persistent=true`: máy tắt lúc đó thì chạy bù ngay khi bật (xếp sau `sang-loc-cv.service`).
     `deploy/sao_luu.sh` dump bằng `dis_sao_luu` (chỉ đọc, vượt RLS từ migration 0013), kiểm mục lục bản dump, gói cùng
     volume tệp CV và số đếm `deploy/dem_sao_luu.sql`, mã hoá gpg AES256 → `~/sao_luu/sang-loc-cv_<ngày>_<giờ>.tar.gpg`.
   - Bản ngoài máy chủ: máy Windows chạy `deploy/keo_sao_luu.ps1` (chép vào `%USERPROFILE%\.sang-loc-cv\`) qua Task
     Scheduler — 2 giờ một lần và lúc đăng nhập, `scp` bản mới về `E:\SaoLuu_devbox`, giữ 30 bản, nhật ký
     `keo_sao_luu.log` cạnh đó. Đăng ký: `schtasks /Create /TN "SangLocCV - Keo sao luu" /XML
     %USERPROFILE%\.sang-loc-cv\keo_sao_luu_task.xml` (tệp mẫu `deploy/keo_sao_luu_task.xml` — sửa tên máy\người dùng).
     Không dùng rsync trong WSL: kéo dữ liệu lớn qua `ssh.exe` bị lỗi "write failed 11".
   - Thử khôi phục định kỳ: `deploy/khoi_phuc.sh --kiem <tệp>` — dựng vào PostgreSQL tạm, so số đếm (dòng, chính sách
     RLS, trigger, chỉ mục, hàm, số tệp). `pg_restore` chạy hai lượt (cấu trúc + dữ liệu + quyền, rồi chỉ mục / ràng buộc
     / trigger / RLS): một lượt thì chỉ mục `ky_nang_ten_chuan_uq` (→ `ext.unaccent`) được tạo bằng quyền `dis_owner`
     trước khi quyền USAGE trên schema `ext` được cấp lại → "permission denied for schema ext".

Đã chạy thử 2026-10-19 trên devbox (Ubuntu 26.04, 24 luồng, Docker 29.8, Compose 5.5): build lần đầu thành công,
`trien_khai` dựng database 0012 có pgvector; mọi cổng nghe ở `127.0.0.1` (`ss -tlnp`); bộ trình diễn nạp xong,
worker chấm 37 CV trong 16 giây; đăng nhập qua đường hầm SSH từ Windows được; `compose up -d --wait` trả về khi mọi dịch
vụ healthy (`trien_khai` thoát 0 không làm hỏng `--wait`).
Cùng ngày: unit systemd bật (`enabled`, `active`); Tailscale `serve` → web `https://devbox.tail5c8292.ts.net` và
Mailpit `:8025` (chỉ tailnet), mã 200. Nhật ký đăng nhập ghi IP Tailscale thật `100.x` (trước khi sửa Caddyfile:
`172.18.0.1`); gửi kèm `X-Forwarded-For: 1.2.3.4` qua ts.net vẫn ghi IP thật.
Bật Funnel cho web (`tailscale funnel --bg 8080`, Mailpit vẫn chỉ tailnet): từ Internet web 200, `:8025` không tới
được, `/api/docs` 404; đăng nhập qua Funnel ghi đúng IP công khai của người dùng, header giả bị bỏ. Trước khi bật, mật
khẩu mọi tài khoản trình diễn trên máy chủ được đổi sang một mật khẩu ngẫu nhiên mới (băm bằng `bam_mat_khau` trong
container api, `UPDATE core.nguoi_dung` + thu hồi phiên) — mật khẩu đó không ghi vào tài liệu nào của dự án.

Sao lưu (2026-10-19): database máy chủ 0012 → 0013 qua `trien_khai`; bản đầu 5,8 MB (42 người dùng, 37 CV, 37 tệp);
`khoi_phuc.sh --kiem` khớp mọi số đếm (81 chính sách RLS, 39 trigger, 151 chỉ mục, 64 hàm); khôi phục thật trên một
stack thử riêng (`COMPOSE_PROJECT_NAME=sang-loc-cv-thu`, cổng khác): từ database trống → đủ dữ liệu, đăng nhập được,
đọc được 37 tệp; bản kéo về E: giống hệt (SHA-256) và giải mã được bằng bản khoá trên Windows.

Lưu ý khi chạy script qua `ssh … 'bash -s' <<EOF`: `docker compose exec -T` đọc stdin và nuốt phần còn lại của script
(script dừng im lặng, không lỗi) — thêm `</dev/null` cho mọi lệnh `exec` không cần đầu vào.
