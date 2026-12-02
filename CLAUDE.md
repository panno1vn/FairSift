# Ghi chú cho Claude Code

## Nguồn duy nhất của mỗi loại nội dung

- **Báo cáo chính (từ 2026-10-18): cuốn đồ án theo mẫu của giảng viên** — nguồn `docs/BaoCao_DoAn_DeTai70.md`, dựng bằng
  `.venv/bin/python tools/build_do_an.py --pdf` ra `docs/BaoCao_DoAn_DeTai70.docx` + `.pdf` (LibreOffice trong image Docker
  `gotenberg/gotenberg:8` xuất PDF rồi điền số trang vào mục lục; bỏ `--pdf` thì Word tự tính lại mục lục khi mở). Định
  dạng chép từ mẫu (nhật ký mục 38): bìa PTIT, Heading 1 = `# CHƯƠNG I. …`, `## I. …`, `### 1) …`; hình
  `![Hình 3.1 Tên](đường/dẫn.png)`, chú thích bảng `*Bảng 3.1 Tên*` đặt TRƯỚC bảng, đánh số theo chương (thêm hình / bảng
  thì đánh lại số các hình / bảng sau trong cùng chương và tham chiếu tới chúng); `<!-- cot: 27 23 15 35 -->` trước bảng
  để đặt bề rộng cột. Khối `---bia` đầu tệp: thông tin bìa.
- Báo cáo tiến độ cũ: `docs/BaoCao_TienDo_DeTai70.md` → `BaoCao_TienDo_DeTai70_v2.docx` (`build_docx.py`) — giữ để tham
  khảo, không cập nhật song song nữa. **Không** sửa trực tiếp file `.docx` nào — đều là kết quả sinh ra.
- Sơ đồ: `diagrams/he-thong-sang-loc-cv.drawio`, sinh từ `tools/build_diagrams.py`.
- `docs/BaoCao_TienDo_DeTai70.docx` là **bản gốc**, giữ nguyên, không sửa.
- Cơ sở dữ liệu: `db/models/*.py` (bảng, cột, ràng buộc, chỉ mục, `ENUM`, domain) và
  `db/ddl/*.sql` (role, hàm, trigger, view, `GRANT`, RLS, phân mảnh). `db/sql/` là
  **kết quả sinh ra** từ hai thứ đó, không sửa trực tiếp. Phần mô tả trong báo cáo
  (cuốn đồ án mục III.VI, III.VI.4) phải khớp với lược đồ, không được lệch.

## Git và GitHub

Từ 2026-12-02 dự án là repo git, đẩy lên **https://github.com/panno1vn/FairSift — repo CÔNG KHAI** (tên tiếng Anh của
dự án: FairSift). `data/` (CV thật, nhãn, dump database thật), `.env`, `*.dump`, `*.tar.gpg`, `.claude/settings.local.json`
nằm trong `.gitignore` và **không bao giờ** được commit (Luật Bảo vệ dữ liệu cá nhân 2025). Repo trình bày FairSift là
**dự án cá nhân của Trần Đăng Khôi**: tài liệu nộp môn học theo nhóm (cuốn đồ án, báo cáo tiến độ, slide / kịch bản / sổ tay
bảo vệ, kịch bản và trang quay video, nhật ký công việc) cùng script chỉ dùng để dựng chúng và `chep_ban_giao.sh` cũng nằm
trong `.gitignore` — vẫn sửa và dựng ở máy như cũ, chỉ không lên repo. Tệp đưa lên không ghi tên thành viên khác, "Nhóm 5",
mã lớp hay MSSV (`build_docx.py` chỉ ghi tên đề tài ở chân trang). `README.md` là trang đầu repo, viết **tiếng Anh**
(ngoại lệ của quy ước tiếng Việt); số liệu trong đó phải khớp `docs/tong-quan-du-an.md`. Trước mỗi lần push: xem
`git status`, quét tệp mới tìm bí mật / email / số điện thoại ngoài bộ hư cấu `tools/trinh_dien/`. Commit / push chỉ khi
người dùng yêu cầu. Máy chủ devbox vẫn nhận code bằng `deploy/day_len_may_chu.sh` (rsync), không `git clone`.

