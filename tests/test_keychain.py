import io
import logging
import os
import subprocess
import sys
import unittest
from unittest import mock

from addon import logutil
from addon.core import keychain, service
from addon.core.wanikani_client import Client, Response
from tests.fake_wanikani import FAKE_TOKEN, FakeWaniKani

OTHER_TOKEN = "-".join(["11112222", "3333", "4444", "5555", "666677778888"])


def runner_returning(code, stdout="", stderr=""):
    calls = []

    def run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return subprocess.CompletedProcess(cmd, code, stdout, stderr)

    run.calls = calls
    return run


class MemoryStore:
    """A fake secret store. fail_write / fail_delete / corrupt_readback simulate trouble."""

    name = "bellek"

    def __init__(self, items=None, fail_write=False, fail_delete=False, corrupt_readback=False):
        self.items = dict(items or {})
        self.fail_write = fail_write
        self.fail_delete = fail_delete
        self.corrupt_readback = corrupt_readback
        self.log = []

    def read(self, service, account):
        self.log.append(("read", service))
        value = self.items.get((service, account))
        if value and self.corrupt_readback and service == keychain.SERVICE:
            return value + "x"
        return value

    def write(self, service, account, token):
        self.log.append(("write", service))
        if self.fail_write:
            raise keychain.TokenError("yazılamadı")
        self.items[(service, account)] = token

    def delete(self, service, account):
        self.log.append(("delete", service))
        if self.fail_delete:
            raise keychain.TokenError("silinemedi")
        return self.items.pop((service, account), None) is not None


NEW = (keychain.SERVICE, "kisi")
OLD = (keychain.LEGACY_SERVICE, "kisi")


class CaptureLog:
    def __enter__(self):
        self.stream = io.StringIO()
        self.handler = logging.StreamHandler(self.stream)
        logger = logging.getLogger("word_bridge")
        self.old_level = logger.level
        logger.setLevel(logging.DEBUG)
        logger.addHandler(self.handler)
        return self

    def __exit__(self, *exc):
        logger = logging.getLogger("word_bridge")
        logger.removeHandler(self.handler)
        logger.setLevel(self.old_level)

    @property
    def text(self):
        return self.stream.getvalue()


class TokenShapeTests(unittest.TestCase):
    def test_valid_token_is_stripped_and_lowered(self):
        self.assertEqual(keychain.normalize_token(f"  {FAKE_TOKEN.upper()}\n"), FAKE_TOKEN)

    def test_bad_shapes_rejected_without_echo(self):
        for text in ["", "abc", FAKE_TOKEN + "0", FAKE_TOKEN[:-1] + "g",
                     f'{FAKE_TOKEN}" -s "x', "gizli-deger-123"]:
            with self.assertRaises(keychain.InvalidToken) as ctx:
                keychain.normalize_token(text)
            if text:
                self.assertNotIn(text, str(ctx.exception))


