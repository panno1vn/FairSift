#!/usr/bin/env bash
# Vòng 4 (C3): gán nhãn H4 bằng qwen3:14b (chạy tiếp từ chỗ dừng) → huấn luyện vòng 4 → đo thiên lệch.
# Chạy hoàn toàn offline: Ollama tại chỗ + multilingual-e5-base đã có trong cache Hugging Face.
# Tắt máy giữa chừng không sao — chạy lại lệnh này, phần đã gán được giữ. Chưa gán đủ thì KHÔNG huấn luyện.
# Bước chấm (b8_vong4.py --cham) chỉ chạy MỘT lần, cố ý không nằm ở đây.
set -o pipefail
cd "$(dirname "$0")/../.."
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
.venv/bin/python tools/du_lieu_local/b8_vong4.py --gan-14b 2>&1 | grep -v RuntimeWarning | tee -a data/cv_that_v4.gan14b.log \
  || { echo "Chưa gán đủ H4 — chạy lại lệnh này sau."; exit 1; }
.venv/bin/python tools/du_lieu_local/b7_huan_luyen.py --vong4 2>&1 | grep -v "Warning\|warn\|Loading weights" \
  | tee data/thu_local/b7_huan_luyen.vong4.log | tail -25 || exit 1
.venv/bin/python tools/du_lieu_local/b7_thien_lech.py --vong4 2>&1 | grep -v "Warning\|warn" \
  | tee data/thu_local/b7_thien_lech.vong4.log | tail -12 || exit 1

# Xong hết thì trả giới hạn RAM của WSL về 8 GB (đã nâng tạm lên 12 GB cho qwen3:14b khỏi tràn swap).
# Có hiệu lực từ lần khởi động WSL sau (tắt máy, hoặc `wsl --shutdown` trong PowerShell).
BAK=/mnt/c/Users/Admin/.wslconfig.8gb.bak
if [ -f "$BAK" ]; then
  cp "$BAK" /mnt/c/Users/Admin/.wslconfig && rm "$BAK" \
    && echo "Đã trả .wslconfig về memory=8GB — khởi động lại máy (hoặc wsl --shutdown) để Windows lấy lại RAM."
fi
