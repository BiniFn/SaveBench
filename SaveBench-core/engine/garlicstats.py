# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""GarlicSaves' public stats (1.59.0): GET <server>/api/v1/stats, no sign-in, JSON, behind Cloudflare.

The page asks for them (GET /api/garlic/stats, docs/API.md) while its queue countdown or statistics page is open, while a
GarlicSaves job waits or is slow, or while a GarlicSaves problem card is up, so it can show current public status and not
call GarlicSaves down while its workers are online. The request is cached and bounded so it does not poll continuously:

  * an answer is kept CACHE_FOR seconds, and every request in that time gets it;
  * one request at a time goes to GarlicSaves: a request that comes while one is out waits for that one's answer;
  * a request gives up after TIMEOUT seconds (it never holds up a job: a job never waits for it);
  * after a failure GarlicSaves isn't asked again for BACKOFF seconds (longer after each failure in a row).

The request is made the way every other GarlicSaves request is (garlic.Garlic._curl: curl, the app's User-Agent, the
proxy; Cloudflare turns other fingerprints away), without the worker key. Its answer never touches the sign-in's rate
limit or GarlicSaves' health (garlic.Garlic._refusal, Health): a 429 here is only a failed stats request.

Only the fields below are kept. GarlicSaves' paid Priority queue is never passed on (no priority counts): the page must
not show or promote it."""
import json
import math
import re
import threading
import time

STATS_PATH = '/api/v1/stats'
CACHE_FOR = 5           # seconds an answer is kept (GarlicSaves itself says max-age=5)
STALE_FOR = 120         # keep the last published estimate through a short status outage
TIMEOUT = 5             # seconds a request to GarlicSaves may take in all
BACKOFF = (30, 60, 120, 300)    # seconds before asking again after 1, 2, 3, then 4 or more failures in a row
WAIT_FOR = TIMEOUT + 7  # seconds a request waits for the one already out (curl's own limit, and a little for curl to end)
# free_queue_reopen_in: GarlicSaves doesn't document its unit. It is taken as seconds, as the answer's timestamp is Unix
# seconds and its other durations are too. A value over a day can't be seconds until the queue reopens, so it is dropped.
REOPEN_MAX = 86400
FIELDS = ('closed', 'cooldown', 'reopenIn', 'freeQueued', 'freeRunning', 'workers', 'queued', 'onlineNow',
          'totalUsers', 'usersPerDay', 'weeklyActiveUsers', 'weeklyJobs', 'saveSubmissionsPerMin',
          'pprSubmissionsPerMin', 'savesPerMin', 'successRate', 'done', 'failed', 'total', 'decryptRate',
          'encryptRate', 'resignRate', 'pprRate', 'operations', 'stale')


def _count(v, high=10 ** 9):
    """A whole number from 0 to high: an int, a float or a numeric string ("488356"); None for anything else (a bool,
    a negative number, NaN, text)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, str):
        v = v.strip().replace(',', '')
        try:
            v = float(v)
        except ValueError:
            return None
    if not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or v > high or not float(v).is_integer():
        return None
    return int(v)


def _metric(v, high=10 ** 9):
    """A finite, non-negative public rate/metric, including decimal values; None for malformed or out-of-range input."""
    if isinstance(v, bool):
        return None
    if isinstance(v, str):
        v = v.strip().replace(',', '').rstrip('%').strip()
        try:
            v = float(v)
        except ValueError:
            return None
    if not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or v > high:
        return None
    return int(v) if float(v).is_integer() else round(float(v), 2)


def _flag(v):
    """True or False from a JSON bool (or 0/1); None when it isn't one."""
    if isinstance(v, bool):
        return v
    if isinstance(v, int) and v in (0, 1):
        return bool(v)
    return None


def _rate(op):
    """An operation's success rate in whole percent (0 to 100) from op_stats: its "rate" ("92%", 92 or "92"), else
    done / total when both are there; None when neither is."""
    if not isinstance(op, dict):
        return None
    r = op.get('rate')
    if isinstance(r, str):
        r = r.strip().rstrip('%').strip()
    r = _metric(r, 100)
    if r is not None:
        return r
    done, total = _count(op.get('done')), _count(op.get('total'))
    if done is None or not total or done > total:
        return None
    return round(100.0 * done / total)


def _operation(op):
    """A safe, bounded row for the public operations table."""
    name = op.get('operation')
    if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9_-]{1,40}', name):
        return None
    done, failed, total = (_count(op.get(k)) for k in ('done', 'failed', 'total'))
    return {'operation': name, 'done': done, 'failed': failed, 'total': total, 'rate': _rate(op)}


