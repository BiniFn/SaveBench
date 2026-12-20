# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""The barber's beards as the game wears them (1.2.7, Trial; package "barber"). Save Garage's Barber (engine/sgx164/barber.py,
1.61.0, by NotHGM, GPL-3.0, unchanged) offers a bought beard only when it knows the look piece the game wears for it
(BEARD_WORN: 6 of the 42 the barbers sell). The game's own saves on this PC show ten more, read only on 2026-12-16
(scratchpad kept/order.py, beards.py, twobeards.py; 383 saves with a beard row): each one is ONE inventory row at the facial
hair slot 1eeeb258 with the SHOP's item id, and in the look records other kits, state 44e21c90 (BASE), side by side and in
the same order in every record that holds them:
  one piece   Royale 33f2e31e -> 54c2f03c, Heavy Growth 195a26f5 -> eac6dd23, Chevron Mustache 673142a6 -> ca49803a,
              Short Stubble 35c8dfd6 -> 29cc4614, Garibaldi 6f655a02 -> bb2786a7
  several     Pencil Mustache & Chin Apron d09f1c74 -> 9ce0fb76, b41b2c39; Half Horseshoe Mustache 078c943a -> 5bb615ac,
              7bf39ba2; Half Horseshoe & Chin Patch 96ca28cb -> 5bb615ac, 083f6dc5, 7bf39ba2; Friendly Mutton Chops
              8c5b9dda -> e8e55d0e, 5bb615ac, dcaad31f; Designer Stubble b0af6339 -> ec4bd2de, cb7030aa
Each several-piece beard was seen in one game only (one player's saves: Pencil Mustache & Chin Apron in 2 saves, Half
Horseshoe Mustache 5, Half Horseshoe & Chin Patch 6, Friendly Mutton Chops 4, Designer Stubble 2), so their order is that
game's. Three more are stubbles the story gives him too (STUBBLES: 5 O'Clock Shadow 8806044f wears 1f9f4954, Untrimmed
Growth b90973e9 wears 6bfbdc1a, Shaped Stubble aa57d686 wears 8580b9d6): the Barber offers those kits as story beards
(kits only, no row), and the game's barber writes its row with them (like_game: 4, 1 and 1 purchases), so they are
offered as the barber's too; a story kit reads by the barber's name only where his row is that barber's.

A BEARD COLOUR ON A LOOK THAT HOLDS ONLY ITS FOUR SHADES (the Barber swaps the four and writes no item kit): in all 4 such
purchases on this PC the game wrote the colour's item kit too, before its four shades, so apply() puts it there.

DRAWING DATA: none. No save on this PC holds a render-cache entry ($0xcabbe057) or any other copy of these 14 pieces; each
id is found only in the look records (scratchpad lucia/barber/cache_probe.py and anywhere.py, every save with a beard row).
The game writes no cache entry for the player's own kits (charlooks.py THE PLAYER'S OWN FACIAL HAIR), so they are written
without one, as the game does.