## Sau khi sửa

```bash
.venv/bin/python tools/build_do_an.py --pdf   # sau khi sửa cuốn đồ án (cần Docker đang chạy)
python3 tools/build_docx.py        # sau khi sửa báo cáo tiến độ cũ
python3 tools/build_diagrams.py    # sau khi sửa tools/build_diagrams.py
python3 tools/render_diagrams.py   # sau khi sơ đồ đổi, để xuất lại PNG
```

Sửa sơ đồ thì phải chạy đủ ba bước: `build_diagrams.py` → `render_diagrams.py` → `build_do_an.py --pdf`,
nếu không bản Word vẫn giữ hình cũ.

`build_diagrams.py` ghi đè toàn bộ file `.drawio`. Nếu đã có chỉnh sửa tay trên
app.diagrams.net thì phải chuyển thay đổi đó vào script trước, hoặc dùng MCP `set_page`
để chỉ sửa đúng một trang.

## Cơ sở dữ liệu

```bash
python3 tools/build_sql.py                        # sinh lại db/sql/ từ models + ddl
./db/install.sh --lam-lai --co-du-lieu-mau        # dựng lại từ đầu
psql -v ON_ERROR_STOP=1 -d sang_loc_cv -f db/tests/kiem_thu_rls.sql
```

Sửa lược đồ thì phải chạy lại đủ ba lệnh trên. Bỏ `build_sql.py` là dựng lại bằng
bộ SQL cũ, chạy êm mà không có thay đổi vừa sửa.

Với database đã cài rồi thì không dựng lại mà sinh migration:
`.venv/bin/alembic revision --autogenerate -m "mo ta"` rồi `alembic upgrade head`.
Autogenerate chỉ thấy bảng và chỉ mục — thay đổi ở `db/ddl/` phải tự viết vào
revision. Lược đồ khớp models thì revision sinh ra phải **rỗng**; dùng đúng cách
này để kiểm tra có lệch hay không.

Sửa lược đồ rồi thì rà lại những chỗ mô tả cùng một thiết kế:

- đổi bảng hoặc quan hệ → mục III.VI (ERD, lược đồ vật lý, cấu trúc bảng) / III.VI.4 của cuốn đồ án, trang 4, trang 8
  và trang 18 (sơ đồ lớp) của `.drawio`;
- đổi tên bảng hoặc thêm bảng → mục III.VI.3 (danh sách bảng), III.VIII.2 của cuốn đồ án và trang 13 (`DFD mức 1`),
  vì kho dữ liệu trên sơ đồ ghi đúng tên bảng thật;
- đổi nhãn `ENUM` trạng thái trong `db/models/kieu.py` → mục III.II của cuốn đồ án
  và trang 10, trang 11 của `.drawio`.

Sao lưu: `deploy/sao_luu.sh` (pg_dump bằng `dis_sao_luu` — `BYPASSRLS` từ 0013, vì `pg_read_all_data` không vượt RLS;
+ volume tệp CV, mã hoá gpg), khôi phục `deploy/khoi_phuc.sh` (`--kiem` = dựng vào PostgreSQL tạm rồi so số đếm
`deploy/dem_sao_luu.sql`). `pg_restore` phải chạy hai lượt: chỉ mục biểu thức gọi `ext.unaccent` bằng quyền `dis_owner`
trước khi ACL của schema `ext` được cấp lại. Đổi lược đồ thì chạy `khoi_phuc.sh --kiem` trên một bản sao lưu mới.

Danh mục kỹ năng đã duyệt (564 kỹ năng, 782 từ đồng nghĩa) đi kèm mọi bản cài qua `db/du_lieu/tu_dien_ky_nang.sql`
— tệp **sinh ra** bởi `tools/xuat_tu_dien_ky_nang.py` từ database thật, không sửa tay. `install.sh` (cài mới) và
`deploy/trien_khai.sh` (mỗi lần cập nhật) nạp nó, chỉ thêm cái còn thiếu. Sửa danh mục ở database rồi xuất lại.

