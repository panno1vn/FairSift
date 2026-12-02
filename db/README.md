# Cơ sở dữ liệu — Hệ thống sàng lọc CV (Đề tài 70)

Lược đồ vật lý cho PostgreSQL 15 trở lên (đã chạy thử trên PostgreSQL 18),
dựng từ ERD ở mục 6.3 của báo cáo và bổ sung phần phân quyền mức production.

## Chạy thử

```bash
python3 tools/build_sql.py                     # sinh db/sql/ từ models + ddl
./db/install.sh --lam-lai --co-du-lieu-mau     # dựng lại từ đầu, có dữ liệu mẫu
psql -v ON_ERROR_STOP=1 -d sang_loc_cv -f db/tests/kiem_thu_rls.sql
```

Thêm `--co-vector` nếu máy chủ đã cài pgvector (`apt install postgresql-18-pgvector`).

## Nguồn của lược đồ

Lược đồ có **hai nguồn**, ghép lại thành bộ SQL mà psql thật sự chạy:

| Thư mục | Nội dung | Sửa ở đây khi |
|---|---|---|
| `models/*.py` | Bảng, cột, kiểu, ràng buộc, chỉ mục, `ENUM`, domain (SQLAlchemy) | Thêm/đổi bảng, cột, ràng buộc |
| `ddl/*.sql` | Role, hàm, trigger, view, `GRANT`, RLS, phân mảnh, pgvector | Đổi những thứ SQLAlchemy không mô tả được |
| `sql/*.sql` | **Sinh ra** bằng `tools/build_sql.py` — đừng sửa tay | (không bao giờ) |
| `seed.py` | Dữ liệu danh mục và dữ liệu mẫu, viết bằng model | Đổi danh mục, dữ liệu mẫu |
| `alembic/` | Migration cho database *đang chạy* | Đã cài rồi mà cần đổi lược đồ |

Vì sao tách làm hai: SQLAlchemy mô tả gọn phần bảng và tự lo thứ tự khoá ngoại,
nhưng không diễn đạt được 69 chính sách RLS, 28 trigger, `GRANT` theo cột hay
bảng chia phân mảnh — nên phần đó giữ nguyên SQL thuần. `build_sql.py` chèn
domain và `ENUM` vào đúng chỗ đánh dấu trong `ddl/03_domain_ham.sql`.

Lược đồ sinh ra đã được đối chiếu với bản SQL viết tay trước đây bằng
`pg_dump -s`: giống nhau từng dòng, chỉ thêm 17 câu `COMMENT ON COLUMN`.

## Hai đường dựng lược đồ

- **Cài mới** — `./db/install.sh`, chạy `db/sql/`. Cuối cùng script tự
  `alembic stamp head` để đánh dấu database đã ở mốc `0001`.
- **Database đang chạy** — sửa `models/*.py`, rồi
  `.venv/bin/alembic revision --autogenerate -m "mo ta"` và `alembic upgrade head`.
  Autogenerate chỉ thấy bảng và chỉ mục, nên thay đổi ở `ddl/` phải tự viết thêm
  vào revision.

Sửa `models/` mà quên `build_sql.py` thì hai đường này lệch nhau. Kiểm tra bằng
`alembic revision --autogenerate`: lược đồ khớp thì revision sinh ra phải rỗng.

## Thứ tự các tệp trong `db/sql/`

