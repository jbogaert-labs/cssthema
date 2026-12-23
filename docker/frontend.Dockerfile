# syntax=docker/dockerfile:1.7
# Bouwt de React-SPA en levert een nginx-image met statics + routering (docs/02 § 1.1).

FROM node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400 AS build
RUN corepack enable
WORKDIR /src
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN --mount=type=cache,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

# nginx >= 1.27.3 is nodig voor `server api:8000 resolve` in de upstream.
FROM nginx:1.31-alpine@sha256:25a0ee122bb000ec1286aa01f6dd34c8e01fb1a2c730e723398c513093cdc2c8 AS web
# Security fixes from Alpine that the nginx base image does not carry yet (e.g. busybox).
RUN apk upgrade --no-cache \
    && rm /etc/nginx/conf.d/default.conf
COPY docker/nginx/nginx.conf /etc/nginx/nginx.conf
COPY docker/nginx/conf.d/ /etc/nginx/conf.d/
COPY docker/nginx/snippets/ /etc/nginx/snippets/
COPY --chmod=0755 docker/nginx/entrypoint/ /docker-entrypoint.d/
COPY --from=build /src/dist /usr/share/nginx/html
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD wget -qO- http://127.0.0.1/nginx-health || exit 1
