import sqlite3
import unittest
from contextlib import closing
from pathlib import Path


TEMPLATE = Path(__file__).resolve().parent.parent / "poc/templates/single-save.db"


class TemplateIdentityTests(unittest.TestCase):
    def test_template_contains_only_the_example_profile(self):
        with closing(sqlite3.connect(TEMPLATE.as_uri() + "?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("SELECT * FROM user_info_tbl").fetchall(), [
                (int("11223344", 16), "Example Player", 0, int("0102030405060708", 16),
                 "player@example.invalid", "ExamplePlayer", "", "np", 1, 1, 0,
                 "0102030405060708", 1, 1),
            ])
            self.assertEqual(db.execute("SELECT * FROM device_info_tbl").fetchall(), [
                (1, "PS5", "00112233445566778899aabbccddeeff", 1, 0, 0, 0),
            ])

    def test_template_has_only_demo_save_data_and_no_unused_pages(self):
        with closing(sqlite3.connect(TEMPLATE.as_uri() + "?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("SELECT * FROM dir_entry_info_tbl").fetchall(), [
                (137, "/user/home/11223344/savedata_prospero/PPSA01289/", 1, 3, 0,
                 "", "", 8, 8, 8, 0),
            ])
            self.assertEqual(db.execute("SELECT * FROM users_savedata_tbl").fetchall(), [
                (int("11223344", 16), "PPSA01289", "PPSA01289", 8, 0, 1, 1, 0, 1700000000),
            ])
            for table in ("app_info_tbl", "app_service_ac_tbl", "app_service_fgc_tbl", "capture_info_tbl"):
                self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
            self.assertEqual(db.execute("PRAGMA freelist_count").fetchone()[0], 0)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
