"""Bring the cache up to date, respecting how often each resource may be fetched.

- subjects:    at most once a day (they rarely change), only changed ones.
- assignments: at most once every 5 minutes, only changed ones.
- user, summary: at most once every 5 minutes.
- A failed attempt blocks retries of that resource for 5 minutes.

The first sync of subjects/assignments downloads everything; later syncs send
`updated_after` with the `data_updated_at` WaniKani reported last time.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

from ..logutil import get_logger
from .cache import Cache
from .wanikani_client import AuthError, Client

DAY = 24 * 60 * 60
FIVE_MINUTES = 5 * 60
FAILURE_BACKOFF = FIVE_MINUTES

# Only the subject types the add-on uses (no radicals).
SUBJECT_TYPES = ("kanji", "vocabulary", "kana_vocabulary")

INTERVALS = {
    "subjects": DAY,
    "assignments": FIVE_MINUTES,
    "user": FIVE_MINUTES,
    "summary": FIVE_MINUTES,
}
ALL = ("subjects", "assignments", "user", "summary")

log = get_logger()


@dataclass
class SyncReport:
    fetched: dict[str, int] = field(default_factory=dict)   # resource -> items stored
    skipped: dict[str, float] = field(default_factory=dict)  # resource -> seconds until allowed
    errors: dict[str, str] = field(default_factory=dict)
    requests: int = 0
    seconds: float = 0.0
    auth_failed: bool = False   # WaniKani rejected the token (401)


def due_in(cache: Cache, name: str, now: float) -> float:
    """Seconds until `name` may be fetched again (0 = now)."""
    state = cache.sync_state(name)
    wait = 0.0
    if state.last_success is not None:
        wait = max(wait, state.last_success + INTERVALS[name] - now)
    if state.last_attempt is not None and (
        state.last_success is None or state.last_attempt > state.last_success
    ):
        wait = max(wait, state.last_attempt + FAILURE_BACKOFF - now)
    return max(0.0, wait)


def is_fresh(cache: Cache, name: str) -> bool:
    """Data for `name` exists and the latest attempt to update it did not fail."""
    state = cache.sync_state(name)
    if state.last_success is None:
        return False
    return state.last_attempt is None or state.last_attempt <= state.last_success


# "user" holds the subscription's max_level_granted (subscription rule).
TAGGING_RESOURCES = ("subjects", "assignments", "user")


def ready_for_tagging(cache: Cache) -> bool:
    """Tags may only be computed from data that is there and up to date."""
    return all(is_fresh(cache, name) for name in TAGGING_RESOURCES)


def seconds_until_retry(cache: Cache, now: float) -> float:
    """When tagging is not ready: seconds until the stale data may be fetched again."""
    waits = [due_in(cache, name, now) for name in TAGGING_RESOURCES if not is_fresh(cache, name)]
    return max(waits, default=0.0)


def _sync_collection(
    cache: Cache, client: Client, name: str, store: Callable
) -> tuple[int, str | None]:
    state = cache.sync_state(name)
    params = {"types" if name == "subjects" else "subject_types": SUBJECT_TYPES}
    if state.updated_after:
        params["updated_after"] = state.updated_after
    stored = 0
    newest = None
    for page in client.get_collection(name, params):
        if newest is None:
            newest = page.get("data_updated_at")
        stored += store(page.get("data") or [])
    return stored, newest


def sync(
    cache: Cache,
    client: Client,
    resources: tuple[str, ...] = ALL,
    now: Callable[[], float] = time.time,
    force: bool = False,
) -> SyncReport:
    report = SyncReport()
    started = time.monotonic()
    requests_before = client.request_count
    for name in resources:
        if not force:
            wait = due_in(cache, name, now())
            if wait > 0:
                report.skipped[name] = wait
                continue
        cache.mark_attempt(name, now())
        try:
            if name == "subjects":
                count, newest = _sync_collection(cache, client, name, cache.upsert_subjects)
            elif name == "assignments":
                count, newest = _sync_collection(cache, client, name, cache.upsert_assignments)
            else:
                cache.put_document(name, client.get(name))
                count, newest = 1, None
        except Exception as exc:  # recorded per resource, the others still run
            report.errors[name] = str(exc)
            log.warning("%s could not be updated: %s", name, exc)
            if isinstance(exc, AuthError):
                report.auth_failed = True
                break  # a rejected token fails everything; stop asking
            continue
        cache.mark_success(name, now(), newest)
        report.fetched[name] = count
    report.requests = client.request_count - requests_before
    report.seconds = time.monotonic() - started
    log.info(
        "Sync: fetched=%s skipped=%s errors=%s requests=%d time=%.1f s",
        report.fetched, sorted(report.skipped), sorted(report.errors), report.requests, report.seconds,
    )
    return report
