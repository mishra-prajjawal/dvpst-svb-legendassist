FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f AS build
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /workspace/apps/web
COPY apps/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY contracts/client.d.ts /workspace/contracts/client.d.ts
COPY apps/web/app ./app
COPY apps/web/styles ./styles
COPY apps/web/public ./public
COPY apps/web/next.config.ts apps/web/proxy.ts apps/web/tsconfig.json ./
ARG NEXT_PUBLIC_API_BASE_URL
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL
RUN npm run build

FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build /workspace/apps/web/.next/standalone ./
COPY --from=build /workspace/apps/web/.next/static ./.next/static
COPY --from=build /workspace/apps/web/public ./public
USER node
CMD ["node", "server.js"]