| Tệp | Nội dung | Chạy bằng |
|---|---|---|
| `00_cum_role.sql` | Tạo role ở mức cụm, cấp quyền chuyển role cho `dis_app` | superuser |
| `01_tao_database.sql` | `CREATE DATABASE`, timeout, timezone | superuser |
| `02_schema_extension.sql` | Extension và 6 schema | superuser |
| `03_kieu_du_lieu.sql` | Domain, enum, hàm sinh khoá, hàm danh tính phiên | `dis_owner` |
| `04_core_rbac.sql` | Người dùng, phòng ban, vai trò, quyền, phiên đăng nhập | `dis_owner` |
| `05_danh_muc.sql` | Kỹ năng, từ đồng nghĩa, ngoại ngữ, bậc học, tham số, phiên bản mô hình | `dis_owner` |
| `06_ho_so_cv.sql` | Tệp CV và dữ liệu AI trích xuất | `dis_owner` |
| `07_tuyen_dung.sql` | Vị trí, tiêu chí, đơn ứng tuyển, chấm điểm | `dis_owner` |
| `08_phong_van.sql` | Lịch, người phỏng vấn, đánh giá, quyết định | `dis_owner` |
| `09_audit.sql` | Nhật ký chia phân mảnh theo tháng | `dis_owner` |
| `10_ham_trigger.sql` | Trigger nghiệp vụ và trigger ghi nhật ký | `dis_owner` |
| `11_view.sql` | View nghiệp vụ, gồm view hồ sơ khuyết danh | `dis_owner` |
| `12_phan_quyen.sql` | `GRANT` theo từng role, có cấp quyền theo cột | superuser |
| `13_rls.sql` | Chính sách Row Level Security | superuser |
| `15_pgvector_tuy_chon.sql` | Bảng vector ngữ nghĩa (tuỳ chọn) | superuser |
| `99_go_bo.sql` | Xoá toàn bộ schema — chỉ dùng khi dựng lại môi trường thử | superuser |

Dữ liệu khởi tạo không còn là tệp SQL: `db/seed.py` nạp vai trò, quyền, danh mục
và dữ liệu mẫu qua chính model SQLAlchemy, nên không thể lệch tên cột với lược đồ.

Ngoài bộ sinh ra còn `db/thu_vai_tro.sql` — kịch bản xem thử phân quyền theo
từng vai trò, viết tay để mở bằng DBeaver, không nằm trong đường cài đặt.

## Quy mô

38 bảng trong 5 schema nghiệp vụ, 9 view, 117 chỉ mục, 77 ràng buộc `CHECK`,
59 khoá ngoại, 19 ràng buộc duy nhất, 1 ràng buộc `EXCLUDE`, 28 trigger,
69 chính sách RLS (đếm trên bản dựng mới ở migration 0007, không tính phân mảnh nhật ký).

## Hai nguồn chấm điểm

`tuyen_dung.ket_qua_cham_diem.nguon_cham` nhận hai giá trị:

| Giá trị | Nghĩa |
|---|---|
| `cong_thuc` | Công thức trọng số ở mục 6.5 của báo cáo — bản đối chứng, là cột chính trên giao diện |
| `mo_hinh` | Mô hình xếp hạng đã huấn luyện (`danh_muc.phien_ban_mo_hinh.loai_mo_hinh = 'cham_diem'`) |

Mỗi đơn ứng tuyển có đúng **một bản mới nhất cho mỗi nguồn**, ép bằng chỉ mục
duy nhất `cham_diem_moi_nhat_uq (don_id, nguon_cham) WHERE la_ban_moi_nhat`.
Hàm `xep_hang_vi_tri()` tính thứ hạng tách riêng theo từng nguồn, và
`v_bang_xep_hang` lấy cột chính từ `cong_thuc`, cột đối chứng từ `mo_hinh`.

View `v_doi_chung_xep_hang` đặt hai thứ hạng cạnh nhau — đây là số liệu cho cổng
thăng cấp: mô hình chỉ được đặt `dang_su_dung = true` khi thắng công thức trên
tập kiểm tra và không làm thiên lệch xấu đi.

**Cảnh báo khi viết truy vấn mới:** mọi câu `JOIN` vào `ket_qua_cham_diem` theo
`la_ban_moi_nhat` đều **phải** kèm điều kiện `nguon_cham`, nếu không sẽ nhân đôi
số dòng.

## Kết nối bằng DBeaver hoặc pgAdmin

Xem `docs/huong-dan-ket-noi-dbeaver.md`.

## Phân quyền hai tầng

**Tầng ứng dụng** — bốn bảng `core.vai_tro`, `core.quyen`, `core.vai_tro_quyen`,
`core.nguoi_dung_vai_tro`. Quyết định người dùng nhìn thấy menu và nút bấm nào.
Vai trò có **phạm vi phòng ban** và **thời hạn hiệu lực**, nên uỷ quyền tạm thời
không phải sửa dữ liệu gốc.

**Tầng database** — role PostgreSQL + `GRANT` + Row Level Security. Ứng dụng có
lỗi cũng không vượt qua được lớp này.

