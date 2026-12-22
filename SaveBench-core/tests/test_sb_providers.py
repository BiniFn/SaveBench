# SaveBench - Copyright (C) 2026 SaveBench contributors
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage) - GNU GPL v3; see LICENSE and NOTICE.
"""Comprehensive offline tests for the GarlicSaves + Velocity dual-provider engine (engine/sb_providers.py)
and SaveBench API routing (engine/sb_api.py).

All provider interactions use isolated in-process fakes. No external network or real PS5 hardware is touched."""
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import sb_api
import sb_providers
import velocity


class FakeClock:
    def __init__(self, start=1_700_000_000.0):
        self.now = float(start)

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += float(seconds)


class FakeError(Exception):
    def __init__(self, message, *, status=None, code=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.retry_after = retry_after


class DualProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.clock = FakeClock()
        self.calls = []
        self.handlers = {}
        self.probe_results = {
            'garlic': {'available': True, 'connectionStatus': 'available', 'workersOnline': 10, 'queueDepth': 0},
            'velocity': {'available': True, 'connectionStatus': 'available', 'configured': True},
        }
        self.managers = []

    def tearDown(self):
        for m in self.managers:
            m.close()

    def _exec(self, provider, operation, payload, *, stop, on_accepted, on_progress):
        self.calls.append((provider, operation))
        fn = self.handlers.get(provider)
        if fn is None:
            return {'remoteJobId': f'{provider}-job-1', 'hardwareVerified': False}
        return fn(operation, payload, stop=stop, on_accepted=on_accepted, on_progress=on_progress)

    def _manager(self, data_dir=None, enable_velocity_crypt=True, **kw):
        mgr = sb_providers.ProviderManager(
            data_dir or self.tmp,
            clock=self.clock,
            garlic_probe=lambda: self.probe_results['garlic'],
            velocity_probe=lambda: self.probe_results['velocity'],
            executor_fn=kw.pop('executor_fn', self._exec),
            priority_fn=kw.pop('priority_fn', lambda: False),
            env=kw.pop('env', {}),
            **kw,
        )
        if enable_velocity_crypt:
            mgr.update_settings(velocity_crypt_enabled=True)
        self.managers.append(mgr)
        return mgr

    def test_auto_mode_can_disable_velocity_crypt_fallback(self):
        mgr = self._manager(self.tmp / 'auto-no-crypt-fallback', enable_velocity_crypt=False)
        mgr.update_settings(mode='auto', velocity_crypt_enabled=False)
        settings = mgr.get_settings()
        self.assertEqual(settings['mode'], 'auto')
        self.assertTrue(settings['velocityTransferKeys'])
        self.assertFalse(settings['velocityCryptEnabled'])
        # Pairing keys route to Velocity first (no save files)
        k1 = mgr.submit_job({'operation': 'pairing_keys', 'targetId': 'pair-1'}, async_run=False)
        self.assertEqual((k1['state'], k1['provider']), ('completed', 'velocity'))
        # With the explicit fallback toggle off, save decrypt/encrypt stay on GarlicSaves.
        self.handlers['garlic'] = lambda *a, **k: (_ for _ in ()).throw(FakeError('queue closed', code='queue_closed'))
        d1 = mgr.submit_job({'operation': 'decrypt', 'targetId': 'dec-1'}, async_run=False)
        self.assertEqual(d1['state'], 'queued_local')
        self.assertEqual(self.calls, [('velocity', 'pairing_keys'), ('garlic', 'decrypt')])
        # Transient Velocity key failure falls back to GarlicSaves
        mgr.clear_cooldowns()
        self.calls.clear()
        self.handlers['velocity'] = lambda *a, **k: (_ for _ in ()).throw(FakeError('timeout', code='timeout'))
        self.handlers['garlic'] = lambda *a, **k: {'remoteJobId': 'g-keys-1', 'hardwareVerified': False}
        k2 = mgr.submit_job({'operation': 'pairing_keys', 'targetId': 'pair-2'}, async_run=False)
        self.assertEqual((k2['state'], k2['provider']), ('completed', 'garlic'))
        self.assertEqual(self.calls, [('velocity', 'pairing_keys'), ('garlic', 'pairing_keys')])

    def test_auto_default_routes_keys_and_uses_velocity_when_garlic_is_busy(self):
        mgr = self._manager(self.tmp / 'auto-default', enable_velocity_crypt=False)
        settings = mgr.get_settings()
        self.assertEqual(settings['mode'], 'auto')
        self.assertTrue(settings['velocityTransferKeys'])
        self.assertTrue(settings['velocityCryptEnabled'])
        k1 = mgr.submit_job({'operation': 'pairing_keys', 'targetId': 'pair-1'}, async_run=False)
        self.assertEqual((k1['state'], k1['provider']), ('completed', 'velocity'))
        self.handlers['garlic'] = lambda *a, **k: (_ for _ in ()).throw(FakeError('free queue closed', code='queue_closed'))
        d1 = mgr.submit_job({'operation': 'decrypt', 'targetId': 'dec-1'}, async_run=False)
        self.assertEqual((d1['state'], d1['provider']), ('completed', 'velocity'))
        self.assertEqual(self.calls, [('velocity', 'pairing_keys'), ('garlic', 'decrypt'), ('velocity', 'decrypt')])

    def test_clear_cooldowns_invokes_sync_callback(self):
        cleared = []
        mgr = self._manager(self.tmp / 'sync-cb', on_clear_cooldowns=lambda p: cleared.append(p))
        mgr.record_failure('velocity', 'pairing_keys', FakeError('limited', status=429, code='rate_limited', retry_after=30))
        mgr.clear_cooldowns('velocity')
        self.assertEqual(cleared, ['velocity'])

    def test_garlic_only_mode_never_calls_velocity(self):
        mgr = self._manager()
        mgr.update_settings(mode='garlic_only')
        self.handlers['garlic'] = lambda *a, **k: (_ for _ in ()).throw(FakeError('busy', status=503, code='unavailable'))
        job = mgr.submit_job({'operation': 'decrypt', 'targetId': 's1'}, async_run=False)
        self.assertEqual(job['state'], 'failed')
        self.assertEqual(self.calls, [('garlic', 'decrypt')])
        self.assertEqual(mgr.snapshot()['counts']['failovers'], 0)

    def test_velocity_only_mode_never_calls_garlic(self):
        mgr = self._manager()
        mgr.update_settings(mode='velocity_only')
        self.handlers['velocity'] = lambda *a, **k: (_ for _ in ()).throw(velocity.VelocityRateLimited('limited', status=429, retry_after=30))
        job = mgr.submit_job({'operation': 'decrypt', 'targetId': 's1'}, async_run=False)
        self.assertEqual(job['state'], 'failed')
        self.assertEqual(self.calls, [('velocity', 'decrypt')])
        self.assertEqual(mgr.snapshot()['counts']['failovers'], 0)

    def test_automatic_selection_honors_preferred_primary(self):
        mgr = self._manager()
        mgr.update_settings(mode='auto', primary='garlic')
        j1 = mgr.submit_job({'operation': 'decrypt', 'targetId': 'a'}, async_run=False)
        self.assertEqual((j1['state'], j1['provider']), ('completed', 'garlic'))

        mgr.update_settings(primary='velocity')
        j2 = mgr.submit_job({'operation': 'decrypt', 'targetId': 'b'}, async_run=False)
        self.assertEqual((j2['state'], j2['provider']), ('completed', 'velocity'))
        self.assertEqual(self.calls, [('garlic', 'decrypt'), ('velocity', 'decrypt')])

    def test_busy_provider_failover_and_recovery_back_to_primary(self):
        mgr = self._manager()
        mgr.update_settings(mode='auto', primary='garlic')
        garlic_busy = {'flag': True}

        def garlic_fn(op, payload, **k):
            if garlic_busy['flag']:
                raise FakeError('free queue closed', code='queue_closed')
            return {'remoteJobId': 'g-ok', 'hardwareVerified': False}

        self.handlers['garlic'] = garlic_fn
        self.handlers['velocity'] = lambda op, payload, **k: {'remoteJobId': 'v-ok', 'hardwareVerified': False}

        j1 = mgr.submit_job({'operation': 'decrypt', 'targetId': 's1'}, async_run=False)
        self.assertEqual((j1['state'], j1['provider']), ('completed', 'velocity'))
        snap = mgr.snapshot()
        self.assertEqual(len(snap['failoverHistory']), 1)
        self.assertEqual(snap['failoverHistory'][0]['fromProvider'], 'garlic')
        self.assertEqual(snap['failoverHistory'][0]['toProvider'], 'velocity')

        # While GarlicSaves is still cooling down, next job stays on Velocity
        j2 = mgr.submit_job({'operation': 'decrypt', 'targetId': 's2'}, async_run=False)
        self.assertEqual(j2['provider'], 'velocity')

        # Advance past cooldown and let GarlicSaves recover -> switches back to preferred primary!
        garlic_busy['flag'] = False
        self.clock.advance(60.0)
        mgr.probe_provider('garlic')
        j3 = mgr.submit_job({'operation': 'decrypt', 'targetId': 's3'}, async_run=False)
        self.assertEqual((j3['state'], j3['provider']), ('completed', 'garlic'))

    def test_rate_limiting_respects_retry_after_and_http_date(self):
        mgr = self._manager()
        mgr.update_settings(mode='auto', primary='garlic')
        self.handlers['garlic'] = lambda *a, **k: (_ for _ in ()).throw(
            FakeError('rate limited', status=429, code='rate_limited', retry_after=95)
        )
        self.handlers['velocity'] = lambda *a, **k: {'remoteJobId': 'v-1'}

        j1 = mgr.submit_job({'operation': 'decrypt', 'targetId': 'rl-1'}, async_run=False)
        self.assertEqual((j1['state'], j1['provider']), ('completed', 'velocity'))
        g_status = mgr.snapshot()['providers']['garlic']
        self.assertEqual(g_status['connectionStatus'], 'rate_limited')
        self.assertGreaterEqual(g_status['rateLimitRemainingSeconds'], 90.0)

        # HTTP-date Retry-After parsing
        future_date = time.strftime('%a, %d %b %Y %H:%M:%S GMT', time.gmtime(self.clock.now + 120))
        parsed = sb_providers.parse_retry_after(future_date, now=self.clock.now)
        self.assertIsNotNone(parsed)
        self.assertAlmostEqual(parsed, 120.0, delta=2.0)

    def test_both_providers_unavailable_queues_locally_and_drains(self):
        mgr = self._manager()
        mgr.update_settings(mode='auto', primary='garlic', queue_when_unavailable=True)
        both_down = {'flag': True}

        def maybe_down(name):
            def fn(*a, **k):
                if both_down['flag']:
                    raise FakeError(f'{name} unreachable', code='unreachable')
                return {'remoteJobId': f'{name}-recovered'}
            return fn

        self.handlers['garlic'] = maybe_down('garlic')
        self.handlers['velocity'] = maybe_down('velocity')

        job = mgr.submit_job({'operation': 'decrypt', 'targetId': 'q-1'}, async_run=False)
        self.assertEqual(job['state'], 'queued_local')
        self.assertIsNone(job['provider'])
        self.assertIn('unavailable', job['queueReason'].lower())
        self.assertEqual(mgr.snapshot()['localQueueCount'], 1)

        # Recover both providers -> drain prefers primary (garlic)
        both_down['flag'] = False
        self.clock.advance(120.0)
        mgr.probe_all()
        dispatched = mgr.process_local_queue(async_run=False)
        self.assertEqual(dispatched, [job['id']])
        done = mgr.get_job(job['id'])
        self.assertEqual((done['state'], done['provider']), ('completed', 'garlic'))

    def test_network_interruption_switches_pre_accept_but_never_mid_job(self):
        mgr = self._manager()
        mgr.update_settings(mode='auto', primary='garlic')

        # Pre-acceptance timeout fails over cleanly
        def timeout_pre(*a, **k):
            raise TimeoutError('connection timed out before accept')

        self.handlers['garlic'] = timeout_pre
        self.handlers['velocity'] = lambda *a, **k: {'remoteJobId': 'v-ok'}
        j1 = mgr.submit_job({'operation': 'decrypt', 'targetId': 'pre-to'}, async_run=False)
        self.assertEqual((j1['state'], j1['provider']), ('completed', 'velocity'))

        # Post-acceptance interruption MUST NOT switch providers!
        mgr.clear_cooldowns()
        self.calls.clear()

        def fail_after_accept(op, payload, *, on_accepted, on_progress, **k):
            on_accepted('garlic-accepted-77')
            on_progress(40, 'running', 'Processing on worker')
            raise ConnectionError('connection reset after acceptance')

        self.handlers['garlic'] = fail_after_accept
        j2 = mgr.submit_job({'operation': 'decrypt', 'targetId': 'post-to'}, async_run=False)
        self.assertEqual(j2['state'], 'failed')
        self.assertEqual(j2['provider'], 'garlic')
        self.assertTrue(j2['providerLocked'])
        self.assertEqual(j2['remoteJobId'], 'garlic-accepted-77')
        self.assertEqual(self.calls, [('garlic', 'decrypt')])  # Velocity NEVER called!

    def test_permanent_auth_and_unsupported_errors_never_failover(self):
        for label, exc in [
            ('auth', velocity.VelocityAuthError('bad token', status=401)),
            ('bad_request', velocity.VelocityBadRequest('bad payload', status=400)),
            ('job_failed', velocity.VelocityJobFailed('corrupt save data')),
        ]:
            with self.subTest(label):
                mgr = self._manager(self.tmp / label)
                mgr.update_settings(mode='auto', primary='velocity')
                self.calls.clear()
                self.handlers['velocity'] = lambda *a, _e=exc, **k: (_ for _ in ()).throw(_e)
                job = mgr.submit_job({'operation': 'decrypt', 'targetId': f'perm-{label}'}, async_run=False)
                self.assertEqual(job['state'], 'failed')
                self.assertEqual(self.calls, [('velocity', 'decrypt')])

        # Unsupported operation on GarlicSaves goes directly to Velocity when compatible,
        # and refuses cleanly in garlic_only mode!
        mgr2 = self._manager(self.tmp / 'unsupported')
        mgr2.update_settings(mode='garlic_only')
        with self.assertRaises(sb_providers.ProviderError) as cm:
            mgr2.submit_job({'operation': 'reregion', 'targetId': 's-rr'}, async_run=False)
        self.assertEqual(cm.exception.code, 'unsupported')

        # Sidecar incompatibility: Velocity-only tree missing chives.dat must NOT route encrypt to GarlicSaves
        mgr2.update_settings(mode='garlic_only')
        with self.assertRaises(sb_providers.ProviderError) as cm2:
            mgr2.submit_job({
                'operation': 'encrypt',
                'targetId': 's-sidecar',
                'saveMeta': {'originProvider': 'velocity', 'chivesDatPresent': False, 'chivesJsonPresent': True, 'ps5ImagePresent': True},
            }, async_run=False)
        self.assertEqual(cm2.exception.code, 'unsupported')

        mgr2.update_settings(mode='auto', primary='garlic')
        self.handlers['velocity'] = lambda *a, **k: {'remoteJobId': 'v-sidecar-ok', 'hardwareVerified': False}
        self.calls.clear()
        j_ok = mgr2.submit_job({
            'operation': 'encrypt',
            'targetId': 's-sidecar',
            'saveMeta': {'originProvider': 'velocity', 'chivesDatPresent': False, 'chivesJsonPresent': True, 'ps5ImagePresent': True},
        }, async_run=False)
        self.assertEqual((j_ok['state'], j_ok['provider']), ('completed', 'velocity'))
        self.assertEqual(self.calls, [('velocity', 'encrypt')])

    def test_duplicate_job_prevention(self):
        mgr = self._manager()
        started = threading.Event()
        release = threading.Event()

        def slow_fn(op, payload, *, on_accepted, **k):
            on_accepted('g-slow-1')
            started.set()
            release.wait(timeout=3.0)
            return {'remoteJobId': 'g-slow-1'}

        self.handlers['garlic'] = slow_fn
        j1 = mgr.submit_job({'operation': 'encrypt', 'targetId': 'slot1', 'inputSha256': 'abc123', 'accountId': '0123456789abcdef'}, async_run=True)
        self.assertTrue(started.wait(timeout=2.0))
        j2 = mgr.submit_job({'operation': 'encrypt', 'targetId': 'slot1', 'inputSha256': 'abc123', 'accountId': '0123456789abcdef'}, async_run=True)
        self.assertEqual(j2['id'], j1['id'])
        self.assertTrue(j2.get('duplicatePrevented'))
        release.set()
        for _ in range(40):
            if mgr.get_job(j1['id'])['state'] == 'completed':
                break
            time.sleep(0.05)
        self.assertEqual(mgr.get_job(j1['id'])['state'], 'completed')
        self.assertEqual(self.calls, [('garlic', 'encrypt')])

    def test_cancellation_queued_and_active(self):
        cancelled_remote = []
        mgr = self._manager(cancel_fn=lambda prov, rid: cancelled_remote.append((prov, rid)))
        mgr.update_settings(mode='auto', primary='garlic', velocity_crypt_enabled=True)
        self.handlers['garlic'] = lambda *a, **k: (_ for _ in ()).throw(FakeError('down', code='unreachable'))
        self.handlers['velocity'] = lambda *a, **k: (_ for _ in ()).throw(FakeError('down', code='unreachable'))
        qjob = mgr.submit_job({'operation': 'decrypt', 'targetId': 'q-cancel'}, async_run=False)
        self.assertEqual(qjob['state'], 'queued_local')
        c1 = mgr.cancel_job(qjob['id'])
        self.assertEqual(c1['state'], 'cancelled')

        # Active job cancellation
        mgr.clear_cooldowns()
        started = threading.Event()

        def wait_cancel(op, payload, *, stop, on_accepted, **k):
            on_accepted('g-cancel-9')
            started.set()
            stop.wait(timeout=3.0)
            raise FakeError('cancelled by user', code='cancelled')

        self.handlers['garlic'] = wait_cancel
        ajob = mgr.submit_job({'operation': 'decrypt', 'targetId': 'a-cancel'}, async_run=True)
        self.assertTrue(started.wait(timeout=2.0))
        mgr.cancel_job(ajob['id'])
        for _ in range(40):
            if mgr.get_job(ajob['id'])['state'] == 'cancelled':
                break
            time.sleep(0.05)
        self.assertEqual(mgr.get_job(ajob['id'])['state'], 'cancelled')
        self.assertEqual(cancelled_remote, [('garlic', 'g-cancel-9')])

    def test_restart_recovery_preserves_accepted_and_queued_jobs(self):
        data_dir = self.tmp / 'restart-persist'
        mgr1 = self._manager(data_dir)
        mgr1.update_settings(mode='velocity_only', primary='velocity', velocity_transfer_keys=False, velocity_crypt_enabled=True)
        j_acc = mgr1.submit_job({'operation': 'decrypt', 'targetId': 'r1'}, async_run=False)
        # Manually persist an in-flight accepted job and a queued_local job to simulate crash
        with mgr1._lock:
            mgr1.jobs.insert(0, {
                'id': 'sbj-crash-accepted', 'idempotencyKey': 'k-acc', 'operation': 'encrypt',
                'provider': 'garlic', 'providerLocked': True, 'remoteJobId': 'g-remote-42',
                'state': 'accepted', 'hardwareVerified': False, 'recoveryPending': False,
                'attempts': [], 'createdAt': '2026-12-20T00:00:00Z', 'updatedAt': '2026-12-20T00:00:00Z',
            })
            mgr1.jobs.insert(0, {
                'id': 'sbj-crash-queued', 'idempotencyKey': 'k-q', 'operation': 'decrypt',
                'provider': None, 'providerLocked': False, 'remoteJobId': None,
                'state': 'queued_local', 'hardwareVerified': False, 'recoveryPending': False,
                'attempts': [], 'createdAt': '2026-12-20T00:00:00Z', 'updatedAt': '2026-12-20T00:00:00Z',
            })
            mgr1._save_state_locked()
        mgr1.close()

        reconcile_calls = []
        mgr2 = self._manager(
            data_dir,
            status_fn=lambda prov, rid: (reconcile_calls.append((prov, rid)) or {'state': 'completed', 'hardwareVerified': False}),
        )
        # Settings persisted across restart!
        self.assertEqual(mgr2.get_settings()['mode'], 'velocity_only')
        self.assertEqual(mgr2.get_settings()['primary'], 'velocity')
        self.assertFalse(mgr2.get_settings()['velocityTransferKeys'])
        self.assertTrue(mgr2.get_settings()['velocityCryptEnabled'])
        # Accepted job flagged for reconciliation without duplicating
        acc = mgr2.get_job('sbj-crash-accepted')
        self.assertEqual(acc['state'], 'accepted')
        self.assertTrue(acc['recoveryPending'])
        self.assertTrue(acc['providerLocked'])
        self.assertEqual(mgr2.get_job('sbj-crash-queued')['state'], 'queued_local')
        # Completed job stayed completed
        self.assertEqual(mgr2.get_job(j_acc['id'])['state'], 'completed')

        reconciled = mgr2.reconcile_job('sbj-crash-accepted')
        self.assertEqual(reconciled['state'], 'completed')
        self.assertFalse(reconciled['recoveryPending'])
        self.assertFalse(reconciled['hardwareVerified'])
        self.assertEqual(reconcile_calls, [('garlic', 'g-remote-42')])

    def test_save_integrity_and_sidecar_metadata_preservation(self):
        tree = self.tmp / 'SAVEDATASARC0000'
        (tree / 'sce_sys').mkdir(parents=True)
        (tree / 'SARC0000').write_bytes(b'JSAV' + b'\x00' * 100)
        (tree / 'sce_sys' / 'param.sfo').write_bytes(b'\x00' * 64)
        (tree / 'sce_sys' / 'keystone').write_bytes(b'\x00' * 96)
        (tree / 'PS5IMAGE').write_bytes(b'\x00' * 64)
        (tree / 'chives.json').write_text(json.dumps({'original_image_size_bytes': 65536}), encoding='utf-8')

        meta = sb_providers.inspect_save_tree(tree)
        self.assertEqual(meta['originProvider'], 'velocity')
        self.assertTrue(meta['ps5ImagePresent'])
        self.assertTrue(meta['chivesJsonPresent'])
        self.assertFalse(meta['chivesDatPresent'])
        written = sb_providers.write_provider_meta(tree, meta)
        loaded = sb_providers.read_provider_meta(tree)
        self.assertEqual(loaded['originProvider'], 'velocity')
        self.assertEqual(loaded['sha256'], written['sha256'])
        self.assertFalse(loaded['hardwareVerified'])

        # Output integrity check catches SHA-256 mismatch and bad save image
        good_img = b'PS5I' + b'\x00' * 0x2000
        ok_res = sb_providers.verify_output_integrity(good_img, expected_sha256=sb_providers.sha256_bytes(good_img), kind='save_image')
        self.assertTrue(ok_res['ok'])
        bad_res = sb_providers.verify_output_integrity(good_img, expected_sha256='0' * 64, kind='save_image')
        self.assertFalse(bad_res['ok'])

        mgr = self._manager()
        self.handlers['garlic'] = lambda *a, **k: {'outputBytes': good_img, 'expectedSha256': 'f' * 64, 'outputKind': 'save_image'}
        failed_job = mgr.submit_job({'operation': 'encrypt', 'targetId': 'bad-sha'}, async_run=False)
        self.assertEqual(failed_job['state'], 'failed')
        self.assertEqual(failed_job['errorCategory'], 'integrity_mismatch')

    def test_redaction_and_sb_api_routes(self):
        mgr = self._manager()
        mgr.record_failure('garlic', 'decrypt', 'Bearer super-secret-tok worker_key=abc123')
        snap = mgr.snapshot()
        self.assertNotIn('super-secret-tok', snap['recentFailures'][0]['detail'])
        self.assertNotIn('abc123', snap['recentFailures'][0]['detail'])

        # Verify DELETE origin guard & routing in sb_api
        sent = {}

        class FakeHandler:
            client_address = ('127.0.0.1', 50000)
            headers = {'Host': '127.0.0.1:7283'}

            def _send(self, code, obj=None, raw=None, ctype=None, headers=None):
                sent['code'] = code
                sent['obj'] = obj

        # DELETE without Origin must be rejected (403)
        sb_api.handle_request('DELETE', '/api/sb/providers/queue/sbj-1', {}, FakeHandler(), {'dataDir': self.tmp, 'providers': mgr})
        self.assertEqual(sent['code'], 403)

        # GET /api/sb/info exposes dualProviders
        sb_api.handle_request('GET', '/api/sb/info', {}, FakeHandler(), {'dataDir': self.tmp, 'providers': mgr})
        self.assertEqual(sent['code'], 200)
        self.assertTrue(sent['obj']['features']['dualProviders'])
        self.assertTrue(sent['obj']['features']['providersDashboard'])

        # GET /api/sb/providers/status returns live snapshot
        sb_api.handle_request('GET', '/api/sb/providers/status', {}, FakeHandler(), {'dataDir': self.tmp, 'providers': mgr})
        self.assertEqual(sent['code'], 200)
        self.assertTrue(sent['obj']['ok'])
        self.assertIn('capabilities', sent['obj'])


if __name__ == '__main__':
    unittest.main()
