#!/usr/bin/env bash
# =====================================================================
# khoi_phuc.sh — thử khôi phục / khôi phục một bản sao lưu của deploy/sao_luu.sh.
#
#   deploy/khoi_phuc.sh --kiem <tệp.tar.gpg>   # THỬ: giải mã, dựng vào một PostgreSQL tạm (container --rm), đối chiếu
#                                              # số dòng với thong_tin.txt — không đụng tới stack đang chạy
#   deploy/khoi_phuc.sh <tệp.tar.gpg>          # KHÔI PHỤC THẬT: XOÁ database + tệp CV hiện tại của stack rồi nạp bản
#                                              # sao lưu (hỏi gõ tên database để xác nhận)
#
# Chạy trong thư mục có compose.yaml + .env. Khoá: $KHOA_SAO_LUU (như sao_luu.sh).
# Máy mới tinh: cài stack như thường (docker compose up -d --build, dựng database trống) rồi khôi phục thật — role
# cấp cụm do lần cài đó tạo, pg_restore -C dựng lại database đúng như lúc sao lưu; trien_khai chạy lại sau cùng nên bản
# sao lưu của phiên bản cũ được nâng migration lên phiên bản hiện tại.
# =====================================================================
set -euo pipefail

GOC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$GOC"
KHOA="${KHOA_SAO_LUU:-$HOME/.config/sang-loc-cv/khoa-sao-luu}"
DB=$(sed -n 's/^TEN_CSDL=//p' .env | tail -1); DB="${DB:-sang_loc_cv}"

kiem=0
[ "${1:-}" = --kiem ] && { kiem=1; shift; }
TEP="${1:?Cách dùng: deploy/khoi_phuc.sh [--kiem] <tệp.tar.gpg>}"
[ -s "$TEP" ] || { echo "Không thấy $TEP" >&2; exit 1; }
[ -s "$KHOA" ] || { echo "Thiếu tệp khoá $KHOA" >&2; exit 1; }

tam=$(mktemp -d)
chmod 700 "$tam"
trap 'rm -rf -- "$tam"' EXIT
echo "== Giải mã $TEP"
gpg --batch --quiet --pinentry-mode loopback --passphrase-file "$KHOA" -d "$TEP" | tar -C "$tam" -xf -
sed 's/^/   /' "$tam/thong_tin.txt"

doi_chieu() {   # $1 = số đếm của database vừa dựng (deploy/dem_sao_luu.sql, dòng ten=so) — so với thong_tin.txt
  local sai=0 dong ten
  while IFS= read -r dong; do
    ten=${dong%%=*}
    if ! grep -qx "$dong" "$tam/thong_tin.txt"; then
      echo "   LỆCH $ten: sao lưu '$(grep "^$ten=" "$tam/thong_tin.txt")', khôi phục '$dong'"; sai=1
    fi
  done <<< "$1"
  local tep_ghi tep_co
  tep_ghi=$(sed -n 's/^so_tep=//p' "$tam/thong_tin.txt")
  tep_co=$(tar -tf "$tam/tep.tar" | grep -vc '/$' || true)
  [ "$tep_ghi" = "$tep_co" ] || { echo "   LỆCH số tệp CV: ghi $tep_ghi, trong bản sao lưu $tep_co"; sai=1; }
  return $sai
}

# Nạp /tmp/csdl.dump trong container database ("$@" = lệnh exec vào container đó). Hai lượt: pg_restore cấp quyền (ACL)
# ở lượt cuối của mỗi lần chạy, mà chỉ mục biểu thức (ky_nang_ten_chuan_uq → core.bo_dau → ext.unaccent) chạy bằng quyền
# chủ bảng dis_owner — cần USAGE trên schema ext TRƯỚC khi tạo chỉ mục. Lượt 1: cấu trúc + dữ liệu + quyền; lượt 2: chỉ
# mục, ràng buộc, trigger, chính sách RLS.
nap_dump() {
  "$@" pg_restore -U postgres -C -d postgres --exit-on-error --section=pre-data --section=data /tmp/csdl.dump </dev/null
  "$@" pg_restore -U postgres -d "$DB" --exit-on-error --section=post-data /tmp/csdl.dump </dev/null
}

