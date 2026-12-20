# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Exploration pack (Trial, 2026-12-10): six features written by Whiteshark (github.com/whiteshark-1975, GPL-3.0),
kept in engine/contrib, offered by the editor through this module.

    uniquecars   Unique cars discovered             contrib/standout_discovery.py
    stunts       All stunts completed               contrib/stunt_completion.py     (no made-up records)
    waink        WAiNK scans + map                  contrib/waink_scans.py          (only with the scan gate open)
    activities   Races, ranges & drones completed   contrib/activities_complete.py  (no made-up times)
    fishing      Fishing log filled                 contrib/fishing_log.py          (the weights are made up)
    explore      Explore everything (one click)     contrib/explore_unlock.py       (all of the above and the rest)

His modules do the writing, with Save Garage's helpers (engine/sgx). This module is the editor's side:

  rows(b)        one row per feature for money.scan: value 0 = there is something to do, 1 = done. "Something to do"
                 is asked the way Save Garage asks it (sgx/reapply.py): the feature is run on a copy in memory, and it
                 has something to do when the bytes come out different. That costs about half a second for a save, so
                 money.scan only asks when the build's policy has 'explore' on (the editor's own scan), never for the
                 quick "is this a save" scans, and the last few answers are kept (_CACHE).
                 A feature that cannot run on the save has no row (1 save in 572 lacks rows the game always writes:
                 8 Standout page counters, the race challenge and drone counters). The bundle needs every part, so
                 on such a save 'explore' has a row only when its own dry run works.
  apply(b, ids)  the features `ids` on the finished save, all or nothing. After the last one, _verify():
                   * the save still loads, with the same sections in the same order;
                   * only sections the features are known to write differ (ALLOWED), every other one keeps its bytes;
                   * a second run of each feature changes nothing (it is settled);
                   * the story percentage and Wyman's five cars are exactly as before;
                   * with uniquecars: every standout is listed and no Standout page is below its full value (a save
                     without all 25 page counters passes only when its list was complete before: no car was added).
                 Anything else raises ExploreError, and nothing is written.

WAiNK is never forced. Its 146 scan keys include mission scans, and sweeping them on a save that is not through the
story and Wyman's Classic Car Collection can stop that collection for good (Save Garage, sgx/collectibles2.py: THE SCAN
FAMILY AND THE MISSIONS). So while the scan gate is closed the row is shown locked, apply refuses it ('locked'), and
"Explore everything" does the rest and leaves WAiNK alone.

