import io
import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from poc import dt_source
from poc.dt_console_manifest import capture_console_manifest, load_console_manifest, stable_save_id, write_console_manifest
from poc.dt_console_upload import create_console_metadata
from poc.dt_metadata import TEMPLATE
from poc.dt_storage import storage_inventory

ACCOUNT = '0102030405060708'
OTHER = '1111111111111111'
TARGET = 'aabbccdd'


class UnifiedStorageFlowTests(unittest.TestCase):
    # Function = Storage Fixture
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.library = self.root / 'library'
        self.receiver = self.library / 'Transfer-Metadata' / 'AABBCCDDEEFF'
        database = self.root / 'receiving.db'
        shutil.copyfile(TEMPLATE, database)
        with closing(sqlite3.connect(database)) as db, db:
            db.execute('UPDATE user_info_tbl SET user_id=?,uuid=?,account_id=?,login_id=?',
                       (int(TARGET, 16), ACCOUNT, int(ACCOUNT, 16), 'receiver-login'))
            db.execute('UPDATE device_info_tbl SET device_id=?', ('receiving-device',))
            db.execute('DELETE FROM dir_entry_info_tbl')
            db.execute('DELETE FROM users_savedata_tbl')
        capture_console_manifest(self.receiver, database, {TARGET: {'0x8c0': b'JP\0'.hex()}})
        database.unlink()

    # Function = Ready Files
    def ready(self, owner, title, payloads):
        folder = self.library / 'Saves' / owner / title
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in payloads.items():
            (folder / name).write_bytes(data)
        return f'{owner}/{title}'

    # Function = Storage Upload
    def upload(self, entries, name='stage'):
        stage = self.root / name
        output = stage / 'metadata.db'
        create_console_metadata(output, TARGET, self.library / 'Saves', self.receiver,
                                storage_root=self.library, storage_entries=entries,
                                manifest_output=stage / 'upload.json', registry_output=stage / 'registry.json',
                                payload_output=stage / 'assets')
        return stage, output

    def test_shared_storage_streams_only_selected_ps5_and_ps4_titles_for_the_receiving_user(self):
        first = self.ready(ACCOUNT, 'PPSA12345', {'sdimg_DATA': b'ps5-data', 'sdimg_sce_sdmemory': b'ps5-memory'})
        second = self.ready(ACCOUNT, 'CUSA54321', {'SAVE': b'ps4-image', 'SAVE.bin': b'ps4-key'})
        self.ready(ACCOUNT, 'PPSA99999', {'sdimg_OTHER': b'not-selected'})
        self.ready(OTHER, 'PPSA77777', {'sdimg_PRIVATE': b'other-account-private'})
        self.ready('Resign', 'PPSA22222', {'sdimg_PENDING': b'pending-resign'})
        inventory = storage_inventory(self.library)
        self.assertIn(first, inventory['entryIds'])
        self.assertIn(second, inventory['entryIds'])
        self.assertIn(f'{OTHER}/PPSA77777', inventory['entryIds'])
        self.assertNotIn('Resign/PPSA22222', inventory['entryIds'])
        before = {p.relative_to(self.library): p.read_bytes() for p in self.library.rglob('*') if p.is_file()}
        stage, output = self.upload([first, second])
        with closing(sqlite3.connect(output)) as db:
            paths = {row[0] for row in db.execute('SELECT path FROM dir_entry_info_tbl')}
            self.assertEqual(paths, {f'/user/home/{TARGET}/savedata_prospero/PPSA12345/',
                                     f'/user/home/{TARGET}/savedata/CUSA54321/'})
            self.assertEqual(db.execute('SELECT user_id,uuid,login_id FROM user_info_tbl').fetchall(),
                             [(int(TARGET, 16), ACCOUNT, 'receiver-login')])
            self.assertEqual(db.execute('SELECT device_id FROM device_info_tbl').fetchone()[0], 'receiving-device')
        self.assertEqual(json.loads((stage / 'registry.json').read_text())[TARGET]['0x8c0'], b'JP\0'.hex())
        manifest = json.loads((stage / 'upload.json').read_text())
        with patch.dict(os.environ, {'DT_ASSETS': str(stage / 'assets'), 'DT_METADATA': str(output),
                                     'DT_MANIFEST': str(stage / 'upload.json'), 'DT_UPLOAD_KIND': 'save'}), \
                patch.object(dt_source, 'send_record') as send, redirect_stdout(io.StringIO()):
            for entry_id in manifest:
                dt_source.send_save_chunks(None, None, None, 0, 2, int(entry_id))
        packets = [call.args[4] for call in send.call_args_list]
        for wanted in (b'ps5-data', b'ps5-memory', b'ps4-image', b'ps4-key'):
            self.assertIn(wanted, packets)
        for unwanted in (b'not-selected', b'other-account-private', b'pending-resign'):
            self.assertNotIn(unwanted, packets)
        self.assertEqual(before, {p.relative_to(self.library): p.read_bytes() for p in self.library.rglob('*') if p.is_file()})

    def test_listing_an_unknown_account_does_not_allow_uploading_it_as_the_selected_receiving_account(self):
        selected = self.ready(OTHER, 'PPSA77777', {'sdimg_PRIVATE': b'private'})
        self.assertIn(selected, storage_inventory(self.library)['entryIds'])
        with self.assertRaisesRegex(ValueError, '(?i)(another PSN account|resign)'):
            self.upload([selected])
        self.assertEqual((self.library / 'Saves' / OTHER / 'PPSA77777/sdimg_PRIVATE').read_bytes(), b'private')
        self.assertFalse((self.root / 'stage/metadata.db').exists())

    def test_removed_slot_rebuilds_only_the_files_still_present(self):
        selected = self.ready(ACCOUNT, 'PPSA12345', {'sdimg_DATA': b'data', 'sdimg_REMOVED': b'old slot'})
        self.assertIn(selected, storage_inventory(self.library)['entryIds'])
        (self.library / 'Saves' / ACCOUNT / 'PPSA12345/sdimg_REMOVED').unlink()
        stage, output = self.upload([selected])
        document = json.loads((stage / 'upload.json').read_text())
        self.assertEqual([item['file'] for entry in document.values() for item in entry['files']], ['sdimg_DATA'])
        with closing(sqlite3.connect(output)) as db:
            self.assertEqual(db.execute('SELECT actual_size FROM dir_entry_info_tbl').fetchall(), [(4,)])
        (self.library / 'Saves' / ACCOUNT / 'PPSA12345/sdimg_DATA').unlink()
        self.assertNotIn(selected, storage_inventory(self.library)['entryIds'])
        with self.assertRaises((ValueError, OSError)):
            self.upload([selected], name='missing')
        self.assertFalse((self.root / 'missing/metadata.db').exists())


if __name__ == '__main__':
    unittest.main()
