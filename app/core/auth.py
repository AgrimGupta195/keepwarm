from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import API_KEY_PREFIX, hash_api_key
from app.db.models import ApiKey, User
from app.db.session import get_db


def create_access_token(*, user_id: str, email: str) -> str:
    """Create a signed HS256 JWT access token for a user."""
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "email": email,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def verify_access_token(token: str) -> dict[str, object]:
    """Verify an HS256 JWT access token."""
    settings = get_settings()
    try:
        claims: dict[str, object] = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc
    return claims


async def current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Authenticate via HS256 Bearer JWT or KeepWarm API key."""
    auth_header = request.headers.get("authorization", "")
    api_key_header = request.headers.get("x-api-key", "")

    raw_api_key: str | None = None
    if api_key_header:
        raw_api_key = api_key_header.strip()
    elif auth_header.startswith(f"Bearer {API_KEY_PREFIX}"):
        raw_api_key = auth_header.removeprefix("Bearer ").strip()

    if raw_api_key is not None:
        key_hash = hash_api_key(raw_key=raw_api_key)
        stmt = (
            select(User)
            .join(ApiKey, ApiKey.user_id == User.id)
            .where(ApiKey.key_hash == key_hash, ApiKey.revoked_at.is_(None))
        )
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=401, detail="Invalid or revoked API key")
        request.state.user_id = user.id
        return user

    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing token")

    token = auth_header.removeprefix("Bearer ").strip()
    claims = verify_access_token(token)
    user_id = str(claims["sub"])

    res = await db.execute(select(User).where(User.id == user_id))
    user = res.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")

    request.state.user_id = user.id
    return user
