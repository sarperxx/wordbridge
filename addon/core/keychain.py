"""The WaniKani token in the operating system's secret store.

macOS: Keychain (`/usr/bin/security`). Windows: Credential Manager (advapi32 via
ctypes, no extra package). Linux: Secret Service (`secret-tool`); if it is not
available the token is not saved anywhere (user decision, 2026-12-04).

The token is never logged, printed, or written to a file; it is registered with
logutil so it is masked if it ever ends up in a log line. On macOS it is passed to
`security` on standard input, never on the command line (where `ps` would show it).

The service name was `kelime-koprusu-wanikani` before the public release; a token
stored under it is moved once to `word-bridge-wanikani` (read_token).
"""

from __future__ import annotations

import getpass
import logging
import os
import re
import shutil
import subprocess
import sys
from typing import Callable, Optional

from ..i18n import tr
from ..logutil import register_secret

SERVICE = "word-bridge-wanikani"
LEGACY_SERVICE = "kelime-koprusu-wanikani"
LABEL = "Word Bridge - WaniKani API token"
SECURITY = "/usr/bin/security"
NOT_FOUND_EXIT = 44  # `security`: "The specified item could not be found in the keychain."
TIMEOUT = 10

# Test switch: start Anki with this set to 1 and the add-on acts as
# if no token were stored. The secret store is not even asked; the token is untouched.
SIMULATE_MISSING_ENV = "WORD_BRIDGE_SIMULATE_NO_TOKEN"


# WaniKani API v2 personal access tokens are UUIDs. Checking the shape also keeps
# anything that could be read as a command out of `security -i`.
_TOKEN_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")

log = logging.getLogger("word_bridge")

Runner = Callable[..., subprocess.CompletedProcess]


class TokenError(Exception):
    """The token could not be read or stored."""


class TokenMissing(TokenError):
    """No token is stored."""


class StoreUnavailable(TokenError):
    """This computer has no usable secret store; the token is not saved."""


class InvalidToken(TokenError):
    """The text does not look like a WaniKani API token."""


def normalize_token(text: str) -> str:
    """Strip the pasted text and check its shape. Never puts the text in the error."""
    token = (text or "").strip()
    if not _TOKEN_RE.fullmatch(token):
        raise InvalidToken(tr("token.bad_shape"))
    return token.lower()


# --- backends ------------------------------------------------------------------
# read() returns None when nothing is stored; write() and delete() raise TokenError.
# Error messages never contain program output: it could hold the secret.


