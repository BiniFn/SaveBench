# Uses data from Save Garage: Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage), GPL-3.0: the names of
# the game's clothes (engine/garment_names.json, garment_families.json, through neon_outfits.piece_name) and the facts about
# the black surgical mask (Save Garage docs/outfit-notes.md). The code is our own.
"""Mask wheel (Trial, 2026-12-16): mascot heads and masks on the item wheel's face-cover list.

What it is. Section e20d2759 (ScriptOutfits) holds the item wheel. Its rows ("$0x49c1a68a") are
    {"$0x3e226822": InventoryId, "$0x91e5dfe8": category, "$0x063fa3f2": item}
with InventoryId 3221225474 = Lucia, 3221225475 = Jason, and category and item as signed 32-bit numbers, as the game writes
them. Category 04d4c7f4 is the face-cover list (masks, bandanas, gaiters): what the player cycles at the car trunk and the
item wheel. The selected rows ("$0x3614fa8b", item "$0x29162931") say which one is on now; this module never touches them.

Checked on the 643 distinct real saves on this PC (2026-12-16): every save has the section with exactly these keys, every
row has exactly these three keys in this order, no whitespace. A character's face-cover list, when there is one, is always
exactly 3 rows in one run, empty places written as item 0 (filled: 1, 2 or 3 rows; also 0-1-0 and 0-0-0 shapes). Some saves
have no face-cover list for a character at all (it appears the first time a mask is put on the wheel in the game). 600 of
the 625 filled rows hold a face cover the character owns in the wardrobe (wardrobe slot 31ef8d0c); the other 25 are
artist masks the game had taken out of the wardrobe. No game save has a costume head in a row. Such a row is marked
'kept': its piece is not offered, so once it is taken off and the save is prepared, it cannot be put back (the page warns).

Why it works. A player put the mascot heads on this list on a PS5 (Save Garage GitHub issue 495, with photos): wolf
b6f2da7a, orange c69879c5 and cat f253ef95 stay on Jason through save and reload, cars and safehouses; on Lucia they work
too but clip (they are made for Jason's body). Save Garage's outfit notes say the same of the black surgical mask 6fa0a94b
on Jason's wheel. The game takes a head off at any outfit change; inside a safehouse it cannot be put back on, outside it
can (from the wheel). Not yet tested on our owner's PS5: Trial. One more difference: that player ADDED a row with the head
(the list was not capped at 3 there); this module fills one of the game's own empty rows (item 0) of the 3-row list,
which is the shape the game writes itself (1-1-0, 1-1-1). That exact write was not seen on a PS5: the first thing to check.

Not offered (the game does not keep or draw them, same issue): the eagle head 764295ab (kept in the record, never drawn);
ed18ae9d 1a63cd8e 5424b945 d33c31b3 07e75ff4 (the "073" head, bodysuit, tail, gloves and shoes: dropped by the game);
6515cecd 23a0040f 8c896b7a (pink suit, gloves and shoes: dropped). The surgical mask is offered to Jason only (it is his
mission piece; nobody tried it on Lucia). No more than the 3 rows the game itself writes: a longer list was reported to
work, but no save here has one.

read(b)            -> {'feature', 'trial', 'problem', 'characters': {lucia|jason: {...}}}, never raises for a JSAV save
apply(b, wants)    -> (new bytes, log); wants [{'inv': 'lucia'|'jason'|InventoryId, 'put': '8 hex'[, 'row': 0..2]} |
                      {'inv': ..., 'out': '8 hex'}], in order. Put goes into the first empty row (item 0); a full list is
                      refused (wheel_full) unless the want names the row to replace. Out writes the row back to item 0.
                      A piece that was on the character's list in this save may be put back in the same change (also a
                      'kept' one), into its own row when that row is empty: out and back = the save before, byte for byte.
                      Put of what is on the list already, or out of what is not on it, changes nothing. Only the item
                      numbers of the face-cover rows change; the result is read back (verify_failed) and refused whole.
Refusals (MaskWheelError, str(e) = the code): bad_request, layout_changed, no_mask_list, not_offered, wheel_full, verify_failed.
"""
import json
import re
import struct

