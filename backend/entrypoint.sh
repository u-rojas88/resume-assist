#!/usr/bin/env bash
set -euo pipefail

# Wait for DB
if [[ -n "${DATABASE_URL:-}" ]]; then
  python - <<PY
import os, time
import psycopg
url = os.environ.get("DATABASE_URL")
for i in range(30):
    try:
        with psycopg.connect(url, connect_timeout=2) as conn:
            pass
        print("DB ready")
        break
    except Exception as e:
        print("Waiting for DB...", e)
        time.sleep(1)
else:
    raise SystemExit("DB not reachable")
PY
fi

# Run migrations
python /app/migrations/run.py || true

# Start API
exec gunicorn app.main:app -b 0.0.0.0:5001 -w 2