Errors: ExploreError('locked' | 'layout' | 'verify_failed' | 'failed'); money.patch raises SaveError('explore_<code>').
"""
import copy
import hashlib
import threading
from collections import OrderedDict

from . import money

IDS = ('uniquecars', 'stunts', 'waink', 'activities', 'fishing', 'explore')
NAMES = {'uniquecars': 'Unique cars discovered', 'stunts': 'All stunts completed', 'waink': 'WAiNK scans + map',
         'activities': 'Races, ranges & drones completed', 'fishing': 'Fishing log filled',
         'explore': 'Explore everything (one click)'}
# How the editor calls each feature. The bundle (contrib/explore_unlock.py) makes the same five calls, in this order,
# so "one of the five has something to do" means "the bundle has something to do" (rows: the explore row).
CHOICE = {'uniquecars': {'flag': 3},
          'stunts': {'groups': 'all', 'challenges': True, 'basePar': True, 'fillRecords': False},
          'waink': {'mapDiscovery': True, 'skipWyman': True},
          'activities': {'fillTimes': False},
          'fishing': True,
          'explore': {'fillStuntRecords': False, 'fillActivityTimes': False, 'unverifiedWeapons': False}}
ACTIVITY_LINES = (('races', 'Races'), ('racechallenges', 'Race challenges'), ('shootingranges', 'Ranges'),
                  ('drones', 'Drones'))
UNLOCK_LISTS = (0x6df5d2cf, 0x7f587594)          # the two unlock lists (sgx/activities2.py: THE UNLOCK LISTS)
_CACHE, _LOCK, _KEEP = OrderedDict(), threading.Lock(), 64    # the rows of the last saves asked about (small)


class ExploreError(money.SaveError):
    """locked: WAiNK asked for while the scan gate is closed. layout: the save is not laid out as the feature knows it.
    verify_failed: a check after writing did not pass. failed: anything else. Nothing was written."""


class _Mods:
    """Save Garage's helpers and the contributed modules, imported when first needed (as the other Trials do)."""

    def __init__(self):
        import activities2, challenges, checklist, collectibles2, compendium, discovery, featurelib, savedit
        from contrib import (activities_complete, explore_unlock, fishing_log, standout_discovery, stunt_completion,
                             waink_scans)
        self.fl, self.act, self.challenges, self.checklist, self.coll = featurelib, activities2, challenges, checklist, collectibles2
        self.compendium, self.discovery, self.savedit = compendium, discovery, savedit
        self.by = {'uniquecars': standout_discovery, 'stunts': stunt_completion, 'waink': waink_scans,
                   'activities': activities_complete, 'fishing': fishing_log, 'explore': explore_unlock}

    def run(self, fid, b):
        """Feature fid on b -> (bytes, his log). The choice is a copy: a module may keep what it is given.
        2.1.8: after the races card (alone or in the bundle), the records of every race and the race challenges' map
        medals that Save Garage's tables lack (engine/complete_more.py, only in race series the game has opened)."""
        out, log = self.by[fid].apply(b, copy.deepcopy(CHOICE[fid]))
        if fid in ('activities', 'explore') and isinstance(out, (bytes, bytearray)):
            from . import complete_more
            out, more = complete_more.apply(bytes(out), orig=b, races=True, medals=True)
            log = list(log or []) + more
        return out, log

    def allowed(self, fid):
        """The sections feature fid may change (hashes). Everything else must keep its bytes (_verify)."""
        stats, comp, disc, coll, chal = self.fl.STATS, self.compendium.SEC, self.discovery.SEC, self.coll.SEC, self.challenges.SEC
        acts = (self.act.POOLS, self.act.SCRIPT_PERSISTENT) + UNLOCK_LISTS
        one = {'uniquecars': (stats, comp, chal),             # the vehicle list, studied.*, trackers that follow it
               'stunts': (stats, disc),                       # completion states and counters, the four stunt map groups
               'waink': (stats, coll, disc),                  # the 146 scan keys, the two lines, the two map groups
               'activities': (stats, chal) + acts,            # medals and counters, pools, unlock lists, trackers
               'fishing': (stats,)}
        if fid == 'explore':                                  # the five, and the compendium and the place map groups
            return frozenset(h & 0xffffffff for v in one.values() for h in v)
        return frozenset(h & 0xffffffff for h in one[fid])


_MODS = []


def _mods():
    if not _MODS:
        _MODS.append(_Mods())
    return _MODS[0]


def _gate(m, b):
    """Save Garage's scan gate for b: {'open', 'waitingFor', 'storyPercent', 'wymanCars'}. Ours: the story and Wyman's five
    cars (money.SCAN_GATE; Save Garage 1.57.0's default gate waits for the story alone)."""
    s = m.fl.Save(b)
    return m.coll.scan_gate(m.coll._tables(s.text(m.coll.SEC)), m.fl.Stats(s.text(m.fl.STATS)), 'unidentified')


def _does(m, fid, b):
    """True: feature fid changes b. False: it has nothing to do. None: it cannot work on this save."""
    try:
        return m.run(fid, b)[0] != b
    except Exception:                                     # a refusal or a layout it does not know: no row
        return None


