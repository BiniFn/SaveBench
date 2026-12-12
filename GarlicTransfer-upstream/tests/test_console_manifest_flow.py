import io
import json
import os
import shutil
import stat
import sqlite3
import struct
import tempfile
import unittest
import zipfile
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from poc import dt_source
from poc.dt_console_manifest import (
    capture_console_manifest, load_console_manifest, manifest_inventory, publish_save,
)
from poc.dt_console_upload import create_console_metadata
from poc.dt_download import download_entry
from poc.dt_export_zip import export_entry
from poc.dt_local_saves import export_save, import_save, local_inventory, local_profiles
from test_app_download import FakeChannel


ACCOUNT = "0102030405060708"
SOURCE_USER = "11223344"
TARGET_USER = "55667788"
TEMPLATE = Path(__file__).resolve().parent.parent / "poc/templates/single-save.db"


class ConsoleManifestFlowTests(unittest.TestCase):
    # Function = Console Fixture
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.library = self.root / "library"
        self.source = self.library / "Transfer-Metadata/001122334455"
        self.target = self.library / "Transfer-Metadata/AABBCCDDEEFF"
        self.capture(self.source, SOURCE_USER, ACCOUNT, b"JP\0", "source-device")
        self.capture(self.target, TARGET_USER, ACCOUNT, b"CA\0", "target-device")

    # Function = Capture Profile
    def capture(self, handle, user, account, country, device):
        database = self.root / (handle.name + ".db")
        shutil.copyfile(TEMPLATE, database)
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("UPDATE user_info_tbl SET user_id=?, account_id=?, uuid=?, "
                       "user_name=?, login_id=?, online_id=?",
                       (int(user, 16), int(account, 16), account, "Saved Player", "saved-login", "SavedPlayer"))
            db.execute("UPDATE device_info_tbl SET device_id=?", (device,))
            db.execute("DELETE FROM dir_entry_info_tbl")
            db.execute("DELETE FROM users_savedata_tbl")
        capture_console_manifest(handle, database, {user: {"0x8c0": country.hex()}})
        database.unlink()

    # Function = Transfer Records
    def records(self, entry_id, title, payloads, save_type="savedata_prospero"):
        result = []
        for filename, payload in payloads.items():
            header = bytearray(1304)
            struct.pack_into("<II", header, 0, 0x35504647, entry_id)
            struct.pack_into("<Q", header, 0x20, len(payload))
            struct.pack_into("<Q", header, 0xF0, len(payload))
            path = f"/user/home/{SOURCE_USER}/{save_type}/{title}/{filename}".encode()
            header[276:276 + len(path)] = path
            result.extend([bytes(header), payload])
        final = bytearray(1304)
        struct.pack_into("<II", final, 0, 0x35504647, entry_id)
        final[274] = 1
        return [*result, bytes(final)]

    # Function = Download Save
    def download(self, title, payloads, entry_id=42):
        stage = self.root / f"download-{entry_id}"
        with patch("poc.dt_download.recv_record", side_effect=self.records(entry_id, title, payloads)), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), entry_id, stage)
        stable_id = publish_save(self.source, stage, entry_id)
        shutil.rmtree(stage)
        return stable_id

    # Function = Upload Save
    def upload(self, ids, target=None, name="upload"):
        stage = self.root / name
        stage.mkdir()
        output = stage / "metadata.db"
        create_console_metadata(
            output, TARGET_USER, self.source, target or self.target,
            entry_ids=ids, manifest_output=stage / "manifest.json",
            registry_output=stage / "registry.json", payload_output=stage / "assets",
        )
        return stage, output

    def test_cross_console_restore_builds_only_selected_titles_without_original_databases(self):
        first = self.download("PPSA12345", {"sdimg_DATA": b"first", "sdimg_sce_sdmemory": b"memory"})
        second = self.download("PPSA54321", {"sdimg_OTHER": b"second"}, entry_id=900)
        self.download("PPSA22222", {"sdimg_NOT_SELECTED": b"leave behind"}, entry_id=901)
        original = {path: path.read_bytes() for path in self.library.rglob("*") if path.is_file()}
        self.assertFalse(list(self.library.rglob("*.db")))
        self.assertEqual(sorted(path.relative_to(self.library).as_posix()
                                for path in self.library.rglob("manifest.json")),
                         ["Transfer-Metadata/001122334455/manifest.json",
                          "Transfer-Metadata/AABBCCDDEEFF/manifest.json"])
        stage, output = self.upload([first, second])
        with closing(sqlite3.connect(output)) as db:
            self.assertEqual(db.execute("SELECT user_id, uuid, login_id FROM user_info_tbl").fetchall(),
                             [(int(TARGET_USER, 16), ACCOUNT, "saved-login")])
            self.assertEqual(db.execute("SELECT device_id FROM device_info_tbl").fetchall(), [("target-device",)])
            rows = db.execute("SELECT path, actual_size FROM dir_entry_info_tbl ORDER BY path").fetchall()
            self.assertEqual(rows, [(f"/user/home/{TARGET_USER}/savedata_prospero/PPSA12345/", 11),
                                    (f"/user/home/{TARGET_USER}/savedata_prospero/PPSA54321/", 6)])
        registry = json.loads((stage / "registry.json").read_text())
        self.assertEqual(registry[TARGET_USER]["0x8c0"], b"CA\0".hex())
        manifest = json.loads((stage / "manifest.json").read_text())
        streamed = []
        with patch.dict(os.environ, {"DT_ASSETS": str(stage / "assets"), "DT_METADATA": str(output),
                                    "DT_MANIFEST": str(stage / "manifest.json"), "DT_UPLOAD_KIND": "save"}), \
                patch.object(dt_source, "send_record") as send, redirect_stdout(io.StringIO()):
            for entry_id, entry in manifest.items():
                for item in entry["files"]:
                    self.assertIn(f"/user/home/{TARGET_USER}/", item["path"])
                    self.assertEqual(struct.unpack_from("<Q", bytes.fromhex(item["header"]), 0x20)[0], item["size"])
                dt_source.send_save_chunks(None, None, None, 0, 2, int(entry_id))
            streamed = [call.args[4] for call in send.call_args_list]
        self.assertIn(b"first", streamed)
        self.assertIn(b"memory", streamed)
        self.assertIn(b"second", streamed)
        self.assertNotIn(b"leave behind", streamed)
        self.assertEqual(original, {path: path.read_bytes() for path in self.library.rglob("*") if path.is_file()})

    def test_wrong_receiving_account_does_not_relabel_or_change_the_save(self):
        save_id = self.download("PPSA12345", {"sdimg_DATA": b"original"})
        self.capture(self.target, TARGET_USER, "0908070605040302", b"CA\0", "target-device")
        payload = self.library / "Saves" / ACCOUNT / "PPSA12345/sdimg_DATA"
        with self.assertRaisesRegex(ValueError, "(?i)(account|resign|owner)"):
            self.upload([save_id])
        self.assertEqual(payload.read_bytes(), b"original")
        self.assertFalse(list((self.library / "Saves").glob("0908070605040302/*")))

    def test_failed_repeat_download_keeps_the_previous_complete_save(self):
        save_id = self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_sce_sdmemory": b"memory"})
        before = load_console_manifest(self.source)
        stage = self.root / "interrupted"
        records = self.records(7, "PPSA12345", {"sdimg_DATA": b"replacement", "sdimg_sce_sdmemory": b"later"})
        with patch("poc.dt_download.recv_record", side_effect=[*records[:3], ConnectionResetError("disconnected")]), \
                redirect_stdout(io.StringIO()):
            with self.assertRaises(ConnectionResetError):
                download_entry(FakeChannel(), 7, stage)
        with self.assertRaises((ValueError, OSError)):
            publish_save(self.source, stage, 7)
        self.assertEqual(load_console_manifest(self.source), before)
        self.assertEqual((self.library / "Saves" / ACCOUNT / "PPSA12345/sdimg_DATA").read_bytes(), b"original")
        self.assertEqual(local_inventory(self.source)[0]["id"], save_id)

    def test_repeat_download_replaces_matching_files_and_keeps_other_saves_and_dates(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_LOCAL": b"local save"})
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        (saved / "notes.txt").write_bytes(b"local notes")
        old_time = 1_600_000_000_123_456_789
        os.utime(saved / "sdimg_LOCAL", ns=(old_time, old_time))
        retained_time = (saved / "sdimg_LOCAL").stat().st_mtime_ns
        profile = (self.source / "manifest.json").read_bytes()
        stage = self.root / "merged-download"
        with patch("poc.dt_download.recv_record", side_effect=self.records(101, "PPSA12345", {
                "sdimg_DATA": b"replacement", "sdimg_NEW": b"new slot"})), redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 101, stage)
        staged_file = next(stage.rglob("sdimg_NEW"))
        incoming_time = 1_650_000_000_987_654_321
        os.utime(staged_file, ns=(incoming_time, incoming_time))
        actual_time = staged_file.stat().st_mtime_ns
        publish_save(self.source, stage, 101)
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, {
            "sdimg_DATA": b"replacement", "sdimg_LOCAL": b"local save",
            "sdimg_NEW": b"new slot", "notes.txt": b"local notes"})
        self.assertEqual((saved / "sdimg_LOCAL").stat().st_mtime_ns, retained_time)
        self.assertEqual((saved / "sdimg_NEW").stat().st_mtime_ns, actual_time)
        self.assertEqual((self.source / "manifest.json").read_bytes(), profile)
        self.assertFalse(list(saved.parent.glob(".PPSA12345-download-*")))

    def test_case_only_matching_filename_is_replaced_without_duplicate_names(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_OTHER": b"other"})
        self.download("PPSA12345", {"sdimg_data": b"replacement"}, entry_id=102)
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, {
            "sdimg_data": b"replacement", "sdimg_OTHER": b"other"})

    def test_locked_backup_warns_without_failing_a_successful_publication(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_KEEP": b"keep"})
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        stage = self.root / "locked-backup"
        with patch("poc.dt_download.recv_record", side_effect=self.records(109, "PPSA12345", {"sdimg_DATA": b"new"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 109, stage)
        remove = shutil.rmtree
        warnings = []
        attempts = []

        # Function = Locked Backup
        def locked(folder, *args, **kwargs):
            if Path(folder).name.endswith("-previous"):
                attempts.append(folder)
                raise PermissionError("backup is locked")
            return remove(folder, *args, **kwargs)

        with patch("poc.dt_console_manifest.shutil.rmtree", side_effect=locked), \
                patch("poc.dt_console_manifest.time.sleep"):
            save_id = publish_save(self.source, stage, 109, on_warning=warnings.append)
        self.assertIsInstance(save_id, int)
        self.assertEqual((saved / "sdimg_DATA").read_bytes(), b"new")
        self.assertEqual((saved / "sdimg_KEEP").read_bytes(), b"keep")
        self.assertEqual(len(attempts), 4)
        self.assertEqual(len(warnings), 1)
        self.assertIn("temporary save folder", warnings[0])
        self.assertIn("backup is locked", warnings[0])
        backups = list(saved.parent.glob(".*-previous"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "sdimg_DATA").read_bytes(), b"original")

    def test_transient_backup_lock_is_retried_and_removed(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original"})
        remove = shutil.rmtree
        attempts = []

        # Function = Temporary Lock
        def locked_once(folder, *args, **kwargs):
            if Path(folder).name.endswith("-previous"):
                attempts.append(folder)
                if len(attempts) == 1:
                    raise PermissionError("temporary lock")
            return remove(folder, *args, **kwargs)

        with patch("poc.dt_console_manifest.shutil.rmtree", side_effect=locked_once), \
                patch("poc.dt_console_manifest.time.sleep"), \
                patch("poc.dt_console_manifest.logging.getLogger") as logger:
            self.download("PPSA12345", {"sdimg_DATA": b"new"}, entry_id=110)
        logger.assert_not_called()
        self.assertEqual(len(attempts), 2)
        self.assertFalse(list((self.library / "Saves" / ACCOUNT).glob(".*-download-*")))

    def test_post_commit_cleanup_does_not_need_an_accessible_exists_check(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original"})
        exists = Path.exists

        # Function = Unreadable Metadata
        def blocked(folder):
            if folder.name.startswith(".PPSA12345-download-"):
                raise PermissionError("metadata is locked")
            return exists(folder)

        with patch.object(Path, "exists", blocked):
            self.download("PPSA12345", {"sdimg_DATA": b"new"}, entry_id=113)
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        self.assertEqual((saved / "sdimg_DATA").read_bytes(), b"new")
        self.assertFalse(list(saved.parent.glob(".*-download-*")))

    def test_failed_warning_delivery_does_not_fail_a_successful_download(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original"})
        stage = self.root / "closed-warning-pipe"
        with patch("poc.dt_download.recv_record", side_effect=self.records(114, "PPSA12345", {"sdimg_DATA": b"new"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 114, stage)

        # Function = Closed Log
        def closed_log(message):
            raise BrokenPipeError("log pipe closed")

        with patch("poc.dt_console_manifest.shutil.rmtree", side_effect=PermissionError("cleanup locked")), \
                patch("poc.dt_console_manifest.time.sleep"), \
                patch("poc.dt_console_manifest.logging.getLogger") as logger:
            save_id = publish_save(self.source, stage, 114, on_warning=closed_log)
        self.assertIsInstance(save_id, int)
        self.assertTrue(logger.return_value.warning.called)
        self.assertEqual((self.library / "Saves" / ACCOUNT / "PPSA12345/sdimg_DATA").read_bytes(), b"new")

    def test_readonly_retained_files_keep_their_mode_and_allow_backup_cleanup(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_KEEP": b"keep"})
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        retained = saved / "sdimg_KEEP"
        retained.chmod(stat.S_IREAD)
        self.addCleanup(lambda: retained.chmod(stat.S_IREAD | stat.S_IWRITE) if retained.exists() else None)
        self.download("PPSA12345", {"sdimg_DATA": b"new"}, entry_id=111)
        self.assertEqual(retained.read_bytes(), b"keep")
        self.assertFalse(retained.stat().st_mode & stat.S_IWRITE)
        self.assertFalse(list(saved.parent.glob(".*-download-*")))

    def test_staging_cleanup_error_does_not_hide_the_original_copy_failure(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original"})
        stage = self.root / "failed-copy"
        with patch("poc.dt_download.recv_record", side_effect=self.records(112, "PPSA12345", {"sdimg_DATA": b"new"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 112, stage)
        warnings = []
        with patch("poc.dt_console_manifest.shutil.copyfile", side_effect=OSError("copy failed")), \
                patch("poc.dt_console_manifest.shutil.rmtree", side_effect=PermissionError("cleanup locked")), \
                patch("poc.dt_console_manifest.time.sleep"):
            with self.assertRaisesRegex(OSError, "copy failed"):
                publish_save(self.source, stage, 112, on_warning=warnings.append)
        self.assertEqual(len(warnings), 1)
        self.assertIn("cleanup locked", warnings[0])
        self.assertEqual((self.library / "Saves" / ACCOUNT / "PPSA12345/sdimg_DATA").read_bytes(), b"original")

    def test_ps4_merge_replaces_one_pair_and_keeps_other_pairs(self):
        saved = self.library / "Saves" / ACCOUNT / "CUSA12345"
        saved.mkdir(parents=True)
        originals = {"sdimg_DATA": b"old image", "DATA.bin": b"old key",
                     "LOCAL": b"local image", "LOCAL.bin": b"local key"}
        for name, data in originals.items():
            (saved / name).write_bytes(data)
        stage = self.root / "ps4-merge"
        payloads = {"sdimg_DATA": b"new image", "DATA.bin": b"new key", "NEW": b"new slot", "NEW.bin": b"new slot key"}
        with patch("poc.dt_download.recv_record", side_effect=self.records(103, "CUSA12345", payloads, save_type="savedata")), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 103, stage)
        publish_save(self.source, stage, 103)
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, {
            **payloads, "LOCAL": b"local image", "LOCAL.bin": b"local key"})

    def test_ps4_download_preserves_optional_prefix_and_companion_names(self):
        pairs = [("DATA", "DATA.bin"), ("sdimg_DATA", "DATA.bin"),
                 ("sdimg_DATA", "sdimg_DATA.bin"), ("SDIMG_Data", "dAtA.BIN")]
        for index, (main, companion) in enumerate(pairs):
            with self.subTest(main=main, companion=companion):
                title = f"CUSA{index:05d}"
                saved = self.library / "Saves" / ACCOUNT / title
                saved.mkdir(parents=True)
                originals = {"LOCAL": b"retained image", "LOCAL.bin": b"retained key"}
                for name, contents in originals.items():
                    (saved / name).write_bytes(contents)
                stage = self.root / f"ps4-alias-{index}"
                incoming = {main: b"new image", companion: b"new key"}
                with patch("poc.dt_download.recv_record", side_effect=self.records(120 + index, title, incoming, save_type="savedata")), \
                        redirect_stdout(io.StringIO()):
                    download_entry(FakeChannel(), 120 + index, stage)
                publish_save(self.source, stage, 120 + index)
                self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, {**originals, **incoming})

    def test_ps4_merge_cannot_replace_a_shared_companion_for_a_retained_alias_image(self):
        saved = self.library / "Saves" / ACCOUNT / "CUSA12345"
        saved.mkdir(parents=True)
        originals = {"sdimg_DATA": b"original image", "DATA.bin": b"original key"}
        for name, data in originals.items():
            (saved / name).write_bytes(data)
        stage = self.root / "ps4-shared-key"
        with patch("poc.dt_download.recv_record", side_effect=self.records(104, "CUSA12345", {
                "DATA": b"other image", "DATA.bin": b"other key"}, save_type="savedata")), redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 104, stage)
        with self.assertRaisesRegex(ValueError, "share a matching"):
            publish_save(self.source, stage, 104)
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, originals)

    def test_invalid_existing_paths_stop_merge_without_changing_the_original(self):
        for kind in ("nested", "symlink", "case-conflict"):
            with self.subTest(kind=kind):
                title = {"nested": "PPSA10001", "symlink": "PPSA10002", "case-conflict": "PPSA10003"}[kind]
                self.download(title, {"sdimg_DATA": b"original"})
                saved = self.library / "Saves" / ACCOUNT / title
                outside = self.root / f"outside-{kind}"
                outside.write_bytes(b"outside")
                if kind == "nested":
                    (saved / "nested").mkdir()
                    (saved / "nested/file").write_bytes(b"nested original")
                elif kind == "symlink":
                    try:
                        (saved / "sdimg_LINK").symlink_to(outside)
                    except (OSError, NotImplementedError):
                        continue
                else:
                    (saved / "sdimg_data").write_bytes(b"conflicting original")
                    if len(list(saved.iterdir())) < 2:
                        continue
                stage = self.root / f"invalid-{kind}"
                with patch("poc.dt_download.recv_record", side_effect=self.records(105, title, {"sdimg_NEW": b"new"})), \
                        redirect_stdout(io.StringIO()):
                    download_entry(FakeChannel(), 105, stage)
                with self.assertRaises(ValueError):
                    publish_save(self.source, stage, 105)
                self.assertFalse((saved / "sdimg_NEW").exists())
                self.assertEqual(outside.read_bytes(), b"outside")
                if kind == "case-conflict":
                    self.assertEqual((saved / "sdimg_data").read_bytes(), b"conflicting original")
                else:
                    self.assertEqual((saved / "sdimg_DATA").read_bytes(), b"original")
                if kind == "nested":
                    self.assertEqual((saved / "nested/file").read_bytes(), b"nested original")

    def test_merge_staging_failure_keeps_all_original_files(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_LOCAL": b"local"})
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        stage = self.root / "copy-failure"
        with patch("poc.dt_download.recv_record", side_effect=self.records(106, "PPSA12345", {"sdimg_DATA": b"new"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 106, stage)
        with patch("poc.dt_console_manifest.shutil.copyfile", side_effect=OSError("copy failed")):
            with self.assertRaisesRegex(OSError, "copy failed"):
                publish_save(self.source, stage, 106)
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, {
            "sdimg_DATA": b"original", "sdimg_LOCAL": b"local"})
        self.assertFalse(list(saved.parent.glob(".PPSA12345-download-*")))

    def test_changes_to_existing_folder_during_merge_abort_without_deleting_new_files(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_LOCAL": b"local"})
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        stage = self.root / "concurrent-change"
        with patch("poc.dt_download.recv_record", side_effect=self.records(107, "PPSA12345", {"sdimg_DATA": b"new"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 107, stage)
        copy = shutil.copyfile
        def add_file(source, target, **kwargs):
            result = copy(source, target, **kwargs)
            (saved / "sdimg_ADDED").write_bytes(b"added while staging")
            return result
        with patch("poc.dt_console_manifest.shutil.copyfile", side_effect=add_file):
            with self.assertRaisesRegex(ValueError, "changed during"):
                publish_save(self.source, stage, 107)
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, {
            "sdimg_DATA": b"original", "sdimg_LOCAL": b"local", "sdimg_ADDED": b"added while staging"})

    def test_file_added_at_backup_rename_is_restored_with_the_original_folder(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_LOCAL": b"local"})
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        stage = self.root / "rename-race"
        with patch("poc.dt_download.recv_record", side_effect=self.records(108, "PPSA12345", {"sdimg_DATA": b"new"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 108, stage)
        replace = os.replace
        def add_before_move(source, destination):
            if Path(source) == saved:
                (saved / "sdimg_ADDED").write_bytes(b"added before rename")
            return replace(source, destination)
        with patch("poc.dt_console_manifest.os.replace", side_effect=add_before_move):
            with self.assertRaisesRegex(ValueError, "changed during"):
                publish_save(self.source, stage, 108)
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, {
            "sdimg_DATA": b"original", "sdimg_LOCAL": b"local", "sdimg_ADDED": b"added before rename"})
        self.assertFalse(list(saved.parent.glob(".PPSA12345-download-*")))

    def test_nested_download_is_not_published_over_a_ready_save(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_sce_sdmemory": b"memory"})
        profile = (self.source / "manifest.json").read_bytes()
        stage = self.root / "nested-download"
        with patch("poc.dt_download.recv_record", side_effect=self.records(81, "PPSA12345", {"nested/sdimg_DATA": b"nested"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 81, stage)
        with self.assertRaisesRegex(ValueError, "invalid save path"):
            publish_save(self.source, stage, 81)
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()},
                         {"sdimg_DATA": b"original", "sdimg_sce_sdmemory": b"memory"})
        self.assertEqual((self.source / "manifest.json").read_bytes(), profile)
        self.assertFalse(list(saved.parent.glob(".PPSA12345-download-*")))

    def test_missing_ps4_companion_keeps_the_previous_ready_folder(self):
        saved = self.library / "Saves" / ACCOUNT / "CUSA12345"
        saved.mkdir(parents=True)
        (saved / "sdimg_DATA").write_bytes(b"original")
        (saved / "DATA.bin").write_bytes(b"original-key")
        profile = (self.source / "manifest.json").read_bytes()
        stage = self.root / "missing-ps4-companion"
        with patch("poc.dt_download.recv_record", side_effect=self.records(82, "CUSA12345", {"sdimg_DATA": b"new"}, save_type="savedata")), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 82, stage)
        with self.assertRaisesRegex(ValueError, "matching .bin"):
            publish_save(self.source, stage, 82)
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()},
                         {"sdimg_DATA": b"original", "DATA.bin": b"original-key"})
        self.assertEqual([entry["title"] for entry in manifest_inventory(self.source)["entries"]], ["CUSA12345"])
        self.assertEqual((self.source / "manifest.json").read_bytes(), profile)
        self.assertFalse(list(saved.parent.glob(".CUSA12345-download-*")))

    def test_complete_ps4_pair_is_published_without_save_records(self):
        saved = self.library / "Saves" / ACCOUNT / "CUSA12345"
        saved.mkdir(parents=True)
        (saved / "sdimg_DATA").write_bytes(b"original")
        (saved / "DATA.bin").write_bytes(b"original-key")
        profile = (self.source / "manifest.json").read_bytes()
        stage = self.root / "complete-ps4-pair"
        payloads = {"sdimg_DATA": b"new image", "DATA.bin": b"new key"}
        with patch("poc.dt_download.recv_record", side_effect=self.records(83, "CUSA12345", payloads, save_type="savedata")), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 83, stage)
        stable_id = publish_save(self.source, stage, 83)
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, payloads)
        inventory = manifest_inventory(self.source)["entries"]
        self.assertEqual([(entry["id"], entry["title"], len(entry["files"])) for entry in inventory], [(stable_id, "CUSA12345", 2)])
        self.assertEqual((self.source / "manifest.json").read_bytes(), profile)
        self.assertFalse(list((self.library / "Saves").rglob("*.json")))

    def test_any_name_the_ps5_sends_is_kept(self):
        # Games name their saves as they like (Phasmophobia "SaveFile.txt",
        # ".json", long suffixes): every file the PS5 sends is part of the save.
        payloads = {"sdimg_SaveFile.txt": b"one", "sdimg_options.json": b"two", "sdimg_slot.settings_backup1": b"three"}
        self.download("PPSA12345", payloads)
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, payloads)
        inventory = manifest_inventory(self.source)["entries"]
        self.assertEqual(sorted(item["file"] for item in inventory[0]["files"]), sorted(payloads))

    def test_unsupported_download_file_keeps_the_previous_ready_folder(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original"})
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        stage = self.root / "unsupported-save-file"
        with patch("poc.dt_download.recv_record", side_effect=self.records(84, "PPSA12345", {"bad?name": b"no system can write this name"})), \
                redirect_stdout(io.StringIO()), \
                self.assertRaisesRegex(ValueError, "unsupported encrypted save filename: 'bad\\?name' \\(PPSA12345\\)\\."):
            download_entry(FakeChannel(), 84, stage)
        self.assertFalse(list(stage.rglob("bad*")), "nothing is written for a name Windows refuses")
        self.assertEqual({path.name: path.read_bytes() for path in saved.iterdir()}, {"sdimg_DATA": b"original"})
        self.assertFalse(list(saved.parent.glob(".PPSA12345-download-*")))

    def test_publish_rename_failure_rolls_back_a_replacement_folder(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_sce_sdmemory": b"memory"})
        before = load_console_manifest(self.source)
        stage = self.root / "replacement-download"
        with patch("poc.dt_download.recv_record", side_effect=self.records(8, "PPSA12345", {"sdimg_DATA": b"replacement"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 8, stage)
        replace = os.replace
        def fail_new_folder(source, destination):
            if Path(source).name.startswith(".PPSA12345-download-") and not Path(source).name.endswith("-previous"):
                raise PermissionError("save destination is locked")
            return replace(source, destination)
        with patch("poc.dt_console_manifest.os.replace", side_effect=fail_new_folder):
            with self.assertRaisesRegex(PermissionError, "locked"):
                publish_save(self.source, stage, 8)
        self.assertEqual(load_console_manifest(self.source), before)
        saved = self.library / "Saves" / ACCOUNT / "PPSA12345"
        self.assertEqual((saved / "sdimg_DATA").read_bytes(), b"original")
        self.assertEqual((saved / "sdimg_sce_sdmemory").read_bytes(), b"memory")

    def test_unknown_account_cannot_publish_under_a_guessed_owner(self):
        unknown = self.library / "Transfer-Metadata/112233445566"
        self.capture(unknown, SOURCE_USER, "0000000000000000", b"JP\0", "unknown-device")
        stage = self.root / "unknown-download"
        with patch("poc.dt_download.recv_record", side_effect=self.records(9, "PPSA12345", {"sdimg_DATA": b"unknown-owner"})), \
                redirect_stdout(io.StringIO()):
            download_entry(FakeChannel(), 9, stage)
        with self.assertRaisesRegex(ValueError, "(?i)(account|owner)"):
            publish_save(unknown, stage, 9)
        self.assertFalse((self.library / "Saves").exists())
        self.assertNotIn("saves", load_console_manifest(unknown))

    def test_ordinary_export_replace_and_zip_use_the_manifest_handle(self):
        save_id = self.download("PPSA12345", {"sdimg_DATA": b"original", "sdimg_DATA.bin": b"companion"})
        export = self.root / "export"
        export.mkdir()
        self.assertEqual(export_save(self.source, save_id, "sdimg_DATA", export).read_bytes(), b"original")
        replacement = self.root / "replacement"
        replacement.write_bytes(b"updated save bytes")
        import_save(self.source, save_id, "sdimg_DATA", replacement)
        inventory = manifest_inventory(self.source)
        self.assertEqual(next(item for item in inventory["entries"][0]["files"] if item["file"] == "sdimg_DATA")["size"], 18)
        archive, title, count = export_entry(self.source, save_id, self.root / "whole-save.zip")
        self.assertEqual((title, count), ("PPSA12345", 2))
        with zipfile.ZipFile(archive) as z:
            self.assertEqual(z.read("payload/sdimg_DATA"), b"updated save bytes")
            self.assertEqual(z.read("payload/sdimg_DATA.bin"), b"companion")
        self.assertFalse(list((self.library / "Saves").rglob("manifest.json")))

    def test_profile_listing_from_a_manifest_handle_does_not_add_a_duplicate_legacy_profile(self):
        self.download("PPSA12345", {"sdimg_DATA": b"original"})
        expected = ["001122334455", "AABBCCDDEEFF"]
        self.assertEqual([profile["id"] for profile in local_profiles(self.library)["profiles"]], expected)
        self.assertEqual([profile["id"] for profile in local_profiles(self.source)["profiles"]], expected)

    def test_missing_or_redirected_payload_is_not_uploadable(self):
        save_id = self.download("PPSA12345", {"sdimg_DATA": b"original"})
        payload = self.library / "Saves" / ACCOUNT / "PPSA12345/sdimg_DATA"
        payload.unlink()
        with self.assertRaises((ValueError, OSError)):
            self.upload([save_id], name="missing")
        outside = self.root / "outside-save"
        outside.write_bytes(b"outside")
        try:
            payload.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links are unavailable")
        with self.assertRaises((ValueError, OSError)):
            self.upload([save_id], name="redirected")
        self.assertEqual(outside.read_bytes(), b"outside")


if __name__ == "__main__":
    unittest.main()