Phân quyền chia hai tầng: bảng `core.vai_tro` / `core.quyen` ở tầng ứng dụng, và
role + `GRANT` + Row Level Security ở tầng database. Thêm bảng mới thì phải thêm
`GRANT` trong `db/ddl/12_phan_quyen.sql` và chính sách RLS trong `db/ddl/13_rls.sql`,
nếu không bảng đó sẽ không role nào đọc được.

Role `dis_khach` (người chưa đăng nhập, trang `/viec-lam`) **không có quyền trên bảng nào** — chỉ đọc hai view
security definer `tuyen_dung.v_tin_cong_khai`, `v_tieu_chi_cong_khai`; điều kiện trong view là ranh giới. Muốn
khách thấy thêm gì thì sửa view, đừng `GRANT` bảng cho `dis_khach`; chạy lại phép thử 25. Cột
`don_ung_tuyen.nguon_ung_tuyen` (kênh hồ sơ đến) chỉ để đo kênh — không đưa vào view khuyết danh hay đặc trưng.

Nhập CV hàng loạt (`tuyen_dung.lo_nhap_cv`, `dong_lo_nhap`): tài khoản + CV + đơn của hồ sơ nhập hộ **chỉ** tạo qua hàm
`SECURITY DEFINER` `ho_so.nhap_cv_ho` (gộp trùng theo mã băm tệp, email / SĐT của hồ sơ cũng nhập hộ; tài khoản tự
đăng ký chỉ gộp khi email **đã xác minh** — chưa xác minh thì ai đăng ký trước bằng email người khác sẽ nhận CV của họ). Worker chỉ ghi họ tên / email / SĐT đọc được (`ai/lien_he.py`, không thuộc
bản chép của bộ huấn luyện), không đọc lại được. `mat_khau_hash` được NULL — mọi chỗ đọc mật khẩu phải chịu được NULL.
Thư tới hộp thư tuyển dụng (IMAP, worker `doc_hop_thu.py`, 0018) vào cùng hai bảng đó qua `tuyen_dung.nhan_cv_tu_hop_thu`
(lô nguồn `email` đứng tên người tạo tin) — worker không có quyền INSERT lô. Không ghi người gửi / tiêu đề thư vào lô hay
nhật ký (lô không thuộc `core.an_danh_ung_vien`); không xoá, không trả lời thư, chỉ chuyển thư mục. Phép thử dùng hộp thư giả;
chưa đặt `SANG_LOC_IMAP_HOST` thì worker không đọc hộp thư.
Đăng nhập một lần (`api/sso.py`, OpenID Connect Google / Entra): chỉ khớp email đã xác minh với tài khoản NHÂN VIÊN đang hoạt
động qua `core.tai_khoan_dang_nhap` — không tạo tài khoản, không mở cho ứng viên, token chỉ mang vai trò nội bộ. Lỗi trả về
bằng chuyển hướng `/dang-nhap?sso_loi=` (không phải JSON); `tu` lọc chống chuyển hướng ra ngoài. Redirect URI =
`DIA_CHI_GIAO_DIEN` + `/api/xac-thuc/sso/callback`, phải khai trùng từng ký tự ở nhà cung cấp.
Hàm SECURITY DEFINER mới: tạo xong phải `REVOKE ALL … FROM PUBLIC` (tệp 13 trở đi chạy sau lệnh thu quyền đồng loạt),
và so `citext` trong hàm có `search_path` không gồm `ext` thì viết `OPERATOR(ext.=)`.

Thư (`core.thu_cho_gui`, `core.ma_xac_thuc`): xếp thư bằng `core.xep_thu` trong CÙNG giao dịch với sự kiện, không gửi SMTP
từ API. Tiến trình `gui_thu` (role `dis_gui_thu`, không phải `dis_dich_vu_ai`) chỉ thấy hàng đợi; mã trong đường dẫn sinh
lúc gửi, database chỉ giữ SHA-256. Không thư kết quả nào tự gửi — chỉ khi người bấm chọn (`gui_thu` của API). Các đường
không cần đăng nhập (quên mật khẩu, ứng tuyển nhanh) phải trả lời như nhau dù email có tài khoản hay không. Hàm mà
`dis_app` gọi thẳng không được nhận tham số kiểu ENUM của `tuyen_dung` / `ho_so` (dis_app không có USAGE trên hai schema
đó): nhận `text`, ép kiểu trong hàm. Viết migration thì so định nghĩa bằng `db/tests/so_dinh_nghia.sql` (đầu tệp có cách
dùng) — `alembic check` không thấy hàm, RLS, GRANT.

