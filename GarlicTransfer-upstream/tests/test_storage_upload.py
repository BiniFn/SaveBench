import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from poc.dt_console_manifest import capture_console_manifest, load_console_manifest, stable_save_id, write_console_manifest
from poc.dt_console_upload import create_console_metadata
from poc.dt_export_zip import extract_for_upload
from poc.dt_metadata import TEMPLATE
from poc.dt_storage import export_storage, require_ps4_companions, storage_groups, storage_inventory

ACCOUNT = "0102030405060708"
OTHER = "0807060504030201"
USER = "11223344"


class StorageUploadTests(unittest.TestCase):
    # Function = Storage Fixture
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.library = self.root / "library"
        self.saves = self.library / "Saves"
        self.saves.mkdir(parents=True)
        self.target = self.root / "receiver/Transfer-Metadata/112233445566"
        self.metadata = self.root / "source.db"
        shutil.copyfile(TEMPLATE, self.metadata)
        with closing(sqlite3.connect(self.metadata)) as db, db:
            db.execute("UPDATE user_info_tbl SET user_id=?,uuid=?,account_id=?", (int(USER, 16), ACCOUNT, int(ACCOUNT, 16)))
        capture_console_manifest(self.target, self.metadata, {USER: {"0x8c0": "4a5000"}})

    # Function = Ready Folder
    def game(self, title="PPSA12345", account=ACCOUNT, files=None):
        folder = self.saves / account / title
        folder.mkdir(parents=True, exist_ok=True)
        files = files or {"sdimg_DATA": b"encrypted-image"}
        for name, contents in files.items():
            (folder / name).write_bytes(contents)
        return f"{account}/{title}", folder

    # Function = Stored Record
    def record(self, title="PPSA12345", complete=True, required="sdimg_DATA"):
        handle = self.library / "Transfer-Metadata/AABBCCDDEEFF"
        capture_console_manifest(handle, self.metadata)
        document = load_console_manifest(handle)
        save_type = "savedata_prospero" if title.startswith("PPSA") else "savedata"
        entry_id = stable_save_id(ACCOUNT, title, save_type)
        document["version"] = 1
        document["saves"] = {str(entry_id): {"id": entry_id, "accountId": ACCOUNT, "userId": USER,
            "titleId": title, "saveType": save_type, "complete": complete,
            "files": [{"file": required, "relativePath": f"Saves/{ACCOUNT}/{title}/{required}"}]}}
        (handle / "manifest.json").write_text(json.dumps(document))
        return handle

    # Function = Upload Output
    def output(self):
        return self.root / "stage/metadata.db"

    def test_storage_inventory_lists_ready_accounts_without_source_console_profiles(self):
        first, folder = self.game()
        second, _ = self.game("CUSA54321", OTHER, {"DATA": b"ps4-image", "DATA.bin": b"sealed-key"})
        self.game("PPSA99999", "11223344")
        self.game("PPSA99998", "Resign")
        (folder / "notes.txt").write_text("notes")
        (folder / "sdimg_DATA.part").write_bytes(b"partial")
        (folder / "sdimg_EMPTY").touch()
        result = storage_inventory(self.library)
        self.assertEqual(set(result["entryIds"]), {first, second})
        self.assertEqual(result["warnings"], [])
        groups = storage_groups(self.library, [first, second])
        self.assertEqual([group["accountId"] for group in groups], [ACCOUNT, OTHER])
        self.assertEqual([file[1] for file in groups[0]["files"]], ["sdimg_DATA"])
        self.assertFalse((self.library / "Transfer-Metadata").exists())

    def test_selected_titles_build_fresh_metadata_for_the_receiving_user(self):
        first, ppsa = self.game(files={"sdimg_DATA": b"save-a", "sdimg_MEMORY": b"memory"})
        second, cusa = self.game("CUSA54321", files={"sdimg_DATA": b"save-b", "DATA.bin": b"key"})
        self.game("PPSA99999")
        originals = {str(file): hashlib.sha256(file.read_bytes()).digest() for folder in (ppsa, cusa) for file in folder.iterdir()}
        output = self.output()
        create_console_metadata(output, USER, self.saves, self.target,
                                storage_root=self.library, storage_entries=[first, second])
        with closing(sqlite3.connect(output)) as db:
            paths = db.execute("SELECT path FROM dir_entry_info_tbl ORDER BY id").fetchall()
            account = db.execute("SELECT user_id,uuid FROM user_info_tbl").fetchone()
        self.assertEqual(paths, [(f"/user/home/{USER}/savedata_prospero/PPSA12345/",),
                                (f"/user/home/{USER}/savedata/CUSA54321/",)])
        self.assertEqual(account, (int(USER, 16), ACCOUNT))
        self.assertEqual(json.loads(output.with_name("user-registry.json").read_text()), {USER: {"0x8c0": "4a5000"}})
        manifest = json.loads(output.with_suffix(".manifest.json").read_text())
        self.assertEqual(sum(len(entry["files"]) for entry in manifest.values()), 4)
        self.assertTrue(all("PPSA99999" not in file["path"] for entry in manifest.values() for file in entry["files"]))
        self.assertEqual(originals, {str(file): hashlib.sha256(file.read_bytes()).digest() for folder in (ppsa, cusa) for file in folder.iterdir()})
        self.assertFalse((self.library / "Transfer-Metadata").exists())

    def test_cli_uses_a_selection_file_without_long_argument_lists(self):
        key, _ = self.game()
        selection = self.root / "selection.json"
        selection.write_text(json.dumps([key]))
        output = self.output()
        result = subprocess.run([sys.executable, "-m", "poc.dt_metadata", "--output", str(output),
            "--user-id", USER, "--assets", str(self.saves), "--console-manifest", str(self.target / "manifest.json"),
            "--storage-root", str(self.library), "--storage-selection", str(selection)],
            cwd=Path(__file__).resolve().parent.parent, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output.is_file())
        checked = subprocess.run([sys.executable, "-m", "poc.dt_storage", "validate", str(self.library), key],
            cwd=Path(__file__).resolve().parent.parent, capture_output=True, text=True, timeout=15)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(json.loads(checked.stdout), {"entryIds": [key], "warnings": []})

    def test_wrong_account_requires_resigning_before_any_stage_is_created(self):
        key, _ = self.game(account=OTHER)
        with self.assertRaisesRegex(ValueError, "another PSN account.*resign"):
            create_console_metadata(self.output(), USER, self.saves, self.target,
                                    storage_root=self.library, storage_entries=[key])
        self.assertFalse(self.output().parent.exists())

    def test_old_required_files_do_not_hide_current_folder_files(self):
        key, folder = self.game(files={"sdimg_OTHER": b"other-data"})
        handle = self.record(complete=False)
        before = (handle / "manifest.json").read_bytes()
        self.assertEqual(storage_inventory(self.library), {"entryIds": [key], "warnings": []})
        self.assertEqual([suffix for _, suffix in storage_groups(self.library, [key])[0]["files"]], ["sdimg_OTHER"])
        create_console_metadata(self.output(), USER, self.saves, self.target,
                                storage_root=self.library, storage_entries=[key])
        self.assertEqual((folder / "sdimg_OTHER").read_bytes(), b"other-data")
        self.assertEqual((handle / "manifest.json").read_bytes(), before)

    def test_ps4_requires_its_companion_and_path_selection_is_strict(self):
        key, folder = self.game("CUSA54321", files={"DATA": b"ps4-image"})
        with self.assertRaisesRegex(ValueError, "matching .bin"):
            storage_groups(self.library, [key])
        (folder / "DATA.bin").write_bytes(b"key")
        self.assertEqual(len(storage_groups(self.library, [key])[0]["files"]), 2)
        for invalid in ("../PPSA12345", "Resign/PPSA12345", f"{ACCOUNT}/../PPSA12345", f"{ACCOUNT}\\PPSA12345"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                storage_groups(self.library, [invalid])

    def test_ps4_aliases_upload_and_export_without_renaming_original_files(self):
        pairs = [("DATA", "DATA.bin"), ("sdimg_DATA", "DATA.bin"),
                 ("sdimg_DATA", "sdimg_DATA.bin"), ("SDIMG_Data", "dAtA.BIN")]
        for index, (main, companion) in enumerate(pairs):
            with self.subTest(main=main, companion=companion):
                payloads = {main: b"\x01" + bytes(127), companion: b"pfsSKKey" + bytes(88)}
                key, folder = self.game(f"CUSA{index:05d}", files=payloads)
                self.assertEqual(len(storage_groups(self.library, [key])[0]["files"]), 2)
                output = self.root / f"valid-pair-{index}/metadata.db"
                create_console_metadata(output, USER, self.saves, self.target,
                                        storage_root=self.library, storage_entries=[key])
                manifest = json.loads(output.with_suffix(".manifest.json").read_text())
                files = next(iter(manifest.values()))["files"]
                self.assertEqual({item["file"] for item in files}, set(payloads))
                archive = self.root / f"valid-pair-{index}.zip"
                exported = export_storage(self.library, key, archive)
                self.assertEqual(exported["file_count"], 2)
                with zipfile.ZipFile(archive) as bundled:
                    for name, contents in payloads.items():
                        self.assertEqual(bundled.read("payload/" + name), contents)
                self.assertEqual({file.name: file.read_bytes() for file in folder.iterdir()}, payloads)

    def test_ambiguous_or_incomplete_ps4_pairs_cannot_upload_or_replace_an_export(self):
        image, sealed = b"\x01" + bytes(127), b"pfsSKKey" + bytes(88)
        cases = [
            ({"DATA": image, "sdimg_DATA": image, "DATA.bin": sealed}, "share a matching"),
            ({"sdimg_DATA": image, "DATA.bin": sealed, "sdimg_DATA.bin": sealed}, "ambiguous matching"),
            ({"DATA": image, "DATA.bin": sealed, "OTHER.bin": sealed}, "no matching save image"),
            ({"sdimg_DATA": image}, "missing its matching"),
        ]
        for index, (payloads, message) in enumerate(cases):
            with self.subTest(message=message):
                key, folder = self.game(f"CUSA{index:05d}", files=payloads)
                inventory = storage_inventory(self.library)
                self.assertNotIn(key, inventory["entryIds"])
                self.assertTrue(any(key in warning and message in warning for warning in inventory["warnings"]))
                output = self.root / f"invalid-pair-{index}/metadata.db"
                with self.assertRaisesRegex(ValueError, message):
                    create_console_metadata(output, USER, self.saves, self.target,
                                            storage_root=self.library, storage_entries=[key])
                self.assertFalse(output.parent.exists())
                archive = self.root / f"invalid-pair-{index}.zip"
                archive.write_bytes(b"keep original archive")
                with self.assertRaisesRegex(ValueError, message):
                    export_storage(self.library, key, archive)
                self.assertEqual(archive.read_bytes(), b"keep original archive")
                self.assertEqual({file.name: file.read_bytes() for file in folder.iterdir()}, payloads)

    def test_ps4_pair_validation_keeps_subdirectories_separate_and_checks_case_conflicts(self):
        files = [(Path("unused"), suffix) for suffix in ("slot/DATA", "slot/data.BIN",
                                                        "other/SDIMG_DATA", "other/SDIMG_DATA.bin")]
        before = list(files)
        require_ps4_companions(files, "savedata")
        self.assertEqual(files, before)
        for suffixes in [("slot/DATA", "other/DATA.bin"),
                         ("slot/DATA", "slot/DATA.bin", "slot/data.BIN")]:
            with self.subTest(suffixes=suffixes), self.assertRaisesRegex(ValueError, "matching|conflicting"):
                require_ps4_companions([(Path("unused"), suffix) for suffix in suffixes], "savedata")

    def test_links_and_case_conflicts_are_never_uploaded(self):
        key, folder = self.game()
        linked = folder / "sdimg_LINK"
        try:
            linked.symlink_to(folder / "sdimg_DATA")
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are unavailable")
        self.assertEqual([suffix for _, suffix in storage_groups(self.library, [key])[0]["files"]], ["sdimg_DATA"])
        original = folder / "sdimg_DATA"
        conflict = folder / "sdimg_data"
        try:
            with conflict.open("xb") as stream:
                stream.write(b"conflict")
        except FileExistsError:
            self.assertTrue(conflict.samefile(original))
            self.assertEqual(original.read_bytes(), b"encrypted-image")
            self.assertEqual([suffix for _, suffix in storage_groups(self.library, [key])[0]["files"]], ["sdimg_DATA"])
        else:
            with self.assertRaisesRegex(ValueError, "conflicting"):
                storage_groups(self.library, [key])

    def test_exported_zip_keeps_all_files_and_failed_export_preserves_the_archive(self):
        key, folder = self.game("CUSA54321", files={"DATA": b"ps4-image", "DATA.bin": b"sealed-key"})
        archive = self.root / "export.zip"
        result = export_storage(self.library, key, archive)
        self.assertEqual(result["title_id"], "CUSA54321")
        self.assertEqual(result["file_count"], 2)
        with zipfile.ZipFile(archive) as bundled:
            self.assertEqual(bundled.read("payload/DATA.bin"), b"sealed-key")
        restored = self.root / "restored"
        self.assertEqual(extract_for_upload(archive, restored), "CUSA54321")
        self.assertEqual((restored / "DATA").read_bytes(), (folder / "DATA").read_bytes())
        original = archive.read_bytes()
        with patch("poc.dt_storage.shutil.copyfileobj", side_effect=OSError("export failed")):
            with self.assertRaisesRegex(OSError, "export failed"):
                export_storage(self.library, key, archive)
        self.assertEqual(archive.read_bytes(), original)
        self.assertEqual(list(self.root.glob(".garlic-export-*.tmp")), [])

    def test_export_accepts_different_path_and_descriptor_change_times(self):
        key, folder = self.game("CUSA54321", files={"DATA": b"ps4-image", "DATA.bin": b"sealed-key"})
        archive = self.root / "export.zip"
        original = os.fstat

        def descriptor_stat(descriptor):
            details = original(descriptor)
            values = {name: getattr(details, name) for name in dir(details) if name.startswith("st_")}
            values["st_ctime_ns"] += 1_000_000_000
            return SimpleNamespace(**values)

        with patch("poc.dt_storage.os.fstat", side_effect=descriptor_stat):
            result = export_storage(self.library, key, archive)
        self.assertEqual(result["file_count"], 2)
        with zipfile.ZipFile(archive) as bundled:
            for source in folder.iterdir():
                self.assertEqual(bundled.read("payload/" + source.name), source.read_bytes())

    def test_export_rejects_an_edit_with_unchanged_size_and_modified_time(self):
        key, folder = self.game(files={"sdimg_DATA": b"original"})
        source = folder / "sdimg_DATA"
        before = source.stat()
        archive = self.root / "export.zip"
        archive.write_bytes(b"keep existing archive")
        original = shutil.copyfileobj
        changed = False

        def edit_after_copy(incoming, destination, length):
            nonlocal changed
            result = original(incoming, destination, length)
            source.write_bytes(b"modified")
            os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
            changed = True
            return result

        with patch("poc.dt_storage.shutil.copyfileobj", side_effect=edit_after_copy):
            with self.assertRaisesRegex(ValueError, "changed while exporting"):
                export_storage(self.library, key, archive)
        self.assertTrue(changed)
        self.assertEqual(source.read_bytes(), b"modified")
        self.assertEqual(archive.read_bytes(), b"keep existing archive")
        self.assertEqual(list(self.root.glob(".garlic-export-*.tmp")), [])

    def test_export_rejects_replacement_of_an_already_copied_file(self):
        key, folder = self.game("CUSA54321", files={"DATA": b"original", "DATA.bin": b"sealed-key"})
        source = folder / "DATA"
        before = source.stat()
        archive = self.root / "export.zip"
        archive.write_bytes(b"keep existing archive")
        original = shutil.copyfileobj
        calls = 0

        def replace_after_companion(incoming, destination, length):
            nonlocal calls
            result = original(incoming, destination, length)
            calls += 1
            if calls == 2:
                replacement = folder / ".replacement"
                replacement.write_bytes(b"modified")
                os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
                replacement.replace(source)
            return result

        with patch("poc.dt_storage.shutil.copyfileobj", side_effect=replace_after_companion):
            with self.assertRaisesRegex(ValueError, "changed while exporting"):
                export_storage(self.library, key, archive)
        self.assertEqual(calls, 2)
        self.assertEqual(source.read_bytes(), b"modified")
        self.assertEqual(archive.read_bytes(), b"keep existing archive")
        self.assertEqual(list(self.root.glob(".garlic-export-*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
