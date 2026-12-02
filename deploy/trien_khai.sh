#!/usr/bin/env bash
# =====================================================================
# trien_khai.sh — Job triển khai: chạy MỘT LẦN mỗi lần cài / nâng phiên bản, TRƯỚC khi bật api và worker.
# (Trong compose.yaml là dịch vụ "trien_khai"; api / worker chờ nó xong mới chạy.)
#
#   1. Database chưa có  → dựng từ đầu bằng db/install.sh (tự thêm --co-vector nếu máy chủ có pgvector).
#      Database đã có    → alembic upgrade head (không xoá gì).
#   2. Đặt mật khẩu dis_app từ biến môi trường (00_cum_role.sql chỉ có mật khẩu giữ chỗ).
#      dis_bi / dis_sao_luu: có mật khẩu thì đặt, không có thì tắt đăng nhập bằng mật khẩu.
#   3. Đăng ký gói mô hình chấm điểm (MO_HINH_DUNG_NGAY=1 để bật dùng — bước người quyết định của cổng
#      thăng cấp, mục 6.5 của báo cáo).
#
# Biến môi trường: PGHOST, PGPORT, PGUSER (superuser), PGPASSWORD — libpq tự đọc;
#   DB (tên database), MAT_KHAU_DIS_APP (bắt buộc, ≥ 16 ký tự, không phải chuỗi giữ chỗ);
#   tuỳ chọn: CO_DU_LIEU_MAU=1, MO_HINH_DUNG_NGAY=1, MAT_KHAU_DIS_BI, MAT_KHAU_DIS_SAO_LUU,
#   SANG_LOC_THU_MUC_MO_HINH.
# =====================================================================
set -euo pipefail

GOC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$GOC"
# Trong image, package sang_loc nằm ngay ở gốc; trong repo nó ở backend/.
[ -d sang_loc ] || export PYTHONPATH="$GOC/backend${PYTHONPATH:+:$PYTHONPATH}"
PYTHON="${PYTHON:-python3}"; [ -x "$GOC/.venv/bin/python" ] && PYTHON="$GOC/.venv/bin/python"
ALEMBIC="$(command -v alembic || echo "$GOC/.venv/bin/alembic")"
export PYTHON

: "${DB:?thiếu biến DB (tên database)}"
: "${MAT_KHAU_DIS_APP:?thiếu biến MAT_KHAU_DIS_APP}"
if ! [[ "$DB" =~ ^[a-z_][a-z0-9_]{0,62}$ ]]; then
  echo "Tên database không hợp lệ: $DB" >&2; exit 1
fi
if [ "${#MAT_KHAU_DIS_APP}" -lt 16 ] || [ "$MAT_KHAU_DIS_APP" = "doi_mat_khau_nay_khi_trien_khai" ]; then
  echo "MAT_KHAU_DIS_APP phải dài ít nhất 16 ký tự và không phải mật khẩu giữ chỗ" >&2; exit 1
fi

echo "== Chờ PostgreSQL"
for _ in $(seq 1 60); do pg_isready -q -d postgres && break; sleep 2; done
pg_isready -d postgres

