# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""velocityfail-165: the Velocity crypt FAILOVER behind GarlicSaves, offline.

The owner's opt-in routing: GarlicSaves (primary) -> Velocity (when Garlic is busy/unavailable) -> Save Garage pool/backup.
These tests select the ``auto`` provider mode explicitly; normal installs default to Garlic only. A Garlic Priority
account is never failed over to Velocity (it stays on GarlicSaves). These tests cover, with no network at all:
  * with auto mode enabled, Velocity is a member of the crypt chain (engine/app._crypt_fallback), a real velocity.VelocityCrypt;
  * a non-priority user whose GarlicSaves try fails over (the chain is asked) routes to Velocity;
  * a Priority account's chain offers no Velocity fallback (any_allowed False), so it stays on GarlicSaves; an unknown
    priority state DOES fail over (1.67.0 queueclosed-167: only a confirmed Priority account is kept off Velocity);
  * with the failover off (SAVEGARAGE_VELOCITY=off) and no pool, the chain is exactly today's (byte-for-byte #200);
  * a Velocity-decrypted folder lacking chives.dat makes the chives.dat-dependent export gate refuse cleanly, no crash.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / 'engine')]
import app          # noqa: E402
import poolrouting  # noqa: E402
import sb_providers # noqa: E402
import velocity     # noqa: E402
import encsave      # noqa: E402

VSVC = velocity.VelocityCrypt.SERVICE


def _isolated_providers(*, velocity_crypt=True):
    mgr = sb_providers.ProviderManager(Path(tempfile.mkdtemp()))
    # Velocity is beta and Garlic only is the provider default. These tests exercise the explicit auto-mode path.
    mgr.update_settings(mode='auto', velocity_crypt_enabled=velocity_crypt)
    return mgr


class Recorder:
    """A stand-in crypt chain member that records which op it was asked to do, with the interface a CryptChain Member
    expects (SERVICE, STOPPABLE, decrypt / encrypt / resign)."""

    def __init__(self, name, stoppable=True):
        self.SERVICE = name
        self.STOPPABLE = stoppable
        self.calls = []

    def decrypt(self, image_path, out_dir, on_status=None, **kw):
        self.calls.append('decrypt')
        return out_dir

    def encrypt(self, workspace_zip, account_id_hex, out_path, on_status=None, **kw):
        self.calls.append('encrypt')
        return out_path

    def resign(self, image_path, account_id_hex, out_path, on_status=None, **kw):
        self.calls.append('resign')
        return out_path


