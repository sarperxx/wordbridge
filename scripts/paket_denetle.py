"""Check the contents of a Word Bridge package (.ankiaddon = zip).

Used by paketle.sh and by tests/test_package.py. Usage:
    python3 -I scripts/paket_denetle.py <zip file>
Prints every problem and exits 1 if there is any. Pure standard library.
"""

from __future__ import annotations

import re
import sys
import zipfile

REQUIRED = ("manifest.json", "__init__.py", "config.json", "config.md", "LICENSE.txt",
            "user_files/README.txt")
FORBIDDEN = re.compile(
    r"(^|/)(__pycache__/|meta\.json$|\.env|\.DS_Store$)|\.(sqlite3?|db|log|pyc|token)$", re.I)
TOKEN_LIKE = re.compile(rb"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
BEARER = re.compile(rb"Bearer +[A-Za-z0-9_-]{16,}")


def check_names(names: list[str]) -> list[str]:
    problems = []
    files = [n for n in names if not n.endswith("/")]
    for required in REQUIRED:
        if required not in files:
            problems.append(f"missing: {required}")
    for name in files:
        if FORBIDDEN.search(name):
            problems.append(f"must not be in the package: {name}")
        elif name.startswith("user_files/") and name != "user_files/README.txt":
            problems.append(f"only user_files/README.txt may be in the package: {name}")
        elif name.startswith("/") or ".." in name.split("/"):
            problems.append(f"unsafe path: {name}")
    return problems


def check_contents(read) -> list[str]:
    """read(name) -> bytes for every file in the package."""
    problems = []
    for name, data in read():
        if TOKEN_LIKE.search(data):
            problems.append(f"token-like UUID in {name}")
        if BEARER.search(data):
            problems.append(f"'Bearer <token>' in {name}")
    return problems


def check_zip(path: str) -> list[str]:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        problems = check_names(names)
        problems += check_contents(lambda: ((n, z.read(n)) for n in names if not n.endswith("/")))
    return problems


if __name__ == "__main__":
    found = check_zip(sys.argv[1])
    for p in found:
        print("PROBLEM:", p)
    sys.exit(1 if found else 0)
