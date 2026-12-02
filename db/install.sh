#!/usr/bin/env bash
# =====================================================================
# install.sh — Dựng cơ sở dữ liệu từ đầu
#
#   ./db/install.sh                      # dùng mặc định
#   PGUSER=postgres DB=sang_loc_cv ./db/install.sh
#   ./db/install.sh --co-du-lieu-mau     # nạp thêm dữ liệu mẫu
#   ./db/install.sh --lam-lai            # xoá và dựng lại (chỉ dùng khi thử)
#
# Script chạy các tệp trong db/sql/ — đó là tệp SINH RA từ db/models/ và
# db/ddl/ bằng tools/build_sql.py. Muốn đổi lược đồ thì sửa ở đó rồi sinh lại,
# đừng sửa db/sql/.
# =====================================================================
set -euo pipefail

THU_MUC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GOC="$(cd "$THU_MUC/.." && pwd)"
SQL="$THU_MUC/sql"
DB="${DB:-sang_loc_cv}"
PSQL=(psql -v ON_ERROR_STOP=1 -q)
PYTHON="${PYTHON:-$GOC/.venv/bin/python}"
[ -x "$PYTHON" ] || PYTHON=python3

CO_DU_LIEU_MAU=0
LAM_LAI=0
CO_VECTOR=0
for tham_so in "$@"; do
  case "$tham_so" in
    --co-du-lieu-mau) CO_DU_LIEU_MAU=1 ;;
    --lam-lai)        LAM_LAI=1 ;;
    --co-vector)      CO_VECTOR=1 ;;
    *) echo "Tham số không hiểu: $tham_so" >&2; exit 1 ;;
  esac
done

if [ ! -d "$SQL" ]; then
  echo "Chưa có $SQL. Chạy trước:  python3 tools/build_sql.py" >&2
  exit 1
fi

chay() { echo "  -> $1"; "${PSQL[@]}" -d "$2" -f "$SQL/$1"; }

echo "== 1. Tạo role ở mức cụm"
"${PSQL[@]}" -d postgres -f "$SQL/00_cum_role.sql"

if [ "$LAM_LAI" = 1 ]; then
  echo "== Xoá database cũ $DB"
  "${PSQL[@]}" -d postgres -c "DROP DATABASE IF EXISTS $DB WITH (FORCE)"
fi

echo "== 2. Tạo database $DB"
if ! "${PSQL[@]}" -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$DB'" | grep -q 1; then
  "${PSQL[@]}" -d postgres -v ten_db="$DB" -f "$SQL/01_tao_database.sql"
else
  echo "  (database đã có, bỏ qua)"
fi

echo "== 3. Extension và schema"
chay 02_schema_extension.sql "$DB"

echo "== 4. Cấu trúc bảng (chạy bằng dis_owner)"
for tep in 03_kieu_du_lieu 04_core_rbac 05_danh_muc 06_ho_so_cv \
           07_tuyen_dung 08_phong_van 09_audit 10_ham_trigger 11_view; do
  echo "  -> $tep.sql"
  "${PSQL[@]}" -d "$DB" -c "SET ROLE dis_owner" -f "$SQL/$tep.sql"
done

echo "== 5. Phân quyền và RLS"
chay 12_phan_quyen.sql "$DB"
chay 13_rls.sql "$DB"

if [ "$CO_VECTOR" = 1 ]; then
  echo "== 6. pgvector"
  chay 15_pgvector_tuy_chon.sql "$DB"
fi

echo "== 7. Dữ liệu khởi tạo (db/seed.py, dùng model SQLAlchemy)"
if [ "$CO_DU_LIEU_MAU" = 1 ]; then
  DB="$DB" "$PYTHON" "$THU_MUC/seed.py" --co-du-lieu-mau
else
  DB="$DB" "$PYTHON" "$THU_MUC/seed.py"
fi

echo "== 7b. Danh mục kỹ năng đã duyệt (db/du_lieu/tu_dien_ky_nang.sql)"
"${PSQL[@]}" -d "$DB" -f "$THU_MUC/du_lieu/tu_dien_ky_nang.sql"

echo "== 8. Đánh mốc Alembic"
# Lược đồ vừa dựng bằng db/sql/ đã tương đương revision 0001, nên chỉ ghi dấu
# chứ không chạy migration. Không có bước này thì lần `alembic upgrade head`
# đầu tiên sẽ báo "Target database is not up to date" và dựng lại từ đầu.
ALEMBIC="${ALEMBIC:-$GOC/.venv/bin/alembic}"
# Trong container không có .venv: dùng alembic cài sẵn trong PATH.
[ -x "$ALEMBIC" ] || ALEMBIC="$(command -v alembic || true)"
if [ -n "$ALEMBIC" ] && [ -x "$ALEMBIC" ]; then
  (cd "$GOC" && DB="$DB" "$ALEMBIC" stamp head 2>&1 | sed 's/^/  /')
else
  echo "  (chưa có .venv/bin/alembic, bỏ qua — chạy tay: DB=$DB alembic stamp head)"
fi

echo
echo "Xong. Kiểm thử phân quyền:"
echo "  psql -d $DB -f db/tests/kiem_thu_rls.sql"
