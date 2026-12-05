"""Logging that never writes secrets.

Every log line passes through `redact()` before it reaches disk: the WaniKani
token, `Authorization` headers, `Bearer ...` values and anything that looks like
a WaniKani token (a UUID) are replaced with `***`. This also covers tracebacks.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import re
import threading

LOGGER_NAME = "word_bridge"
MASK = "***"

_secrets: set[str] = set()
_secrets_lock = threading.Lock()

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Authorization: Bearer abc  /  'Authorization': 'Bearer abc'  /  authorization=abc
    (
        re.compile(r"""(?i)(authorization['"]?\s*[:=]\s*['"]?)[^'"\r\n,}]+"""),
        r"\g<1>" + MASK,
    ),
    # Bearer abc (anywhere)
    (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/=-]+"), r"\g<1>" + MASK),
    # token=abc / "token": "abc" / api_token: abc
    (
        re.compile(r"""(?i)(\b[a-z_]*token['"]?\s*[:=]\s*['"]?)[^'"\s,}]+"""),
        r"\g<1>" + MASK,
    ),
    # WaniKani v2 tokens are UUIDs
    (
        re.compile(
            r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
        ),
        MASK,
    ),
]


def register_secret(value: str | None) -> None:
    """Remember a secret so it is masked wherever it appears in a log line."""
    if value and len(value) >= 4:
        with _secrets_lock:
            _secrets.add(value)


def clear_secrets() -> None:
    with _secrets_lock:
        _secrets.clear()


def redact(text: str) -> str:
    if not text:
        return text
    with _secrets_lock:
        known = sorted(_secrets, key=len, reverse=True)
    for secret in known:
        text = text.replace(secret, MASK)
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


class RedactingFormatter(logging.Formatter):
    """Formats the whole record (message, args, traceback) and then redacts it."""

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def get_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)


# Until a redacting handler is set up, records go nowhere: never to Python's
# default stderr output and never to a parent logger without redaction.
_base = get_logger()
_base.propagate = False
_base.addHandler(logging.NullHandler())


def setup_file_logging(directory: str) -> str:
    """Log to `<directory>/word-bridge.log` (rotated, max ~1 MB x 3)."""
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "word-bridge.log")
    logger = get_logger()
    for handler in list(logger.handlers):
        if getattr(handler, "_word_bridge", False):
            logger.removeHandler(handler)
            handler.close()
    handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
    )
    handler._word_bridge = True  # type: ignore[attr-defined]
    handler.setFormatter(
        RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return path
