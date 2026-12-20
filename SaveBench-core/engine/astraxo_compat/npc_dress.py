# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""Wear now over another character's look (Trial, editor 2.1.8; a user, the owner agrees: with Vicki's, Mandy's or Bella's look
on, the outfit pages said "'Wear now' is off", so her clothes could not change at all).

WHOSE CODE
  The writer is Save Garage's "Dress an NPC look" (npcdress.py of Save Garage 1.64.0 by NotHGM, GPL-3.0 with the additional
  terms in NOTICE-SaveGarage), in engine/sgx164 with only its imports changed (its SOURCE.txt). Its module text has the
  research: a look lives in the outfit the character wears (record 9d26590d, both outfit pointers on it): its drawn pieces
  (head, eyes, hands, feet, hair, ...) beside the clothes, each with a render-cache entry. Dressing the look puts other clothes
  into that same record, so the face, hair and body stay; a saved outfit can't hold them (a player who wears one at a
  wardrobe may see the own face again). This module is Astra XO's: it checks the request in the engine, adds this editor's own
  rules, gives the wardrobe rows of new clothes with this editor's own writer, reads the whole file back and keeps the way
  back. app.py calls it for the Prepare's 'npcDress'.

WHICH LOOK
  Any look whose drawn pieces are in the outfit worn, with both pointers on it (npcdress.look_now): every look of the
  Characters page as engine/characters.py writes it today, Bella, the monsters, the ones from VIce Studio's and Mic's lists and
  a look built from ids, on Lucia and on Jason (test_npc_dress.py puts them on real saves). The look is told by its pieces
  alone (Save Garage's tables in engine/sgx164 charlooks, which engine/characters.py extends with this editor's looks:
  new_looks.register), never by how the look was written. A look with no drawn piece in the outfit worn (an older writer's, one
  the game took partly off, a face-only story look) can't be dressed this way: 'no_look'.

