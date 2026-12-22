# The integrations service. Build from the repository's root:
#   podman build -t integrations .
# It holds no credentials: a person's token comes with each request.
FROM node:22-slim AS docs
WORKDIR /build/clients/js
COPY clients/js/package.json clients/js/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY openapi/ /build/openapi/
RUN npm run --silent docs

FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=8080 INTEGRATIONS_DOCS_DIR=/app/docs
WORKDIR /app
# Staging (deploy.yml) installs the checkout's own source. Live (deploy-live.yml) gives
# PACKAGE, pubint==X, and PACKAGE_SHA256, the released wheel's hash, and installs that
# wheel from PyPI by its hash instead: the artefact the release published.
ARG PACKAGE=""
ARG PACKAGE_SHA256=""
COPY service-requirements.lock pyproject.toml README.md LICENSE /tmp/build/
COPY src/ /tmp/build/src/
RUN pip install --require-hashes -r /tmp/build/service-requirements.lock \
    && if [ -n "$PACKAGE" ]; then \
         printf '%s --hash=sha256:%s\n' "$PACKAGE" "$PACKAGE_SHA256" > /tmp/build/package.txt \
         && pip install --no-deps --require-hashes -r /tmp/build/package.txt; \
       else pip install --no-deps /tmp/build; fi \
    && rm -rf /tmp/build
COPY --from=docs /build/clients/js/docs-site/ docs/
RUN useradd --create-home --uid 1000 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn integrations.service.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --no-server-header"]