def _info(m, fid, b):
    """What the card shows for feature fid (numbers read with his read()), or None when it cannot be read."""
    try:
        r = m.by[fid].read(b)
        if fid == 'uniquecars':
            return {'have': int(r['present']), 'all': int(r['of']), 'pages': int(r['pages']['low'] or 0)}
        if fid == 'stunts':
            groups = r['stats']['groups']
            done = sum(int(g['doneExtra'] if g['id'] in ('jumps', 'base') else g['done']) for g in groups)
            want = {int(h) & 0xffffffff for h in m.savedit.STUNT_DISCOVERY.values()}
            cats = {int(c['id'], 16) & 0xffffffff: c.get('state') for c in m.discovery.read(b).get('categories') or []}
            return {'have': done, 'all': sum(int(g['count']) for g in groups),
                    'map': sum(1 for h in want if cats.get(h) != 'complete')}
        if fid == 'waink':
            fam, gate = r['scanFamily'], r['scanGate']
            return {'have': int(fam['found']), 'all': int(fam['of']),
                    'map': sum(1 for c in r['mapDiscovery'].values() if c.get('state') != 'complete'),
                    'open': gate['open'] is True, 'waiting': [w for w in gate['waitingFor'] if w in ('story', 'wyman')]}
        if fid == 'activities':
            lines = [{'key': k, 'name': name, 'have': int(r['lines'][k]['counter'] or 0), 'all': int(r['lines'][k]['of'])}
                     for k, name in ACTIVITY_LINES if k in r['lines']]
            if len(lines) != len(ACTIVITY_LINES):
                return None
            closed = [p for p in r['missingRangePools'] if len(p) == 8]
            return {'lines': lines, 'closed': len(closed)}
        if fid == 'fishing':
            return {'have': int(r['speciesInTable']) - int(r['emptyLargestCaught']), 'all': int(r['speciesInTable'])}
    except Exception:
        return None
    return None


def _rows(b):
    try:
        m = _mods()
        m.fl.Save(b)
    except Exception:
        return []
    out, todo, locked, absent = [], [], False, False

    def row(fid, value, more):
        out.append(dict({'src': fid, 'inv': 0, 'idx': 0, 'kind': fid, 'name': NAMES[fid], 'value': value, 'max': 1}, **more))

    for fid in IDS[:-1]:
        info = _info(m, fid, b)
        if info is None:
            absent = True
            continue
        if fid == 'waink':
            gate_open, left = info.pop('open'), info['have'] < info['all'] or info['map'] > 0
            if not gate_open:                             # never run with the gate closed; shown locked while work is left
                locked = left
                row(fid, 0 if left else 1, dict(info, locked=left, waiting=info['waiting'] if left else []))
                continue
            info.update(locked=False, waiting=[])
        does = _does(m, fid, b)
        if does is None:
            absent = True
            continue
        if does:
            todo.append(fid)
        row(fid, 0 if does else 1, info)
    # Explore everything: something to do when one of the five has (the bundle makes the same calls), else when the
    # rest of the bundle has (compendium, base vehicles, the place map groups): asked only then, it is the slow one.
    # A part without a row cannot run on this save, and the bundle stops where that part stops: then the bundle is
    # asked itself, and has a row only when its dry run works.
    if todo and not absent:
        row('explore', 0, {'parts': list(todo), 'wainkLocked': locked})
    elif out:
        does = _does(m, 'explore', b)
        if does is not None:
            row('explore', 0 if does else 1, {'parts': (list(todo) or ['more']) if does else [], 'wainkLocked': locked})
    return out


def rows(b):
    """The pack's rows for money.scan (see the module text): [] when the save cannot be read by the pack."""
    key = hashlib.sha1(b).digest()
    with _LOCK:
        hit = _CACHE.get(key)
        if hit is not None:
            _CACHE.move_to_end(key)
            return copy.deepcopy(hit)
    got = _rows(b)
    with _LOCK:
        _CACHE[key] = got
        while len(_CACHE) > _KEEP:
            _CACHE.popitem(last=False)
    return copy.deepcopy(got)


