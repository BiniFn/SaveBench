# SaveBench - Copyright (C) 2026 SaveBench contributors
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage) - GNU GPL v3; see LICENSE and NOTICE.
"""Offline tests for engine/sb_velocity.py (the Velocity dashboard backend).

Nothing here touches api.vty.dev, a real PlayStation, or a Velocity manager. The module's
network helpers are replaced with fakes, so every branch below runs entirely offline.
No physical PS5 hardware functionality is claimed verified by these tests."""
import hashlib
import io
import json
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import sb_velocity


def _valid_zip_bytes(name='save.bin', payload=b'save-data-123'):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(name, payload)
    return buf.getvalue()


class FakeManager(dict):
    def __init__(self, responses=None, **kw):
        super().__init__(kw)
        self.responses = responses or {}
        self.calls = []

    def request(self, console, method, subpath, payload=None, timeout=8.0):
        self.calls.append((method, subpath, payload))
        key = (method, subpath)
        if key in self.responses:
            value = self.responses[key]
            if isinstance(value, Exception):
                raise value
            if callable(value):
                return value(payload)
            return value
        raise sb_velocity.VelocityError('no_manager', 'no fake manager')


class VelocityBackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.managers = {}
        self._orig_manager_req = sb_velocity._manager_request
        self._orig_manager_status = sb_velocity._manager_status
        self._orig_manager_archive = sb_velocity._manager_archive
        self._orig_api_req = sb_velocity._api_request
        sb_velocity._manager_request = lambda console, method, subpath, payload=None, timeout=8.0, headers=None, retries=0: \
            self.managers[console['id']].request(console, method, subpath, payload, timeout)
        sb_velocity._manager_status = lambda console, timeout=4.0: \
            self.managers[console['id']].request(console, 'GET', '/v1/status')
        sb_velocity._api_request = lambda url, method='GET', payload=None, token=None, headers=None, timeout=8.0: \
            self.api_fake(url, method, payload, token)
        self.api_calls = []
        self.api_fake = lambda url, method, payload, token: (self.api_calls.append((url, method)) or {})
        self._dashboards = []

    def tearDown(self):
        for dash in self._dashboards:
            dash.close()
        sb_velocity._DASHBOARDS.clear()
        sb_velocity._manager_request = self._orig_manager_req
        sb_velocity._manager_status = self._orig_manager_status
        sb_velocity._manager_archive = self._orig_manager_archive
        sb_velocity._api_request = self._orig_api_req

    def _dashboard(self, data_dir=None):
        dash = sb_velocity.Dashboard({'dataDir': data_dir or self.tmp, 'startVelocityDiscovery': False})
        self._dashboards.append(dash)
        return dash

    def _console(self, cid='ps5-a1b2c3d4e5f6', address='127.0.0.1', port=8888, kind='playstation'):
        return {'id': cid, 'address': address, 'port': port, 'kind': kind,
                'hostId': 'a1b2c3d4e5f6', 'firmware': '14400005', 'name': 'Test PS5'}

    def test_account_parsing(self):
        self.assertEqual(sb_velocity._parse_account('0123456789abcdef'), ('81985529216486895', '0123456789abcdef'))
        self.assertEqual(sb_velocity._parse_account('1'), ('1', '0000000000000001'))
        self.assertIsNone(sb_velocity._parse_account('not-an-id'))

    def test_hex16_validation(self):
        self.assertEqual(sb_velocity._hex16('0123456789ABCDEF'), '0123456789abcdef')
        with self.assertRaises(sb_velocity.ValidationError):
            sb_velocity._hex16('short')

    def test_safe_id(self):
        self.assertEqual(sb_velocity._safe_id('foo-bar_1'), 'foo-bar_1')
        with self.assertRaises(sb_velocity.ValidationError):
            sb_velocity._safe_id('../etc')

    def test_sha256sums_parsing(self):
        sums = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  velocity-engine.elf\n'
        self.assertEqual(sb_velocity._parse_sha256sums(sums),
                         'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')
        with self.assertRaises(sb_velocity.VelocityError):
            sb_velocity._parse_sha256sums('abc velocity-engine.elf\n')

    def test_retry_after_parsing(self):
        self.assertEqual(sb_velocity._parse_retry_after('42'), 42.0)
        self.assertIsNone(sb_velocity._parse_retry_after('-5'))
        self.assertIsNone(sb_velocity._parse_retry_after('invalid'))
        self.assertEqual(sb_velocity._parse_retry_after('99999'), sb_velocity.MAX_RETRY_AFTER)

    def test_api_url_scheme_validation(self):
        self.assertEqual(sb_velocity._validate_api_url('https://api.vty.dev/'), 'https://api.vty.dev')
        self.assertEqual(sb_velocity._validate_api_url('http://127.0.0.1:8080/'), 'http://127.0.0.1:8080')
        with self.assertRaises(sb_velocity.ValidationError):
            sb_velocity._validate_api_url('http://example.com')

    def test_http_uses_no_redirect_opener(self):
        captured = {}

        class FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def getcode(self):
                return 200

            headers = {'Content-Type': 'application/json'}

            def read(self, n=-1):
                return b''

        class FakeOpener:
            def __init__(self, *handlers):
                captured['handlers'] = handlers

            def open(self, req, timeout=8.0):
                return FakeResp()

        with patch.object(sb_velocity.urllib.request, 'build_opener', side_effect=lambda *h: FakeOpener(*h)):
            status, body, _ = sb_velocity._http('https://api.vty.dev/v1/health', allow_redirects=False)
        self.assertEqual(status, 200)
        self.assertTrue(any(isinstance(h, sb_velocity._NoRedirect) for h in captured['handlers']))

    def test_stale_console_detection(self):
        dashboard = self._dashboard()
        console = self._console()
        dashboard.add_console(console)
        self.managers[console['id']] = FakeManager({
            ('GET', '/v1/status'): {'version': '1.2.3', 'instance_id': 'inst-1', 'hardware_verified': False},
        })
        mgr = sb_velocity.Manager(dashboard.console(console['id']), dashboard)
        self.assertIsNotNone(mgr.probe())
        saved = dashboard.console(console['id'])
        self.assertTrue(saved['reachable'])
        self.assertFalse(saved['stale'])
        self.assertEqual(saved['connectionState'], 'online')
        self.assertIsNotNone(saved['lastProbeLatencyMs'])
        self.assertFalse(saved['hardwareVerified'])

        # Simulate console not seen for longer than STALE_CONSOLE_AFTER
        stale_ids = dashboard.mark_stale_consoles(max_age=60.0, now=time.time() + 120.0)
        self.assertEqual(stale_ids, [console['id']])
        after = dashboard.console(console['id'])
        self.assertTrue(after['stale'])
        self.assertFalse(after['reachable'])
        self.assertEqual(after['connectionState'], 'stale')

    def test_discover_playstation_broadcast_accepts_unicast_sender(self):
        raw_reply = (
            b'HTTP/1.1 200 Ok\r\n'
            b'host-id: A1B2C3D4E5F6\r\n'
            b'host-type: PS5\r\n'
            b'host-name: LivingRoomPS5\r\n'
            b'system-version: 14400005\r\n'
            b'host-request-port: 1004\r\n\r\n'
        )
        replies = [(raw_reply, ('192.168.1.44', 1006))]

        class FakeSock:
            def __init__(self, *a, **k):
                self.idx = 0

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def setsockopt(self, *a):
                pass

            def settimeout(self, t):
                pass

            def sendto(self, data, target):
                self.last_data = data

            def recvfrom(self, n):
                if self.idx < len(replies):
                    item = replies[self.idx]
                    self.idx += 1
                    return item
                raise sb_velocity.socket.timeout()

        with patch.object(sb_velocity.socket, 'socket', FakeSock):
            found = sb_velocity._discover_playstations_at('255.255.255.255', listen_seconds=0.05)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]['address'], '192.168.1.44')
        self.assertEqual(found[0]['hostId'], 'A1B2C3D4E5F6')

    def test_start_pairing_requires_confirm(self):
        dashboard = self._dashboard()
        with self.assertRaises(sb_velocity.Forbidden):
            dashboard.start_pairing('ps5-a1b2c3d4e5f6', confirm=False)

    def test_store_pairing_reads_path_bytes_and_writes_metadata(self):
        dashboard = self._dashboard()
        console = self._console()
        dashboard.add_console(console)
        prefix_file = self.tmp / 'source-prefix.bin'
        raw = bytes(range(32))
        prefix_file.write_bytes(raw)
        dashboard._store_pairing(console, prefix_file, None)
        stored = dashboard.pairings_dir / (console['id'] + '.bin')
        meta = dashboard.pairings_dir / (console['id'] + '.meta.json')
        self.assertEqual(stored.read_bytes(), raw)
        meta_json = json.loads(meta.read_text(encoding='utf-8'))
        self.assertEqual(meta_json['consoleId'], console['id'])
        self.assertFalse(meta_json['hardwareVerified'])
        # Unpair removes both pairing binary and metadata file
        dashboard.unpair(console['id'])
        self.assertFalse(stored.exists())
        self.assertFalse(meta.exists())

    def test_account_sync_persists_and_merges(self):
        dashboard = self._dashboard()
        console = self._console()
        console['reachable'] = True
        dashboard.add_console(console)
        self.managers[console['id']] = FakeManager({
            ('GET', '/v1/users'): {'users': [
                {'account_id': '0123456789ABCDEF', 'username': 'PlayerOne'},
                {'account_id': '42', 'username': 'PlayerTwo'},
            ]},
        })
        res = dashboard.sync_accounts()
        self.assertEqual(res['syncedCount'], 2)
        self.assertEqual(res['errors'], [])
        listed = dashboard.list_accounts(live=False)
        self.assertEqual({a['hex'] for a in listed}, {'0123456789abcdef', '000000000000002a'})
        self.assertTrue(all(a.get('lastSyncedAt') for a in listed))

    def test_job_submission_flow_and_duplicate_prevention(self):
        dashboard = self._dashboard()
        console = self._console()
        console['reachable'] = True
        dashboard.add_console(console)
        gate = threading.Event()
        submits = {'n': 0}

        def submit_fn(payload):
            submits['n'] += 1
            return {'job_id': 'job-1', 'state': 'queued'}

        def poll_fn(_):
            if not gate.is_set():
                return {'job_id': 'job-1', 'state': 'running', 'progress': 55}
            return {'job_id': 'job-1', 'state': 'completed', 'result': {'ok': True}, 'hardware_verified': False}

        self.managers[console['id']] = FakeManager({
            ('POST', '/v1/jobs'): submit_fn,
            ('GET', '/v1/jobs/job-1'): poll_fn,
        })
        job = dashboard.start_job({'operation': 'inspect', 'consoleId': console['id'],
                                   'saveId': 'sav-1', 'confirm': True})
        dup = dashboard.start_job({'operation': 'inspect', 'consoleId': console['id'],
                                   'saveId': 'sav-1', 'confirm': True})
        self.assertEqual(dup['id'], job['id'])
        self.assertTrue(dup.get('duplicatePrevented'))
        self.assertIn(job['state'], ('requested', 'accepted', 'running'))

        time.sleep(0.2)
        gate.set()
        current = job
        for _ in range(50):
            time.sleep(0.1)
            current = dashboard.job(job['id'])
            if current.get('state') == 'completed':
                break
        self.assertEqual(current.get('state'), 'completed')
        self.assertEqual(current.get('progress'), 100)
        self.assertFalse(current.get('hardwareVerified'))
        self.assertEqual(submits['n'], 1)

    def test_job_restart_recovery_does_not_resubmit(self):
        data_dir = self.tmp / 'restart'
        dash1 = self._dashboard(data_dir)
        console = self._console()
        console['reachable'] = True
        dash1.add_console(console)
        dash1.add_job({
            'id': 'job-active-1', 'operation': 'decrypt', 'saveId': 'sav-9',
            'consoleId': console['id'], 'state': 'running', 'managerJobId': 'mgr-99',
            'createdAt': sb_velocity._now(), 'updatedAt': sb_velocity._now(),
        })
        dash1.add_job({
            'id': 'job-unaccepted-1', 'operation': 'inspect', 'saveId': 'sav-10',
            'consoleId': console['id'], 'state': 'requested', 'managerJobId': None,
            'createdAt': sb_velocity._now(), 'updatedAt': sb_velocity._now(),
        })
        dash1.close()

        dash2 = self._dashboard(data_dir)
        recovered = dash2.job('job-active-1')
        self.assertEqual(recovered['state'], 'running')
        self.assertTrue(recovered['recoveryPending'])
        unacc = dash2.job('job-unaccepted-1')
        self.assertEqual(unacc['state'], 'failed')

        self.managers[console['id']] = FakeManager({
            ('GET', '/v1/jobs/mgr-99'): {'job_id': 'mgr-99', 'state': 'completed',
                                          'result': {'ok': True}, 'hardware_verified': False},
        })
        reconciled = dash2.reconcile_job('job-active-1')
        self.assertEqual(reconciled['state'], 'completed')
        self.assertFalse(reconciled['recoveryPending'])
        self.assertEqual(self.managers[console['id']].calls, [('GET', '/v1/jobs/mgr-99', None)])

    def test_job_cancel_stops_immediately(self):
        dashboard = self._dashboard()
        console = self._console()
        console['reachable'] = True
        dashboard.add_console(console)
        self.managers[console['id']] = FakeManager({
            ('POST', '/v1/jobs'): {'job_id': 'job-c1', 'state': 'queued'},
            ('GET', '/v1/jobs/job-c1'): {'job_id': 'job-c1', 'state': 'running'},
            ('POST', '/v1/jobs/job-c1/cancel'): {'ok': True},
        })
        job = dashboard.start_job({'operation': 'validate', 'consoleId': console['id'],
                                   'saveId': 'sav-c', 'confirm': True})
        time.sleep(0.15)
        cancelled = dashboard.cancel_job(job['id'])
        self.assertIn(cancelled['state'], ('cancelling', 'cancelled'))
        for _ in range(30):
            time.sleep(0.05)
            cur = dashboard.job(job['id'])
            if cur['state'] == 'cancelled':
                break
        self.assertEqual(dashboard.job(job['id'])['state'], 'cancelled')

    def test_backup_verifies_zip_and_sha256_and_utc(self):
        dashboard = self._dashboard()
        console = self._console()
        console['reachable'] = True
        dashboard.add_console(console)
        zip_data = _valid_zip_bytes()
        expected_sha = hashlib.sha256(zip_data).hexdigest()
        self.managers[console['id']] = FakeManager({
            ('POST', '/v1/backup'): {'id': 'bak-1', 'state': 'completed', 'hardware_verified': False},
        })
        sb_velocity._manager_archive = lambda c, sid, timeout=120.0: zip_data
        record = dashboard.run_backup(console['id'], save_id='sav-1', confirm=True, download=True)
        self.assertEqual(record['state'], 'completed')
        self.assertTrue(record['archiveVerified'])
        self.assertEqual(record['sha256'], expected_sha)
        self.assertFalse(record['hardwareVerified'])
        listed = dashboard.list_backups()
        self.assertEqual(len(listed), 1)
        self.assertTrue(listed[0]['archiveVerified'])
        self.assertEqual(listed[0]['sha256'], expected_sha)

        # Corrupt ZIP should fail cleanly
        sb_velocity._manager_archive = lambda c, sid, timeout=120.0: b'not-a-zip'
        bad_record = dashboard.run_backup(console['id'], save_id='sav-bad', confirm=True, download=True)
        self.assertEqual(bad_record['state'], 'failed')
        self.assertFalse(bad_record['archiveVerified'])

    def test_restore_requires_confirm_and_distinguishes_accepted_state(self):
        dashboard = self._dashboard()
        console = self._console()
        console['reachable'] = True
        dashboard.add_console(console)
        with self.assertRaises(sb_velocity.Forbidden):
            dashboard.restore('ps5-a1b2c3d4e5f6', 'sav-1', '1', confirm=False)

        self.managers[console['id']] = FakeManager({
            ('POST', '/v1/import'): {'job_id': 'imp-1', 'state': 'queued', 'hardware_verified': False},
        })
        res = dashboard.restore(console['id'], 'sav-1', '1', confirm=True)
        self.assertEqual(res['state'], 'accepted')
        self.assertFalse(res['hardwareVerified'])

    def test_fetch_payload_verifies_elf_and_sha256(self):
        dashboard = self._dashboard()
        elf_bytes = b'\x7fELF' + b'\x01\x02\x03' * 64
        expected_sha = hashlib.sha256(elf_bytes).hexdigest()
        sums_text = f'{expected_sha}  velocity-engine.elf\n'
        release_json = json.dumps({
            'tag_name': 'v1.0.0-test',
            'name': 'Velocity Test',
            'assets': [
                {'name': 'velocity-engine.elf', 'browser_download_url': 'https://example.invalid/velocity-engine.elf'},
                {'name': 'SHA256SUMS', 'browser_download_url': 'https://example.invalid/SHA256SUMS'},
            ],
        }).encode('utf-8')

        def fake_http(url, method='GET', data=None, headers=None, timeout=8.0, allow_redirects=False, max_bytes=1024):
            if 'releases/latest' in url:
                return 200, release_json, {}
            if url.endswith('SHA256SUMS'):
                return 200, sums_text.encode('utf-8'), {}
            return 200, elf_bytes, {}

        with patch.object(sb_velocity, '_http', side_effect=fake_http):
            meta = dashboard.fetch_payload(confirm=True)
        self.assertTrue(meta['verified'])
        self.assertTrue(meta['elfMagicOk'])
        self.assertEqual(meta['sha256'], expected_sha)
        self.assertTrue((dashboard.payloads_dir / 'velocity-engine.elf').is_file())

    def test_handle_request_routes_and_singleton(self):
        ctx = {'dataDir': self.tmp, 'startVelocityDiscovery': False}
        result = sb_velocity.handle_request('GET', 'consoles', {}, None, ctx)
        self.assertTrue(result['ok'])
        d1 = sb_velocity.get_dashboard(ctx)
        d2 = sb_velocity.get_dashboard(ctx)
        self.assertIs(d1, d2)

        result = sb_velocity.handle_request('GET', 'pairing', {}, None, ctx)
        self.assertTrue(result['ok'] and 'pairing' in result)
        status, err = sb_velocity.handle_request('POST', 'accounts/lookup', {}, {'psn': 'NoOne'}, ctx)
        self.assertEqual(status, 404)
        self.assertFalse(err['ok'])
        self.assertEqual(err['error'], 'not_found')

        status_400, bad = sb_velocity.handle_request('POST', 'consoles', {}, {'address': 'bad-ip'}, ctx)
        self.assertEqual(status_400, 400)
        self.assertEqual(bad['error'], 'invalid_request')

        diag = sb_velocity.handle_request('GET', 'diagnostics', {}, None, ctx)
        self.assertTrue(diag['ok'])
        self.assertIn('staleConsoles', diag)

    def test_saves_route_calls_manager_once(self):
        ctx = {'dataDir': self.tmp, 'startVelocityDiscovery': False}
        dashboard = sb_velocity.get_dashboard(ctx)
        console = self._console()
        console['reachable'] = True
        dashboard.add_console(console)
        self.managers[console['id']] = FakeManager({
            ('GET', '/v1/saves'): {'saves': [{'id': 'sav-1'}]},
        })
        result = sb_velocity.handle_request('GET', 'saves', {'consoleId': [console['id']]}, None, ctx)
        self.assertTrue(result['ok'])
        self.assertEqual(len(self.managers[console['id']].calls), 1)

    def test_import_dt_pair_loads_vendor_module(self):
        dt_pair = sb_velocity._import_dt_pair()
        self.assertTrue(callable(dt_pair.pair))
        self.assertEqual(dt_pair.__name__, 'poc.dt_pair')

    def test_pairing_oracle_binds_ephemeral_port_and_honors_env_url(self):
        dashboard = self._dashboard()
        with patch.dict(sb_velocity.os.environ, {'SAVEGARAGE_VELOCITY_URL': 'http://127.0.0.1:44123'}):
            oracle = sb_velocity.VelocityPairingOracle(dashboard, 0)
        self.assertEqual(oracle.api.base_url, 'http://127.0.0.1:44123')
        self.assertEqual(oracle.port, 0)
        try:
            oracle.start()
        except OSError:
            # Sandbox environments may disallow loopback bind; verify fallback handling separately.
            oracle.stop()
            return
        try:
            self.assertGreater(oracle.port, 0)
            self.assertNotEqual(oracle.port, sb_velocity.PAIRING_ORACLE_PORT)
        finally:
            oracle.stop()

    def test_velocity_crypt_probe_does_not_treat_404_as_available(self):
        import velocity as vel_mod
        vc = vel_mod.VelocityCrypt('https://api.vty.dev')
        cases = [
            (200, b'{"ok":true}', {}, True, 'available'),
            (404, b'not found', {}, False, 'unknown'),
            (405, b'method not allowed', {}, False, 'unknown'),
            (429, b'slow down', {'Retry-After': '30'}, False, 'rate_limited'),
            (401, b'denied', {}, False, 'auth_error'),
            (503, b'down', {}, False, 'unavailable'),
        ]
        for code, body, hdrs, want_avail, want_status in cases:
            with self.subTest(status=code):
                with patch.object(vc, '_http', return_value=(code, body, hdrs)):
                    res = vc.probe()
                self.assertEqual(res['available'], want_avail)
                self.assertEqual(res['connectionStatus'], want_status)
                if code == 429:
                    self.assertEqual(res['retryAfter'], 30.0)


if __name__ == '__main__':
    unittest.main()
