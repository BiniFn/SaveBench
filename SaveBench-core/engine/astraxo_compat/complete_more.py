# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""What the Completion tab writes beyond Save Garage 1.63.1/1.64.0 for races, race challenges and Bret's target decks
(Trial, 2.1.8, 2026-12-18; a user on Discord: "it doesn't remove/complete the meditation and the deck, and all races";
the owner: "Can't we just fix them ourselves?").

The mechanism is Save Garage's (engine/sgx/activities2.py THE GAME'S RACE RECORDS, by NotHGM): a won race holds the
four results finished / first / second / third for its ContentId in its race pool (CodeSaveBlock ContentPools), and its
best finish as an int in ScriptContentPersistent (list 0924889d). His functions do the pool edits here
(activities2._race_content, _expect_pools, _read_records); the best-finish ints follow his _vc_best. What is new is
data, found in the 665 saves on this PC (read only, 2026-12-18):

RACES: every race has its record now (RACE_POOLS)
  Save Garage knows 25 ContentIds in 4 pools. Game-written saves here hold 41 in 8 pools, all four results each in the
  100% save the game wrote (swaplib SARC0001 and its 11 copies), and session 20261209-212627 SARC0000 (24 races won)
  holds the five new Mud Club ids:
    VC (84f50707)                10, all his           Mud Club (9ec1083f)          8, 5 new
    Animal Crackers (baa70621)    8, all his           Gellhorn stage 1 (bfaffcf7)  5, 1 new
    Gellhorn stage 2 (1f34d7c2)   3, new pool          Gellhorn stage 3 (b787ddc5)  3, new pool
    Boone Speedway (1db1d389)     2, new (his name     Ambrosia (5817eb3f)          2, new (his name
                                     hamletracing)                                     ambrosiaracing)
  10 + 8 + 8 + 5 + 3 + 3 + 2 + 2 = 41, the 41 race rows of the stats (raceswon.<race>). That save's group counters agree:
  VC 9 races (10 ids: its first race writes two, as he found), Mud Club 8, Gellhorn 11 (= 5 + 3 + 3), Boone 2,
  Ambrosia 2, Animal Crackers 8. The pairs there are in no fixed order (the game appends a result the first time it is
  reached), as in his saves.
  THE GATES (the game's own): a pool appears when the game opens that series or stage: VC (617 of 665 saves) and Mud
  Club (443) with their first race, Gellhorn stage 1 (30) with its first race, stage 2 (20) after a few races there,
  stage 3 (12) after stage 2. Boone (656) and Ambrosia (641) have their pools from the start of the game. Boone's
  series entry in the unlock lists (unlock_racing_boone_speedway, 0 only in 76 early saves) is one his races write
  raises with the other series (THE UNLOCK LISTS), so the pool is its gate as for the others. Ambrosia's
  (unlock_racing_ambrosia) he leaves to the story: 0 in 485 saves, 90 of them after the story, 2 in every save that
  raced there; nothing here or in his code raises it, so it is Ambrosia's gate. A series that is not open is never
  written here (his rule: never a pool the game has not made): read() names it 'locked', and the page says why. Neither
  gate is changed by any write of the Prepare, so a second run finds the same gates (settled).

BEST FINISH INTS (RACE_INTS)
  38 keys hold a race result (finished, 1st, 2nd, 3rd, did not finish, failed) in the saves here and never anything
  else. Matched to the races by which saves hold them (their presence follows the race's ContentIds): VC 8 (his 7
  VC_BEST and 19875667, race ba1e9b50, ContentId 6317117338289436623, which he could not place), Mud Club 4 (f3b0fb25
  is its first race ff7f818a: 1st in the three game-written saves where that is the one race won), Gellhorn stage 1 4,
  10 that come with Mud Club and Animal Crackers together and 11 with Gellhorn 1-3, Boone, Ambrosia and Animal
  Crackers together (no save here holds one of those without the others). Each group is written only when every
  series it can belong to is open, and as a won race holds it: 1st, raised from a lower result or added at the end of
  the list. The 100% save the game wrote holds exactly these 37 at 1st; the 38th, 4e240f35 (36 saves, not that one),
  is not matched and is left alone.

RACE CHALLENGE MEDALS (MEDAL_INTS)
  His RACE_MEDAL_INT has 8 of the 13 challenges' medal ints (gold = 3, one below the stats' highestmedal 4). In the
  game-written saves here (golds with the game's own best times) each sits right after the int that holds the stats'
  besttime / bestscore: hamletambienttimetrial (751cc590) 289f2ec7, ambrosiaambienttimetrial (83bc934e) ead62c4b,
  5d16f293 472b6791, hamletbackyardbmx 882791b3 (5f1c728d = mudclubmudovalambienttimetrial, 9caae678 =
  mudclubmxambienttimetrial: joaat-checked). As his: raised to gold only where the game has made the int, never added.
  mountkalagadownhillmtb is not played in any save here: unknown. Gold = 4 in the stats is no longer only inferred:
  those saves hold 4 with real best times.

BRET'S TARGET DECKS (bret_open)
  The game counts finished decks in the Total (what the progress menu reads: his #251, PS5). Where it keeps each deck
  is not in any save here either (4 game-written saves with 1, 1, 3 and 6 decks; nothing else counts them). All of
  them have the story's hunting entry (unlock_flow_story000_hunting, state bit 2) set; 154 saves at 25-100% have it
  set and no deck yet, 210 have it at 0, 38 of those after the story. So the decks are written only when it is set;
  before, the page says to meet Bret in the game first.

Nothing here runs on its own: completion.py calls apply() after his savedit.apply for the same pick, and
explore_trials.py after Whiteshark's activities card. apply() is all or nothing and checks itself (_verify).
"""
import json

import activities2 as a2, featurelib as fl

# ---------------------------------------------------------------------------------------------- race records
# (pool, his pool name or our label, the series as the page names it, ContentIds) in his RACE_CONTENT shape, so his
# _race_content writes them. The first four rows hold his 25 ids and the 6 found here.
GH2, GH3, BOONE, AMB = 0x1f34d7c2, 0xb787ddc5, 0x1db1d389, 0x5817eb3f
RACE_POOLS = (
    (a2.VC_POOL_ID, a2.POOL_NAME[a2.VC_POOL_ID], "Hit 'n' Run VC", a2.VC_CONTENT + a2.VC_SEEN),
    (a2.OFFROAD_POOL_ID, a2.POOL_NAME[a2.OFFROAD_POOL_ID], 'Thrillbilly Mud Club',
     a2.MUD_CONTENT + (2239388264970363519, 4811724570658957761, 10185257648005578806, 14320664996387376458,
                       16784166808144382910)),
    (a2.LC_POOL_ID, a2.POOL_NAME[a2.LC_POOL_ID], 'Animal Crackers', a2.LC_CONTENT),
    (a2.GELLHORN_POOL_ID, a2.POOL_NAME[a2.GELLHORN_POOL_ID], 'Gellhorn Raceway', a2.GELLHORN_CONTENT + (17840055136248928344,)),
    (GH2, '0x1f34d7c2', 'Gellhorn Raceway', (1055918245373025402, 12782810242465819753, 13025858227868371125)),
    (GH3, '0xb787ddc5', 'Gellhorn Raceway', (7835001531331106742, 9575171683640795916, 10369173055453853368)),
    (BOONE, 'hamletracing', 'Boone Speedway', (15138881205248943165, 17791781650385063227)),
    (AMB, 'ambrosiaracing', 'Ambrosia Raceway', (4507775264382761673, 13390334994304345520)),
)
STAGE = {a2.GELLHORN_POOL_ID: 1, GH2: 2, GH3: 3}           # Gellhorn's three pools, opened one after the other
# the series whose pool is there from the start and whose entry in the unlock lists only the story opens (THE GATES)
SERIES_UNLOCK = {AMB: fl.joaat('unlock_racing_ambrosia')}
# best-finish ints: (the pools that must all be open, keys)
RACE_INTS = (
    ((a2.VC_POOL_ID,), a2.VC_BEST + (0x19875667,)),
    ((a2.OFFROAD_POOL_ID,), (0x0e56e76a, 0xdc1902ef, 0x1047b452, 0xf3b0fb25)),
    ((a2.GELLHORN_POOL_ID,), (0xfd177638, 0x857486f0, 0x998aaf1c, 0x6a5650b4)),
    ((a2.OFFROAD_POOL_ID, a2.LC_POOL_ID),
     (0x553e0d01, 0xe19ad6f9, 0xc5ef1fa2, 0xe8c6312b, 0xfd7c8ebc, 0x2cc46d4b, 0x76ead056, 0xb560d7e6, 0xaff8c279, 0xa9118e7d)),
    ((a2.GELLHORN_POOL_ID, GH2, GH3, BOONE, AMB, a2.LC_POOL_ID),
     (0xd72fc000, 0x17a76b0b, 0xcfc91b9c, 0xe20aa69c, 0xeb50d2ab, 0xa2d1c1aa, 0xaf734146, 0xb3206247, 0x0da211e9,
      0x8eb4ffea, 0x50ed987f)),
)
DNF, FAILED = 0xd56f86b2, 0xff6220a6                    # joaat 'dnf' / 'failed' (his names)
RESULTS = (a2.FINISHED, a2.FIRST, a2.SECOND, a2.THIRD, DNF, FAILED)
# the medal ints his RACE_MEDAL_INT has not got (race challenge -> int key); gold is his MEDAL_INT_GOLD
MEDAL_INTS = {0x751cc590: 0x289f2ec7, 0x83bc934e: 0xead62c4b, 0x5d16f293: 0x472b6791, 'hamletbackyardbmx': 0x882791b3}
HUNTING = fl.joaat('unlock_flow_story000_hunting')
K_LIST = (fl.key(0x24d043f2), fl.key(a2.SCRIPT_PERSISTENT), fl.key(0x45a134ec), fl.key(0x0924889d))
K_INT, K_VAL = fl.key(0x6098a50e), fl.key(0xf4e53011)
READ_ERRORS = (fl.FeatureError, KeyError, TypeError, ValueError, IndexError)


class MoreError(fl.FeatureError):
    """verify_failed / layout_changed: nothing written."""


def _ints(t):
    """{key: (value start, value end, value)} of the ScriptContentPersistent int list."""
    arr = fl.walk(t, *K_LIST)[0]
    out = {}
    for x, _ in fl.elements(t, arr):
        k = int(json.loads(t[slice(*fl.member(t, x, K_INT))])['$data'], 16)
        vs, ve = fl.member(t, x, K_VAL)
        out[k] = (vs, ve, int(t[vs:ve]))
    return out


def _unlocks(b):
    """{unlock id: state} of the unlock lists of save b ({} when they can't be read)."""
    try:
        import weaponunlocks
        found, _ = weaponunlocks._lists(fl.Save(b))
    except Exception:                                    # lists in a layout his reader refuses: nothing opens from them
        return {}
    return {u: x[2] for u, x in found.items()}


def gates(b):
    """{pool: open} for the 8 race pools of save b (THE GATES): there, and for Ambrosia also opened in the unlock
    lists. None when ContentPools can't be read."""
    try:
        have = a2._pool_states(fl.Save(b).text(a2.POOLS))
    except READ_ERRORS:
        return None
    states = _unlocks(b)
    return {p: p in have and (p not in SERIES_UNLOCK or bool(states.get(SERIES_UNLOCK[p], 0) & a2.UNLOCKED))
            for p, _, _, _ in RACE_POOLS}


def _want_ints(opened):
    """The best-finish int keys whose series are all open (opened: the open pools)."""
    return [k for pools, keys in RACE_INTS if all(p in opened for p in pools) for k in keys]


def _race_ints(t, keys):
    """(new text, {key: (old or None, new)}): each key as a won race holds it, 1st (a lower result raised, a missing one
    added at the end of the list, as his _vc_best adds VC's)."""
    found = _ints(t)
    moved, edits, new = {}, [], []
    for k in keys:
        if k in found:
            vs, ve, v = found[k]
            if (v & fl.M32) in RESULTS and (v & fl.M32) != a2.FIRST:
                edits.append((vs, ve))
                moved[k] = (v, a2.FIRST)
        else:
            new.append(b'{"$0x6098a50e":{"$data":"0x%08x"},"$0xf4e53011":%d}' % (k, a2.FIRST))
            moved[k] = (None, a2.FIRST)
    for vs, ve in sorted(edits, reverse=True):
        t = t[:vs] + b'%d' % a2.FIRST + t[ve:]
    if new:
        t = a2._append(t, fl.walk(t, *K_LIST)[0], new)
    return t, moved


def _medal_ints(t):
    """(new text, {key: (old, gold)}): MEDAL_INTS the game has made, below gold, raised to gold (his _medal_ints rule)."""
    found = _ints(t)
    moved, edits = {}, []
    for k in MEDAL_INTS.values():
        if k in found and 0 <= found[k][2] < a2.MEDAL_INT_GOLD:
            edits.append(found[k][:2])
            moved[k] = (found[k][2], a2.MEDAL_INT_GOLD)
    for vs, ve in sorted(edits, reverse=True):
        t = t[:vs] + b'%d' % a2.MEDAL_INT_GOLD + t[ve:]
    return t, moved


def _expect_ints(t, moved):
    """The parsed ScriptContentPersistent the int edits must give (worked out on the parsed JSON, apart from the text)."""
    doc = json.loads(t)
    rows = doc['$0x24d043f2'][fl.key(a2.SCRIPT_PERSISTENT)]['$0x45a134ec']['$0x0924889d']
    for r in rows:
        k = int(r['$0x6098a50e']['$data'], 16)
        if k in moved:
            r['$0xf4e53011'] = moved[k][1]
    rows += [{'$0x6098a50e': {'$data': '0x%08x' % k}, '$0xf4e53011': v} for k, (o, v) in moved.items() if o is None]
    return doc


def wants(pick):
    """(races, medals): whether the pick writes the races line and the race challenges at 'full'."""
    act = (pick or {}).get('activities2') or {}
    lines = act.get('lines') or []
    if lines == 'all':
        lines = [x[0] for x in a2.LINES]
    lv = act.get('level', 'full')
    level = lambda k: lv.get(k, 'full') if isinstance(lv, dict) else lv
    return 'races' in lines and level('races') == 'full', 'racechallenges' in lines and level('racechallenges') == 'full'


def label(pool):
    x = next((r for r in RACE_POOLS if r[0] == pool), None)
    return ('%08x' % pool) if not x else x[2] + (' (%d)' % STAGE[pool] if pool in STAGE else '')


def apply(b, pick=None, orig=None, races=None, medals=None):
    """(new bytes, log) of what this module adds for the pick (or for races / medals given), on a save his
    savedit.apply already wrote. orig: the save before any edit of this Prepare, whose gates count (no write of the
    Prepare changes them, THE GATES). b itself and a log of the series left out when there is nothing to add.
    MoreError, nothing written, when a check fails."""
    if races is None or medals is None:
        r, m = wants(pick)
        races, medals = r if races is None else races, m if medals is None else medals
    if not (races or medals):
        return b, []
    s = fl.Save(b)
    log, changed, expect, opened = [], {}, {}, set()
    if races:
        g = gates(orig if orig is not None else b)
        if g is None:                                    # no race pools this save can show: his write stands alone
            races = False
        else:
            opened = {p for p, ok in g.items() if ok}
            t = s.text(a2.POOLS)
            try:
                new, added, _ = a2._race_content(t, [x for x in RACE_POOLS if x[0] in opened], set())
            except READ_ERRORS as e:
                raise MoreError('layout_changed') from e
            if new != t:
                changed[a2.POOLS], expect[a2.POOLS] = new, a2._expect_pools(t, added)
                log.append({'what': 'race_records_more', 'added': {label(p): len(v) for p, v in added.items()},
                            'confidence': 'trial'})
            locked = sorted({label(p) for p, ok in g.items() if not ok})
            if locked:
                log.append({'what': 'race_records_locked', 'series': locked})
    moved = {}
    try:
        t = s.text(a2.SCRIPT_PERSISTENT)
        new = t
        if races:
            new, m1 = _race_ints(new, _want_ints(opened))
            moved.update(m1)
        if medals:
            new, m2 = _medal_ints(new)
            moved.update(m2)
    except READ_ERRORS:                                  # no int list in this save: the records are still written
        t = new = None
        moved = {}
    if new != t:
        changed[a2.SCRIPT_PERSISTENT], expect[a2.SCRIPT_PERSISTENT] = new, _expect_ints(t, moved)
        log.append({'what': 'race_ints_more', 'raised': sum(1 for o, _ in moved.values() if o is not None),
                    'added': sum(1 for o, _ in moved.values() if o is None), 'confidence': 'trial'})
    if not changed:
        return b, [x for x in log if x['what'] == 'race_records_locked']
    for sec, text in changed.items():
        s.set_text(sec, text)
    out = s.build()
    _verify(b, out, expect, opened, moved)
    return out, log


def _verify(b, out, expect, opened, moved):
    """After writing: the same sections in the same order, only the sections meant to change changed, each parses to
    exactly what was expected, every record of every open series is there and every int holds its new value."""
    from . import money as sgmoney
    e1, s1, *_ = sgmoney._load(b)
    e2, s2, *_ = sgmoney._load(out)
    if [e[0] for e in e1] != [e[0] for e in e2]:
        raise MoreError('verify_failed')
    may = {h & fl.M32 for h in expect}
    if any(x != y for e, x, y in zip(e1, s1, s2) if (e[0] & fl.M32) not in may):
        raise MoreError('verify_failed')
    s = fl.Save(out)
    for sec, doc in expect.items():
        if json.loads(s.text(sec)) != doc:
            raise MoreError('verify_failed')
    if opened:
        t = s.text(a2.POOLS)
        now = a2._pool_states(t)
        for pool, _, _, contents in RACE_POOLS:
            if pool in opened:
                pairs = set(a2._pool_pairs(t, now[pool])[0])
                if any((c, u) not in pairs for c in contents for u in a2.PLACES):
                    raise MoreError('verify_failed')
    if moved:
        found = _ints(s.text(a2.SCRIPT_PERSISTENT))
        if any(k not in found or found[k][2] != v for k, (_, v) in moved.items()):
            raise MoreError('verify_failed')


def read(b):
    """For the page: each race pool and how far its records are ({'pool', 'label', 'stage', 'present', 'open', 'known',
    'won', 'contents'}, his _read_records with 'open' and 'stage'), the best-finish ints and Bret's gate. A part this
    save can't show is None."""
    s = fl.Save(b)
    out = {'records': None, 'ints': None, 'bret': bret_open(b)}
    g = gates(b)
    try:
        rr = a2._read_records(s, RACE_POOLS)
        if rr is not None and g is not None:
            out['records'] = [dict(r, stage=STAGE.get(x[0]), open=g[x[0]]) for x, r in zip(RACE_POOLS, rr)]
    except READ_ERRORS:
        pass
    try:
        found = _ints(s.text(a2.SCRIPT_PERSISTENT))
        want = _want_ints({p for p, ok in (g or {}).items() if ok})
        out['ints'] = {'first': sum(1 for k in want if k in found and (found[k][2] & fl.M32) == a2.FIRST), 'of': len(want),
                       'all': sum(len(k) for _, k in RACE_INTS)}
    except READ_ERRORS:
        pass
    return out


def bret_open(b):
    """Whether Bret's target decks can be written: the story's hunting entry (unlock_flow_story000_hunting) has the
    unlocked bit. None when the unlock lists can't be read (then they are not written either)."""
    states = _unlocks(b)
    if not states:
        return None
    return bool(states.get(HUNTING, 0) & a2.UNLOCKED)


def changes(b, races=True, medals=False):
    """How many things apply() would still write on b (races: the records and ints; medals: the medal ints): 0 when
    none or when it can't."""
    try:
        out, log = apply(b, orig=b, races=races, medals=medals)
    except READ_ERRORS:
        return 0
    return sum(1 for x in log if x['what'] != 'race_records_locked') if out != b else 0