Sửa thông tin trích xuất (0014): không role nào ghi thẳng vào `thong_tin_trich_xuat` / bảng con (trừ dịch vụ AI tạo bản AI)
— ứng viên / chuyên viên sửa qua hàm `SECURITY DEFINER` `ho_so.sua_trich_xuat`, hàm tạo bản MỚI (`nguon_trich_xuat`,
`sua_tu_id`), bản AI giữ làm nhãn người. Hàm chép vector sang `ho_so.vector_ho_so` — bảng pgvector do superuser tạo, nên
`dis_owner` cần quyền + chính sách riêng ở `15_pgvector_tuy_chon.sql`; database thử trên máy không cài pgvector, chỉ kịch bản
đầu-cuối trên Docker chạm tới nhánh này.

Quản trị người dùng (0015): mời nhân viên / gán vai trò / khoá / gửi lại thư chỉ qua hàm `SECURITY DEFINER` ở
`10_ham_trigger.sql` mục 15 (dù `dis_quan_tri` có quyền bảng) — chỉ ba vai trò nội bộ, không tự gỡ quyền / tự khoá, luôn còn
một quản trị viên, tài khoản ứng viên không kiêm vai trò nội bộ. Kỹ năng mới do người đề xuất phải qua
`danh_muc.de_xuat_ky_nang` (`da_duyet` mặc định true — INSERT thẳng là thành kỹ năng đã duyệt).

Tham số (0016): màn hình chỉ sửa tham số có trong danh sách `THAM_SO` của `api/quan_tri.py` và THẬT SỰ được đọc (đọc
bằng `danh_muc.tham_so(ma, mac_dinh)` — bản cài không kèm dữ liệu mẫu không có dòng tham số). Nối thêm tham số thì thêm vào
danh sách đó cùng chỗ đọc nó; đừng cho sửa con số không ai đọc. Dọn hồ sơ hết hạn lưu: worker gọi `core.don_dep_het_han()`
mỗi 24 giờ, xoá tệp mỗi 10 phút (`ho_so.tep_can_xoa`, `tuyen_dung.tep_lo_nhap_can_xoa`) — KHÔNG hoàn tác được; ứng viên còn
đơn chưa khép không có hạn lưu. Ẩn danh một ứng viên (hết hạn lưu, hoặc ứng viên tự xoá qua `core.xoa_du_lieu_cua_toi`) chỉ đi
qua `core.an_danh_ung_vien` (0017): thêm cột / bảng chứa dữ liệu định danh của ứng viên thì gỡ ở hàm đó, và đó là chỗ duy nhất
được sửa `audit.nhat_ky_hoat_dong` (gỡ khoá họ tên / email / SĐT). Tệp lô nhập không thành CV bị xoá sau
`luu_tru.so_ngay_giu_tep_lo_nhap` ngày.

Phỏng vấn (0012): thư mời / thư huỷ (kèm `.ics`, dựng ở `gui_thu/mau.py`) và thông báo `core.thong_bao` do trigger
`tuyen_dung.bao_tin_lich()` xếp theo đúng mũi tên lịch — endpoint không tự xếp. Trúng tuyển chỉ qua
`POST /don/{id}/quyet-dinh` (trigger đơn đòi dòng `quyet_dinh_tuyen_dung`); điểm trong quyết định do trigger chụp. Ứng
viên đọc `quyet_dinh_tuyen_dung` **theo cột** (không điểm, không lý do) — đừng `GRANT` cả bảng. Dự phòng (0017): quyết định
`du_phong` giữ đơn ở `da_phong_van`, ứng viên không thấy (RLS `qd_cua_toi`), là dòng quyết định DUY NHẤT sửa được — chỉ để
chốt thành trúng tuyển / không trúng tuyển (trigger `kiem_tra_quyet_dinh` chạy cả `UPDATE OF` các cột quyết định). Giờ phỏng vấn cố định giờ
Việt Nam ở thư (`tuyen_dung.gio_viet`), `.ics` (ghi UTC) và giao diện (`nhan.ts`), không theo múi giờ máy.
Trigger chạy quyền người gọi: đừng viết `IF A AND NOT EXISTS (SELECT … FROM bảng_mà_role_khác_không_đọc_được)` — quyền
của truy vấn con bị kiểm lúc lập kế hoạch dù A sai (worker AI hỏng ở mọi lần đổi trạng thái đơn); viết `IF` lồng nhau.

