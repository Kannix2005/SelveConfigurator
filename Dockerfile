ARG BUILD_FROM

# ---------- Frontend build stage ----------
# Built on the build machine: the output is the same for every architecture.
FROM --platform=$BUILDPLATFORM node:24-alpine AS frontend-builder
WORKDIR /app

# Install and cache deps first
COPY frontend-src/package*.json ./
RUN npm ci --no-audit --no-fund

# Build Quasar SPA
COPY frontend-src/ .
RUN npm run build


# ---------- Final runtime image ----------
FROM $BUILD_FROM

ARG BUILD_ARCH
ARG BUILD_VERSION

LABEL \
    io.hass.version="${BUILD_VERSION}" \
    io.hass.type="addon" \
    io.hass.arch="${BUILD_ARCH}"

# Python and the web framework, both from Alpine (prebuilt for every architecture)
RUN apk add --no-cache python3 py3-aiohttp

WORKDIR /app

# Application sources
COPY run.py run.sh config.yaml ./

# Built frontend bundle served by run.py
COPY --from=frontend-builder /app/dist/spa ./frontend

RUN chmod a+x /app/run.sh

CMD [ "/app/run.sh" ]
