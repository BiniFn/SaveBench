# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Jason's fursuit in any colours (EXPERIMENTAL, NOT TESTED ON A CONSOLE YET).

WHAT IT WRITES
  Jason's own "Mascot" outfit (outfitdata j-9dc7a0b3: suit 6df7e091, head b6f2da7a, paws ecd49679, feet 37d14207, tail
  918a3c27) as the outfit he has on (the worn record 9d26590d), with a render-cache entry ($0xcabbe057) for each piece.
  An entry holds the palette and three tints of the piece ($0x5ecf9331, $0xc4d75d79, $0xf4fb3dec, $0xab5d2a85), which is
  where the chosen colours go: 1a5e6fbf (ped_tint_garment_vibrant) is a 256-colour palette and a tint is its row.

COLOUR ZONES (the pieces' own colour textures: neither red nor blue is tint 0, red is tint 1, blue is tint 2)
  body 6df7e091: main fur, arms and legs, belly; hands ecd49679: glove fur, palm pads, fingertips;
  feet: foot fur, toe pads, soles; tail: tail fur, tail stripe; head 86d1eaad: crown, muzzle and eyeballs, cheeks and
  neck, face patches and eyelids. That head's eyeballs are one flat patch of its first tint: it has no iris.
  The heads b6f2da7a (Mascot) and c69879c5 (Chase) are painted. They take ONE tint, over the whole head: in the game,
  tints 1 and 2 were tried on them and changed nothing, so those stay 255 (off).
  A saved outfit slot has no field for colours at all, so custom colours live only on the outfit he has on. 'slot' also
  puts the suit, with its head's expression, into a saved outfit slot in the game's own colours (outfiteditor.py).
  NOT IN A SAVE: paint on single places of a painted head (its texture file) and the colour of the long loose fur (the
  game's ped files); no field of the two records holds either.

THE HEAD'S EXPRESSION is the StateName of the head's kit (HEAD_STATES: the head's own states in the game's wardrobe
  table; the last one is the model without ears).

CHASE'S PIECES: only his head c69879c5 can be worn; it showed on Jason on an Xbox and on a PS5. His suit 408405aa, paws
  31e1a092 and tail 7fe398da are refused on every platform ('not_shown'): the suit never showed on an Xbox (tryonpieces NOT
  SHOWN), and on a PS5 none of the three rendered and the game deleted them from the saved outfit when it saved (GitHub
  #297, #706). His colours on the Mascot pieces are the page's Fox preset. The head 86d1eaad has not been seen on a console,
  so it is never a default.

SAFETY (as npcwear.py)
  * an entry goes into an empty second-zone place, or after the last one when there is none, as the working community
    saves have theirs (charlooks CW 'after'). No entry of the save is moved or replaced, but a suit piece's own: there
    only the palette and the tints change. The game's first zone and the separator are never given an entry.
  * his clothes come off (the suit covers all of him) and their worn marks in the wardrobe with them; he keeps them.
  * everything is read back, only the two sections may differ, and the same edit again must change nothing.

EDIT SHAPE (savedit 'fursuit'): {'experimental': True, 'jason': {'parts': {'body': {'rows': [0-255, 0-255, 0-255]},
  'kit': hex | absent, 'head': {'kit': hex, 'state': hex, 'rows': [3], or [1] on a painted head, | None}, ...}, 'slot': hex | absent}}.
  rows None: the game's own colours. The body is always worn; the other parts can be left out. Refused: experimental_off,
  bad_request, not_shown, looks_layout, no_active_outfit, npc_look_on (an NPC look is on), verify_failed; for the slot, outfiteditor's.
"""
import json
import re

import charlooks as L
import equip
import featurelib as fl
import fursuitdata
import money
import npcdress
import player as P

FEATURE = 'fursuit'
WHO = 'jason'
BASE = '44e21c90'
PALETTE = '1a5e6fbf'
LABEL = '3cb9fd4b'                                             # the game's name of the outfit, "Mascot"
ZONED = '86d1eaad'                                             # the head made for tints; the other two are painted
HEADS = ('b6f2da7a', 'c69879c5', ZONED)
KIT = {'body': '6df7e091', 'head': HEADS[0], 'hands': 'ecd49679', 'feet': '37d14207', 'tail': '918a3c27'}
KITS = {**{p: (k,) for p, k in KIT.items()}, 'head': HEADS}
PARTS = ('head', 'hands', 'body', 'feet', 'tail')              # the order the game's own outfit has them in
STATE = {'feet': '1e2f0834'}                                   # the others are BASE
TINTS = {'body': 3, 'head': 3, 'hands': 3, 'feet': 3, 'tail': 2}
NOT_SHOWN = {'body': '408405aa', 'hands': '31e1a092', 'tail': '7fe398da'}      # Chase's, on any platform (CHASE'S PIECES)
# the head's states, in the order the game's table has them
HEAD_STATES = ('44e21c90', '6d70155c', '773228e0', 'c7ed4a55', 'd9e5ee46', '56b0e7de', '4020babe', '910fdc9b', '04400361')
SUIT = frozenset(k for x in KITS.values() for k in x) | frozenset(NOT_SHOWN.values())   # what comes off for the new suit
ENTRIES = fursuitdata.ENTRIES
COLOUR = re.compile(rb'"\$0x5ecf9331":\{"\$data":"0x([0-9a-f]{8})"\},"\$0xc4d75d79":(\d+),"\$0xf4fb3dec":(\d+),"\$0xab5d2a85":(\d+),')
assert set(ENTRIES) == SUIT - set(NOT_SHOWN.values()) and all(len(COLOUR.findall(e)) == 1 for e in ENTRIES.values())


def tints(part, kit):
    """How many tints of a piece colour something: a painted head takes one, over all of it."""
    return 1 if part == 'head' and kit != ZONED else TINTS[part]


def stock(kit):
    """(palette, (tint, tint, tint)) of a suit piece as the game has it."""
    return colour_of(ENTRIES[kit])


def colour_of(entry):
    """(palette, (tint, tint, tint)) of a render-cache entry, or None when it isn't written the game's way."""
    m = COLOUR.findall(entry)
    return (m[0][0].decode(), tuple(int(x) for x in m[0][1:])) if len(m) == 1 else None


def _coloured(entry, colour):
    pal, rows = colour
    new = b'"$0x5ecf9331":{"$data":"0x%s"},"$0xc4d75d79":%d,"$0xf4fb3dec":%d,"$0xab5d2a85":%d,' % ((pal.encode(),) + tuple(rows))
    out, n = COLOUR.subn(lambda _m: new, entry)
    if n != 1:
        raise fl.FeatureError('looks_layout', 'cache')
    return out


def _on(st):
    return bool(st['kits'] and st['kits'][1] is not None and st['cache'] and len(st['cache'][1]) >= L.CACHE_N
                and len(st['ptr']) == 2 and all(v == '%08x' % L.WORN for _, v in st['ptr'].values()))


def _ids(cache):
    return [L._kitid(e) for e in cache]


def read(b):
    """{'on': whether the suit can go on, 'problem': why not, 'parts': {part: {'kit', 'state', 'rows' | None}} worn now}."""
    try:
        st = L.worn_state(fl.Save(b).text(L.LOOKS), WHO)
        ids = _ids(st['cache'][1]) if st['cache'] else []
    except Exception:                                          # the page only says it can't be read
        return {'on': False, 'problem': 'looks_layout', 'parts': {}}
    if not _on(st):
        return {'on': False, 'problem': 'no_active_outfit' if st['kits'] and len(st['ptr']) == 2 else 'looks_layout', 'parts': {}}
    kits = st['kits'][1]
    if npcdress.pieces(WHO, kits):
        return {'on': False, 'problem': 'npc_look_on', 'parts': {}}
    parts = {}
    for k, s in kits:
        part = next((p for p, x in KITS.items() if k in x), None)
        if part is None:
            continue
        c = colour_of(st['cache'][1][ids.index(k)]) if k in ids else None
        rows = list(c[1][:tints(part, k)]) if c and c[0] == PALETTE and c != stock(k) else None
        parts[part] = {'kit': k, 'state': s, 'rows': rows}
    return {'on': True, 'problem': None, 'parts': parts}


def _norm(edit):
    """-> ([(part, kit, state, (palette, tints))] in PARTS order, slot hex or None)"""
    if not isinstance(edit, dict):
        raise fl.FeatureError('bad_request')
    if edit.get('experimental') is not True:
        raise fl.FeatureError('experimental_off')
    c = edit.get(WHO)
    if set(edit) - {'experimental', WHO}:
        raise fl.FeatureError('bad_request')
    if not isinstance(c, dict) or set(c) - {'parts', 'slot'} or not isinstance(c.get('parts'), dict):
        raise fl.FeatureError('bad_request', WHO)
    parts, slot = c['parts'], c.get('slot')
    if 'body' not in parts or set(parts) - set(KIT) or not (slot is None or isinstance(slot, str) and L.HEX.match(slot)):
        raise fl.FeatureError('bad_request', WHO)
    out = []
    for part in PARTS:
        if part not in parts:
            continue
        p = parts[part]
        if not isinstance(p, dict) or set(p) - ({'rows', 'kit', 'state'} if part == 'head' else {'rows', 'kit'}):
            raise fl.FeatureError('bad_request', part)
        kit, state, rows = p.get('kit', KIT[part]), p.get('state', STATE.get(part, BASE)), p.get('rows')
        if kit == NOT_SHOWN.get(part):
            raise fl.FeatureError('not_shown', kit)
        if kit not in KITS[part] or (part == 'head' and state not in HEAD_STATES):
            raise fl.FeatureError('bad_request', part)
        colour = stock(kit)
        if rows is not None:
            if not (isinstance(rows, list) and len(rows) == tints(part, kit)
                    and all(type(x) is int and 0 <= x <= 255 for x in rows)):
                raise fl.FeatureError('bad_request', part)
            colour = (PALETTE, tuple(rows + list(colour[1][len(rows):])))        # the tail has no third zone, a painted head one tint
        out.append((part, kit, state, colour))
    return out, slot


def _cache(old, want):
    """The render cache with an entry for each wanted piece (module docstring, SAFETY)."""
    out, ids = list(old), _ids(old)
    kits = {k for _, k, _, _ in want}
    for i, k in enumerate(ids):                                # the other base's entry, once that piece is off
        if k in SUIT - kits and L.CACHE_A <= i < L.CACHE_A + L.CACHE_B:
            out[i] = L.EMPTY_ENTRY
    for _part, k, _s, colour in want:
        if k in ids:
            for i in (i for i, x in enumerate(ids) if x == k):
                out[i] = _coloured(out[i], colour)
            continue
        e = _coloured(ENTRIES[k], colour)
        hole = next((i for i in range(L.CACHE_A, L.CACHE_A + L.CACHE_B) if out[i] == L.EMPTY_ENTRY), None)
        if hole is None:
            out.append(e)
        else:
            out[hole] = e
    return out


def plan(t, inv, want):
    """(worn_state, new kits, new cache, {item: False} worn marks to clear)"""
    try:
        st = L.worn_state(t, WHO)
    except fl.FeatureError as e:
        raise fl.FeatureError('looks_layout', '%08x' % L.WORN) from e
    if not st['kits'] or st['kits'][1] is None or not st['cache'] or len(st['cache'][1]) < L.CACHE_N or len(st['ptr']) != 2:
        raise fl.FeatureError('looks_layout', '%08x' % L.WORN)
    if not _on(st):
        raise fl.FeatureError('no_active_outfit', WHO)
    kits = st['kits'][1]
    if npcdress.pieces(WHO, kits):
        raise fl.FeatureError('npc_look_on', WHO)
    clothes = [k for k, _ in kits if k in SUIT or npcdress.is_clothes(WHO, k)]
    new = [(k, s) for _, k, s, _ in want] + [x for x in kits if x[0] not in clothes]
    flags = {int(k, 16): False for k in clothes if k not in SUIT}
    if WHO not in equip._wardrobes(inv):
        raise fl.FeatureError('equip_layout')
    return st, new, _cache(st['cache'][1], want), flags


def _slot_edit(slot, want):
    kits = [[k, s] for _, k, s, _ in want]
    return {WHO: {'slots': {slot: {'kits': kits, 'label': LABEL, 'flag': 0, 'allowUnwritten': True}},
                  'acknowledgeUnverified': True}}


def apply(b, edit):
    """-> (bytes, log). The same edit twice does nothing the second time."""
    want, slot = _norm(edit)
    log, b0 = [], b
    if slot:
        import outfiteditor
        b, log = outfiteditor.apply(b, _slot_edit(slot, want))
    s = fl.Save(b)
    try:
        t0, inv0 = s.text(L.LOOKS), s.text(money.SEC_INV)
    except Exception as e:
        raise fl.FeatureError('looks_layout', 'section') from e
    st, new, cache, flags = plan(t0, inv0, want)
    old, oldc = st['kits'][1], st['cache'][1]
    inv, marks = npcdress._flag_rows(inv0, WHO, flags)
    t = t0
    cuts = [(st['kits'][0], L._text(new), new != old), (st['cache'][0], b'[' + b','.join(cache) + b']', cache != oldc)]
    for (x, y), text, differs in sorted(cuts, key=lambda c: -c[0][0]):
        if differs:
            t = t[:x] + text + t[y:]
    if t == t0 and not marks:
        return b, log
    # the read-back: his worn record and cache are the planned ones, and nothing else in the section changed
    try:
        exp, got = json.loads(t0), json.loads(t)
        json.loads(inv)
    except ValueError as e:
        raise fl.FeatureError('verify_failed') from e
    e = next(x for x in exp[fl.CODE][fl.key(L.LOOKS)][L.K_OUTFITS] if x.get('$key') == '0x%08x' % P.OUTFIT_KEY[WHO])
    r = next(x for x in e[L.K_SAVED] if isinstance(x, dict) and x.get('$key') == '0x%08x' % L.WORN)
    r[L.K_KITS] = [{L.K_KIT: {'$data': '0x' + k}, L.K_STATE: {'$data': '0x' + x}} for k, x in new]
    e[L.K_CACHE] = [json.loads(x) for x in cache]
    kept = [x for x in oldc if x != L.EMPTY_ENTRY and L._kitid(x) not in SUIT]
    if exp != got or [x for x in cache if x in kept] != kept or cache[:L.CACHE_A] != [
            c if L._kitid(o) in SUIT else o for o, c in zip(oldc[:L.CACHE_A], cache)]:
        raise fl.FeatureError('verify_failed')
    s.set_text(L.LOOKS, t)
    s.set_text(money.SEC_INV, inv)
    out = s.build()
    s0, s2 = fl.Save(b), fl.Save(out)
    edited = {s0.index(L.LOOKS), s0.index(money.SEC_INV)}
    if len(s0.secs) != len(s2.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s2.secs)) if i not in edited):
        raise fl.FeatureError('verify_failed')
    again = fl.Save(out)
    st2, new2, cache2, flags2 = plan(again.text(L.LOOKS), again.text(money.SEC_INV), want)
    if not new == new2 == st2['kits'][1] or not cache == cache2 == st2['cache'][1] or npcdress._flag_rows(
            again.text(money.SEC_INV), WHO, flags2)[1]:
        raise fl.FeatureError('verify_failed')
    off = [k for k, _ in old if k not in {x for x, _ in new} and k not in SUIT]
    log.append({'what': FEATURE, 'feature': FEATURE, 'step': 'wear', 'character': WHO, 'experimental': True,
                'label': 'Fursuit on (%s): %d pieces, %d in your colours, %d of his clothes off. Experimental, not tested on '
                         'a console yet.' % (P.NAME[WHO], len(want), sum(c != stock(k) for _, k, _, c in want), len(off)),
                'pieces': [k for _, k, _, _ in want], 'off': off, 'flags': len(marks)})
    return (out, log) if out != b0 else (b0, [])
