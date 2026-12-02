# =====================================================================
# keo_sao_luu.ps1 — kéo các bản sao lưu (đã mã hoá) từ máy chủ về máy Windows này: bản thứ hai nằm NGOÀI máy chủ
# (máy chủ một ổ đĩa, không UPS — hỏng ổ là mất cả dữ liệu lẫn bản sao lưu nằm trên nó).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File keo_sao_luu.ps1 [-Dich E:\SaoLuu_devbox] [-May devbox]
#
# Dùng ssh.exe / scp.exe của Windows (khoá + alias "devbox" ở %USERPROFILE%\.ssh) và ghi thẳng ra ổ Windows — không đi
# qua WSL: rsync trong WSL kéo dữ liệu lớn qua ssh.exe bị lỗi "write failed 11" (ống nối Windows → WSL).
# Task Scheduler "SangLocCV - Keo sao luu" chạy 2 giờ một lần và lúc đăng nhập; máy chủ tắt thì thoát êm.
# Chỉ thêm tệp mới, không xoá theo máy chủ (bản đã kéo về còn nguyên dù máy chủ xoay vòng / bị xoá nhầm); giữ $Giu bản
# mới nhất. Nguồn trong dự án: deploy/keo_sao_luu.ps1 — chép sang %USERPROFILE%\.sang-loc-cv\ để Task Scheduler gọi.
# =====================================================================
param(
  [string]$Dich = "E:\SaoLuu_devbox",
  [string]$May = "devbox",
  [int]$Giu = 30
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Dich | Out-Null
$NhatKy = Join-Path $Dich "keo_sao_luu.log"
function Ghi($dong) { "$(Get-Date -Format s)  $dong" | Add-Content -Encoding UTF8 $NhatKy }

$ds = & ssh.exe -o ConnectTimeout=10 -o BatchMode=yes $May "ls -1 sao_luu/ 2>/dev/null | grep -E '^sang-loc-cv_.*[.]tar[.]gpg$' || true" 2>$null
if ($LASTEXITCODE -ne 0) { Ghi "không tới được $May (mã $LASTEXITCODE) — bỏ qua lần này"; exit 0 }

$moi = 0
foreach ($ten in @($ds)) {
  if (-not $ten) { continue }
  $tep = Join-Path $Dich $ten
  if (Test-Path $tep) { continue }
  & scp.exe -q -o BatchMode=yes "${May}:sao_luu/$ten" "$tep.dang-tai"
  if ($LASTEXITCODE -eq 0) { Move-Item -Force "$tep.dang-tai" $tep; $moi++ }
  else { Remove-Item -ErrorAction SilentlyContinue "$tep.dang-tai"; Ghi "LỖI khi kéo $ten (mã $LASTEXITCODE)" }
}
# Tên tệp có ngày giờ (sang-loc-cv_YYYY-MM-DD_HHMM) nên sắp theo tên là sắp theo thời gian.
Get-ChildItem $Dich -Filter "sang-loc-cv_*.tar.gpg" | Sort-Object Name -Descending | Select-Object -Skip $Giu |
  Remove-Item
$con = @(Get-ChildItem $Dich -Filter "sang-loc-cv_*.tar.gpg").Count
Ghi "kéo $moi bản mới — đang giữ $con bản"