class MacKeychainTests(unittest.TestCase):
    def tearDown(self):
        logutil.clear_secrets()

    def test_read_command(self):
        run = runner_returning(0, FAKE_TOKEN + "\n")
        self.assertEqual(keychain.MacKeychain(run).read("svc", "kisi"), FAKE_TOKEN)
        cmd, kwargs = run.calls[0]
        self.assertEqual(cmd, ["/usr/bin/security", "find-generic-password", "-a", "kisi",
                               "-s", "svc", "-w"])
        self.assertEqual(kwargs["timeout"], 10)

    def test_read_missing_and_empty(self):
        self.assertIsNone(keychain.MacKeychain(runner_returning(44)).read("svc", "kisi"))
        self.assertIsNone(keychain.MacKeychain(runner_returning(0, " \n")).read("svc", "kisi"))

    def test_token_goes_on_stdin_not_command_line(self):
        run = runner_returning(0)
        keychain.MacKeychain(run).write("svc", "kisi", FAKE_TOKEN)
        cmd, kwargs = run.calls[0]
        self.assertEqual(cmd, ["/usr/bin/security", "-i"])
        self.assertNotIn(FAKE_TOKEN, " ".join(cmd))
        self.assertIn(f'-w "{FAKE_TOKEN}"', kwargs["input"])
        self.assertIn('-s "svc"', kwargs["input"])
        self.assertIn("-U", kwargs["input"])

    def test_write_refuses_odd_values(self):
        run = runner_returning(0)
        with self.assertRaises(keychain.TokenError):
            keychain.MacKeychain(run).write("svc", "kisi", 'x" ; delete-keychain')
        with self.assertRaises(keychain.TokenError):
            keychain.MacKeychain(run).write("svc", 'ki"si', FAKE_TOKEN)
        self.assertEqual(run.calls, [])

    def test_errors_do_not_leak_output(self):
        k = keychain.MacKeychain(runner_returning(51, "gizli-cikti", "gizli-hata"))
        for call in (lambda: k.read("s", "a"), lambda: k.write("s", "a", FAKE_TOKEN),
                     lambda: k.delete("s", "a")):
            with self.assertRaises(keychain.TokenError) as ctx:
                call()
            self.assertNotIn("gizli", str(ctx.exception))

    def test_runner_crash_is_token_error(self):
        def boom(*a, **k):
            raise subprocess.TimeoutExpired("security", 10)

        with self.assertRaises(keychain.TokenError):
            keychain.MacKeychain(boom).read("s", "a")

    def test_delete(self):
        self.assertTrue(keychain.MacKeychain(runner_returning(0)).delete("s", "a"))
        self.assertFalse(keychain.MacKeychain(runner_returning(44)).delete("s", "a"))

    @unittest.skipUnless(sys.platform == "darwin", "macOS only")
    def test_real_keychain_round_trip_with_dummy_service(self):
        # Real Keychain, a throwaway service name and a fake value; cleaned up afterwards.
        k = keychain.MacKeychain()
        svc = "word-bridge-test-servisi-silinecek"
        try:
            self.assertIsNone(k.read(svc, "kisi"))
            k.write(svc, "kisi", FAKE_TOKEN)
            self.assertEqual(k.read(svc, "kisi"), FAKE_TOKEN)
            k.write(svc, "kisi", OTHER_TOKEN)  # -U: update in place
            self.assertEqual(k.read(svc, "kisi"), OTHER_TOKEN)
        finally:
            k.delete(svc, "kisi")
        self.assertIsNone(k.read(svc, "kisi"))
        self.assertFalse(k.delete(svc, "kisi"))


class LinuxSecretServiceTests(unittest.TestCase):
    def which(self, name):
        return "/usr/bin/secret-tool"

    def test_no_secret_tool_means_not_saved(self):
        run = runner_returning(0)
        store = keychain.LinuxSecretService(run, which=lambda n: None)
        with self.assertRaises(keychain.StoreUnavailable):
            store.write("svc", "kisi", FAKE_TOKEN)
        with self.assertRaises(keychain.StoreUnavailable):
            keychain.read_token(backend=store, account="kisi")
        self.assertEqual(run.calls, [])

    def test_store_uses_stdin(self):
        run = runner_returning(0)
        keychain.LinuxSecretService(run, self.which).write("svc", "kisi", FAKE_TOKEN)
        cmd, kwargs = run.calls[0]
        self.assertEqual(cmd[:2], ["/usr/bin/secret-tool", "store"])
        self.assertEqual(cmd[-4:], ["service", "svc", "account", "kisi"])
        self.assertNotIn(FAKE_TOKEN, " ".join(cmd))
        self.assertEqual(kwargs["input"], FAKE_TOKEN)

    def test_lookup(self):
        store = keychain.LinuxSecretService(runner_returning(0, FAKE_TOKEN), self.which)
        self.assertEqual(store.read("svc", "kisi"), FAKE_TOKEN)
        self.assertIsNone(keychain.LinuxSecretService(runner_returning(1), self.which)
                          .read("svc", "kisi"))

    def test_daemon_error_is_unavailable_without_leak(self):
        store = keychain.LinuxSecretService(runner_returning(1, "", "gizli: no dbus"), self.which)
        with self.assertRaises(keychain.StoreUnavailable) as ctx:
            store.read("svc", "kisi")
        self.assertNotIn("gizli", str(ctx.exception))

    def test_store_failure(self):
        with self.assertRaises(keychain.StoreUnavailable):
            keychain.LinuxSecretService(runner_returning(1, "", "x"), self.which) \
                .write("svc", "kisi", FAKE_TOKEN)


class FakeWinApi:
    def __init__(self):
        self.creds = {}
        self.fail = None  # error code to return from every call

    def read(self, target, cred_type):
        if self.fail:
            return False, b"", self.fail
        if target not in self.creds:
            return False, b"", 1168
        return True, self.creds[target]["blob"], 0

    def write(self, target, user, comment, blob, cred_type, persist):
        if self.fail:
            return False, self.fail
        self.creds[target] = {"blob": blob, "user": user, "type": cred_type, "persist": persist}
        return True, 0

    def delete(self, target, cred_type):
        if self.fail:
            return False, self.fail
        if self.creds.pop(target, None) is None:
            return False, 1168
        return True, 0