THE FAULT THIS FIXES (two beards at once): the Barber didn't know the further pieces as beards, so on a save with Heavy
Growth, Friendly Mutton Chops, Half Horseshoe & Chin Patch or Pencil Mustache & Chin Apron, another beard went on and the
old pieces stayed in every look. Now every piece is one of Jason's beard kits (BB.BEARD_KITS, charlooks._BEARD), so a new
beard takes them out with the old one (the Barber's DOUBLED: the first beard kit of a look is swapped, the others come out),
Beard reset and Character looks treat them as his facial hair, and the body sliders stay before them (CL.GROOM_FIRST).

WHAT THIS MODULE ADDS (extend, once): the thirteen beards to the Barber's offer (in the shop's order, before the story beards),
BY_ID, BEARD_WORN (the first piece) and NAMES; then barber_more.extend, and the kits a barber beard wears are not offered
again as a "more" beard. apply(): after the Barber's write, the further pieces of a several-piece beard go right after
the first in each look record the Barber changed (own write, own check: the section parses to the Barber's with exactly
those kits, every other section byte for byte, and the save reads back with that beard). read(): a several-piece beard
is named by its whole set (5bb615ac is the first piece of two of them), and such a set is no "two beards" (doubled,
beardStuck). Not tested on a PS5: a Trial."""
import threading

import barberdata as BD
import featurelib as fl

WHO = 'jason'
# shop id -> the kits the game wears for it, in its order (module docstring)
WORN = {
    '33f2e31e': ('54c2f03c',), '195a26f5': ('eac6dd23',), '673142a6': ('ca49803a',), '35c8dfd6': ('29cc4614',),
    '6f655a02': ('bb2786a7',),
    'd09f1c74': ('9ce0fb76', 'b41b2c39'),                    # seen in one game only (2 saves)
    '078c943a': ('5bb615ac', '7bf39ba2'),                    # seen in one game only (5 saves)
    '96ca28cb': ('5bb615ac', '083f6dc5', '7bf39ba2'),        # seen in one game only (6 saves)
    '8c5b9dda': ('e8e55d0e', '5bb615ac', 'dcaad31f'),        # seen in one game only (4 saves)
    'b0af6339': ('ec4bd2de', 'cb7030aa'),                    # seen in one game only (2 saves)
}
# the barber's stubbles that are story kits too (module docstring): offered as the barber's, named so only with his row
STUBBLES = {'8806044f': ('1f9f4954',), 'b90973e9': ('6bfbdc1a',), 'aa57d686': ('8580b9d6',)}
WORN.update(STUBBLES)
STORY_KITS = frozenset(v[0] for v in STUBBLES.values())
PIECES = frozenset(k for v in WORN.values() for k in v)
# the longest set first, so a look with 5bb615ac, 083f6dc5, 7bf39ba2 reads as Half Horseshoe & Chin Patch
_BY_LENGTH = sorted(WORN.items(), key=lambda x: (-len(x[1]), x[0]))
# Game8's pictures (engine/rims/hair.json 'extra', shown "via Game8.co" as every hair picture): shop id -> picture key; Royale,
# Heavy Growth, Garibaldi and Half Horseshoe & Chin Patch have none (a plain tile)
PICS = {'673142a6': '538c862b', '35c8dfd6': '6da83422', 'd09f1c74': '0f5fc45b', 'b0af6339': 'facbee1a',
        '078c943a': '345512c5', '8c5b9dda': 'eb8d9daa', '8806044f': '31820423', 'aa57d686': 'b60468b4'}

_ONCE = threading.Lock()


def _i(x):
    return int(x, 16)


def extend(BB, CL, more=None):
    """Adds the beards to Save Garage's Barber (BB, engine/sgx164/barber.py) and its look code (CL, charlooks.py), once
    and thread-safe; then more.extend(BB) (barber_more.py), whose beards a barber beard wears are taken out again."""
    with _ONCE:
        if getattr(BB, '_shop_beards', False):
            return
        names = dict(BD.BEARDS)
        new = {_i(k) for k in PIECES}
        BB.BEARD_KITS = frozenset(BB.BEARD_KITS | new)
        CL._BEARD = CL._BEARD | new
        offer = BB.OFFER[WHO]['beard']
        for shop, kits in WORN.items():
            BB.BEARD_WORN[shop] = kits[0]
            o = {'id': shop, 'name': names[shop], 'source': 'barber', 'row': True, 'model': shop, 'wears': kits[0],
                 'pieces': list(kits)}
            if len(kits) > 1:                          # seen in one game only (WORN): the page says "not tested" (join-127 review)
                o['tested'] = False
            BB.BY_ID[WHO]['beard'][shop] = o
            offer.append(o)
            if shop not in STUBBLES and sum(1 for v in WORN.values() if v[0] == kits[0]) == 1:
                BB.NAMES[kits[0]] = names[shop]          # a story stubble keeps its story name (read: by the row)
        # 5bb615ac starts two sets: the shorter one's name, read() names the set a look holds
        BB.NAMES['5bb615ac'] = names['078c943a']
        order = {i: n for n, (i, _) in enumerate(BD.BEARDS)}
        shop = sorted((o for o in offer if o['source'] == 'barber'), key=lambda o: order[o['id']])
        offer[:] = shop + [o for o in offer if o['source'] != 'barber']
        if more is not None:
            more.extend(BB)
            worn = {k for o in offer if o['source'] == 'barber' for k in o.get('pieces') or [o['wears']]}
            gone = [o for o in offer if o['source'] == 'more' and o['id'] in worn]
            offer[:] = [o for o in offer if o not in gone]
            for o in gone:
                BB.BY_ID[WHO]['beard'].pop(o['id'], None)
        BB._shop_beards = True


# ---------------------------------------------------------------- reading
def worn_set(r, row=None):
    """(shop id, its kits) of the barber beard a look record (BB._records) wears, else None: the one whose row the character
    has (row: the shop id at the beard slot), else a set of several pieces (longest first), else a one-piece beard only
    the barber's kit is (never a story stubble without its row)."""
    ix = r['by'].get('beard') or []
    if not ix or not r['kits'][ix[0]]:
        return None
    i = ix[0]
    have = tuple('%08x' % k[0] if k else None for k in r['kits'][i:])
    hits = [(shop, kits) for shop, kits in _BY_LENGTH if have[:len(kits)] == kits]
    for shop, kits in hits:
        if shop == row:
            return shop, kits
    for shop, kits in hits:
        if len(kits) > 1 or kits[0] not in STORY_KITS:
            return shop, kits
    return None


