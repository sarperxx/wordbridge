import json
import unittest

from addon import logutil
from addon.core import wanikani_client as wk
from addon.core.wanikani_client import AuthError, Client, NetworkError, Response, WaniKaniError
from tests.fake_wanikani import FAKE_TOKEN, FakeClock, FakeWaniKani, subject


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.server = FakeWaniKani(per_page=2)
        self.clock = FakeClock()
        self.client = Client(
            FAKE_TOKEN, transport=self.server, clock=self.clock, wall_clock=self.clock,
            sleep=self.clock.sleep,
        )

    def test_headers(self):
        self.client.get("user")
        _, _, headers = self.server.requests[0]
        self.assertEqual(headers["Authorization"], f"Bearer {FAKE_TOKEN}")
        self.assertEqual(headers["Wanikani-Revision"], "20170710")

    def test_timeout_is_10_seconds(self):
        seen = []

        def transport(url, headers, timeout):
            seen.append(timeout)
            return Response(200, {}, b"{}")

        Client(FAKE_TOKEN, transport=transport).get("user")
        self.assertEqual(seen, [10.0])

    def test_pagination_follows_next_url(self):
        self.server.subjects = [subject(i, "kanji", f"字{i}", 1) for i in range(1, 6)]
        pages = list(self.client.get_collection("subjects", {"types": ["kanji"]}))
        self.assertEqual([len(p["data"]) for p in pages], [2, 2, 1])
        self.assertEqual(self.client.request_count, 3)
        ids = [s["id"] for p in pages for s in p["data"]]
        self.assertEqual(ids, [1, 2, 3, 4, 5])

    def test_rate_limit_60_per_minute(self):
        for _ in range(61):
            self.client.get("user")
        self.assertEqual(len(self.server.requests), 61)
        self.assertEqual(len(self.clock.sleeps), 1)  # the 61st waited
        self.assertAlmostEqual(self.clock.sleeps[0], 60.0, places=3)
        # No 60-second window ever had more than 60 requests: the wait covered it.

    def test_429_waits_for_reset_then_retries(self):
        reset = str(int(self.clock() + 30))
        self.server.script = [Response(429, {"RateLimit-Reset": reset}, b"Rate Limit Exceeded")]
        self.assertEqual(self.client.get("user")["data"]["level"], 7)
        self.assertEqual(len(self.server.requests), 2)
        self.assertTrue(29 <= self.clock.sleeps[0] <= 32, self.clock.sleeps)

    def test_429_without_header_waits_a_minute(self):
        self.server.script = [Response(429, {}, b"")]
        self.client.get("user")
        self.assertEqual(self.clock.sleeps, [60.0])

    def test_5xx_retries_with_backoff_then_gives_up(self):
        self.server.script = [Response(503, {}, b"")] * 4
        with self.assertRaises(WaniKaniError):
            self.client.get("user")
        self.assertEqual(len(self.server.requests), 4)  # 1 + 3 retries
        self.assertEqual(self.clock.sleeps, [1.0, 2.0, 4.0])

    def test_5xx_then_success(self):
        self.server.script = [Response(500, {}, b""), Response(502, {}, b"")]
        self.assertEqual(self.client.get("user")["data"]["level"], 7)

    def test_network_error_retries(self):
        self.server.script = [NetworkError("yok"), NetworkError("yok")]
        self.assertEqual(self.client.get("user")["data"]["level"], 7)
        self.assertEqual(self.clock.sleeps, [1.0, 2.0])

    def test_401_no_retry(self):
        client = Client("yanlis", transport=self.server, clock=self.clock, sleep=self.clock.sleep)
        with self.assertRaises(AuthError):
            client.get("user")
        self.assertEqual(len(self.server.requests), 1)

    def test_404_no_retry(self):
        with self.assertRaises(WaniKaniError):
            self.client.get("olmayan")
        self.assertEqual(len(self.server.requests), 1)

    def test_bad_json(self):
        self.server.script = [Response(200, {}, b"<html>")]
        with self.assertRaises(WaniKaniError):
            self.client.get("user")

    def test_other_hosts_refused(self):
        for url in ("https://example.com/v2/user", "http://api.wanikani.com/v2/user",
                    "https://api.wanikani.com.evil.example/v2/user"):
            with self.assertRaises(WaniKaniError, msg=url):
                self.client.get(url)
        self.assertEqual(self.server.requests, [])
        with self.assertRaises(WaniKaniError):
            wk.urllib_transport("https://example.com/", {}, 1)

    def test_next_url_to_other_host_refused(self):
        page = {"data": [], "pages": {"next_url": "https://example.com/v2/subjects?page_after_id=2"}}
        self.server.script = [Response(200, {}, json.dumps(page).encode())]
        with self.assertRaises(WaniKaniError):
            list(self.client.get_collection("subjects"))
        self.assertEqual(len(self.server.requests), 1)

    def test_logs_never_contain_token(self):
        import tempfile

        d = tempfile.mkdtemp()
        path = logutil.setup_file_logging(d)
        try:
            self.server.script = [Response(503, {}, b"")]
            self.client.get("user")
            client = Client(FAKE_TOKEN + "x", transport=self.server, clock=self.clock, sleep=self.clock.sleep)
            with self.assertRaises(AuthError):
                client.get("user")
            for h in logutil.get_logger().handlers:
                h.flush()
            with open(path, encoding="utf-8") as f:
                content = f.read()
            self.assertIn("GET /v2/user", content)
            self.assertNotIn(FAKE_TOKEN, content)
            self.assertNotIn("Authorization", content)
        finally:
            for h in list(logutil.get_logger().handlers):
                if getattr(h, "_word_bridge", False):
                    logutil.get_logger().removeHandler(h)
                    h.close()

    def test_redirects_are_not_followed(self):
        handler = wk._NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "Found", {}, "https://example.com/"))


if __name__ == "__main__":
    unittest.main()


class ReadOnlyCodeTests(unittest.TestCase):
    """WaniKani rule check: the add-on only reads from WaniKani."""

    def test_only_get_requests_anywhere_in_the_addon(self):
        import os
        import re
        root = os.path.join(os.path.dirname(__file__), "..", "addon")
        requests, writes = [], []
        for folder, _dirs, files in os.walk(root):
            for name in files:
                if not name.endswith(".py"):
                    continue
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    code = f.read()
                requests += [line for line in code.splitlines() if "Request(" in line]
                writes += re.findall(r"method\s*=\s*['\"](POST|PUT|PATCH|DELETE)", code)
                writes += re.findall(r"\b(http\.client|requests\.(post|put|patch|delete))\b", code)
        self.assertEqual(len(requests), 1)
        self.assertIn('method="GET"', requests[0])
        self.assertEqual(writes, [])
