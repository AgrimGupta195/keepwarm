from typing import Any

try:
    from prometheus_client import Counter, Gauge, Histogram
except ImportError:  # pragma: no cover

    class _NoopMetric:
        def labels(self, *args: Any, **kwargs: Any) -> "_NoopMetric":
            return self

        def inc(self, amount: float = 1) -> None:
            return None

        def set(self, value: float) -> None:
            return None

        def observe(self, value: float) -> None:
            return None

    def Counter(*args: Any, **kwargs: Any) -> Any:  # type: ignore[no-redef]
        return _NoopMetric()

    def Gauge(*args: Any, **kwargs: Any) -> Any:  # type: ignore[no-redef]
        return _NoopMetric()

    def Histogram(*args: Any, **kwargs: Any) -> Any:  # type: ignore[no-redef]
        return _NoopMetric()


checks_total = Counter(
    "keepwarm_checks_total",
    "Total HTTP checks executed",
    ["outcome"],
)

check_duration_seconds = Histogram(
    "keepwarm_check_duration_seconds",
    "Duration of HTTP checks in seconds",
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0),
)

worker_queue_lag_seconds = Gauge(
    "keepwarm_worker_queue_lag_seconds",
    "Age in seconds of the oldest due monitor",
)

notifications_sent_total = Counter(
    "keepwarm_notifications_sent_total",
    "Total notifications sent",
    ["kind", "event"],
)

notifications_failed_total = Counter(
    "keepwarm_notifications_failed_total",
    "Total notification delivery failures",
    ["kind"],
)

db_pool_checked_out = Gauge(
    "keepwarm_db_pool_checked_out",
    "Number of checked-out DB connections",
)
