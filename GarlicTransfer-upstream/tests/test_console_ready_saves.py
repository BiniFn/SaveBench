import json
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from poc.dt_console_manifest import (
    capture_console_manifest, load_console_manifest, manifest_entry, manifest_inventory,
    save_file, save_record, stable_save_id, write_console_manifest,
)
from poc.dt_layout import manifest_ids
from poc.dt_local_saves import export_save, import_save
from poc.dt_export_zip import export_entry
from poc.dt_console_upload import create_console_metadata


class ConsoleReadySaveTests(unittest.TestCase):
    # Function = Ready Fixture
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.handle = self.root / "Transfer-Metadata/001122334455"
        self.account = "0102030405060708"
        self.user = "55667788"
        self.folder = self.root / "Saves" / self.account / "PPSA12345"
        database = self.root / "profile.db"
        shutil.copyfile(Path(__file__).resolve().parent.parent / "poc/templates/single-save.db", database)
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("UPDATE user_info_tbl SET user_id=?, account_id=?, uuid=?",
                       (int(self.user, 16), int(self.account, 16), self.account))
        capture_console_manifest(self.handle, database, {self.user: {"0x8c0": "434100"}})
        database.unlink()
        self.folder.mkdir(parents=True)

    # Function = Ready File
    def payload(self, name, value=b"encrypted-save"):
        selected = self.folder / name
        selected.write_bytes(value)
        return selected

    def test_ready_save_without_console_descriptor_is_visible_and_can_edit_export_and_upload(self):
        self.payload("sdimg_DATA")
        self.payload("sdimg_sce_sdmemory", b"memory")
        original_manifest = (self.handle / "manifest.json").read_bytes()
        self.assertNotIn("saves", load_console_manifest(self.handle))
        entry_id = stable_save_id(self.account, "PPSA12345", "savedata_prospero")
        result = manifest_inventory(self.handle)
        self.assertEqual(len(result["entries"]), 1)
        entry = result["entries"][0]
        self.assertEqual((entry["id"], entry["accountId"], entry["owner"]), (entry_id, self.account, self.user))
        self.assertEqual({item["file"] for item in entry["files"]}, {"sdimg_DATA", "sdimg_sce_sdmemory"})
        self.assertEqual(manifest_ids(self.handle), [entry_id])
        record = save_record(self.handle, entry_id)
        self.assertEqual(save_file(self.handle, record, record["files"][0]).parent, self.folder)
        actual_id, transfer = manifest_entry(self.handle, entry_id)
        self.assertEqual(actual_id, entry_id)
        self.assertTrue(all(item["path"].startswith(f"/user/home/{self.user}/savedata_prospero/PPSA12345/") for item in transfer["files"]))
        destination = self.root / "export"
        destination.mkdir()
        self.assertEqual(export_save(self.handle, entry_id, "sdimg_DATA", destination).read_bytes(), b"encrypted-save")
        replacement = self.root / "replacement"
        replacement.write_bytes(b"replacement-save")
        import_save(self.handle, entry_id, "sdimg_DATA", replacement)
        archive = self.root / "save.zip"
        export_entry(self.handle, entry_id, archive)
        self.assertTrue(archive.is_file())
        stage = self.root / "upload"
        create_console_metadata(stage / "metadata.db", self.user, self.handle, self.handle,
                                entry_ids=[entry_id], manifest_output=stage / "manifest.json",
                                registry_output=stage / "registry.json", payload_output=stage / "assets")
        with closing(sqlite3.connect(stage / "metadata.db")) as db:
            self.assertEqual(db.execute("SELECT path FROM dir_entry_info_tbl").fetchone()[0],
                             f"/user/home/{self.user}/savedata_prospero/PPSA12345/")
        self.assertEqual((self.folder / "sdimg_DATA").read_bytes(), b"replacement-save")
        self.assertEqual((self.handle / "manifest.json").read_bytes(), original_manifest)
        self.assertEqual(len(list((self.root / "Transfer-Metadata").rglob("manifest.json"))), 1)
        self.assertFalse(list((self.root / "Saves").rglob("manifest.json")))

    def test_localfolder_unknown_accounts_partial_files_and_links_are_not_ready_saves(self):
        self.payload("sdimg_DATA")
        for name in ("sdimg_DATA.part", "sdimg_other.tmp", "sdimg_temp.temp", ".hidden", "sdimg_old.bak", "notes.txt", "chives.png", "desktop.ini"):
            self.payload(name)
        self.payload("sdimg_EMPTY", b"")
        local = self.root / "Saves/LocalFolder/PPSA54321"
        local.mkdir(parents=True)
        (local / "sdimg_LOCAL").write_bytes(b"not-ready")
        unknown = self.root / "Saves/ffffffffffffffff/PPSA22222"
        unknown.mkdir(parents=True)
        (unknown / "sdimg_UNKNOWN").write_bytes(b"unknown-owner")
        if hasattr(Path, "symlink_to"):
            try:
                (self.folder / "sdimg_LINK").symlink_to(unknown / "sdimg_UNKNOWN")
            except (OSError, NotImplementedError):
                pass
        result = manifest_inventory(self.handle)
        self.assertEqual(len(result["entries"]), 1)
        self.assertEqual([item["file"] for item in result["entries"][0]["files"]], ["sdimg_DATA"])
        self.assertNotIn("saves", load_console_manifest(self.handle))

    def test_obsolete_required_files_do_not_override_the_current_folder(self):
        self.payload("sdimg_REQUIRED")
        self.payload("sdimg_NEW")
        entry_id = stable_save_id(self.account, "PPSA12345", "savedata_prospero")
        document = load_console_manifest(self.handle)
        document["version"] = 1
        document["saves"] = {str(entry_id): {
            "id": entry_id, "userId": self.user, "accountId": self.account, "titleId": "PPSA12345",
            "saveType": "savedata_prospero", "complete": False,
            "files": [{"file": "sdimg_REQUIRED", "relativePath": f"Saves/{self.account}/PPSA12345/sdimg_REQUIRED"}],
        }}
        handle = self.handle / "manifest.json"
        handle.write_text(json.dumps(document))
        before = handle.read_bytes()
        result = manifest_inventory(self.handle)
        self.assertEqual({item["file"] for item in result["entries"][0]["files"]}, {"sdimg_REQUIRED", "sdimg_NEW"})
        (self.folder / "sdimg_REQUIRED").unlink()
        result = manifest_inventory(self.handle)
        self.assertEqual([item["file"] for item in result["entries"][0]["files"]], ["sdimg_NEW"])
        self.assertEqual(handle.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