def read(b):
    """{'rows': rows(b)}: the state of the six features in save b."""
    return {'rows': rows(b)}


def _facts(m, b):
    """What no feature of the pack may move: the story percentage and the state of Wyman's five cars."""
    s = m.fl.Save(b)
    tabs = m.coll._tables(s.text(m.coll.SEC))
    cars = {}
    for name, k in m.coll.WYMAN.items():
        ps = tabs['U']['pos'].get(k & 0xffffffff)
        cars[name] = [m.coll._entry(tabs, 'U', i)[1] for i in ps] if ps else None
    return {'story': m.fl.Stats(s.text(m.fl.STATS)).value(m.coll.TP, 'story'), 'wyman': cars}


def _verify(m, b, out, ids):
    try:
        e1, s1, *_ = money._load(b)
        e2, s2, *_ = money._load(out)
    except money.SaveError:
        raise ExploreError('verify_failed')
    if [e[0] for e in e1] != [e[0] for e in e2]:
        raise ExploreError('verify_failed')
    may = frozenset().union(*(m.allowed(f) for f in ids))
    if any(s1[n] != s2[n] for n, e in enumerate(e1) if (e[0] & 0xffffffff) not in may):
        raise ExploreError('verify_failed')
    try:
        if _facts(m, out) != _facts(m, b):
            raise ExploreError('verify_failed')
        for fid in ids:                                   # settled: a second run finds nothing to do
            if fid == 'waink' and not _gate(m, out)['open']:
                raise ExploreError('verify_failed')
            if m.run(fid, out)[0] != out:
                raise ExploreError('verify_failed')
        if 'uniquecars' in ids or 'explore' in ids:
            r = m.by['uniquecars'].read(out)
            if r['present'] != r['of']:
                raise ExploreError('verify_failed')
            if r['pages']['low'] != 0:
                # No page counters to read (the save lacks one of the 25 rows): right only when this run added no car,
                # so the list was complete before. His module refuses to complete a list without its counters.
                r0 = m.by['uniquecars'].read(b)
                if r['pages']['low'] is not None or r0['present'] != r0['of']:
                    raise ExploreError('verify_failed')
        money.scan(out)                                   # the editor still reads the save
    except ExploreError:
        raise
    except Exception:
        raise ExploreError('verify_failed')


def apply(b, ids):
    """The features `ids` (IDS names) on save b, in IDS order -> (new bytes, log). All or nothing: ExploreError and
    nothing written when one refuses or a check fails. A feature with nothing to do changes nothing; when none has,
    b itself comes back."""
    if isinstance(ids, str) or not ids or any(not isinstance(i, str) or i not in IDS for i in ids):
        raise ExploreError('failed')
    ids = [i for i in IDS if i in ids]
    try:
        m = _mods()
    except Exception:
        raise ExploreError('failed')
    try:
        gate = _gate(m, b)
    except Exception:
        raise ExploreError('layout')
    if 'waink' in ids and not gate['open']:
        raise ExploreError('locked')
    out, done = b, []
    for fid in ids:
        try:
            new, steps = m.run(fid, out)
        except Exception as e:
            code = str(e)
            raise ExploreError('locked' if code == 'mission_scans' else 'layout' if code == 'layout_changed' else 'failed')
        if not isinstance(new, (bytes, bytearray)):
            raise ExploreError('failed')
        new = bytes(new)
        done.append({'id': fid, 'changed': new != out, 'steps': len(steps or []),
                     'skipped': [x['what'] for x in steps or [] if isinstance(x, dict) and x.get('what') == 'waink_skipped']})
        out = new
    log = {'ids': ids, 'done': done, 'gate': bool(gate['open']), 'bytes': len(out) - len(b)}
    if out == b:
        return b, log
    _verify(m, b, out, ids)
    return out, log
