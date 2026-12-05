"""What goes into word-bridge.ankiaddon (checked by scripts/paket_denetle.py)."""

import os
import runpy
import subprocess
import tempfile
import unittest
import zipfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
checker = runpy.run_path(os.path.join(ROOT, "scripts", "paket_denetle.py"))
check_names, check_zip = checker["check_names"], checker["check_zip"]
GOOD = ["manifest.json", "__init__.py", "config.json", "config.md", "LICENSE.txt", "user_files/", "user_files/README.txt",
        "core/", "core/keychain.py"]


def package_files() -> list[str]:
    """Files git would put in the package once committed (tracked + new, not ignored)."""
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "addon"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [line[len("addon/"):] for line in out.splitlines()
            if line and os.path.exists(os.path.join(ROOT, line))]


class CheckerTests(unittest.TestCase):
    def test_good_list(self):
        self.assertEqual(check_names(GOOD), [])

    def test_bad_entries_caught(self):
        for bad in ("__pycache__/main.cpython-315.pyc", "core/__pycache__/x.pyc", "main.pyc", "meta.json",
                    "user_files/wanikani-cache.sqlite", "user_files/word-bridge.log",
                    "user_files/write-approvals.json", ".env", "x.token", "../evil.py", ".DS_Store"):
            self.assertTrue(check_names(GOOD + [bad]), bad)

    def test_missing_required(self):
        self.assertIn("missing: user_files/README.txt",
                      check_names([n for n in GOOD if not n.startswith("user_files")]))

    def test_token_in_content_caught(self):
        fake = "-".join(["0f0e0d0c", "1b1a", "4c2d", "8e3f", "a0b1c2d3e4f5"])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "p.ankiaddon")
            with zipfile.ZipFile(path, "w") as z:
                for name in GOOD:
                    if not name.endswith("/"):
                        z.writestr(name, "x")
                z.writestr("core/oops.py", f"TOKEN = '{fake}'")
            self.assertTrue(any("token-like" in p for p in check_zip(path)))


class LicenseTests(unittest.TestCase):
    """AnkiWeb terms, "Sharing Add-ons": add-ons must be AGPL3 or a compatible license, and an
    unstated license is assumed to be AGPL3. MIT is stated in the package and on the AnkiWeb page."""

    def read(self, *parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
            return f.read()

    def test_package_license_is_the_repository_license(self):
        self.assertEqual(self.read("addon", "LICENSE.txt"), self.read("LICENSE"))
        self.assertTrue(self.read("LICENSE").startswith("MIT License"))

    def test_ankiweb_description_states_the_license(self):
        self.assertIn("<b>License:</b> MIT", self.read("docs", "ankiweb-description.html"))


class RealPackageTests(unittest.TestCase):
    def test_package_from_the_repository_passes(self):
        files = package_files()
        self.assertIn("user_files/README.txt", files)
        self.assertFalse([f for f in files if f.startswith("user_files/") and f != "user_files/README.txt"])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "word-bridge.ankiaddon")
            with zipfile.ZipFile(path, "w") as z:
                for name in files:
                    z.write(os.path.join(ROOT, "addon", name), name)
            self.assertEqual(check_zip(path), [])

    def test_private_files_are_ignored_by_git(self):
        for name in ("addon/user_files/write-approvals.json", "addon/user_files/wanikani-cache.sqlite",
                     "addon/user_files/word-bridge.log", "addon/meta.json", "addon/__pycache__/x.pyc"):
            r = subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT)
            self.assertEqual(r.returncode, 0, f"git'e girebilir: {name}")


if __name__ == "__main__":
    unittest.main()