class MacKeychain:
    name = "macOS Keychain"

    def __init__(self, runner: Runner = subprocess.run) -> None:
        self._run = runner

    def _call(self, args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess:
        try:
            return self._run(args, input=stdin, capture_output=True, text=True, timeout=TIMEOUT)
        except (OSError, subprocess.SubprocessError) as exc:
            raise TokenError(tr("store.mac_unreachable", error=type(exc).__name__)) from None

    def read(self, service: str, account: str) -> Optional[str]:
        r = self._call([SECURITY, "find-generic-password", "-a", account, "-s", service, "-w"])
        if r.returncode == NOT_FOUND_EXIT:
            return None
        if r.returncode != 0:
            raise TokenError(tr("store.mac_read", code=r.returncode))
        return (r.stdout or "").strip() or None

    def write(self, service: str, account: str, token: str) -> None:
        if not _TOKEN_RE.fullmatch(token) or '"' in account or "\\" in account:
            raise TokenError(tr("store.mac_write_invalid"))
        # `security -i` reads the command from standard input: the token is not
        # on any command line. -U updates an existing item.
        command = (
            f'add-generic-password -U -a "{account}" -s "{service}" '
            f'-l "{LABEL}" -w "{token}"\n'
        )
        r = self._call([SECURITY, "-i"], stdin=command)
        if r.returncode != 0:
            raise TokenError(tr("store.mac_write", code=r.returncode))

    def delete(self, service: str, account: str) -> bool:
        r = self._call([SECURITY, "delete-generic-password", "-a", account, "-s", service])
        if r.returncode == NOT_FOUND_EXIT:
            return False
        if r.returncode != 0:
            raise TokenError(tr("store.mac_delete", code=r.returncode))
        return True


class LinuxSecretService:
    name = "Secret Service"

    def __init__(self, runner: Runner = subprocess.run,
                 which: Callable[[str], Optional[str]] = shutil.which) -> None:
        self._run = runner
        self._which = which

    def _call(self, args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess:
        tool = self._which("secret-tool")
        if not tool:
            raise StoreUnavailable(tr("store.linux_unavailable"))
        try:
            return self._run([tool, *args], input=stdin, capture_output=True, text=True,
                             timeout=TIMEOUT)
        except (OSError, subprocess.SubprocessError) as exc:
            raise StoreUnavailable(
                tr("store.linux_unreachable", error=type(exc).__name__) + tr("store.linux_unavailable")
            ) from None

    def read(self, service: str, account: str) -> Optional[str]:
        r = self._call(["lookup", "service", service, "account", account])
        # secret-tool exits 1 with no output when nothing matches.
        token = (r.stdout or "").strip()
        if r.returncode == 0 and token:
            return token
        if r.returncode in (0, 1) and not (r.stderr or "").strip():
            return None
        raise StoreUnavailable(tr("store.linux_read", code=r.returncode) + tr("store.linux_unavailable"))

    def write(self, service: str, account: str, token: str) -> None:
        r = self._call(["store", f"--label={LABEL}", "service", service, "account", account],
                       stdin=token)
        if r.returncode != 0:
            raise StoreUnavailable(tr("store.linux_write", code=r.returncode)
                                   + tr("store.linux_unavailable"))

    def delete(self, service: str, account: str) -> bool:
        existed = self.read(service, account) is not None
        r = self._call(["clear", "service", service, "account", account])
        if r.returncode != 0 and existed:
            raise TokenError(tr("store.linux_delete", code=r.returncode))
        return existed


class WindowsCredentialManager:
    """Generic credentials in the Windows Credential Manager, target = service name."""

    name = "Windows Credential Manager"
    CRED_TYPE_GENERIC = 1
    CRED_PERSIST_LOCAL_MACHINE = 2
    ERROR_NOT_FOUND = 1168

    def __init__(self, api=None) -> None:
        self._api = api if api is not None else _WinCredApi()

    def read(self, service: str, account: str) -> Optional[str]:
        ok, blob, err = self._api.read(service, self.CRED_TYPE_GENERIC)
        if not ok:
            if err == self.ERROR_NOT_FOUND:
                return None
            raise TokenError(tr("store.win_read", code=err))
        try:
            return blob.decode("utf-16-le").strip() or None
        except UnicodeDecodeError:
            raise TokenError(tr("store.win_decode")) from None

    def write(self, service: str, account: str, token: str) -> None:
        ok, err = self._api.write(service, account, LABEL, token.encode("utf-16-le"),
                                  self.CRED_TYPE_GENERIC, self.CRED_PERSIST_LOCAL_MACHINE)
        if not ok:
            raise TokenError(tr("store.win_write", code=err))

    def delete(self, service: str, account: str) -> bool:
        ok, err = self._api.delete(service, self.CRED_TYPE_GENERIC)
        if ok:
            return True
        if err == self.ERROR_NOT_FOUND:
            return False
        raise TokenError(tr("store.win_delete", code=err))


class _WinCredApi:
    """Thin ctypes wrapper around CredReadW / CredWriteW / CredDeleteW / CredFree."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        class CREDENTIALW(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD),
                ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR),
                ("LastWritten", FILETIME),
                ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR),
                ("UserName", wintypes.LPWSTR),
            ]

        self._ctypes = ctypes
        self._CREDENTIALW = CREDENTIALW
        advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        PCRED = ctypes.POINTER(CREDENTIALW)
        self._read = advapi.CredReadW
        self._read.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                               ctypes.POINTER(PCRED)]
        self._read.restype = wintypes.BOOL
        self._write = advapi.CredWriteW
        self._write.argtypes = [PCRED, wintypes.DWORD]
        self._write.restype = wintypes.BOOL
        self._delete = advapi.CredDeleteW
        self._delete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._delete.restype = wintypes.BOOL
        self._free = advapi.CredFree
        self._free.argtypes = [ctypes.c_void_p]
        self._free.restype = None
        self._PCRED = PCRED

    def read(self, target: str, cred_type: int):
        ct = self._ctypes
        pcred = self._PCRED()
        if not self._read(target, cred_type, 0, ct.byref(pcred)):
            return False, b"", ct.get_last_error()
        try:
            cred = pcred.contents
            blob = ct.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
        finally:
            self._free(pcred)
        return True, blob, 0

    def write(self, target: str, user: str, comment: str, blob: bytes, cred_type: int,
              persist: int):
        ct = self._ctypes
        buf = (ct.c_ubyte * len(blob)).from_buffer_copy(blob)
        cred = self._CREDENTIALW()
        cred.Type = cred_type
        cred.TargetName = target
        cred.Comment = comment
        cred.CredentialBlobSize = len(blob)
        cred.CredentialBlob = ct.cast(buf, ct.POINTER(ct.c_ubyte))
        cred.Persist = persist
        cred.UserName = user
        if not self._write(ct.byref(cred), 0):
            return False, ct.get_last_error()
        return True, 0

    def delete(self, target: str, cred_type: int):
        ct = self._ctypes
        if not self._delete(target, cred_type, 0):
            return False, ct.get_last_error()
        return True, 0


class NoStore:
    name = "no store"

    def _fail(self, *_a):
        raise StoreUnavailable(tr("store.none"))

    read = write = delete = _fail


def default_backend(platform: str | None = None):
    platform = platform or sys.platform
    if platform == "darwin":
        return MacKeychain()
    if platform == "win32":
        return WindowsCredentialManager()
    if platform.startswith("linux"):
        return LinuxSecretService()
    return NoStore()


# --- public API ----------------------------------------------------------------


def _account(account: str | None) -> str:
    return account or getpass.getuser()


def read_token(backend=None, account: str | None = None) -> str:
    """Return the stored token. A token found only under the old service name is
    moved to the new one once; if moving fails the old entry is left alone and
    the token is still returned."""
    if os.environ.get(SIMULATE_MISSING_ENV) == "1":
        raise TokenMissing(tr("token.missing"))
    backend = backend or default_backend()
    account = _account(account)
    token = backend.read(SERVICE, account)
    if token:
        register_secret(token)
        return token
    legacy = backend.read(LEGACY_SERVICE, account)
    if not legacy:
        raise TokenMissing(tr("token.missing"))
    register_secret(legacy)
    migrate(backend, account, legacy)
    return legacy


def migrate(backend, account: str, token: str) -> bool:
    """Old service name → new: write, read back and compare, then delete the old
    entry. Any failure leaves the old entry untouched. The token is never logged."""
    try:
        backend.write(SERVICE, account, token)
        if backend.read(SERVICE, account) != token:
            log.warning("Token not moved: the new entry read back differently; the old entry stays.")
            return False
    except TokenError as exc:
        log.warning("Token not moved (%s); the old entry stays.", exc)
        return False
    try:
        backend.delete(LEGACY_SERVICE, account)
    except TokenError as exc:
        log.warning("Token moved to the new name; the old entry could not be deleted (%s).", exc)
        return True
    log.info("Token moved in the password store from %s to %s.", LEGACY_SERVICE, SERVICE)
    return True


def save_token(token: str, backend=None, account: str | None = None) -> None:
    """Store an already-checked token and read it back to make sure it is there."""
    token = normalize_token(token)
    register_secret(token)
    backend = backend or default_backend()
    account = _account(account)
    backend.write(SERVICE, account, token)
    if backend.read(SERVICE, account) != token:
        raise TokenError(tr("token.readback_failed"))
    # The old entry would only confuse a later read; it is no longer needed.
    try:
        backend.delete(LEGACY_SERVICE, account)
    except TokenError as exc:
        log.warning("The token entry under the old name could not be deleted (%s).", exc)
    log.info("Token saved to the password store (%s).", getattr(backend, "name", "?"))


def delete_token(backend=None, account: str | None = None) -> bool:
    """Remove the token under both service names. True if anything was removed."""
    backend = backend or default_backend()
    account = _account(account)
    removed = backend.delete(SERVICE, account)
    removed = backend.delete(LEGACY_SERVICE, account) or removed
    log.info("Token deleted from the password store: %s.", "yes" if removed else "nothing stored")
    return removed
