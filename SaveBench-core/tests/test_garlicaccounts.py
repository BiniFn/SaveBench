"""Small, pure tests for opt-in GarlicSaves account routing."""
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import garlic
from garlicaccounts import GarlicAccountRouter


class Clock:
    def __init__(self, now=0.0):
        self.now = now

    def __call__(self):
        return self.now


class FakeGarlic:
    def __init__(self, *answers, key=None):
        self.answers = list(answers)
        self.calls = []
        self.key = key
        self.SERVICE = 'GarlicSaves'
        self._limited = False
        self._left = 0

    def derive(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if not self.answers:
            return self.key or b'key'
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def limited(self):
        return self._limited

    def limit_left(self):
        return self._left


class GarlicAccountRouting(unittest.TestCase):
    def test_rate_limit_rotates_cyclically_and_successful_account_stays_active(self):
        clock = Clock()
        a = FakeGarlic(garlic.RateLimited(429, 10), key=b'a')
        b = FakeGarlic(b'b1', b'b2', key=b'b')
        c = FakeGarlic(b'c', key=b'c')
        changes = []
        router = GarlicAccountRouter({'a': a, 'b': b, 'c': c}, active_id='a', enabled=True,
                                     clock=clock, on_active=changes.append)

        self.assertEqual(router.derive('client', 'server'), b'b1')
        self.assertEqual((len(a.calls), len(b.calls), len(c.calls)), (1, 1, 0))
        self.assertEqual(router.active_id, 'b')
        self.assertEqual(changes, ['b'])
        self.assertFalse(router.limited())
        self.assertEqual(router.limit_left(), 0)

        # Even after account a's cooldown passes, the successful account remains active.
        clock.now = 11
        self.assertEqual(router.derive('client-2', 'server-2'), b'b2')
        self.assertEqual(router.active_id, 'b')
        self.assertEqual((len(a.calls), len(b.calls), len(c.calls)), (1, 2, 0))

    def test_when_all_limited_reports_earliest_wait_and_resumes_that_account(self):
        clock = Clock()
        a = FakeGarlic(garlic.RateLimited(429, 20), b'a-after-wait')
        b = FakeGarlic(garlic.RateLimited(429, 8), b'b-after-wait')
        router = GarlicAccountRouter({'a': a, 'b': b}, active_id='a', enabled=True, clock=clock)

        with self.assertRaises(garlic.RateLimited) as raised:
            router.derive('client', 'server')
        self.assertEqual(raised.exception.retry_after, 8)
        self.assertTrue(router.limited())
        self.assertEqual(router.limit_left(), 8)
        self.assertEqual((len(a.calls), len(b.calls)), (1, 1))

        # No sleeping or re-calling a limited member while the deadline remains.
        clock.now = 7.1
        with self.assertRaises(garlic.RateLimited) as raised:
            router.derive('client', 'server')
        self.assertEqual(raised.exception.retry_after, 1)
        self.assertEqual((len(a.calls), len(b.calls)), (1, 1))

        clock.now = 8
        self.assertEqual(router.derive('client', 'server'), b'b-after-wait')
        self.assertEqual(router.active_id, 'b')
        self.assertFalse(router.limited())
        self.assertEqual(router.limit_left(), 0)
        self.assertEqual((len(a.calls), len(b.calls)), (1, 2))

    def test_missing_or_invalid_retry_after_uses_sixty_seconds(self):
        for retry_after in (None, -1, float('nan'), float('inf'), '5'):
            with self.subTest(retry_after=retry_after):
                clock = Clock()
                limited = garlic.RateLimited(429, None)
                limited.retry_after = retry_after
                member = FakeGarlic(limited)
                router = GarlicAccountRouter({'only': member}, active_id='only', enabled=True, clock=clock)
                with self.assertRaises(garlic.RateLimited) as raised:
                    router.derive('client', 'server')
                self.assertEqual(raised.exception.retry_after, 60)
                self.assertTrue(router.limited())
                self.assertEqual(router.limit_left(), 60)
                self.assertEqual(len(member.calls), 1)

    def test_zero_retry_after_is_preserved_and_does_not_become_not_signed_in(self):
        clock = Clock()
        only = FakeGarlic(garlic.RateLimited(429, 0))
        router = GarlicAccountRouter({'only': only}, active_id='only', enabled=True, clock=clock)
        with self.assertRaises(garlic.RateLimited) as raised:
            router.derive('client', 'server')
        self.assertEqual(raised.exception.retry_after, 0)
        self.assertFalse(router.limited())
        self.assertEqual(router.limit_left(), 0)
        self.assertEqual(len(only.calls), 1)

        # Zero still counts as a rate-limit response for this attempt, but it
        # does not block rotation to a different account in the same call.
        a = FakeGarlic(garlic.RateLimited(429, 0))
        b = FakeGarlic(b'next')
        rotating = GarlicAccountRouter({'a': a, 'b': b}, active_id='a', enabled=True, clock=clock)
        self.assertEqual(rotating.derive('client', 'server'), b'next')
        self.assertEqual((len(a.calls), len(b.calls), rotating.active_id), (1, 1, 'b'))

    def test_beta_off_delegates_once_without_switching_or_recording_limit(self):
        limited = garlic.RateLimited(429, 10)
        a = FakeGarlic(limited)
        b = FakeGarlic(b'alternate')
        changes = []
        router = GarlicAccountRouter({'a': a, 'b': b}, active_id='a', enabled=False,
                                     clock=Clock(), on_active=changes.append)

        with self.assertRaises(garlic.RateLimited) as raised:
            router.derive('client', 'server')
        self.assertIs(raised.exception, limited)
        self.assertEqual(router.active_id, 'a')
        self.assertEqual((len(a.calls), len(b.calls)), (1, 0))
        self.assertEqual(router._limited_until, {})
        self.assertEqual(changes, [])
        # With the beta off these methods retain the active member's old behavior.
        self.assertFalse(router.limited())
        self.assertEqual(router.limit_left(), 0)

    def test_normal_attributes_delegate_to_the_active_member(self):
        a = FakeGarlic(key='a')
        b = FakeGarlic(key='b')
        router = GarlicAccountRouter({'a': a, 'b': b}, active_id='a', enabled=True, clock=Clock())
        self.assertEqual(router.key, 'a')
        self.assertEqual(router.SERVICE, 'GarlicSaves')
        router.key = 'updated'
        self.assertEqual(a.key, 'updated')
        router.active_id = 'b'
        self.assertEqual(router.key, 'b')

    def test_same_named_non_garlic_rate_limited_exception_is_not_swallowed(self):
        other_rate_limited = type('RateLimited', (Exception,), {})
        error = other_rate_limited('different service error')
        a = FakeGarlic(error)
        b = FakeGarlic(b'alternate')
        router = GarlicAccountRouter({'a': a, 'b': b}, active_id='a', enabled=True, clock=Clock())
        with self.assertRaises(other_rate_limited) as raised:
            router.derive('client', 'server')
        self.assertIs(raised.exception, error)
        self.assertEqual((len(a.calls), len(b.calls)), (1, 0))
        self.assertEqual(router.active_id, 'a')
        self.assertEqual(router._limited_until, {})

    def test_concurrent_derive_does_not_hold_routing_lock_across_network_call(self):
        started, release = threading.Event(), threading.Event()

        class BlockFirstCall:
            SERVICE = 'GarlicSaves A'

            def __init__(self):
                self.calls = 0
                self.lock = threading.Lock()

            def derive(self, *args, **kwargs):
                with self.lock:
                    self.calls += 1
                    call = self.calls
                if call == 1:
                    started.set()
                    if not release.wait(2):
                        raise AssertionError('test did not release first request')
                    raise garlic.RateLimited(429, 20)
                return b'parallel-success'

        a, b = BlockFirstCall(), FakeGarlic(b'rotated-success')
        router = GarlicAccountRouter({'a': a, 'b': b}, active_id='a', enabled=True, clock=Clock())
        results, errors = {}, {}

        def call(name):
            try:
                results[name] = router.derive(name)
            except Exception as error:
                errors[name] = error

        first = threading.Thread(target=call, args=('first',), daemon=True)
        second = threading.Thread(target=call, args=('second',), daemon=True)
        first.start()
        self.assertTrue(started.wait(1))
        second.start()
        try:
            second.join(1)
            self.assertFalse(second.is_alive(), 'a network request held the router lock')
        finally:
            release.set()
            first.join(2)
            second.join(2)
        self.assertFalse(first.is_alive())
        self.assertEqual(errors, {})
        self.assertEqual(results, {'second': b'parallel-success', 'first': b'rotated-success'})
        self.assertEqual(router.active_id, 'b')
        self.assertEqual(len(b.calls), 1)

    def test_save_crypto_rotates_on_rate_limited_and_key_disabled(self):
        class CryptoMember:
            SERVICE = 'GarlicSaves'

            def __init__(self, outcome, is_refused=False):
                self.outcome = outcome
                self._refused = is_refused
                self.calls = []

            def refused(self):
                return self._refused

            def _run(self, op, *args, **kwargs):
                self.calls.append(op)
                if isinstance(self.outcome, Exception):
                    raise self.outcome
                return self.outcome

            def decrypt(self, *args, **kwargs):
                return self._run('decrypt', *args, **kwargs)

            def encrypt(self, *args, **kwargs):
                return self._run('encrypt', *args, **kwargs)

            def resign(self, *args, **kwargs):
                return self._run('resign', *args, **kwargs)

        for op in ('decrypt', 'encrypt', 'resign'):
            # RateLimited triggers call on a, then rotation to b
            a_rl = CryptoMember(garlic.RateLimited(429, 30), is_refused=False)
            b_rl = CryptoMember(op + '-ok')
            router_rl = GarlicAccountRouter({'a': a_rl, 'b': b_rl}, active_id='a', enabled=True, clock=Clock())
            self.assertEqual(getattr(router_rl, op)('in', 'out'), op + '-ok')
            self.assertEqual((a_rl.calls, b_rl.calls, router_rl.active_id), ([op], [op], 'b'))

            # Unexpected KeyDisabled triggers rotation to b on the same call
            a_kd = CryptoMember(garlic.KeyDisabled(401), is_refused=False)
            b_kd = CryptoMember(op + '-ok')
            router_kd = GarlicAccountRouter({'a': a_kd, 'b': b_kd}, active_id='a', enabled=True, clock=Clock())
            self.assertEqual(getattr(router_kd, op)('in', 'out'), op + '-ok')
            self.assertEqual((a_kd.calls, b_kd.calls, router_kd.active_id), ([op], [op], 'b'))

            # Already-refused account is skipped immediately without wasting a request
            a_skip = CryptoMember(garlic.KeyDisabled(401), is_refused=True)
            b_skip = CryptoMember(op + '-ok')
            router_skip = GarlicAccountRouter({'a': a_skip, 'b': b_skip}, active_id='a', enabled=True, clock=Clock())
            self.assertEqual(getattr(router_skip, op)('in', 'out'), op + '-ok')
            self.assertEqual((a_skip.calls, b_skip.calls, router_skip.active_id), ([], [op], 'b'))

    def test_member_limit_left_merges_with_router_cooldown_and_clear_limit(self):
        class LimitedMember:
            SERVICE = 'GarlicSaves'

            def __init__(self, left=0):
                self._left = left

            def limit_left(self):
                return self._left

        clock = Clock()
        a = LimitedMember(left=45)
        b = LimitedMember(left=0)
        router = GarlicAccountRouter({'a': a, 'b': b}, active_id='a', enabled=True, clock=clock)
        self.assertEqual(router.account_limit_left('a'), 45)
        self.assertEqual(router.account_limit_left('b'), 0)
        self.assertFalse(router.limited())
        self.assertEqual(router.limit_left(), 0)
        b._left = 20
        self.assertTrue(router.limited())
        self.assertEqual(router.limit_left(), 20)
        router._limited_until['a'] = clock.now + 90
        self.assertEqual(router.account_limit_left('a'), 90)
        router.clear_limit('a')
        self.assertEqual(router.account_limit_left('a'), 45)

    def test_oracle_relay_hedges_slow_or_failing_first_to_garlic(self):
        class FakeConn:
            def getpeername(self):
                return ('127.0.0.1', 1234)

            def recv(self, _n, _flags=0):
                return b''

        class FakeRec:
            def __init__(self):
                self.seen = []

            def sent(self):
                pass

            def saw(self, n, status, retry_after=None):
                self.seen.append((n, status, retry_after))

        class SlowFirst:
            SERVICE = 'Velocity'

            def __init__(self, delay=0.0, err=None, key=b'V' * 40):
                self.delay = delay
                self.err = err
                self.key = key
                self.calls = 0

            def derive(self, *_a, **_kw):
                self.calls += 1
                if self.delay:
                    time.sleep(self.delay)
                if self.err:
                    raise self.err
                return self.key

        class FastGarlic:
            def __init__(self, key=b'G' * 40):
                self.key = key
                self.calls = 0

            def derive(self, *_a, **_kw):
                self.calls += 1
                return self.key

            def limited(self):
                return False

        from unittest.mock import patch
        # 1. Fast first wins immediately without calling GarlicSaves
        with patch.object(garlic, 'still_waiting', return_value=True):
            g1 = FastGarlic()
            f1 = SlowFirst(delay=0.0, key=b'V' * 40)
            r1 = garlic.OracleRelay(g1, local=object(), first=f1)
            r1.FIRST_HEDGE_AFTER = 0.2
            r1.TICK = 0.01
            self.assertEqual(r1._race_first_and_garlic(FakeConn(), b'x' * 32, FakeRec()), b'V' * 40)
            self.assertEqual((f1.calls, g1.calls), (1, 0))

            # 2. Failing first immediately falls through to GarlicSaves
            g2 = FastGarlic()
            f2 = SlowFirst(delay=0.0, err=garlic.Unavailable(503))
            r2 = garlic.OracleRelay(g2, local=object(), first=f2)
            r2.FIRST_HEDGE_AFTER = 5.0
            r2.TICK = 0.01
            self.assertEqual(r2._race_first_and_garlic(FakeConn(), b'x' * 32, FakeRec()), b'G' * 40)
            self.assertEqual((f2.calls, g2.calls), (1, 1))

            # 3. Slow first is hedged after FIRST_HEDGE_AFTER and GarlicSaves wins
            g3 = FastGarlic()
            f3 = SlowFirst(delay=1.0, key=b'V' * 40)
            r3 = garlic.OracleRelay(g3, local=object(), first=f3)
            r3.FIRST_HEDGE_AFTER = 0.05
            r3.TICK = 0.01
            self.assertEqual(r3._race_first_and_garlic(FakeConn(), b'x' * 32, FakeRec()), b'G' * 40)
            self.assertEqual((f3.calls, g3.calls), (1, 1))


if __name__ == '__main__':
    unittest.main()
