# Tech stack — Hệ thống sàng lọc CV (Đề tài 70)

Tài liệu này giải thích từng công nghệ mà hệ thống đang dùng: nó là gì, làm việc gì trong hệ thống, vì sao chọn nó, có
thể thay bằng gì, mạnh yếu ra sao, và cách trả lời khi người phỏng vấn kỹ thuật hỏi "nếu muốn thêm / đổi X thì sao".
Phiên bản ghi đúng bản đã chạy phép thử (tệp `requirements*.txt`, `package.json`, `compose.yaml`).

## Đọc nhanh

### Toàn cảnh trong một bảng

| Tầng | Công nghệ | Một câu |
|---|---|---|
| Giao diện | React 19, TypeScript 7, Vite 8, React Router 7, TanStack Query 5 | Trang web một trang (SPA), build thành tệp tĩnh |
| Cổng vào | Caddy 2.10 | HTTPS, phục vụ giao diện, chuyển `/api` sang backend |
| Backend | Python 3.14, FastAPI, Uvicorn, Pydantic 2, SQLAlchemy Core, psycopg 3, Alembic | API nghiệp vụ + worker AI + tiến trình gửi thư |
| Cơ sở dữ liệu | PostgreSQL 18, pgvector 0.8, RLS, `citext`, `unaccent` | Lưu dữ liệu, phân quyền, hàng đợi, vector |
| AI (chạy tại chỗ) | PDFium, Tesseract 5, multilingual-e5-base, LightGBM lambdarank, từ điển + regex | Đọc CV, hiểu nghĩa kỹ năng, chấm và xếp hạng |
| Triển khai | Docker Compose (7 dịch vụ), systemd, Tailscale Funnel, pg_dump + gpg | Một lệnh dựng cả hệ thống, tự lên khi bật máy |
| Kiểm thử | pytest, Vitest, Playwright, kịch bản SQL | Kiểm từ quyền database tới thao tác trên trình duyệt thật |

### Bốn nguyên tắc chi phối mọi lựa chọn

1. **Dữ liệu ứng viên không rời máy chủ.** Lúc vận hành không gọi API AI, OCR hay lịch nào bên ngoài. Đây là lý do
   chọn mô hình chạy tại chỗ thay vì ChatGPT / Google Vision.
2. **Ít thành phần phải vận hành.** PostgreSQL làm luôn hàng đợi việc, hàng đợi thư, kho vector và phân quyền, thay vì
   thêm Redis, RabbitMQ, Pinecone.
3. **Giải thích được từng điểm số.** Trích xuất bằng luật, chấm bằng LightGBM có phân rã đóng góp đặc trưng; không dùng
   mô hình hộp đen để quyết định.
4. **Ranh giới bảo mật đặt ở tầng thấp nhất.** Quyền kiểm ở database (role, GRANT, RLS), không chỉ ở code. Code quên một
   dòng `if` thì database vẫn chặn.

### Khung trả lời câu hỏi "nếu đổi / thêm X thì sao"

Gặp câu hỏi dạng "sao không dùng Y", "muốn thêm Z thì sao", trả lời theo bốn bước:

1. **Hiện tại X đang gánh việc gì**, và những gì đang dựa vào nó.
2. **Đổi sang Y thì được gì, mất gì.** Nói cả cái mất; người hỏi muốn thấy bạn biết đánh đổi.
3. **Khi nào đáng đổi**: một ngưỡng cụ thể (số người dùng, số CV, số nhóm phát triển, yêu cầu pháp lý).
4. **Đổi thì đụng chỗ nào trong mã.** Nếu kiến trúc đã chừa chỗ (ví dụ lớp lưu tệp, bảng phiên bản mô hình) thì nói ra.

Đừng chê công nghệ khác. Câu tốt nhất thường là "ở quy mô này X đủ và rẻ hơn; tới ngưỡng N thì chuyển sang Y, và mã đã
tách chỗ để chuyển".

## Giao diện

### React 19

#### Là gì
Thư viện JavaScript dựng giao diện từ các component. Mỗi component là một hàm nhận dữ liệu (props, state) và trả về giao
diện; dữ liệu đổi thì React tự cập nhật đúng phần trang bị ảnh hưởng.

#### Làm gì trong hệ thống
Toàn bộ giao diện là một SPA (single-page application) cho bốn vai trò: ứng viên (trang việc làm, nộp CV, hồ sơ của tôi),
chuyên viên (tin, tiêu chí, bảng xếp hạng, chi tiết hồ sơ, nhập CV, lịch phỏng vấn), trưởng bộ phận, quản trị viên.
Build thành tệp tĩnh `dist/`, Caddy phục vụ. Mã: `frontend/src/trang/`, `frontend/src/components/`.

#### Vì sao chọn
Phổ biến nhất nên tài liệu, thư viện và người biết đều nhiều. Hầu hết màn hình nằm sau đăng nhập, nhiều tương tác (bảng
xếp hạng, đặt lịch, nhập CV hàng loạt), không cần SEO, nên SPA hợp hơn trang render ở máy chủ.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Vue 3 | Dễ học, template gần HTML | Đã quen React hơn; hệ sinh thái nhỏ hơn |
| Angular | Khung đầy đủ (router, form, DI) sẵn, hợp dự án doanh nghiệp lớn | Nặng, nhiều khái niệm so với cỡ dự án |
| Svelte | Biên dịch ra JS nhỏ, nhanh | Ít thư viện, ít người biết |
| Next.js | Render ở máy chủ, SEO tốt | Cần thêm máy chủ Node; trang cần SEO chỉ có `/viec-lam` |
| Render ở máy chủ (Jinja, HTMX) | Ít JavaScript, một ngôn ngữ | Màn hình xếp hạng, lịch, nhập CV quá nhiều tương tác |

#### Điểm mạnh
- Component tái sử dụng (khung trang, bảng, hộp thoại).
- Giao diện tách hẳn khỏi API, nên API dùng lại được cho app di động.
- Hệ sinh thái lớn nhất trong các thư viện giao diện.

#### Điểm yếu
- SPA phải tải JavaScript trước khi hiện nội dung, lần mở đầu chậm hơn trang render sẵn.
- SEO kém nếu không render trước.
- React chỉ lo phần hiển thị; router, lấy dữ liệu, form phải tự chọn thư viện ghép vào.

#### Nếu bị hỏi
**Hỏi:** Trang việc làm công khai cần lên Google, SPA có kém SEO không?

**Đáp:** Đúng là điểm yếu. Cách sửa không phải đổi cả giao diện: render trước riêng trang `/viec-lam` (sinh HTML tĩnh
cho từng tin) và thêm dữ liệu có cấu trúc JobPosting để tin hiện trên Google for Jobs. Phần nội bộ sau đăng nhập không
cần SEO.

**Hỏi:** Muốn làm app di động thì sao?

**Đáp:** API là REST / JSON tách khỏi giao diện nên dùng lại nguyên. React Native dùng lại được cách viết component và
TanStack Query. Chỗ phải đổi là nơi giữ refresh token: web dùng cookie `httpOnly`, app dùng kho bảo mật của máy
(Keychain / Keystore).

**Hỏi:** Sao không dùng thư viện giao diện như MUI, Ant Design?

**Đáp:** CSS tự viết thì nhẹ, không phụ thuộc, đủ cho số màn hình hiện có. Đổi lại tốn công làm bảng, hộp thoại. Nhiều
người cùng làm giao diện hoặc thêm nhiều màn hình thì nên dùng thư viện component để giao diện đồng nhất.

### TypeScript 7

#### Là gì
JavaScript có thêm kiểu tĩnh. Trình biên dịch kiểm lỗi kiểu trước khi chạy rồi bỏ kiểu đi thành JavaScript thường. Bản 7
là trình biên dịch viết lại bằng Go, kiểm kiểu nhanh hơn nhiều so với bản cũ.

#### Làm gì trong hệ thống
Toàn bộ `frontend/src` viết bằng TypeScript. Kiểu dữ liệu API trả về khai ở `frontend/src/api/kieu.ts`. Lệnh
`npm run kiem-kieu` (`tsc --noEmit`) chạy trước mỗi lần build.

#### Vì sao chọn
Dữ liệu API nhiều trường (đơn, điểm, lịch, quyết định). Đổi tên một trường ở backend thì TypeScript chỉ ra mọi chỗ dùng
sai, trước khi người dùng gặp lỗi. Editor gợi ý trường đúng khi gõ.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| JavaScript thuần | Không cần bước biên dịch | Lỗi kiểu chỉ lộ lúc chạy |
| JSDoc + `checkJs` | Kiểu nằm trong comment, không đổi đuôi tệp | Dài dòng, kém hơn với kiểu phức tạp |
| Sinh kiểu từ OpenAPI (openapi-typescript) | Một nguồn kiểu cho cả backend và frontend | Đây là hướng nâng cấp, chưa làm |

#### Điểm mạnh
- Bắt lỗi sớm, sửa tên / cấu trúc an toàn.
- Kiểu là tài liệu sống của dữ liệu.

#### Điểm yếu
- Kiểu chỉ có lúc biên dịch: dữ liệu thật từ API khác kiểu khai thì không ai kiểm lúc chạy.
- `kieu.ts` khai tay, có thể lệch với model Pydantic ở backend.

#### Nếu bị hỏi
**Hỏi:** Kiểu khai hai lần ở backend và frontend, lệch thì sao?

**Đáp:** Đó là rủi ro hiện tại. FastAPI đã tự sinh đặc tả OpenAPI từ Pydantic; thêm bước sinh kiểu TypeScript từ đặc tả
đó lúc build là có một nguồn duy nhất. Hiện chưa làm; phép thử đầu-cuối trên trình duyệt thật bắt phần lớn chỗ lệch.

**Hỏi:** Muốn kiểm dữ liệu cả lúc chạy?