`tuyen_dung.ket_qua_cham_diem` có **hai dòng cho mỗi đơn**, phân biệt bằng
`nguon_cham` (`cong_thuc` = công thức trọng số đối chứng, `mo_hinh` = mô hình xếp
hạng đã huấn luyện). Mọi câu `JOIN` vào bảng này theo `la_ban_moi_nhat` **phải**
kèm điều kiện `nguon_cham`, nếu không số dòng nhân đôi. Trigger
`dat_ban_cham_diem_moi_nhat()` và hàm `xep_hang_vi_tri()` cũng tính riêng theo
từng nguồn.

## Backend

Code ở `backend/` (FastAPI + worker AI), triển khai bằng `compose.yaml` + `deploy/`. Đọc
`backend/README.md` trước khi sửa. Phép thử: `cd backend && <đường dẫn tuyệt đối>/.venv/bin/python -m pytest -q`
trên database thử `sang_loc_cv_thu` — **không chạy worker hay phép thử trên `sang_loc_cv`** (database thật).

- Mọi kết nối đi qua `sang_loc.csdl.giao_dich(role, …)` (`SET LOCAL ROLE` + `set_config`); endpoint dùng
  `Csdl(...)` — dependency `scope="function"` để COMMIT xong mới trả response.
- `backend/sang_loc/ai/` có bản chép của `tools/du_lieu_local/` (bộ trích, hàm che, đặc trưng). Sửa một bên
  phải sửa bên kia và chạy `tests/test_khop_huan_luyen.py`. Huấn luyện lại → `backend/scripts/dong_goi_mo_hinh.py`.
- Chuyển trạng thái đơn / tin / lịch phỏng vấn: bảng ở `backend/sang_loc/trang_thai.py` và trigger ở
  `db/ddl/10_ham_trigger.sql` (mục 9) phải khớp — `tests/test_trang_thai.py`, `tests/test_phong_van.py`.
- Thêm bảng mới mà backend ghi vào: ngoài `GRANT` / RLS, kiểm cả quyền theo cột của `dis_dich_vu_ai`.
- Lớp chữ của PDF đọc bằng PDFium (`pypdfium2`), **không** dùng pypdf: pypdf chèn dấu cách quanh chữ có dấu với PDF
  xuất từ trình duyệt / Canva ("Kinh nghi ệ m") và mọi CV PDF tiếng Việt bị chấm như CV trống (`tests/test_doc_van_ban.py`).

## Giao diện

Code ở `frontend/` (React + TypeScript + Vite). Đọc `frontend/README.md` trước khi sửa. Kiểm:
`cd frontend && npm run kiem-kieu && npm test`; kịch bản đầu-cuối `frontend/e2e/chay.sh` chạy trên stack
Docker dev (có ghi dữ liệu). Sửa giao diện thì build lại image `web`: `docker compose build web && docker compose up -d web`.

- API nằm dưới `/api`; Caddy (`deploy/Caddyfile`) chuyển `/api/*` sang api và phục vụ `dist/` cho phần còn lại.
- Nút chuyển trạng thái lấy từ `chuyen_duoc` của API, không chép bảng mũi tên sang TypeScript.
- API không trả 401 cho lỗi nghiệp vụ (ví dụ sai mật khẩu khi xác nhận xoá dữ liệu): `client.ts` coi 401 là hết phiên, làm
  mới rồi đăng xuất người dùng — dùng 422.
- Sau đăng nhập / đăng ký mọi lệnh điều hướng (kể cả `<Navigate>` khi `toi` vừa có) dùng `trangSauDangNhap(tu, …)`,
  nếu không `?nguon=` và bước nộp dở bị mất (kịch bản đầu-cuối bước 3 bắt lỗi này).
