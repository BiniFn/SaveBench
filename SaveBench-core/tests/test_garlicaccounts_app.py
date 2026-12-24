"""App integration for secure GarlicSaves account storage and the opt-in toggle."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
import app


class MemoryStore:
    def __init__(self):
        self.values = {}
        self.calls = []

    def check(self):
        self.calls.append(('check', None))

    def get(self, account_id):
        self.calls.append(('get', account_id))
        return self.values.get(account_id)

    def set(self, account_id, secret):
        self.calls.append(('set', account_id))
        self.values[account_id] = secret

    def delete(self, account_id):
        self.calls.append(('delete', account_id))
        return self.values.pop(account_id, None) is not None


class LinkedAccountApp(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.saved = {
            'store': app.LINKED_STORE, 'available': app.LINKED_AVAILABLE, 'error': app.LINKED_ERROR,
            'configured': app.LINKED_CONFIGURED, 'requested': app.LINKED_REQUESTED,
            'meta': app.LINKED_META, 'records': dict(app.LINKED_RECORDS),
            'linked_members': dict(app.LINKED_MEMBERS), 'members': dict(app.G.members),
            'active': app.G.active_id, 'enabled': app.G.enabled, 'signin': app.ACCOUNT.get('signin'),
            'legacy': app._legacy_client.key, 'legacy_install': app._legacy_client.install_id,
            'data': app.DATA, 'cfg': dict(app.CFG), 'job': dict(app.JOB), 'decrypts': dict(app.DECRYPTS),
            'account_info': dict(app.ACCOUNT_INFO),
        }
        self.addCleanup(self.restore)
        self.store = MemoryStore()
        app.LINKED_STORE = self.store
        app.LINKED_AVAILABLE = True
        app.LINKED_ERROR = None
        app.LINKED_CONFIGURED = False
        app.LINKED_REQUESTED = False
        app.LINKED_META = None
        app.LINKED_RECORDS.clear()
        app.LINKED_MEMBERS.clear()
        with app.G._lock:
            app.G.members.clear()
            app.G.members['legacy'] = app._legacy_client
        object.__setattr__(app.G, '_active_id', 'legacy')
        app.G.enabled = False
        app._legacy_client.set_signin(None, None)
        app.ACCOUNT['signin'] = None
        self.cfg = {'queueWait': 30}
        app.CFG.clear()
        app.CFG.update(self.cfg)
        self.config_path = self.folder / 'config.json'
        self.config_path.write_text(json.dumps(self.cfg), 'utf-8')
        app.DATA = self.folder
        app.JOB.update(status='idle')
        app.DECRYPTS.update(workers=0, queue=[])

    def restore(self):
        app.LINKED_STORE = self.saved['store']
        app.LINKED_AVAILABLE = self.saved['available']
        app.LINKED_ERROR = self.saved['error']
        app.LINKED_CONFIGURED = self.saved['configured']
        app.LINKED_REQUESTED = self.saved['requested']
        app.LINKED_META = self.saved['meta']
        app.LINKED_RECORDS.clear(); app.LINKED_RECORDS.update(self.saved['records'])
        app.LINKED_MEMBERS.clear(); app.LINKED_MEMBERS.update(self.saved['linked_members'])
        with app.G._lock:
            app.G.members.clear(); app.G.members.update(self.saved['members'])
        object.__setattr__(app.G, '_active_id', self.saved['active'])
        app.G.enabled = self.saved['enabled']
        app.ACCOUNT['signin'] = self.saved['signin']
        app._legacy_client.set_signin(self.saved['legacy'], self.saved['legacy_install'])
        app.DATA = self.saved['data']
        app.CFG.clear(); app.CFG.update(self.saved['cfg'])
        app.JOB.clear(); app.JOB.update(self.saved['job'])
        app.DECRYPTS.clear(); app.DECRYPTS.update(self.saved['decrypts'])
        app.ACCOUNT_INFO.clear(); app.ACCOUNT_INFO.update(self.saved['account_info'])

    def test_enabling_migrates_legacy_key_to_secure_storage_before_config_removal(self):
        key, install = 'w' * 40, 'install-1234'
        self.cfg['garlicSaves'] = {'workerKey': key, 'installationId': install, 'username': 'first'}
        self.config_path.write_text(json.dumps(self.cfg), 'utf-8')
        app.CFG.update(self.cfg)
        record = {'key': key, 'installation': install, 'username': 'first', 'kept': None}
        app.ACCOUNT['signin'] = record
        app._legacy_client.set_signin(key, install)

        app.linked_enable(True)

        saved = json.loads(self.config_path.read_text('utf-8'))
        self.assertNotIn('garlicSaves', saved)
        metadata = saved[app.LINKED_SETTING]
        self.assertTrue(metadata['enabled'])
        account_id = metadata['items'][0]['id']
        stored = json.loads(self.store.values[account_id])
        self.assertEqual(stored['workerKey'], key)
        self.assertEqual(stored['installationId'], install)
        self.assertEqual(app.G.key, key)
        self.assertEqual(app.G.active_id, account_id)

    def test_partial_load_keeps_valid_account_when_another_keychain_entry_is_missing(self):
        valid_id, missing_id = 'a' * 32, 'b' * 32
        record = {'key': 'k' * 40, 'installation': 'install-1234', 'username': 'valid', 'kept': None}
        self.store.values[valid_id] = app.account_secret(record)
        meta = {'items': [{'id': valid_id, 'username': 'valid'}, {'id': missing_id, 'username': 'missing'}]}

        records, missing = app.load_linked_credentials(meta, self.store)

        self.assertEqual(records, {valid_id: record})
        self.assertEqual(missing, {missing_id})

    def test_enabling_with_one_missing_entry_cleans_stale_metadata_and_keeps_valid_account(self):
        valid_id, missing_id = 'a' * 32, 'b' * 32
        record = {'key': 'k' * 40, 'installation': 'install-1234', 'username': 'valid', 'kept': None}
        member = app.garlic.Garlic(key=record['key'], install_id=record['installation'])
        self.store.values[valid_id] = app.account_secret(record)
        app.LINKED_RECORDS[valid_id] = record
        app.LINKED_MEMBERS[valid_id] = member
        app.G.members[valid_id] = member
        app.G.active_id = valid_id
        app.LINKED_META = {'enabled': False, 'activeId': valid_id, 'items': [
            {'id': valid_id, 'username': 'valid'}, {'id': missing_id, 'username': 'missing'}]}

        app.linked_enable(True)

        saved = json.loads(self.config_path.read_text('utf-8'))
        self.assertTrue(saved[app.LINKED_SETTING]['enabled'])
        self.assertEqual([item['id'] for item in saved[app.LINKED_SETTING]['items']], [valid_id])
        self.assertTrue(app.LINKED_AVAILABLE)
        self.assertEqual(app.G.key, record['key'])

    def test_turning_beta_off_keeps_single_account_and_does_not_touch_secure_store(self):
        account_id = 'a' * 32
        record = {'key': 'k' * 40, 'installation': 'install-1234', 'username': 'linked', 'kept': None}
        app.LINKED_RECORDS[account_id] = record
        app.G.members[account_id] = app.garlic.Garlic(key=record['key'], install_id=record['installation'])
        app.G.active_id = account_id
        app.G.enabled = True
        self.store.calls.clear()

        app.linked_enable(False)

        self.assertFalse(app.G.enabled)
        self.assertEqual(app.G.key, record['key'])
        self.assertFalse(any(call[0] in ('get', 'set', 'delete', 'check') for call in self.store.calls))
        saved = json.loads(self.config_path.read_text('utf-8'))
        self.assertFalse(saved[app.LINKED_SETTING]['enabled'])
        self.assertEqual(saved[app.LINKED_SETTING]['activeId'], account_id)

    def test_relinking_same_username_updates_in_place_and_clears_limit(self):
        account_id = 'c' * 32
        old_record = {'key': 'a' * 40, 'installation': 'install-1111', 'username': 'PlayerOne', 'kept': None}
        old_member = app.garlic.Garlic(key=old_record['key'], install_id=old_record['installation'])
        self.store.values[account_id] = app.account_secret(old_record)
        app.LINKED_RECORDS[account_id] = old_record
        app.LINKED_MEMBERS[account_id] = old_member
        app.G.members[account_id] = old_member
        app.G.active_id = account_id
        app.G.enabled = True
        app.G._limited_until[account_id] = app.G.clock() + 120

        new_id = app.linked_add({'worker_key': 'b' * 40, 'installation_id': 'install-2222', 'username': 'playerone'})

        self.assertEqual(new_id, account_id)
        self.assertEqual(len(app.LINKED_RECORDS), 1)
        self.assertEqual(app.LINKED_RECORDS[account_id]['key'], 'b' * 40)
        self.assertEqual(app.G.account_limit_left(account_id), 0)

    def test_linked_accounts_state_reports_cooldown_refused_and_retry_in(self):
        account_id = 'd' * 32
        record = {'key': 'k' * 40, 'installation': 'install-1234', 'username': 'DualTest', 'kept': {'supporter': True, 'until': None, 'at': 10**12, 'username': 'DualTest'}}
        member = app.garlic.Garlic(key=record['key'], install_id=record['installation'])
        app.LINKED_RECORDS[account_id] = record
        app.LINKED_MEMBERS[account_id] = member
        app.G.members[account_id] = member
        app.G.active_id = account_id
        app.G.enabled = True
        app.G._limited_until[account_id] = app.G.clock() + 25
        state = app.linked_accounts_state()
        self.assertEqual(len(state['items']), 1)
        item = state['items'][0]
        self.assertTrue(item['limited'])
        self.assertGreaterEqual(item['retryIn'], 1)
        self.assertFalse(item['refused'])
        self.assertIn('retryIn', state['link'])


if __name__ == '__main__':
    unittest.main()
