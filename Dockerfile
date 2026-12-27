# Giai đoạn 1: Build giao diện React/Vite
FROM node:22-slim AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Giai đoạn 2: Chạy FastAPI và phục vụ luôn frontend/dist
FROM python:3.12-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY api/requirements.txt ./api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt \
    && (python -c "import uvicorn" 2>/dev/null || pip install --no-cache-dir uvicorn)

COPY . .
COPY --from=frontend-builder /build/frontend/dist ./frontend/dist

CMD ["sh", "-c", "exec python -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-10000}"]