WHAT IS WRITTEN (only these, in two sections)
  * the clothes of the outfit worn become exactly the clothes asked for (an outfit; or, for single pieces of the Clothes page,
    the clothes worn now with each piece in place of the one at its wardrobe place: _with_pieces); every other kit in it (the look's pieces, the
    character's own kits that are no clothes, kits nobody knows) stays where it is, byte for byte, and so do the render cache,
    both pointers, every other record and the other character (npcdress.plan / apply);
  * a garment of the catalogue the character does not own gets its wardrobe row first, as this editor's Clothes page writes one
    (neon_outfits._add_garments: under the wardrobe root, not worn, state 0), so the way back can take it out again;
  * the wardrobe's worn marks follow the clothes, as Save Garage's equip.py writes them (npcdress._flag_rows): a garment put on
    gets EquippedFlags on its row at its own place, another row marked at that place and a garment taken off lose theirs. The
    rows' state column is not written (Save Garage does not either).
  Save Garage's 'force' (pieces only NPCs wear) and 'wear' are never sent: always off here.

REFUSED (DressError, nothing written; app.NPCDRESS_SAY has the words)
  bad_request (not the page's form, two outfits for one character, an empty outfit, more than 60 pieces), not_offered (a ready
  outfit that is not offered to this character, or a catalogue garment this editor's wardrobe writer does not know), no_look
  (no look to dress: npcdress.look_now), Save Garage's own (npc_only, not_compatible, hides_outfit, garment_dropped, not_shown,
  bad_state, slot_clash, looks_layout, equip_layout, verify_failed) and this editor's rules for a garment that goes on new
  (not in the outfit worn now): story_garment and hideout_watch (one the character does not own: owning it early can stop the
  story or a hideout's watch), hides_outfit (body armour or another piece only an owner can wear, not owned), not_shown (no
  console showed it on the character), stall_locked (a Mud Club stall piece before Thrillbillies), items_limit.
  A ready outfit ('preset') is written as this editor's "Wear now" writes it: body armour the character does not own is left
  out (neon_outfits._kits_for), and the log names how many.

CHECKED BEFORE ANYTHING IS RETURNED (apply)
  Every section but PlayerAppearance and the inventory byte for byte; PlayerAppearance is the old one with only the asked
  characters' worn kits changed (cache, pointers, every other record byte for byte); the look's pieces and every kit that is no
  clothes in the same order; each garment asked for on with its state; the inventory is the old one with exactly the rows added
  and exactly the planned worn marks; the same request again changes nothing. undo(out, backs) gives the save back byte for
  byte while it still holds exactly what apply wrote ('stale' otherwise).

THE GUARD (hold / keep): Save Garage's hold() and rekeep() around a part of a Prepare that writes the outfit worn and is no look
  part (app.py: Clothes of characters, engine/npcwear.py): what such a part took out of a look (a piece, its drawing entry, a
  pointer) is put back, and the log says so. None of them drops anything today, so the guard writes nothing.

NOT KNOWN (why it is a Trial): nobody tried it on a PS5 from this editor (nor from Save Garage, its notes say). The game may swap
  the clothes on another character's model, rebuild the outfit at a load, or leave a piece out.
"""
import importlib
import re

from . import characters# first: this editor's looks go into sgx164 charlooks' tables (new_looks.register)
from . import money as M
from . import neon_outfits as NO
import featurelib as fl, items as SGI
import charlooks as CL       # Save Garage 1.64.0's, as npcdress beside it (its RECIPE_PIECES: sgx164/SOURCE.txt)
import npcdress as N

WHO = ('lucia', 'jason')
NAME = ('Lucia', 'Jason')
SEC_LOOKS, SEC_INV = NO.SEC_LOOKS, NO.SEC_INV
WORN = '%08x' % CL.WORN
MAX_KITS = N.MAX_KITS
M32 = 0xffffffff
HEX = re.compile(r'[0-9a-f]{8}')
FEATURE = 'npcdress'


def _fresh(err=ImportError):
    """Save Garage's npcdress reads the looks' tables when it is imported. When it came in before this editor's looks were added
    to them (another import order), or looks were added since, it is read again; then every look piece and every look's clothes
    the tables know are in. Each reading and writing asks first (some milliseconds)."""
    global N
    clothes = frozenset(k for p in CL.PRESETS.values() for k, _ in p.get('outfit') or []) | CL.CW_OUTFIT | CL.PIECE_KITS
    if N.LOOK_CLOTHES != clothes or N.LOOK_PIECES != frozenset((CL.WORN_KITS - clothes) | CL.CW_LOOK):
        N = importlib.reload(N)
    if N.LOOK_CLOTHES != clothes or N.LOOK_PIECES != frozenset((CL.WORN_KITS - clothes) | CL.CW_LOOK):
        raise err('looks_layout')


_fresh()


class DressError(M.SaveError):
    """code: one of the module text's words; detail: the piece (8 hex) when there is one; who: 'lucia' | 'jason' or None."""

    def __init__(self, code, detail='', who=None):
        super().__init__(code)
        self.code, self.detail, self.who = code, detail or '', who


def _sg(e, who=None):
    """Save Garage's FeatureError (its code, the piece) as a DressError."""
    code = str(e) or 'verify_failed'
    d = getattr(e, 'detail', None)
    piece = d if isinstance(d, str) and HEX.fullmatch(d) else ''
    if not piece and isinstance(d, str) and d in WHO:
        who = d
    return DressError(code, piece, who)


# ------------------------------------------------------------------------------------------------------------ reading
def _texts(b):
    ents, secs, gaps, head, tail = M._load(b)
    return ents, secs, gaps, head, tail, M._sec(ents, SEC_LOOKS), M._sec(ents, SEC_INV)


def state(b):
    """{inv: {'on': a look this module can dress, 'why': None | 'layout' (the outfit worn can't be read) | 'not_worn' (the outfit
    pointers are not both on the outfit worn) | 'no_pieces' (no drawn piece of a look in it), 'pieces': how many look pieces,
    'clothes': [[kit, state]] the clothes worn now}} for Lucia (0) and Jason (1). Read only."""
    _fresh(DressError)
    out = {}
    try:
        ents, secs, *_ = M._load(b)
        t = secs[M._sec(ents, SEC_LOOKS)]
    except (M.SaveError, KeyError, IndexError, TypeError, ValueError):
        t = None
    for inv, who in enumerate(WHO):
        x = {'on': False, 'why': 'layout', 'pieces': 0, 'clothes': []}
        if t is not None:
            try:
                st = CL.worn_state(t, who)
            except (fl.FeatureError, KeyError, IndexError, TypeError, ValueError, StopIteration):
                st = None
            kits = st['kits'][1] if st and st['kits'] else None
            if kits is not None:
                on = len(st['ptr']) == 2 and all(v == WORN for _, v in st['ptr'].values())
                n = len(N.pieces(who, kits))
                x = {'on': bool(on and n and N.look_now(t, who)), 'why': None, 'pieces': n,
                     'clothes': [[k, s] for k, s in kits if N.is_clothes(who, k)]}
                if not x['on']:
                    x['why'] = 'not_worn' if not on else 'no_pieces'
        out[inv] = x
    return out


_NAMES = {}


def look_name(inv, look):
    """The short name of a look of the Characters page ('Bella' of "Bella, Jack of Hearts dancer"), or None ('mixed', unknown)."""
    if not _NAMES:
        _NAMES.update({(x['inv'], x['id']): str(x.get('name') or '') for x in characters.looks()})
    name = _NAMES.get((inv, look)) or ('Mandy' if (inv, look) == (0, 'mandy') else '')
    return name.split(',')[0].strip() or None


# ------------------------------------------------------------------------------------------------------------ the request
def _norm(wants, body_sets=False):
    """{inv: ([(kit, state)], {'preset': i or None, 'add': single pieces, 'left': how many pieces of body armour a ready outfit
    left out})} of the page's [{'inv': 0 | 1, 'kits': [[kit, state], ...]} | {'inv': 0 | 1, 'preset': i} | {'inv': 0 | 1, 'add':
    [[kit, state], ...]}] (one per character); refuses bad_request, not_offered. A ready outfit's kits are the engine's own
    (neon_outfits.preset_offer), never the page's. 'add' (the Clothes page's "Wear it now"): these pieces go on over what is
    worn, each in place of the clothes at its wardrobe place (_with_pieces)."""
    if not isinstance(wants, list) or not 1 <= len(wants) <= 2:
        raise DressError('bad_request')
    out = {}
    for w in wants:
        if not isinstance(w, dict) or set(w) - {'inv', 'kits', 'preset', 'add'} or len(set(w) & {'kits', 'preset', 'add'}) != 1:
            raise DressError('bad_request')
        inv = w.get('inv')
        if type(inv) is not int or inv not in (0, 1) or inv in out:
            raise DressError('bad_request')
        who = WHO[inv]
        if 'preset' in w:
            i = w['preset']
            if type(i) is not int:
                raise DressError('bad_request', '', who)
            p = next((p for p in NO.preset_offer(inv, body_sets) if p['i'] == i), None)
            if p is None:
                raise DressError('not_offered', '', who)
            kits = [('%08x' % (g & M32), '%08x' % (s & M32)) for g, s in p['kits']]
            out[inv] = (kits, {'preset': i, 'add': False, 'left': 0, 'name': p.get('name') or ''})
            continue
        kits = w.get('kits', w.get('add'))
        if not isinstance(kits, list) or not 1 <= len(kits) <= MAX_KITS:
            raise DressError('bad_request', '', who)
        seen, got = set(), []
        for x in kits:
            if not (isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) and HEX.fullmatch(y) for y in x)) or x[0] in seen:
                raise DressError('bad_request', '', who)
            seen.add(x[0])
            got.append((x[0], x[1]))
        out[inv] = (got, {'preset': None, 'add': 'add' in w, 'left': 0, 'name': ''})
    return out


