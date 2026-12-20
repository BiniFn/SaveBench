"""Fail-closed access to the operating system's native credential store.

Only the explicitly selected native backend for the current OS is used:
macOS Keychain, Windows Credential Manager, or Linux Secret Service. Keyring's
automatic backend discovery is deliberately not used because it can select a
file or other non-native backend. If the native backend cannot be imported or
used, callers get an error and must not fall back to storing credentials in a
configuration file.

The optional ``_backend`` constructor argument exists for isolated unit tests.
Production callers should use the default constructor.
"""

from __future__ import annotations

import hmac
import importlib
import sys
import threading


SERVICE = "SaveBench GarlicSaves linked accounts"
MAX_ACCOUNT_ID = 256
MAX_SECRET_LENGTH = 8192
_PROBE_ID = "__savebench_secure_store_probe__"


class SecureStoreError(RuntimeError):
    """A secure credential-store operation could not be completed."""


class SecureStoreUnavailable(SecureStoreError):
    """The native credential store is missing, locked, or inaccessible."""


class SecureStoreOperationError(SecureStoreError):
    """A read, write, or delete operation failed."""


def _platform_name(value=None):
    value = sys.platform if value is None else value
    if value == "darwin":
        return "darwin"
    if value == "win32":
        return "win32"
    if isinstance(value, str) and value.startswith("linux"):
        return "linux"
    raise SecureStoreUnavailable("SaveBench secure credential storage is unsupported on this platform.")


def _native_backend(platform=None, import_module=importlib.import_module):
    """Build one known native backend, without consulting keyring's global config."""
    system = _platform_name(platform)
    targets = {
        "darwin": ("keyring.backends.macOS", "Keyring"),
        "win32": ("keyring.backends.Windows", "WinVaultKeyring"),
        "linux": ("keyring.backends.SecretService", "Keyring"),
    }
    module_name, class_name = targets[system]
    try:
        module = import_module(module_name)
        backend_class = getattr(module, class_name)
        backend = backend_class()
    except Exception:
        # Backend exceptions may include implementation-specific detail. Do not
        # surface it to logs or the UI, and never retry through a weaker backend.
        raise SecureStoreUnavailable("The native secure credential store is unavailable.") from None
    if type(backend).__module__ != module_name:
        raise SecureStoreUnavailable("The native secure credential store backend could not be verified.")
    return backend


def _validate_name(value, what):
    if (not isinstance(value, str) or not value or len(value) > MAX_ACCOUNT_ID
            or any(ord(ch) < 0x20 or ord(ch) == 0x7f for ch in value)):
        raise ValueError("%s must be non-empty text without control characters (max %d characters)."
                         % (what, MAX_ACCOUNT_ID))
    return value


class SecureCredentialStore:
    """Store account secrets in the explicitly chosen native system store.

    ``account_id`` is a non-secret stable identifier (for example a local UUID).
    ``secret`` may contain the account's worker key and installation ID encoded
    by the caller. Nothing in this class writes a secret to disk itself.
    """

    def __init__(self, service=SERVICE, *, platform=None, _backend=None):
        self.service = _validate_name(service, "service")
        self.backend = _backend if _backend is not None else _native_backend(platform)
        if not all(callable(getattr(self.backend, method, None))
                   for method in ("get_password", "set_password", "delete_password")):
            raise SecureStoreUnavailable("The secure credential store backend is incomplete.")
        self._lock = threading.RLock()

    @staticmethod
    def _account_id(account_id):
        return _validate_name(account_id, "account ID")

    def check(self):
        """Return True if the selected native backend can be reached right now."""
        try:
            with self._lock:
                value = self.backend.get_password(self.service, _PROBE_ID)
            if value is not None and not isinstance(value, str):
                raise TypeError("unexpected credential value")
            return True
        except Exception:
            raise SecureStoreUnavailable("The native secure credential store is unavailable.") from None

    def get(self, account_id):
        account_id = self._account_id(account_id)
        try:
            with self._lock:
                value = self.backend.get_password(self.service, account_id)
        except Exception:
            raise SecureStoreOperationError("Could not read the account credential from secure storage.") from None
        if value is not None and not isinstance(value, str):
            raise SecureStoreOperationError("Secure storage returned an invalid credential value.")
        return value

    def set(self, account_id, secret):
        account_id = self._account_id(account_id)
        if not isinstance(secret, str) or not secret or len(secret) > MAX_SECRET_LENGTH:
            raise ValueError("secret must be non-empty text (max %d characters)." % MAX_SECRET_LENGTH)
        try:
            with self._lock:
                self.backend.set_password(self.service, account_id, secret)
                saved = self.backend.get_password(self.service, account_id)
        except Exception:
            raise SecureStoreOperationError("Could not write the account credential to secure storage.") from None
        if not isinstance(saved, str) or not hmac.compare_digest(saved, secret):
            raise SecureStoreOperationError("Secure storage did not confirm the account credential.")

    def delete(self, account_id):
        """Delete an account credential; return False if it was already absent."""
        account_id = self._account_id(account_id)
        try:
            with self._lock:
                existing = self.backend.get_password(self.service, account_id)
                if existing is None:
                    return False
                self.backend.delete_password(self.service, account_id)
                remaining = self.backend.get_password(self.service, account_id)
        except Exception:
            raise SecureStoreOperationError("Could not delete the account credential from secure storage.") from None
        if remaining is not None:
            raise SecureStoreOperationError("Secure storage did not confirm credential deletion.")
        return True


__all__ = [
    "SERVICE", "SecureCredentialStore", "SecureStoreError", "SecureStoreUnavailable",
    "SecureStoreOperationError",
]
