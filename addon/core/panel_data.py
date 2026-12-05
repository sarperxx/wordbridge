"""WaniKani numbers for the home-screen panel. Pure logic: no Anki, no network.

Everything comes from the cached /v2/user and /v2/summary documents
(docs.api.wanikani.com/20170710, "Summary"):
- `data.lessons` / `data.reviews`: lists of {"available_at", "subject_ids"}.
  The reviews list covers the next 24 hours in hourly buckets; the first bucket
  holds everything that is already available.
- `data.next_reviews_at`: earliest time reviews are available; null when none
  are scheduled.

Counts are taken "as of now" from those buckets, so a summary a few minutes
old still gives the right numbers. A review that becomes available later than
the last bucket is not counted (nothing is guessed).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True)
class WkPanel:
    level: int | None
    reviews_now: int | None
    lessons_now: int | None
    next_review_at: dt.datetime | None   # UTC; None = nothing scheduled / unknown
    reviews_available_now: bool
    on_vacation: bool


def parse_time(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _available(buckets: list | None, now: dt.datetime) -> int | None:
    if buckets is None:
        return None
    total = 0
    for bucket in buckets:
        when = parse_time(bucket.get("available_at"))
        if when is not None and when <= now:
            total += len(bucket.get("subject_ids") or [])
    return total


def build_panel(user_doc: dict | None, summary_doc: dict | None, now: dt.datetime) -> WkPanel:
    user = (user_doc or {}).get("data") or {}
    summary = (summary_doc or {}).get("data")
    reviews_now = lessons_now = None
    next_at = None
    if summary is not None:
        reviews_now = _available(summary.get("reviews"), now)
        lessons_now = _available(summary.get("lessons"), now)
        next_at = parse_time(summary.get("next_reviews_at"))
    return WkPanel(
        level=user.get("level"),
        reviews_now=reviews_now,
        lessons_now=lessons_now,
        next_review_at=next_at,
        reviews_available_now=bool(reviews_now) or (next_at is not None and next_at <= now),
        on_vacation=bool(user.get("current_vacation_started_at")),
    )


def describe_next_review(p: WkPanel, now: dt.datetime) -> str:
    """Text for the next review time, in the computer's local time zone."""
    from ..i18n import tr

    if p.next_review_at is None:
        return tr("time.no_reviews")
    if p.reviews_available_now:
        return tr("time.now")
    local = p.next_review_at.astimezone()
    today = now.astimezone().date()
    if local.date() == today:
        day = tr("time.today")
    elif local.date() == today + dt.timedelta(days=1):
        day = tr("time.tomorrow")
    else:
        day = local.strftime("%d.%m.%Y")
    return f"{day} {local:%H:%M}"