def _with_pieces(who, worn, rows, add):
    """The clothes to wear when the pieces `add` go on over the outfit worn ([(kit, state)]): every piece of clothing worn now
    stays, in its order, but one at the wardrobe place of an added piece, which that piece takes (an added piece worn already:
    its new way of wearing); the others come after. A place is the piece's wardrobe row's, else the catalogue's; a piece with
    neither (pieces only other characters wear) has none and stays."""
    def place(k):
        h = int(k, 16)
        e = SGI.ITEMS.get(h)
        return rows.get(h) or (int(e['s'], 16) if e and e.get('s') else None)
    at = {}
    for k, s in add:
        p = place(k)
        if p is not None:
            at.setdefault(p, (k, s))
    mine = {k: (k, s) for k, s in add}
    out, done = [], set()
    for k, s in worn:
        if not N.is_clothes(who, k):
            continue
        p = place(k)
        x = mine.get(k) or (at.get(p) if p is not None else None)
        if x is None:
            out.append((k, s))
        elif x[0] not in done:
            out.append(x)
            done.add(x[0])
    return out + [x for x in add if x[0] not in done]


def _ours(ents, secs, ii, inv, kits, now, owned):
    """This editor's rules for the garments that go on new (module text, REFUSED); raises the first refusal. Also two pieces at
    one wardrobe place of any kind (Save Garage compares catalogue clothing only, so two earrings passed: outfit_room's TWO
    EARRINGS): each at its row's place, else the catalogue's, as its new row will have it."""
    who = WHO[inv]
    shy = NO.not_shown()
    rows = {}
    try:
        for x in NO._closet(M._invs(secs[ii])[inv], inv)['rows']:
            rows.setdefault(x['item'], x['slot'])
    except (M.SaveError, KeyError, IndexError, TypeError, ValueError):
        raise DressError('equip_layout', '', who)
    at = []
    for k, _ in kits:
        h = int(k, 16)
        e = SGI.ITEMS.get(h)
        if (k not in now or N.is_clothes(who, k)) and (h in rows or e):
            at.append((h, rows.get(h) or int(e['s'], 16)))
    import outfiteditor as OE
    if OE.slot_clash(at):
        raise DressError('slot_clash', '', who)
    for k, _ in kits:
        if k in now:
            continue                                       # worn now: it stays as Save Garage's rules have it
        h = int(k, 16)
        if h in shy:
            raise DressError('not_shown', k, who)
        if h in owned:
            continue
        if h in M.STORY_GARMENTS:
            raise DressError('story_garment', k, who)
        if h in M.LUXURY_WATCHES:
            raise DressError('hideout_watch', k, who)
        if NO.owner_only(h, inv):
            raise DressError('hides_outfit', k, who)
    try:
        M.stall_refuse(ents, secs, inv, [int(k, 16) for k, _ in kits if k not in now])
    except M.SaveError as e:
        raise DressError(str(e) or 'stall_locked', '', who)


