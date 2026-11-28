# syntax=docker/dockerfile:1.7
# Build context: repository root (needs ../data). docker build -f backend/Dockerfile .
FROM python:3.11-slim AS builder
ARG INSTALL_ML=false
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PIP_NO_CACHE_DIR=1
# Optional: trust an extra CA when building behind a TLS-intercepting corporate proxy:
#   docker build --secret id=extra_ca,src=/path/to/ca.crt -f backend/Dockerfile .
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then cp /run/secrets/extra_ca /usr/local/share/ca-certificates/extra.crt \
    && update-ca-certificates >/dev/null; fi
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt PIP_CERT=/etc/ssl/certs/ca-certificates.crt UV_NATIVE_TLS=1
RUN pip install --no-cache-dir uv==0.11.32
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --frozen --no-dev --no-install-project --extra s3 --python /usr/local/bin/python3.11 \
    $( [ "$INSTALL_ML" = "true" ] && echo "--extra ml" )
COPY backend/ ./
RUN uv sync --frozen --no-dev --extra s3 --python /usr/local/bin/python3.11 $( [ "$INSTALL_ML" = "true" ] && echo "--extra ml" )

FROM python:3.11-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH" \
    DATA_DIR=/app/data STORAGE_DIR=/var/lib/skillmate/uploads
RUN groupadd --system --gid 10001 app && useradd --system --uid 10001 --gid app --home /app app \
    && mkdir -p /var/lib/skillmate/uploads && chown -R app:app /var/lib/skillmate
WORKDIR /app
COPY --from=builder --chown=app:app /app /app
COPY --chown=app:app data /app/data
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["api"]