class DefaultOn(unittest.TestCase):
    def test_failover_on_by_default(self):
        self.assertTrue(velocity.failover_on({}))                       # no env: on
        self.assertTrue(velocity.failover_on({'SAVEGARAGE_VELOCITY': ''}))
        self.assertTrue(app.velocity_failover_on())                     # the process default, no env set in the suite

    def test_velocity_is_a_chain_member_in_auto_mode(self):
        # When optional Velocity crypt is enabled, it slots into auto mode's chain; when off, it stays out.
        with patch.object(app, 'PROVIDERS', _isolated_providers(velocity_crypt=False)), \
                patch.object(app, 'POOL_CRYPT', None):
            self.assertFalse(app.velocity_allowed())
            b = app.build_backends()
            self.assertIs(b['W'], app.G)
        with patch.object(app, 'PROVIDERS', _isolated_providers(velocity_crypt=True)), \
                patch.object(app, 'POOL_CRYPT', None):
            cf = app._crypt_fallback(None, None)
        self.assertIsInstance(cf, poolrouting.CryptChain)
        svc = [m.service for m in cf.members]
        self.assertEqual([getattr(s, 'SERVICE', None) for s in svc], [VSVC])
        # the member is the chain adapter, which wraps a real VelocityCrypt and maps its errors to a pass-on exception
        self.assertIsInstance(svc[0], app._VelocityChainMember)
        self.assertIsInstance(svc[0]._inner, velocity.VelocityCrypt)

    def test_velocity_failure_passes_on_to_the_pool(self):
        # the failover regression guard: when Velocity fails (unreachable, rate limited, a worker that failed or
        # stalled), the chain must try the next member (the pool), not abort. The adapter maps VelocityError to
        # garlic.Unavailable, which CryptChain.PASS_ON catches.
        import garlic
        boom = velocity.VelocityCrypt('https://api.vty.dev')

        def fail(*a, **k):
            raise velocity.VelocityRateLimited('Velocity is rate limiting requests (HTTP 429)')

        boom.decrypt = fail
        boom.encrypt = fail
        boom.resign = fail
        velo = app._VelocityChainMember(boom)
        pool = Recorder('a community console in the Save Garage pool')
        # open the pool's crypt-consent gate so the chain can reach it; the point of the test is the pass-on, not consent
        with patch.object(app, 'PROVIDERS', _isolated_providers()), \
                patch.object(app, 'POOL_CRYPT', pool), patch.object(app, 'VELOCITY_CRYPT', velo), \
                patch.object(app, 'pool_crypt_allowed', lambda: True):
            cf = app._crypt_fallback(None, None)
            # Velocity raises, so the pool must do the work and be the one that answers
            cf.decrypt('img', 'out', on_status=None)
        self.assertEqual(pool.calls, ['decrypt'])
        # and a bare VelocityError from the adapter is a garlic pass-on type
        with patch.object(app, 'PROVIDERS', _isolated_providers()):
            with self.assertRaises(garlic.Unavailable):
                velo.decrypt('img', 'out')

    def test_velocity_before_pool_and_backup(self):
        # with a pool and a backup in play, the order is own console -> Velocity -> pool -> backup
        pool = Recorder('a community console in the Save Garage pool')
        backup = Recorder("Save Garage's backup service")
        with patch.object(app, 'POOL_CRYPT', pool):
            cf = app._crypt_fallback(backup, backup)                    # backup is the bare fallback, no own console
            names = [m.service.SERVICE for m in cf.members]
        self.assertEqual(names, [VSVC, pool.SERVICE, backup.SERVICE])

    def test_velocity_is_off_device(self):
        self.assertTrue(app.offdevice_service(VSVC))


class PriorityGuard(unittest.TestCase):
    def setUp(self):
        self._iso = _isolated_providers()
        self._p = patch.object(app, 'PROVIDERS', self._iso)
        self._p.start()
        self.addCleanup(self._p.stop)
        self.addCleanup(self._iso.close)

    def test_gate_only_for_known_no_priority(self):
        with patch.object(app, 'account_priority', lambda: False):
            self.assertTrue(app.velocity_allowed())
        with patch.object(app, 'account_priority', lambda: True):
            self.assertFalse(app.velocity_allowed())                    # a confirmed Priority account: never Velocity
        with patch.object(app, 'account_priority', lambda: None):
            self.assertTrue(app.velocity_allowed())                     # 1.67.0: unknown now fails over (queueclosed-167)

    def test_gate_error_counts_as_no(self):
        def boom():
            raise RuntimeError('account check blew up')
        with patch.object(app, 'account_priority', boom):
            self.assertFalse(app.velocity_allowed())

    def test_nonpriority_busy_routes_to_velocity(self):
        velo = Recorder(VSVC)
        backup = Recorder("Save Garage's backup service")
        chain = poolrouting.CryptChain(
            [poolrouting.Member(velo, app.velocity_allowed), poolrouting.Member(backup, app.backup_on)],
            default_service='x')
        with patch.object(app, 'account_priority', lambda: False):
            chain.decrypt('img', 'out')
        self.assertEqual((velo.calls, backup.calls), (['decrypt'], []))

    def test_priority_skips_velocity(self):
        velo = Recorder(VSVC)
        backup = Recorder("Save Garage's backup service")
        chain = poolrouting.CryptChain(
            [poolrouting.Member(velo, app.velocity_allowed), poolrouting.Member(backup, app.backup_on)],
            default_service='x')
        with patch.object(app, 'account_priority', lambda: True):
            chain.encrypt('ws.zip', '0123456789abcdef', 'out')
        self.assertEqual((velo.calls, backup.calls), ([], ['encrypt']))  # priority went past Velocity to the backup

    def test_priority_only_chain_offers_no_fallback(self):
        # the realistic source build: the chain is Velocity alone. Only a CONFIRMED Priority account then has no
        # fallback (garlic.FailoverGarlic keeps the job on GarlicSaves, allowed=any_allowed is False). A non-Priority
        # account and, from 1.67.0 (queueclosed-167), an unknown one both get the Velocity fallback.
        cf = app._crypt_fallback(None, None)
        with patch.object(app, 'account_priority', lambda: False):
            self.assertTrue(cf.any_allowed())
        with patch.object(app, 'account_priority', lambda: True):
            self.assertFalse(cf.any_allowed())
        with patch.object(app, 'account_priority', lambda: None):
            self.assertTrue(cf.any_allowed())                          # 1.67.0: unknown now fails over


