"""Kịch bản đầu-cuối qua giao diện: mọi nút ghi dữ liệu chính, đúng thứ tự nghiệp vụ.

Chạy bằng frontend/e2e/chay.sh (trong container Playwright, nối vào mạng compose). Trang được mở qua
http://localhost:8080 (chuyen_cong.py chuyển sang web:80) vì trình duyệt chỉ lưu cookie Secure trên
nguồn gốc an toàn, mà localhost được coi là an toàn — mở thẳng http://web thì tải lại trang là mất phiên.
"""
import json, random, re, time, urllib.parse, urllib.request, uuid
from datetime import date, timedelta
from playwright.sync_api import sync_playwright, expect

G = "http://localhost:8080"
RA = "/ra"
MK = "MatKhau@123"
TIEU_DE = f"Kỹ sư dữ liệu (E2E {uuid.uuid4().hex[:4]})"
UV_EMAIL = f"e2e.{uuid.uuid4().hex[:8]}@email.vn"
# Kỹ năng chưa có trong danh mục — chuyên viên đề xuất ở bước 1, quản trị viên duyệt rồi ngừng dùng ở bước 9 (mỗi lần chạy
# một tên mới; ngừng để danh mục của stack dev không đầy kỹ năng thử).
KN_MOI = f"Airflow E2E {uuid.uuid4().hex[:4]}"
NV_EMAIL = f"nv.e2e.{uuid.uuid4().hex[:8]}@congty.vn"
TEN_NHAP = ["Hoàng Thị Nhập Một", "Vương Văn Nhập Hai"]   # khớp chay.sh (CV trong /cv_nhap.zip)
NHANH_EMAIL = f"nhanh.{uuid.uuid4().hex[:8]}@email.vn"
MAILPIT = "http://mailpit:8025/api/v1"   # hộp thư giả của stack dev (profile mailpit)


def thu_moi_nhat(den: str, tieu_de: str, cho: int = 60, ca_thu: bool = False):
    """Văn bản thư mới nhất tới ``den`` có ``tieu_de``, đọc qua API của Mailpit (chờ tiến trình gửi thư).
    ``ca_thu``: trả cả thư (JSON của Mailpit — có danh sách tệp đính kèm)."""
    q = urllib.parse.quote(f'to:"{den}" subject:"{tieu_de}"')
    het = time.time() + cho
    while time.time() < het:
        ds = json.load(urllib.request.urlopen(f"{MAILPIT}/search?query={q}"))["messages"]
        if ds:
            m = json.load(urllib.request.urlopen(f"{MAILPIT}/message/{ds[0]['ID']}"))
            return m if ca_thu else m["Text"]
        time.sleep(1)
    raise AssertionError(f"không có thư '{tieu_de}' tới {den} sau {cho} giây")
loi = []

def anh(page, ten):
    page.wait_for_timeout(500)
    page.screenshot(path=f"{RA}/{ten}.png", full_page=True)
    print("✓", ten)

def dang_nhap(page, email, mk=MK):
    page.goto(f"{G}/dang-nhap")
    page.fill("input[type=email]", email); page.fill("input[type=password]", mk)
    page.click("button[type=submit]")
    page.wait_for_url(lambda u: "/dang-nhap" not in u)
    page.wait_for_load_state("networkidle")