def normalize(ans):
    """The subset of a stats answer the page uses, every field checked: {closed, cooldown, reopenIn, freeQueued,
    public queue, usage and operation fields, each checked. Priority-specific counts are never passed through. None when the
    answer isn't a JSON object, or says neither whether the free queue is closed nor how many workers are online
    (nothing worth showing)."""
    if not isinstance(ans, dict):
        return None
    ops = {}
    rows = []
    for op in ans.get('op_stats') if isinstance(ans.get('op_stats'), list) else ():
        row = _operation(op) if isinstance(op, dict) else None
        if row is not None:
            ops.setdefault(row['operation'], row)
            if len(rows) < 32:
                rows.append(row)
    stats = ans.get('stats') if isinstance(ans.get('stats'), dict) else {}
    reopen = _count(ans.get('free_queue_reopen_in'), REOPEN_MAX)
    out = {'closed': _flag(ans.get('free_queue_closed')), 'cooldown': _flag(ans.get('free_queue_cooldown')),
           'reopenIn': reopen, 'freeQueued': _count(ans.get('free_queued')), 'freeRunning': _count(ans.get('free_running')),
           'workers': _count(ans.get('workers_online')), 'queued': _count(ans.get('queued')),
           'onlineNow': _count(ans.get('online_now')), 'totalUsers': _count(ans.get('total_users')),
           'usersPerDay': _metric(ans.get('users_per_day')), 'weeklyActiveUsers': _count(ans.get('wau')),
           'weeklyJobs': _count(ans.get('weekly_jobs')), 'saveSubmissionsPerMin': _metric(stats.get('save_submissions_per_min')),
           'pprSubmissionsPerMin': _metric(stats.get('ppr_submissions_per_min')), 'savesPerMin': _metric(stats.get('spm')),
           'successRate': _rate(stats), 'done': _count(stats.get('done')), 'failed': _count(stats.get('failed')),
           'total': _count(stats.get('total')), 'decryptRate': _rate(ops.get('decrypt')),
           'encryptRate': _rate(ops.get('encrypt')), 'resignRate': _rate(ops.get('resign')),
           'pprRate': _rate(ops.get('ppr_derive')), 'operations': rows or None}
    if out['closed'] is None and out['workers'] is None:
        return None
    return out


def failed():
    """The answer when there are no stats to give: the page then shows what it shows without them."""
    return dict({'ok': False, 'age': None}, **{k: None for k in FIELDS})


class Stats:
    """GarlicSaves' stats for the page, cached and rate-kept as the module says. g: the garlic.Garlic whose curl, proxy,
    User-Agent and server are used (or a function that gives it, so a test's or a new one is used). clock: time.monotonic, or a test's."""

    def __init__(self, g, clock=time.monotonic):
        self.g = g
        self.clock = clock
        self.lock = threading.Lock()
        self.data = None            # the latest normalized answer
        self.at = None              # clock() when it came
        self.fails = 0              # failures in a row
        self.next_try = 0.0         # clock() before which GarlicSaves isn't asked (after a failure)
        self.out = None             # a threading.Event while a request is out
        self.asked = 0              # requests sent to GarlicSaves (for tests and the log)

    def _fresh(self, now):
        return self.data is not None and self.at is not None and now - self.at < CACHE_FOR

    def _answer(self, now):
        if self.data is None or self.at is None or now - self.at > STALE_FOR:
            return failed()
        return dict(self.data, ok=True, age=max(0, int(now - self.at)), stale=bool(self.fails))

    def peek(self):
        """The stats as get() would give them from what is kept, never asking GarlicSaves (1.59.4: for a job log line)."""
        with self.lock:
            return self._answer(self.clock())

    def get(self):
        """The stats as the page gets them, including age and whether a still-fresh answer is being shown during a retry.
        Returns ok False with every data field None when no answer is available. Never raises."""
        with self.lock:
            now = self.clock()
            if self._fresh(now) and not self.fails:
                return self._answer(now)
            if now < self.next_try:                 # backing off after a failure
                return self._answer(now)
            ev = self.out
            mine = ev is None
            if mine:
                ev = self.out = threading.Event()
        if not mine:
            ev.wait(WAIT_FOR)
            with self.lock:
                return self._answer(self.clock())
        got = None
        try:
            got = self._fetch()
        except Exception:
            got = None
        with self.lock:
            now = self.clock()
            if got is None:
                self.fails += 1
                self.next_try = now + BACKOFF[min(self.fails, len(BACKOFF)) - 1]
            else:
                self.data, self.at, self.fails, self.next_try = got, now, 0, 0.0
            self.out = None
            ev.set()
            return self._answer(now)

    def _fetch(self):
        """One request to GarlicSaves: the normalized answer, or None (no answer, not 200, not the JSON expected)."""
        self.asked += 1
        g = self.g() if callable(self.g) else self.g
        status, _headers, body = g._curl([g.server + STATS_PATH], timeout=TIMEOUT, stall=TIMEOUT, key=False)
        if status != 200:
            return None
        try:
            ans = json.loads(body)
        except ValueError:
            return None
        return normalize(ans)
