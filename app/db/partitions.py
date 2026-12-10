from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


def _month_bounds(dt: datetime) -> tuple[datetime, datetime]:
    start = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    return start, end


async def ensure_checks_partitions(
    db: AsyncSession,
    reference: datetime | None = None,
    months_ahead: int = 1,
) -> list[str]:
    """Create monthly range partitions for `checks` if they do not exist."""
    now = reference or datetime.now(UTC)
    created: list[str] = []
    cursor = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    for _ in range(months_ahead + 1):
        start, end = _month_bounds(cursor)
        part_name = f"checks_{start:%Y_%m}"
        stmt = text(
            f"""
            CREATE TABLE IF NOT EXISTS {part_name}
            PARTITION OF checks
            FOR VALUES FROM ('{start.isoformat()}') TO ('{end.isoformat()}')
            """
        )
        await db.execute(stmt)
        created.append(part_name)
        cursor = end

    await db.commit()
    return created


async def drop_expired_checks_partitions(
    db: AsyncSession,
    retention_days: int = 30,
    reference: datetime | None = None,
) -> list[str]:
    """Drop monthly `checks_YYYY_MM` partitions whose entire month is older than retention."""
    now = reference or datetime.now(UTC)
    cutoff = now - timedelta(days=retention_days)

    rows = await db.execute(
        text(
            """
            SELECT c.relname
            FROM pg_inherits i
            JOIN pg_class c ON c.oid = i.inhrelid
            JOIN pg_class p ON p.oid = i.inhparent
            WHERE p.relname = 'checks'
              AND c.relname ~ '^checks_[0-9]{4}_[0-9]{2}$'
            """
        )
    )
    dropped: list[str] = []
    for (relname,) in rows.fetchall():
        _, year_s, month_s = relname.split("_")
        part_start = datetime(int(year_s), int(month_s), 1, tzinfo=UTC)
        _, part_end = _month_bounds(part_start)
        if part_end <= cutoff:
            await db.execute(text(f"DROP TABLE IF EXISTS {relname}"))
            dropped.append(relname)

    await db.commit()
    return dropped
