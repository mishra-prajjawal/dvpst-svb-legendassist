FROM node:24-slim AS deps
WORKDIR /app
COPY web/package*.json web/.npmrc ./
RUN npm ci --no-audit --no-fund
FROM deps AS builder
COPY web/ .
RUN ./node_modules/.bin/svelte-kit sync && npm run build
FROM node:24-slim
WORKDIR /app
COPY --from=deps /app/node_modules/openai node_modules/openai
ENV AI_LEDGER_DIR=/tmp
COPY --from=builder /app/build build
COPY web/package.json web/start.mjs .
COPY docs docs
ENV NODE_ENV=production PORT=8000 HOST=0.0.0.0 DEMO_ONLY=true BODY_SIZE_LIMIT=6M NODE_OPTIONS=--max-old-space-size=256
USER node
EXPOSE 8000
CMD ["node","start.mjs"]