**Đáp:** Thêm Zod (hoặc Valibot) cho các chỗ quan trọng: khai lược đồ một lần, vừa kiểm lúc chạy vừa suy ra kiểu.

### Vite 8

#### Là gì
Công cụ build và máy chủ phát triển cho frontend. Lúc phát triển, Vite đưa mã nguồn cho trình duyệt dạng ES module, sửa
tệp là trang cập nhật ngay (hot module replacement). Lúc build, Vite gom và rút gọn mã thành vài tệp tĩnh.

#### Làm gì trong hệ thống
`npm run dev` chạy giao diện ở cổng 5173 và chuyển `/api` sang backend (`frontend/vite.config.ts`). `npm run build` ra
`dist/`, image `web` chép `dist/` vào Caddy. Vitest dùng chung cấu hình của Vite.

#### Vì sao chọn
Nhanh, cấu hình ít, là cách dựng dự án React chuẩn hiện nay (Create React App đã bị ngừng năm 2025).

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| webpack | Linh hoạt nhất, plugin nhiều nhất | Cấu hình dài, chậm hơn |
| Create React App | Từng là mặc định | Đã ngừng phát triển |
| Parcel | Không cần cấu hình | Cộng đồng nhỏ hơn |
| Next.js / React Router framework mode | Có render ở máy chủ | Cần máy chủ Node chạy thường trực |

#### Điểm mạnh
- Khởi động và cập nhật gần như tức thì khi phát triển.
- Một tệp cấu hình ngắn cho cả dev, build, test.

#### Điểm yếu
- Lúc dev không gom mã, lúc build có gom: hiếm khi có lỗi chỉ lộ ở bản build.

#### Nếu bị hỏi
**Hỏi:** Có lỗi nào chỉ thấy trên bản build không, kiểm thế nào?

**Đáp:** Có thể có, nên phép thử đầu-cuối (Playwright) chạy trên stack Docker dùng đúng bản build, không chạy trên máy chủ
dev.

### React Router 7

#### Là gì
Thư viện định tuyến phía trình duyệt: đổi URL thì hiện component tương ứng mà không tải lại trang.

#### Làm gì trong hệ thống
Các đường như `/viec-lam`, `/dang-nhap`, trang tin, hồ sơ của tôi; chặn trang theo vai trò; hàm `trangSauDangNhap(tu, …)`
đưa người dùng về đúng chỗ sau đăng nhập mà không mất `?nguon=` (kênh ứng tuyển). Caddy trả `index.html` cho mọi đường
không phải `/api` để tải lại trang ở đường nào cũng được.

#### Vì sao chọn
Thư viện định tuyến phổ biến nhất cho React, ổn định.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| TanStack Router | Kiểm kiểu chặt cho tham số URL | Mới hơn, ít người dùng hơn |
| Định tuyến theo tệp của Next.js | Không phải khai đường | Phải dùng cả Next.js |

#### Điểm mạnh
- Quen thuộc, tài liệu nhiều.

#### Điểm yếu
- Bản 6 → 7 đổi nhiều API; nâng phiên bản lớn tốn công.

#### Nếu bị hỏi
**Hỏi:** Chặn trang theo vai trò ở frontend có đủ an toàn không?

**Đáp:** Không, và hệ thống không dựa vào nó. Frontend chỉ ẩn trang cho dễ dùng. Quyền thật kiểm ở API (mỗi endpoint
khai role) và ở database (GRANT + RLS). Ai sửa JavaScript để mở trang cũng chỉ nhận lỗi 403 hoặc dữ liệu rỗng.

### TanStack Query 5

#### Là gì
Thư viện quản lý dữ liệu lấy từ máy chủ: gọi API, giữ cache, tự làm mới, báo trạng thái đang tải / lỗi, tự thử lại.

#### Làm gì trong hệ thống
Mọi màn hình đọc API qua `useQuery`. Sau khi chuyển trạng thái đơn thì đánh dấu cache cũ để bảng tự tải lại. Chuông thông
báo hỏi lại mỗi 60 giây; "Hồ sơ của tôi" hỏi 5 giây một lần khi CV đang được chấm, chấm xong thì dừng. Mã:
`frontend/src/api/truy_van.ts`.

#### Vì sao chọn
Phần lớn trạng thái của ứng dụng này là dữ liệu của máy chủ, không phải trạng thái riêng của giao diện, nên không cần
Redux.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Redux Toolkit + RTK Query | Mạnh khi có nhiều trạng thái phía trình duyệt phức tạp | Nhiều code khuôn mẫu |
| SWR | Nhẹ hơn | Ít tính năng cho thao tác ghi |
| Tự viết `fetch` + `useEffect` | Không thêm thư viện | Dễ lỗi: tải trùng, dữ liệu cũ, không thử lại |

#### Điểm mạnh
- Ít code cho tải, cache, làm mới.
- Hỏi lại định kỳ có điều kiện (chỉ khi CV đang chấm).

#### Điểm yếu
- Hỏi định kỳ (polling) tốn request hơn máy chủ chủ động đẩy.
- Đặt sai khoá cache thì màn hình hiện dữ liệu cũ.

#### Nếu bị hỏi
**Hỏi:** Muốn thông báo hiện tức thì thay vì chờ 60 giây?

**Đáp:** Thêm kênh đẩy: Server-Sent Events (một chiều, đủ cho thông báo) hoặc WebSocket. Phía database dùng
`LISTEN / NOTIFY` của PostgreSQL để API biết có thông báo mới. Phải tính thêm kết nối mở lâu qua Caddy và khi có nhiều bản
sao API. Với tuyển dụng, chậm 60 giây chấp nhận được nên chưa làm.

### Thư viện phụ của giao diện

#### Là gì
| Thư viện | Việc |
|---|---|
| fflate | Giải nén ZIP ngay trên trình duyệt khi nhập CV hàng loạt, lọc định dạng / dung lượng, rồi tải từng tệp một request (≤ 5 MB) cho vừa giới hạn 6 MB của Caddy |
| qrcode | Sinh mã QR cho link đăng tin riêng từng kênh (`?nguon=`) |
| CSS tự viết | Không dùng Tailwind hay thư viện component; một bảng màu, vài lớp dùng chung |

## Cổng vào

### Caddy 2.10

