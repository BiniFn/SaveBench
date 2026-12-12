import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path

from poc.dt_backend import list_inventory


class AppInventoryTests(unittest.TestCase):
    def test_missing_metadata_is_not_created(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "missing.db"
            with self.assertRaisesRegex(ValueError, "Browse console saves again"):
                list_inventory(path)
            self.assertFalse(path.exists())

    def test_wrong_schema_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wrong.db"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE unrelated (id)")
            with self.assertRaisesRegex(ValueError, "Invalid transfer metadata"):
                list_inventory(path)

    def test_all_entry_types_are_categorized(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "metadata.db"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE dir_entry_info_tbl (id, path, actual_size, target_type)")
                db.executemany(
                    "INSERT INTO dir_entry_info_tbl VALUES (?, ?, ?, ?)",
                    [
                        (1, "/system_data/priv/cache/profile/0x11223344/", 475760, 0),
                        (349, "/user/app/PPSA98513/", 43763, 1),
                        (348, "/user/app/PPSA98513/sce_sys/", 16633876, 1),
                        (122, "/user/home/11223344/savedata_prospero/PPSA21564/", 20971520, 3),
                        (126, "/user/home/11223344/savedata_prospero_for_cloud/syndy_auto_sync/", 65536, 3),
                        (87, "/user/av_contents/", 1056720102, 2),
                        (5, "/system_data/priv/appmeta/NPXS40074/", 160, 1),
                        (205, "/user/playgo/app/IV0005-PPSA01385_00-DIAGQAINSPECTION/00/", 2156, 1),
                    ],
                )
                db.execute("CREATE TABLE user_info_tbl (user_id, user_name, login_id, online_id)")
                db.execute("INSERT INTO user_info_tbl VALUES (287454020, 'tester', 'tester@example.invalid', 'tester')")

            entry_directory = Path(folder) / "126"
            entry_directory.mkdir()
            (entry_directory / "save.bin").write_bytes(b"cloud")
            (entry_directory / "manifest.json").write_text(json.dumps({
                "126": {
                    "files": [{
                        "path": "/user/home/11223344/savedata_prospero_for_cloud/syndy_auto_sync/save.bin",
                        "file": "save.bin",
                        "header": "aa",
                    }],
                    "final_header": "bb",
                },
            }))

            output = io.StringIO()
            with redirect_stdout(output):
                list_inventory(path)
            event = json.loads(output.getvalue())
            self.assertEqual(event["type"], "inventory")
            self.assertEqual([entry["id"] for entry in event["entries"]], [1, 5, 87, 122, 126, 205, 348, 349])
            entries = {entry["id"]: entry for entry in event["entries"]}
            self.assertEqual(entries[1]["kind"], "profile")
            self.assertEqual(entries[5]["kind"], "other")
            self.assertEqual(entries[87]["kind"], "media")
            self.assertEqual(entries[122]["kind"], "save")
            self.assertEqual(entries[122]["owner"], "11223344")
            self.assertEqual(entries[126]["kind"], "save")
            self.assertFalse(entries[126]["downloaded"])
            self.assertEqual(entries[205]["kind"], "other")
            self.assertEqual(entries[348]["kind"], "app")
            self.assertEqual(entries[349]["kind"], "app")
            self.assertEqual(entries[349]["owner"], "console")
            self.assertEqual(entries[349]["size"], 43763)


if __name__ == "__main__":
    unittest.main()