- Ứng viên không thấy điểm / thứ hạng ở bất kỳ màn hình nào; đổi màn hình theo phác thảo thì rà Bảng 10c của báo cáo.

## Dữ liệu trình diễn

`tools/trinh_dien/` (đọc `README.md` ở đó): 10 tin tuyển dụng và 37 ứng viên **hư cấu** với CV PDF / DOCX / ảnh / scan
trông như thật, nạp qua đúng API như người dùng thật. `chay.sh --dung-lai` **xoá** database và tệp CV của stack Docker
dev rồi nạp lại (cần `CO_DU_LIEU_MAU=0`). Viết thêm CV thì chạy `kiem_doc.py` — hệ thống phải đọc ra đúng số năm,
bậc học. Không bao giờ đưa CV thật của người thật vào bộ này (Luật Bảo vệ dữ liệu cá nhân 2025; web trình diễn có link công khai).

## Phần AI

Lúc hệ thống vận hành **không gọi API AI bên ngoài** — mọi mô hình chạy tại chỗ
(OCR, embedding `multilingual-e5-base` 768 chiều, `lightgbm-lambdarank`). Trích
xuất bằng từ điển + biểu thức chính quy, giải thích bằng mẫu câu dựng từ đóng góp
đặc trưng. Mô hình ngôn ngữ lớn chỉ dùng ngoại tuyến để dựng dữ liệu huấn luyện
(mục 6.12 của báo cáo). Đừng đưa lệnh gọi API vào luồng vận hành, và đừng mô tả
kiến trúc như còn gọi ra ngoài.

Bước trích đặc trưng cho mô hình **phải đọc qua** `ho_so.v_ho_so_khuyet_danh`,
không đọc bảng gốc — nếu không mô hình học được tuổi và giới tính, và toàn bộ
đảm bảo của RLS mất hiệu lực trong im lặng.

## Nhật ký công việc

Mỗi khi xong một việc hoặc chuyển sang việc mới, dùng skill `nhat-ky` để cập nhật
`docs/Nhat_ky_cong_viec.md` — một file duy nhất, mỗi việc một mục, có mục lục ở đầu.
Vẫn là việc cũ thì sửa mục cũ, không tạo mục trùng.

## Quy ước nội dung

- Toàn bộ tài liệu viết bằng tiếng Việt, dùng thuật ngữ nghiệp vụ tiếng Việt
  (tên bảng, tên trường trong ERD viết không dấu theo kiểu `snake_case`).
- Giữ nguyên nguyên tắc xuyên suốt của đề tài: **AI chỉ đề xuất điểm và thứ hạng,
  không tự động loại ứng viên**. Mọi mô tả chức năng phải nhất quán với điều này.
- Bảng màu dùng chung cho sơ đồ định nghĩa ở `tools/drawio_lib.py` (biến `C`):
  xanh dương = người dùng, xanh lá = xử lý nghiệp vụ, tím = AI, cam = dữ liệu,
  vàng = điểm quyết định, đỏ = dịch vụ ngoài / ngoại lệ.

## Slide

- Slide về draw.io — nguồn: `tools/build_slides.py` (tự dựng OOXML bằng `zipfile`,
  không cần thư viện ngoài); kết quả: `docs/Slide_GioiThieu_DrawIO.pptx`.
- Slide về Visual Paradigm — nguồn: `tools/build_slides_vp.py` (dùng lại hạ tầng
  của `build_slides.py`); kết quả: `docs/Slide_GioiThieu_VisualParadigm.pptx`.
