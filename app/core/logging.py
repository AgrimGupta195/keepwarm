import logging
import sys

from app.core.config import get_settings

try:
    import structlog as _structlog
except ImportError:  # pragma: no cover - optional in minimal local env
    _structlog = None


class _ContextVarsShim:
    @staticmethod
    def clear_contextvars() -> None:
        return None

    @staticmethod
    def bind_contextvars(**kwargs: object) -> None:
        return None


def get_logger(name: str) -> object:
    if _structlog is not None:
        return _structlog.get_logger(name)
    return logging.getLogger(name)


def clear_contextvars() -> None:
    if _structlog is not None:
        _structlog.contextvars.clear_contextvars()


def bind_contextvars(**kwargs: object) -> None:
    if _structlog is not None:
        _structlog.contextvars.bind_contextvars(**kwargs)


def configure_logging() -> None:
    """Configure structured JSON logging with contextvars support."""
    settings = get_settings()
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    if _structlog is not None:
        _structlog.configure(
            processors=[
                _structlog.contextvars.merge_contextvars,
                _structlog.stdlib.add_log_level,
                _structlog.stdlib.add_logger_name,
                _structlog.processors.TimeStamper(fmt="iso", utc=True),
                _structlog.processors.StackInfoRenderer(),
                _structlog.processors.format_exc_info,
                _structlog.processors.JSONRenderer(),
            ],
            wrapper_class=_structlog.stdlib.BoundLogger,
            context_class=dict,
            logger_factory=_structlog.stdlib.LoggerFactory(),
            cache_logger_on_first_use=True,
        )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )
