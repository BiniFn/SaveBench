import io
import json
import os
import shutil
import sqlite3
import struct
import tempfile
import unittest
from contextlib import ExitStack, closing, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from poc import dt_backend
from poc.dt_console_manifest import load_console_manifest, manifest_inventory, stable_save_id
from poc.dt_layout import metadata_file


class ConsoleDownloadSessionTests(unittest.TestCase):
    # Function = Session Fixture
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.library = self.root / "library"
        self.handle = self.library / "Transfer-Metadata/001122334455"
        self.database = self.root / "source.db"
        self.session_paths = []
        self.events = []
        self.closed = []
        self.requests = []
        shutil.copyfile(Path(__file__).resolve().parent.parent / "poc/templates/single-save.db", self.database)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE user_info_tbl SET user_id=?, account_id=?, uuid=?, user_name='Player'",
                       (0x11223344, int("0102030405060708", 16), "0102030405060708"))
            db.execute("DELETE FROM dir_entry_info_tbl")
            db.execute("INSERT INTO dir_entry_info_tbl VALUES (41, ?, 1, 3, 0, '', '', 8, 8, 8, 0)",
                       ("/user/home/11223344/savedata_prospero/PPSA12345/",))

    # Function = Download Fixture
    def run_download(self, metadata_only=False, fail=False, requests=None, session_parent=None,
                     source_path="/user/home/11223344/savedata_prospero/PPSA12345/sdimg_DATA"):
        channel = SimpleNamespace(sock=SimpleNamespace(settimeout=lambda value: None), recv_key=None,
                                  recv_nonce=None, recv_sequence=0, close=lambda: self.closed.append("data"),
                                  request=lambda command, body: 7, response=lambda command, sub: (0, b""))
        command = SimpleNamespace(close=lambda: self.closed.append("command"),
                                  request=lambda code, body: self.requests.append(code) or 7,
                                  response=lambda code, sub: (0, b""))
        def metadata(data, output):
            self.session_paths.append(Path(output))
            destination = metadata_file(output, for_write=True)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.database, destination)
        header = bytearray(1304)
        struct.pack_into("<II", header, 0, 0x35504647, 41)
        struct.pack_into("<Q", header, 0x20, 8)
        struct.pack_into("<Q", header, 0xF0, 8)
        path = source_path.encode()
        header[276:276 + len(path)] = path
        final = bytearray(1304)
        struct.pack_into("<II", final, 0, 0x35504647, 41)
        final[274] = 1
        records = [bytes(header), EOFError("connection lost")] if fail else [bytes(header), b"raw-save", bytes(final)]
        with ExitStack() as stack:
            stack.enter_context(patch.object(dt_backend, "launch_console", return_value=b"host-id:001122334455\nsystem-version:13600000\n"))
            stack.enter_context(patch.object(dt_backend, "open_data_channel", return_value=channel))
            stack.enter_context(patch.object(dt_backend, "DtChannel", return_value=command))
            stack.enter_context(patch.object(dt_backend, "download_metadata", side_effect=metadata))
            stack.enter_context(patch.object(dt_backend, "read_user_registry", return_value=b"JP\0"))
            stack.enter_context(patch.object(dt_backend, "emit", side_effect=lambda kind, **values: self.events.append({"type": kind, **values})))
            stack.enter_context(patch("poc.dt_download.recv_record", side_effect=records))
            if requests is not None:
                stack.enter_context(patch.object(dt_backend.sys, "stdin", requests))
            if session_parent is not None:
                stack.enter_context(patch.dict(os.environ, {"DT_DOWNLOAD_SESSION_ROOT": str(session_parent)}))
            stack.enter_context(redirect_stdout(io.StringIO()))
            dt_backend.download({"consoleManifest": True, "libraryRoot": str(self.library), "hostId": "001122334455",
                                 "output": str(self.handle), "oracleHost": "127.0.0.1", "clientHost": "127.0.0.1",
                                 "interface": 1, "skipPower": requests is None, "metadataOnly": metadata_only,
                                 "entryIds": [41], "waitForSelection": requests is not None,
                                 "accountId": str(int("0102030405060708", 16))})

    def test_metadata_only_keeps_one_console_profile_without_downloaded_database(self):
        self.run_download(metadata_only=True)
        document = load_console_manifest(self.handle)
        self.assertEqual(document["users"]["11223344"]["accountId"], "0102030405060708")
        self.assertEqual(document["users"]["11223344"]["registry"], {"0x8c0": b"JP\0".hex()})
        self.assertNotIn("saves", document)
        self.assertEqual([path.relative_to(self.library).as_posix() for path in self.library.rglob("*") if path.is_file()],
                         ["Transfer-Metadata/001122334455/manifest.json"])
        self.assertTrue(all(not path.exists() for path in self.session_paths))

    def test_complete_download_publishes_raw_files_and_remaps_changed_catalogue_ids(self):
        self.run_download()
        expected = self.library / "Saves/0102030405060708/PPSA12345/sdimg_DATA"
        self.assertEqual(expected.read_bytes(), b"raw-save")
        stable_id = manifest_inventory(self.handle)["entries"][0]["id"]
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE dir_entry_info_tbl SET id=700")
        self.events.clear()
        self.run_download(metadata_only=True)
        entries = next(event["entries"] for event in self.events if event["type"] == "entries")
        self.assertEqual(entries[0]["id"], 700)
        self.assertTrue(entries[0]["downloaded"])
        self.assertEqual(entries[0]["libraryEntryId"], stable_id)
        self.assertFalse(list(self.library.rglob("*.db")))
        self.assertEqual(len(list(self.library.rglob("manifest.json"))), 1)
        self.assertTrue(all(not path.exists() for path in self.session_paths))

    def test_browse_fetches_new_games_without_adding_local_only_games_to_console_catalogue(self):
        self.run_download()
        local_only = self.library / "Saves/0102030405060708/PPSA54321/sdimg_LOCAL"
        local_only.parent.mkdir(parents=True)
        local_only.write_bytes(b"synthetic-local-only-save")
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE dir_entry_info_tbl SET id=700")
            db.execute("INSERT INTO dir_entry_info_tbl VALUES (701, ?, 1, 3, 0, '', '', 24, 24, 24, 0)",
                       ("/user/home/11223344/savedata_prospero/PPSA67890/",))
        self.events.clear()

        self.run_download(metadata_only=True)

        entries = next(event["entries"] for event in self.events if event["type"] == "entries")
        self.assertEqual({entry["id"]: entry["title"] for entry in entries},
                         {700: "PPSA12345", 701: "PPSA67890"})
        self.assertTrue(next(entry for entry in entries if entry["id"] == 700)["downloaded"])
        fresh = next(entry for entry in entries if entry["id"] == 701)
        self.assertEqual(fresh["size"], 24)
        self.assertFalse(fresh["downloaded"])
        self.assertNotIn("libraryEntryId", fresh)
        self.assertEqual(len(self.session_paths), 2)
        self.assertNotEqual(*self.session_paths)
        self.assertTrue(all(not path.exists() for path in self.session_paths))
        self.assertFalse(list(self.library.rglob("*.db")))
        self.assertEqual(local_only.read_bytes(), b"synthetic-local-only-save")

    def test_redownload_adds_new_files_and_replaces_matching_names_without_removing_other_saves(self):
        self.run_download()
        folder = self.library / "Saves/0102030405060708/PPSA12345"
        original = folder / "sdimg_DATA"
        original.write_bytes(b"older-local-save")

        self.run_download(source_path="/user/home/11223344/savedata_prospero/PPSA12345/sdimg_SECOND")

        self.assertEqual(original.read_bytes(), b"older-local-save")
        self.assertEqual((folder / "sdimg_SECOND").read_bytes(), b"raw-save")
        self.assertEqual({path.name for path in folder.iterdir()}, {"sdimg_DATA", "sdimg_SECOND"})

        self.run_download()

        self.assertEqual(original.read_bytes(), b"raw-save")
        self.assertEqual((folder / "sdimg_SECOND").read_bytes(), b"raw-save")
        self.assertEqual({path.name for path in folder.iterdir()}, {"sdimg_DATA", "sdimg_SECOND"})
        self.assertTrue(all(not path.exists() for path in self.session_paths))
        self.assertFalse(list(self.library.rglob("*.db")))

    def test_local_copy_marker_does_not_claim_console_size_matches_local_files(self):
        self.run_download()
        local = self.library / "Saves/0102030405060708/PPSA12345/sdimg_DATA"
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE dir_entry_info_tbl SET actual_size=32, transfer_size=32, required_size=32")
        self.events.clear()

        self.run_download(metadata_only=True)

        entry = next(event["entries"][0] for event in self.events if event["type"] == "entries")
        self.assertEqual(entry["size"], 32)
        self.assertNotEqual(entry["size"], local.stat().st_size)
        self.assertTrue(entry["downloaded"])
        self.assertEqual(entry["libraryEntryId"],
                         stable_save_id("0102030405060708", "PPSA12345", "savedata_prospero"))
        self.assertEqual(local.read_bytes(), b"raw-save")
        self.assertFalse(any(event["type"] == "downloaded" for event in self.events))

    def test_local_copy_markers_match_account_game_and_platform(self):
        self.run_download()
        ps4 = self.library / "Saves/1112131415161718/CUSA12345"
        ps4.mkdir(parents=True)
        (ps4 / "sdimg_DATA").write_bytes(b"synthetic-ps4-image")
        (ps4 / "DATA.bin").write_bytes(b"synthetic-ps4-key")
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO user_info_tbl SELECT ?, ?, trophy_sync, ?, login_id, online_id, avatar, "
                       "npenv, online_user, target_owner, target_user_id, ?, savedata_auto_upload, savedata_auto_sync "
                       "FROM user_info_tbl WHERE user_id=?",
                       (0x55667788, "Second Player", int("1112131415161718", 16), "1112131415161718", 0x11223344))
            db.executemany("INSERT INTO dir_entry_info_tbl VALUES (?, ?, 1, 3, 0, '', '', 16, 16, 16, 0)", [
                (42, "/user/home/55667788/savedata_prospero/PPSA12345/"),
                (43, "/user/home/11223344/savedata/CUSA12345/"),
                (44, "/user/home/55667788/savedata/CUSA12345/"),
            ])
        self.events.clear()

        self.run_download(metadata_only=True)

        entries = next(event["entries"] for event in self.events if event["type"] == "entries")
        self.assertEqual({entry["id"]: entry["downloaded"] for entry in entries},
                         {41: True, 42: False, 43: False, 44: True})
        expected = {
            41: stable_save_id("0102030405060708", "PPSA12345", "savedata_prospero"),
            44: stable_save_id("1112131415161718", "CUSA12345", "savedata"),
        }
        self.assertEqual({entry["id"]: entry["libraryEntryId"] for entry in entries if "libraryEntryId" in entry},
                         expected)
        self.assertEqual({entry["id"]: entry["owner"] for entry in entries},
                         {41: "11223344", 42: "55667788", 43: "11223344", 44: "55667788"})

    def test_completed_download_emits_live_payload_progress_before_session_completion(self):
        with patch("poc.dt_download.time.monotonic", return_value=0):
            self.run_download()
        progress = [event for event in self.events if event["type"] == "file-progress"]
        self.assertEqual(len(progress), 2)
        self.assertEqual(progress[0], {"type": "file-progress", "entryId": 41,
                         "path": "/user/home/11223344/savedata_prospero/PPSA12345/sdimg_DATA",
                         "received": 0, "total": 8, "complete": False,
                         "bytesPerSecond": None, "etaSeconds": None})
        self.assertEqual(progress[-1], {**progress[0], "received": 8, "complete": True, "etaSeconds": 0})
        self.assertLess(self.events.index(progress[-1]),
                        next(index for index, event in enumerate(self.events) if event["type"] == "done"))

    def test_backup_cleanup_warning_is_logged_without_failing_the_download(self):
        self.run_download()
        self.events.clear()
        remove = shutil.rmtree

        # Function = Locked Backup
        def locked(folder, *args, **kwargs):
            if Path(folder).name.endswith("-previous"):
                raise PermissionError("backup is locked")
            return remove(folder, *args, **kwargs)

        with patch("poc.dt_console_manifest.shutil.rmtree", side_effect=locked), \
                patch("poc.dt_console_manifest.time.sleep"):
            self.run_download()
        self.assertEqual((self.library / "Saves/0102030405060708/PPSA12345/sdimg_DATA").read_bytes(), b"raw-save")
        self.assertTrue(any(event["type"] == "done" for event in self.events))
        self.assertTrue(any(event["type"] == "log" and "[cleanup]" in event["message"]
                            and "backup is locked" in event["message"] for event in self.events))
        self.assertFalse(any(event["type"] == "error" for event in self.events))

    def test_failed_download_does_not_emit_completed_progress(self):
        with self.assertRaises(EOFError):
            self.run_download(fail=True)
        progress = [event for event in self.events if event["type"] == "file-progress"]
        self.assertEqual(len(progress), 1)
        self.assertFalse(progress[0]["complete"])

    def test_experimental_app_download_emits_package_byte_progress(self):
        source = "/user/app/PPSA05688/app.pkg"
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("UPDATE dir_entry_info_tbl SET path=?,target_type=1", ("/user/app/PPSA05688/",))
        with patch("poc.dt_download.time.monotonic", return_value=0):
            self.run_download(source_path=source)
        progress = [event for event in self.events if event["type"] == "file-progress"]
        self.assertEqual([(event["received"], event["total"], event["complete"]) for event in progress],
                         [(0, 8, False), (8, 8, True)])
        self.assertTrue(all(event["path"] == source for event in progress))
        destination = self.library / "001122334455/Other Needed Data/41/app.pkg"
        self.assertEqual(destination.read_bytes(), b"raw-save")

    def test_interrupted_download_keeps_previous_save_and_removes_session_staging(self):
        self.run_download()
        expected = self.library / "Saves/0102030405060708/PPSA12345/sdimg_DATA"
        original = (self.handle / "manifest.json").read_bytes()
        with self.assertRaises(EOFError):
            self.run_download(fail=True)
        self.assertEqual(expected.read_bytes(), b"raw-save")
        self.assertEqual((self.handle / "manifest.json").read_bytes(), original)
        self.assertTrue(all(not path.exists() for path in self.session_paths))
        self.assertFalse(list(self.library.rglob("*.part")))

    def test_active_session_keeps_catalogue_until_finish_then_removes_all_temporary_data(self):
        parent = self.root / "app-download-session"
        parent.mkdir()
        expected = self.library / "Saves/0102030405060708/PPSA12345/sdimg_DATA"

        # Function = Session Selection
        def selections():
            self.assertEqual(len(self.session_paths), 1)
            session = self.session_paths[0]
            self.assertEqual(session.parent, parent)
            self.assertTrue(metadata_file(session).is_file())
            self.assertFalse(expected.exists())
            yield json.dumps({"entryIds": [41]}) + "\n"
            self.assertEqual(expected.read_bytes(), b"raw-save")
            self.assertTrue(metadata_file(session).is_file())
            self.assertEqual(sum(event["type"] == "ready" for event in self.events), 2)
            self.assertEqual(sum(event["type"] == "downloaded" for event in self.events), 1)
            self.assertFalse(list(self.library.rglob("*.db")))
            self.assertFalse(list(session.glob("save-*")))
            yield json.dumps({"action": "finish"}) + "\n"

        self.run_download(requests=selections(), session_parent=parent)
        self.assertEqual(expected.read_bytes(), b"raw-save")
        self.assertEqual(self.requests, [0x91, 0x94])
        self.assertEqual(self.closed, ["data", "command"])
        self.assertTrue(parent.is_dir())
        self.assertEqual(list(parent.iterdir()), [])
        self.assertTrue(all(not path.exists() for path in self.session_paths))
        self.assertEqual(sum(event["type"] == "done" for event in self.events), 1)

    def test_stdin_close_cleans_session_without_removing_published_save_or_owned_parent(self):
        parent = self.root / "app-download-session"
        parent.mkdir()
        marker = parent / "node-owned.txt"
        marker.write_text("keep parent ownership")
        self.run_download(requests=iter([json.dumps({"entryIds": [41]}) + "\n"]), session_parent=parent)
        self.assertEqual(self.closed, ["data", "command"])
        self.assertEqual(self.requests, [0x91])
        self.assertEqual(list(parent.iterdir()), [marker])
        self.assertEqual((self.library / "Saves/0102030405060708/PPSA12345/sdimg_DATA").read_bytes(), b"raw-save")
        self.assertTrue(all(not path.exists() for path in self.session_paths))
        self.assertFalse(list(self.library.rglob("*.db")))

    def test_interactive_error_cleans_session_before_application_close(self):
        parent = self.root / "app-download-session"
        parent.mkdir()
        self.run_download()
        self.closed.clear()
        before = (self.library / "Saves/0102030405060708/PPSA12345/sdimg_DATA").read_bytes()
        with self.assertRaises(EOFError):
            self.run_download(fail=True, requests=iter([json.dumps({"entryIds": [41]}) + "\n"]), session_parent=parent)
        self.assertEqual(self.closed, ["data", "command"])
        self.assertEqual(list(parent.iterdir()), [])
        self.assertEqual((self.library / "Saves/0102030405060708/PPSA12345/sdimg_DATA").read_bytes(), before)
        self.assertTrue(all(not path.exists() for path in self.session_paths))
        self.assertFalse(list(self.library.rglob("*.db")))

    def test_metadata_only_cleans_owned_session_without_writing_save_catalogue(self):
        parent = self.root / "app-download-session"
        parent.mkdir()
        self.run_download(metadata_only=True, session_parent=parent)
        self.assertEqual(list(parent.iterdir()), [])
        self.assertEqual(self.closed, ["data"])
        self.assertNotIn("saves", load_console_manifest(self.handle))
        self.assertFalse(list(self.library.rglob("*.db")))
        self.assertFalse((self.library / "Saves").exists())

    def test_private_session_parent_must_be_an_existing_absolute_directory(self):
        for parent in ("relative-session", self.root / "missing", self.database):
            with self.subTest(parent=str(parent)), patch.dict(os.environ, {"DT_DOWNLOAD_SESSION_ROOT": str(parent)}), \
                    patch.object(dt_backend, "download_session") as session:
                with self.assertRaisesRegex(ValueError, "session folder"):
                    dt_backend.download({"consoleManifest": True, "libraryRoot": str(self.library), "hostId": "001122334455"})
                session.assert_not_called()

    def test_linked_session_parent_is_rejected(self):
        parent = self.root / "session-parent"
        parent.mkdir()
        link = self.root / "linked-session"
        try:
            link.symlink_to(parent, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlinks unavailable: {exc}")
        with patch.dict(os.environ, {"DT_DOWNLOAD_SESSION_ROOT": str(link)}), \
                patch.object(dt_backend, "download_session") as session:
            with self.assertRaisesRegex(ValueError, "session folder"):
                dt_backend.download({"consoleManifest": True, "libraryRoot": str(self.library), "hostId": "001122334455"})
            session.assert_not_called()
        self.assertTrue(parent.is_dir())


if __name__ == "__main__":
    unittest.main()
