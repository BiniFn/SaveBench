import hashlib
import io
import json
import struct
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from poc.dt_download import FileProgress, download_entry
from test_app_download import FakeChannel


ENTRY = 296
SOURCE = "/user/app/PPSA05688/app.pkg"


# Function = File Header
def header(path=SOURCE, size=0, final=False):
    value = bytearray(1304)
    struct.pack_into("<II", value, 0, 0x35504647, ENTRY)
    struct.pack_into("<Q", value, 240, size)
    encoded = path.encode()
    value[276:276 + len(encoded)] = encoded
    value[274] = int(final)
    return bytes(value)


class DownloadProgressTests(unittest.TestCase):
    # Function = Progress Fixture
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.output = Path(temporary.name)
        self.destination = self.output / "Other Needed Data" / str(ENTRY) / "app.pkg"
        self.clock = 0.0
        self.events = []

    # Function = Progress Capture
    def capture(self, event):
        self.events.append((self.clock, event))
        if event["complete"]:
            self.assertTrue(self.destination.is_file())
            self.assertFalse(self.destination.with_suffix(".pkg.part").exists())

    # Function = Download Records
    def download(self, records, callback=None, **kwargs):
        records = iter(records)

        def receive(*args):
            when, value = next(records)
            self.clock = when
            if isinstance(value, BaseException):
                raise value
            return value

        with patch("poc.dt_download.time.monotonic", side_effect=lambda: self.clock), \
                patch("poc.dt_download.recv_record", side_effect=receive), redirect_stdout(io.StringIO()):
            return download_entry(FakeChannel(), ENTRY, self.output, on_progress=callback or self.capture, **kwargs)

    def test_payload_counts_ignore_record_padding_and_finish_after_file_is_saved(self):
        payload = b"abcdef"
        self.download([(0, header(size=6)), (0.6, b"abc"), (1.2, b"def" + bytes(10)), (1.2, header(final=True))])
        self.assertEqual(self.destination.read_bytes(), payload)
        self.assertEqual([(event["received"], event["complete"]) for _, event in self.events],
                         [(0, False), (3, False), (6, False), (6, True)])
        for _, event in self.events:
            self.assertEqual((event["entryId"], event["path"], event["total"]), (ENTRY, SOURCE, 6))
        self.assertEqual(self.events[-1][1]["bytesPerSecond"], 5)
        self.assertEqual(self.events[-2][1]["etaSeconds"], 1)
        self.assertEqual(self.events[-1][1]["etaSeconds"], 0)
        manifest = json.loads((self.output / "Transfer-Metadata" / str(ENTRY) / "manifest.json").read_text())
        self.assertEqual(manifest[str(ENTRY)]["files"][0]["sha256"], hashlib.sha256(payload).hexdigest())

    def test_intermediate_events_are_throttled_but_initial_and_final_are_guaranteed(self):
        records = [(0, header(size=10))]
        records.extend((number / 10, b"x") for number in range(1, 11))
        records.append((1, header(final=True)))
        self.download(records)
        self.assertEqual([event["received"] for _, event in self.events], [0, 5, 10, 10])
        self.assertFalse(self.events[0][1]["complete"])
        self.assertTrue(self.events[-1][1]["complete"])
        updates = self.events[:-1]
        self.assertTrue(all(right[0] - left[0] >= 0.5 for left, right in zip(updates, updates[1:])))

    def test_fast_file_emits_final_event_even_without_an_intermediate_update(self):
        self.download([(0, header(size=4)), (0.01, b"data"), (0.01, header(final=True))])
        self.assertEqual([(event["received"], event["complete"]) for _, event in self.events], [(0, False), (4, True)])

    def test_ignored_non_package_payload_does_not_generate_progress(self):
        self.download([(0, header("/user/app/PPSA05688/app.xml", 3)), (1, b"xml"),
                       (1, header(size=4)), (1.01, b"data"), (1.01, header(final=True))], package_only=True)
        self.assertEqual(len(self.events), 2)
        self.assertTrue(all(event["path"] == SOURCE for _, event in self.events))
        self.assertFalse(self.destination.with_name("app.xml").exists())

    def test_interrupted_read_retains_last_count_without_success(self):
        with self.assertRaisesRegex(EOFError, "connection lost"):
            self.download([(0, header(size=4)), (1, b"ab"), (1.1, EOFError("connection lost"))])
        self.assertEqual([event["received"] for _, event in self.events], [0, 2])
        self.assertFalse(any(event["complete"] for _, event in self.events))
        self.assertTrue(all(event["etaSeconds"] != 0 for _, event in self.events))
        self.assertEqual(self.events[-1][1]["etaSeconds"], 1)
        self.assertFalse(self.destination.exists())

    def test_failed_publish_does_not_report_success_or_replace_an_existing_file(self):
        self.destination.parent.mkdir(parents=True)
        self.destination.write_bytes(b"previous")
        with patch("poc.dt_download.Path.replace", side_effect=PermissionError("file is locked")):
            with self.assertRaisesRegex(PermissionError, "locked"):
                self.download([(0, header(size=4)), (1, b"data"), (1.1, header(final=True))])
        self.assertEqual(self.destination.read_bytes(), b"previous")
        self.assertFalse(any(event["complete"] for _, event in self.events))
        self.assertTrue(all(event["etaSeconds"] != 0 for _, event in self.events))
        self.assertEqual(self.events[-1][1]["received"], 4)
        self.assertEqual(self.events[-1][1]["etaSeconds"], 1)

    def test_zero_length_kept_file_has_explicit_start_and_saved_events(self):
        self.download([(0, header(size=0)), (0.01, header(final=True))])
        self.assertEqual(self.destination.read_bytes(), b"")
        self.assertEqual([(event["received"], event["total"], event["complete"]) for _, event in self.events],
                         [(0, 0, False), (0, 0, True)])
        self.assertEqual([event["etaSeconds"] for _, event in self.events], [None, 0])
        self.assertTrue(all(event["bytesPerSecond"] is None for _, event in self.events))

    def test_progress_counter_supports_large_files_without_allocating_them(self):
        events = []
        with patch("poc.dt_download.time.monotonic", side_effect=[0, 1, 2]):
            progress = FileProgress(events.append, ENTRY, SOURCE, 11709579264)
            progress.update(5000000000)
            progress.update(11709579264, complete=True)
        self.assertEqual([event["received"] for event in events], [0, 5000000000, 11709579264])
        self.assertTrue(all(event["total"] == 11709579264 for event in events))
        self.assertTrue(events[-1]["complete"])
        self.assertEqual(events[1]["bytesPerSecond"], 5000000000)
        self.assertEqual(events[1]["etaSeconds"], 2)
        self.assertEqual(events[-1]["etaSeconds"], 0)

    def test_eta_waits_for_one_second_then_declines_with_steady_progress(self):
        events = []
        with patch("poc.dt_download.time.monotonic", side_effect=[0, 0.5, 1, 2]):
            progress = FileProgress(events.append, ENTRY, SOURCE, 1000)
            progress.update(50)
            progress.update(100)
            progress.update(200)
        self.assertEqual([event["etaSeconds"] for event in events], [None, None, 9, 8])
        self.assertEqual([event["bytesPerSecond"] for event in events], [None, None, 100, 100])

    def test_eta_tracks_recent_rate_without_retaining_the_full_transfer(self):
        events = []
        clock = 0
        with patch("poc.dt_download.time.monotonic", side_effect=lambda: clock):
            progress = FileProgress(events.append, ENTRY, SOURCE, 100000)
            for clock in range(1, 11):
                progress.update(clock * 100)
            for clock in range(11, 21):
                progress.update(1000 + (clock - 10) * 200)
            self.assertEqual(events[10]["bytesPerSecond"], 100)
            self.assertEqual(events[-1]["bytesPerSecond"], 200)
            self.assertEqual(events[-1]["etaSeconds"], 485)
            self.assertLessEqual(len(progress.samples), 22)
            self.assertGreaterEqual(progress.samples[0][0], 10)

    def test_pauses_lower_the_resumed_rate_and_zero_progress_does_not_estimate(self):
        events = []
        with patch("poc.dt_download.time.monotonic", side_effect=[0, 0, 1, 2, 12]):
            progress = FileProgress(events.append, ENTRY, SOURCE, 1000)
            progress.update(0)
            progress.update(0)
            progress.update(200)
            progress.update(300)
        self.assertIsNone(events[1]["bytesPerSecond"])
        self.assertIsNone(events[1]["etaSeconds"])
        self.assertEqual(events[2]["bytesPerSecond"], 100)
        self.assertEqual(events[2]["etaSeconds"], 8)
        self.assertEqual(events[-1]["bytesPerSecond"], 10)
        self.assertEqual(events[-1]["etaSeconds"], 70)

    def test_fully_received_file_has_positive_eta_until_successfully_saved(self):
        events = []
        with patch("poc.dt_download.time.monotonic", side_effect=[0, 1, 1]):
            progress = FileProgress(events.append, ENTRY, SOURCE, 4)
            progress.update(4)
            progress.update(4, complete=True)
        self.assertEqual([event["etaSeconds"] for event in events], [None, 1, 0])


if __name__ == "__main__":
    unittest.main()
