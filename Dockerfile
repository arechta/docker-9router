# syntax=docker/dockerfile:1.7
# Build from patched decolua/9router source in ./repository (see scripts/sync-repository.sh).

ARG NODE_IMAGE=node:22.24.0-alpine
# Upstream ships no lockfile: only take packages published before this date.
ARG NPM_BEFORE=2026-12-23T00:00:00Z

FROM ${NODE_IMAGE} AS builder
ARG NPM_BEFORE
WORKDIR /app

RUN apk add --no-cache python3 make g++ linux-headers

COPY repository/package.json ./
RUN --mount=type=cache,target=/root/.npm npm install --before="${NPM_BEFORE}" \
        --fetch-retries=5 --fetch-retry-mintimeout=10000 --fetch-retry-maxtimeout=120000 --fetch-timeout=300000

COPY repository/ ./
ENV NEXT_TELEMETRY_DISABLED=1
RUN NODE_OPTIONS=--max-old-space-size=3072 npm run build

# Loaded at runtime by lazyRuntime.js; Next's file tracing leaves them out (upstream issue #5245).
RUN --mount=type=cache,target=/root/.npm \
    mkdir -p /opt/lazy-runtime && cd /opt/lazy-runtime \
    && npm init -y >/dev/null \
    && npm install --no-save --before="${NPM_BEFORE}" \
        --fetch-retries=5 --fetch-retry-mintimeout=10000 --fetch-retry-maxtimeout=120000 --fetch-timeout=300000 \
        wreq-js playwright-core

FROM ${NODE_IMAGE} AS runner
WORKDIR /app

LABEL org.opencontainers.image.title="9router-local"
LABEL org.opencontainers.image.description="9Router built from patched decolua/9router source"

ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV DATA_DIR=/app/data
ENV PORT=20128
ENV HOSTNAME=0.0.0.0

RUN apk add --no-cache curl bash ffmpeg

COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/custom-server.js ./custom-server.js
COPY --from=builder /app/open-sse ./open-sse
COPY --from=builder /app/src/mitm ./src/mitm
COPY --from=builder /app/node_modules/node-forge ./node_modules/node-forge
COPY --from=builder /app/node_modules/next ./node_modules/next
COPY --from=builder /app/node_modules/sql.js ./node_modules/sql.js
COPY --from=builder /app/node_modules/node-machine-id ./node_modules/node-machine-id
COPY --from=builder /opt/lazy-runtime/node_modules/. ./node_modules/

COPY --chmod=755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

EXPOSE 20128

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["node", "custom-server.js"]
