import unittest

from poc.dt_backend import approval_rejection, uses_stored_pairing


class PairingRejectionTests(unittest.TestCase):
    def test_saved_pairing_refused_is_reported_so_the_app_can_forget_it(self):
        options = {"approvalPrefixPath": "/pairings/AABBCCDDEEFF-14220000/pairing-prefix.bin"}
        message, refused = approval_rejection(0x11, b"\0" * 32, options)
        self.assertTrue(refused)
        self.assertIn("Stored pairing may be for a different PSN user", message)
        message, refused = approval_rejection(0x05, b"\0" * 32, options)
        self.assertTrue(refused)
        self.assertIn("pair this PS5 again", message)

    def test_an_account_id_or_a_template_never_forgets_a_pairing(self):
        with_account = {"approvalPrefixPath": "/pairing-prefix.bin", "accountId": "1234567890"}
        self.assertFalse(uses_stored_pairing(with_account))
        self.assertFalse(approval_rejection(0x11, b"\0" * 32, with_account)[1])
        self.assertFalse(approval_rejection(0x11, None, {"approvalPrefixPath": "/pairing-prefix.bin"})[1])
        self.assertFalse(approval_rejection(0x11, b"\0" * 32, {})[1])


if __name__ == "__main__":
    unittest.main()
