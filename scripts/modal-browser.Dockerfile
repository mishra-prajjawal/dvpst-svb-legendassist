FROM mcr.microsoft.com/playwright:v1.65.2-noble@sha256:d25b33f3d4d72b7cdc149823ebe8ced8df5d9cd2ceb543cfc92e1bfac071d2e5
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /workspace/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --no-audit --no-fund \
    && npm install --prefix /opt/lighthouse --no-audit --no-fund lighthouse@13.7.0 \
    && ln -s /opt/lighthouse/node_modules/.bin/lighthouse /usr/local/bin/lighthouse
COPY apps/web/playwright.config.ts ./
COPY apps/web/tests ./tests
COPY scripts/verify-lighthouse.sh /workspace/scripts/
