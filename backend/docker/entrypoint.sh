#!/bin/sh
# Container entrypoint. Usage: entrypoint.sh api|worker|migrate|seed
set -eu
role="${1:-api}"
case "$role" in
  api)
    # Migrations run on start; a Postgres advisory lock makes concurrent replicas safe.
    python -m app.cli migrate
    # Local/demo convenience: load reference data (idempotent). Keep false in production and run `seed` once.
    if [ "${SEED_ON_START:-false}" = "true" ]; then python -m app.cli seed >/dev/null && echo "seed: ok"; fi
    exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers \
      --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-127.0.0.1}" --timeout-graceful-shutdown 20
    ;;
  worker)
    # SIGTERM triggers Celery's warm shutdown: finish the current task, then exit (acks_late re-queues on crash).
    exec celery -A app.workers.celery_app worker --loglevel="${LOG_LEVEL:-INFO}" \
      --concurrency="${WORKER_CONCURRENCY:-2}" --without-gossip --without-mingle
    ;;
  migrate) exec python -m app.cli migrate ;;
  seed) exec python -m app.cli seed ;;
  *) exec "$@" ;;
esac
