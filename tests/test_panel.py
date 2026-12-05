"""WaniKani numbers for the home-screen panel (no Anki, no network)."""

import datetime as dt
import unittest

from addon.core.panel_data import build_panel, describe_next_review
from addon.panel_view import render_panel

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 4, 10, 30, tzinfo=UTC)


def summary(lessons, reviews, next_at):
    return {"data": {
        "lessons": [{"available_at": t, "subject_ids": list(range(n))} for t, n in lessons],
        "reviews": [{"available_at": t, "subject_ids": list(range(n))} for t, n in reviews],
        "next_reviews_at": next_at,
    }}


USER = {"data": {"level": 7, "current_vacation_started_at": None}}


class PanelDataTests(unittest.TestCase):
    def test_counts_only_what_is_available_now(self):
        s = summary(
            lessons=[("2026-12-04T10:00:00.000000Z", 37)],
            reviews=[("2026-12-04T10:00:00.000000Z", 210), ("2026-12-04T11:00:00.000000Z", 4),
                     ("2026-12-04T12:00:00.000000Z", 0)],
            next_at="2026-12-04T10:00:00.000000Z",
        )
        p = build_panel(USER, s, NOW)
        self.assertEqual((p.level, p.reviews_now, p.lessons_now), (7, 210, 37))
        self.assertTrue(p.reviews_available_now)
        self.assertEqual(describe_next_review(p, NOW), "şimdi")

    def test_old_summary_still_counts_buckets_that_became_available(self):
        s = summary([], [("2026-12-04T10:00:00Z", 0), ("2026-12-04T11:00:00Z", 4)], "2026-12-04T11:00:00Z")
        self.assertEqual(build_panel(USER, s, NOW).reviews_now, 0)
        later = NOW + dt.timedelta(hours=1)
        self.assertEqual(build_panel(USER, s, later).reviews_now, 4)

    def test_next_review_later(self):
        s = summary([], [("2026-12-04T10:00:00Z", 0), ("2026-12-04T13:00:00Z", 5)], "2026-12-04T13:00:00Z")
        p = build_panel(USER, s, NOW)
        self.assertFalse(p.reviews_available_now)
        local = p.next_review_at.astimezone()
        text = describe_next_review(p, NOW)
        self.assertTrue(text.endswith(f"{local:%H:%M}"))

    def test_nothing_scheduled(self):
        p = build_panel(USER, summary([], [], None), NOW)
        self.assertEqual((p.reviews_now, p.lessons_now), (0, 0))
        self.assertEqual(describe_next_review(p, NOW), "planlanmış tekrar yok")

    def test_missing_documents_are_unknown_not_zero(self):
        p = build_panel(None, None, NOW)
        self.assertIsNone(p.level)
        self.assertIsNone(p.reviews_now)
        self.assertIsNone(p.lessons_now)

    def test_vacation(self):
        user = {"data": {"level": 7, "current_vacation_started_at": "2026-12-01T00:00:00Z"}}
        self.assertTrue(build_panel(user, summary([], [], None), NOW).on_vacation)


class PanelViewTests(unittest.TestCase):
    def test_render(self):
        s = summary([("2026-12-04T10:00:00Z", 37)], [("2026-12-04T10:00:00Z", 210)], "2026-12-04T10:00:00Z")
        out = render_panel(build_panel(USER, s, NOW), "3 dk önce", NOW)
        for text in ("WaniKani", "Seviye", ">7<", ">210<", ">37<", "şimdi", "3 dk önce"):
            self.assertIn(text, out)

    def test_no_data_yet(self):
        out = render_panel(None, None, NOW)
        self.assertIn("Henüz WaniKani verisi yok", out)
        self.assertNotIn("<table>", out)

    def test_unknown_numbers_show_dash(self):
        out = render_panel(build_panel(USER, None, NOW), None, NOW)
        self.assertIn(">–<", out)



class PanelProblemTests(unittest.TestCase):
    S = summary([], [("2026-12-04T10:00:00Z", 5)], "2026-12-04T10:00:00Z")

    def test_offline_keeps_last_values_and_age(self):
        out = render_panel(build_panel(USER, self.S, NOW), "12 dk önce", NOW, problem="offline")
        self.assertIn("WaniKani'ye ulaşılamadı", out)
        self.assertIn(">5<", out)                       # last known value still shown
        self.assertIn("en son 12 dk önce alındı", out)

    def test_token_missing_points_to_menu(self):
        out = render_panel(build_panel(USER, self.S, NOW), "1 gün önce", NOW, problem="token-missing")
        self.assertIn("token'ı kayıtlı değil", out)
        self.assertIn("token'ını kaydet", out)

    def test_token_missing_without_data(self):
        out = render_panel(None, None, NOW, problem="token-missing")
        self.assertIn("token'ını kaydet", out)
        self.assertNotIn("WaniKani verisini güncelle", out)  # updating cannot work without a token

    def test_token_rejected(self):
        out = render_panel(build_panel(USER, self.S, NOW), "3 sa önce", NOW, problem="token-rejected")
        self.assertIn("reddetti", out)

    def test_no_problem_no_warning(self):
        out = render_panel(build_panel(USER, self.S, NOW), "3 dk önce", NOW)
        self.assertNotIn("ulaşılamadı", out)
        self.assertIn("WaniKani verisi: 3 dk önce", out)


if __name__ == "__main__":
    unittest.main()


class NoWaniKaniHeadingTests(unittest.TestCase):
    """User request 2026-12-05: the panel has no "WaniKani" heading (it looked like branding)."""

    def test_no_heading_says_wanikani(self):
        import datetime as dt
        import re
        from addon.core.panel_data import build_panel
        from addon.panel_view import render_panel

        now = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)
        user = {"data": {"level": 7, "current_vacation_started_at": None}}
        summary = {"data": {"lessons": [], "reviews": [], "next_reviews_at": None}}
        for out in (render_panel(build_panel(user, summary, now), "3 h", now),
                    render_panel(None, None, now, problem="offline")):
            headings = re.findall(r"<h\d[^>]*>(.*?)</h\d>", out, re.S)
            self.assertFalse([h for h in headings if "wanikani" in h.lower()], headings)

    def test_first_section_has_its_own_heading(self):
        import datetime as dt
        from addon.core.panel_data import build_panel
        from addon.panel_view import render_panel

        now = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)
        user = {"data": {"level": 7, "current_vacation_started_at": None}}
        summary = {"data": {"lessons": [], "reviews": [], "next_reviews_at": None}}
        out = render_panel(build_panel(user, summary, now), "3 h", now)
        self.assertIn("<h3>Seviye ve tekrarlar</h3>", out)
        # No data yet: no heading over an empty table.
        self.assertNotIn("Seviye ve tekrarlar", render_panel(None, None, now, problem="offline"))
