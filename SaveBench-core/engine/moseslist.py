# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Story fix "Moses' car list won't close" ('mosesList'), shown by storyfixes.py in the Completion tab. Experimental.

THE PROBLEM (GitHub #699, raphal1998 on a PS5, compared with StackTheFennec's saves)
  Moses asks for seven cars. When one of them is lost (seized and then destroyed, for example) and the other six are
  delivered, his list can stay open for good: a marker for a car that isn't there, and nothing after it.

WHERE IT LIVES
  ScriptAmbientObjective (86572177). AmbientObjectiveSaveData $0xaf556d70 has {Id, time, Flags, State} per objective;
  ActiveAmbientObjectiveSaveData $0x94a3467d lists the open ones. The seven jobs are JOBS and the list itself is LIST
  (1ed7de6f). A job that is over has Flags bit 0x40, with 0x1 and State 3 when the car was delivered, or 0x2 and State
  0 when the job failed.

WHAT OUR SAVES SHOW (24 Dec 2026, 182 distinct decrypted saves on disk, read only)
  * In 110 saves all seven jobs are over and the list is closed: Flags 0, State 0, off the active list, with the time of
    the last job or one second more. Four of those have one or two failed jobs, so a failed job doesn't keep it open.
  * In 63 saves some job is still open, and the list is 1024 / 2 and on the active list.
  * Only raphal1998's three saves have all seven over and the list still open.

WHAT IT WRITES
  The list's Flags and State go to 0 and its record leaves the active list. Its time stays: the game keeps it at the
  time of the save while the list is open, so the result reads as a list that closed just now. The seven jobs, the
  sales, Moses' fence record and every other section stay as they were.

NOT KNOWN: whether the marker goes away, and whether the game does anything else when it closes the list itself (a last
message, a reward). Not tested on a console.
"""
import json

import featurelib as fl

KEY = 'mosesList'
NAME = 'Moses’ car list won’t close'
SEC = 0x86572177                                   # ScriptAmbientObjective
SCRIPT, INNER = '$0x24d043f2', '$0x45a134ec'
K_ALL, K_ACTIVE = '$0xaf556d70', '$0x94a3467d'
K_ID, K_TIME, K_FLAGS, K_STATE = '$0xe30a73b2', '$0xa7840733', '$0x4b621302', '$0x53261866'
LIST = 0x1ed7de6f
JOBS = (0xc834c95a, 0xc655f1b7, 0xc7a4a8c4, 0x8729196d, 0xcc55096c, 0xb9c704b2, 0x05e84bf3)
OPEN = (1024, 2)                                   # the list's Flags and State while it is open
SETTLE = 60                                        # game seconds after the last job before an open list counts as stuck


def _id(v):
    v = v.get('$data') if isinstance(v, dict) else v
    return int(v, 16) & fl.M32 if isinstance(v, str) else None


def _look(s):
    """(state, jobs over, jobs failed) of the save, or None when it has no such section or it isn't laid out as known."""
    try:
        p = json.loads(s.text(SEC))[SCRIPT][fl.key(SEC)][INNER]
        rows = [(_id(e[K_ID]), e[K_TIME], e[K_FLAGS], e[K_STATE]) for e in p[K_ALL]]
        active = [_id(e[K_ID]) for e in p[K_ACTIVE]]
    except (fl.money.SaveError, ValueError, KeyError, IndexError, TypeError):
        return None
    if not all(type(x) is int for r in rows for x in r):
        return None
    lists = [r for r in rows if r[0] == LIST]
    jobs = [r for r in rows if r[0] in JOBS]
    if len(lists) > 1 or len({r[0] for r in jobs}) != len(jobs):
        return None
    done = [r for r in jobs if r[2] & 0x41 == 0x41 and r[3] == 3]
    failed = [r for r in jobs if r[2] & 0x43 == 0x42 and r[3] == 0]
    over = len(done) + len(failed)
    if not jobs:
        return 'not_reached', 0, 0
    if not lists:
        return 'unknown', over, len(failed)
    _, when, flags, state = lists[0]
    if (flags, state) == (0, 0) and LIST not in active:
        return ('done' if over == len(JOBS) else 'unknown'), over, len(failed)
    if (flags, state) != OPEN or active.count(LIST) != 1:
        return 'unknown', over, len(failed)
    if over < len(JOBS) or when - max(r[1] for r in jobs) < SETTLE:
        return 'running', over, len(failed)
    return 'stuck', over, len(failed)


def read_fix(s):
    """This fix's entry of storyfixes.read(), or None when the save has no readable list of objectives."""
    got = _look(s)
    if got is None:
        return None
    state, over, failed = got
    return {'key': KEY, 'name': NAME, 'state': state, 'canFix': state == 'stuck', 'status': 'experimental',
            'jobs': len(JOBS), 'jobsOver': over, 'jobsFailed': failed}


def apply(b):
    """-> (new bytes, log). Closes the list when the save is stuck; no change when it is closed already.
    'fix_not_applicable' (detail: the state) otherwise, 'verify_failed' if the read-back finds anything else changed."""
    s = fl.Save(b)
    got = _look(s)
    if got is None:
        raise fl.FeatureError('layout_changed')
    if got[0] == 'done':
        return b, []
    if got[0] != 'stuck':
        raise fl.FeatureError('fix_not_applicable', detail=got[0])
    before = t = s.text(SEC)
    # the active list first, then the record, each found anew in the text
    arr, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER, K_ACTIVE)
    els = fl.elements(t, arr)
    i = next(n for n, (a, z) in enumerate(els) if _id(json.loads(t[a:z])[K_ID]) == LIST)
    if len(els) == 1:
        t = fl.splice(t, els[0][0], els[0][1], b'')
    elif i < len(els) - 1:
        t = fl.splice(t, els[i][0], els[i + 1][0], b'')
    else:
        t = fl.splice(t, els[i - 1][1], els[i][1], b'')
    arr, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER, K_ALL)
    at = next(a for a, z in fl.elements(t, arr) if _id(json.loads(t[a:z])[K_ID]) == LIST)
    for k in (K_FLAGS, K_STATE):
        vs, ve = fl.member(t, at, k)
        t = fl.splice(t, vs, ve, b'0')
    want = json.loads(before)
    p = want[SCRIPT][fl.key(SEC)][INNER]
    p[K_ACTIVE] = [e for e in p[K_ACTIVE] if _id(e[K_ID]) != LIST]
    for e in p[K_ALL]:
        if _id(e[K_ID]) == LIST:
            e[K_FLAGS] = e[K_STATE] = 0
    if json.loads(t) != want:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    s0, s2 = fl.Save(b), fl.Save(out)
    idx = s0.index(SEC)
    if [e[0] for e in s0.ents] != [e[0] for e in s2.ents] or len(s0.secs) != len(s2.secs) \
            or any(y != (t if n == idx else x) for n, (x, y) in enumerate(zip(s0.secs, s2.secs))) or _look(s2)[0] != 'done':
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'story_fix', 'fix': KEY, 'label': 'Story fix: ' + NAME, 'name': NAME, 'objective': fl.hexid(LIST),
                  'from': 'open', 'to': 'closed', 'jobsFailed': got[2]}]
