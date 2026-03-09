# ========= 前端构建阶段 =========
FROM node:20-alpine AS frontend-builder

WORKDIR /web
COPY ocr-fronted/package*.json ./
RUN npm ci
COPY ocr-fronted/ ./
RUN npm run build

# ========= 后端运行阶段 =========
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 使用国内源并增加重试/超时，避免 apt 卡顿
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g; s|security.debian.org|mirrors.tuna.tsinghua.edu.cn|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update -o Acquire::Retries=5 -o Acquire::http::Timeout=30 \
    && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

# 先安装 Python 依赖，利用 Docker 层缓存
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝后端代码
COPY main.py ./
COPY ocr_service.py ./
COPY models ./models

# 拷贝前端构建产物到后端约定目录
COPY --from=frontend-builder /web/dist ./ocr-fronted/dist

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
