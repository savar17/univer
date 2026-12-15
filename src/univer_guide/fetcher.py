"""Polite HTTP fetching with explicit failure categorization and safety guards."""

from __future__ import annotations

import time
from dataclasses import dataclass

import requests

DEFAULT_USER_AGENT = (
    "RNU-Fergana-StudentSupportGuide-Monitor/1.0 "
    "(academic-research; +https://github.com/savar17/univer)"
)
MAX_BODY_BYTES = 2 * 1024 * 1024  # katta pdf yoki rasm yuklanib ketmasligi uchun 2MB limit


@dataclass
class FetchResult:
    """Outcome of fetching a single public official source URL."""

    url: str
    ok: bool
    status_code: int | None
    html: str | None
    error_type: str | None
    error_message: str | None
    latency_ms: float
    content_type: str | None = None


def fetch_page(
    url: str,
    timeout_seconds: float = 15.0,
    session: requests.Session | None = None,
) -> FetchResult:
    """Fetch an HTML page politely and categorize HTTP, network, or payload failures."""
    # .uz saytlar ba'zan sekin ochiladi, shunga default timeout 15s
    client = session or requests.Session()
    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "uz,en;q=0.9,ru;q=0.8",
    }

    start = time.perf_counter()
    try:
        response = client.get(url, headers=headers, timeout=timeout_seconds, allow_redirects=True)
    except requests.exceptions.Timeout as exc:
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        return FetchResult(
            url=url,
            ok=False,
            status_code=None,
            html=None,
            error_type="timeout",
            error_message=str(exc),
            latency_ms=elapsed,
        )
    except requests.exceptions.RequestException as exc:
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        return FetchResult(
            url=url,
            ok=False,
            status_code=None,
            html=None,
            error_type="connection_error",
            error_message=str(exc),
            latency_ms=elapsed,
        )

    elapsed = round((time.perf_counter() - start) * 1000, 2)
    status = response.status_code
    ctype = (response.headers.get("Content-Type") or "").lower()

    if status == 404:
        return FetchResult(
            url=url,
            ok=False,
            status_code=status,
            html=None,
            error_type="http_404",
            error_message="HTTP 404 Not Found",
            latency_ms=elapsed,
            content_type=ctype,
        )
    if 400 <= status < 500:
        return FetchResult(
            url=url,
            ok=False,
            status_code=status,
            html=None,
            error_type="http_4xx",
            error_message=f"HTTP {status} Client Error",
            latency_ms=elapsed,
            content_type=ctype,
        )
    if status >= 500:
        return FetchResult(
            url=url,
            ok=False,
            status_code=status,
            html=None,
            error_type="http_5xx",
            error_message=f"HTTP {status} Server Error",
            latency_ms=elapsed,
            content_type=ctype,
        )

    raw_bytes = response.content or b""
    if len(raw_bytes) == 0:
        return FetchResult(
            url=url,
            ok=False,
            status_code=status,
            html=None,
            error_type="empty_content",
            error_message="Response body is empty",
            latency_ms=elapsed,
            content_type=ctype,
        )

    if len(raw_bytes) > MAX_BODY_BYTES:
        return FetchResult(
            url=url,
            ok=False,
            status_code=status,
            html=None,
            error_type="oversized_content",
            error_message=f"Response exceeded {MAX_BODY_BYTES} bytes",
            latency_ms=elapsed,
            content_type=ctype,
        )

    # html emas bo'lsa parse qilib o'tirmaymiz
    if ctype and not any(tok in ctype for tok in ("text/html", "application/xhtml", "text/plain")):
        return FetchResult(
            url=url,
            ok=False,
            status_code=status,
            html=None,
            error_type="non_html_content",
            error_message=f"Unsupported Content-Type: {ctype}",
            latency_ms=elapsed,
            content_type=ctype,
        )

    response.encoding = response.encoding or response.apparent_encoding or "utf-8"
    text = response.text
    if not text.strip():
        return FetchResult(
            url=url,
            ok=False,
            status_code=status,
            html=None,
            error_type="empty_content",
            error_message="Decoded response text is blank",
            latency_ms=elapsed,
            content_type=ctype,
        )

    if "<" not in text or ">" not in text:
        return FetchResult(
            url=url,
            ok=False,
            status_code=status,
            html=None,
            error_type="malformed_html",
            error_message="Response does not contain HTML tags",
            latency_ms=elapsed,
            content_type=ctype,
        )

    return FetchResult(
        url=url,
        ok=True,
        status_code=status,
        html=text,
        error_type=None,
        error_message=None,
        latency_ms=elapsed,
        content_type=ctype,
    )
