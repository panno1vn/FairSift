# syntax=docker/dockerfile:1.7
# =====================================================================
# Bốn image từ một tệp (build context = gốc repo, xem compose.yaml):
#   api        — FastAPI, nhẹ (không torch, không mô hình)
#   worker     — dịch vụ AI: Tesseract (OCR tiếng Việt), e5 + LightGBM chạy tại chỗ trên CPU
#   trien_khai — job cài / nâng database và đăng ký gói mô hình (deploy/trien_khai.sh)
#   web        — Caddy: phục vụ giao diện React đã build, chuyển /api/* sang api, tự lo HTTPS
# Ba image Python chạy bằng người dùng không phải root (uid 10001).
# =====================================================================
ARG PYTHON_IMAGE=python:3.14-slim-trixie
ARG NODE_IMAGE=node:22.20-bookworm-slim
ARG CADDY_IMAGE=caddy:2.10-alpine

FROM ${PYTHON_IMAGE} AS goc
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN groupadd --system --gid 10001 sangloc \
 && useradd --system --uid 10001 --gid sangloc --home-dir /ung_dung --shell /usr/sbin/nologin sangloc \
 && mkdir -p /ung_dung /var/lib/sang_loc/tep /var/cache/sang_loc \
 && chown -R sangloc:sangloc /var/lib/sang_loc /var/cache/sang_loc
WORKDIR /ung_dung

# ------------------------------------------------------------------ api
FROM goc AS api
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/sang_loc ./sang_loc
USER sangloc
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/suc-khoe', timeout=3)"
# --proxy-headers: tin X-Forwarded-* từ reverse proxy (Caddy) đứng trước; cổng 8000 không mở ra ngoài.
CMD ["uvicorn", "sang_loc.api.ung_dung:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]

# --------------------------------------------------------------- worker
FROM goc AS worker
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-vie libgomp1 \
 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/requirements-worker.txt ./
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-worker.txt
# Trọng số e5 tải LÚC BUILD và nằm trong image; lúc chạy bật chế độ offline để thư viện không bao giờ
# gọi ra mạng (CLAUDE.md: không gọi dịch vụ AI bên ngoài lúc vận hành).
ENV HF_HOME=/opt/hf
ARG MO_HINH_E5=intfloat/multilingual-e5-base
RUN python -c "import sys; from sentence_transformers import SentenceTransformer; SentenceTransformer(sys.argv[1], device='cpu')" \
      "$MO_HINH_E5" \
 && chmod -R a+rX /opt/hf
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    SANG_LOC_THU_MUC_MO_HINH=/ung_dung/mo_hinh/cham-diem-v3 \
    SANG_LOC_TEP_NHIP=/var/cache/sang_loc/worker.nhip
COPY backend/mo_hinh ./mo_hinh
COPY backend/sang_loc ./sang_loc
USER sangloc
HEALTHCHECK --interval=60s --timeout=10s --start-period=180s \
  CMD python -m sang_loc.worker --kiem-tra-nhip
CMD ["python", "-m", "sang_loc.worker"]

# ----------------------------------------------------------- trien_khai
FROM worker AS trien_khai
USER root
# psql / pg_isready cho db/install.sh. Bản client của Debian có thể cũ hơn máy chủ một phiên bản —
# psql chỉ in cảnh báo, các tệp SQL của dự án chạy bình thường.
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client \
 && rm -rf /var/lib/apt/lists/*
COPY alembic.ini ./
COPY db ./db
COPY deploy/trien_khai.sh ./deploy/trien_khai.sh
USER sangloc
CMD ["bash", "deploy/trien_khai.sh"]

# ------------------------------------------------------------------ web
# Giao diện build trong image node rồi chỉ chép thư mục dist/ (tệp tĩnh) sang Caddy: image chạy không có
# Node, không có node_modules.
FROM ${NODE_IMAGE} AS giao_dien
WORKDIR /giao_dien
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM ${CADDY_IMAGE} AS web
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=giao_dien /giao_dien/dist /srv