- **Slide báo cáo giữa kỳ** — nguồn: `tools/build_slides_baocao.py`, 14 trang;
  kết quả: `docs/Slide_BaoCao_GiuaKy.pptx`. Khác hai bộ trên ở chỗ nó nhúng
  **nhiều ảnh** sơ đồ nên có `build()` riêng quản lý `ppt/media/`; thêm ảnh thì
  gọi hàm `img()`, nó tự đăng ký vào dict `MEDIA`. Đổi số slide thì phải sửa
  hằng `N_SLIDE` (có `assert` chặn quên).
  Kịch bản thuyết trình đi kèm: `docs/Kich_ban_Thuyet_Trinh.md` — sửa slide thì
  rà lại file này, mỗi slide một mục `## Slide N`. Bản `.docx` để đọc sinh bằng
  `python3 tools/build_docx.py docs/Kich_ban_Thuyet_Trinh.md docs/Kich_ban_Thuyet_Trinh.docx`.
  Bộ giữa kỳ giữ làm lưu trữ, không cập nhật nữa.
- **Slide bảo vệ cuối kỳ** — nguồn: `tools/build_slides_baove.py`, 18 trang (`N_SLIDE`); kết quả:
  `docs/Slide_BaoVe_CuoiKy.pptx`. Dùng lại hạ tầng của hai script trên; ảnh sơ đồ lấy ở `assets/exports/`, ảnh giao diện ở
  `frontend/e2e/ket_qua/` (chạy `frontend/e2e/chay.sh` trước nếu muốn ảnh mới). Số liệu trên slide (bảng, phép thử,
  migration, NDCG) phải khớp chương VI của cuốn đồ án. Kịch bản: `docs/Kich_ban_BaoVe.md` → `build_docx.py` ra `.docx`.
  **Sổ tay bảo vệ** (artifact https://claude.ai/artifact/R5DqAEjUnSwhvk6Q36Y7AM): `tools/build_so_tay.py` gom kịch bản,
  `Ra_soat_nghiep_vu.md`, `tong-quan-du-an.md`, `huong-dan-su-dung.md` thành `docs/So_tay_bao_ve.html` (sinh ra) — sửa các
  tệp `.md` đó thì dựng lại và đăng lại cùng artifact.
  **Tech stack** (artifact https://claude.ai/artifact/KzRSrqqHbP6w2be2jLCvQx): nguồn `docs/tech-stack.md` (## tầng, ### công
  nghệ, #### nhãn, cặp `**Hỏi:**` / `**Đáp:**`) → `.venv/bin/python tools/build_tech_stack.py` → `docs/Tech_stack.html`;
  bàn giao thành `0_TechStack.html`. Đổi thư viện / phiên bản / kiến trúc thì sửa cả tệp này.
  **Video demo gửi giảng viên**: `docs/Kich_ban_Demo_Video.md` (+ `.docx` bằng `build_docx.py`) là nguồn; trang có ảnh
  (artifact https://claude.ai/artifact/4xYqMsFWvfJtni7wrbtKVt) dựng bằng `.venv/bin/python tools/build_huong_dan_quay.py`
  (mẫu `tools/huong_dan_quay_mau.html`, ảnh lấy từ `frontend/e2e/ket_qua/`, đăng kèm `files` `anh/…`). Sửa kịch bản thì
  dựng lại cả `.docx` lẫn trang và đăng lại.

`build_docx.py` nhận tham số: không tham số thì sinh bản báo cáo như cũ, có tham số
thì `build_docx.py <nguon.md> [ketqua.docx]`. Nó hiểu blockquote `> ...` và vẽ thành
khối có vạch xanh bên trái — dùng cho lời thoại trong kịch bản.
- Cả bốn file `.pptx` đều là **file sinh ra, không sửa trực tiếp**.
- Sau khi sửa script: chạy đúng script tương ứng, ví dụ
  `python3 tools/build_slides_baocao.py`.
- Bản giao cho người dùng: chạy `tools/chep_ban_giao.sh` (đích `E:\Design-in4-sys\`). Thư mục `1_BaoCao` … `4_AnhGiaoDien`
  và `5_DuLieu/cv_trinh_dien` do script xoá sạch rồi chép lại — luôn chỉ có bản mới nhất, báo cáo mang ngày build trong
  tên; phần còn lại của `5_DuLieu` (CV thật, nhãn gán tay, gói Kaggle) và tệp người dùng tự thêm ở gốc thì không đụng.
  Mục lục `0_MucLuc.md` sinh từ `tools/ban_giao_muc_luc.md` — thêm ảnh / tệp bàn giao mới thì sửa cả hai.
