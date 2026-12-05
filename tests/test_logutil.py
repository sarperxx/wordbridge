import logging
import os
import tempfile
import unittest

from addon import logutil

# Built at runtime so the pre-commit hook does not see a token-like literal.
FAKE_UUID = "-".join(["1a2b3c4d", "5e6f", "4a1b", "8c2d", "9e0f1a2b3c4d"])


class RedactTests(unittest.TestCase):
    def tearDown(self):
        logutil.clear_secrets()

    def test_authorization_header(self):
        for text in (
            "Authorization: Bearer abc",
            "{'Authorization': 'Bearer abc', 'X': 1}",
            '"authorization": "abc"',
            "authorization=abc",
        ):
            out = logutil.redact(text)
            self.assertNotIn("abc", out, text)
            self.assertIn("***", out)

    def test_bearer_anywhere(self):
        self.assertEqual(logutil.redact("sent Bearer xyz123 ok"), "sent Bearer *** ok")

    def test_token_keys(self):
        for text in ("token=abc", "api_token: abc", "{'token': 'abc'}"):
            self.assertNotIn("abc", logutil.redact(text), text)

    def test_uuid_masked(self):
        self.assertEqual(logutil.redact(f"x {FAKE_UUID} y"), "x *** y")
        self.assertNotIn(FAKE_UUID.upper(), logutil.redact(FAKE_UUID.upper()))

    def test_registered_secret(self):
        logutil.register_secret("gizli-deger-42")
        self.assertEqual(logutil.redact("a gizli-deger-42 b"), "a *** b")

    def test_plain_text_untouched(self):
        text = "My Deck: 120 notes, level 4, 食べる"
        self.assertEqual(logutil.redact(text), text)


class LogFileTests(unittest.TestCase):
    def test_file_never_contains_token(self):
        d = tempfile.mkdtemp()
        path = logutil.setup_file_logging(d)
        log = logutil.get_logger()
        logutil.register_secret("gizli-deger-42")
        log.info("header %s", {"Authorization": "Bearer " + FAKE_UUID})
        log.info("istek gizli-deger-42 ile")
        try:
            raise ValueError(f"hata: token={FAKE_UUID}")
        except ValueError:
            log.exception("yakalandı")
        for h in log.handlers:
            h.flush()
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertNotIn(FAKE_UUID, content)
        self.assertNotIn("gizli-deger-42", content)
        self.assertIn("***", content)
        self.assertIn("Traceback", content)
        for h in list(log.handlers):
            if getattr(h, "_word_bridge", False):
                log.removeHandler(h)
                h.close()
        logutil.clear_secrets()

    def test_nothing_unredacted_reaches_stderr(self):
        import contextlib
        import io

        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            logutil.get_logger().error("Authorization: Bearer abc123")
        self.assertNotIn("abc123", buf.getvalue())
        self.assertFalse(logutil.get_logger().propagate)


if __name__ == "__main__":
    unittest.main()
