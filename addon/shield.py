"""Error shield: every hook and menu entry runs inside `shielded`.

An exception is logged (redacted), shown to the user as a short warning and
swallowed, so Anki keeps running.
"""

from __future__ import annotations

import functools
from typing import Any, Callable, TypeVar

from .i18n import tr, tr_en
from .logutil import get_logger, redact

F = TypeVar("F", bound=Callable[..., Any])


def _default_warn(message: str) -> None:
    try:
        from aqt.utils import showWarning

        showWarning(message, title="Word Bridge", textFormat="plain")
    except Exception:
        pass


# Replaced in tests; inside Anki it shows a warning dialog.
warn: Callable[[str], None] = _default_warn


def report(action: str, exc: BaseException) -> None:
    """Log the error with its traceback and show a short warning.

    `action` is a strings.py key ("act.…"); the log gets its English text."""
    try:
        get_logger().error("Error (%s)", tr_en(action), exc_info=exc)
    except Exception:
        pass
    try:
        label = tr(action)
    except KeyError:
        label = action
    message = tr("shield.message", action=label,
                 details=f"{type(exc).__name__}: {redact(str(exc))[:300]}")
    try:
        warn(message)
    except Exception:
        pass


def shielded(action: str) -> Callable[[F], F]:
    """Decorator: run the function, turn any exception into a warning."""

    def decorate(fn: F) -> F:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                report(action, exc)
                return None

        return wrapper  # type: ignore[return-value]

    return decorate