def _owned(secs, ii, inv):
    got = NO._owned_by(secs, ii, inv)
    if got is None:
        raise DressError('equip_layout', '', WHO[inv])
    return got


def _plan(t, inv_txt, inv, kits):
    try:
        return N.plan(t, inv_txt, WHO[inv], kits)
    except fl.FeatureError as e:
        raise _sg(e, WHO[inv])


def check(b, wants, items_max=None, body_sets=False):
    """What apply() would refuse, nothing written: None when it would go through, else the DressError ('already' when the
    character wears exactly that already: nothing would change). The same request, the same rules (it runs apply on a copy in
    memory)."""
    try:
        _, log = _apply(b, wants, items_max, body_sets, False)
    except DressError as e:
        return e
    except M.SaveError as e:
        return DressError(str(e) or 'verify_failed')
    if not log:
        inv = wants[0].get('inv') if isinstance(wants, list) and wants and isinstance(wants[0], dict) else None
        return DressError('already', '', WHO[inv] if inv in (0, 1) else None)
    return None


# ------------------------------------------------------------------------------------------------------------ the write
def apply(b, wants, items_max=None, body_sets=False):
    """-> (new bytes, log). log: one entry a character dressed: {'what': 'npcdress', 'inv', 'who', 'on' (garments put on),
    'off' (taken off), 'kept' (look pieces kept), 'added' (garments given), 'left' (body armour a ready outfit left out),
    'preset', 'trial': True, 'back' (the way back, for undo)}. The same bytes and [] when nothing would change."""
    return _apply(b, wants, items_max, body_sets, True)


