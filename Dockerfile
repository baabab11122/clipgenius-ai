# ClipGenius AI — één container met studio en verwerker.
# Bouwt de Next.js-studio en draait die samen met de FastAPI/FFmpeg-backend.

# ---------- studio bouwen ----------
FROM node:24-bookworm-slim AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- app draaien ----------
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ffmpeg \
      fonts-dejavu-core \
      ca-certificates \
      libstdc++6 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/
COPY assets/ assets/

# De gebouwde studio en de Node-runtime uit de bouwlaag.
COPY --from=web /usr/local/bin/node /usr/local/bin/node
COPY --from=web /app/frontend/package.json /app/frontend/package.json
COPY --from=web /app/frontend/next.config.mjs /app/frontend/next.config.mjs
COPY --from=web /app/frontend/node_modules /app/frontend/node_modules
COPY --from=web /app/frontend/.next /app/frontend/.next
COPY --from=web /app/frontend/public /app/frontend/public

COPY docker/start.sh /usr/local/bin/clipgenius-start
RUN chmod +x /usr/local/bin/clipgenius-start

ENV STORAGE_DIR=/data
EXPOSE 3000

CMD ["clipgenius-start"]