class WindowsCredentialManagerTests(unittest.TestCase):
    def test_round_trip(self):
        api = FakeWinApi()
        store = keychain.WindowsCredentialManager(api)
        self.assertIsNone(store.read("svc", "kisi"))
        store.write("svc", "kisi", FAKE_TOKEN)
        self.assertEqual(api.creds["svc"]["blob"], FAKE_TOKEN.encode("utf-16-le"))
        self.assertEqual(api.creds["svc"]["type"], 1)      # CRED_TYPE_GENERIC
        self.assertEqual(api.creds["svc"]["persist"], 2)   # CRED_PERSIST_LOCAL_MACHINE
        self.assertEqual(store.read("svc", "kisi"), FAKE_TOKEN)
        self.assertTrue(store.delete("svc", "kisi"))
        self.assertFalse(store.delete("svc", "kisi"))

    def test_errors(self):
        api = FakeWinApi()
        api.fail = 5  # access denied
        store = keychain.WindowsCredentialManager(api)
        for call in (lambda: store.read("s", "a"), lambda: store.write("s", "a", FAKE_TOKEN),
                     lambda: store.delete("s", "a")):
            with self.assertRaises(keychain.TokenError):
                call()

    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_real_credential_manager_round_trip(self):
        store = keychain.WindowsCredentialManager()
        svc = "word-bridge-test-servisi-silinecek"
        try:
            store.write(svc, "kisi", FAKE_TOKEN)
            self.assertEqual(store.read(svc, "kisi"), FAKE_TOKEN)
        finally:
            store.delete(svc, "kisi")
        self.assertIsNone(store.read(svc, "kisi"))


class BackendChoiceTests(unittest.TestCase):
    def test_platforms(self):
        self.assertIsInstance(keychain.default_backend("darwin"), keychain.MacKeychain)
        self.assertIsInstance(keychain.default_backend("linux"), keychain.LinuxSecretService)
        self.assertIsInstance(keychain.default_backend("freebsd13"), keychain.NoStore)
        with self.assertRaises(keychain.StoreUnavailable):
            keychain.default_backend("freebsd13").read("s", "a")


class ReadAndMigrateTests(unittest.TestCase):
    def tearDown(self):
        logutil.clear_secrets()

    def test_new_name_read_and_masked(self):
        store = MemoryStore({NEW: FAKE_TOKEN})
        self.assertEqual(keychain.read_token(store, "kisi"), FAKE_TOKEN)
        self.assertEqual(logutil.redact(f"x {FAKE_TOKEN} y"), "x *** y")
        self.assertNotIn(("read", keychain.LEGACY_SERVICE), store.log)

    def test_missing_everywhere(self):
        with self.assertRaises(keychain.TokenMissing) as ctx:
            keychain.read_token(MemoryStore(), "kisi")
        self.assertIn("token'ını kaydet", str(ctx.exception))
        self.assertNotIn("scripts", str(ctx.exception))

    def test_successful_migration(self):
        store = MemoryStore({OLD: FAKE_TOKEN})
        with CaptureLog() as cap:
            self.assertEqual(keychain.read_token(store, "kisi"), FAKE_TOKEN)
        self.assertEqual(store.items, {NEW: FAKE_TOKEN})
        self.assertIn("moved", cap.text)
        self.assertNotIn(FAKE_TOKEN, cap.text)
        # Order: write new, read it back, only then delete old.
        tail = store.log[-3:]
        self.assertEqual(tail, [("write", keychain.SERVICE), ("read", keychain.SERVICE),
                                ("delete", keychain.LEGACY_SERVICE)])
        # The next read uses the new name only.
        store.log.clear()
        self.assertEqual(keychain.read_token(store, "kisi"), FAKE_TOKEN)
        self.assertEqual(store.log, [("read", keychain.SERVICE)])

    def test_write_failure_leaves_old_alone(self):
        store = MemoryStore({OLD: FAKE_TOKEN}, fail_write=True)
        with CaptureLog() as cap:
            self.assertEqual(keychain.read_token(store, "kisi"), FAKE_TOKEN)
        self.assertEqual(store.items, {OLD: FAKE_TOKEN})
        self.assertNotIn(("delete", keychain.LEGACY_SERVICE), store.log)
        self.assertNotIn(FAKE_TOKEN, cap.text)

    def test_readback_mismatch_leaves_old_alone(self):
        store = MemoryStore({OLD: FAKE_TOKEN}, corrupt_readback=True)
        self.assertEqual(keychain.read_token(store, "kisi"), FAKE_TOKEN)
        self.assertIn(OLD, store.items)
        self.assertNotIn(("delete", keychain.LEGACY_SERVICE), store.log)

    def test_both_present_old_untouched(self):
        store = MemoryStore({NEW: FAKE_TOKEN, OLD: OTHER_TOKEN})
        self.assertEqual(keychain.read_token(store, "kisi"), FAKE_TOKEN)
        self.assertEqual(store.items, {NEW: FAKE_TOKEN, OLD: OTHER_TOKEN})
        self.assertEqual(store.log, [("read", keychain.SERVICE)])

    def test_delete_failure_after_copy_still_works(self):
        store = MemoryStore({OLD: FAKE_TOKEN}, fail_delete=True)
        self.assertEqual(keychain.read_token(store, "kisi"), FAKE_TOKEN)
        self.assertEqual(store.items[NEW], FAKE_TOKEN)

    def test_switch_acts_as_missing_without_asking(self):
        store = MemoryStore({NEW: FAKE_TOKEN})
        with mock.patch.dict(os.environ, {keychain.SIMULATE_MISSING_ENV: "1"}):
            with self.assertRaises(keychain.TokenMissing):
                keychain.read_token(store, "kisi")
        self.assertEqual(store.log, [])