def _apply(b, wants, items_max, body_sets, again):
    """apply(); again: the same request is made once more on the result, which must change nothing (check() leaves it out)."""
    _fresh(DressError)
    want = _norm(wants, body_sets)
    ents, secs, gaps, head, tail, ia, ii = _texts(b)
    t = secs[ia]
    work = list(secs)
    plans, backs = {}, {}
    for inv, (kits, info) in sorted(want.items()):
        who = WHO[inv]
        st = CL.worn_state(t, who) if t else None
        if not N.look_now(t, who):
            raise DressError('no_look', '', who)
        now = {k for k, _ in st['kits'][1]}
        owned = _owned(work, ii, inv)
        if info['add']:                                    # single pieces over what is worn (the Clothes page)
            try:
                rows = {x['item']: x['slot'] for x in NO._closet(M._invs(work[ii])[inv], inv)['rows']}
            except (M.SaveError, KeyError, IndexError, TypeError, ValueError):
                raise DressError('equip_layout', '', who)
            kits = _with_pieces(who, st['kits'][1], rows, kits)
            want[inv] = (kits, info)
        if info['preset'] is not None:                     # as this editor's "Wear now": no body armour she does not own
            keep = [k for k in kits if int(k[0], 16) not in NO.ARMOUR or int(k[0], 16) in owned or k[0] in now]
            info['left'] = len(kits) - len(keep)
            kits = keep
            if not kits:
                raise DressError('hides_outfit', '', who)
            want[inv] = (kits, info)
        _ours(ents, work, ii, inv, kits, now, owned)
        p = _plan(t, work[ii], inv, kits)
        add = [int(k, 16) for k in p[3]]
        rows = {'rows': [], 'parent': None}
        if add:                                            # new catalogue garments: their rows first (this editor's writer)
            try:
                new, rows = NO._add_garments(work[ii], inv, add, M._used_guids(M._invs(work[ii])), items_max)
                NO._check_garments(work[ii], new, inv, added=rows['rows'], parent=rows['parent'])
            except M.SaveError as e:
                code = str(e)
                raise DressError('not_offered' if code == 'not_in_catalog' else 'items_limit' if code == 'items_limit' else 'verify_failed', '', who)
            work[ii] = new
        plans[inv] = p
        backs[inv] = {'rows': rows['rows'], 'parent': rows['parent']}
    mid = M._rebuild(head, [list(e) for e in ents], work, gaps, tail) if work != secs else b
    edit = {'experimental': True, **{WHO[inv]: {'kits': [list(k) for k in kits]} for inv, (kits, _) in want.items()}}
    try:
        sg, slog = N.apply(mid, edit)
    except fl.FeatureError as e:
        who = WHO[next(iter(want))] if len(want) == 1 else None
        raise _sg(e, who)
    if sg is mid and mid is b:
        return b, []                                       # nothing to change
    if any(x.get('step') == 'items' or x.get('what') == 'items' for x in slog):
        raise DressError('verify_failed')                  # Save Garage gave rows itself: never (the rows went in first)
    e2, s2, *_ = M._load(sg)
    if [x[0] for x in e2] != [x[0] for x in ents] or any(s2[k] != work[k] for k in range(len(work)) if k not in (ia, ii)):
        raise DressError('verify_failed')
    final = list(work)
    final[ia], final[ii] = s2[ia], s2[ii]
    out = M._rebuild(head, [list(e) for e in ents], final, gaps, tail)
    log = _readback(b, out, want, plans, backs)
    if again and log:
        same, more = _apply(out, wants, items_max, body_sets, False)
        if same != out or more:
            raise DressError('verify_failed')              # the same request again changes nothing
    return out, log