anh_db=$(docker compose config --images db 2>/dev/null | head -1)

if [ $kiem = 1 ]; then
  ten_ct="sang-loc-cv-kiem-khoi-phuc-$$"
  echo "== Dựng vào PostgreSQL tạm ($anh_db, container $ten_ct — tự xoá khi dừng)"
  docker run -d --rm --name "$ten_ct" -e POSTGRES_PASSWORD="$(openssl rand -hex 16)" "$anh_db" > /dev/null
  trap 'docker stop "$ten_ct" >/dev/null 2>&1 || true; rm -rf -- "$tam"' EXIT
  # Trong lúc initdb, entrypoint chạy một máy chủ tạm (pg_isready đã báo sẵn sàng) rồi khởi động lại: chờ dòng báo
  # khởi tạo xong trước.
  for _ in $(seq 1 90); do
    docker logs "$ten_ct" 2>&1 | grep -q "init process complete" && \
      docker exec "$ten_ct" pg_isready -q -U postgres 2>/dev/null && break
    sleep 2
  done
  docker exec -i "$ten_ct" psql -U postgres -d postgres -v ON_ERROR_STOP=1 -q < db/sql/00_cum_role.sql
  docker cp "$tam/csdl.dump" "$ten_ct:/tmp/csdl.dump" >/dev/null
  nap_dump docker exec "$ten_ct"
  dem=$(docker exec -i "$ten_ct" psql -U postgres -d "$DB" -XAt -F= -v ON_ERROR_STOP=1 < deploy/dem_sao_luu.sql)
  if doi_chieu "$dem"; then
    echo "== Thử khôi phục: KHỚP — database dựng lại đủ, tệp CV đủ $(sed -n 's/^so_tep=//p' "$tam/thong_tin.txt") tệp"
  else
    echo "== Thử khôi phục: LỆCH (xem trên)" >&2; exit 1
  fi
  exit 0
fi

echo
echo "KHÔI PHỤC THẬT: database '$DB' và toàn bộ tệp CV của stack '$(docker compose config --format json | python3 -c 'import sys, json; print(json.load(sys.stdin)["name"])')' sẽ bị XOÁ và thay bằng bản sao lưu trên."
read -r -p "Gõ đúng tên database ($DB) để tiếp tục: " xn
[ "$xn" = "$DB" ] || { echo "Không khớp — dừng, không đụng gì." >&2; exit 1; }

echo "== Dừng ứng dụng (giữ database chạy)"
docker compose stop api worker gui_thu web
docker compose up -d --wait db
echo "== Dựng lại database $DB"
docker compose exec -T db psql -U postgres -d postgres -v ON_ERROR_STOP=1 -q </dev/null \
  -c "DROP DATABASE IF EXISTS \"$DB\" WITH (FORCE)"
ct_db=$(docker compose ps -q db)
docker cp "$tam/csdl.dump" "$ct_db:/tmp/csdl.dump" >/dev/null
nap_dump docker compose exec -T db
docker compose exec -T db rm -f /tmp/csdl.dump </dev/null
echo "== Tệp CV"
docker compose run --rm --no-deps -T api sh -c \
  'find /var/lib/sang_loc/tep -mindepth 1 -delete && tar -C /var/lib/sang_loc -xf -' < "$tam/tep.tar"
echo "== Bật lại (trien_khai nâng migration nếu bản sao lưu cũ hơn)"
docker compose up -d --wait
dem=$(docker compose exec -T db psql -U postgres -d "$DB" -XAt -F= -v ON_ERROR_STOP=1 < deploy/dem_sao_luu.sql)
if doi_chieu "$dem"; then
  echo "== Khôi phục xong, khớp với bản sao lưu"
else
  echo "== Khôi phục xong nhưng có lệch (xem trên) — phiên bản database có thể đã được nâng" >&2
fi
