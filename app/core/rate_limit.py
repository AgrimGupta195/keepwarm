from collections.abc import Callable
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

try:
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.middleware import SlowAPIMiddleware
    from slowapi.util import get_remote_address
except ImportError:  # pragma: no cover
    Limiter = None  # type: ignore[assignment,misc]
    SlowAPIMiddleware = None  # type: ignore[assignment,misc]

    class RateLimitExceeded(Exception):  # type: ignore[no-redef]
        retry_after: int = 60

    def get_remote_address(request: Request) -> str:
        return request.client.host if request.client else "127.0.0.1"


def _rate_limit_key(request: Request) -> str:
    """Rate-limit by authenticated user if available, else client IP."""
    user_id = getattr(request.state, "user_id", None)
    if user_id is not None:
        return f"user:{user_id}"
    return get_remote_address(request)


class _NoopLimiter:
    def limit(
        self, *args: Any, **kwargs: Any
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            return func

        return decorator


limiter: Any = (
    Limiter(key_func=_rate_limit_key, default_limits=["120/minute"])
    if Limiter is not None
    else _NoopLimiter()
)


async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    retry_after = getattr(exc, "retry_after", 60)
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limited",
                "message": "Rate limit exceeded. Please retry later.",
            }
        },
        headers={"Retry-After": str(retry_after)},
    )