def _readback(b, out, want, plans, backs):
    """The checks of the module text (CHECKED BEFORE ...) of `out` against `b`; the log with the ways back."""
    e1, s1, *_r1, ia, ii = _texts(b)
    e2, s2, *_r2, ja, ji = _texts(out)
    if [x[0] for x in e1] != [x[0] for x in e2] or (ia, ii) != (ja, ji) or any(s1[k] != s2[k] for k in range(len(s1)) if k not in (ia, ii)):
        raise DressError('verify_failed')
    t1, t2 = s1[ia], s2[ia]
    cuts, log = [], []
    for inv, (kits, info) in sorted(want.items()):
        who = WHO[inv]
        a, z = CL.worn_state(t1, who), CL.worn_state(t2, who)
        old, new = a['kits'][1], z['kits'][1]
        if a['kits'][0][0] != z['kits'][0][0] or {k: v for k, (_, v) in a['ptr'].items()} != {k: v for k, (_, v) in z['ptr'].items()}:
            raise DressError('verify_failed', '', who)
        keep_old = [x for x in old if not N.is_clothes(who, x[0])]
        keep_new = [x for x in new if not N.is_clothes(who, x[0])]
        if keep_old != keep_new or N.pieces(who, old) != N.pieces(who, new) or not N.look_now(t2, who):
            raise DressError('verify_failed', '', who)     # every look piece and every kit that is no clothes, in its order
        put = plans[inv][6]
        if any(x not in new for x in put) or len({k for k, _ in new}) != len(new):
            raise DressError('verify_failed', '', who)     # each garment put on with its state, each kit once
        cuts.append((a['kits'][0][0], a['kits'][0][1], CL._text(new)))
        on = [k for k, _ in put if k not in {x for x, _ in old}]
        off = [k for k, _ in old if N.is_clothes(who, k) and k not in {x for x, _ in new}]
        backs[inv].update(inv=inv, kits=[list(x) for x in old], now=[list(x) for x in new])
        log.append({'what': FEATURE, 'inv': inv, 'who': who, 'on': on, 'off': off, 'kept': len(N.pieces(who, new)),
                    'added': [x[1] for x in backs[inv]['rows']], 'left': info['left'], 'preset': info['preset'],
                    'trial': True, 'back': backs[inv]})
    if M._splice(t1, cuts) != t2:
        raise DressError('verify_failed')                  # PlayerAppearance: only the worn kits of the asked characters changed
    # the inventory: the rows added (checked when they went in), and the worn marks of the asked characters' rows only
    i1, i2 = s1[ii], s2[ii]
    if M._invs(i1)[0] != M._invs(i2)[0] and 0 not in want or M._invs(i1)[1] != M._invs(i2)[1] and 1 not in want:
        raise DressError('verify_failed')
    for inv in want:
        c1 = NO._closet(M._invs(i1)[inv], inv)
        c2 = NO._closet(M._invs(i2)[inv], inv)
        if c1 is None or c2 is None:
            raise DressError('verify_failed', '', WHO[inv])
        added = {g for g, _, _ in backs[inv]['rows']}
        old_rows = {x['guid']: x for x in c1['rows']}
        flags = []
        for x in c2['rows']:
            y = old_rows.get(x['guid'])
            if y is None:
                if x['guid'] not in added:
                    raise DressError('verify_failed', '', WHO[inv])
                y = dict(x, worn=False)
            elif {k: v for k, v in y.items() if k not in ('worn', 'row')} != {k: v for k, v in x.items() if k not in ('worn', 'row')}:
                raise DressError('verify_failed', '', WHO[inv])
            if x['worn'] != y['worn']:
                flags.append([x['row'], y['worn'], x['worn']])
        if len(c2['rows']) != len(c1['rows']) + len(added) or any(x['guid'] not in {r['guid'] for r in c2['rows']} for x in c1['rows']):
            raise DressError('verify_failed', '', WHO[inv])
        backs[inv]['flags'] = flags
    # the inventory text itself: with the marks put back and the rows taken out again it is the old text, byte for byte
    if _unflag(i2, backs, want) != i1:
        raise DressError('verify_failed')
    return log


