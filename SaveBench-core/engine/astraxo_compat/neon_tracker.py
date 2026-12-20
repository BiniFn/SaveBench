# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# Adapted from Save Garage's engine/garagetracker.py (tracker removal).
"""Unlock tracker removal (Trial, 2026-12-05): lets mod shops / Pay 'n' Spray take cars with an ADVANCED (red) tracker
before Randy's optional mission "¡Dale Mamba!" (task e3d0f7e5) is played.

What the game writes when that mission is done (found by Save Garage, GPL-3.0, NotHGM, release 1.48.0, PS5-tested once
on a Chapter 3 save; confirmed here on 263 distinct saves on the owner's PC, 2026-12-05: unlock 74113c00 = 15 and the
showroom bit 0x40 appear ONLY in saves whose ScriptGameCompletion lists e3d0f7e5):
  * CodeSaveBlocks 6df5d2cf unlock list (UnlockItemHashArray / UnlockItemPackedDataArray): 74113c00 -> 15, 143011d4 |= 2;
  * ScriptAmbientObjective 86572177, list f0bdb803, entry e30a73b2 = 0x7915dfdf: value 4b621302 |= 0x40;
  * ScriptContentPersistent c5c89169, bool list 7e28a2a9: 0x1b81b212 and 0x247feca8 true (appended at the end, in that
    order, when missing). Both are also true in many saves before the mission (harmless); kept because the PS5 test had them.
Written here by our own code (only the facts above were taken), byte for byte in the game's compact JSON: nothing else
in the save changes, and the result is checked (_verify) before it is returned.

States: 'done' (the game recorded the mission: nothing to do), 'unlocked' (every value already in), 'available',
'too_early' (no showroom contact 7915dfdf yet: before Randy is met), 'layout' (not shaped as expected: never written)."""
import json

from . import money

M32 = 0xffffffff
TASK = 0xe3d0f7e5
CODE, SCRIPT, DATA = '$0x7a47cb05', '$0x24d043f2', '$0x45a134ec'
SEC_UNLOCK, SEC_AO, SEC_SCP, SEC_DONE = 0x6df5d2cf, 0x86572177, 0xc5c89169, 0x5299e475
K_IDS, K_STATES = '$0xc17a88eb', '$0xd681b464'          # UnlockItemHashArray, UnlockItemPackedDataArray
UNLOCK_SET = {0x74113c00: 15}
UNLOCK_OR = {0x143011d4: 2}
AO_LIST, AO_ID, AO_VAL, AO_KEY, AO_BIT = '$0xf0bdb803', '$0xe30a73b2', '$0x4b621302', '0x7915dfdf', 0x40
SCP_LIST, SCP_ID, SCP_VAL = '$0x7e28a2a9', '$0x6098a50e', '$0xf4e53011'
SCP_BOOLS = ('0x1b81b212', '0x247feca8')
DONE_LIST, DONE_ID = '$0x7ed0c5af', '$0xea0ddfb4'


class TrackerError(money.SaveError):
    pass


def _k(h):
    return '$0x%08x' % h


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _close(t, i):
    """Index just past the [ or { at t[i] (compact JSON; strings skipped)."""
    depth, q = 0, False
    for j in range(i, len(t)):
        c = t[j]
        if q:
            if c == 0x5c:
                continue
            if c == 0x22 and t[j - 1] != 0x5c:
                q = False
        elif c == 0x22:
            q = True
        elif c in b'[{':
            depth += 1
        elif c in b']}':
            depth -= 1
            if depth == 0:
                return j + 1
    raise TrackerError('layout')


def _list_span(t, key, typed=None):
    """(start, end) of the array value of "key":[ ... ] in t (or, for a typed array, of its "$data"), which must appear
    exactly once."""
    pat = b'"%s":[' % key.encode() if typed is None else b'"%s":{"$content":"%s","$data":[' % (key.encode(), typed.encode())
    if t.count(pat) != 1:
        raise TrackerError('layout')
    a = t.index(pat) + len(pat) - 1
    return a, _close(t, a)


def _sections(b):
    ents, secs, gaps, head, tail = money._load(b)
    idx = {}
    for h in (SEC_UNLOCK, SEC_AO, SEC_SCP, SEC_DONE):
        n = [i for i, e in enumerate(ents) if e[0] == h]
        if len(n) != 1:
            raise TrackerError('layout')
        idx[h] = n[0]
    return ents, secs, gaps, head, tail, idx


