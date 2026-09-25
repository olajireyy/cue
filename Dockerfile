FROM node:22-bookworm-slim AS frontend-build

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
ARG VITE_CUE_API_ORIGIN=
ENV VITE_CUE_API_ORIGIN=${VITE_CUE_API_ORIGIN}
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=300 \
    CUE_SERVE_FRONTEND=1 \
    CUE_DATA_DIR=/data \
    CUE_CHROMIUM_PATH=/usr/bin/chromium

WORKDIR /app
COPY requirements.txt ./
RUN apt-get -o Acquire::Retries=5 update \
    && apt-get install -y --no-install-recommends chromium \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --retries 10 --no-cache-dir -r requirements.txt

COPY . .
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist
RUN python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py cue_restore_whatsapp && gunicorn cue_web.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 120"]