#### Là gì
Máy chủ web và reverse proxy viết bằng Go. Điểm đặc biệt: tự xin và gia hạn chứng chỉ HTTPS (Let's Encrypt) khi có tên
miền, không cần cấu hình thêm.

#### Làm gì trong hệ thống
Container `web`: phục vụ `dist/` của React; chuyển `/api/*` sang container `api` (cùng nguồn gốc nên không cần CORS);
thêm header bảo mật; giới hạn thân request 6 MB (CV tối đa 5 MB); chỉ tin header `X-Forwarded-For` từ dải mạng Docker để
giới hạn tần suất theo đúng IP người dùng. Mã: `deploy/Caddyfile`.

#### Vì sao chọn
HTTPS tự động, cấu hình ngắn trong một tệp, image nhỏ.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Nginx | Phổ biến nhất, hiệu năng cao, ví dụ nhiều | HTTPS phải thêm certbot; cấu hình dài hơn |
| Traefik | Tự nhận container qua nhãn Docker, hợp Kubernetes | Nhiều khái niệm hơn cho một máy chủ |
| Apache httpd | Lâu đời, module nhiều | Nặng hơn, cấu hình cũ |

#### Điểm mạnh
- HTTPS là mặc định, không quên được.
- Cấu hình đọc được ngay.

#### Điểm yếu
- Ít người dùng hơn Nginx nên ít ví dụ cho cấu hình lạ.
- Thêm module bên thứ ba phải build lại tệp chạy.

#### Nếu bị hỏi
**Hỏi:** Sao không để FastAPI phục vụ luôn tệp giao diện?

**Đáp:** Tách việc: Caddy phục vụ tệp tĩnh nhanh, nén, lo HTTPS, chặn request quá lớn trước khi tới Python. API chỉ lo
nghiệp vụ.

**Hỏi:** Muốn chạy ba bản API thì sao?

**Đáp:** `reverse_proxy` của Caddy nhận nhiều đích và tự cân bằng tải. API không giữ dữ liệu trong bộ nhớ, trừ bộ đếm
giới hạn tần suất (xem câu hỏi về Redis ở cuối tài liệu).

## Backend

### Python 3.14

#### Là gì
Ngôn ngữ lập trình thông dịch, có hệ sinh thái mạnh nhất cho AI và xử lý dữ liệu.

#### Làm gì trong hệ thống
Viết API, worker AI, tiến trình gửi thư, script huấn luyện mô hình, và cả các công cụ dựng báo cáo / sơ đồ / slide trong
`tools/`. Một ngôn ngữ cho mọi phần phía máy chủ.

#### Vì sao chọn
Thư viện AI (torch, sentence-transformers, LightGBM) mạnh nhất ở Python. Quan trọng hơn: worker phải tính đặc trưng
giống hệt lúc huấn luyện. `backend/sang_loc/ai/` là bản chép của `tools/du_lieu_local/`, có phép thử
`test_khop_huan_luyen.py` kiểm hai bên khớp. Khác ngôn ngữ thì không chép được, phải viết lại và dễ lệch.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Node.js / NestJS | Một ngôn ngữ với giao diện | AI vẫn phải chạy dịch vụ Python riêng |
| Java Spring Boot | Mạnh trong doanh nghiệp, kiểu chặt | Nặng; AI vẫn phải Python |
| Go | Nhanh, tệp chạy gọn | Thư viện AI yếu |
| C# .NET | Mạnh, công cụ tốt | Thư viện AI yếu hơn Python |

#### Điểm mạnh
- Một ngôn ngữ cho API, AI, huấn luyện, công cụ.
- Viết nhanh, đọc dễ.

#### Điểm yếu
- Chậm hơn Go / Java với tác vụ CPU thuần.
- GIL: một tiến trình chỉ chạy một luồng Python tại một lúc, nên tác vụ CPU nặng phải chạy nhiều tiến trình
  (`--scale worker=N`), không chạy nhiều luồng.
- Kiểu động; dựa vào Pydantic và phép thử để bắt lỗi.

#### Nếu bị hỏi
**Hỏi:** Python chậm, sao dùng làm backend?

**Đáp:** Phần nặng thật là mô hình, mà torch, LightGBM, PDFium đều viết bằng C / C++; Python chỉ điều phối. API phần lớn
thời gian là chờ database. Số đo: bảng xếp hạng 1.000 hồ sơ dưới 2 giây, chấm một hồ sơ dưới 5 ms.

### FastAPI và Uvicorn

#### Là gì
FastAPI là framework web Python dựa trên khai báo kiểu: khai tham số có kiểu thì FastAPI tự kiểm dữ liệu vào và tự sinh
tài liệu OpenAPI (trang `/docs`). Uvicorn là máy chủ ASGI chạy ứng dụng FastAPI; dùng uvloop và httptools để nhanh hơn.

#### Làm gì trong hệ thống
Một ứng dụng chia router theo nghiệp vụ: xác thực, tin, đơn, xếp hạng, trang công khai, nhập CV, phỏng vấn, thông báo,
báo cáo, quản trị, SSO (`backend/sang_loc/api/`). Dependency `Csdl(vai_tro)` mở giao dịch với đúng role database cho
từng endpoint, khai `scope="function"` để COMMIT xong mới trả response: commit hỏng thì người dùng không nhận 200.

#### Vì sao chọn
Kiểm dữ liệu và tài liệu API tự động. Dependency injection gọn cho mẫu "mỗi endpoint một role database". Nhẹ hơn Django,
cùng ngôn ngữ với phần AI.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Django + Django REST framework | ORM, trang admin, xác thực có sẵn | ORM và admin đi vòng qua phân quyền database (GRANT theo cột, RLS, đổi role từng giao dịch) |
| Flask | Tối giản, quen thuộc | Tự ghép kiểm dữ liệu, tài liệu API |
| Litestar | Tương tự FastAPI | Cộng đồng nhỏ hơn |
| NestJS (Node) | Kiến trúc chặt kiểu Angular | Khác ngôn ngữ với AI |

#### Điểm mạnh
- Dữ liệu sai trả lỗi 422 rõ ràng, không cần tự viết.
- Đặc tả OpenAPI sinh tự động.

#### Điểm yếu
- Không có sẵn admin, ORM, migration; phải ghép SQLAlchemy, Alembic.
- Dễ viết sai async: gọi hàm chặn trong `async def` làm treo cả máy chủ.

#### Nếu bị hỏi
**Hỏi:** Sao endpoint viết `def` thường, không `async def`?

**Đáp:** Driver psycopg đang dùng ở chế độ đồng bộ. FastAPI tự chạy hàm `def` trong threadpool nên không chặn vòng lặp sự
kiện. Muốn async hoàn toàn thì đổi sang psycopg async hoặc asyncpg; chỉ có lợi khi có rất nhiều kết nối cùng chờ I/O.

**Hỏi:** Nhiều người dùng thì chạy Uvicorn thế nào?

**Đáp:** `--workers N` hoặc nhiều container sau Caddy. Mỗi tiến trình có pool kết nối riêng nên phải để ý tổng số kết nối
PostgreSQL; nhiều quá thì đặt PgBouncer ở chế độ transaction. Hệ thống tương thích sẵn, vì role và danh tính người dùng
đặt bằng `SET LOCAL` / `set_config(…, true)`, chỉ sống trong một giao dịch.

### Pydantic 2

#### Là gì
Thư viện kiểm và chuyển đổi dữ liệu theo khai báo kiểu; lõi viết bằng Rust nên nhanh.

#### Làm gì trong hệ thống
Mọi thân request (đặt lịch, phiếu đánh giá, quyết định tuyển dụng…) khai bằng `BaseModel` kèm ràng buộc: điểm 1 – 10,
giờ phỏng vấn phải có múi giờ, mỗi buổi tối đa một người chủ trì, phỏng vấn trực tiếp phải có địa điểm. `pydantic-settings`
đọc cấu hình từ biến môi trường (`backend/sang_loc/cau_hinh.py`); khoá bí mật bọc `SecretStr` để không lộ ra log.

#### Vì sao chọn
Đi kèm FastAPI, là chuẩn của hệ sinh thái.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| marshmallow | Lâu đời | Không gắn với FastAPI |
| msgspec | Nhanh hơn | Ít tính năng kiểm phức tạp |
| dataclasses + tự kiểm | Không thêm thư viện | Tự viết mọi luật kiểm |

#### Điểm mạnh
- Khai một lần: vừa kiểm, vừa chuyển kiểu, vừa sinh tài liệu.

#### Điểm yếu
- Kiểm ở API không thay được ràng buộc database: đường khác (script, worker, người nối thẳng database) đi vòng qua API.

#### Nếu bị hỏi
**Hỏi:** Đã kiểm ở Pydantic sao còn CHECK và trigger ở database, có trùng không?

**Đáp:** Cố ý trùng. Pydantic cho thông báo lỗi dễ hiểu; database là hàng rào cuối cho mọi đường. Hai lớp phải khớp nên
có phép thử so bảng chuyển trạng thái của Python với trigger: 440 cặp trạng thái đơn, 126 cặp trạng thái lịch.

### SQLAlchemy Core và psycopg 3

#### Là gì
SQLAlchemy là bộ công cụ SQL của Python, gồm hai tầng: Core (viết câu SQL, quản lý kết nối và giao dịch) và ORM (ánh xạ
bảng thành lớp đối tượng). psycopg 3 là driver nói chuyện trực tiếp với PostgreSQL.

#### Làm gì trong hệ thống
Bảng, cột, ràng buộc khai trong `db/models/*.py`; đó là nguồn của lược đồ để Alembic so. Truy vấn trong API viết SQL tường
minh qua `sa.text(...)`. Mọi kết nối đi qua một cửa `sang_loc.csdl.giao_dich(role, …)`: mở giao dịch, `SET LOCAL ROLE`,
ghi danh tính người dùng bằng `set_config` để chính sách RLS đọc.

#### Vì sao chọn
Dùng Core, không dùng ORM, vì nhiều bảng chỉ cấp quyền theo cột. ORM khi `INSERT … RETURNING` đọc lại mọi cột nên vấp
quyền. SQL tường minh dễ đối chiếu với chính sách RLS và đọc kế hoạch truy vấn (`EXPLAIN`).

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| SQLAlchemy ORM | Viết nhanh phần thêm / sửa / xoá, tự nạp quan hệ | Khó thấy SQL sinh ra; vấp GRANT theo cột |
| SQLModel | ORM gộp với Pydantic, cùng tác giả FastAPI | Vẫn là ORM |
| psycopg thuần | Không thêm lớp | Không có pool, không có models để Alembic so |
| asyncpg | Async, rất nhanh | Không dùng chung được với SQLAlchemy đồng bộ |

#### Điểm mạnh
- Kiểm soát hoàn toàn câu SQL.
- Dùng được mọi tính năng riêng của PostgreSQL: RLS, `SKIP LOCKED`, `EXCLUDE`, CTE, hàm cửa sổ.

#### Điểm yếu
- Viết nhiều SQL tay hơn.
- Sai tên cột chỉ lộ lúc chạy; phép thử phải bắt.

#### Nếu bị hỏi
**Hỏi:** Viết SQL tay có bị SQL injection không?

**Đáp:** Không, vì giá trị luôn đi qua tham số bind (`:ten`); driver gửi giá trị tách khỏi câu lệnh. Chỗ có ghép chuỗi chỉ
ghép tên cột do chính code định nghĩa, không bao giờ ghép dữ liệu người dùng gửi lên.

**Hỏi:** Muốn đổi sang MySQL thì sửa bao nhiêu?

**Đáp:** Rất nhiều, vì hệ thống dựa vào tính năng riêng của PostgreSQL: RLS, role theo giao dịch, ràng buộc `EXCLUDE`
chống trùng lịch, `citext`, pgvector, trigger PL/pgSQL. Không đáng đổi.

### Alembic

#### Là gì
Công cụ migration cho SQLAlchemy. Mỗi thay đổi lược đồ là một revision có hàm nâng (`upgrade`) và hạ (`downgrade`), nối
tiếp nhau; database ghi lại mình đang ở revision nào.

#### Làm gì trong hệ thống
Database đã cài thì nâng bằng `alembic upgrade head`; container `trien_khai` tự chạy mỗi lần cập nhật. Hiện có 19
revision (0001 tới 0019). Cài mới thì dựng thẳng từ `db/sql/` (sinh từ models + `db/ddl/`). Autogenerate chỉ thấy bảng và
chỉ mục, nên hàm, trigger, RLS, GRANT phải viết tay vào revision và kiểm bằng `db/tests/so_dinh_nghia.sql`: nâng, hạ,
nâng lại trên bản sao database thật rồi so toàn bộ định nghĩa với bản dựng mới.

#### Vì sao chọn
Đi cùng SQLAlchemy, so được models với database để phát hiện lệch.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Flyway / Liquibase | Viết SQL thuần, không phụ thuộc ngôn ngữ | Không so được với models Python |
| sqitch | Quản lý phụ thuộc giữa thay đổi | Ít người dùng |
| Script SQL đánh số tay | Đơn giản | Không biết database đang ở bản nào |

#### Điểm mạnh
- Biết chính xác database đang ở bản nào; nâng / hạ có thứ tự.
- Revision sinh ra rỗng thì chắc chắn models khớp database.

#### Điểm yếu
- Không thấy hàm, trigger, RLS, GRANT; phải tự viết và tự kiểm.

#### Nếu bị hỏi
**Hỏi:** Migration hỏng giữa chừng trên database thật thì sao?

**Đáp:** PostgreSQL chạy lệnh đổi lược đồ trong giao dịch, hỏng thì quay lui cả revision (MySQL thì không: mỗi lệnh đổi
lược đồ tự commit). Quy trình vẫn sao lưu trước khi nâng database thật.

### Xác thực: JWT, refresh token, argon2id

#### Là gì
JWT (JSON Web Token) là chuỗi có chữ ký mang thông tin người dùng (ai, vai trò, hạn dùng); máy chủ kiểm chữ ký là tin,
không phải tra database. Refresh token là chuỗi ngẫu nhiên sống lâu, dùng để xin access token mới. argon2id là hàm băm
mật khẩu tốn nhiều bộ nhớ, làm việc dò mật khẩu bằng GPU rất đắt.

#### Làm gì trong hệ thống
Access token ký HS256, sống 15 phút, chỉ giữ trong bộ nhớ trình duyệt. Refresh token nằm trong cookie `httpOnly`,
`SameSite=Strict`, chỉ gửi tới `/api/xac-thuc`; database chỉ lưu bản băm nên thu hồi được (đăng xuất, khoá tài khoản).
Mật khẩu băm argon2id; tài khoản cũ băm bcrypt vẫn đăng nhập được, cột `thuat_toan_bam` để nâng dần. Mã:
`backend/sang_loc/bao_mat.py`, `api/xac_thuc.py`.

#### Vì sao chọn
Kết hợp hai cái lợi: access token không cần tra database ở mỗi request, nhưng vẫn thu hồi được vì access sống ngắn còn
refresh nằm trong database. argon2id là thuật toán OWASP khuyến nghị đầu tiên cho mật khẩu.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Session phía máy chủ (cookie mang mã phiên) | Thu hồi tức thì, đơn giản | Mỗi request tra kho phiên; JWT tiện hơn cho app di động sau này |
| Keycloak / Auth0 | Không tự viết đăng nhập | Thêm thành phần, hoặc dữ liệu người dùng ra ngoài |
| bcrypt / scrypt / PBKDF2 | bcrypt phổ biến | bcrypt không tốn bộ nhớ, chỉ đọc 72 byte đầu của mật khẩu |

#### Điểm mạnh
- Token ngắn hạn; cookie `httpOnly` nên JavaScript không đọc được refresh token.
- Nâng thuật toán băm dần, không bắt ai đổi mật khẩu.

#### Điểm yếu
- Access token đã phát còn dùng được tới khi hết 15 phút.
- HS256 dùng một khoá chung: ai kiểm được token thì cũng ký được token.

#### Nếu bị hỏi
**Hỏi:** Sao không lưu token trong localStorage cho tiện?

**Đáp:** Script nào chạy được trên trang (lỗi XSS) cũng đọc được localStorage. Cookie `httpOnly` thì JavaScript không đọc
được, còn `SameSite=Strict` chặn trang khác gửi kèm cookie (CSRF).

**Hỏi:** Sao HS256 mà không RS256?

**Đáp:** Chỉ một dịch vụ vừa ký vừa kiểm. RS256 (khoá riêng để ký, khoá công khai để kiểm) cần khi có dịch vụ khác phải
kiểm token mà không được phép ký, ví dụ khi tách microservice.

**Hỏi:** Lộ khoá JWT thì xử lý thế nào?

**Đáp:** Đổi khoá trong `.env` rồi khởi động lại API: mọi access token cũ hết hiệu lực ngay. Refresh token là chuỗi
ngẫu nhiên lưu băm trong database, không phụ thuộc khoá JWT, nên người dùng vẫn lấy được token mới. Vì vậy khoá phải dài,
ngẫu nhiên và chỉ nằm trên máy chủ.

### Đăng nhập một lần: OpenID Connect

#### Là gì
OpenID Connect (OIDC) là lớp danh tính xây trên OAuth 2.0. Người dùng đăng nhập ở Google hoặc Microsoft Entra, ứng dụng
nhận về ID token (một JWT do nhà cung cấp ký) cho biết email nào đã được xác minh.

#### Làm gì trong hệ thống
Chỉ dành cho nhân viên: khớp email đã xác minh với tài khoản nhân viên đang hoạt động; không tạo tài khoản mới, không mở
cho ứng viên. Luồng authorization code có PKCE, kiểm `state`, `nonce`, `iss`, `aud`, `exp`. Không cấu hình thì tắt. Mã:
`backend/sang_loc/api/sso.py`.

#### Vì sao chọn
Doanh nghiệp đã dùng Google Workspace hoặc Microsoft 365 thì nhân viên không cần thêm mật khẩu, và nghỉ việc thì khoá ở
một chỗ.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| SAML 2.0 | Chuẩn cũ của doanh nghiệp lớn | Dựa trên XML, phức tạp |
| Authlib | Không tự viết luồng OIDC | Thêm thư viện cho một luồng ngắn |
| Keycloak làm trung gian | Một chỗ nối mọi nhà cung cấp | Thêm một dịch vụ phải vận hành |

#### Điểm mạnh
- Không giữ mật khẩu nhân viên.
- Token nội bộ cấp sau SSO giống hệt đăng nhập thường, phần còn lại không phải biết.

#### Điểm yếu
- Tự viết luồng nên phải tự đúng từng chi tiết bảo mật.
- Redirect URI phải khai trùng từng ký tự ở nhà cung cấp.

#### Nếu bị hỏi
**Hỏi:** SSO gọi Google, có trái nguyên tắc không gọi ra ngoài không?

**Đáp:** Nguyên tắc là không gửi dữ liệu ứng viên ra ngoài. SSO chỉ trao đổi danh tính nhân viên với nhà cung cấp mà công
ty đã dùng, và là tuỳ chọn.

**Hỏi:** Sao không cho ứng viên đăng nhập bằng Google?

**Đáp:** Làm được về kỹ thuật. Chưa mở vì ứng viên đã có ứng tuyển nhanh không cần tài khoản; mở cho ứng viên thì phải
tạo tài khoản từ SSO và gộp với hồ sơ nhập hộ cùng email.

### Hàng đợi việc bằng bảng PostgreSQL

#### Là gì
Mẫu thiết kế "hàng đợi trong database": việc cần làm là một dòng trong bảng. Worker lấy việc bằng
`SELECT … FOR UPDATE SKIP LOCKED`: khoá dòng mình lấy và bỏ qua dòng worker khác đang giữ, nên nhiều worker chạy song song
không lấy trùng việc.

#### Làm gì trong hệ thống
Nộp CV chỉ ghi database rồi trả lời ngay "đã nhận hồ sơ". Worker nhận tệp, đọc chữ, trích xuất, chấm điểm. Mỗi vị trí chỉ
một worker chấm tại một lúc nhờ `pg_try_advisory_lock`. Lỗi thì thử lại tối đa 3 lần; worker chết giữa chừng thì tệp nằm ở
"đang xử lý" quá hạn sẽ được trả lại hàng đợi (`tra_lai_qua_han`). Mã: `backend/sang_loc/worker/`.

#### Vì sao chọn
Bớt một thành phần (Redis, RabbitMQ) phải vận hành, sao lưu, bảo mật. Việc được tạo trong cùng giao dịch với đơn, nên
không có đơn mà thiếu việc. Hàng đợi cũng chịu GRANT và RLS như mọi bảng khác.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Redis + Celery / RQ | Phổ biến, có sẵn lịch chạy, thử lại | Thêm thành phần; việc nằm ngoài giao dịch database |
| RabbitMQ | Định tuyến thông điệp phong phú | Vận hành phức tạp hơn |
| Kafka | Luồng sự kiện khối lượng rất lớn, phát lại được | Quá tầm |
| Procrastinate, pgmq | Cùng ý tưởng trên PostgreSQL, có sẵn thử lại | Thêm thư viện cho việc tự viết được vài chục dòng |

#### Điểm mạnh
- Nhất quán giao dịch; sao lưu cùng database.
- Tăng tải bằng `docker compose up --scale worker=N`.

#### Điểm yếu
- Worker phải hỏi định kỳ: có độ trễ nhỏ, tốn truy vấn khi rảnh.
- Thông lượng thấp hơn broker chuyên dụng; bảng cập nhật nhiều cần dọn (vacuum).

#### Nếu bị hỏi
**Hỏi:** Một ngày 10.000 CV thì hàng đợi có chịu nổi không?

**Đáp:** 10.000 CV một ngày là khoảng 7 CV mỗi phút, rất nhỏ với `SKIP LOCKED`. Nút cổ chai là đọc tệp, OCR và embedding
(tốn CPU), không phải hàng đợi; tăng số worker hoặc dùng máy có GPU.

**Hỏi:** Khi nào nên chuyển sang RabbitMQ hay Kafka?

**Đáp:** Khi nhiều hệ thống khác cần nghe sự kiện (ví dụ HRM nghe sự kiện trúng tuyển), khi khối lượng vượt sức database,
hoặc khi worker chạy ở hạ tầng khác không nối được database.

### Thư: hàng đợi trong database, SMTP và tệp .ics

#### Là gì
Mẫu "transactional outbox": thay vì gửi thư ngay, ghi thư vào bảng trong cùng giao dịch với sự kiện; một tiến trình riêng
đọc bảng và gửi qua SMTP. Tệp `.ics` (chuẩn iCalendar, RFC 5545) là lời mời lịch mà Outlook / Google Calendar đều đọc.

#### Làm gì trong hệ thống
`core.xep_thu` ghi thư vào `core.thu_cho_gui` cùng giao dịch với sự kiện (nộp đơn, mời phỏng vấn…). Tiến trình `gui_thu`
chạy bằng role `dis_gui_thu`, chỉ thấy hàng đợi thư; thử lại sau 1, 5, 15, 60 phút, tối đa 5 lần. Thư mời phỏng vấn kèm
`.ics`, đổi giờ thì tăng `SEQUENCE` để lịch của người nhận thay sự kiện cũ. Mã: `backend/sang_loc/gui_thu/`.

#### Vì sao chọn
Không mất thư khi máy chủ thư lỗi; không gửi thư cho thay đổi đã bị huỷ giao dịch. Role gửi thư tách khỏi role AI vì AI
không được biết ứng viên là ai. `.ics` thay cho API lịch nên không phải giữ khoá Google / Microsoft.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Gửi SMTP thẳng từ API | Đơn giản | Mất thư khi lỗi; có thể gửi cho thay đổi bị huỷ |
| SendGrid / Amazon SES (API) | Thống kê mở thư, tỷ lệ vào hộp thư cao | Gửi dữ liệu ứng viên cho bên thứ ba; dùng SMTP của chính khách hàng là đủ |
| API Google / Outlook Calendar | Tạo sự kiện thẳng vào lịch | Phải giữ khoá, phụ thuộc một nhà cung cấp |

#### Điểm mạnh
- Không mất thư, không gửi thư sai.
- Chạy với bất kỳ máy chủ SMTP nào.

#### Điểm yếu
- Thư đi chậm vài giây so với gửi thẳng.
- Không biết người nhận đã mở thư chưa.

#### Nếu bị hỏi
**Hỏi:** Muốn gửi thêm SMS / Zalo thì sao?

**Đáp:** Thêm một kênh vào cùng mẫu outbox: bảng hàng đợi có cột kênh, tiến trình gửi riêng cho kênh đó. Vẫn xếp hàng
trong cùng giao dịch với sự kiện.

### Nhận CV từ hộp thư: IMAP

#### Là gì
IMAP là giao thức đọc hộp thư trên máy chủ thư. Thư viện `imaplib` có sẵn trong Python.

#### Làm gì trong hệ thống
Worker đọc hộp thư tuyển dụng mỗi 2 phút (nếu đặt `SANG_LOC_IMAP_HOST`), lấy tệp CV đính kèm đưa vào lô nhập, chuyển thư
đã đọc sang thư mục khác. Không xoá thư, không trả lời, không ghi người gửi / tiêu đề vào lô hay nhật ký. Mã:
`backend/sang_loc/worker/doc_hop_thu.py`.

#### Vì sao chọn
Doanh nghiệp thật vẫn nhận nhiều CV qua email. IMAP chạy với mọi nhà cung cấp thư.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Gmail API / Microsoft Graph | Đẩy thông báo khi có thư, OAuth | Gắn với một nhà cung cấp |
| Chuyển tiếp thư tới webhook (Mailgun inbound) | Không phải hỏi định kỳ | Thư đi qua bên thứ ba |

#### Điểm mạnh
- Chuẩn chung, không phụ thuộc nhà cung cấp.

#### Điểm yếu
- Hỏi định kỳ, chậm tối đa 2 phút.
- Đăng nhập bằng tên + mật khẩu. Microsoft 365 đã tắt kiểu đăng nhập này cho IMAP; muốn dùng phải thêm OAuth.

#### Nếu bị hỏi
**Hỏi:** Thư rác có đính kèm thì sao?

**Đáp:** Tệp đi qua cùng cửa kiểm như CV tải lên (chữ ký tệp, dung lượng), rồi vào lô nhập chờ chuyên viên xác nhận; không
tự thành đơn ứng tuyển.

## Cơ sở dữ liệu

### PostgreSQL 18

#### Là gì
Hệ quản trị cơ sở dữ liệu quan hệ mã nguồn mở, mạnh về tính năng và chuẩn SQL; có phần mở rộng (extension) như pgvector.

#### Làm gì trong hệ thống
Giữ toàn bộ dữ liệu trong 5 schema (`core`, `danh_muc`, `ho_so`, `tuyen_dung`, `audit`). Ngoài lưu trữ còn gánh: phân
quyền (role, GRANT, RLS), luật nghiệp vụ (trigger chuyển trạng thái, ràng buộc `EXCLUDE` chống trùng lịch phỏng vấn), hàng
đợi việc và thư, vector ngữ nghĩa, nhật ký phân mảnh theo tháng. `citext` so email không phân biệt hoa thường; `unaccent`
tìm kiếm không dấu.

#### Vì sao chọn
Có RLS, `EXCLUDE`, `SKIP LOCKED`, JSONB, pgvector trong cùng một hệ thống. Chạy đổi lược đồ trong giao dịch. Miễn phí.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| MySQL / MariaDB | Phổ biến ở hosting giá rẻ | Không có RLS, không có ràng buộc `EXCLUDE`, đổi lược đồ không trong giao dịch |
| SQL Server | Có RLS, công cụ tốt | Bản quyền đắt; vector và hệ sinh thái mã nguồn mở yếu hơn |
| Oracle | Mạnh nhất cho doanh nghiệp rất lớn | Rất đắt |
| MongoDB | Lưu tài liệu linh hoạt | Dữ liệu tuyển dụng nhiều quan hệ, cần giao dịch và ràng buộc chặt |

#### Điểm mạnh
- Ràng buộc nghiệp vụ nằm ở database, mọi đường vào đều bị kiểm.
- Một hệ thống thay cho bốn (database, hàng đợi, kho vector, lớp phân quyền).

#### Điểm yếu
- Dồn nhiều việc vào database thì database thành điểm nghẽn và điểm hỏng duy nhất.
- Logic trong trigger / hàm khó gỡ lỗi hơn logic trong Python; người mới phải đọc cả SQL.

#### Nếu bị hỏi
**Hỏi:** CV là dữ liệu bán cấu trúc, sao không dùng MongoDB?

**Đáp:** Phần bán cấu trúc (thông tin trích xuất) đã có JSONB trong PostgreSQL. Phần còn lại (đơn, tin, lịch, quyết định,
quyền) quan hệ chặt, cần giao dịch và ràng buộc; đó là sở trường của database quan hệ.

**Hỏi:** Database chết thì sao?

**Đáp:** Hiện là một máy, có sao lưu mã hoá kéo ra ngoài và đã thử khôi phục thật. Lên mức cao hơn thì thêm bản sao
(streaming replication) để chuyển sang khi máy chính hỏng, hoặc dùng PostgreSQL có quản lý trên cloud.

### Role, GRANT theo cột và Row Level Security

#### Là gì
Role là tài khoản trong database. GRANT cấp quyền trên bảng, thậm chí trên từng cột. Row Level Security (RLS) là chính
sách lọc theo từng dòng: cùng một câu `SELECT`, mỗi người chỉ thấy những dòng chính sách cho phép.

#### Làm gì trong hệ thống
Mỗi giao dịch chạy bằng một role theo vai trò (`dis_ung_vien`, `dis_tuyen_dung`, `dis_truong_bo_phan`, `dis_quan_tri`,
`dis_dich_vu_ai`, `dis_gui_thu`…). RLS lọc theo người đang đăng nhập và phạm vi phòng ban. Role của dịch vụ AI không đọc
được cột họ tên, tuổi, giới tính; trích đặc trưng phải qua view khuyết danh `ho_so.v_ho_so_khuyet_danh`. Khách chưa đăng nhập không có
quyền trên bảng nào, chỉ đọc hai view công khai. Mã: `db/ddl/12_phan_quyen.sql`, `13_rls.sql`; 37 phép thử trong
`db/tests/kiem_thu_rls.sql`.

#### Vì sao chọn
Code có thể quên một dòng `if`; database thì không. Phép thử đã bắt được lỗi thật: khoá ngoại không chịu RLS (đoán mã CV
là nộp hộ được người khác), ứng viên có quyền sửa cột trạng thái để rút đơn thì về lý thuyết tự đặt được "trúng tuyển";
chỉ trigger theo role mới chặn được.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Kiểm quyền ở tầng ứng dụng (middleware, Casbin, OPA) | Dễ đọc, dễ gỡ lỗi | Đường nào đi vòng qua code là lọt |
| Mỗi vai trò một view | Đơn giản | Không lọc theo người đang đăng nhập |
| Mỗi khách hàng một database | Cách ly tuyệt đối | Chỉ hợp khi bán cho nhiều công ty |

#### Điểm mạnh
- Phân quyền đúng cho mọi đường vào: API, worker, script, người nối thẳng database.
- Tách người với máy: role của AI không đọc được cột danh tính, dù code AI có lỗi.

#### Điểm yếu
- Mỗi bảng mới phải nhớ thêm GRANT và chính sách RLS, nếu không không role nào đọc được.
- Chính sách RLS chạy trên mọi truy vấn, viết không khéo thì chậm.
- Khó gỡ lỗi: thiếu quyền thường hiện ra thành "không có dòng nào" thay vì báo lỗi.

#### Nếu bị hỏi
**Hỏi:** RLS có làm chậm không?

**Đáp:** Có tốn thêm, nên có phép thử hiệu năng: bảng xếp hạng 1.000 hồ sơ dưới RLS phải dưới 2 giây. Lần đầu đo mất 11
giây; phải sửa mới đạt.

**Hỏi:** Muốn nhiều công ty dùng chung một hệ thống (SaaS)?

**Đáp:** RLS chính là công cụ cho việc này: thêm cột công ty vào các bảng và điều kiện công ty vào chính sách. Hệ thống đã
có cơ chế giống vậy ở mức phòng ban (vai trò có phạm vi phòng ban).

### pgvector 0.8

#### Là gì
Phần mở rộng của PostgreSQL thêm kiểu dữ liệu vector và phép tìm "gần nhất" (cosine, khoảng cách Euclid). Chỉ mục HNSW giúp
tìm nhanh trong rất nhiều vector.

#### Làm gì trong hệ thống
Lưu vector 768 chiều của kỹ năng (`danh_muc.vector_ky_nang`) và của CV đã che danh tính (`ho_so.vector_ho_so`), có chỉ mục
HNSW theo cosine. Dùng để khớp kỹ năng theo nghĩa ("quản trị CSDL" gần "database administration"). Mã:
`db/ddl/15_pgvector_tuy_chon.sql`.

#### Vì sao chọn
Vector nằm cạnh dữ liệu: cùng giao dịch, cùng sao lưu, cùng phân quyền. Không gửi dữ liệu ứng viên cho dịch vụ vector
bên ngoài.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Qdrant / Milvus / Weaviate | Chuyên vector, nhanh hơn ở hàng chục triệu vector | Thêm dịch vụ; tách khỏi phân quyền database |
| Pinecone | Có quản lý, không phải vận hành | Dữ liệu ra ngoài |
| Elasticsearch / OpenSearch | Gộp tìm từ khoá và tìm vector | Nặng, thêm cụm máy |
| FAISS | Thư viện tìm vector rất nhanh trong bộ nhớ | Không bền vững, không phân quyền |

#### Điểm mạnh
- Không thêm thành phần; truy vấn vector kết hợp được với SQL thường.

#### Điểm yếu
- Ở quy mô hàng chục triệu vector, kém hệ thống chuyên dụng.
- Bảng vector do superuser tạo nên cần quyền và chính sách riêng.

#### Nếu bị hỏi
**Hỏi:** Có 1 triệu CV thì pgvector còn ổn không?

**Đáp:** 1 triệu vector 768 chiều là khoảng 3 GB dữ liệu (chưa kể chỉ mục), HNSW vẫn chạy tốt trên một máy. Tới hàng chục triệu, hoặc cần
tìm vector rất nhiều mỗi giây, mới cân nhắc Qdrant hay Milvus.

## AI (chạy tại chỗ)

### Đọc PDF bằng PDFium, DOCX bằng python-docx

#### Là gì
PDFium là thư viện đọc PDF của Google (dùng trong Chrome); `pypdfium2` là bản gọi từ Python. `python-docx` đọc tệp Word.

#### Làm gì trong hệ thống
Lấy lớp chữ của CV PDF và DOCX. PDF không có lớp chữ (bản scan) thì chuyển trang thành ảnh cho Tesseract. Mã:
`backend/sang_loc/ai/doc_van_ban.py`.

#### Vì sao chọn
Lý do thật, tìm ra khi chạy: pypdf chèn dấu cách quanh chữ có dấu với PDF xuất từ trình duyệt / Canva ("Kinh nghi ệ m"),
làm mọi CV PDF tiếng Việt bị chấm như CV trống. PDFium đọc đúng. Có phép thử giữ lỗi này không quay lại
(`tests/test_doc_van_ban.py`).

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| pypdf | Thuần Python, nhẹ | Lỗi dấu cách với chữ tiếng Việt có dấu |
| pdfplumber / pdfminer.six | Lấy được vị trí chữ, bảng | Chậm hơn |
| PyMuPDF | Nhanh, nhiều tính năng | Giấy phép AGPL, ràng buộc khi phát hành phần mềm đóng |

#### Điểm mạnh
- Đọc đúng tiếng Việt, nhanh, giấy phép thoáng.

#### Điểm yếu
- Chỉ lấy chữ theo thứ tự trong tệp; CV hai cột có thể trộn thứ tự dòng.

#### Nếu bị hỏi
**Hỏi:** CV hai cột bị trộn chữ thì sao?

**Đáp:** Bộ trích chia khối theo tiêu đề nên chịu được phần nào. Muốn tốt hơn thì dùng mô hình phân tích bố cục trang
(layout analysis) chạy tại chỗ trước khi trích; đó là một bước thêm vào trước, không phải đổi kiến trúc.

### OCR: Tesseract 5

#### Là gì
Phần mềm nhận dạng chữ trong ảnh (OCR) mã nguồn mở, có gói ngôn ngữ tiếng Việt.

#### Làm gì trong hệ thống
Đọc CV dạng ảnh hoặc bản scan, ngôn ngữ `vie+eng`. Gọi bằng tiến trình con, ảnh truyền qua stdin, có giới hạn thời gian.
Phiên bản OCR được ghi vào bảng phiên bản mô hình như mọi mô hình khác.

#### Vì sao chọn
Chạy trên CPU, ổn định, có tiếng Việt, cài bằng một gói hệ điều hành.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| VietOCR | Mô hình riêng cho tiếng Việt, chính xác hơn | Chỉ nhận dạng dòng, cần thêm bước tìm vùng chữ; nhanh khi có GPU |
| PaddleOCR / EasyOCR | Học sâu, tốt với ảnh chụp | Nặng hơn, nên có GPU |
| Google Vision / Azure OCR | Chính xác cao | Gửi CV ra ngoài, trái nguyên tắc dữ liệu |
| Mô hình thị giác ngôn ngữ (Qwen2.5-VL) | Hiểu cả bố cục | Cần GPU; dự án chỉ dùng ngoại tuyến để đọc CV thật lúc dựng dữ liệu |

#### Điểm mạnh
- Nhẹ, không cần GPU.

#### Điểm yếu
- Kém với ảnh chụp nghiêng, mờ, nền màu, bố cục phức tạp.

#### Nếu bị hỏi
**Hỏi:** Muốn OCR tốt hơn thì làm sao?

**Đáp:** Thay bằng VietOCR hoặc PaddleOCR trên máy có GPU. Kiến trúc đã chừa chỗ: OCR là một loại trong bảng phiên bản mô
hình, nên chạy song song bản mới, so kết quả rồi bật bằng một câu `UPDATE`.

### Embedding: multilingual-e5-base

#### Là gì
Mô hình biến một đoạn chữ thành vector 768 số sao cho các câu cùng nghĩa có vector gần nhau, kể cả khác ngôn ngữ. Chạy qua
thư viện `sentence-transformers` trên `torch` bản CPU.

#### Làm gì trong hệ thống
Sinh vector cho kỹ năng, CV đã che danh tính và mô tả công việc. Hai kỹ năng được coi là khớp theo nghĩa khi độ tương
đồng cosine từ 0,919 trở lên (ngưỡng chọn theo dữ liệu). Độ tương đồng CV với mô tả tin là một đặc trưng của mô hình xếp
hạng.

#### Vì sao chọn
Hiểu được cả tiếng Việt lẫn tiếng Anh (CV thật trộn hai thứ tiếng), cỡ vừa nên chạy được trên CPU, giấy phép thoáng.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| bge-m3 | Đa ngôn ngữ, đọc được văn bản dài hơn | Nặng hơn, vector 1024 chiều |
| PhoBERT | Mạnh cho tiếng Việt | Chỉ tiếng Việt, không phải mô hình embedding câu sẵn |
| OpenAI text-embedding-3 | Chất lượng cao | Gửi CV ra ngoài, tốn tiền theo lượt |
| TF-IDF / từ khoá | Rất nhanh | Không hiểu từ đồng nghĩa, không hiểu khác ngôn ngữ |

#### Điểm mạnh
- Đối sánh theo nghĩa và qua hai ngôn ngữ.

#### Điểm yếu
- Image worker nặng vì kèm torch (nên image `api` tách riêng, không có torch).
- Ngưỡng 0,919 gắn với đúng mô hình này; đổi mô hình là phải chọn lại ngưỡng.

#### Nếu bị hỏi
**Hỏi:** Muốn đổi sang bge-m3 thì phải làm gì?

**Đáp:** Ba việc: tính lại vector cho toàn bộ kỹ năng và CV; đổi cột `vector(768)` thành `vector(1024)` bằng một
migration; chọn lại ngưỡng khớp trên tập kiểm tra. Phiên bản embedding được ghi trong bảng phiên bản mô hình nên chạy thử
song song được trước khi bật.

### Xếp hạng: LightGBM lambdarank

#### Là gì
LightGBM là thư viện cây quyết định tăng cường (gradient boosting) của Microsoft. Chế độ `lambdarank` không học "điểm
tuyệt đối" mà học **thứ tự**: trong cùng một tin, hồ sơ phù hợp hơn phải đứng trên, tối ưu trực tiếp thước đo NDCG.

#### Làm gì trong hệ thống
Chấm cột "gợi ý của mô hình" bên cạnh cột công thức trọng số (cột chính). 21 đặc trưng: kỹ năng khớp / thiếu, khớp qua
đồng nghĩa và qua nghĩa, tỷ lệ số năm so với yêu cầu, bậc học, ngoại ngữ, điểm công thức, độ tương đồng CV với tin. Cố ý
bỏ số năm thô và số kỹ năng thô vì tương quan với tuổi và CV nhồi từ khoá. Giải thích điểm lấy từ
`predict(…, pred_contrib=True)`: đóng góp của từng đặc trưng vào điểm. Mô hình chỉ được bật làm cột chính khi qua cổng
thăng cấp (độ chính xác, thiên lệch, tốc độ).

#### Vì sao chọn
Học được từ vài trăm mẫu, chạy CPU dưới 5 ms một hồ sơ, và phân rã được điểm thành đóng góp từng đặc trưng; đó là điều
kiện để giải thích cho chuyên viên vì sao hồ sơ được điểm đó.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| XGBoost / CatBoost (chế độ xếp hạng) | Tương đương | Không hơn rõ ràng; LightGBM nhanh hơn khi huấn luyện |
| Hồi quy logistic | Đơn giản, dễ giải thích nhất | Không bắt được tương tác giữa đặc trưng |
| Cross-encoder / mạng nơ-ron xếp hạng | Đọc thẳng văn bản, có thể chính xác hơn | Cần nhiều dữ liệu và GPU, khó giải thích |
| Cho LLM chấm điểm | Hiểu ngữ cảnh tốt | Chậm, tốn, không ổn định giữa các lần, khó kiểm thiên lệch, dữ liệu phải ra ngoài hoặc cần GPU |

#### Điểm mạnh
- Nhanh, nhẹ, giải thích được từng điểm.
- Có cổng thăng cấp: mô hình kém công bằng hơn công thức thì không được bật.

#### Điểm yếu
- Chỉ tốt bằng đặc trưng; bộ trích đọc sai thì mô hình chấm sai.
- Nhãn huấn luyện do LLM gán trên dữ liệu tổng hợp; nhãn người mới có ít. Hiện mô hình mới qua 3/6 điều kiện nên chưa
  được bật làm cột chính.

#### Nếu bị hỏi
**Hỏi:** Mô hình chưa qua cổng thì làm ra để làm gì?

**Đáp:** Đó chính là thiết kế: hai cách chấm chạy song song, chỉ thăng cấp khi đạt cả độ chính xác lẫn công bằng. Mô hình
đã hơn công thức (+0,117 NDCG@20) nhưng trượt điều kiện thiên lệch nhóm tuổi và CV tiếng Anh, nên hệ thống giữ công thức.

**Hỏi:** Muốn mô hình tự học từ quyết định của chuyên viên?

**Đáp:** Dữ liệu đã được ghi: báo sai kết quả, bản sửa thông tin, quyết định tuyển dụng. Học từ đó được, nhưng có rủi ro
học luôn thiên kiến của người, nên mọi bản huấn luyện lại vẫn phải qua cùng cổng đo thiên lệch trước khi bật.

### Trích xuất: từ điển và biểu thức chính quy

#### Là gì
Trích thông tin bằng luật: so văn bản với danh mục kỹ năng và từ đồng nghĩa; dùng biểu thức chính quy (regex) bắt mốc thời
gian, bậc học, chứng chỉ, email, số điện thoại.

#### Làm gì trong hệ thống
Chia CV thành khối theo tiêu đề (kinh nghiệm, học vấn…), khớp 564 kỹ năng / 782 từ đồng nghĩa, bắt mốc như `Jan 2020`,
`06/2021`, `T6.2021`, `Hiện tại`. Mỗi trường có độ tin cậy; dưới 0,75 thì gắn cờ "cần kiểm tra tay", không loại. Kỹ năng lạ
ghi lại để quản trị duyệt vào danh mục. Ứng viên xem và sửa được thông tin đọc ra trước khi nộp.

#### Vì sao chọn
Giải thích được từng kết quả ("thấy chữ Docker ở dòng này"), biết chỗ nào không chắc, nhanh, không gọi ra ngoài. Đo trên
văn bản tổng hợp: số năm đúng 89,8%, bậc học 89,6%; trên CV tiếng Anh thật trích được số năm 93,3%.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Mô hình nhận dạng thực thể (NER: PhoBERT, underthesea) | Tổng quát hơn, nhận được chức danh, tên công ty | Cần dữ liệu gán nhãn tiếng Việt cho CV, chưa có |
| LLM trích xuất (chạy tại chỗ) | Hiểu CV trình bày lạ | Cần GPU, chậm, đôi khi bịa thông tin |
| Dịch vụ đọc CV thương mại (Affinda, Textkernel) | Chính xác, nhiều ngôn ngữ | Gửi CV ra ngoài, tốn tiền |

#### Điểm mạnh
- Minh bạch, nhanh, sửa được bằng cách thêm luật hoặc thêm từ vào danh mục.

#### Điểm yếu
- Đọc sai với CV trình bày lạ; chưa nhận dạng chức danh, tên công ty.
- Độ đo kỹ năng 98,3% là lạc quan vì chấm bằng cùng danh mục.

#### Nếu bị hỏi
**Hỏi:** Sao không dùng LLM để trích xuất cho chính xác?

**Đáp:** Có thể thêm như một bước phụ: chỉ chạy LLM tại chỗ (Ollama + Qwen) cho hồ sơ bị cờ "cần kiểm tra tay", kết quả
vẫn để người xác nhận. Không đưa vào luồng chính vì cần GPU, chậm và có thể bịa; dữ liệu cũng không được gửi ra ngoài.

### LLM ngoại tuyến: Ollama và Qwen (chỉ để dựng dữ liệu)

#### Là gì
Ollama là công cụ chạy mô hình ngôn ngữ lớn trên máy của mình. Qwen là họ mô hình mở của Alibaba.

#### Làm gì trong hệ thống
**Không chạy lúc vận hành.** Chỉ dùng khi dựng dữ liệu huấn luyện: `qwen3:8b` trên laptop RTX 4060 đề xuất kỹ năng cho
danh mục (code lọc chống bịa: kỹ năng phải có nguyên văn trong tin) và viết văn cho CV tổng hợp; `qwen3:14b` trên Kaggle
(2 × T4) gán nhãn 0 – 4 cho cặp CV – tin; `qwen2.5vl:7b` đọc ảnh CV thật, che danh tính trong bộ nhớ trước khi ghi đĩa.

#### Vì sao chọn
Không có tập dữ liệu CV tiếng Việt có nhãn. Chạy tại chỗ nên CV thật không rời máy; miễn phí; tái lập được
(`temperature 0`).

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| API Claude / GPT | Chất lượng cao hơn | Không gửi CV thật ra ngoài; tốn tiền với hàng nghìn cặp |
| Thuê người gán nhãn | Nhãn thật của người | Không có kinh phí, không có chuyên gia tuyển dụng |
| vLLM | Thông lượng cao hơn Ollama | Cài đặt phức tạp hơn cho một laptop |

#### Điểm mạnh
- Có dữ liệu huấn luyện khi không có dữ liệu thật.

#### Điểm yếu
- Mô hình học theo nhãn của LLM, không phải của người tuyển dụng; đồng thuận đo được (kappa 0,842) là giữa hai mô hình.

#### Nếu bị hỏi
**Hỏi:** Đã có LLM sao không dùng luôn lúc vận hành?

**Đáp:** Bốn lý do: dữ liệu cá nhân phải ở lại máy chủ, chi phí GPU, kết quả không ổn định giữa các lần, và khó giải thích
từng điểm. LLM hợp với việc ngoại tuyến có người kiểm lại.

## Triển khai và vận hành

### Docker và Docker Compose

#### Là gì
Docker đóng gói ứng dụng cùng mọi thứ nó cần thành image, chạy thành container cách ly. Compose khai nhiều container và
quan hệ giữa chúng trong một tệp, dựng cả hệ thống bằng một lệnh.

#### Làm gì trong hệ thống
7 dịch vụ trong `compose.yaml`: `db` (PostgreSQL + pgvector, không mở cổng ra ngoài), `trien_khai` (chạy một lần: cài
mới hoặc nâng database, nạp danh mục kỹ năng, đăng ký mô hình), `api`, `worker`, `gui_thu`, `web` (Caddy), `mailpit` (hộp
thư giả). `deploy/Dockerfile` nhiều target: image `api` không có torch nên nhẹ, image `worker` có Tesseract và mô hình.
`api`, `worker`, `gui_thu`, `web` chạy với hệ thống tệp chỉ đọc.

#### Vì sao chọn
Một lệnh `docker compose up -d --build` là có cả hệ thống, giống nhau trên máy dev và máy chủ. Cập nhật chỉ cần chép code
mới và chạy lại lệnh đó.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Kubernetes | Nhiều máy, tự co giãn, tự hồi phục | Quá phức tạp cho một máy chủ |
| Docker Swarm | Nhiều máy, cú pháp gần Compose | Ít được phát triển tiếp |
| Cài thẳng lên máy (venv + systemd) | Không cần Docker | Khó tái lập, dễ lệch phiên bản |
| PaaS (Render, Railway…) | Không quản lý máy chủ | Dữ liệu ở nước ngoài, khó với pgvector + RLS + worker nặng |

#### Điểm mạnh
- Tái lập được; thêm worker bằng `--scale worker=N`.
- Mỗi dịch vụ một image tối thiểu cho việc của nó.

#### Điểm yếu
- Chỉ trên một máy: máy hỏng là dừng.
- Image worker lớn vì torch.

#### Nếu bị hỏi
**Hỏi:** Muốn lên Kubernetes thì đổi những gì?

**Đáp:** `api`, `worker`, `gui_thu`, `web` không giữ trạng thái nên chuyển thẳng thành Deployment. Phải đổi hai thứ: tệp
CV đang trên volume chung, chuyển sang kho đối tượng (S3 / MinIO), vì `luu_tru.py` đã tách lớp lưu tệp với ba hàm
`luu` / `doc` / `xoa`; và database nên dùng PostgreSQL có quản lý hoặc operator, kiểm hỗ trợ pgvector và quyền tạo role.

### systemd và Tailscale Funnel

#### Là gì
systemd là trình quản lý dịch vụ của Linux: tự chạy dịch vụ khi bật máy, đúng thứ tự. Tailscale là mạng riêng ảo dựa trên
WireGuard; Funnel mở một dịch vụ trong mạng đó ra internet qua địa chỉ HTTPS của Tailscale.

#### Làm gì trong hệ thống
Unit `sang-loc-cv` trên máy chủ Ubuntu (devbox) tự dựng stack khi bật máy. Funnel công khai bản trình diễn mà không cần IP
tĩnh, không mở cổng router; Mailpit chỉ xem được trong mạng Tailscale.

#### Vì sao chọn
Máy chủ đặt ở nhà, sau router, không có IP tĩnh hay tên miền. Funnel giải quyết mà không phải cấu hình mạng.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Cloudflare Tunnel | Tương tự, kèm chống DDoS, dùng tên miền riêng | Cần tên miền |
| ngrok | Dựng nhanh | Bản miễn phí đổi địa chỉ, giới hạn |
| VPS có IP công khai + tên miền | Cách triển khai thật | Tốn tiền; dữ liệu trình diễn không cần |

#### Điểm mạnh
- Không mở cổng nào trên router; HTTPS sẵn.

#### Điểm yếu
- Phụ thuộc dịch vụ Tailscale; tên miền là của Tailscale.
- Máy chủ một ổ đĩa, không UPS.

#### Nếu bị hỏi
**Hỏi:** Triển khai thật cho doanh nghiệp thì sao?

**Đáp:** Máy chủ của doanh nghiệp (hoặc VPS đặt tại Việt Nam) có tên miền; Caddy tự xin chứng chỉ HTTPS; bỏ Funnel. Chuyển
dữ liệu cá nhân ra nước ngoài có thủ tục riêng theo luật dữ liệu cá nhân, nên ưu tiên máy chủ trong nước.

### Sao lưu: pg_dump và gpg

#### Là gì
`pg_dump` xuất database thành một tệp (sao lưu logic); `pg_restore` dựng lại. gpg mã hoá tệp bằng AES256.

#### Làm gì trong hệ thống
`deploy/sao_luu.sh` chạy `pg_dump` bằng role `dis_sao_luu` (có `BYPASSRLS`, vì role đọc mọi dữ liệu vẫn bị RLS lọc), gói
cả volume tệp CV và số đếm từng bảng, mã hoá gpg. Task Scheduler trên Windows kéo về ổ E, giữ 30 bản. `khoi_phuc.sh
--kiem` dựng bản sao lưu vào PostgreSQL tạm rồi so số đếm; đã khôi phục thật trên một stack thử.

#### Vì sao chọn
Đơn giản, đủ cho dữ liệu cỡ này, sao lưu nằm ngoài máy chủ và đã mã hoá.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| pgBackRest / Barman + lưu WAL | Khôi phục tới từng thời điểm, sao lưu tăng dần | Cấu hình phức tạp hơn |
| Snapshot ổ đĩa / volume | Nhanh | Có thể chụp lúc database đang ghi dở |
| Sao lưu có quản lý của cloud | Không phải tự lo | Chưa dùng cloud |

#### Điểm mạnh
- Bản sao lưu đã được thử khôi phục, không chỉ "có tệp".

#### Điểm yếu
- Mất dữ liệu từ lần sao lưu gần nhất tới lúc hỏng; chưa khôi phục được tới từng thời điểm.

#### Nếu bị hỏi
**Hỏi:** Cần không mất dữ liệu quá 5 phút thì làm sao?

**Đáp:** Bật lưu WAL liên tục (pgBackRest hoặc Barman) để khôi phục tới từng thời điểm, cộng một bản sao streaming
replication để chuyển sang khi máy chính hỏng.

## Kiểm thử

### pytest, Vitest, Playwright và kịch bản SQL

#### Là gì
pytest là khung kiểm thử của Python. Vitest là khung kiểm thử cho mã Vite / TypeScript. Playwright điều khiển trình duyệt
thật để chạy kịch bản như người dùng. Kịch bản SQL kiểm thẳng phân quyền trong database.

#### Làm gì trong hệ thống
| Lớp | Công cụ | Kiểm gì |
|---|---|---|
| Phân quyền database | `db/tests/kiem_thu_rls.sql` (37 phép thử) | Mọi ranh giới RLS / GRANT / trigger, đóng vai từng role |
| Backend | pytest + httpx trên database thử `sang_loc_cv_thu` | Luồng nghiệp vụ, worker, máy trạng thái khớp trigger, thư, phỏng vấn |
| Giao diện | Vitest | Chia trọng số, nhãn trạng thái, làm mới phiên, giờ phỏng vấn |
| Đầu-cuối | Playwright trên stack Docker | Tạo tin tới báo cáo, trên trình duyệt thật, kèm ảnh chụp |
| Migration | `db/tests/so_dinh_nghia.sql` | Nâng, hạ, nâng lại rồi so định nghĩa |

#### Vì sao chọn
Mỗi lớp bắt một loại lỗi khác. Phép thử phân quyền bắt lỗ hổng mà phép thử API không thấy; phép thử đầu-cuối bắt lỗi chỉ
có trên pgvector thật trong Docker.

#### Phương án thay thế
| Phương án | Hơn ở đâu | Vì sao chưa chọn |
|---|---|---|
| Jest | Phổ biến lâu năm | Vitest dùng chung cấu hình Vite, nhanh hơn |
| Cypress | Giao diện gỡ lỗi đẹp | Playwright chạy nhiều trình duyệt, nhanh hơn trong CI |
| pgTAP | Khung kiểm thử chuẩn cho PostgreSQL | Kịch bản SQL thuần đủ dùng, không cài thêm |

#### Điểm mạnh
- Có phép thử ở đúng tầng chứa luật (database), không chỉ ở API.

#### Điểm yếu
- Chưa chạy tự động trên mỗi lần đẩy mã (CI); đang chạy tay.
- Phép thử đầu-cuối ghi dữ liệu vào stack dev, phải chạy riêng.

#### Nếu bị hỏi
**Hỏi:** Có CI / CD không?

**Đáp:** Chưa. Bước tiếp theo là GitHub Actions: dựng PostgreSQL trong container dịch vụ, chạy kịch bản SQL, pytest,
Vitest, `tsc`; phép thử đầu-cuối chạy trước khi phát hành.

## Thư viện và công cụ phụ

### Các thư viện nhỏ

#### Là gì
| Thư viện / công cụ | Việc trong hệ thống |
|---|---|
| uvloop, httptools | Vòng lặp sự kiện và bộ đọc HTTP nhanh cho Uvicorn |
| email-validator | Kiểm định dạng email trong Pydantic |
| python-multipart | Nhận tệp tải lên (CV) qua form |
| Pillow | Đọc và xử lý ảnh (dùng trong công cụ dựng dữ liệu từ ảnh CV thật) |
| NumPy | Tính toán vector, đặc trưng |
| Mailpit 1.31 | Hộp thư giả trên máy dev / trình diễn: bắt mọi thư, không thư nào ra ngoài |
| Ghi `.xlsx` bằng `zipfile` | Xuất báo cáo Excel tự viết, không thêm thư viện cho một chức năng |
| draw.io + script Python | Sơ đồ sinh từ `tools/build_diagrams.py`; tên trên sơ đồ là tên bảng thật |
| LibreOffice (Docker gotenberg) | Xuất báo cáo Word sang PDF và điền số trang mục lục |

## Câu hỏi xuyên tầng

### Những câu hỏi đụng nhiều công nghệ cùng lúc

#### Nếu bị hỏi
**Hỏi:** Hệ thống chịu được bao nhiêu người dùng?

**Đáp:** Đã đo: bảng xếp hạng 1.000 hồ sơ dưới 2 giây có RLS; chấm một hồ sơ dưới 5 ms; worker trên máy chủ thử chấm
37 CV trình diễn trong 16 giây (gồm đọc tệp và embedding). Phần tốn nhất là đọc CV, tăng bằng thêm worker. Chưa thử tải
với hàng nghìn người truy cập cùng lúc; đó là việc cần làm trước khi triển khai thật.

**Hỏi:** Sao không có Redis?

**Đáp:** Chưa cần: hàng đợi, thư và cache dữ liệu đều đã có chỗ. Chỗ đầu tiên sẽ cần Redis là giới hạn tần suất: bộ đếm
hiện nằm trong bộ nhớ từng tiến trình API, chạy nhiều bản API thì mỗi bản đếm riêng. Lúc đó chuyển bộ đếm sang Redis, hoặc
đặt giới hạn ở Caddy / WAF.

**Hỏi:** Muốn chuyển sang microservices?

**Đáp:** Hiện là một khối API chia module theo nghiệp vụ, cộng worker AI và tiến trình gửi thư đã tách riêng; đó là những
chỗ thật sự cần tách (tải khác nhau, quyền khác nhau). Tách tiếp thì mất giao dịch chung, ví dụ không còn ghi đơn và xếp
thư trong một giao dịch, phải thêm sự kiện và xử lý lỗi phân tán. Chỉ đáng khi nhiều nhóm phát triển độc lập hoặc từng phần
cần co giãn riêng.

**Hỏi:** Muốn đưa lên cloud (AWS, Azure)?

**Đáp:** Container giữ nguyên. Ba việc: tệp CV sang kho đối tượng (lớp lưu tệp đã tách sẵn); database sang PostgreSQL có
quản lý có pgvector (RDS, Azure Flexible Server đều có), kiểm quyền tạo role và RLS; chọn vùng đặt dữ liệu phù hợp luật dữ
liệu cá nhân.

**Hỏi:** Muốn thêm chatbot hỏi đáp cho ứng viên?

**Đáp:** Làm thành dịch vụ riêng chạy LLM tại chỗ (Ollama + Qwen trên máy có GPU), chỉ đọc dữ liệu công khai (hai view của
trang việc làm) qua một role riêng không có quyền bảng. Chatbot chỉ trả lời về tin và quy trình, không bao giờ nói kết quả
hay điểm.

**Hỏi:** Muốn dùng LLM để chấm điểm thay LightGBM?

**Đáp:** Đưa vào như một nguồn chấm thứ ba bên cạnh công thức và mô hình, chạy song song và phải qua cùng cổng thăng cấp
(độ chính xác, thiên lệch, tốc độ). Khó qua ở hai điểm: tốc độ và tính ổn định giữa các lần chấm.

**Hỏi:** Công nghệ nào bạn thấy chọn chưa đúng, nếu làm lại sẽ đổi?

**Đáp:** Gợi ý trả lời thật: (1) sinh kiểu TypeScript từ OpenAPI thay vì khai tay; (2) dựng CI từ đầu; (3) bộ trích xuất
nên có mô hình nhận dạng chức danh / tên công ty sớm hơn. Còn PostgreSQL làm nhiều việc và AI chạy tại chỗ thì vẫn giữ.