def _unlock_doc(t):
    blk = json.loads(t)[CODE][_k(SEC_UNLOCK)]
    ids = [x & M32 for x in blk[K_IDS]['$data']]
    st = blk[K_STATES]['$data']
    if len(ids) != len(st):
        raise TrackerError('layout')
    out = {}
    for k in list(UNLOCK_SET) + list(UNLOCK_OR):
        if ids.count(k) != 1 or not _isint(st[ids.index(k)]):
            raise TrackerError('layout')
        out[k] = (ids.index(k), st[ids.index(k)])
    return out


def _ao_value(t):
    lst = json.loads(t)[SCRIPT][_k(SEC_AO)][DATA].get(AO_LIST)
    if lst is None:
        return None
    hits = [e for e in lst if e[AO_ID]['$data'] == AO_KEY]
    if len(hits) > 1 or (hits and not _isint(hits[0].get(AO_VAL))):
        raise TrackerError('layout')
    return hits[0][AO_VAL] if hits else None


def _bools(t):
    lst = json.loads(t)[SCRIPT][_k(SEC_SCP)][DATA][SCP_LIST]
    names = [x[SCP_ID]['$data'] for x in lst]
    out = {}
    for h in SCP_BOOLS:
        if names.count(h) > 1:
            raise TrackerError('layout')
        out[h] = lst[names.index(h)][SCP_VAL] if h in names else None
        if out[h] is not None and not isinstance(out[h], bool):
            raise TrackerError('layout')
    return out


def _done(t):
    recs = json.loads(t)[SCRIPT][_k(SEC_DONE)][DATA][DONE_LIST]
    for r in recs:
        v = r[DONE_ID]
        h = int(v['$data'], 16) & M32 if isinstance(v, dict) else v & M32
        if h == TASK:
            return True
    return False


def _state(secs, idx):
    try:
        if _done(secs[idx[SEC_DONE]]):
            return 'done', []
        un = _unlock_doc(secs[idx[SEC_UNLOCK]])
        ao = _ao_value(secs[idx[SEC_AO]])
        bl = _bools(secs[idx[SEC_SCP]])
    except (KeyError, ValueError, TypeError, IndexError, AttributeError):
        raise TrackerError('layout')
    if ao is None:
        return 'too_early', ['showroom']
    missing = [('unlock:%08x' % k) for k, v in UNLOCK_SET.items() if un[k][1] != v]
    missing += [('unlock:%08x' % k) for k, bit in UNLOCK_OR.items() if un[k][1] & bit != bit]
    if ao & AO_BIT != AO_BIT:
        missing.append('showroom')
    missing += [('flag:%s' % h[2:]) for h in SCP_BOOLS if bl[h] is not True]
    return ('available' if missing else 'unlocked'), missing


def read(b):
    """{'state': 'available'|'unlocked'|'done'|'too_early'|'layout', 'missing': [...]}"""
    try:
        _, secs, _, _, _, idx = _sections(b)
        st, missing = _state(secs, idx)
    except money.SaveError:
        return {'state': 'layout', 'missing': []}
    return {'state': st, 'missing': missing}


def _edit_unlock(t, un):
    a, z = _list_span(t, K_STATES, 'char_array')
    toks = t[a + 1:z - 1].split(b',')
    log = []
    for k, (pos, old) in un.items():
        new = UNLOCK_SET[k] if k in UNLOCK_SET else old | UNLOCK_OR[k]
        if new != old:
            if toks[pos] != b'%d' % old:
                raise TrackerError('layout')
            toks[pos] = b'%d' % new
            log.append({'part': 'unlock', 'id': '%08x' % k, 'from': old, 'to': new})
    return t[:a + 1] + b','.join(toks) + t[z - 1:], log


def _edit_ao(t):
    a, z = _list_span(t, AO_LIST)
    pat = b'{"%s":{"$data":"%s"},"%s":' % (AO_ID.encode(), AO_KEY.encode(), AO_VAL.encode())
    body = t[a:z]
    if body.count(pat) != 1:
        raise TrackerError('layout')
    va = a + body.index(pat) + len(pat)
    vz = va
    while vz < len(t) and t[vz:vz + 1].isdigit():
        vz += 1
    if vz == va:
        raise TrackerError('layout')
    old = int(t[va:vz])
    if old & AO_BIT == AO_BIT:
        return t, []
    return t[:va] + b'%d' % (old | AO_BIT) + t[vz:], [{'part': 'showroom', 'from': old, 'to': old | AO_BIT}]


