#!/usr/bin/env bash
# Bộ dữ liệu trình diễn: 10 tin tuyển dụng của một công ty phần mềm giả định, 37 ứng viên hư cấu với CV
# PDF / DOCX / ảnh chụp / bản scan trông như thật. Xem tools/trinh_dien/README.md.
#
#   tools/trinh_dien/chay.sh --dung-tep    # chỉ dựng lại tệp CV (container Playwright) vào tep_cv/
#   tools/trinh_dien/chay.sh               # nạp vào stack Docker đang chạy (database phải trống)
#   tools/trinh_dien/chay.sh --dung-lai    # XOÁ database + tệp CV của stack Docker, dựng lại rồi nạp
#
# Chỉ dùng cho bản trình diễn — không bao giờ chạy --dung-lai trên hệ thống có dữ liệu thật.
set -euo pipefail
GOC="$(cd "$(dirname "$0")/../.." && pwd)"
TD="$GOC/tools/trinh_dien"
ANH="${ANH_PLAYWRIGHT:-mcr.microsoft.com/playwright/python:v1.55.0-noble}"
cd "$GOC"

dung_tep() {
  mkdir -p "$TD/tep_cv"
  docker run --rm -v "$TD:/td:ro" -v "$TD/tep_cv:/ra" "$ANH" \
    bash -c "pip install -q playwright==1.55.0 python-docx pillow >/dev/null 2>&1; python /td/dung_tep.py"
}

case "${1:-}" in
  --dung-tep) dung_tep; exit 0 ;;
  --dung-lai)
    if grep -qE '^\s*CO_DU_LIEU_MAU\s*=\s*1' .env 2>/dev/null; then
      echo "Đặt CO_DU_LIEU_MAU=0 trong .env trước: bộ trình diễn tự tạo tài khoản, dữ liệu mẫu cũ sẽ trùng." >&2
      exit 1
    fi
    echo "== XOÁ database và tệp CV của stack Docker (volume csdl, tep) rồi dựng lại"
    ten=$(docker compose config --format json | python3 -c 'import sys, json; print(json.load(sys.stdin)["name"])')
    docker compose down
    docker volume rm -f "${ten}_csdl" "${ten}_tep"
    docker compose up -d --build
    cong=$(grep -E '^\s*CONG_WEB_HTTP\s*=' .env | tail -1 | cut -d= -f2 | tr -d ' "' | awk -F: '{print $NF}')
    echo -n "== Chờ API sẵn sàng (job triển khai dựng database)"
    for _ in $(seq 1 120); do
      curl -fs "http://127.0.0.1:${cong:-80}/api/san-sang" >/dev/null 2>&1 && break
      echo -n "."; sleep 5
    done
    echo
    ;;
  "") ;;
  *) echo "Tham số không hiểu: $1" >&2; exit 1 ;;
esac

ls "$TD"/tep_cv/*.pdf >/dev/null 2>&1 || dung_tep
python3 "$TD/nap.py"
