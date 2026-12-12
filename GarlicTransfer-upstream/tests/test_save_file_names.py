import unittest

from poc.dt_console_manifest import ready_file_name, stray_note


class SaveFileNameTests(unittest.TestCase):
    """GarlicTransfer Enhanced: game-chosen PS4 save names with any short suffix."""

    def test_unusual_save_names_are_accepted(self):
        for name in ("SAVE.DAT", "SLOT.1", "Profile.data", "save 1.sav", "GAME_SAVE-02.sdat", "SAVEDATA00", "sdimg_x",
                     "SaveFile.txt", "save.json", "options.ini", "x.verylongsuffix", "Phasmophobia.settings", "slot(1).dat"):
            self.assertTrue(ready_file_name(name), name)

    def test_files_that_are_not_saves_stay_out(self):
        for name in ("readme.md", "cover.png", "old.bak", "part.tmp", ".hidden", "a/b", "desktop.ini", "Thumbs.db",
                     "bad?name", "trailing.", "con:x", "backup.zip", "manifest.json", "metadata.db",
                     "metadata.db-journal"):
            self.assertFalse(ready_file_name(name), name)

    def test_txt_saves_are_saves_and_notes_stay_out(self):
        # Some games name their saves "<name>.txt" (0.4.19 accepted them).
        self.assertTrue(ready_file_name("GameSave.txt"))
        self.assertTrue(ready_file_name("sdimg_Profile.txt"))
        folder = ["GameSave.txt", "GameSave.txt.bin", "notes.txt", "sdimg_Profile.txt"]
        self.assertFalse(stray_note("GameSave.txt", folder), "PS4 save with its sealed key")
        self.assertFalse(stray_note("sdimg_Profile.txt", folder), "PS5 image")
        self.assertTrue(stray_note("notes.txt", folder), "a note next to the saves")
        self.assertFalse(stray_note("SAVEDATA00", folder))


if __name__ == "__main__":
    unittest.main()
