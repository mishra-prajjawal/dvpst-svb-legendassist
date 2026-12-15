# Step 1: Build Frontend Assets (Tailwind CSS)
FROM node:20-slim AS frontend-builder
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci
COPY tailwind.config.js ./
COPY src/ ./src/
RUN npm run build:css

# Step 2: Build Python Runtime
FROM python:3.12-slim
WORKDIR /app

# Install system dependencies for compilation (mysqlclient, psycopg2-binary, Pillow)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    default-libmysqlclient-dev \
    libpq-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy built app and CSS compiled from the builder stage
COPY --from=frontend-builder /app/src/ ./src/
COPY docs/ ./docs/

# Collect static files for WhiteNoise production serving
ENV DJANGO_SETTINGS_MODULE=foodconnect.build
RUN python src/manage.py collectstatic --noinput
ENV DJANGO_SETTINGS_MODULE=foodconnect.settings

# Expose server port
EXPOSE 8000

# Set environment defaults
ENV PYTHONUNBUFFERED=1
ENV PORT=8000
ENV FOODCONNECT_PRODUCTION=true
CMD ["sh", "-c", "python src/manage.py migrate --noinput && exec uvicorn foodconnect.asgi:application --app-dir src --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
