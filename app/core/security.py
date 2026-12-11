import hashlib
import hmac
import json
import secrets
from urllib.parse import urlparse, urlunparse

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import get_settings

API_KEY_PREFIX = "kw_"


def _get_multi_fernet() -> MultiFernet:
    settings = get_settings()
    keys: list[bytes] = []
    if settings.fernet_key:
        keys.append(settings.fernet_key.encode("utf-8"))
    for old in settings.fernet_old_keys:
        keys.append(old.encode("utf-8"))
    if not keys:
        raise RuntimeError("FERNET_KEY must be configured to encrypt/decrypt headers")
    return MultiFernet([Fernet(k) for k in keys])


def encrypt_headers(headers: dict[str, str] | None) -> bytes | None:
    """Encrypt custom headers dictionary using MultiFernet."""
    if not headers:
        return None
    payload = json.dumps(headers, separators=(",", ":")).encode("utf-8")
    settings = get_settings()
    if len(payload) > settings.max_custom_headers_bytes:
        raise ValueError(
            f"Custom headers exceed maximum size of {settings.max_custom_headers_bytes} bytes"
        )
    return _get_multi_fernet().encrypt(payload)


def decrypt_headers(token: bytes | None) -> dict[str, str]:
    """Decrypt custom headers bytes back into a dictionary."""
    if not token:
        return {}
    try:
        raw = _get_multi_fernet().decrypt(token)
        data = json.loads(raw.decode("utf-8"))
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except (InvalidToken, json.JSONDecodeError) as exc:
        raise ValueError("Failed to decrypt custom headers") from exc
    return {}


def generate_api_key() -> tuple[str, str, bytes]:
    """Generate a new API key returning (raw_key, short_prefix, sha256_hash)."""
    token = secrets.token_urlsafe(32)
    raw_key = f"{API_KEY_PREFIX}{token}"
    prefix = raw_key[:11]
    key_hash = hash_api_key(raw_key)
    return raw_key, prefix, key_hash


def hash_api_key(raw_key: str) -> bytes:
    """Compute SHA-256 digest of an API key."""
    return hashlib.sha256(raw_key.encode("utf-8")).digest()


def mask_url_query(url: str) -> str:
    """Strip query string and fragment from a URL before logging."""
    parsed = urlparse(url)
    masked_query = "REDACTED" if parsed.query else ""
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, masked_query, ""))


def hash_password(password: str) -> str:
    """Hash a password using scrypt with a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored scrypt hash."""
    try:
        algo, salt_hex, digest_hex = stored_hash.split("$", 2)
        if algo != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False
