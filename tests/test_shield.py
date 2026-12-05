import unittest

from addon import logutil, shield


class ShieldTests(unittest.TestCase):
    def setUp(self):
        self.messages = []
        self._orig = shield.warn
        shield.warn = self.messages.append

    def tearDown(self):
        shield.warn = self._orig

    def test_exception_becomes_warning(self):
        @shield.shielded("deneme")
        def boom():
            raise RuntimeError("kasıtlı hata")

        self.assertIsNone(boom())  # did not raise
        self.assertEqual(len(self.messages), 1)
        self.assertIn("deneme", self.messages[0])
        self.assertIn("kasıtlı hata", self.messages[0])

    def test_normal_return_passes_through(self):
        @shield.shielded("deneme")
        def ok(x):
            return x * 2

        self.assertEqual(ok(21), 42)
        self.assertEqual(self.messages, [])

    def test_warning_text_is_redacted(self):
        @shield.shielded("deneme")
        def leak():
            raise RuntimeError("Authorization: Bearer abc123")

        leak()
        self.assertNotIn("abc123", self.messages[0])

    def test_broken_warn_does_not_raise(self):
        def bad_warn(_msg):
            raise OSError("ekran yok")

        shield.warn = bad_warn

        @shield.shielded("deneme")
        def boom():
            raise RuntimeError("x")

        boom()  # must not raise


if __name__ == "__main__":
    unittest.main()