class FailoverOff(unittest.TestCase):
    def test_off_env(self):
        self.assertFalse(velocity.failover_on({'SAVEGARAGE_VELOCITY': 'off'}))
        for v in ('off', '0', 'false', 'no', 'OFF', ' Off '):
            self.assertFalse(velocity.failover_on({'SAVEGARAGE_VELOCITY': v}), v)

    def test_off_chain_is_todays(self):
        # Velocity off AND no pool: byte-for-byte #200 (a bare fallback, no chain). Here that bare fallback is None.
        with patch.object(app, 'VELOCITY_CRYPT', None), patch.object(app, 'POOL_CRYPT', None):
            self.assertIsNone(app._crypt_fallback(None, None))
            backup = Recorder("Save Garage's backup service")
            self.assertIs(app._crypt_fallback(backup, backup), backup)   # the single bare crypt fallback, unchanged

    def test_off_with_pool_is_pool_only(self):
        pool = Recorder('a community console in the Save Garage pool')
        with patch.object(app, 'VELOCITY_CRYPT', None), patch.object(app, 'POOL_CRYPT', pool):
            cf = app._crypt_fallback(None, None)
            self.assertEqual([m.service.SERVICE for m in cf.members], [pool.SERVICE])


class ChivesDatAbsent(unittest.TestCase):
    """A Velocity-decrypted folder provides the save file + sce_sys + PS5IMAGE + chives.json, but a save with no
    chives.dat (one the game never shipped with) must make the chives.dat-dependent paths refuse cleanly, not crash."""

    def _velocity_folder(self, with_chives_dat=False):
        top = Path(tempfile.mkdtemp()) / 'SAVEDATASARC0000'
        (top / 'sce_sys').mkdir(parents=True)
        (top / 'SARC0000').write_bytes(b'JSAV' + b'\0' * 2000)
        (top / 'sce_sys' / 'param.sfo').write_bytes(b'\0' * 1024)
        (top / 'sce_sys' / 'keystone').write_bytes(b'\0' * encsave.KEYSTONE_SIZE)
        (top / 'chives.json').write_text('{"original_image_size_bytes": 65536}')
        (top / 'PS5IMAGE').write_bytes(b'\0' * 64)                       # Velocity's sidecar, in place of chives.dat
        if with_chives_dat:
            (top / 'chives.dat').write_bytes(b'\0' * 256)
        return top

    def test_sce_sys_problem_refuses(self):
        top = self._velocity_folder(with_chives_dat=False)
        self.assertEqual(encsave.sce_sys_problem(str(top)), 'enc_no_template')  # a clean reason, no traceback

    def test_build_workspace_refuses(self):
        top = self._velocity_folder(with_chives_dat=False)
        work = tempfile.mkdtemp()
        with self.assertRaises(encsave.EncSaveError) as cm:
            encsave.build_workspace(str(top), 'SARC0000', b'JSAV' + b'\0' * 100, '0123456789abcdef', work)
        self.assertEqual(cm.exception.code, 'enc_no_template')

    def test_present_chives_dat_passes_the_gate(self):
        # the common case: a real console save DOES carry chives.dat in the Velocity tree, so the gate passes
        top = self._velocity_folder(with_chives_dat=True)
        self.assertIsNone(encsave.sce_sys_problem(str(top)))


