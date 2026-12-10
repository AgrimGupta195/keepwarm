"""initial schema with partitioned checks table and UUID primary keys

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    statements = [
        """
        CREATE TABLE users (
            id              VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            clerk_user_id   TEXT UNIQUE,
            email           TEXT NOT NULL,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """,
        """
        CREATE TABLE monitors (
            id                   VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            user_id              VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name                 TEXT NOT NULL,
            url                  TEXT NOT NULL,
            method               TEXT NOT NULL DEFAULT 'GET' CHECK (method IN ('GET','HEAD')),
            interval_seconds     INT NOT NULL CHECK (interval_seconds >= 60),
            timeout_seconds      INT NOT NULL DEFAULT 15 CHECK (timeout_seconds BETWEEN 1 AND 60),
            expected_status_min  INT NOT NULL DEFAULT 200,
            expected_status_max  INT NOT NULL DEFAULT 299,
            failure_threshold    INT NOT NULL DEFAULT 2,
            slow_threshold_ms    INT NOT NULL DEFAULT 3000,
            encrypted_headers    BYTEA,
            state                TEXT NOT NULL DEFAULT 'pending'
                                 CHECK (state IN ('pending','up','failing','down','paused')),
            consecutive_failures INT NOT NULL DEFAULT 0,
            next_check_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
            last_checked_at      TIMESTAMPTZ,
            public_slug          TEXT UNIQUE,
            created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """,
        "CREATE INDEX monitors_due_idx ON monitors (next_check_at) WHERE state <> 'paused'",
        "CREATE INDEX monitors_user_idx ON monitors (user_id)",
        """
        CREATE TABLE checks (
            id          VARCHAR(36) NOT NULL DEFAULT gen_random_uuid()::text,
            monitor_id  VARCHAR(36) NOT NULL,
            checked_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            ok          BOOLEAN NOT NULL,
            status_code INT,
            latency_ms  INT,
            is_slow     BOOLEAN NOT NULL DEFAULT false,
            error       TEXT,
            PRIMARY KEY (id, checked_at)
        ) PARTITION BY RANGE (checked_at)
        """,
        "CREATE INDEX checks_monitor_time_idx ON checks (monitor_id, checked_at DESC)",
        "CREATE TABLE checks_default PARTITION OF checks DEFAULT",
        """
        CREATE TABLE incidents (
            id          VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            monitor_id  VARCHAR(36) NOT NULL REFERENCES monitors(id) ON DELETE CASCADE,
            started_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            resolved_at TIMESTAMPTZ,
            cause       TEXT
        )
        """,
        """
        CREATE UNIQUE INDEX one_open_incident_per_monitor
            ON incidents (monitor_id) WHERE resolved_at IS NULL
        """,
        """
        CREATE TABLE alert_channels (
            id                VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            user_id           VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind              TEXT NOT NULL CHECK (kind IN ('telegram','email')),
            target            TEXT NOT NULL,
            verified          BOOLEAN NOT NULL DEFAULT false,
            verification_code TEXT
        )
        """,
        """
        CREATE TABLE monitor_alert_channels (
            monitor_id VARCHAR(36) REFERENCES monitors(id) ON DELETE CASCADE,
            channel_id VARCHAR(36) REFERENCES alert_channels(id) ON DELETE CASCADE,
            PRIMARY KEY (monitor_id, channel_id)
        )
        """,
        """
        CREATE TABLE notifications (
            id          VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            incident_id VARCHAR(36) REFERENCES incidents(id) ON DELETE CASCADE,
            channel_id  VARCHAR(36) NOT NULL REFERENCES alert_channels(id) ON DELETE CASCADE,
            event       TEXT NOT NULL CHECK (event IN ('down','recovered')),
            status      TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending','sent','failed')),
            attempts    INT NOT NULL DEFAULT 0,
            next_try_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            UNIQUE (incident_id, channel_id, event)
        )
        """,
        """
        CREATE TABLE api_keys (
            id         VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            user_id    VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            prefix     TEXT NOT NULL,
            key_hash   BYTEA NOT NULL UNIQUE,
            revoked_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """,
    ]
    for stmt in statements:
        op.execute(stmt)


def downgrade() -> None:
    for table in (
        "api_keys",
        "notifications",
        "monitor_alert_channels",
        "alert_channels",
        "incidents",
        "checks",
        "monitors",
        "users",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table}")