PSQL=(psql -v ON_ERROR_STOP=1 -X -q)
da_co_db=$("${PSQL[@]}" -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = '$DB'")
if [ "$da_co_db" = 1 ] && "${PSQL[@]}" -d "$DB" -tAc "SELECT to_regclass('core.alembic_version')" | grep -q alembic_version; then
  echo "== Database $DB đã có (phiên bản $("${PSQL[@]}" -d "$DB" -tAc 'SELECT version_num FROM core.alembic_version')): nâng bằng migration"
  (DB="$DB" "$ALEMBIC" upgrade head)
elif [ "$da_co_db" = 1 ]; then
  echo "Database $DB đã có nhưng không có core.alembic_version — lần cài trước dở dang? Xử lý tay." >&2
  exit 1
else
  co=()
  if [ -n "$("${PSQL[@]}" -d postgres -tAc "SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")" ]; then
    co+=(--co-vector)
  fi
  [ "${CO_DU_LIEU_MAU:-0}" = 1 ] && co+=(--co-du-lieu-mau)
  echo "== Dựng database $DB từ đầu ${co[*]:-}"
  DB="$DB" ALEMBIC="$ALEMBIC" ./db/install.sh "${co[@]}"
fi

# Danh mục kỹ năng đã duyệt: install.sh đã nạp khi dựng mới; chạy lại ở mọi lần cập nhật để database cũ cũng
# nhận kỹ năng mới (chỉ thêm cái còn thiếu, không sửa cái quản trị viên đã đổi).
echo "== Danh mục kỹ năng"
"${PSQL[@]}" -d "$DB" -f db/du_lieu/tu_dien_ky_nang.sql

# Job này chạy ở MỖI lần bật stack (unit systemd của máy chủ), nên làm luôn việc định kỳ: máy chủ hay tắt, có thể tắt
# qua đầu tháng. Thiếu phân mảnh tháng thì nhật ký rơi vào phân mảnh mặc định và lần tạo phân mảnh tháng đó sau này
# sẽ lỗi — lỗi đó chỉ cảnh báo, không chặn hệ thống lên.
echo "== Phân mảnh nhật ký tháng này + 2 tháng tới; ẩn danh hồ sơ quá hạn lưu"
"${PSQL[@]}" -d "$DB" <<'SQL'
DO $$
BEGIN
  FOR n IN 0..2 LOOP
    BEGIN
      PERFORM audit.tao_phan_manh_thang((CURRENT_DATE + n * interval '1 month')::date);
    EXCEPTION WHEN OTHERS THEN
      RAISE WARNING 'Không tạo được phân mảnh nhật ký tháng +%: % — xử lý tay', n, SQLERRM;
    END;
  END LOOP;
END $$;
SQL
"${PSQL[@]}" -d "$DB" -tAc "SELECT format('   ẩn danh %s ứng viên, %s CV', so_ung_vien, so_cv) FROM core.an_danh_ho_so_het_han()"

echo "== Mật khẩu role đăng nhập"
"${PSQL[@]}" -d postgres -v mk="$MAT_KHAU_DIS_APP" <<'SQL'
ALTER ROLE dis_app PASSWORD :'mk';
SQL
for cap in "dis_bi:${MAT_KHAU_DIS_BI:-}" "dis_sao_luu:${MAT_KHAU_DIS_SAO_LUU:-}"; do
  role="${cap%%:*}"; mk="${cap#*:}"
  # psql chỉ thay biến :'mk' khi đọc lệnh từ stdin, không thay trong chuỗi -c.
  if [ -n "$mk" ]; then
    echo "ALTER ROLE :\"role\" PASSWORD :'mk';" | "${PSQL[@]}" -d postgres -v mk="$mk" -v role="$role"
  else
    # Không dùng thì không để mật khẩu giữ chỗ còn hiệu lực.
    echo "ALTER ROLE :\"role\" PASSWORD NULL;" | "${PSQL[@]}" -d postgres -v role="$role"
  fi
done

echo "== Gói mô hình chấm điểm"
MO_HINH="${SANG_LOC_THU_MUC_MO_HINH:-mo_hinh/cham-diem-v3}"
[ -d "$MO_HINH" ] || MO_HINH="backend/mo_hinh/cham-diem-v3"
export SANG_LOC_CSDL_QUAN_TRI_URL="postgresql+psycopg:///$DB"
if [ "${MO_HINH_DUNG_NGAY:-0}" = 1 ]; then
  "$PYTHON" -m sang_loc.quan_ly dang-ky-mo-hinh "$MO_HINH" --dung-ngay
else
  "$PYTHON" -m sang_loc.quan_ly dang-ky-mo-hinh "$MO_HINH"
fi

echo "== Xong: database $DB ở phiên bản $("${PSQL[@]}" -d "$DB" -tAc 'SELECT version_num FROM core.alembic_version')"