def _unflag(txt, backs, which):
    """The inventory text with the worn marks of `backs` back as they were and the rows they added taken out (undo's inventory)."""
    for inv in sorted(which, reverse=True):
        bk = backs[inv]
        txt = _set_flags(txt, inv, [[row, now, was] for row, was, now in bk.get('flags') or []])
        if bk.get('rows'):
            try:
                txt, _ = NO._remove_garments(txt, inv, bk['rows'], bk.get('parent'))
            except M.SaveError:
                raise DressError('stale', 'rows', WHO[inv])
    return txt


def _set_flags(txt, inv, flags):
    """The inventory text with the worn marks of character inv's clothing table set: flags [[row, from, to]], each 'from'
    checked ('stale' otherwise). The column is the one Save Garage's equip.py writes (EquippedFlags, $0x63b44f39)."""
    if not flags:
        return txt
    try:
        s, e = M._list_bounds(txt, inv, NO.K_WARD_LIST)
        a, q = NO._array_span(txt, s, e, NO.K_FLAG)
        vals = NO._tokens(txt, a, q)
    except (M.SaveError, ValueError, IndexError):
        raise DressError('stale', 'flags', WHO[inv])
    for row, frm, to in flags:
        if type(row) is not int or not 0 <= row < len(vals) or vals[row] != (b'true' if frm else b'false'):
            raise DressError('stale', 'flags', WHO[inv])
        vals[row] = b'true' if to else b'false'
    return txt[:a] + b','.join(vals) + txt[q:]


def undo(b, backs):
    """The way back: backs, the 'back' of apply's log entries -> the save as it was before, byte for byte. Refused ('stale',
    nothing changed) unless the save still holds exactly what apply wrote: the worn kits, the worn marks, the rows added."""
    if not isinstance(backs, list) or not backs or not all(isinstance(x, dict) and x.get('inv') in (0, 1) for x in backs):
        raise DressError('bad_request')
    ents, secs, gaps, head, tail, ia, ii = _texts(b)
    t, cuts, by = secs[ia], [], {}
    try:
        for bk in backs:
            who = WHO[bk['inv']]
            st = CL.worn_state(t, who)
            if [list(x) for x in st['kits'][1]] != bk['now']:
                raise DressError('stale', 'worn', who)
            cuts.append((st['kits'][0][0], st['kits'][0][1], CL._text([tuple(x) for x in bk['kits']])))
            by[bk['inv']] = bk
        t = M._splice(t, cuts)
        inv_txt = _unflag(secs[ii], by, by)
    except (KeyError, IndexError, TypeError, ValueError, fl.FeatureError) as e:
        raise DressError('bad_request') from e
    work = list(secs)
    work[ia], work[ii] = t, inv_txt
    out = M._rebuild(head, [list(e) for e in ents], work, gaps, tail)
    _, s2, *_ = M._load(out)
    if any(s2[k] != secs[k] for k in range(len(secs)) if k not in (ia, ii)):
        raise DressError('verify_failed')
    return out


