# syntax=docker/dockerfile:1.7
# Non-root multi-stage Node 22 Next.js standalone Cloud Run Dockerfile for marketing-intel-web

FROM node:22-slim AS deps
WORKDIR /app
COPY package.json package-lock.json* ./
RUN if [ -f package-lock.json ]; then \
      npm ci --registry=https://registry.npmjs.org --no-audit --no-fund; \
    else \
      npm install --registry=https://registry.npmjs.org --no-audit --no-fund; \
    fi

FROM node:22-slim AS builder
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN mkdir -p /app/public && npm run build

FROM node:22-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000

RUN groupadd --gid 10001 --system nextjs \
    && useradd --uid 10001 --gid 10001 --system --home-dir /app --shell /sbin/nologin nextjs

COPY --from=builder --chown=10001:10001 /app/public ./public
COPY --from=builder --chown=10001:10001 /app/.next/standalone ./
COPY --from=builder --chown=10001:10001 /app/.next/static ./.next/static

USER 10001:10001
EXPOSE 3000

CMD ["node", "server.js"]
