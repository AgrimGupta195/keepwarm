# KeepWarm

Uptime monitor and keep-alive service built with **Python**, **FastAPI**, **PostgreSQL 16**, **SQLAlchemy 2.0 (async)**, **Alembic**, and **Clerk**.

## Architecture

```
Browser / API Client
        |
        v  HTTPS (Caddy)
+---------------+       +----------------+
| FastAPI API   |<----->| PostgreSQL 16  |
+---------------+       +----------------+
                              ^    ^
+---------------+   claims    |    |
| Worker        |-------------+    |
| (Scheduler)   |   results        |
+---------------+                  |
        |                          |
   HTTP checks (SSRF-safe)         |
        v                          |
  User apps                        |
                                   |
+---------------+   outbox rows    |
| Notifier      |------------------+
+---------------+
        |
        v
  Telegram / Email
```

Three processes share one codebase:
- `api`: `uvicorn app.main:app`
- `worker`: `python -m app.worker.main`
- `notifier`: `python -m app.worker.notifier`

## Quickstart

1. Copy `.env.example` to `.env` and fill in `FERNET_KEY`, `CLERK_JWKS_URL`, and notification tokens:
   ```bash
   cp .env.example .env
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
2. Start all services:
   ```bash
   docker compose up --build
   ```
3. Check liveness:
   ```bash
   curl http://localhost:8000/healthz
   ```

## Key Design Decisions

- **`FOR UPDATE SKIP LOCKED` scheduling**: Multiple workers claim non-overlapping batches of due monitors without an external broker, advancing `next_check_at` at claim time.
- **Transactional Outbox + DB constraints**: `checks`, `monitors`, `incidents`, and `notifications` are updated in one transaction. `one_open_incident_per_monitor` and `UNIQUE (incident_id, channel_id, event)` prevent duplicate incidents and duplicate alerts.
- **SSRF Protection**: `app/services/ssrf.py` validates scheme/port/DNS at creation and check time, rejects non-global IPs (including IPv4-mapped IPv6), pins connections to the validated IP with `Host` + TLS SNI, and validates every redirect hop manually (max 3).
- **Partitioned `checks` table**: Range-partitioned by `checked_at` (monthly) with helper functions in `app/db/partitions.py` for ahead-of-time creation and instant retention drops.

## Development & Tests

```bash
ruff check .
mypy app
pytest -v
```
