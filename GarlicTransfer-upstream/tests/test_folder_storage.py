import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import test_console_manifest_flow as flow
from poc.dt_console_manifest import load_console_manifest, manifest_inventory, write_console_manifest
from poc.dt_console_upload import create_console_metadata
from poc.dt_storage import storage_groups, storage_inventory


class FolderStorageTests(unittest.TestCase):
    # Function = Folder Fixture
    def setUp(self):
        self.fixture = flow.ConsoleManifestFlowTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.library
        self.handle = self.fixture.source
        self.key = f"{flow.ACCOUNT}/PPSA12345"
        self.folder = self.root / "Saves" / flow.ACCOUNT / "PPSA12345"
        self.folder.mkdir(parents=True)
        (self.folder / "sdimg_DATA").write_bytes(b"current-save")

    def test_old_profiles_without_or_with_malformed_save_catalogues_are_read_without_writing(self):
        path = self.handle / "manifest.json"
        original = load_console_manifest(self.handle)
        for old_saves in ({"obsolete": None}, ["invalid old catalogue"], None):
            with self.subTest(old_saves=old_saves):
                document = {**original, "version": 1}
                if old_saves is not None:
                    document["saves"] = old_saves
                path.write_text(json.dumps(document))
                before = path.read_bytes()
                loaded = load_console_manifest(self.handle)
                self.assertEqual(set(loaded), {"format", "version", "consoleId", "deviceInfo", "users"})
                self.assertEqual(loaded["version"], 2)
                self.assertEqual(loaded["users"], original["users"])
                self.assertEqual(loaded["deviceInfo"], original["deviceInfo"])
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual([item["title"] for item in manifest_inventory(self.handle)["entries"]], ["PPSA12345"])

    def test_profile_write_retains_identity_and_registry_but_removes_save_catalogue(self):
        document = load_console_manifest(self.handle)
        users = document["users"]
        devices = document["deviceInfo"]
        document.update(version=1, saves={"old": {"revision": 999}}, ignoredCatalogue=["old"])
        write_console_manifest(self.handle, document)
        stored = json.loads((self.handle / "manifest.json").read_text())
        self.assertEqual(set(stored), {"format", "version", "consoleId", "deviceInfo", "users"})
        self.assertEqual((stored["version"], stored["users"], stored["deviceInfo"]), (2, users, devices))
        self.assertEqual(stored["users"][flow.SOURCE_USER]["registry"], {"0x8c0": b"JP\0".hex()})

    def test_local_listing_and_selection_never_read_console_profiles(self):
        (self.handle / "manifest.json").write_text("not readable JSON")
        with patch.object(Path, "read_text", side_effect=AssertionError("Local files must not open console profiles")):
            self.assertEqual(storage_inventory(self.root), {"entryIds": [self.key], "warnings": []})
            group = storage_groups(self.root, [self.key])[0]
        self.assertEqual([suffix for _, suffix in group["files"]], ["sdimg_DATA"])
        self.assertEqual((self.handle / "manifest.json").read_text(), "not readable JSON")

    def test_stale_ninth_slot_does_not_hide_the_remaining_files(self):
        for index in range(1, 8):
            (self.folder / f"sdimg_SLOT{index}").write_bytes(bytes([index]))
        document = load_console_manifest(self.handle)
        document.update(version=1, saves={"legacy": {"accountId": flow.ACCOUNT, "titleId": "PPSA12345",
            "complete": False, "revision": 999, "files": [{"file": "sdimg_REMOVED_SLOT9"}]}})
        path = self.handle / "manifest.json"
        path.write_text(json.dumps(document))
        before = path.read_bytes()
        self.assertEqual(storage_inventory(self.root), {"entryIds": [self.key], "warnings": []})
        self.assertEqual(len(storage_groups(self.root, [self.key])[0]["files"]), 8)
        self.assertEqual(len(manifest_inventory(self.handle)["entries"][0]["files"]), 8)
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse(list((self.root / "Saves").rglob("*.json")))

    def test_finished_unknown_account_is_ready_but_pending_inbox_and_temporary_folders_are_not(self):
        account = "8899aabbccddeeff"
        for relative in (f"{account}/PPSA22222", "LocalFolder/PPSA33333", f"{account}/.PPSA44444-download-123"):
            directory = self.root / "Saves" / relative
            directory.mkdir(parents=True)
            (directory / "sdimg_DATA").write_bytes(b"encrypted")
        result = storage_inventory(self.root)
        self.assertEqual(set(result["entryIds"]), {self.key, f"{account}/PPSA22222"})
        self.assertEqual(result["warnings"], [])

    def test_folder_changes_are_rebuilt_on_each_operation(self):
        self.assertEqual([suffix for _, suffix in storage_groups(self.root, [self.key])[0]["files"]], ["sdimg_DATA"])
        (self.folder / "sdimg_NEW").write_bytes(b"new")
        (self.folder / "sdimg_DATA").unlink()
        self.assertEqual([suffix for _, suffix in storage_groups(self.root, [self.key])[0]["files"]], ["sdimg_NEW"])
        (self.folder / "sdimg_NEW").unlink()
        self.assertEqual(storage_inventory(self.root)["entryIds"], [])
        with self.assertRaisesRegex(ValueError, "no complete"):
            storage_groups(self.root, [self.key])

    def test_bad_receiving_profile_blocks_upload_but_not_local_listing(self):
        (self.fixture.target / "manifest.json").write_text("bad profile")
        self.assertEqual(storage_inventory(self.root)["entryIds"], [self.key])
        output = self.fixture.root / "upload/metadata.db"
        with self.assertRaises(ValueError):
            create_console_metadata(output, flow.TARGET_USER, self.root / "Saves", self.fixture.target,
                                    storage_root=self.root, storage_entries=[self.key])
        self.assertFalse(output.parent.exists())
        self.assertEqual((self.folder / "sdimg_DATA").read_bytes(), b"current-save")

    def test_repeated_cross_console_download_merges_files_without_rewriting_profile_snapshots(self):
        before = {handle: (handle / "manifest.json").read_bytes() for handle in (self.fixture.source, self.fixture.target)}
        self.fixture.download("PPSA12345", {"sdimg_DATA": b"first", "sdimg_KEPT": b"old slot"}, entry_id=71)
        self.fixture.download("PPSA12345", {"sdimg_DATA": b"second"}, entry_id=72)
        self.assertEqual(before, {handle: (handle / "manifest.json").read_bytes() for handle in before})
        self.assertEqual([suffix for _, suffix in storage_groups(self.root, [self.key])[0]["files"]], ["sdimg_DATA", "sdimg_KEPT"])
        self.assertEqual((self.folder / "sdimg_DATA").read_bytes(), b"second")
        self.assertEqual((self.folder / "sdimg_KEPT").read_bytes(), b"old slot")
        output = self.fixture.root / "upload/metadata.db"
        create_console_metadata(output, flow.TARGET_USER, self.root / "Saves", self.fixture.target,
                                storage_root=self.root, storage_entries=[self.key])
        with closing(sqlite3.connect(output)) as db:
            self.assertEqual(db.execute("SELECT user_id, uuid FROM user_info_tbl").fetchall(),
                             [(int(flow.TARGET_USER, 16), flow.ACCOUNT)])
            self.assertEqual(db.execute("SELECT actual_size FROM dir_entry_info_tbl").fetchall(), [(14,)])

    def test_numeric_identity_collision_cannot_select_another_game(self):
        other = self.root / "Saves" / flow.ACCOUNT / "PPSA54321"
        other.mkdir()
        (other / "sdimg_OTHER").write_bytes(b"other-save")
        with patch("poc.dt_console_manifest.stable_save_id", return_value=7):
            with self.assertRaisesRegex(ValueError, "conflicting library ID"):
                manifest_inventory(self.handle)
        self.assertEqual(set(storage_inventory(self.root)["entryIds"]), {self.key, f"{flow.ACCOUNT}/PPSA54321"})
        self.assertEqual((other / "sdimg_OTHER").read_bytes(), b"other-save")

    def test_an_unreadable_unrelated_account_warns_without_hiding_readable_saves(self):
        blocked = self.root / "Saves/ffffffffffffffff"
        blocked.mkdir()
        original = Path.iterdir
        def read(directory):
            if directory == blocked:
                raise PermissionError("permission denied")
            return original(directory)
        with patch.object(Path, "iterdir", read):
            result = storage_inventory(self.root)
        self.assertEqual(result["entryIds"], [self.key])
        self.assertTrue(any("ffffffffffffffff" in warning and "permission denied" in warning for warning in result["warnings"]))


if __name__ == "__main__":
    unittest.main()
