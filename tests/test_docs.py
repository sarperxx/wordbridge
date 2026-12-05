"""User-facing documents are English, say "unofficial" first, and hold nothing personal."""

import os
import re
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
PUBLIC_DOCS = ("README.md", "INSTALL.md", "CHANGELOG.md", "docs/ankiweb-description.html",
               "addon/config.md", "addon/user_files/README.txt")
GENERIC_PERSONAL = r"/Users/|C:\\Users|@gmail|MacBook|Mining Deck|Kiku|Kaishi|Migaku"
# Names and the like are kept out of the public repository: the maintainer's
# private copy has a pattern file next to the code; without it only generic checks run.
PRIVATE_PATTERNS = os.path.join(ROOT, "private", "personal-patterns.txt")


def personal_regex():
    parts = [GENERIC_PERSONAL]
    if os.path.exists(PRIVATE_PATTERNS):
        with open(PRIVATE_PATTERNS, encoding="utf-8") as f:
            parts += [line.strip() for line in f if line.strip() and not line.startswith("#")]
    return re.compile("|".join(parts), re.I)


PERSONAL = personal_regex()
TURKISH_LETTERS = re.compile(r"[ğüşıöçĞÜŞİÖÇ]")


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


REPO_URL = "https://github.com/sarperxx/wordbridge"


class LinkTests(unittest.TestCase):
    def test_links_point_to_the_public_repository(self):
        import json
        self.assertIn(REPO_URL, read("README.md"))
        self.assertIn(REPO_URL + "/issues", read("INSTALL.md"))
        self.assertIn(f'href="{REPO_URL}"', read("docs/ankiweb-description.html"))
        self.assertEqual(json.loads(read("addon/manifest.json"))["homepage"], REPO_URL)

    def test_no_placeholder_left(self):
        for name in PUBLIC_DOCS:
            self.assertNotIn("GITHUB_LINK", read(name), name)
            for url in re.findall(r"https://github\.com/[^\s)\"<]+", read(name)):
                self.assertTrue(url.startswith(REPO_URL), f"{name}: {url}")


class PublicDocsTests(unittest.TestCase):
    def test_english_and_nothing_personal(self):
        for name in PUBLIC_DOCS:
            text = read(name)
            self.assertIsNone(TURKISH_LETTERS.search(text), name)
            self.assertIsNone(PERSONAL.search(text), name)

    def test_unofficial_stated_first(self):
        # WaniKani rule: the description must say up front that it is unofficial.
        for name in ("README.md", "INSTALL.md", "docs/ankiweb-description.html"):
            head = read(name)[:400].lower()
            self.assertIn("unofficial", head, name)
            self.assertIn("not affiliated" if name == "INSTALL.md" else "not made", head, name)

    def test_product_name_has_no_wanikani(self):
        title = read("README.md").splitlines()[0]
        name = title.lstrip("# ").split("—")[0].strip()
        self.assertEqual(name, "Word Bridge")
        self.assertIn("unofficial", title)

    def test_menu_names_in_docs_exist(self):
        from addon.strings import STRINGS
        english = {e["en"].rstrip("…") for e in STRINGS.values()}
        for name in ("README.md", "INSTALL.md"):
            for item in re.findall(r"Tools → Word Bridge → ([^*\n]+?)\*\*", read(name)):
                self.assertIn(item.strip().rstrip("…"), english, f"{name}: {item}")


if __name__ == "__main__":
    unittest.main()