# ------------------------------------------------------------------------------------------------------------ the guard
def shown(before, out):
    """The garments a dress added (new rows in the wardrobe) shown in the game, as every wardrobe add of this editor does
    (money.patch: neon_goldcamo.clothes_shown, state | 15 in their unlock list; a garment at state 0 is hidden in the game's
    wardrobe, Save Doctor's 'hidden'): -> (bytes, [{'id', 'from', 'to'}]). The Prepare runs it after apply(); undo() is
    apply()'s way back, before this. DressError('verify_failed') when the unlock lists can't be written."""
    from . import neon_goldcamo
    try:
        return neon_goldcamo.clothes_shown(before, out)
    except neon_goldcamo.GoldCamoError as e:
        raise DressError('verify_failed', str(e))


def _records(b, whos):
    """{who: {record: its kits' bytes}} of every look record (a record with a head: charlooks.records, the worn record and the
    game's Saved Outfits places left out) of these characters."""
    ents, secs, *_ = M._load(b)
    t = secs[M._sec(ents, SEC_LOOKS)]
    return {who: {s: bytes(t[x:y]) for s, (x, y), _ in CL.records(t, who)} for who in whos}


def guard(b0, b1, invs):
    """2.1.8 (money.patch): saved outfits added to or taken out of the wardrobe (nothing worn now) for characters who wear a
    look in the save. Save Garage: "Saved outfits leave every look piece, entry and pointer as they were" (module text of
    npcdress); this holds each look as b0 has it (hold()), puts back what b1 lost (rekeep()) and checks that the look is
    exactly as before: its pieces, drawing entries and pointers in the outfit worn, and every look record byte for byte (the
    editor's ready outfit sets go into 13cbed55, 2750d0b2 and a714bf1a, where a look can hold the body too: play_as.py,
    neon_outfits.SET_SLOTS; one written over is refused, never put back). -> (bytes, [log line]). DressError('no_look', who)
    when a character's look can't be held (this module doesn't know its pieces, so nothing could be checked),
    DressError('verify_failed', who) when it didn't stay."""
    _fresh(DressError)
    held = N.hold(b0)
    want = {}
    for inv in sorted(invs):
        who = WHO[inv]
        if who not in held:
            raise DressError('no_look', '', who)
        want[who] = held[who]
    try:
        r0 = _records(b0, want)
        r1 = _records(b1, want)
    except (M.SaveError, fl.FeatureError, KeyError, IndexError, TypeError, ValueError):
        raise DressError('looks_layout')
    for who in want:
        if r1[who] != r0[who]:
            raise DressError('verify_failed', 'records', who)
    out, log = keep(b1, want)
    now = N.hold(out)
    for who, h in want.items():
        if now.get(who) != h:
            raise DressError('verify_failed', '', who)
    return out, log


def hold(b):
    """Save Garage's hold(): {who: the look held} of the characters wearing a look in b ({} when none or it can't be read)."""
    try:
        _fresh(DressError)
        return N.hold(b)
    except Exception:                                      # noqa: BLE001 - nothing held: the guard writes nothing
        return {}


def keep(b, held):
    """Save Garage's rekeep(): -> (bytes, [log line]) with what a part took out of a held look put back (module text, THE GUARD).
    The same bytes and [] when nothing went missing."""
    if not held:
        return b, []
    try:
        out, log = N.rekeep(b, held)
    except fl.FeatureError as e:
        raise _sg(e)
    if out is b or out == b:
        return b, []
    ents, secs, gaps, head, tail, ia, ii = _texts(b)
    _, s2, *_ = M._load(out)
    work = list(secs)
    work[ia] = s2[ia]
    if any(s2[k] != secs[k] for k in range(len(secs)) if k != ia):
        raise DressError('verify_failed')
    return M._rebuild(head, [list(e) for e in ents], work, gaps, tail), log
