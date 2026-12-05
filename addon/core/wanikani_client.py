"""Read-only WaniKani API v2 client (GET only).

- 10 s timeout per request.
- At most 60 requests in any 60-second window (WaniKani's limit).
- 429: waits until `RateLimit-Reset` (capped), then retries.
- 5xx and network errors: waits 1 s, 2 s, 4 s ... then gives up.
- 401/403/404 and other 4xx: no retry.
- Requests only go to https://api.wanikani.com/v2/ ; a `next_url` pointing
  anywhere else is refused, so the token cannot be sent to another host.
- Nothing about the request headers is ever logged.
"""

from __future__ import annotations

import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Iterator, Mapping

from ..i18n import tr

from ..logutil import get_logger

BASE_URL = "https://api.wanikani.com/v2/"
REVISION = "20170710"
TIMEOUT_SECONDS = 10.0
MAX_PER_MINUTE = 60
MAX_RETRIES = 3
MAX_RATE_LIMIT_WAIT = 65.0

log = get_logger()


class WaniKaniError(Exception):
    """Any failure talking to WaniKani (message in Turkish, no secrets)."""


class AuthError(WaniKaniError):
    pass


class NetworkError(WaniKaniError):
    pass


@dataclass
class Response:
    status: int
    headers: Mapping[str, str]
    body: bytes


Transport = Callable[[str, Mapping[str, str], float], Response]


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow redirects: urllib would forward the Authorization header."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(
        _NoRedirect(), urllib.request.HTTPSHandler(context=_ssl_context())
    )


def urllib_transport(url: str, headers: Mapping[str, str], timeout: float) -> Response:
    if not url.startswith(BASE_URL):
        raise WaniKaniError(tr("wk.blocked"))
    request = urllib.request.Request(url, headers=dict(headers), method="GET")
    try:
        with _opener().open(request, timeout=timeout) as r:
            return Response(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        body = e.read() if hasattr(e, "read") else b""
        return Response(e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, body)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        reason = getattr(e, "reason", e)
        raise NetworkError(tr("wk.unreachable", error=type(reason).__name__)) from None


def _redact_url(url: str) -> str:
    """Path and query only (never anything else) for logs."""
    parts = urllib.parse.urlsplit(url)
    return parts.path + (("?" + parts.query) if parts.query else "")


class Client:
    def __init__(
        self,
        token: str,
        transport: Transport = urllib_transport,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        max_per_minute: int = MAX_PER_MINUTE,
        timeout: float = TIMEOUT_SECONDS,
        max_retries: int = MAX_RETRIES,
    ) -> None:
        if not token:
            raise AuthError(tr("wk.empty_token"))
        self._token = token
        self._transport = transport
        self._clock = clock
        self._wall_clock = wall_clock
        self._sleep = sleep
        self._max_per_minute = max_per_minute
        self._timeout = timeout
        self._max_retries = max_retries
        self._sent: deque[float] = deque()
        self.request_count = 0

    # --- rate limit --------------------------------------------------------
    def _wait_for_slot(self) -> None:
        while True:
            now = self._clock()
            while self._sent and now - self._sent[0] >= 60.0:
                self._sent.popleft()
            if len(self._sent) < self._max_per_minute:
                self._sent.append(now)
                return
            self._sleep(max(0.05, 60.0 - (now - self._sent[0])))

    # --- requests ----------------------------------------------------------
    def _url(self, path_or_url: str, params: Mapping[str, Any] | None) -> str:
        if path_or_url.startswith("https://") or path_or_url.startswith("http://"):
            url = path_or_url
        else:
            url = BASE_URL + path_or_url.lstrip("/")
        if params:
            query = urllib.parse.urlencode(
                {k: (",".join(map(str, v)) if isinstance(v, (list, tuple)) else v)
                 for k, v in params.items() if v is not None}
            )
            url += ("&" if "?" in url else "?") + query
        if not url.startswith(BASE_URL):
            raise WaniKaniError(tr("wk.blocked"))
        return url

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Wanikani-Revision": REVISION,
            "Accept": "application/json",
        }

    def get(self, path_or_url: str, params: Mapping[str, Any] | None = None) -> dict:
        url = self._url(path_or_url, params)
        attempt = 0
        while True:
            self._wait_for_slot()
            self.request_count += 1
            started = self._clock()
            try:
                response = self._transport(url, self._headers(), self._timeout)
            except NetworkError as exc:
                if attempt >= self._max_retries:
                    raise
                log.warning("Network error (%s), will retry: %s", exc, _redact_url(url))
                self._sleep(2.0 ** attempt)
                attempt += 1
                continue
            log.info(
                "GET %s -> %s (%.2f sn)", _redact_url(url), response.status, self._clock() - started
            )
            status = response.status
            if status == 200:
                try:
                    return json.loads(response.body.decode("utf-8"))
                except ValueError:
                    raise WaniKaniError(tr("wk.bad_answer")) from None
            if status == 401:
                raise AuthError(tr("wk.rejected"))
            if status == 429 and attempt < self._max_retries:
                self._sleep(self._rate_limit_wait(response.headers))
                attempt += 1
                continue
            if status >= 500 and attempt < self._max_retries:
                self._sleep(2.0 ** attempt)
                attempt += 1
                continue
            raise WaniKaniError(tr("wk.failed", code=status))

    def _rate_limit_wait(self, headers: Mapping[str, str]) -> float:
        reset = {k.lower(): v for k, v in headers.items()}.get("ratelimit-reset")
        try:
            wait = float(reset) - self._wall_clock() + 1.0
        except (TypeError, ValueError):
            wait = 60.0
        return min(max(wait, 1.0), MAX_RATE_LIMIT_WAIT)

    def get_collection(
        self, path: str, params: Mapping[str, Any] | None = None
    ) -> Iterator[dict]:
        """Yield each page (the whole collection response) following `next_url`."""
        url: str | None = self._url(path, params)
        while url:
            page = self.get(url)
            yield page
            url = (page.get("pages") or {}).get("next_url")