```
             ┌──────────────┐
  người dùng │  dis_app     │  pool kết nối, tự nó gần như không có quyền gì
             └──────┬───────┘
                    │ SET LOCAL ROLE <role theo vai trò>
                    │ SET LOCAL app.nguoi_dung_id = '<uuid>'
   ┌────────────────┼────────────────┬──────────────┬─────────────────┐
dis_ung_vien  dis_tuyen_dung  dis_truong_bo_phan  dis_quan_tri  dis_dich_vu_ai
```

Mỗi request mở một transaction, đặt role và danh tính, làm việc, rồi đóng lại.
Hết transaction thì `SET LOCAL` tự hết hiệu lực, không rò rỉ sang request sau.

`dis_app` được tạo với **`NOINHERIT`**, và membership được cấp bằng
`GRANT ... WITH INHERIT FALSE`. Đây là chi tiết quyết định cả mô hình: mặc định
của PostgreSQL là role thành viên tự động gom quyền của mọi role cha, nên nếu để
mặc định thì `dis_app` đọc được mọi bảng mà không cần `SET ROLE`, và RLS cũng áp
dụng theo kiểu hợp của cả 5 role. Từ PostgreSQL 16, cờ này được chốt **ngay lúc
`GRANT`** và không đổi theo `ALTER ROLE` về sau, nên phải nói rõ ở chính câu
`GRANT`. Phép thử 13 kiểm tra đúng chỗ này.

Hai role đăng nhập riêng nằm ngoài ứng dụng: `dis_bi` (chỉ đọc, phục vụ báo cáo)
và `dis_sao_luu` (chỉ đọc, phục vụ `pg_dump`).

## Bốn điểm đáng chú ý về bảo mật

1. **Dịch vụ AI không đọc được danh tính ứng viên.** `dis_dich_vu_ai` không có
   quyền `SELECT` trên `core.nguoi_dung`, và trên `ho_so.thong_tin_trich_xuat`
   nó chỉ được cấp quyền đọc *một số cột* kỹ thuật. Muốn chấm điểm thì đọc qua
   view `ho_so.v_ho_so_khuyet_danh` — view này cố ý để chế độ security definer,
   nên là cánh cửa duy nhất. Đây là cách hiện thực yêu cầu "che tên, tuổi, giới
   tính, ảnh khi chấm điểm" ở mục 6.6 của báo cáo.

2. **Chuyên viên tuyển dụng không sửa được điểm.** Không role nào được cấp
   `UPDATE` trên `tuyen_dung.ket_qua_cham_diem` ngoài `dis_dich_vu_ai`. Muốn đổi
   kết quả thì phải đổi tiêu chí rồi chấm lại, và việc đổi tiêu chí có ghi nhật ký.

3. **Nhật ký chỉ ghi thêm.** Không role nào có `UPDATE`/`DELETE` trên
   `audit.nhat_ky_hoat_dong`, kể cả quản trị viên. Bản ghi vào bảng qua trigger
   `audit.ghi_nhat_ky()` chạy `SECURITY DEFINER`, nên ứng dụng không bỏ qua được
   một dòng nhật ký. Trigger cũng loại bỏ `mat_khau_hash`, `token_hash` và
   `du_lieu_tho` trước khi ghi.

4. **Phạm vi phòng ban.** Chuyên viên tuyển dụng của phòng CNTT không nhìn thấy
   tin và hồ sơ của phòng Kinh doanh — không phải do giao diện lọc, mà do chính
   sách RLS lọc ngay trong cơ sở dữ liệu.

## Kiểm thử

`tests/kiem_thu_rls.sql` chạy 24 phép thử, mô phỏng đúng cách ứng dụng thật kết
nối. Sai một phép thử là script dừng và báo lỗi. Phép thử phía backend (Python) ở `backend/tests/`.