class SaveAndDeleteTests(unittest.TestCase):
    def tearDown(self):
        logutil.clear_secrets()

    def test_save_reads_back_and_removes_old(self):
        store = MemoryStore({OLD: OTHER_TOKEN})
        with CaptureLog() as cap:
            keychain.save_token(f" {FAKE_TOKEN} ", store, "kisi")
        self.assertEqual(store.items, {NEW: FAKE_TOKEN})
        self.assertNotIn(FAKE_TOKEN, cap.text)

    def test_save_readback_mismatch_is_error(self):
        with self.assertRaises(keychain.TokenError):
            keychain.save_token(FAKE_TOKEN, MemoryStore(corrupt_readback=True), "kisi")

    def test_save_rejects_bad_shape_before_store(self):
        store = MemoryStore()
        with self.assertRaises(keychain.InvalidToken):
            keychain.save_token("nope", store, "kisi")
        self.assertEqual(store.log, [])

    def test_delete_both_names(self):
        store = MemoryStore({NEW: FAKE_TOKEN, OLD: OTHER_TOKEN})
        self.assertTrue(keychain.delete_token(store, "kisi"))
        self.assertEqual(store.items, {})
        self.assertFalse(keychain.delete_token(store, "kisi"))


class CheckAndSaveTests(unittest.TestCase):
    def tearDown(self):
        logutil.clear_secrets()

    def factory(self, fake):
        return lambda token: Client(token, transport=fake, sleep=lambda s: None)

    def test_valid_token_saved_and_only_level_returned(self):
        fake, store = FakeWaniKani(), MemoryStore()
        with mock.patch.object(keychain.getpass, "getuser", return_value="kisi"), CaptureLog() as cap:
            info = service.check_and_save_token(FAKE_TOKEN, self.factory(fake), backend=store)
        self.assertEqual(info, {"level": 7, "max_level_granted": 60})
        self.assertEqual(fake.paths(), ["user"])
        self.assertEqual(store.items, {NEW: FAKE_TOKEN})
        self.assertNotIn(FAKE_TOKEN, cap.text)

    def test_rejected_token_not_saved(self):
        fake, store = FakeWaniKani(), MemoryStore()
        fake.script = [Response(401, {}, b"{}")]
        from addon.core.wanikani_client import AuthError
        with self.assertRaises(AuthError):
            service.check_and_save_token(FAKE_TOKEN, self.factory(fake), backend=store)
        self.assertEqual(store.items, {})
        self.assertEqual(store.log, [])

    def test_bad_shape_never_reaches_wanikani(self):
        fake, store = FakeWaniKani(), MemoryStore()
        with self.assertRaises(keychain.InvalidToken):
            service.check_and_save_token("yanlis", self.factory(fake), backend=store)
        self.assertEqual(fake.requests, [])


if __name__ == "__main__":
    unittest.main()
