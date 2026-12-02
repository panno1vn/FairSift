#!/usr/bin/env bash
# =====================================================================
# sao_luu.sh — sao lưu database + tệp CV của stack compose thành MỘT tệp mã hoá, giữ N bản mới nhất.
#
#   deploy/sao_luu.sh            # chạy trong thư mục có compose.yaml + .env (máy chủ)
#
# Unit systemd sang-loc-cv-sao-luu.timer gọi hằng ngày (Persistent=true: máy tắt lúc đến giờ thì chạy bù khi bật).
# Tệp ra: $THU_MUC_SAO_LUU/sang-loc-cv_<ngày>_<giờ>.tar.gpg — gpg đối xứng AES256 (có kiểm toàn vẹn), trong là
#   csdl.dump   pg_dump -Fc bằng role dis_sao_luu (chỉ đọc, vượt RLS — migration 0013)
#   tep.tar     volume tệp CV gốc (dữ liệu cá nhân — lý do phải mã hoá)
#   thong_tin.txt  số đếm của deploy/dem_sao_luu.sql (dòng, chính sách RLS, trigger, chỉ mục…) + số tệp
# Khoá: $KHOA_SAO_LUU (một dòng, chmod 600). Mất khoá là mất mọi bản sao lưu — giữ thêm một bản ở nơi khác máy chủ.
# Không sao lưu .env (khoá JWT, mật khẩu role): dựng lại máy thì sinh .env mới, trien_khai đặt lại mật khẩu role.
# Khôi phục / thử khôi phục: deploy/khoi_phuc.sh.
# =====================================================================
set -euo pipefail

GOC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$GOC"
THU_MUC="${THU_MUC_SAO_LUU:-$HOME/sao_luu}"
GIU="${GIU_SAO_LUU:-14}"
KHOA="${KHOA_SAO_LUU:-$HOME/.config/sang-loc-cv/khoa-sao-luu}"
DB=$(sed -n 's/^TEN_CSDL=//p' .env | tail -1); DB="${DB:-sang_loc_cv}"

[ -s "$KHOA" ] || { echo "Thiếu tệp khoá $KHOA — tạo: mkdir -p $(dirname "$KHOA") && (umask 077; openssl rand -base64 32 > $KHOA)" >&2; exit 1; }
mkdir -p "$THU_MUC"; chmod 700 "$THU_MUC"

# Timer chạy bù có thể rơi đúng lúc vừa bật máy: chờ database (tối đa 10 phút).
for _ in $(seq 1 120); do
  docker compose exec -T db pg_isready -q -U postgres </dev/null 2>/dev/null && break
  sleep 5
done
docker compose exec -T db pg_isready -U postgres </dev/null

ten="sang-loc-cv_$(date +%F_%H%M)"
tam=$(mktemp -d "$THU_MUC/.dang-ghi.XXXXXX")
trap 'rm -rf -- "$tam"' EXIT

echo "== Database $DB"
docker compose exec -T db pg_dump -U dis_sao_luu -d "$DB" -Fc </dev/null > "$tam/csdl.dump"
# Kiểm mục lục của bản dump đọc được (tệp hỏng / cụt thì dừng ở đây, không xoá bản cũ).
docker compose exec -T db pg_restore -l < "$tam/csdl.dump" > /dev/null

echo "== Tệp CV"
docker compose exec -T api tar -C /var/lib/sang_loc -cf - tep </dev/null > "$tam/tep.tar"

{
  echo "thoi_diem=$(date -Is)"
  docker compose exec -T db psql -U dis_sao_luu -d "$DB" -XAt -F= -v ON_ERROR_STOP=1 < deploy/dem_sao_luu.sql
  echo "so_tep=$(tar -tf "$tam/tep.tar" | grep -vc '/$')"
} > "$tam/thong_tin.txt"

echo "== Mã hoá"
tar -C "$tam" -cf - csdl.dump tep.tar thong_tin.txt \
  | gpg --batch --yes --quiet --pinentry-mode loopback --passphrase-file "$KHOA" \
        --symmetric --cipher-algo AES256 -o "$tam/$ten.tar.gpg"
mv "$tam/$ten.tar.gpg" "$THU_MUC/"
chmod 600 "$THU_MUC/$ten.tar.gpg"

# Giữ GIU bản mới nhất (chỉ đụng tệp do script này tạo).
ls -1t "$THU_MUC"/sang-loc-cv_*.tar.gpg | tail -n +$((GIU + 1)) | while read -r cu; do rm -f -- "$cu"; done

echo "== Xong: $THU_MUC/$ten.tar.gpg ($(du -h "$THU_MUC/$ten.tar.gpg" | cut -f1)); đang giữ $(ls -1 "$THU_MUC"/sang-loc-cv_*.tar.gpg | wc -l) bản"
sed 's/^/   /' "$tam/thong_tin.txt"
