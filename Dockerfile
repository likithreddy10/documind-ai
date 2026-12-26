FROM node:22-bookworm-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
ENV NEXT_PUBLIC_API_URL=same-origin API_PROXY_URL=http://127.0.0.1:8000
RUN npm run build && npm prune --omit=dev

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 libglib2.0-0 libstdc++6 tesseract-ocr gosu ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home appuser
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app/ ./backend/app/
COPY deploy/start_render.py deploy/start_render.sh ./deploy/
COPY --from=frontend-build /usr/local/bin/node /usr/local/bin/node
COPY --from=frontend-build /app/frontend/node_modules ./frontend/node_modules
COPY --from=frontend-build /app/frontend/.next-documind ./frontend/.next-documind
COPY --from=frontend-build /app/frontend/package.json /app/frontend/next.config.mjs ./frontend/
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 \
    NEXT_PUBLIC_API_URL=same-origin API_PROXY_URL=http://127.0.0.1:8000 \
    ENVIRONMENT=production COOKIE_SECURE=true \
    DATABASE_URL=sqlite:////var/data/documind.db UPLOAD_DIR=/var/data/uploads \
    EMBEDDING_CACHE_DIR=/var/data/model-cache OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
EXPOSE 10000
CMD ["sh", "/app/deploy/start_render.sh"]
