import ctypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux native check")
class LocalPlatformTests(unittest.TestCase):
    # Function = Native Setup
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which("cc")
        if not compiler:
            raise unittest.SkipTest("C compiler unavailable")
        cls.temporary = tempfile.TemporaryDirectory(prefix="garlic-local-platform-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        source = Path(__file__).resolve().parents[1] / "poc/local_worker/src"
        library = cls.root / "platform.so"
        read_probe = cls.root / "read_probe.c"
        read_probe.write_text("""#include <dirent.h>
#include <errno.h>
static int fail_read;
void fail_next_directory_read(void) { fail_read = 1; }
struct dirent *__real_readdir(DIR *directory);
struct dirent *__wrap_readdir(DIR *directory) {
    if (fail_read) { fail_read = 0; errno = EIO; return 0; }
    return __real_readdir(directory);
}
""")
        subprocess.run([compiler, "-shared", "-fPIC", "-std=c11", "-D_DEFAULT_SOURCE",
                        "-Wall", "-Wextra", "-Werror", "-I", str(source),
                        str(source / "local_platform.c"), str(source / "json.c"), str(read_probe),
                        "-Wl,--wrap=readdir", "-o", str(library)],
                       check=True, capture_output=True, text=True)
        cls.native = ctypes.CDLL(str(library))
        cls.native.local_job_platform.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
        cls.native.local_account_bytes.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p]
        cls.native.local_validate_image.argtypes = [ctypes.c_char_p, ctypes.c_int]
        cls.native.local_save_name.argtypes = [ctypes.c_char_p]
        cls.native.local_save_size.argtypes = [ctypes.c_int, ctypes.c_int]
        cls.native.local_save_size.restype = ctypes.c_uint64
        cls.native.local_find_save_files.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_int]
        cls.native.local_find_error.argtypes = [ctypes.c_int]
        cls.native.local_find_error.restype = ctypes.c_char_p
        cls.copy_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_char_p)
        cls.native.local_publish_save.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, cls.copy_type]
        cls.native.local_stage_file.argtypes = [ctypes.c_char_p]

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(self.directory.cleanup)
        self.work = Path(self.directory.name)

    # Function = Save Fixture
    def image(self, name="SAVE", ps4=True, keyset=10):
        filename = self.work / name
        filename.parent.mkdir(parents=True, exist_ok=True)
        data = bytearray(0x860)
        if ps4:
            data[0] = 1
        else:
            data[0x800:0x808] = b"pfsSKKey"
        filename.write_bytes(data)
        if ps4:
            companion = filename.with_name(filename.name.removeprefix("sdimg_") + ".bin")
            sealed = bytearray(96)
            sealed[:8] = b"pfsSKKey"
            sealed[8:10] = keyset.to_bytes(2, "little")
            companion.write_bytes(sealed)
        return filename

    def test_job_platform_defaults_to_ps5_and_rejects_invalid_values(self):
        for payload, expected in (({}, 0), ({"platform": "ps5"}, 0), ({"platform": "ps4"}, 1)):
            result = ctypes.c_int(-1)
            self.assertEqual(self.native.local_job_platform(json.dumps(payload).encode(), ctypes.byref(result)), 0)
            self.assertEqual(result.value, expected)
        for value in (None, "", "PS4", "ps3", "ps4-unknown", 4):
            self.assertEqual(self.native.local_job_platform(json.dumps({"platform": value}).encode(), ctypes.byref(ctypes.c_int())), -1)

    def test_account_conversion_preserves_leading_zeros_and_ps5_wire_order(self):
        for ps4, account, expected in ((1, b"0102030405060708", "0807060504030201"),
                                       (1, b"8000000000000000", "0000000000000080"),
                                       (0, b"0807060504030201", "0807060504030201")):
            output = ctypes.create_string_buffer(8)
            self.assertEqual(self.native.local_account_bytes(account, ps4, output), 0)
            self.assertEqual(output.raw.hex(), expected)
        for value in (b"", b"1234", b"010203040506070g", b"01020304050607080"):
            self.assertEqual(self.native.local_account_bytes(value, 1, ctypes.create_string_buffer(8)), -1)

    def test_ps4_companion_accepts_both_main_names_and_future_keysets(self):
        for name in ("SAVE", "sdimg_OTHER"):
            main = self.image(name, keyset=0xffff)
            self.assertEqual(self.native.local_validate_image(os.fsencode(main), 1), 0)
            self.assertEqual(self.native.local_validate_image(os.fsencode(main), 0), -1)

    def test_companion_matching_is_case_insensitive(self):
        main = self.image("sdimg_SAVE")
        (self.work / "SAVE.bin").rename(self.work / "save.BIN")
        self.assertEqual(self.native.local_validate_image(os.fsencode(main), 1), 0)

    def test_missing_unrelated_short_and_ambiguous_companions_reject(self):
        main = self.image()
        key = self.work / "SAVE.bin"
        original = key.read_bytes()
        key.rename(self.work / "OTHER.bin")
        self.assertEqual(self.native.local_validate_image(os.fsencode(main), 1), -1)
        key.write_bytes(original[:-1])
        self.assertEqual(self.native.local_validate_image(os.fsencode(main), 1), -1)
        key.write_bytes(original)
        (self.work / "save.BIN").write_bytes(original)
        self.assertEqual(self.native.local_validate_image(os.fsencode(main), 1), -1)

    def test_ps5_embedded_key_and_bin_main_remain_ps5(self):
        for name in ("DATA", "DATA.bin"):
            main = self.image(name, ps4=False)
            self.assertEqual(self.native.local_validate_image(os.fsencode(main), 0), 0)
            self.assertEqual(self.native.local_validate_image(os.fsencode(main), 1), -1)
        paths = (ctypes.c_char * 1024 * 8)()
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), 2)

    def test_save_names_and_block_units(self):
        for value in ("SAVE", "sdimg_SAVE", "x" * 255):
            self.assertEqual(self.native.local_save_name(json.dumps({"savename": value}).encode()), 0)
        for value in ("", "../SAVE", "a/b", "a\\b", "a:b", "x" * 256, "a\nname"):
            self.assertEqual(self.native.local_save_name(json.dumps({"savename": value}).encode()), -1)
        self.assertEqual(self.native.local_save_size(160, 1), 5 * 1024 * 1024)
        self.assertEqual(self.native.local_save_size(160, 0), 10 * 1024 * 1024)
        self.assertEqual(self.native.local_save_size(-1, 1), 0)

    def test_nested_save_discovery_ignores_keys_and_metadata(self):
        self.image("CUSA12345/SAVE")
        self.image("CUSA54321/OTHER")
        (self.work / "_export_info.json").write_text("{}")
        paths = (ctypes.c_char * 1024 * 8)()
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), 2)
        self.assertEqual({Path(os.fsdecode(item.value)).name for item in paths[:2]}, {"SAVE", "OTHER"})
        self.image("CUSA99999/SAVE")
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), -5)
        self.assertIn(b"unique filenames", self.native.local_find_error(-5))

    def test_empty_and_unavailable_folders_have_distinct_outcomes(self):
        paths = (ctypes.c_char * 1024 * 8)()
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), 0)
        self.assertEqual(self.native.local_find_error(0), b"No save files found")
        for filename in (self.work / "missing", self.work / "metadata.json"):
            if filename.suffix:
                filename.write_text("{}")
            self.assertEqual(self.native.local_find_save_files(os.fsencode(filename), paths, 8), -1)
        self.assertIn(b"open", self.native.local_find_error(-1))

    def test_save_count_limit_is_reported(self):
        self.image("ONE")
        self.image("TWO")
        paths = (ctypes.c_char * 1024 * 1)()
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 1), -4)
        self.assertIn(b"save count", self.native.local_find_error(-4))

    def test_folder_depth_is_reported(self):
        self.image("/".join(["nested"] * 17 + ["SAVE"]))
        paths = (ctypes.c_char * 1024 * 8)()
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), -3)
        self.assertIn(b"nesting depth", self.native.local_find_error(-3))

    def test_path_overflow_is_reported(self):
        self.image("/".join(["x" * 200] * 5 + ["SAVE"]))
        paths = (ctypes.c_char * 1024 * 8)()
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), -7)
        self.assertIn(b"path length", self.native.local_find_error(-7))

    def test_symbolic_links_are_reported(self):
        main = self.image()
        (self.work / "alias").symlink_to(main)
        paths = (ctypes.c_char * 1024 * 8)()
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), -6)
        self.assertIn(b"symbolic links", self.native.local_find_error(-6))

    def test_directory_read_failure_is_reported_and_does_not_leak_between_scans(self):
        self.image()
        paths = (ctypes.c_char * 1024 * 8)()
        self.native.fail_next_directory_read()
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), -2)
        self.assertIn(b"read", self.native.local_find_error(-2))
        self.assertEqual(self.native.local_find_save_files(os.fsencode(self.work), paths, 8), 1)

    def test_ps4_result_copies_both_files_before_removing_staging(self):
        for name in ("SAVE", "sdimg_OTHER"):
            with self.subTest(name=name):
                source = self.work / ("_local_uuid_" + name)
                source.write_bytes(b"encrypted-image")
                key = source.with_name(source.name + ".bin")
                key.write_bytes(b"pfsSKKey" + bytes(88))
                destination = self.work / name
                observations = []

                @self.copy_type
                def copy(original, output):
                    observations.append(source.exists() and key.exists())
                    try:
                        Path(os.fsdecode(output)).write_bytes(Path(os.fsdecode(original)).read_bytes())
                        return 0
                    except OSError:
                        return -1

                self.assertEqual(self.native.local_publish_save(os.fsencode(source), os.fsencode(destination), 1, copy), 0)
                self.assertEqual(observations, [True, True])
                self.assertEqual(destination.read_bytes(), b"encrypted-image")
                self.assertEqual(destination.with_name(name + ".bin").read_bytes(), b"pfsSKKey" + bytes(88))
                self.assertFalse(source.exists())
                self.assertFalse(key.exists())

    def test_failed_companion_copy_removes_partial_result_and_defers_staging_cleanup(self):
        source = self.work / "_local_uuid_SAVE"
        source.write_bytes(b"encrypted-image")
        key = source.with_name(source.name + ".bin")
        key.write_bytes(b"sealed-key")
        destination = self.work / "SAVE"
        count = 0

        @self.copy_type
        def copy(original, output):
            nonlocal count
            count += 1
            Path(os.fsdecode(output)).write_bytes(b"partial" if count == 2 else Path(os.fsdecode(original)).read_bytes())
            return -1 if count == 2 else 0

        self.native.local_stage_files_begin()
        self.assertEqual(self.native.local_stage_file(os.fsencode(source)), 0)
        self.assertEqual(self.native.local_publish_save(os.fsencode(source), os.fsencode(destination), 1, copy), -1)
        self.assertFalse(destination.exists())
        self.assertFalse(destination.with_name("SAVE.bin").exists())
        self.assertEqual(source.read_bytes(), b"encrypted-image")
        self.assertEqual(key.read_bytes(), b"sealed-key")
        self.native.local_stage_files_clear()
        self.assertFalse(source.exists())
        self.assertFalse(key.exists())

    def test_missing_ps4_result_key_fails_and_keeps_staging_for_cleanup(self):
        source = self.work / "_local_uuid_SAVE"
        source.write_bytes(b"encrypted-image")
        destination = self.work / "SAVE"

        @self.copy_type
        def copy(original, output):
            try:
                shutil.copyfile(os.fsdecode(original), os.fsdecode(output))
                return 0
            except OSError:
                return -1

        self.native.local_stage_files_begin()
        self.assertEqual(self.native.local_stage_file(os.fsencode(source)), 0)
        self.assertEqual(self.native.local_publish_save(os.fsencode(source), os.fsencode(destination), 1, copy), -1)
        self.assertFalse(destination.exists())
        self.assertFalse(destination.with_name("SAVE.bin").exists())
        self.assertEqual(source.read_bytes(), b"encrypted-image")
        self.native.local_stage_files_clear()
        self.assertFalse(source.exists())

    def test_ps5_result_remains_a_single_file(self):
        source = self.work / "_local_uuid_DATA.bin"
        source.write_bytes(b"ps5-image")
        destination = self.work / "DATA.bin"
        calls = []

        @self.copy_type
        def copy(original, output):
            calls.append(os.fsdecode(original))
            Path(os.fsdecode(output)).write_bytes(Path(os.fsdecode(original)).read_bytes())
            return 0

        self.assertEqual(self.native.local_publish_save(os.fsencode(source), os.fsencode(destination), 0, copy), 0)
        self.assertEqual(calls, [str(source)])
        self.assertEqual(destination.read_bytes(), b"ps5-image")
        self.assertFalse(source.exists())
        self.assertFalse(destination.with_name("DATA.bin.bin").exists())


if __name__ == "__main__":
    unittest.main()
