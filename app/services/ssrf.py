import ipaddress
import socket
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse, urlunparse

import httpx

from app.core.config import get_settings
from app.core.security import mask_url_query

ALLOWED_PORTS = {80, 443, 8080, 8443}
REDIRECT_STATUSES = {301, 302, 303, 307, 308}


@dataclass(frozen=True)
class ValidatedTarget:
    url: str
    scheme: str
    hostname: str
    port: int
    ips: list[str]
    request_target: str  # path + query


@dataclass(frozen=True)
class CheckOutcome:
    ok: bool
    status_code: int | None
    latency_ms: int
    is_slow: bool
    error: str | None = None


def _is_public_ip(raw_ip: str) -> bool:
    ip = ipaddress.ip_address(raw_ip)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return bool(ip.is_global)


def validate_target(url: str) -> ValidatedTarget:
    """Validate a user-supplied URL against SSRF rules and resolve public IPs."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("Unsupported URL")
    if p.username or p.password:
        raise ValueError("Credentials in URL not allowed")

    try:
        port = p.port or (443 if p.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("Invalid port") from exc

    if port not in ALLOWED_PORTS:
        raise ValueError("Port not allowed")

    try:
        infos = socket.getaddrinfo(p.hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"DNS resolution failed: {exc}") from exc

    ips: list[str] = []
    for info in infos:
        raw_ip = str(info[4][0])
        if not _is_public_ip(raw_ip):
            raise ValueError("Address not allowed")
        if raw_ip not in ips:
            ips.append(raw_ip)

    if not ips:
        raise ValueError("No routable IP addresses found")

    path = p.path or "/"
    request_target = f"{path}?{p.query}" if p.query else path
    return ValidatedTarget(
        url=url,
        scheme=p.scheme,
        hostname=p.hostname,
        port=port,
        ips=ips,
        request_target=request_target,
    )


def _format_ip_url(scheme: str, ip: str, port: int, request_target: str) -> str:
    host_part = f"[{ip}]" if ":" in ip else ip
    default_port = 443 if scheme == "https" else 80
    netloc = host_part if port == default_port else f"{host_part}:{port}"
    return urlunparse((scheme, netloc, "", "", "", "")) + request_target


def _host_header(hostname: str, scheme: str, port: int) -> str:
    default_port = 443 if scheme == "https" else 80
    return hostname if port == default_port else f"{hostname}:{port}"


async def safe_request(
    client: httpx.AsyncClient,
    *,
    url: str,
    method: str = "GET",
    timeout_seconds: int = 15,
    expected_status_min: int = 200,
    expected_status_max: int = 299,
    slow_threshold_ms: int = 3000,
    headers: dict[str, str] | None = None,
) -> CheckOutcome:
    """Perform an SSRF-safe HTTP check with DNS pinning, manual redirects, and byte limits."""
    settings = get_settings()
    effective_timeout = min(timeout_seconds, settings.global_request_timeout_seconds)
    current_url = url
    current_method = method.upper()
    start = time.perf_counter()

    try:
        for hop in range(settings.max_redirects + 1):
            target = validate_target(current_url)
            pinned_ip = target.ips[0]
            connect_url = _format_ip_url(
                target.scheme, pinned_ip, target.port, target.request_target
            )

            req_headers: dict[str, str] = {}
            if headers:
                req_headers.update(headers)
            req_headers["Host"] = _host_header(target.hostname, target.scheme, target.port)
            req_headers["User-Agent"] = settings.user_agent

            extensions = (
                {"sni_hostname": target.hostname} if target.scheme == "https" else {}
            )

            async with client.stream(
                current_method,
                connect_url,
                headers=req_headers,
                timeout=effective_timeout,
                extensions=extensions,
            ) as response:
                # Read at most max_response_bytes then close
                read_bytes = 0
                async for chunk in response.aiter_bytes():
                    read_bytes += len(chunk)
                    if read_bytes >= settings.max_response_bytes:
                        break

                status = response.status_code
                if status in REDIRECT_STATUSES and "location" in response.headers:
                    if hop >= settings.max_redirects:
                        elapsed_ms = int((time.perf_counter() - start) * 1000)
                        return CheckOutcome(
                            ok=False,
                            status_code=status,
                            latency_ms=elapsed_ms,
                            is_slow=False,
                            error="Too many redirects",
                        )
                    next_url = urljoin(current_url, response.headers["location"])
                    if status == 303:
                        current_method = "GET"
                    current_url = next_url
                    continue

                elapsed_ms = int((time.perf_counter() - start) * 1000)
                ok = expected_status_min <= status <= expected_status_max
                is_slow = ok and elapsed_ms > slow_threshold_ms
                error = None if ok else f"Unexpected status {status}"
                return CheckOutcome(
                    ok=ok,
                    status_code=status,
                    latency_ms=elapsed_ms,
                    is_slow=is_slow,
                    error=error,
                )

    except ValueError as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return CheckOutcome(
            ok=False,
            status_code=None,
            latency_ms=elapsed_ms,
            is_slow=False,
            error=f"Blocked target ({mask_url_query(current_url)}): {exc}",
        )
    except httpx.TimeoutException:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return CheckOutcome(
            ok=False,
            status_code=None,
            latency_ms=elapsed_ms,
            is_slow=False,
            error="Request timed out",
        )
    except httpx.HTTPError as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return CheckOutcome(
            ok=False,
            status_code=None,
            latency_ms=elapsed_ms,
            is_slow=False,
            error=f"HTTP error: {type(exc).__name__}",
        )
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return CheckOutcome(
            ok=False,
            status_code=None,
            latency_ms=elapsed_ms,
            is_slow=False,
            error=f"Unexpected error: {type(exc).__name__}",
        )

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return CheckOutcome(
        ok=False,
        status_code=None,
        latency_ms=elapsed_ms,
        is_slow=False,
        error="Too many redirects",
    )
