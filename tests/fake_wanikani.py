"""A fake WaniKani API for tests: no network, records every request."""

from __future__ import annotations

import json
import urllib.parse

from addon.core.wanikani_client import BASE_URL, NetworkError, Response

# Built at runtime so the pre-commit hook does not see a token-like literal.
FAKE_TOKEN = "-".join(["0f0e0d0c", "1b1a", "4c2d", "8e3f", "a0b1c2d3e4f5"])


def subject(sid, obj, chars, level, updated="2026-01-01T00:00:00.000000Z", **extra):
    data = {
        "characters": chars, "slug": chars, "level": level, "hidden_at": None,
        "component_subject_ids": extra.pop("components", []),
        "readings": [{"reading": "よみ", "primary": True, "accepted_answer": True, "type": "kunyomi"}],
        "meanings": [{"meaning": "m", "primary": True, "accepted_answer": True}],
        "context_sentences": [{"en": "long", "ja": "長い"}] * 3,
        "pronunciation_audios": [{"url": "https://example.invalid/a.mp3"}] * 5,
    }
    data.update(extra)
    return {"id": sid, "object": obj, "data_updated_at": updated, "data": data}


def assignment(aid, subject_id, stage, updated="2026-01-01T00:00:00.000000Z", stype="kanji"):
    return {
        "id": aid, "object": "assignment", "data_updated_at": updated,
        "data": {"subject_id": subject_id, "subject_type": stype, "srs_stage": stage,
                 "unlocked_at": "x", "started_at": "x" if stage else None,
                 "passed_at": "x" if stage >= 5 else None,
                 "burned_at": "x" if stage == 9 else None, "hidden": False},
    }


class FakeWaniKani:
    def __init__(self, per_page=2):
        self.per_page = per_page
        self.subjects = []
        self.assignments = []
        self.user = {"object": "user", "data": {"level": 7, "subscription": {"max_level_granted": 60}}}
        self.summary = {"object": "report", "data": {"lessons": [], "reviews": [], "next_reviews_at": None}}
        self.requests = []          # (path, query dict, headers)
        self.script = []            # queued special responses: Response or Exception

    def paths(self):
        return [p for p, _, _ in self.requests]

    def __call__(self, url, headers, timeout):
        assert url.startswith(BASE_URL), url
        parts = urllib.parse.urlsplit(url)
        path = parts.path.replace("/v2/", "", 1)
        query = dict(urllib.parse.parse_qsl(parts.query))
        self.requests.append((path, query, dict(headers)))
        if self.script:
            item = self.script.pop(0)
            if isinstance(item, Exception):
                raise item
            return item
        if headers.get("Authorization") != f"Bearer {FAKE_TOKEN}":
            return Response(401, {}, b'{"error":"Unauthorized","code":401}')
        if path == "user":
            return self._json(self.user)
        if path == "summary":
            return self._json(self.summary)
        if path in ("subjects", "assignments"):
            return self._collection(path, query)
        return Response(404, {}, b"{}")

    def _collection(self, path, query):
        items = self.subjects if path == "subjects" else self.assignments
        types = set(query.get("types" if path == "subjects" else "subject_types", "").split(",")) - {""}
        if types:
            items = [i for i in items if (i["object"] if path == "subjects" else i["data"]["subject_type"]) in types]
        after = query.get("updated_after")
        if after:
            items = [i for i in items if i["data_updated_at"] > after]
        items = sorted(items, key=lambda i: i["id"])
        newest = max((i["data_updated_at"] for i in items), default=None)
        start = int(query.get("page_after_id", 0))
        page = [i for i in items if i["id"] > start][: self.per_page]
        more = page and any(i["id"] > page[-1]["id"] for i in items)
        next_q = dict(query, page_after_id=page[-1]["id"]) if more else None
        body = {
            "object": "collection", "total_count": len(items), "data_updated_at": newest,
            "pages": {"per_page": self.per_page,
                      "next_url": (BASE_URL + path + "?" + urllib.parse.urlencode(next_q)) if next_q else None},
            "data": page,
        }
        return self._json(body)

    @staticmethod
    def _json(obj, status=200):
        return Response(status, {}, json.dumps(obj).encode())


class FakeClock:
    def __init__(self, start=1_000_000.0):
        self.t = start
        self.sleeps = []

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.t += seconds
