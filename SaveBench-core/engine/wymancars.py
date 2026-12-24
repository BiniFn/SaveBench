# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Wyman's cars back in the scrapyard ('wymanCars'), shown by storyfixes.py in the Completion tab. Experimental.

WHAT IT IS FOR (GitHub #709, VvVitekVvV and Eryskio)
  The five cars Wyman builds stay in his scrapyard for as long as they aren't sold or registered: they can be driven out
  and are back in the yard later. A player who sold or registered one can't get it back there.

WHERE IT LIVES (Eryskio's saves from his PS5, 23 and 24 Dec 2026)
  Each car is an objective of ScriptAmbientObjective (86572177, laid out as moseslist.py says). In the yard it is Flags
  0 / State 2 and on the active list; sold or registered it is Flags 65 / State 3 and off that list. Which is which:
  16022cf2 is the kit car and 24c1e12e the Transgressor (a save before and one after the sale of each), 874e48b8 the
  Deviant (the only one missing while he waited for that car). The record list holds the cars in the order they were
  finished, and Wyman's texts say when each one was done: in two playthroughs the Riata came before the Mamba GT and
  5cedb317 stands before 6644ef53, in raphal1998's the Mamba GT came first and so does 6644ef53. So 5cedb317 is the
  Riata and 6644ef53 the Mamba GT. Of 683 other saves here, two hold two of the cars and two hold all five, every one of
  them at 65 / 3.

WHAT WAS TESTED (Eryskio, PS5)
  With only the objective put back the kit car and the Transgressor were in the yard again, also after saving, closing
  and loading, and drive as before. A car that is still registered doesn't show in the yard: the game looks whether the
  player has it. Sold, saved and loaded again, it was there. The other three cars weren't tried yet.

WHAT IT WRITES
  Every car that is gone: Flags 0, State 2, the time the other open objectives have (the game gives them all the time of
  the save), and its entry back on the active list, beside the other cars in the order his saves have. For the
  Transgressor that is, byte for byte, the section he tested (test_wymancars_169). Money, sales, stats, the registered
  cars and every other section stay as they were.
"""
import json
from collections import Counter

import featurelib as fl
from moseslist import INNER, K_ACTIVE, K_ALL, K_FLAGS, K_ID, K_STATE, K_TIME, SCRIPT, SEC, _id

KEY = 'wymanCars'
NAME = 'Wyman’s cars back in the scrapyard'
K_BITS = '$0xbf79dde4'                             # the active list's second field: 0 for every car seen in the yard
CARS = {0x24c1e12e: "'67 Transgressor", 0x5cedb317: "'70 Riata", 0x6644ef53: "'64 Mamba GT", 0x16022cf2: 'Kit Car',
        0x874e48b8: "'72 Deviant"}                 # in the order the active list holds them
ORDER = tuple(CARS)
BEFORE = 0x6b4c1101                                # the entry in front of the first car in his saves
YARD, GONE = (0, 2), (65, 3)                       # Flags, State


def _look(s):
    """(state, cars gone, cars in the yard, the payload) or None when the section isn't there or laid out as known."""
    try:
        p = json.loads(s.text(SEC))[SCRIPT][fl.key(SEC)][INNER]
        rows = [(_id(e[K_ID]), e[K_TIME], e[K_FLAGS], e[K_STATE]) for e in p[K_ALL]]
        active = [_id(e[K_ID]) for e in p[K_ACTIVE]]
    except (fl.money.SaveError, ValueError, KeyError, IndexError, TypeError):
        return None
    if not all(type(x) is int for r in rows for x in r):
        return None
    cars = [r for r in rows if r[0] in CARS]
    if not cars:
        return 'not_reached', [], [], p
    gone = [r[0] for r in cars if r[2:] == GONE and r[0] not in active]
    yard = [r[0] for r in cars if r[2:] == YARD and active.count(r[0]) == 1]
    if len({r[0] for r in cars}) != len(cars) or len(gone) + len(yard) != len(cars):
        return 'unknown', gone, yard, p
    return ('stuck' if gone else 'done'), gone, yard, p


def read_fix(s):
    """This entry of storyfixes.read(), or None when the save has no readable list of objectives."""
    got = _look(s)
    if got is None:
        return None
    state, gone, yard, _ = got
    return {'key': KEY, 'name': NAME, 'state': state, 'canFix': state == 'stuck', 'status': 'reported',
            'gone': [CARS[c] for c in ORDER if c in gone], 'inYard': [CARS[c] for c in ORDER if c in yard]}


def _place(active, car):
    """Where the car goes on the active list: beside the other cars, in ORDER."""
    n = ORDER.index(car)
    for c in ORDER[n + 1:]:
        if c in active:
            return active.index(c)
    for c in (*reversed(ORDER[:n]), BEFORE):
        if c in active:
            return active.index(c) + 1
    return len(active)


def apply(b):
    """-> (new bytes, log). Puts every sold or registered car's objective back; no change when all are there already.
    'fix_not_applicable' (detail: the state) otherwise, 'verify_failed' if the read-back finds anything else changed."""
    s = fl.Save(b)
    got = _look(s)
    if got is None:
        raise fl.FeatureError('layout_changed')
    state, gone, yard, want = got
    if state == 'done':
        return b, []
    if state != 'stuck':
        raise fl.FeatureError('fix_not_applicable', detail=state)
    active = [_id(e[K_ID]) for e in want[K_ACTIVE]]
    times = Counter(e[K_TIME] for e in want[K_ALL] if _id(e[K_ID]) in active)
    when = times.most_common(1)[0][0] if times else None
    t = s.text(SEC)
    path = (SCRIPT, fl.key(SEC), INNER)
    for car in gone:
        arr, _ = fl.walk(t, *path, K_ACTIVE)
        els = fl.elements(t, arr)
        at = _place(active, car)
        rec = b'{"%s":{"$data":"0x%08x"},"%s":0}' % (K_ID.encode(), car, K_BITS.encode())
        if not els:
            t = fl.splice(t, arr + 1, arr + 1, rec)
        elif at < len(els):
            t = fl.splice(t, els[at][0], els[at][0], rec + b',')
        else:
            t = fl.splice(t, els[-1][1], els[-1][1], b',' + rec)
        active.insert(at, car)
        want[K_ACTIVE].insert(at, {K_ID: {'$data': '0x%08x' % car}, K_BITS: 0})
        arr, _ = fl.walk(t, *path, K_ALL)
        els = fl.elements(t, arr)
        n = next(i for i, e in enumerate(want[K_ALL]) if _id(e[K_ID]) == car)
        new = {K_FLAGS: YARD[0], K_STATE: YARD[1], **({} if when is None else {K_TIME: when})}
        for k, v in new.items():
            vs, ve = fl.member(t, els[n][0], k)
            t = fl.splice(t, vs, ve, b'%d' % v)
        want[K_ALL][n].update(new)
    if json.loads(t)[SCRIPT][fl.key(SEC)][INNER] != want:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    s0, s2 = fl.Save(b), fl.Save(out)
    idx = s0.index(SEC)
    if [e[0] for e in s0.ents] != [e[0] for e in s2.ents] or len(s0.secs) != len(s2.secs) \
            or any(y != (t if n == idx else x) for n, (x, y) in enumerate(zip(s0.secs, s2.secs))) or _look(s2)[0] != 'done':
        raise fl.FeatureError('verify_failed')
    return out, [{'what': 'story_fix', 'fix': KEY, 'label': 'Story fix: ' + NAME, 'name': NAME,
                  'cars': [CARS[c] for c in ORDER if c in gone], 'from': 'gone', 'to': 'in the yard'}]