class AstraXOIntegrationFixes(unittest.TestCase):
    """Tests for the Astra XO-aligned transfer-key wiring, FailoverGarlic._run_simple fixes,
    post-acceptance lock, anti-loop chain construction, and cooldown synchronization."""

    def test_post_acceptance_error_never_wraps_to_unavailable_or_switches(self):
        import garlic
        inner = velocity.VelocityCrypt('https://api.vty.dev')

        def fail_after_accept(img, out, on_status=None, *, on_accepted=None, **kw):
            on_accepted('v-accepted-1')
            raise velocity.VelocityTimeout('timed out waiting for worker')

        inner.decrypt = fail_after_accept
        member = app._VelocityChainMember(inner)
        fallback = Recorder('GarlicSaves')
        fg = garlic.FailoverGarlic(member, fallback)
        iso = _isolated_providers(velocity_crypt=True)
        try:
            with patch.object(app, 'PROVIDERS', iso):
                with self.assertRaises(velocity.VelocityTimeout) as cm:
                    fg.decrypt('img', 'out')
            self.assertTrue(getattr(cm.exception, 'accepted', False))
            self.assertTrue(getattr(cm.exception, 'no_failover', False))
            self.assertEqual(fallback.calls, [])
        finally:
            iso.close()

    def test_pre_acceptance_rate_limit_preserves_retry_after_on_unavailable(self):
        import garlic
        inner = velocity.VelocityCrypt('https://api.vty.dev')

        def fail_pre_accept(img, out, on_status=None, *, on_accepted=None, **kw):
            raise velocity.VelocityRateLimited('limited', status=429, retry_after=75.0)

        inner.decrypt = fail_pre_accept
        member = app._VelocityChainMember(inner)
        iso = _isolated_providers(velocity_crypt=True)
        try:
            with patch.object(app, 'PROVIDERS', iso):
                with self.assertRaises(garlic.Unavailable) as cm:
                    member.decrypt('img', 'out')
            self.assertEqual(cm.exception.retry_after, 75.0)
            self.assertGreater(iso.snapshot()['providers']['velocity']['rateLimitRemainingSeconds'], 60.0)
        finally:
            iso.close()

    def test_run_simple_runs_check_and_progress_and_recovers_on_damaged_copy(self):
        import garlic
        events = []

        class FakePrimary:
            SERVICE = 'the Velocity service'

            def decrypt(self, img, out, on_status=None, *, on_progress=None, on_accepted=None, **kw):
                if on_progress:
                    on_progress({'status': 'claimed'})
                return out

        fallback = Recorder('GarlicSaves')
        checks = []

        def check_fn(path):
            checks.append(path)
            if len(checks) == 1:
                raise ValueError('corrupt header')

        fg = garlic.FailoverGarlic(FakePrimary(), fallback)
        got = fg.decrypt('img', 'out', check=check_fn, on_progress=lambda info: events.append(info['service']))
        self.assertEqual(got, 'out')
        self.assertEqual(len(checks), 2)
        self.assertEqual(fallback.calls, ['decrypt'])
        self.assertIn('velocity', events)

    def test_primary_velocity_build_backends_excludes_velocity_from_secondary_chain(self):
        import garlic
        iso = _isolated_providers(velocity_crypt=True)
        iso.update_settings(mode='auto', primary='velocity', velocity_crypt_enabled=True)
        try:
            with patch.object(app, 'PROVIDERS', iso), patch.object(app, 'POOL_CRYPT', None), \
                    patch.object(app, '_own_worker', return_value=(None, None)), \
                    patch.object(app, '_backup_service', return_value=None):
                b = app.build_backends()
            w = b['W']
            self.assertIsInstance(w, garlic.FailoverGarlic)
            self.assertIs(w.primary, app.VELOCITY_CRYPT)
            # Secondary side must be bare G (no Velocity inside fallback chain => zero velocity->garlic->velocity loop)
            self.assertIs(w.fallback, app.G)
        finally:
            iso.close()

    def test_velocity_key_member_sends_only_handshake_metadata_and_sets_no_failover_on_auth(self):
        import garlic
        import sb_velocity
        seen = {}

        class FakeApi:
            def pairing_keys(self, address, client_hex, server_hex, host_id=None, stop=None):
                seen['args'] = (address, client_hex, server_hex, host_id)
                return b'\xaa' * 40

        member = app._VelocityKeyMember(
            lambda: {'host': '192.168.1.55', 'hostId': 'a1b2c3d4e5f6'},
            api_factory=lambda url, timeout: FakeApi(),
        )
        iso = _isolated_providers(velocity_crypt=False)
        try:
            with patch.object(app, 'PROVIDERS', iso):
                keys = member.derive('11' * 16, '22' * 16)
            self.assertEqual(keys, b'\xaa' * 40)
            self.assertEqual(seen['args'], ('192.168.1.55', '11' * 16, '22' * 16, 'a1b2c3d4e5f6'))

            class AuthFailApi:
                def pairing_keys(self, *a, **k):
                    raise sb_velocity.UpstreamError(401, 'http_401', 'denied')

            bad_member = app._VelocityKeyMember(
                lambda: {'host': '192.168.1.55', 'hostId': 'a1b2c3d4e5f6'},
                api_factory=lambda url, timeout: AuthFailApi(),
            )
            with patch.object(app, 'PROVIDERS', iso):
                with self.assertRaises(garlic.KeyDisabled) as cm:
                    bad_member.derive('11' * 16, '22' * 16)
            self.assertTrue(getattr(cm.exception, 'no_failover', False))
        finally:
            iso.close()

    def test_key_service_state_reports_velocity_ready_when_garlic_is_limited(self):
        iso = _isolated_providers(velocity_crypt=False)
        fake_vk = app._VelocityKeyMember(lambda: {'host': '192.168.1.55', 'hostId': 'a1b2c3d4e5f6'})
        try:
            with patch.object(app, 'PROVIDERS', iso), \
                    patch.object(app, 'VELOCITY_KEYS', fake_vk), \
                    patch.object(app.G, 'limited', return_value=True):
                st = app.key_service_state()
                chk = app.key_service_check()
            self.assertTrue(st['ready'])
            self.assertEqual(st['source'], 'velocity')
            self.assertTrue(chk['ready'])
            self.assertEqual(chk['source'], 'velocity')
        finally:
            iso.close()

    def test_oracle_relay_first_only_never_falls_back_to_garlic(self):
        import garlic

        class FakeGarlic:
            def __init__(self):
                self.called = 0

            def derive(self, *a, **k):
                self.called += 1
                return b'\xbb' * 40

        class FailingFirst:
            SERVICE = 'the Velocity key service'

            def derive(self, *a, **k):
                raise garlic.Unavailable(503)

        fg = FakeGarlic()
        relay = garlic.OracleRelay(fg, first=FailingFirst(), first_allowed=lambda: True, first_only=True)
        with patch.object(garlic, 'still_waiting', return_value=True):
            try:
                rec = relay.derivations.start()
                with self.assertRaises(garlic.Unavailable):
                    relay._keys(object(), b'\x11' * 16 + b'\x22' * 16, rec)
                self.assertEqual(fg.called, 0)
            finally:
                relay.sock.close()


if __name__ == '__main__':
    unittest.main()
