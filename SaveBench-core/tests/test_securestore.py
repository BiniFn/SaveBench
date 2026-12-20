"""The linked-account store uses an explicit native backend and fails closed."""

import types
import unittest

from engine import securestore as S


class MemoryBackend:
    def __init__(self):
        self.values = {}
        self.calls = []

    def get_password(self, service, account):
        self.calls.append(("get", service, account))
        return self.values.get((service, account))

    def set_password(self, service, account, secret):
        self.calls.append(("set", service, account))
        self.values[(service, account)] = secret

    def delete_password(self, service, account):
        self.calls.append(("delete", service, account))
        del self.values[(service, account)]


class SecureStoreOperations(unittest.TestCase):
    def setUp(self):
        self.backend = MemoryBackend()
        self.store = S.SecureCredentialStore(_backend=self.backend)

    def test_round_trip_and_delete(self):
        self.assertTrue(self.store.check())
        self.assertIsNone(self.store.get("linked-account-1"))
        self.store.set("linked-account-1", '{"workerKey":"secret","installationId":"install"}')
        self.assertEqual(self.store.get("linked-account-1"),
                         '{"workerKey":"secret","installationId":"install"}')
        self.assertTrue(self.store.delete("linked-account-1"))
        self.assertFalse(self.store.delete("linked-account-1"))

    def test_uses_service_and_account_as_native_store_identity(self):
        self.store.set("stable-id", "worker-key")
        self.assertIn(("set", S.SERVICE, "stable-id"), self.backend.calls)

    def test_invalid_ids_and_empty_secrets_are_rejected(self):
        for account_id in ("", "with\nnewline", "x" * (S.MAX_ACCOUNT_ID + 1), None):
            with self.subTest(account_id=account_id), self.assertRaises(ValueError):
                self.store.get(account_id)
        for secret in ("", None, "x" * (S.MAX_SECRET_LENGTH + 1)):
            with self.subTest(secret=secret), self.assertRaises(ValueError):
                self.store.set("account", secret)

    def test_backend_errors_are_redacted_and_fail_closed(self):
        class Broken(MemoryBackend):
            def set_password(self, service, account, secret):
                raise RuntimeError("backend echoed " + secret)

        store = S.SecureCredentialStore(_backend=Broken())
        with self.assertRaises(S.SecureStoreOperationError) as caught:
            store.set("account", "do-not-show-this")
        self.assertNotIn("do-not-show-this", str(caught.exception))

    def test_no_confirmed_write_is_an_error(self):
        class NullBackend(MemoryBackend):
            def set_password(self, service, account, secret):
                pass

        store = S.SecureCredentialStore(_backend=NullBackend())
        with self.assertRaises(S.SecureStoreOperationError):
            store.set("account", "worker-key")


class NativeBackendSelection(unittest.TestCase):
    def test_each_supported_platform_loads_only_its_native_backend(self):
        choices = (
            ("darwin", "keyring.backends.macOS", "Keyring"),
            ("win32", "keyring.backends.Windows", "WinVaultKeyring"),
            ("linux", "keyring.backends.SecretService", "Keyring"),
        )
        for system, module_name, class_name in choices:
            with self.subTest(system=system):
                calls = []

                class FakeNative(MemoryBackend):
                    pass

                FakeNative.__module__ = module_name
                module = types.SimpleNamespace(**{class_name: FakeNative})

                def importer(name):
                    calls.append(name)
                    return module

                backend = S._native_backend(system, import_module=importer)
                self.assertIsInstance(backend, FakeNative)
                self.assertEqual(calls, [module_name])

    def test_unknown_platform_fails_closed(self):
        with self.assertRaises(S.SecureStoreUnavailable):
            S.SecureCredentialStore(platform="freebsd")

    def test_missing_native_backend_fails_closed_without_fallback(self):
        calls = []

        def importer(name):
            calls.append(name)
            raise ImportError("not installed")

        with self.assertRaises(S.SecureStoreUnavailable):
            S._native_backend("darwin", import_module=importer)
        self.assertEqual(calls, ["keyring.backends.macOS"])

    def test_wrong_backend_module_is_rejected(self):
        class NonNative(MemoryBackend):
            pass

        module = types.SimpleNamespace(Keyring=NonNative)
        with self.assertRaises(S.SecureStoreUnavailable):
            S._native_backend("darwin", import_module=lambda _: module)


if __name__ == "__main__":
    unittest.main()