| # | Phép thử |
|---|---|
| 1 | Ứng viên chỉ thấy đơn của chính mình |
| 2 | Ứng viên chỉ đọc được tài khoản của chính mình |
| 3 | Tin nháp và tin chờ duyệt không lọt ra cổng ứng viên |
| 4 | Chuyên viên tuyển dụng chỉ thấy vị trí trong phạm vi phòng ban |
| 5 | Chuyên viên tuyển dụng không sửa được điểm do AI chấm |
| 6 | Dịch vụ AI không đọc được bảng tài khoản |
| 7 | Dịch vụ AI không đọc được họ tên trên CV, chỉ đọc được hồ sơ khuyết danh |
| 8 | Không ai sửa hoặc xoá được nhật ký hoạt động |
| 9 | Tổng trọng số tiêu chí phải bằng 100% |
| 10 | Một người phỏng vấn không nhận hai cuộc phỏng vấn trùng giờ |
| 11 | Trigger ghi nhật ký có chạy và không chép mã băm mật khẩu |
| 12 | Bảng xếp hạng trả về đúng dữ liệu cho chuyên viên tuyển dụng |
| 13 | `dis_app` tự nó không có quyền gì, và mọi membership đều `INHERIT FALSE` |
| 14 | Hàm trích đặc trưng cho mô hình chỉ phụ thuộc view khuyết danh |
| 15 | Ứng viên không thấy điểm, thứ hạng; chỉ thấy kỹ năng khớp / còn thiếu |
| 16 | Ứng viên vẫn đọc được tin mình đã nộp sau khi tin đóng |
| 17 | `dis_app` chỉ tự gọi được 6 hàm xác thực; hàm không lộ tài khoản khác; phiên xoay vòng; khoá sau 5 lần sai |
| 18 | View khuyết danh dùng số năm / bậc học bộ trích đọc được khi chưa có dòng chi tiết; JLPT được quy đổi |
| 19 | Đổi tiêu chí thì đơn đã chấm quay về chờ chấm lại |
| 20 | Máy trạng thái đơn: ứng viên không tự đặt `trung_tuyen`, AI không tự loại, chuyên viên không nhảy cóc |
| 21 | Đơn chỉ nộp được bằng CV của chính ứng viên |
| 22 | Chỉ trưởng bộ phận đăng tin; gửi duyệt cần đủ tiêu chí; ứng viên xem được tiêu chí tin đang đăng |
| 23 | Bản chụp hiển thị ghi qua hàm, người xem lấy từ phiên, chuyên viên không đọc lại được |
| 24 | Chấm lại lần hai: mỗi (đơn, nguồn chấm) vẫn đúng một bản mới nhất |

## Khác biệt so với ERD trong báo cáo

Bốn điểm dưới đây là thay đổi có chủ đích khi chuyển từ ERD sang lược đồ vật lý;
mục 6.3 của báo cáo đã được cập nhật theo.

| Trong ERD | Ở lược đồ vật lý | Lý do |
|---|---|---|
| `NguoiDung.vai_tro` là một cột | 4 bảng RBAC + role PostgreSQL | Một người giữ nhiều vai trò, vai trò có phạm vi và thời hạn |
| `HoSoCV` – `ThongTinTrichXuat` là 1–1 | 1–N, đánh dấu `la_ban_moi_nhat` | Trích xuất lại khi mô hình nâng cấp mà vẫn giữ kết quả cũ |
| `DonUngTuyen` – `KetQuaChamDiem` là 1–1 | 1–N, có `phien_ban_cham` | Chấm lại khi tiêu chí đổi, vẫn tra được phiên bản trước |
| `KyNang.cac_tu_dong_nghia` là một ô văn bản | Bảng `danh_muc.tu_dong_nghia` | Đánh chỉ mục được, tra cứu không phải quét toàn bảng |
| Không có bảng nào chứa ngoại ngữ | `danh_muc.ngon_ngu`, `danh_muc.quy_doi_ngoai_ngu`, `ho_so.ngoai_ngu_cv` | Ngoại ngữ chiếm 10% điểm tổng nhưng ERD chưa có chỗ lưu |

## Lưu ý khi triển khai thật

- Đổi toàn bộ mật khẩu trong `00_cum_role.sql`, lưu trong trình quản lý bí mật.
- `pg_hba.conf` nên buộc `scram-sha-256` và `hostssl` cho mọi role `dis_*`.
- Chạy `db/install.sh` **không** kèm `--co-du-lieu-mau` để khỏi nạp dữ liệu mẫu.
- Đặt lịch chạy hằng tháng: `SELECT audit.tao_phan_manh_thang(...)` cho tháng kế tiếp.
- Đặt lịch chạy hằng ngày: `SELECT core.an_danh_ho_so_het_han()`.
