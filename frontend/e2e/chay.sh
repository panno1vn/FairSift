#!/usr/bin/env bash
# Kịch bản đầu-cuối bằng trình duyệt thật (Playwright) trên stack Docker đang chạy (docker compose up -d).
#
#   frontend/e2e/chay.sh            # ảnh chụp từng bước ở frontend/e2e/ket_qua/
#
# CÓ GHI DỮ LIỆU: tạo một tin "Kỹ sư dữ liệu (E2E …)" và một tài khoản ứng viên mới, dùng tài khoản mẫu
# (CO_DU_LIEU_MAU=1). Chỉ chạy trên stack dev — không bao giờ trên hệ thống thật.
set -euo pipefail
GOC="$(cd "$(dirname "$0")/../.." && pwd)"
RA="$GOC/frontend/e2e/ket_qua"
MANG="${MANG:-sang-loc-cv_default}"
ANH="${ANH_PLAYWRIGHT:-mcr.microsoft.com/playwright/python:v1.55.0-noble}"
mkdir -p "$RA"

# CV mẫu .docx sinh bằng đúng hàm của phép thử backend.
(cd "$GOC/backend" && "$GOC/.venv/bin/python" -W ignore -c "
from tests.conftest import tep_docx
v = ('Lê Văn Dữ Liệu\nMỤC TIÊU\nKỹ sư dữ liệu\nKINH NGHIỆM\n'
     'Công ty ABC (01/2021 - nay): Kỹ sư dữ liệu, Python, PostgreSQL, Airflow\n'
     'HỌC VẤN\nĐại học Bách khoa — Kỹ sư Công nghệ thông tin\nKỸ NĂNG\nPython, PostgreSQL, Docker, Git, Pandas\n'
     'CHỨNG CHỈ\nIELTS 6.5')
open('$RA/cv_e2e.docx', 'wb').write(tep_docx(v))
# Bước 6: một ZIP hai CV như tải về từ VietnamWorks — email, SĐT ngẫu nhiên: mỗi lần chạy là hai hồ sơ mới
# (cùng SĐT với hồ sơ nhập trước là bị gộp).
import uuid, zipfile
with zipfile.ZipFile('$RA/cv_nhap.zip', 'w') as z:
    for ten, tep in (('Hoàng Thị Nhập Một', 'CV_HoangThiNhapMot.docx'), ('Vương Văn Nhập Hai', 'CV_VuongVanNhapHai.docx')):
        z.writestr('VietnamWorks/' + tep, tep_docx(ten + '\\nEmail: nhap.' + uuid.uuid4().hex[:8] + '@email.vn | 09' + str(uuid.uuid4().int)[:8] + '\\n'
            'KINH NGHIỆM\\nCông ty XYZ (03/2021 - nay): Kỹ sư dữ liệu, Python, PostgreSQL\\n'
            'HỌC VẤN\\nĐại học Bách khoa — Kỹ sư\\nKỸ NĂNG\\nPython, PostgreSQL, Docker'))
    z.writestr('__MACOSX/VietnamWorks/._CV_HoangThiNhapMot.docx', b'rac')")

docker run --rm --network "$MANG" \
  -v "$GOC/frontend/e2e/kich_ban_dau_cuoi.py:/kich_ban.py:ro" \
  -v "$GOC/frontend/e2e/chuyen_cong.py:/chuyen_cong.py:ro" \
  -v "$RA/cv_e2e.docx:/cv_e2e.docx:ro" \
  -v "$RA/cv_nhap.zip:/cv_nhap.zip:ro" \
  -v "$RA:/ra" \
  "$ANH" bash -c "pip install -q playwright==1.55.0 >/dev/null 2>&1; (python /chuyen_cong.py &); sleep 1; python /kich_ban.py"
