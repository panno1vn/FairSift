#!/usr/bin/env bash
# =====================================================================
# day_len_may_chu.sh — chép mã nguồn cần để chạy hệ thống lên máy chủ bằng rsync (repo chưa dùng git).
#
#   deploy/day_len_may_chu.sh                       # đích devbox:projects/sang-loc-cv
#   deploy/day_len_may_chu.sh may-khac thu/muc
#   SSH=/mnt/c/Windows/System32/OpenSSH/ssh.exe deploy/day_len_may_chu.sh   # dùng khoá SSH của Windows từ WSL
#
# DANH SÁCH TRẮNG như .dockerignore: chỉ chép đúng thứ compose cần để build + bộ dữ liệu trình diễn (CV hư cấu).
# data/ (CV thật, Nghị định 13/2023), .env, .venv, node_modules không bao giờ rời máy này. --delete chỉ xoá trong các
# đường dẫn được chép, nên .env và tệp tạo trên máy chủ không bị đụng tới.
# Chép xong, trên máy chủ: docker compose up -d --build  (trien_khai tự nâng database trước).
# =====================================================================
set -euo pipefail

GOC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MAY="${1:-devbox}"
THU_MUC="${2:-projects/sang-loc-cv}"
SSH="${SSH:-ssh}"

cd "$GOC"
NGUON=(
  compose.yaml alembic.ini .env.example .dockerignore
  db
  backend/requirements.txt backend/requirements-worker.txt backend/sang_loc backend/mo_hinh backend/README.md
  deploy
  frontend/package.json frontend/package-lock.json frontend/index.html frontend/tsconfig.json frontend/vite.config.ts
  frontend/src frontend/README.md
  tools/trinh_dien
  docs/huong-dan-trien-khai.md docs/huong-dan-su-dung.md
)

"$SSH" "$MAY" "mkdir -p '$THU_MUC'"
rsync -aR --delete --info=stats1 -e "$SSH" \
  --exclude='__pycache__/' --exclude='*.pyc' --exclude='.env' \
  "${NGUON[@]}" "$MAY:$THU_MUC/"
echo "Đã chép lên $MAY:$THU_MUC"
