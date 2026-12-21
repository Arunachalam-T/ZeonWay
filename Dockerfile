FROM node:24-bookworm-slim AS ui
WORKDIR /ui
ENV NEXT_TELEMETRY_DISABLED=1 ZEON_STATIC_EXPORT=1 NEXT_PUBLIC_API_URL=same-origin
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/next.config.ts frontend/tsconfig.json frontend/postcss.config.mjs frontend/tailwind.config.ts ./
COPY frontend/src/ ./src/
COPY frontend/public/ ./public/
# Optional, public, domain-restricted SDK token only.
ARG NEXT_PUBLIC_MAPPLS_WEB_ACCESS_TOKEN
RUN npm run build

FROM python:3.13-slim
ARG ZEONWAY_REVISION=local
LABEL org.opencontainers.image.revision=$ZEONWAY_REVISION
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ZEONWAY_MODE=live PORT=10000
ENV ZEONWAY_REVISION=$ZEONWAY_REVISION
WORKDIR /srv
COPY backend_python/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend_python/main.py backend_python/auth.py backend_python/shared_sessions.py backend_python/account_flows.py backend_python/bookmarks.py backend_python/hosted.py backend_python/ocm.py backend_python/providers.py backend_python/solver.py backend_python/operator_stations.json ./
COPY backend_python/india.json ./ocm_catalog.json
COPY --from=ui /ui/out ./web
USER 10001:10001
EXPOSE 10000
CMD ["sh","-c","exec python -m uvicorn hosted:create_app --factory --host 0.0.0.0 --port \"$PORT\" --workers 1 --no-proxy-headers --no-access-log"]