def _looks(BB, b):
    return BB._records(fl.Save(b).text(BB.LOOKS), WHO)


def read(BB, b):
    """BB.read(b), with Jason's beard named by the barber beard he wears (its whole set, or a stubble with its row: 'shop')
    and a barber beard's set never called two beards."""
    r = BB.read(b)
    c = next((x for x in r['characters'] if x['key'] == WHO), None)
    if not c or c.get('problem') or 'beard' not in c['current']:
        return r
    try:
        hair = [x for x in _looks(BB, b) if x['by'].get('style') and not x['odd']]
    except (fl.FeatureError, KeyError, ValueError, IndexError, TypeError):
        return r
    hair.sort(key=lambda x: x['slot'] != BB.BASE_RECORD)
    first = next((x for x in hair if x['by'].get('beard') and x['kits'][x['by']['beard'][0]]), None)
    row = (c.get('rows') or {}).get('beard') or []
    ws = worn_set(first, row[0] if len(row) == 1 else None) if first else None
    if ws and '%08x' % first['kits'][first['by']['beard'][0]][0] == c['current']['beard']['id']:
        c['current']['beard'] = dict(c['current']['beard'], name=dict(BD.BEARDS)[ws[0]], shop=ws[0])
    sets = {v for v in WORN.values() if len(v) > 1}
    c['doubled'] = [x for x in c.get('doubled') or [] if not (x['kind'] == 'beard' and tuple(x['kits']) in sets)]
    if c.get('beardStuck') is not None or any(x['kind'] == 'beard' for x in c['doubled']):
        rows = (c.get('beardStuck') or {}).get('rows') or {}
        looks = [x['record'] for x in c['doubled'] if x['kind'] == 'beard']
        c['beardStuck'] = {'rows': rows, 'looks': looks} if rows or looks else None
    return r


# ---------------------------------------------------------------- writing
def apply(BB, b, edit):
    """BB.apply(b, edit), then in each of Jason's look records the Barber changed: the further pieces of a several-piece
    barber beard right after its first piece (a beard picked, or Beard reset of a look that held one whole), and a beard
    colour's item kit before its four shades where the look held only those. -> (bytes, log)."""
    reset, rest = BB._reset_of(edit)
    picks = BB._norm(rest)
    mine = {kind: o for who, kind, o in picks if who == WHO}
    beard, colour = mine.get('beard'), mine.get('beardColour')
    if beard is None and colour is None and not reset:
        return BB.apply(b, edit)
    before = {x['slot']: x for x in _looks(BB, b) if x['slot'] is not None}
    out, log = BB.apply(b, edit)
    if out == b:
        return out, log
    out, added = _finish(BB, out, before, beard, colour, reset)
    was = read(BB, b)
    now = next(x for x in was['characters'] if x['key'] == WHO)['current'].get('beard') or {}
    sets = {tuple(_i(k) for k in v) for v in WORN.values() if len(v) > 1}
    for x in log:
        if x.get('character') != WHO:
            continue
        if x.get('kind') == 'beard':
            x['from'] = now.get('name') or x.get('from')
            if beard and len(beard.get('pieces') or ()) > 1:
                x['pieces'] = list(beard['pieces'])
        if x.get('merged'):            # a barber beard's set going out is no "two beards, now one"
            x['merged'] = [m for m in x['merged'] if not _set_note(m, before, sets)]
    if added and log:
        log[0]['bytes'] = len(out) - len(b)
    return out, log


def _set_note(note, before, sets):
    """Whether a log 'merged' note names a look whose beard kits were one barber beard's whole set."""
    slot = note.split(':', 1)[0]
    r = before.get(_i(slot)) if len(slot) == 8 else None
    if not r:
        return False
    kits = tuple(r['kits'][i][0] for i in r['by'].get('beard') or [] if r['kits'][i])
    return kits in sets