def _edit_bools(t):
    a, z = _list_span(t, SCP_LIST)
    log, add = [], []
    for h in SCP_BOOLS:
        pat = b'{"%s":{"$data":"%s"},"%s":' % (SCP_ID.encode(), h.encode(), SCP_VAL.encode())
        body = t[a:z]
        n = body.count(pat)
        if n > 1:
            raise TrackerError('layout')
        if n == 1:
            va = a + body.index(pat) + len(pat)
            if t[va:va + 4] == b'true':
                continue
            if t[va:va + 5] != b'false':
                raise TrackerError('layout')
            t = t[:va] + b'true' + t[va + 5:]
            z -= 1
            log.append({'part': 'flag', 'id': h[2:], 'from': False, 'to': True})
        else:
            add.append(h)
            log.append({'part': 'flag', 'id': h[2:], 'from': None, 'to': True, 'appended': True})
    if add:
        new = b','.join(b'{"%s":{"$data":"%s"},"%s":true}' % (SCP_ID.encode(), h.encode(), SCP_VAL.encode()) for h in add)
        empty = z - a == 2
        t = t[:z - 1] + (b'' if empty else b',') + new + t[z - 1:]
    return t, log


def apply(b):
    """b -> (new bytes, log). Nothing written when the mission is done or the values are already in. Raises
    TrackerError('too_early' | 'layout' | 'verify_failed'), writing nothing."""
    ents, secs, gaps, head, tail, idx = _sections(b)
    state, _ = _state(secs, idx)
    if state in ('done', 'unlocked'):
        return b, []
    if state == 'too_early':
        raise TrackerError('too_early')
    old = list(secs)
    un = _unlock_doc(secs[idx[SEC_UNLOCK]])
    secs[idx[SEC_UNLOCK]], l1 = _edit_unlock(secs[idx[SEC_UNLOCK]], un)
    secs[idx[SEC_AO]], l2 = _edit_ao(secs[idx[SEC_AO]])
    secs[idx[SEC_SCP]], l3 = _edit_bools(secs[idx[SEC_SCP]])
    out = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    _verify(old, out, idx)
    return out, [dict(x, what='tracker') for x in l1 + l2 + l3]


def _verify(old, out, idx):
    """The new save loads; every other section keeps its bytes; the three sections are the old ones (parsed) with
    exactly the planned values; and the state now reads 'unlocked'."""
    try:
        ents2, secs2, _, _, _, idx2 = _sections(out)
        if idx2 != idx or len(secs2) != len(old):
            raise TrackerError('verify_failed')
        for i, (a, c) in enumerate(zip(old, secs2)):
            if i not in (idx[SEC_UNLOCK], idx[SEC_AO], idx[SEC_SCP]) and a != c:
                raise TrackerError('verify_failed')
        exp = json.loads(old[idx[SEC_UNLOCK]])
        blk = exp[CODE][_k(SEC_UNLOCK)]
        ids = [x & M32 for x in blk[K_IDS]['$data']]
        for k, v in UNLOCK_SET.items():
            blk[K_STATES]['$data'][ids.index(k)] = v
        for k, bit in UNLOCK_OR.items():
            blk[K_STATES]['$data'][ids.index(k)] |= bit
        if json.loads(secs2[idx[SEC_UNLOCK]]) != exp:
            raise TrackerError('verify_failed')
        exp = json.loads(old[idx[SEC_AO]])
        for e in exp[SCRIPT][_k(SEC_AO)][DATA][AO_LIST]:
            if e[AO_ID]['$data'] == AO_KEY:
                e[AO_VAL] |= AO_BIT
        if json.loads(secs2[idx[SEC_AO]]) != exp:
            raise TrackerError('verify_failed')
        exp = json.loads(old[idx[SEC_SCP]])
        lst = exp[SCRIPT][_k(SEC_SCP)][DATA][SCP_LIST]
        names = [x[SCP_ID]['$data'] for x in lst]
        for h in SCP_BOOLS:
            if h in names:
                lst[names.index(h)][SCP_VAL] = True
            else:
                lst.append({SCP_ID: {'$data': h}, SCP_VAL: True})
        if json.loads(secs2[idx[SEC_SCP]]) != exp:
            raise TrackerError('verify_failed')
        if _state(secs2, idx2)[0] != 'unlocked':
            raise TrackerError('verify_failed')
    except (KeyError, ValueError, TypeError, IndexError):
        raise TrackerError('verify_failed')