import money as M
# SaveBench adaptation: ported from Astra XO v2.1.14 maskwheel.py; wired to native Save Garage v1.66.0 money/outfits/garmentnames.
def _sb_invs(sec_txt):
    return json.loads(sec_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']
def _sb_piece_name(h_int):
    try:
        import garmentnames, itemnames
        return garmentnames.label(h_int) or itemnames.ITEM_LABELS.get(h_int & 0xffffffff) or ''
    except Exception:
        return ''

SEC = 0xe20d2759
K_TOP, K_SEC, K_PAY = '$0x24d043f2', '$0xe20d2759', '$0x45a134ec'
K_ROWS, K_SEL = '$0x49c1a68a', '$0x3614fa8b'
K_INV, K_CAT, K_ITEM, K_SELITEM = '$0x3e226822', '$0x91e5dfe8', '$0x063fa3f2', '$0x29162931'
ROW_KEYS = [K_INV, K_CAT, K_ITEM]
FACE = 0x04d4c7f4                       # the face-cover category
ROWS = 3                                # the face-cover list's length in every game save here
INV = {'lucia': 0xc0000002, 'jason': 0xc0000003}
NTH = {'lucia': 0, 'jason': 1}          # the inventories' order (neon_outfits.INVENTORY_ID)
FACE_SLOT = 0x31ef8d0c                  # the wardrobe slot of face covers (every owned item on a game-written list has it)
MASK = 0xffffffff
MAX_WANTS = 12

# ours: id -> (key for the page's words, {who: 'ok' | 'clips'})
OURS = {
    'b6f2da7a': ('wolf', {'jason': 'ok', 'lucia': 'clips'}),       # masksnovelty_mr1_060 (Jason's Mascot outfit)
    'c69879c5': ('orange', {'jason': 'ok', 'lucia': 'clips'}),
    'f253ef95': ('cat', {'jason': 'ok', 'lucia': 'clips'}),
    '6fa0a94b': ('surgical', {'jason': 'ok'}),                      # maskssurgical_mr1_000 (black)
}
NOT_OFFERED = {
    '764295ab': 'the eagle head is kept by the game but never drawn',
    'ed18ae9d': 'the game drops this head', '1a63cd8e': 'the game drops this piece', '5424b945': 'the game drops this piece',
    'd33c31b3': 'the game drops this piece', '07e75ff4': 'the game drops this piece',
    '6515cecd': 'the game drops this piece', '23a0040f': 'the game drops this piece', '8c896b7a': 'the game drops this piece',
}
SAY = {'bad_request': 'the change was not understood', 'layout_changed': "this save's item wheel is not laid out as expected",
       'no_mask_list': '{who} has no mask list on the item wheel yet. Put any mask on the wheel in the game once, save, then try again',
       'not_offered': 'that piece is not offered for {who}', 'wheel_full': "{who}'s mask list is full (3 places). Take one off first",
       'verify_failed': 'the check after the change did not match'}
_HEX8 = re.compile(r'[0-9a-f]{8}')


class MaskWheelError(Exception):
    def __init__(self, code, who='', detail=''):
        super().__init__(code)
        self.code, self.who, self.detail = code, who, detail

    def words(self):
        return SAY.get(self.code, self.code).format(who=self.who.capitalize() or 'The character') + \
            (' (%s)' % self.detail if self.detail else '')


def _s32(v):
    v &= MASK
    return v - (1 << 32) if v & 0x80000000 else v


def _who(x):
    if isinstance(x, str) and x in INV:
        return x
    if type(x) is int:
        return next((k for k, v in INV.items() if v == x), None)
    return None


# ------------------------------------------------------------------------------------------------------------- reading
def _parse(txt):
    """(rows, sel) of the section text when it is laid out as in every save here, else MaskWheelError('layout_changed')."""
    try:
        d = json.loads(txt)
        if list(d) != [K_TOP] or list(d[K_TOP]) != [K_SEC] or list(d[K_TOP][K_SEC]) != [K_PAY]:
            raise ValueError
        pay = d[K_TOP][K_SEC][K_PAY]
        if list(pay) != [K_ROWS, K_SEL] or not isinstance(pay[K_ROWS], list) or not isinstance(pay[K_SEL], list):
            raise ValueError
        for r in pay[K_ROWS]:
            if not isinstance(r, dict) or list(r) != ROW_KEYS or not all(type(r[k]) is int for k in ROW_KEYS):
                raise ValueError
            if not -0x80000000 <= r[K_CAT] <= 0x7fffffff or not -0x80000000 <= r[K_ITEM] <= 0x7fffffff:
                raise ValueError
        return pay[K_ROWS], pay[K_SEL]
    except (ValueError, TypeError, KeyError, AttributeError):
        raise MaskWheelError('layout_changed')


def _face_rows(rows, who):
    """The row numbers of who's face-cover list: [] when there is none; MaskWheelError('layout_changed') when it is not
    exactly ROWS rows in one run."""
    idx = [i for i, r in enumerate(rows) if r[K_INV] == INV[who] and r[K_CAT] & MASK == FACE]
    if idx and (len(idx) != ROWS or idx != list(range(idx[0], idx[0] + ROWS))):
        raise MaskWheelError('layout_changed', who)
    return idx


def _owned_faces(b):
    """{who: [8 hex, ...]} the face covers each character owns in the wardrobe (wardrobe slot 31ef8d0c), in wardrobe order;
    a character whose clothing table is not the known shape owns none here (nothing of it is offered)."""
    out = {w: [] for w in INV}
    try:
        ents, secs, _g, _h, _t = M._load(b)
        invs = _sb_invs(secs[M._sec(ents, 0xd3f59a5e)])
    except Exception:                    # a save without a readable inventory: only our own pieces are offered
        return out
    for who, nth in NTH.items():
        if nth >= len(invs) or not isinstance(invs[nth], dict):
            continue
        inv = invs[nth]
        ward = inv.get('$0x9098d12e') or {}
        items = M._data(ward.get('$0xbe8e255c')) or []
        slots = M._data(ward.get('$0x12ae4287')) or []
        for it, sl in zip(items, slots):
            if not isinstance(it, int) or not isinstance(sl, int):
                continue
            h = '%08x' % (it & 0xffffffff)
            if (sl & 0xffffffff) == FACE_SLOT and h not in out[who] and h not in NOT_OFFERED:
                out[who].append(h)
    return out


def _name(h):
    try:
        return _sb_piece_name(int(h, 16))
    except Exception:
        return ''


def offer(who, owned):
    """What may go on who's list: ours first ({'id', 'ours': key, 'clips'}), then the face covers who owns ({'own': True})."""
    out = [{'id': h, 'ours': k, 'clips': fit[who] == 'clips', 'name': _name(h)} for h, (k, fit) in OURS.items() if who in fit]
    out += [{'id': h, 'own': True, 'name': _name(h)} for h in owned.get(who, []) if h not in OURS and h not in NOT_OFFERED]
    return out


def read(b):
    """Each character's face-cover list, read only. {'feature': 'maskwheel', 'trial': True, 'problem': None | code,
    'characters': {who: {'rows': [{'row', 'item' (8 hex or ''), 'name', 'ours' (key or None), 'on' (selected now),
    'kept' (a piece the game kept on the wheel that is not offered: once taken off and prepared, it cannot be put back)}],
    'free', 'selected' (8 hex or ''), 'problem' (None, 'no_mask_list', 'layout_changed'), 'offer': [...]}}}."""
    out = {'feature': 'maskwheel', 'trial': True, 'problem': None, 'characters': {}}
    try:
        ents, secs, _g, _h, _t = M._load(b)
        rows, sel = _parse(secs[M._sec(ents, SEC)])
    except (MaskWheelError, M.SaveError, ValueError, IndexError, struct.error):
        out['problem'] = 'layout_changed'
        return out
    owned = _owned_faces(b)
    for who in INV:
        c = {'rows': [], 'free': 0, 'selected': '', 'problem': None, 'offer': offer(who, owned)}
        offered = {o['id'] for o in c['offer']}
        s = [r for r in sel if isinstance(r, dict) and r.get(K_INV) == INV[who] and type(r.get(K_CAT)) is int
             and r[K_CAT] & MASK == FACE and type(r.get(K_SELITEM)) is int]
        c['selected'] = '%08x' % (s[0][K_SELITEM] & MASK) if s and s[0][K_SELITEM] else ''
        try:
            idx = _face_rows(rows, who)
        except MaskWheelError:
            c['problem'] = 'layout_changed'
            out['characters'][who] = c
            continue
        if not idx:
            c['problem'] = 'no_mask_list'
        for n, i in enumerate(idx):
            h = '%08x' % (rows[i][K_ITEM] & MASK) if rows[i][K_ITEM] else ''
            c['rows'].append({'row': n, 'item': h, 'name': _name(h) if h else '', 'ours': OURS[h][0] if h in OURS else None,
                              'on': bool(h) and h == c['selected'], 'kept': bool(h) and h not in offered})
        c['free'] = sum(1 for r in c['rows'] if not r['item'])
        out['characters'][who] = c
    return out


# ------------------------------------------------------------------------------------------------------------- writing
def _norm(wants):
    """[(who, 'put'|'out', 8 hex, row or None)] or MaskWheelError('bad_request')."""
    if not isinstance(wants, list) or not wants or len(wants) > MAX_WANTS:
        raise MaskWheelError('bad_request')
    out = []
    for w in wants:
        if not isinstance(w, dict) or not set(w) <= {'inv', 'put', 'out', 'row'} or ('put' in w) == ('out' in w):
            raise MaskWheelError('bad_request')
        who = _who(w.get('inv'))
        op = 'put' if 'put' in w else 'out'
        h = w[op].lower() if isinstance(w[op], str) else None
        row = w.get('row')
        if who is None or h is None or not _HEX8.fullmatch(h) or h == '00000000' \
                or (row is not None and (op != 'put' or type(row) is not int or not 0 <= row < ROWS)):
            raise MaskWheelError('bad_request', who or '')
        out.append((who, op, h, row))
    return out


def apply(b, wants):
    """(new bytes, log) with the wants written into the face-cover lists; log [{'who', 'op', 'item', 'name', 'row',
    'was'}] of each row changed. All or nothing: any refusal raises MaskWheelError and nothing is written."""
    todo = _norm(wants)
    try:
        ents, secs, gaps, head, tail = M._load(b)
        i_sec = M._sec(ents, SEC)
    except (M.SaveError, IndexError, struct.error):
        raise MaskWheelError('layout_changed')
    txt = secs[i_sec]
    rows, sel = _parse(txt)
    items = [r[K_ITEM] for r in rows]
    owned = None
    log = []
    for who, op, h, row in todo:
        idx = _face_rows(rows, who)
        if not idx:
            raise MaskWheelError('no_mask_list', who)
        now = ['%08x' % (items[i] & MASK) if items[i] else '' for i in idx]
        held = ['%08x' % (rows[i][K_ITEM] & MASK) if rows[i][K_ITEM] else '' for i in idx]   # the list as the save had it
        if op == 'out':
            for n, i in enumerate(idx):
                if now[n] == h:
                    log.append({'who': who, 'op': 'out', 'item': h, 'name': _name(h), 'row': n, 'was': h})
                    items[i] = 0
            continue
        if owned is None:
            owned = _owned_faces(b)
        if h not in held and h not in {o['id'] for o in offer(who, owned)}:
            raise MaskWheelError('not_offered', who, NOT_OFFERED.get(h, ''))
        if h in now:
            continue                     # on the list already: twice = once
        if row is None:
            free = [n for n, x in enumerate(now) if not x]
            if not free:
                raise MaskWheelError('wheel_full', who)
            row = held.index(h) if h in held and not now[held.index(h)] else free[0]   # back into its own row
        log.append({'who': who, 'op': 'put', 'item': h, 'name': _name(h), 'row': row, 'was': now[row]})
        items[idx[row]] = _s32(int(h, 16))
    if all(items[i] == r[K_ITEM] for i, r in enumerate(rows)):
        return b, []                     # nothing to change: the save as it was, byte for byte
    new = _write(txt, rows, items)
    secs2 = list(secs)
    secs2[i_sec] = new
    out = M._rebuild(head, [list(e) for e in ents], secs2, gaps, tail)
    _check(b, out, i_sec, rows, sel, items)
    return out, log


def _write(txt, rows, items):
    """The section text with only the item numbers of the changed rows replaced, in the game's own form (a signed decimal);
    every other byte as it was."""
    import featurelib as F
    s, _e = F.walk(txt, K_TOP, K_SEC, K_PAY, K_ROWS)
    spans = F.elements(txt, s)
    if len(spans) != len(rows):
        raise MaskWheelError('layout_changed')
    for i in reversed(range(len(rows))):
        if items[i] == rows[i][K_ITEM]:
            continue
        a, z = F.member(txt, spans[i][0], K_ITEM)
        if txt[a:z] != str(rows[i][K_ITEM]).encode():
            raise MaskWheelError('layout_changed')
        txt = txt[:a] + str(items[i]).encode() + txt[z:]
    return txt


def _check(old_b, new_b, i_sec, rows, sel, items):
    """Read the result back: every other section byte for byte as before, this one with exactly the wanted items and
    nothing else changed (the selected rows too)."""
    try:
        e0, s0, g0, h0, t0 = M._load(old_b)
        e1, s1, g1, h1, t1 = M._load(new_b)
        n = 16 + 20 * len(e0)
        if len(s0) != len(s1) or g0 != g1 or t0 != t1 or [e[:3] for e in e0] != [e[:3] for e in e1] \
                or h0[:16] != h1[:16] or h0[n:] != h1[n:]:
            raise ValueError
        if any(s0[i] != s1[i] for i in range(len(s0)) if i != i_sec):
            raise ValueError
        rows1, sel1 = _parse(s1[i_sec])
        want = [dict(r, **{K_ITEM: items[i]}) for i, r in enumerate(rows)]
        if rows1 != want or sel1 != sel or json.dumps(json.loads(s1[i_sec])[K_TOP][K_SEC][K_PAY][K_SEL]) != json.dumps(sel):
            raise ValueError
        if len(s1[i_sec]) - len(s0[i_sec]) != sum(len(str(items[i])) - len(str(r[K_ITEM])) for i, r in enumerate(rows)):
            raise ValueError
    except (ValueError, MaskWheelError, M.SaveError, IndexError, KeyError):
        raise MaskWheelError('verify_failed')
