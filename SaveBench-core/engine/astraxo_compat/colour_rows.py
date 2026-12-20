# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""The barber's colour rows (Characters, Trial, 2026-12-16): the one row of the hair colour and, for Jason, the one of the beard
colour in the main list of the character's inventory. characters.py gives a look its own colours with it, and takes them back.

WHY
  The game keeps the colour twice: as a kit in the look records and as a row in the inventory, and the row wins. Save Garage's
  players told it (github.com/NotHGM/save-garage, issues 400, 488 and 498: Vicki with Lucia's earlier hair colour; Cal with
  Jason's). On the 643 saves of the development machine, with the own look on (read on 2026-12-16):
    hair    Jason: the row's item is the colour kit of the base record in all 619 saves with the row. Lucia: in 587 of 600, where
            her story colour b9691420 (or no colour kit) goes with the row afa8b4c2; in 10 the row has the colour of her fourth
            look record (a714bf1a) and the base record another one, in 3 the base record has the story colour and the row
            another one.
    beard   the row 0f893530 goes with no beard colour in the base record (Jason's own one), and any other item with the four
            shades of that very colour there: all 635 saves with the row.
  So a look that brings a colour changes the row too, and the way back puts it back (beside: what the records say; a kept copy
  has the rows themselves).

WHAT IT WRITES
  Two numbers of the row that is there: the item, and the row's own number (GUID), a new one as the barber's writer of Save
  Garage gives it (barber._write_rows). No row is added and none is removed: a save without one, with two, or with rows under
  it keeps what it has. put() reads its own text again: nothing else in the inventories differs.
"""
import copy
import json
import re

from . import money
import featurelib as fl, guns, items
import barber as BB

WHO = ('lucia', 'jason')
KINDS = {'lucia': ('colour',), 'jason': ('colour', 'beardColour')}
START = {'lucia': {'colour': 'afa8b4c2'}, 'jason': {'colour': 'ca00e972', 'beardColour': '0f893530'}}     # the game's own start
STORY_COLOUR = '%08x' % BB.STORY_COLOUR                      # Lucia's hair at the start, in the records; the row has START's
_TOKEN = re.compile(r'-?\d{1,20}')
_BAD = (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError)


def _read(t, who, kinds):
    """(the parsed top, inventories, {kind: (place in the main list, item, GUID, as the save's own text)})"""
    top, invs = guns._inventories(t)
    st = BB._state(invs, who)
    cols = {k: items._array_tokens(t, vs) for k, vs, _ in BB._inv_spans(t, who)[1] if k in (items.I, items.G)}
    out = {}
    for kind in kinds:
        got = BB._rows(st, BB.SLOT[kind])
        if len(got) == 1 and not st.kids.get(got[0]['guid']):
            pos = got[0]['pos']
            item, guid = cols[items.I][pos].decode(), cols[items.G][pos].decode()
            if _TOKEN.fullmatch(item) and _TOKEN.fullmatch(guid) and int(guid) == got[0]['guid'] and int(item) & fl.M32 == got[0]['item'] & fl.M32:
                out[kind] = (pos, item, guid)
    return top, invs, out


def rows(t, who):
    """{kind: {'item' (8 hex digits), 'guid' (as text)}} of the character's colour rows; a kind without one row is not there, and
    an inventory laid out another way has none."""
    try:
        return {k: {'item': '%08x' % (int(i) & fl.M32), 'guid': g} for k, (_, i, g) in _read(t, who, KINDS[who])[2].items()}
    except _BAD:
        return {}


def ok(x, who):
    """What was kept of the rows is whole (it comes from a file): {kind: {'item', 'guid'}}, with a colour the barber has."""
    known = {'colour': {int(o['id'], 16) for w in WHO for o in BB.OFFER[w]['colour']} | {int(v['colour'], 16) for v in START.values()},
             'beardColour': set(BB.BC_ITEMS) | {int(o['id'], 16) for o in BB.OFFER['jason']['beardColour']}}
    return isinstance(x, dict) and bool(x) and all(
        k in KINDS[who] and isinstance(v, dict) and set(v) == {'item', 'guid'} and all(isinstance(y, str) for y in v.values())
        and re.fullmatch(r'[0-9a-f]{8}', v['item']) and int(v['item'], 16) in known[k] and _TOKEN.fullmatch(v['guid'])
        and -1 << 63 <= int(v['guid']) < 1 << 63 for k, v in x.items())


def beside(who, kits):
    """{kind: item}: what the rows say beside these kits of a base record with the own look (module text, WHY)."""
    out = {}
    of = {}
    for k, _ in kits:
        of.setdefault(BB._kind(who, int(k, 16)), []).append(k)
    if of.get('colour'):
        out['colour'] = START[who]['colour'] if of['colour'][0] == STORY_COLOUR else of['colour'][0]
    elif STORY_COLOUR in {k for k, _ in kits}:
        out['colour'] = START[who]['colour']
    if 'beardColour' in KINDS[who]:
        shade = next((BB.BC_SUBS[int(k, 16)] for k in of.get('shade', ())), None)
        out['beardColour'] = '%08x' % shade if shade is not None else (of.get('beardColour') or [START[who]['beardColour']])[0]
    return out


def put(t, who, want):
    """The inventory's text with the rows of want, {kind: {'item', 'guid' (None: a new one)}}, changed in place. A kind without
    one row of its own stays as it is; so does a row that holds the item already (with the GUID asked for, if one is). A GUID
    that another row has by now is not used twice: that row gets a new one. The hairstyle's row ('style') can be named too."""
    try:
        top, invs, now = _read(t, who, tuple(want))
        todo = {k: w for k, w in want.items() if k in now and (int(now[k][1]) & fl.M32 != int(w['item'], 16) or w['guid'] not in (None, now[k][2]))}
        if not todo:
            return t
        high, used, low = items._console(invs)
    except _BAD:
        return t
    new = {}
    for kind, w in todo.items():
        pos, item, guid = now[kind]
        g = int(w['guid']) if w['guid'] is not None else None
        if g is None or g & items.U64 in used and g != int(guid):
            while True:
                low += 1
                if low > fl.M32:
                    raise fl.FeatureError('guid_overflow')
                if (high << 32 | low) not in used:
                    break
            g = items._signed(high << 32 | low)
        used.add(g & items.U64)
        new[pos] = (b'%d' % int(w['item'], 16), b'%d' % g)
    t2 = t
    for key, vs, _ in reversed(BB._inv_spans(t, who)[1]):
        if key in (items.I, items.G):
            toks = items._array_tokens(t, vs)
            for pos, (item, guid) in new.items():
                toks[pos] = item if key == items.I else guid
            t2 = items._rewrite_array(t2, vs, toks)
    top2, invs2 = guns._inventories(t2)
    exp = copy.deepcopy(invs)
    for pos, (item, guid) in new.items():
        main = exp[guns.NTH[who]][guns.LISTS[0]]
        items._column(main[items.I])[pos], items._column(main[items.G])[pos] = int(item), int(guid)
    if exp != invs2 or {k: v for k, v in top.items() if k != guns.K_INVS} != {k: v for k, v in top2.items() if k != guns.K_INVS}:
        raise fl.FeatureError('verify_failed')
    return t2


# ---- 2.1.8 THE COLOUR ROW OUT (characters.py WHAT ELSE IN THE SAVE) ----
# A look that brings hair of its own takes the character's barber hair-colour row out of the inventory, as it takes the hairstyle's
# row out (Save Garage's cut_style), and the way back puts the very same row back. Why: the row's colour wins over the colour kit of
# the look records (module text, WHY), and since 2.1.8 a look brings the character's own colour kit by name (Bella's 45225f28), no
# colour of the barber's in its place. The community's "MANDY OG HAIR" save (the owner's Downloads, 2026-12-10), made from their
# MANDY save to give Mandy her own hair, differs from it only in Lucia's inventory: four rows out, the hairstyle's (1b4dbfc8) and
# the hair colour's (6fce18c7) among them. The three functions below are Save Garage's style_row, cut_style and put_style
# (engine/sgx164/barber.py, by NotHGM, GPL-3.0) for the colour's barber slot (barber.SLOT['colour']) in the place of the
# hairstyle's: one row only (several, or rows under it, stay), every token kept, the same checks.
COLOUR_SLOT = BB.SLOT['colour']


def row_copy(t, who):
    """(the character's one barber hair-colour row and the copy that puts it back byte for byte, as barber.style_row gives the
    hairstyle's: {'pos', 'row', 'at', 'entry', 'n', 'items', 'item', 'guid'}, None) or (None, why): 'none', 'several', 'kids',
    'layout'."""
    try:
        top, invs = guns._inventories(t)
        st = BB._state(invs, who)
    except _BAD:
        return None, 'layout'
    rows_ = BB._rows(st, COLOUR_SLOT)
    if len(rows_) != 1:
        return None, 'none' if not rows_ else 'several'
    r = rows_[0]
    if st.kids.get(r['guid']):
        return None, 'kids'
    try:
        mem, cols = BB._inv_spans(t, who)
        toks = [items._array_tokens(t, cvs) for _, cvs, _ in cols]
        n = len(toks[0])
        if any(len(x) != n for x in toks) or not 0 <= r['pos'] < n:
            return None, 'layout'
        its = items._array_tokens(t, next(vs for k, vs, _ in mem if k == money.K_ITEMS))
    except _BAD + (StopIteration,):
        return None, 'layout'
    want = (r['pos'] << 4) | 1
    at = [i for i, x in enumerate(its) if int(x) == want]
    if len(at) != 1:
        return None, 'layout'
    row = [x[r['pos']].decode() for x in toks]
    if not all(BB.ROW_TOKEN.match(x) for x in row + [its[at[0]].decode()]):
        return None, 'layout'
    return {'pos': r['pos'], 'row': row, 'at': at[0], 'entry': its[at[0]].decode(), 'n': n, 'items': len(its),
            'item': '%08x' % (r['item'] & fl.M32), 'guid': str(r['guid'])}, None


def copy_ok(c, who):
    """A kept colour row (row_copy) as it comes from a file: the same form as a kept hairstyle row, with a colour the barber has."""
    try:
        import charlooks as CL
        return CL._row_copy_ok(who, c) and ok({'colour': {'item': c['item'], 'guid': c['guid']}}, who)
    except (TypeError, KeyError, AttributeError):
        return False


def with_item(t, who, c, item, guid):
    """The copy c of a colour row with another item and GUID (the columns items.I and items.G of the inventory t): 2.1.3 to 2.1.7
    changed only these two numbers of the row (put), so a row they changed is the player's own again with the kept two
    (characters.with_rest). None when t's main list is laid out another way."""
    try:
        keys = [k for k, _, _ in BB._inv_spans(t, who)[1]]
        i, g = keys.index(items.I), keys.index(items.G)
    except _BAD:
        return None
    if len(keys) != len(c['row']) or not _TOKEN.fullmatch(c['row'][i]) or int(c['row'][i]) & fl.M32 != int(c['item'], 16):
        return None
    row = list(c['row'])
    row[i], row[g] = str(int(item, 16)) if not row[i].startswith('-') else str(int(item, 16) - (1 << 32)), guid
    return dict(c, row=row, item=item, guid=guid)


def cut(t, who):
    """(the inventory text without the character's barber hair-colour row, the copy of it, None) or (t, None, why): items.py's
    Remove write, checked as Save Garage's cut_style checks it."""
    c, why = row_copy(t, who)
    if c is None:
        return t, None, why
    top, invs = guns._inventories(t)
    inv = invs[guns.NTH[who]]
    t2 = items._remove_edit(t, guns.NTH[who], inv, [c['pos']])
    if not BB._same_outside(t, t2, who):
        raise fl.FeatureError('verify_failed')
    items._remove_verify(inv, guns._inventories(t2)[1][guns.NTH[who]], who, [c['pos']])
    return t2, c, None


def put_back(t, who, c, also=()):
    """The inventory text with the kept colour row back in its place, every token as it was (the way back of cut), or t when that
    very row is there. fl.FeatureError('restore_mismatch') when another colour row is there or the inventory changed. also: kept
    copies of other rows of the main list that are out too and go back after this one (the hairstyle's, barber.put_style): the
    places are counted without them, so that each comes back exactly where it was."""
    if also:
        dp, da = sum(1 for x in also if x['pos'] < c['pos']), sum(1 for x in also if x['at'] < c['at'])
        c = dict(c, pos=c['pos'] - dp, at=c['at'] - da, n=c['n'] - len(also), items=c['items'] - len(also),
                 entry=str(((c['pos'] - dp) << 4) | 1) if c['entry'] == str((c['pos'] << 4) | 1) else c['entry'])
    top, invs = guns._inventories(t)
    inv = invs[guns.NTH[who]]
    st = BB._state(invs, who)
    rows_ = BB._rows(st, COLOUR_SLOT)
    if rows_:
        if len(rows_) == 1 and str(rows_[0]['guid']) == c['guid'] and '%08x' % (rows_[0]['item'] & fl.M32) == c['item']:
            return t
        raise fl.FeatureError('restore_mismatch', 'colour row')
    mem, cols = BB._inv_spans(t, who)
    toks = [items._array_tokens(t, cvs) for _, cvs, _ in cols]
    ivs = next(vs for k, vs, _ in mem if k == money.K_ITEMS)
    its = items._array_tokens(t, ivs)
    pos = c['pos']
    if (len(cols) != len(c['row']) or any(len(x) != c['n'] - 1 for x in toks) or len(its) != c['items'] - 1
            or not 0 <= pos < c['n'] or not 0 <= c['at'] < c['items']):
        raise fl.FeatureError('restore_mismatch', 'colour row')
    new_its = []
    for x in its:
        e = int(x)
        new_its.append(b'%d' % (((e >> 4) + 1) << 4 | 1) if e & 0xf == 1 and e >> 4 >= pos else x)
    new_its.insert(c['at'], c['entry'].encode())
    t2 = t
    for (ck, cvs, _), old, tok in reversed(list(zip(cols, toks, c['row']))):
        t2 = items._rewrite_array(t2, cvs, old[:pos] + [tok.encode()] + old[pos:])
    t2 = items._rewrite_array(t2, ivs, new_its) if ivs < cols[0][1] else t2
    if ivs > cols[0][1]:                     # Items after the main list: its span moved with the columns' new tokens
        mem2, _ = BB._inv_spans(t2, who)
        t2 = items._rewrite_array(t2, next(vs for k, vs, _ in mem2 if k == money.K_ITEMS), new_its)
    exp = copy.deepcopy(inv)
    for (ck, _, _), tok in zip(cols, c['row']):
        v = exp[guns.LISTS[0]][ck]
        (v if isinstance(v, list) else v['$data']).insert(pos, json.loads(tok))
    iv = exp[money.K_ITEMS]
    (iv if isinstance(iv, list) else iv['$data'])[:] = [int(x) for x in new_its]
    got = guns._inventories(t2)[1][guns.NTH[who]]
    if got != exp or not BB._same_outside(t, t2, who):
        raise fl.FeatureError('verify_failed')
    back, _ = row_copy(t2, who)
    if back is None or back['guid'] != c['guid'] or back['item'] != c['item']:
        raise fl.FeatureError('verify_failed')
    return t2
