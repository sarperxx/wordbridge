"""One entry point for "update the WaniKani cache", used by Anki and by the CLI.

Reads the token from the Keychain, never returns or prints it.
"""

from __future__ import annotations

import os

from ..i18n import tr
from ..logutil import register_secret
from .cache import Cache
from .keychain import normalize_token, read_token, save_token
from .sync import ALL, SyncReport, sync
from .wanikani_client import Client

CACHE_FILE = "wanikani-cache.sqlite"


def cache_path(user_files: str) -> str:
    os.makedirs(user_files, exist_ok=True)
    return os.path.join(user_files, CACHE_FILE)


def update_cache(
    user_files: str, resources: tuple[str, ...] = ALL, force: bool = False
) -> tuple[SyncReport, Cache]:
    cache = Cache(cache_path(user_files))
    client = Client(read_token())
    return sync(cache, client, resources=resources, force=force), cache


def check_and_save_token(text: str, client_factory=Client, backend=None) -> dict:
    """Check a pasted token with one GET /v2/user, then store it in the secret store.
    Returns only the level and subscription limit, never the token. Nothing is
    stored if WaniKani rejects the token or cannot be reached."""
    token = normalize_token(text)
    register_secret(token)  # masked in any log line from here on
    user = (client_factory(token).get("user") or {}).get("data") or {}
    save_token(token, backend=backend)
    sub = user.get("subscription") or {}
    return {"level": user.get("level"), "max_level_granted": sub.get("max_level_granted")}


def describe_age(seconds: float | None) -> str:
    if seconds is None:
        return tr("age.never")
    minutes = int(seconds // 60)
    if minutes < 1:
        return tr("age.just_now")
    if minutes < 60:
        return tr("age.minutes", n=minutes)
    hours = minutes // 60
    if hours < 48:
        return tr("age.hours", n=hours)
    return tr("age.days", n=hours // 24)


def cache_info(user_files: str, now: float) -> dict:
    """Read-only summary of the cache for the status report. Never reads the token."""
    path = os.path.join(user_files, CACHE_FILE)
    if not os.path.exists(path):
        return {"exists": False}
    cache = Cache(path)
    user = cache.document("user") or {}
    ages = {}
    for name in ALL:
        last = cache.sync_state(name).last_success
        ages[name] = describe_age(None if last is None else now - last)
    return {
        "exists": True,
        "counts": cache.counts(),
        "level": (user.get("data") or {}).get("level"),
        "ages": ages,
    }
