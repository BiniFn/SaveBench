"""Unit tests for SaveBench's GarlicTransfer v0.4.30 integration backend (`engine/sb_transfer.py`)."""
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

import sb_transfer  # noqa: E402


def _make_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


class SbTransferTests(unittest.TestCase):
    def test_title_lookup_and_search(self):
        results = sb_transfer.search_titles('Grand Theft Auto', limit=10)
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0)
        first = results[0]
        looked = sb_transfer.lookup_title(first.get('titleId') or first.get('id'))
        self.assertIsNotNone(looked)

    def test_preflight_valid_and_clutter_filtered(self):
        raw = _make_zip({
            'PPSA01234/sdimg_SAVEDATASARC0001': b'JSAV' + b'\x00' * 128,
            '__MACOSX/._junk': b'junk',
            '.DS_Store': b'junk',
        })
        code, res = sb_transfer.handle_request('POST', 'preflight', {'filename': ['gta.zip']}, raw, {})
        self.assertEqual(code, 200)
        self.assertTrue(res.get('ok'))
        self.assertEqual(res.get('titleId'), 'PPSA01234')
        names = [f['name'] if isinstance(f, dict) else f for f in res.get('files', [])]
        self.assertTrue(any('sdimg_SAVEDATASARC0001' in n for n in names))
        self.assertFalse(any('__MACOSX' in n for n in names))

    def test_preflight_rejects_traversal_and_empty_and_bad_zip(self):
        traversal = _make_zip({'../evil.txt': b'nope'})
        res = sb_transfer.preflight_zip_bytes(traversal, 'bad.zip')
        self.assertFalse(res.get('ok'))

        empty = _make_zip({})
        res_empty = sb_transfer.preflight_zip_bytes(empty, 'empty.zip')
        self.assertFalse(res_empty.get('ok'))

        res_bad = sb_transfer.preflight_zip_bytes(b'not a zip', 'corrupt.zip')
        self.assertFalse(res_bad.get('ok'))

    def test_preflight_flags_missing_ps4_companion_bin(self):
        raw = _make_zip({'CUSA12345/SAVEDATA': b'\x00' * 64})
        res = sb_transfer.preflight_zip_bytes(raw, 'ps4.zip')
        self.assertIn('missing', json.dumps(res).lower())

    def test_readiness_never_exposes_worker_key_or_pairing_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            data_dir = root / 'data'
            gt_root = root / 'gt'
            gt_data = root / 'gt_data'
            for d in (data_dir, gt_root, gt_data / 'pairings' / 'ABC-10.00'):
                d.mkdir(parents=True, exist_ok=True)
            secret = 'sk-super-secret-worker-key-1234567890'
            (gt_data / 'config.ini').write_text(f'workerKey={secret}\noutput={root / "saves"}\n', encoding='utf-8')
            prefix_secret = b'PAIRING-SECRET-BYTES'
            (gt_data / 'pairings' / 'ABC-10.00' / 'pairing-prefix.bin').write_bytes(prefix_secret)
            res = sb_transfer.check_readiness(data_dir, gt_root, gt_data_dir=gt_data, ports=())
            dumped = json.dumps(res)
            self.assertNotIn(secret, dumped)
            self.assertNotIn('PAIRING-SECRET-BYTES', dumped)

    def test_library_browse_and_symlink_skip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            gt_data = root / 'gt_data'
            saves = root / 'saves'
            save_dir = saves / 'Saves' / '0123456789abcdef' / 'PPSA01234'
            save_dir.mkdir(parents=True, exist_ok=True)
            gt_data.mkdir(parents=True, exist_ok=True)
            (save_dir / 'sdimg_SAVEDATASARC0001').write_bytes(b'JSAV' + b'\x00' * 32)
            (gt_data / 'config.ini').write_text(f'output={saves}\n', encoding='utf-8')
            link_path = saves / 'Saves' / '0123456789abcdef' / 'PPSA99999'
            os.symlink(save_dir, link_path)
            res = sb_transfer.browse_library(gt_data_dir=gt_data, savebench_data_dir=root / 'sb')
            dumped = json.dumps(res)
            self.assertIn('PPSA01234', dumped)
            self.assertNotIn('PPSA99999', dumped)

    def test_error_lookup_and_history_with_retry_guidance(self):
        errs = sb_transfer.lookup_ps5_error('CE-')
        self.assertTrue(errs.get('results') or errs.get('matches') or errs.get('items'))
        with tempfile.TemporaryDirectory() as tmp:
            gt_data = pathlib.Path(tmp)
            (gt_data / 'transfer-history.json').write_text(json.dumps([
                {'outcome': 'failed', 'message': 'CE-112069-9 transfer interrupted', 'timestamp': '2026-12-19T12:00:00Z'}
            ]), encoding='utf-8')
            hist = sb_transfer.read_transfer_history(gt_data_dir=gt_data, queue_stats={'closed': True, 'reopenIn': 120})
            self.assertIn('entries', hist)

    def test_redaction_and_diagnostic_zip_leak_free(self):
        secret_key = 'wk_999999999999abcdef123456'
        raw_text = (
            f'User alice@example.com from 192.168.1.42 path /Users/amela/secret/file.bin '
            f'id 0123456789abcdef workerKey={secret_key}'
        )
        red = sb_transfer.redact_text(raw_text)
        for leaked in ('alice@example.com', '192.168.1.42', '/Users/amela/secret', '0123456789abcdef', secret_key):
            self.assertNotIn(leaked, red)

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            gt_data = root / 'gt_data'
            gt_data.mkdir()
            (gt_data / 'config.ini').write_text(
                f'workerKey={secret_key}\naccountId=0123456789abcdef\noutput=/Users/amela/private\nuseRemoteOracle=true\n',
                encoding='utf-8',
            )
            zbytes = sb_transfer.build_diagnostic_zip(
                data_dir=root / 'sb',
                gt_data_dir=gt_data,
                queue_stats={'closed': False, 'freeQueued': 2},
                app_version='2.0.0',
            )
            with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
                names = zf.namelist()
                self.assertIn('report.txt', names)
                for n in names:
                    content = zf.read(n).decode('utf-8', errors='replace')
                    for leaked in (secret_key, '0123456789abcdef', '/Users/amela/private'):
                        self.assertNotIn(leaked, content, f'{n} leaked {leaked}')


if __name__ == '__main__':
    unittest.main()