def _plan(BB, r, old, beard, colour, reset):
    """(drops [kit index], inserts [(after kit index, [kits])], expected kits) for one record, or None to leave it."""
    kits = [(k[0], k[1]) for k in r['kits']]
    drops, inserts = [], []
    ix = r['by'].get('beard') or []
    want = ()
    if ix and beard is not None:
        want = tuple(beard.get('pieces') or ())
    elif ix and reset:                                 # Beard reset: the set the look held whole before
        ws = worn_set(old) if old is not None and not old['odd'] else None
        want = ws[1] if ws else ()
    if len(want) > 1 and '%08x' % kits[ix[0]][0] == want[0]:
        rest = [_i(k) for k in want[1:]]
        drops = [i for i in ix[1:] if kits[i][0] in rest]
        if kits[ix[0] + 1:ix[0] + len(want)] != [(h, BB.BASE) for h in rest] or drops:
            inserts.append((ix[0], rest))
        else:
            drops = []
    sh = r['by'].get('shade') or []
    if colour is not None and len(sh) == 4 and not r['by'].get('beardColour') and sh[0] > 0 \
            and ['%08x' % kits[i][0] for i in sh] == list(colour['shades']) and sh == list(range(sh[0], sh[0] + 4)):
        inserts.append((sh[0] - 1, [_i(colour['rowItem'])]))
    if not inserts or any(i == 0 for i in drops):
        return None
    after = {}
    for a, new in inserts:
        after.setdefault(a, []).extend((h, BB.BASE) for h in new)
    exp = list(after.get(-1, []))
    for i, k in enumerate(kits):
        if i not in drops:
            exp.append(k)
        exp += after.get(i, [])
    return drops, inserts, exp


def _finish(BB, out, before, beard, colour, reset):
    """(bytes, how many looks changed here): the write and its check (module docstring)."""
    s = fl.Save(out)
    lt0 = s.text(BB.LOOKS)
    plan = {'swaps': [], 'inserts': [], 'drops': [], 'expected': {}, 'changed': [], 'skipped': []}
    for r in BB._records(lt0, WHO):
        if r['odd'] or r['slot'] is None or not r['by'].get('style'):
            continue
        old = before.get(r['slot'])
        if old is not None and [(k[0], k[1]) if k else None for k in old['kits']] == [(k[0], k[1]) for k in r['kits']]:
            continue                                   # a look the Barber left as it was
        p = _plan(BB, r, old, beard, colour, reset)
        if p is None:
            continue
        drops, inserts, exp = p
        plan['drops'] += [(r['kits'][i - 1][2][1], r['kits'][i][2][1]) for i in drops]
        plan['inserts'] += [(r['kits'][a][2][1], new) for a, new in inserts]
        plan['expected'][r['slot']] = exp
        plan['changed'].append(r['slot'])
    if not plan['changed']:
        return out, 0
    lt = BB._write_looks(lt0, {WHO: plan})
    BB._verify_looks(lt0, lt, {WHO: plan})
    s.set_text(BB.LOOKS, lt)
    new = s.build()
    s0, s2 = fl.Save(out), fl.Save(new)                # every other section byte for byte
    keep = s0.index(BB.LOOKS)
    if len(s2.secs) != len(s0.secs) or any(x != y for i, (x, y) in enumerate(zip(s0.secs, s2.secs)) if i != keep):
        raise fl.FeatureError('verify_failed')
    for r in BB._records(fl.Save(new).text(BB.LOOKS), WHO):   # read back: each changed look as planned, the beard whole
        if r['slot'] not in plan['expected']:
            continue
        if [(k[0], k[1]) for k in r['kits']] != plan['expected'][r['slot']]:
            raise fl.FeatureError('verify_failed')
        if beard is not None and len(beard.get('pieces') or ()) > 1 and (worn_set(r, beard['id']) or (None,))[0] != beard['id']:
            raise fl.FeatureError('verify_failed')
        if colour is not None and r['by'].get('shade') and not r['by'].get('beardColour'):
            raise fl.FeatureError('verify_failed')
    return new, len(plan['changed'])


def pics(o):
    """The picture key (engine/rims/hair.json) for a barber beard this module adds, else None."""
    if o.get('source') == 'barber' and o.get('id') in PICS:
        return PICS[o['id']]
    return None
