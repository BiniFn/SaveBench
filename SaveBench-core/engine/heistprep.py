# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Heist prep (Save Garage feature module, shown in the Completion tab's Experiments): a read-only readout of the bank
and airport heist boards, and three experimental writes: the number of cell towers rigged in Hidden Charges (issue #123),
a Story fix, Monty's intel from The Missing Link (issue #13), and Company Property's crates (issue #123).

WHERE IT LIVES (ScriptSaveBlock 24d043f2 / ScriptHeist e9bcf3c7 / 45a134ec)
  HeistUnlockEntrySaveData 13d56f77: [{HeistId 6af8802a, UnlockId 7f8ac802}], both as {"$data":"0x%08x"}. An empty list
  is written as one {0, 0} record. ActiveHeistEntrySaveData a68c48d1: [{Id e30a73b2}], the heist under way ({0} when
  none). 0be2a3c2: one more {Id} list, never read or written here.
  HeistIds: heists_bank cab3254f, heists_airport cd6c768e (joaat of the board file names). UnlockId 4367d27f
  ('complete') is written under a heist when its finale is done.

WHERE THE MEANINGS COME FROM (game data, story000_script.rpf parseddata_story000_final.rpf heists_bank.zmt and
heists_airport.zmt, read 7 Dec 2026)
  Each board lists its unlocks (64-bit ids, in a fixed order) and the same unlocks as 32-bit joaat values in the file's
  hash table, in the same order, which gives the save's UnlockIds. The board's plan items say which unlocks each needs
  and whether the item is required; the finale names the unlocks it waits for.
  Bank (17 unlocks): plan items 7835c38e (required), the cell towers 57837023 / 69d514c6 / 7bac3874 (required, one
  item with three levels: "at least one cell tower"), 82a7d7b1 and f452267f (optional); the finale waits for 18b477ff
  and 52635a90. Airport (9 unlocks): 6fcbf3cf, 5aeb2b8c, fea3d954 (required), 38892a36 (optional); the finale waits for
  4b58f3fb and 4da1b2a6. The board's text labels don't resolve in the game text we have, so steps are shown by their
  place on the board.

THE CELL TOWERS (#123)
  Each tower rigged in Hidden Charges is one unlock, written twice: {0, X} and {cab3254f, X}. The towers are the only
  unlocks the game also writes under HeistId 0. Game-written saves hold every subset of one, two and three of them
  ({7bac3874}, {57837023}, {57837023, 69d514c6}, {69d514c6, 7bac3874}, all three), so the game reads the number of
  towers, not which ones. The finale's lines say so too ("One cell tower down", "Two cell towers down", "Three cell
  towers down, cops responding").
  The game writes the pairs right after the bank's setup unlocks and before 52635a90; sometimes as {0,X},{B,X} pairs,
  sometimes both {0,..} records first. Here each tower added is one {0,X},{cab3254f,X} pair, inserted right after the
  last tower record already there, the save's own key order and hex style kept.

WHEN THE TOWER WRITE IS OFFERED ('towers': 'canRaise')
  The bank heist is the active heist (a68c48d1 holds cab3254f), its 'complete' unlock isn't there, and one or two
  towers are recorded (Hidden Charges is played: it needs at least one). Any other state is refused (towers_not_now,
  with the reason as detail). The Company Property charge unlocks (8cafa4ca, a36b473f, e16f897c) are not changed by it: the
  saves show them as flags written in the same mission as 7835c38e, in combinations ({8cafa4ca}, {8cafa4ca, a36b473f},
  {e16f897c}) that don't pin a count, and the charges are spent once Hidden Charges is over.

THE COMPANY PROPERTY CRATES (1.69.0, #123: Joori's finding; 'crates')
  A player who lost crates in Company Property gets 8cafa4ca without a36b473f. Joori's vault stayed at 29 to 39 s with no
  chime over 40 clean hooks, with Monty's intel and three towers recorded; the one bank unlock a save with every crate
  had and his lacked was a36b473f. With it added the chime played and the vault gave 55 s (VODKA, on his second try from
  the checkpoint; one player). Revelowy has the same short vault on a PS5 Pro (38 s, intel recorded, a crate lost).
  172 decrypted save files here that are past the mission, 23 Dec 2026 (many are copies of the same playthroughs):
  165 hold {a36b473f, 8cafa4ca}, 4 hold 8cafa4ca alone, 3 hold e16f897c alone (another outcome, left alone). a36b473f
  is always the record right after 7835c38e and never under HeistId 0, with one, two and three towers. The write puts one
  {cab3254f, a36b473f} record there.
  Offered while the bank heist is the active one, before its finale, with 7835c38e and 8cafa4ca recorded and neither
  a36b473f nor e16f897c. Otherwise crates_not_now with the reason (has_crates, heist_done, not_active, no_company,
  other_outcome, out_of_step). NOT TESTED on a PS5 or an Xbox.

WHAT IT WRITES: the ScriptHeist section only. The read-back checks that the list is the old one with exactly the new
pairs inserted, that every byte outside the list is unchanged, and that every other section is unchanged.

MONTY'S INTEL (#13, patriktokos' finding, checked 8 Dec 2026)
  The Missing Link's unlocks are one block, f452267f, d27a069b, fa0ce8b8, 18b477ff: together and in that order in every
  save, also in the playthrough that played Safe Word after it, and none of them in a save with every other prep
  mission but The Missing Link and Hidden Charges done. fa0ce8b8 is the one that depends on how the interrogation went:
  * It is in every game-written save past The Missing Link we have (28 distinct files, 9 playthroughs; 3 more files
    edited by other tools have it too), always right after d27a069b, and missing in two: a 30 Nov upload (DECRYPTED.zip,
    The Cartel Heist done) and patriktokos' (PS5, Monty died before giving anything up). Both are otherwise the same list
    in the same order.
  * Across every section of the save, fa0ce8b8 is the only value that all of those saves have and that the no-intel
    save and every save from before The Missing Link lack. Mission stats can't tell: The Missing Link's are time, medal
    1 and challenge bits 0 in all of them.
  * The board (heists_bank.zmt) lists it as its 11th unlock (64-bit 4110d858d709a89c) and no plan item, board pin or
    finale requirement names it, so nothing on the board waits for it: The Cartel Heist's script reads it.
  * The Cartel Heist's lines branch on Monty: "Rookie, lock boxes. Diamonds and bearer bonds." with his intel, and "Okay,
    it's hit and hope on these boxes since we didn't get shit from Monterossa." / "...someone fed our source to a gator."
    without it. The vault time isn't in the data; on a PS5 it did change (see RISK).
  * Order: the game reads these lists by membership (the same unlocks appear in different orders across playthroughs,
    e.g. 82a7d7b1 before or after The Missing Link's four, the towers in any order), so the place doesn't decide it. The
    fix still writes it where the game does, right after d27a069b, as one {cab3254f, fa0ce8b8} record (never under
    HeistId 0: the game doesn't write it there).

WHEN MONTY'S INTEL IS OFFERED ('intel': 'canAdd')
  The bank heist is the active heist, its 'complete' unlock isn't there, The Missing Link's d27a069b is recorded and
  fa0ce8b8 isn't. Otherwise intel_not_now with the reason (has_intel, heist_done, not_active, no_missing_link,
  out_of_step: a {0, fa0ce8b8} record the game never writes). A save that already has it is left as it is.

RISK: experimental. PS5 round-trip confirmed (patriktokos, GitHub #13, PS5 system software 14.40, game 1.003.001):
a save with the fa0ce8b8 record added loaded and the mission completed, so the single story-record edit survives the
send-back and loads in game on 14.40. The same run gave the chime and 55 s in the vault, against 34 to 38 s and no
chime before the record was added (one player; the game was also updated to 1.003.001 between the two runs). Still
experimental: neither edit has a result from an Xbox. Three towers added this way: the timer after the blast started
at 10:48 on a PS5 Pro against about 10 minutes before (Revelowy, #123, 23 Dec 2026), as on VODKA (Joori: 10:48, "3
towers down", against 9:59 with two).
"""
import json

import featurelib as fl

FEATURE = 'heistPrep'
SEC = 0xe9bcf3c7                                   # ScriptHeist
SCRIPT, INNER = '$0x24d043f2', '$0x45a134ec'
K_UNLOCKS = '$0x13d56f77'                          # HeistUnlockEntrySaveData
K_ACTIVE = '$0xa68c48d1'                           # ActiveHeistEntrySaveData
K_HEIST, K_UNLOCK = '$0x6af8802a', '$0x7f8ac802'   # HeistId, UnlockId
K_ID = '$0xe30a73b2'
BANK, AIRPORT = 0xcab3254f, 0xcd6c768e
COMPLETE = 0x4367d27f
TOWERS = (0x57837023, 0x69d514c6, 0x7bac3874)       # the board's level order; any one counts as one tower
CHARGES = (0x8cafa4ca, 0xa36b473f, 0xe16f897c)      # Company Property's outcome (see above)
PLAN1, SOME_CRATES, ALL_CRATES, OTHER_CRATES = 0x7835c38e, 0x8cafa4ca, 0xa36b473f, 0xe16f897c    # THE COMPANY PROPERTY CRATES
MISSING_LINK, INTEL = 0xd27a069b, 0xfa0ce8b8         # The Missing Link's unlock, and Monty's intel right after it

# (key, unlock, required) in board order; 'towers' is the three-level item
HEISTS = [
    {'key': 'bank', 'id': BANK, 'name': 'The Cartel Heist (bank)',
     'steps': [('plan1', 0x7835c38e, True), ('towers', None, True), ('plan3', 0x82a7d7b1, False), ('plan4', 0xf452267f, False)],
     'finale': (0x18b477ff, 0x52635a90),
     'all': (0x7835c38e, 0x57837023, 0x69d514c6, 0x7bac3874, 0x82a7d7b1, 0x730dab74, 0xf452267f, 0x18b477ff, 0x9005659c,
             0xd27a069b, 0xfa0ce8b8, 0x8cafa4ca, 0xa36b473f, 0xe16f897c, 0x52635a90, 0x946f6da1, 0x3ca70c7d)},
    {'key': 'airport', 'id': AIRPORT, 'name': 'The airport heist',
     'steps': [('plan1', 0x6fcbf3cf, True), ('plan2', 0x5aeb2b8c, True), ('plan3', 0xfea3d954, True), ('plan4', 0x38892a36, False)],
     'finale': (0x4b58f3fb, 0x4da1b2a6),
     'all': (0x6fcbf3cf, 0x4b58f3fb, 0x4da1b2a6, 0x5aeb2b8c, 0xfea3d954, 0x38892a36, 0xa26d8f2a, 0x2ba56e04, 0x958f8412)},
]


def _id(t, vs):
    """The int of a {"$data":"0x%08x"} value at vs."""
    m = fl.members(t, vs)
    if [k for k, _, _ in m] != ['$data']:
        raise fl.FeatureError('layout_changed')
    tok = t[m[0][1]:m[0][2]]
    if len(tok) != 12 or tok[:3] != b'"0x' or tok[-1:] != b'"':
        raise fl.FeatureError('layout_changed')
    try:
        return int(tok[3:-1], 16)
    except ValueError:
        raise fl.FeatureError('layout_changed') from None


def _records(t):
    """(list start, [(heist, unlock, (start, end), [keys])], [active heist ids])."""
    inner_s, _ = fl.walk(t, SCRIPT, fl.key(SEC), INNER)
    lst, _ = fl.member(t, inner_s, K_UNLOCKS)
    recs = []
    for s, e in fl.elements(t, lst):
        m = fl.members(t, s)
        keys = [k for k, _, _ in m]
        if sorted(keys) != sorted((K_HEIST, K_UNLOCK)):
            raise fl.FeatureError('layout_changed')
        v = {k: _id(t, vs) for k, vs, _ in m}
        recs.append((v[K_HEIST], v[K_UNLOCK], (s, e), keys))
    act_s, _ = fl.member(t, inner_s, K_ACTIVE)
    active = []
    for s, e in fl.elements(t, act_s):
        m = fl.members(t, s)
        if [k for k, _, _ in m] != [K_ID]:
            raise fl.FeatureError('layout_changed')
        active.append(_id(t, m[0][1]))
    return lst, recs, active


def _towers(recs):
    """The towers recorded: ids with both their {0,X} and {bank,X} records."""
    have = {(h, u) for h, u, _, _ in recs}
    return [x for x in TOWERS if (0, x) in have and (BANK, x) in have]


def _tower_state(recs, active):
    """(can raise, reason) for the tower write (see WHEN THE TOWER WRITE IS OFFERED)."""
    have = {(h, u) for h, u, _, _ in recs}
    n = len(_towers(recs))
    lone = [x for x in TOWERS if ((0, x) in have) != ((BANK, x) in have)]
    if lone:
        return False, 'out_of_step'
    if (BANK, COMPLETE) in have:
        return False, 'heist_done'
    if BANK not in active:
        return False, 'not_active'
    if n == 0:
        return False, 'no_towers'
    if n >= len(TOWERS):
        return False, 'all_towers'
    return True, None


def _intel_state(recs, active):
    """(can add, reason) for Monty's intel (see WHEN MONTY'S INTEL IS OFFERED)."""
    have = {(h, u) for h, u, _, _ in recs}
    if (0, INTEL) in have:
        return False, 'out_of_step'
    if (BANK, INTEL) in have:
        return False, 'has_intel'
    if (BANK, COMPLETE) in have:
        return False, 'heist_done'
    if BANK not in active:
        return False, 'not_active'
    if (BANK, MISSING_LINK) not in have:
        return False, 'no_missing_link'
    return True, None


def _crates_state(recs, active):
    """(can add, reason) for Company Property's a36b473f (see THE COMPANY PROPERTY CRATES)."""
    have = {(h, u) for h, u, _, _ in recs}
    if (0, ALL_CRATES) in have:
        return False, 'out_of_step'
    if (BANK, ALL_CRATES) in have:
        return False, 'has_crates'
    if (BANK, COMPLETE) in have:
        return False, 'heist_done'
    if BANK not in active:
        return False, 'not_active'
    if (BANK, OTHER_CRATES) in have:
        return False, 'other_outcome'
    if (BANK, PLAN1) not in have or (BANK, SOME_CRATES) not in have:
        return False, 'no_company'
    return True, None


def read(b):
    """The heist boards of this save (GET /api/completion's 'heistPrep'). For each heist: 'state' (not_started, started,
    active, done), each board step with 'required' and 'done', 'finaleReady', and for the bank the towers. 'towers'
    says whether the tower write is offered ('canRaise', else 'why'); 'intel' whether Monty's intel is recorded ('have')
    and whether the Story fix is offered ('canAdd', else 'why'); 'crates' the same for Company Property's a36b473f."""
    try:
        t = fl.Save(b).text(SEC)
        _, recs, active = _records(t)
    except (fl.money.SaveError, ValueError, KeyError, IndexError):
        return {'feature': FEATURE, 'heists': [], 'problem': 'layout_changed', 'risk': 'experimental'}
    have = {(h, u) for h, u, _, _ in recs}
    towers = _towers(recs)
    out = []
    for H in HEISTS:
        hid = H['id']
        mine = [u for h, u, _, _ in recs if h == hid]
        done = (hid, COMPLETE) in have
        state = 'done' if done else 'active' if hid in active else 'started' if mine else 'not_started'
        steps = []
        n = 0
        for key, unlock, req in H['steps']:
            n += 1
            if key == 'towers':
                steps.append({'key': key, 'n': n, 'required': req, 'done': bool(towers) or done, 'count': len(towers), 'of': len(TOWERS)})
            else:
                steps.append({'key': key, 'n': n, 'required': req, 'done': (hid, unlock) in have, 'unlock': fl.hexid(unlock)})
        known = set(H['all']) | {COMPLETE}
        out.append({'key': H['key'], 'name': H['name'], 'state': state, 'steps': steps,
                    'finaleReady': all((hid, u) in have for u in H['finale']),
                    'unlocks': len(set(mine) - {COMPLETE}), 'unlocksKnown': len(H['all']),
                    'unknownUnlocks': [fl.hexid(u) for u in dict.fromkeys(mine) if u not in known]})
    can, why = _tower_state(recs, active)
    ican, iwhy = _intel_state(recs, active)
    ccan, cwhy = _crates_state(recs, active)
    return {'feature': FEATURE, 'heists': out, 'risk': 'experimental',
            'towers': {'count': len(towers), 'of': len(TOWERS), 'ids': [fl.hexid(x) for x in towers], 'canRaise': can, 'why': why},
            'intel': {'have': (BANK, INTEL) in have, 'canAdd': ican, 'why': iwhy},
            'crates': {'have': (BANK, ALL_CRATES) in have, 'canAdd': ccan, 'why': cwhy},
            'charges': [fl.hexid(x) for x in CHARGES if (BANK, x) in have]}


def _rec(keys, heist, unlock):
    vals = {K_HEIST: heist, K_UNLOCK: unlock}
    return b'{' + b','.join(b'"%s":{"$data":"0x%08x"}' % (k.encode(), vals[k]) for k in keys) + b'}'


def apply(b, choice):
    """choice: {'towers': 2 | 3, 'intel': true, 'crates': true}, any of them. -> (new bytes, log). 'towers' adds tower
    pairs until that many towers are recorded; 'intel' adds Monty's intel (the Story fix); 'crates' adds Company
    Property's a36b473f. A save that already has what is asked for is left as it is (no change, no log), so a second run
    changes nothing. Refusals: bad_request, towers_not_now / intel_not_now / crates_not_now (detail: why),
    layout_changed, verify_failed."""
    if not isinstance(choice, dict) or set(choice) - {'towers', 'intel', 'crates'}:
        raise fl.FeatureError('bad_request')
    intel, crates = choice.get('intel'), choice.get('crates')
    if any(x is not None and not isinstance(x, bool) for x in (intel, crates)):
        raise fl.FeatureError('bad_request')
    log = []
    if intel:
        b, log = _add_intel(b)
    if crates:
        b, clog = _add_crates(b)
        log = log + clog
    b, tlog = _raise_towers(b, choice.get('towers'))
    return b, log + tlog


def _raise_towers(b, want):
    if want is None:
        return b, []
    if isinstance(want, bool) or not isinstance(want, int) or not 1 <= want <= len(TOWERS):
        raise fl.FeatureError('bad_request')
    s = fl.Save(b)
    before = s.text(SEC)
    lst, recs, active = _records(before)
    have = _towers(recs)
    if want <= len(have):
        return b, []
    can, why = _tower_state(recs, active)
    if not can:
        raise fl.FeatureError('towers_not_now', detail=why)
    orders = {tuple(r[3]) for r in recs}
    if len(orders) != 1:
        raise fl.FeatureError('layout_changed')
    keys = list(orders.pop())
    # the new records, right after the last tower record already there
    last = max(i for i, r in enumerate(recs) if r[1] in TOWERS)
    add = [x for x in TOWERS if x not in have][:want - len(have)]
    new = b''.join(b',' + _rec(keys, 0, x) + b',' + _rec(keys, BANK, x) for x in add)
    at = recs[last][2][1]
    t = before[:at] + new + before[at:]
    # read back
    lst2, recs2, active2 = _records(t)
    want_recs = [(h, u) for h, u, _, _ in recs[:last + 1]] + [p for x in add for p in ((0, x), (BANK, x))] \
        + [(h, u) for h, u, _, _ in recs[last + 1:]]
    if [(h, u) for h, u, _, _ in recs2] != want_recs or active2 != active or len(_towers(recs2)) != len(have) + len(add):
        raise fl.FeatureError('verify_failed')
    if any(tuple(r[3]) != tuple(keys) for r in recs2):
        raise fl.FeatureError('verify_failed')
    if before[:at] != t[:at] or before[at:] != t[at + len(new):]:
        raise fl.FeatureError('verify_failed')
    d0, d1 = json.loads(before), json.loads(t)
    d0[SCRIPT][fl.key(SEC)][INNER].pop(K_UNLOCKS), d1[SCRIPT][fl.key(SEC)][INNER].pop(K_UNLOCKS)
    if d0 != d1:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    _others_unchanged(b, out, SEC, t)
    return out, [{'what': 'heist_towers', 'label': 'Cell towers rigged (The Cartel Heist)', 'from': len(have),
                  'to': len(have) + len(add), 'added': [fl.hexid(x) for x in add]}]


def _add_intel(b):
    """Monty's intel: one {cab3254f, fa0ce8b8} record right after The Missing Link's {cab3254f, d27a069b}."""
    return _add_after(b, MISSING_LINK, INTEL, _intel_state, 'has_intel', 'intel_not_now', 'heist_intel',
                      "Monty's intel (The Cartel Heist)")


def _add_crates(b):
    """Company Property's crates: one {cab3254f, a36b473f} record right after {cab3254f, 7835c38e}."""
    return _add_after(b, PLAN1, ALL_CRATES, _crates_state, 'has_crates', 'crates_not_now', 'heist_crates',
                      'Company Property crates (The Cartel Heist)')


def _add_after(b, prev, unlock, state, has, refuse, what, label):
    """One {bank, unlock} record right after {bank, prev}, the save's own key order kept, when state() allows it. Read
    back like the tower write."""
    s = fl.Save(b)
    before = s.text(SEC)
    lst, recs, active = _records(before)
    can, why = state(recs, active)
    if why == has:
        return b, []
    if not can:
        raise fl.FeatureError(refuse, detail=why)
    orders = {tuple(r[3]) for r in recs}
    if len(orders) != 1:
        raise fl.FeatureError('layout_changed')
    keys = list(orders.pop())
    after = [i for i, r in enumerate(recs) if (r[0], r[1]) == (BANK, prev)]
    if len(after) != 1:
        raise fl.FeatureError('layout_changed')
    i = after[0]
    new = b',' + _rec(keys, BANK, unlock)
    at = recs[i][2][1]
    t = before[:at] + new + before[at:]
    # read back
    lst2, recs2, active2 = _records(t)
    want_recs = [(h, u) for h, u, _, _ in recs[:i + 1]] + [(BANK, unlock)] + [(h, u) for h, u, _, _ in recs[i + 1:]]
    if [(h, u) for h, u, _, _ in recs2] != want_recs or active2 != active or lst2 != lst:
        raise fl.FeatureError('verify_failed')
    if any(tuple(r[3]) != tuple(keys) for r in recs2) or state(recs2, active2) != (False, has):
        raise fl.FeatureError('verify_failed')
    if before[:at] != t[:at] or before[at:] != t[at + len(new):]:
        raise fl.FeatureError('verify_failed')
    d0, d1 = json.loads(before), json.loads(t)
    d0[SCRIPT][fl.key(SEC)][INNER].pop(K_UNLOCKS), d1[SCRIPT][fl.key(SEC)][INNER].pop(K_UNLOCKS)
    if d0 != d1:
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t)
    out = s.build()
    _others_unchanged(b, out, SEC, t)
    return out, [{'what': what, 'label': label, 'from': 'missing', 'to': 'recorded', 'added': [fl.hexid(unlock)]}]


def _others_unchanged(b, out, sec, t):
    """Every section but sec is byte for byte the original, and sec is t."""
    orig, s2 = fl.Save(b), fl.Save(out)
    if [e[0] for e in s2.ents] != [e[0] for e in orig.ents] or len(s2.secs) != len(orig.secs):
        raise fl.FeatureError('verify_failed')
    idx = orig.index(sec)
    for i, (x, y) in enumerate(zip(orig.secs, s2.secs)):
        if (y != t) if i == idx else (x != y):
            raise fl.FeatureError('verify_failed')