def dang_xuat(page):
    page.click(".nut-nguoi-dung"); page.click("text=Đăng xuất"); page.wait_for_url("**/dang-nhap")

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_context(viewport={"width": 1600, "height": 1000}, locale="vi-VN").new_page()
    page.on("pageerror", lambda e: loi.append(f"[pageerror] {e}"))
    page.on("response", lambda r: r.status >= 400 and "/lam-moi" not in r.url and loi.append(f"[http {r.status}] {r.request.method} {r.url}"))
    expect.set_options(timeout=15000)

    # 1. Chuyên viên tạo tin + khai tiêu chí + gửi duyệt
    dang_nhap(page, "cvtuyendung@congty.vn")
    page.goto(f"{G}/tin/moi")
    page.locator("label:has-text('Tiêu đề tin') input").fill(TIEU_DE)
    page.locator("label:has-text('Phòng ban') select").select_option(label="Phòng Công nghệ thông tin")
    page.locator("label:has-text('Lương từ') input").fill("20")
    page.locator("label:has-text('Lương đến') input").fill("35")
    page.locator("label:has-text('Mô tả công việc') textarea").fill("Xây dựng đường ống dữ liệu bằng Python và PostgreSQL.")
    page.click("text=Lưu nháp và khai tiêu chí")
    page.wait_for_url(re.compile(r"/tin/[0-9a-f-]+/tieu-chi$"))
    vt_url = page.url.rsplit("/", 1)[0]
    for kn in ("python", "postgre"):
        page.fill("input.o-tim", kn)
        page.locator(".the-goi-y").first.click()
    page.locator("tr:has-text('Python') input[type=checkbox]").check()
    page.fill("input.o-tim", KN_MOI)
    page.click(f"button:has-text('Đề xuất thêm “{KN_MOI}”')")
    expect(page.locator("text=Đã gửi đề xuất")).to_be_visible()
    page.fill("input.o-tim", "")
    page.select_option("select[aria-label='Loại tiêu chí']", "kinh_nghiem")
    page.click("button:has-text('+ Thêm tiêu chí')")
    page.select_option("select[aria-label='Loại tiêu chí']", "hoc_van")
    page.select_option("select[aria-label='Bậc học']", label="Đại học")
    page.click("button:has-text('+ Thêm tiêu chí')")
    page.fill("input[aria-label='Ngoại ngữ (%)']", "0")
    expect(page.locator("text=Tổng: 90%")).to_be_visible()
    expect(page.locator("button:has-text('Lưu tiêu chí')")).to_be_disabled()
    page.fill("input[aria-label='Học vấn (%)']", "30")
    anh(page, "01-tieu-chi-moi")
    page.click("button:has-text('Lưu tiêu chí')")
    expect(page.locator("text=Đã lưu.")).to_be_visible()
    page.click("button:has-text('Gửi trưởng bộ phận duyệt')")
    expect(page.locator(".nhan:has-text('Chờ duyệt')")).to_be_visible()
    dang_xuat(page)

    # 2. Trưởng bộ phận duyệt
    dang_nhap(page, "truongbp.cntt@congty.vn")
    # Mở thẳng thẻ "Thông tin tin": đăng nhập xong trang tự quay về trang người trước bỏ dở (ở đây là thẻ Tiêu chí,
    # Chromium giữ history.state khi goto lại đúng /dang-nhap), mà thẻ "Đăng lên kênh khác" chỉ nằm ở thẻ Thông tin tin.
    page.goto(vt_url)
    page.click("button:has-text('Duyệt và đăng tin')")
    expect(page.locator(".nhan:has-text('Đang đăng')")).to_be_visible()
    # Thẻ "Đăng lên kênh khác": link riêng của TopCV — chuyên viên dán vào tin đăng trên TopCV.
    link_topcv = page.locator(".bang-kenh tr:has-text('TopCV') .o-link").inner_text()
    assert link_topcv.endswith("?nguon=topcv"), link_topcv
    anh(page, "02-da-duyet")
    dang_xuat(page)

    # 3. Người lạ bấm link trên TopCV (chưa có tài khoản): xem tin → Ứng tuyển → đăng ký → quay lại đúng bước nộp
    page.goto(link_topcv)
    expect(page.locator(f"h1:has-text('{TIEU_DE}')")).to_be_visible()
    anh(page, "03a-tin-cong-khai")
    page.click("a.nut:has-text('Ứng tuyển')")
    page.wait_for_url("**/dang-nhap")
    page.click("form >> text=Đăng ký")
    page.locator("label:has-text('Họ và tên') input").fill("Lê Văn Dữ Liệu")
    page.locator("label:has-text('Email') input").fill(UV_EMAIL)
    page.locator("label:has-text('Mật khẩu (ít nhất') input").fill("MatKhauE2E@2026")
    page.locator("label:has-text('Nhập lại') input").fill("MatKhauE2E@2026")
    page.locator("label.dong-chon input").check()
    page.click("button[type=submit]")
    page.wait_for_url("**/ung-tuyen")
    page.set_input_files("input[type=file]", "/cv_e2e.docx")
    expect(page.locator(".chip").first).to_be_visible(timeout=90000)
    anh(page, "03-kiem-tra-truoc-khi-nop")
    # 3b. Hệ thống đọc thiếu: ứng viên tự sửa (giai đoạn 5) — lưu thành bản mới, bản hệ thống đọc giữ nguyên
    page.click("button:has-text('Sửa thông tin')")
    page.fill(".sua-thong-tin input[type=search]", "Kafka")
    page.click(".sua-thong-tin button.the-goi-y:has-text('Kafka')")
    page.fill(".sua-thong-tin textarea", "CV có Kafka ở dự án cũ (E2E)")
    anh(page, "03b-ung-vien-sua-thong-tin")
    page.click(".sua-thong-tin button:has-text('Lưu thông tin')")
    expect(page.locator(".chip:has-text('Kafka')")).to_be_visible()
    expect(page.locator("text=bạn đã sửa")).to_be_visible()
    page.click("button:has-text('Nộp hồ sơ')")
    expect(page.locator("text=Đã nhận hồ sơ")).to_be_visible()
    page.click("text=Hồ sơ của tôi >> nth=-1")
    page.wait_for_load_state("networkidle")
    dang_xuat(page)

    # 4. Chuyên viên thấy hồ sơ được chấm (bảng tự tải lại khi số đếm đổi), mời phỏng vấn, báo sai
    dang_nhap(page, "cvtuyendung@congty.vn")
    page.goto(vt_url + "/ung-vien")
    expect(page.locator("td.o-diem b").first).to_be_visible(timeout=90000)
    expect(page.locator("table.bang-xep-hang .nhan-nguon").first).to_have_text("TopCV")
    expect(page.locator("table.bang-xep-hang .nhan-sua").first).to_have_text("✎ Tự khai")
    anh(page, "04-xep-hang")
    page.click("table.bang-xep-hang button:has-text('Mời phỏng vấn')")
    expect(page.locator("text=Đã mời 1 hồ sơ")).to_be_visible()
    page.click("table.bang-xep-hang >> text=Xem hồ sơ")
    expect(page.locator("p:has-text('Trạng thái:') b")).to_have_text("Vào vòng phỏng vấn")
    don_url = page.url
    expect(page.locator("aside .nhan-sua")).to_have_text("✎ Ứng viên tự sửa")
    expect(page.locator("aside table >> text=thêm Kafka")).to_be_visible()
    page.click("aside >> button:has-text('Báo sai kết quả')")
    page.select_option("dialog select >> nth=-1", "thieu_ky_nang")
    page.fill("dialog textarea", "CV có Airflow nhưng hệ thống không thấy (E2E)")
    page.click("dialog button:has-text('Gửi báo sai')")
    expect(page.locator("text=Đã ghi nhận")).to_be_visible()
    anh(page, "05-chi-tiet-bao-sai")
    page.click("dialog button:has-text('Đóng') >> nth=-1")
    dang_xuat(page)

    # 5. Ứng viên thấy "Mời phỏng vấn", không thấy điểm
    dang_nhap(page, UV_EMAIL, "MatKhauE2E@2026")
    page.goto(f"{G}/ho-so-cua-toi")
    expect(page.locator("td:has-text('Mời phỏng vấn')")).to_be_visible()
    assert "/100" not in page.content() and "điểm" not in page.locator("table").inner_text().lower()
    anh(page, "06-ung-vien-moi-pv")
    dang_xuat(page)

    # 6. Chuyên viên nhập CV tải về từ VietnamWorks (một ZIP hai CV): hệ thống đọc họ tên / email → xác nhận →
    #    hai hồ sơ "nhập hộ" vào bảng xếp hạng, được chấm như hồ sơ tự nộp.
    dang_nhap(page, "cvtuyendung@congty.vn")
    page.goto(vt_url + "/nhap-cv")
    page.select_option("select[aria-label='Nguồn']", "vietnamworks")
    page.set_input_files("input[type=file]", "/cv_nhap.zip")
    page.click("button:has-text('Tải lên và đọc thông tin')")
    expect(page.locator(".bang-lo-nhap .nhan:has-text('Chờ xác nhận')")).to_have_count(2, timeout=90000)
    ten = page.locator("input[aria-label^='Họ tên dòng']").evaluate_all("o => o.map(x => x.value).sort()")
    assert ten == sorted(TEN_NHAP), ten
    anh(page, "07-nhap-cv-doc-xong")
    page.click("button:has-text('Nhập 2 hồ sơ vào tin')")
    expect(page.locator(".bang-lo-nhap .nhan:has-text('Đã nhập')")).to_have_count(2)
    anh(page, "08-nhap-cv-xong")
    page.goto(vt_url + "/ung-vien")
    expect(page.locator("table.bang-xep-hang .nhan-nguon:has-text('Nhập hộ')")).to_have_count(2, timeout=90000)
    expect(page.locator("table.bang-xep-hang tr:has(.nhan-nguon:has-text('Nhập hộ')) td.o-diem b")).to_have_count(
        2, timeout=90000)
    anh(page, "09-xep-hang-co-nhap-ho")
    dang_xuat(page)

    # 7. Ứng tuyển nhanh từ link Facebook, không tạo tài khoản trước: thư xác nhận (Mailpit) → bấm đường dẫn → đặt mật
    #    khẩu → đơn mới có trong "Hồ sơ của tôi"; chuyên viên thấy đơn ghi kênh Facebook.
    page.goto(link_topcv.replace("nguon=topcv", "nguon=facebook"))
    page.locator(".bieu-mau-nhanh label:has-text('Họ và tên') input").fill("Phạm Nộp Nhanh")
    page.locator(".bieu-mau-nhanh label:has-text('Email') input").fill(NHANH_EMAIL)
    page.set_input_files(".bieu-mau-nhanh input[type=file]", "/cv_e2e.docx")
    page.locator(".bieu-mau-nhanh label.dong-chon input").check()
    anh(page, "10-ung-tuyen-nhanh")
    page.click(".bieu-mau-nhanh button:has-text('Gửi hồ sơ')")
    expect(page.locator(f"text=Kiểm tra hộp thư {NHANH_EMAIL}")).to_be_visible()
    van_ban = thu_moi_nhat(NHANH_EMAIL, "Xác nhận nộp hồ sơ")
    lien_ket = re.search(r"https?://\S+/dat-mat-khau\?ma=[A-Za-z0-9_-]+", van_ban).group()
    page.goto(G + lien_ket[lien_ket.index("/dat-mat-khau"):])     # đường dẫn trong thư trỏ cổng của máy chủ
    expect(page.locator("h1:has-text('Xác nhận nộp hồ sơ')")).to_be_visible()
    page.locator("label:has-text('Mật khẩu (ít nhất') input").fill("MatKhauNhanh@2026")
    page.locator("label:has-text('Nhập lại') input").fill("MatKhauNhanh@2026")
    anh(page, "11-dat-mat-khau")
    page.click("button:has-text('Xác nhận và nộp hồ sơ')")
    page.wait_for_url("**/ho-so-cua-toi")
    expect(page.locator(f"td:has-text('{TIEU_DE}')")).to_be_visible()
    anh(page, "12-ho-so-sau-xac-nhan")
    thu_moi_nhat(NHANH_EMAIL, "Đã nhận hồ sơ")      # đơn vừa tạo → thư "đã nhận hồ sơ" (báo lỗi nếu không có)
    dang_xuat(page)
    dang_nhap(page, "cvtuyendung@congty.vn")
    page.goto(vt_url + "/ung-vien")
    expect(page.locator("table.bang-xep-hang tr:has-text('Phạm Nộp Nhanh') .nhan-nguon")).to_have_text("Facebook")

    # 8. Lịch phỏng vấn (giai đoạn 3): chuyên viên đặt lịch cho ứng viên của bước 3 → thư mời kèm .ics (Mailpit) →
    #    ứng viên xác nhận ở "Hồ sơ của tôi" → chuyên viên thấy ở chuông thông báo → trang Lịch phỏng vấn, Báo cáo.
    #    Giờ ngẫu nhiên 10–55 ngày tới: database dev giữ lịch của bộ trình diễn và các lần chạy trước (cùng người phỏng
    #    vấn) — trùng giờ thì hệ thống báo và chọn giờ khác.
    page.goto(don_url)
    page.click("button:has-text('Đặt lịch phỏng vấn')")
    page.locator("dialog label:has-text('Địa điểm') input").fill("Phòng họp E2E, tầng 5")
    page.locator("dialog .dong-nguoi-pv label:has-text('Lê Minh Trưởng') input").check()
    page.locator("dialog label:has-text('Lời nhắn gửi ứng viên') textarea").fill("Mang theo laptop (E2E)")
    for _ in range(5):
        ngay_pv = date.today() + timedelta(days=random.randint(10, 55))
        page.locator("dialog input[type=datetime-local]").fill(f"{ngay_pv.isoformat()}T{random.randint(8, 16):02d}:{random.choice(['00', '15', '30', '45'])}")
        page.click("dialog button:has-text('Đặt lịch')")
        page.wait_for_load_state("networkidle")
        if not page.locator("dialog[open]").count():
            break
        assert "Trùng giờ" in page.locator("dialog [role=alert]").inner_text(), page.locator("dialog").inner_text()
        loi[:] = [x for x in loi if "/lich-phong-van" not in x]     # 409 trùng lịch là đường đi đúng, không phải lỗi
    expect(page.locator(".the-lich .nhan:has-text('Chờ ứng viên xác nhận')")).to_be_visible()
    anh(page, "13-dat-lich-phong-van")
    thu = thu_moi_nhat(UV_EMAIL, "Mời phỏng vấn", ca_thu=True)
    assert "Phòng họp E2E" in thu["Text"] and "Mang theo laptop" in thu["Text"], thu["Text"]
    assert any(a["FileName"].endswith(".ics") for a in thu["Attachments"]), thu["Attachments"]
    dang_xuat(page)
    dang_nhap(page, UV_EMAIL, "MatKhauE2E@2026")
    page.goto(f"{G}/ho-so-cua-toi")
    page.click(f"td:has-text('{TIEU_DE}')")
    page.click(".the-lich button:has-text('Xác nhận tham dự')")
    expect(page.locator(".the-lich .nhan:has-text('Đã xác nhận tham dự')")).to_be_visible()
    assert "Lê Minh Trưởng" not in page.content()                # ứng viên không thấy người phỏng vấn
    anh(page, "14-ung-vien-xac-nhan-lich")
    dang_xuat(page)
    dang_nhap(page, "cvtuyendung@congty.vn")
    page.click(".nut-chuong")
    expect(page.locator(".ds-thong-bao .chua-doc:has-text('Ứng viên xác nhận phỏng vấn')").first).to_be_visible()
    anh(page, "15-chuong-thong-bao")
    page.click(".ds-thong-bao .chua-doc:has-text('Ứng viên xác nhận phỏng vấn') >> nth=0")
    page.wait_for_url("**/don/**")
    page.goto(f"{G}/lich-phong-van")
    expect(page.locator("h1:has-text('Lịch phỏng vấn')")).to_be_visible()
    page.goto(f"{G}/bao-cao")
    expect(page.locator(f"table.bang-bao-cao td:has-text('{TIEU_DE}')").first).to_be_visible()
    anh(page, "16-bao-cao")
    dang_xuat(page)

    # 9. Quản trị viên: duyệt kỹ năng chuyên viên đề xuất, mời nhân viên mới (giai đoạn 4)
    dang_nhap(page, "quantri@congty.vn")
    page.goto(f"{G}/quan-tri/ky-nang")
    the_kn = page.locator(f".the:has(h3:text-is('{KN_MOI}'))")
    expect(the_kn).to_be_visible()
    anh(page, "19-ky-nang-de-xuat")
    the_kn.locator("button:has-text('Duyệt thành kỹ năng mới')").click()
    expect(page.locator("text=Đã duyệt")).to_be_visible()
    # Danh mục kỹ năng (0017): thêm cách viết khác cho kỹ năng vừa duyệt rồi NGỪNG DÙNG nó — mỗi lần chạy một tên mới,
    # không ngừng thì danh mục của stack dev đầy "Airflow E2E xxxx".
    page.goto(f"{G}/quan-tri/danh-muc-ky-nang")
    page.fill(".thanh-loc input[type=search]", KN_MOI)
    dong_kn = page.locator(f"tr:has(b:text-is('{KN_MOI}'))")
    expect(dong_kn).to_be_visible()
    dong_kn.locator("input.o-tdn").fill(KN_MOI.replace("Airflow", "Apache Airflow"))
    dong_kn.locator("input.o-tdn").press("Enter")
    expect(dong_kn.locator(".chip")).to_have_count(1)
    anh(page, "22-danh-muc-ky-nang")
    page.once("dialog", lambda d: d.accept())
    dong_kn.locator("button:has-text('Ngừng dùng')").click()
    expect(page.locator(f"tr:has(b:text-is('{KN_MOI}'))")).to_have_count(0)
    page.goto(f"{G}/quan-tri/tham-so")
    expect(page.locator("h3:has-text('Sửa được')")).to_be_visible()
    expect(page.locator("text=ai.nguong_do_tin_cay")).to_be_visible()
    anh(page, "21-tham-so")
    page.goto(f"{G}/quan-tri/nguoi-dung")
    page.click("button:has-text('+ Mời nhân viên')")
    page.locator("dialog label:has-text('Họ và tên') input").fill("Nhân Viên E2E")
    page.locator("dialog label:has-text('Email công việc') input").fill(NV_EMAIL)
    page.locator("dialog label:has-text('Phòng ban trực thuộc') select").select_option(label="Phòng Công nghệ thông tin")
    page.click("dialog button:has-text('Gửi thư mời')")
    expect(page.locator(f"text=Đã mời {NV_EMAIL}")).to_be_visible()
    page.fill("input.o-tim", "nhan vien e2e")
    expect(page.locator(f"tr:has-text('{NV_EMAIL}') .nhan:has-text('Chờ kích hoạt')")).to_be_visible()
    anh(page, "20-quan-tri-nguoi-dung")
    # Thư mời tới Mailpit: đặt mật khẩu → vào thẳng màn hình nội bộ với vai trò chuyên viên.
    ma = re.search(r"\?ma=([A-Za-z0-9_-]+)", thu_moi_nhat(NV_EMAIL, "Mời tham gia")).group(1)
    dang_xuat(page)
    page.goto(f"{G}/dat-mat-khau?ma={ma}")
    expect(page.locator("text=tài khoản nhân viên")).to_be_visible()
    page.locator("label:has-text('Mật khẩu (ít nhất') input").fill("MatKhauNV@2026x")
    page.locator("label:has-text('Nhập lại') input").fill("MatKhauNV@2026x")
    page.locator("label.dong-chon input").check()
    page.click("button:has-text('Lưu mật khẩu')")
    page.wait_for_url("**/tin")
    b.close()

print("\n".join(loi) or "không có lỗi trang / HTTP")
