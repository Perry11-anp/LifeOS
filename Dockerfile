FROM node:22-bookworm-slim AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM caddy:2.10.2 AS gateway

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends tini tzdata \
    && rm -rf /var/lib/apt/lists/*
COPY --from=gateway /usr/bin/caddy /usr/local/bin/caddy
WORKDIR /app
COPY backend/ backend/
COPY deploy/ deploy/
COPY --from=frontend-build /build/dist/ frontend/dist/
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=Asia/Shanghai
EXPOSE 8080
ENTRYPOINT ["/usr/bin/tini", "--", "python", "-m", "deploy.web"]
