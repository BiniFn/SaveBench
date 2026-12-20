# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""2026-12-11 Trial: share codes on the Outfits page and in the Outfit editor. The owner: "everything we can share codes from
the outfits, cars etc like save garage! with other players", "for a outfit slot just put the code and press on it apply from
other users, it will get everything whats in code and apply it in this slot". sharecodes.py reads codes and makes the code
of an outfit the open save holds; this module does the rest. NOTHING HERE WRITES A SAVE.

code(who, look): the code of an outfit of OUR lists, so it can be shared before it is in any save (no save is read).
`who` 'lucia' / 'jason' (or 0 / 1), `look` one text:
  'n57'   entry 57 of the game's outfit list (neon_outfits.named_offer: Save Garage's named outfits, and 1000 + i for our
          preset i), with the label and flag it has there
  'p12'   "Wear now" preset 12 alone (neon_outfits.preset_offer), as the game's own "Outfit" (OUTFIT_LABEL, flag 0): what
          preset_named gives a preset in the game's list, so 'p12' and 'n1012' of one outfit are the same code

kits_code(who, kits, label, flag): the code of the outfit as it is on the page now, also before it is saved (no save read).

Both make Save Garage's SG1 code (engine/sgx/outfitshare.py, GPL-3.0). It is read back before it is handed out: the same
character, pieces, states, label and flag, or it is refused.

apply(b, who, outfit, text): what a pasted text gives for outfit slot `outfit` of save b (read only). A text is a share code
(sharecodes.read: so every code it knows), an outfit file (outfitshare.parse_file), or one piece's number. Save Garage puts
a shared outfit into a slot with the slot's allowUnwritten where its pieces need it, and fits its flag and name to the save
(its ui/app.js oshCheck and outfitshare.fit, 1.54.0). Here the same, and two things more, so nothing is left to set by hand:
  - a piece worn in a way the Outfit editor does not take goes in the way the editor itself writes it (app._oe_pieces);
  - a piece that must stay out (below) is left out and named, and the rest goes in.
It stays out, with the switch or without it: a story piece or a hideout watch the character does not own yet (owning it
early can stop the story or the watch counting), a piece that hides a whole outfit (a PS5 showed it, or needs_owning), one
the PS5 deletes, one of the other character's (its catalogue entry, or it is made for the other body: body_of), the second
piece at one wardrobe place, a piece whose way of wearing nothing shows, and clothes the write could not add because the
character's list of things is full (item_limit). app.share_apply then puts the result through the Outfit editor's own check,
the same one its write goes through.

Refusals (featurelib.FeatureError, as sharecodes'): what sharecodes.read raises, and bad_request (who, look, slot or kits is
not one of the shapes above), not_in_catalog (no such outfit, or it is the other character's), not_offered (not one of the
11 outfit slots), share_empty_outfit (no clothes), outfits_layout, share_unsupported (a body set: another player's whole
body, tattoos and hair, neon_outfits.BODY_SETS; or an outfit the code format does not carry)."""
import re

from . import money
from . import neon_outfits
from . import outfit_room
from . import sharecodes
try:                                                # 2026-12-16: the body of other characters' clothes (body_of)
    from . import npcindex
except ImportError:
    npcindex = None
import equip
import featurelib as fl
import garmentdata
import items
from . import money as sgmoney
import outfiteditor as OE
import outfitshare as osh

_err = sharecodes._err
WHO = sharecodes.WHO
GENERIC = '%08x' % OE.GENERIC                       # the game's own "Outfit"
LOOK = re.compile(r'([np])(0|[1-9][0-9]{0,5})')     # one way to write each number: no sign, no space, no leading zero
HEX8 = re.compile(r'(?:0[xX])?([0-9a-fA-F]{8})')
PIECE = re.compile(r'(?<![0-9A-Za-z])0[xX]([0-9a-fA-F]{8})(?![0-9A-Za-z])')     # a piece's number in a chat line


# ---------------------------------------------------------------- making a code
def _kits(kits):
    return [['%08x' % (int(i) & 0xffffffff), '%08x' % (int(s) & 0xffffffff)] for i, s in kits]


def _make(w, kits, label, flag):
    """The code of one outfit, kits [[item, state]] and label as 8 hex: checked by reading it back. 'short': the SG2 code of
    the same outfit where sharecodes makes one (Save Garage 1.57.0's, branch sg157-share), else None."""
    try:
        text = osh.encode_sg1(w, kits, label, flag)  # SG1, as before 1.57.0 (its encode writes SG2: that one is 'short')
        back = osh.decode(text)
    except fl.FeatureError as e:
        raise _err('share_unsupported', getattr(e, 'detail', None) or 'outfit') from e
    if (back['character'], back['kits'], back['label'], back['flag']) != (w, kits, label, flag):
        raise _err('share_unsupported', 'check')
    short = getattr(sharecodes, 'short_outfit', None)
    return {'code': text, 'short': sharecodes._shorter(short(text), text) if short else None, 'length': len(text), 'who': w,
            'nth': WHO.index(w), 'label': label, 'labelName': sharecodes._label_name(int(label, 16)), 'flag': flag,
            'kits': kits, 'trial': True}


def find(nth, look):
    """(kits, label, flag) of character nth's outfit `look`; kits [[item, state]] as 8 hex, in the list's own order."""
    m = LOOK.fullmatch(look) if isinstance(look, str) else None
    if not m:
        raise _err('bad_request', 'look')
    n = int(m.group(2))
    if m.group(1) == 'n':
        o = next((o for o in neon_outfits.named_offer(nth) if o['n'] == n), None)
        if o is None:
            raise _err('not_in_catalog', look)
        return _kits(o['kits']), o['label'], o['flag']
    p = next((p for p in neon_outfits.preset_offer(nth, body_sets=True) if p['i'] == n), None)
    if p is None:
        raise _err('not_in_catalog', look)
    if p['bodySet'] or p['i'] in neon_outfits.BODY_SETS:
        raise _err('share_unsupported', 'body_set')
    return _kits(p['kits']), neon_outfits.OUTFIT_LABEL, 0


def code(who, look):
    """The SG1 code of one outfit of our lists, in the shape of sharecodes.outfit_code ('look' stands for its 'slot'):
    {'code', 'short', 'who', 'nth', 'look', 'label', 'labelName', 'flag', 'kits': [[item, state]], 'length', 'trial'}."""
    w = sharecodes._who(who)
    kits, label, flag = find(WHO.index(w), look)
    return dict(_make(w, kits, '%08x' % label, flag), look=look)


def kits_code(who, kits, label=None, flag=0):
    """The same for an outfit the page holds: kits [[item, state]] (8 hex each), its name's hash and its flag. No name (what
    a character wears now has none in the save, and a code needs one): the game's own "Outfit"."""
    w = sharecodes._who(who)
    if not isinstance(kits, list) or len(kits) > OE.MAX_KITS:
        raise _err('bad_request', 'kits')
    rows = []
    for k in kits:
        h = [HEX8.fullmatch(x) if isinstance(x, str) else None for x in k] if isinstance(k, list) and len(k) == 2 else [None]
        if not all(h):
            raise _err('bad_request', 'kits')
        rows.append([x.group(1).lower() for x in h])
    if not rows:
        raise _err('share_empty_outfit')
    if len({g for g, _ in rows}) != len(rows) or any(int(x, 16) == 0 for k in rows for x in k):
        raise _err('bad_request', 'kits')
    lab = GENERIC if label in (None, '') else label
    m = HEX8.fullmatch(lab) if isinstance(lab, str) else None
    if not m:
        raise _err('bad_request', 'label')
    if flag is None:
        flag = 0
    if not isinstance(flag, int) or isinstance(flag, bool) or not 0 <= flag <= 999:
        raise _err('bad_request', 'flag')
    return _make(w, rows, m.group(1).lower() if int(m.group(1), 16) else GENERIC, flag)


# ---------------------------------------------------------------- what may go into an outfit
# Two rules of Save Garage 1.57.0 (engine/sgx is that version since 2026-12-11): whose body a costume piece is made for
# (its outfiteditor.ONE_BODY: the Mascot suit 6df7e091 has no model for Lucia; ours below also reads the garment's name
# and leaves SHARED out) and the pieces only an owner can wear (its outfits.owned_only, needs_owning). SHARED: only one
# character's game outfits hold these four, but the game put them on the other one too, in the 430 saves of this PC (three
# look settings without a model, and a soldier piece).
SHARED = frozenset((0xf3566a4d, 0x2a7b538b, 0xa2a8f72c, 0xb03c9257))


def _one_body():
    by = {}
    for o in OE.D.OUTFITS:
        for g, _ in o['kits']:
            by.setdefault(int(g, 16), set()).add(o['who'])
    return {g: next(iter(w)) for g, w in by.items() if len(w) == 1 and g not in items.ITEMS and g not in SHARED}


ONE_BODY = _one_body()
PLAYER_KITS = frozenset(int(g, 16) for o in OE.D.OUTFITS for g, _ in o['kits'])     # every kit of Lucia's and Jason's game outfits


def body_of(g):
    """'lucia' or 'jason': whose body a garment is made for, else None. The game's own name of it says so (fr1 in
    garment_s01_hoodiezip_fr1_008_016: hers, mr1: his; of the catalogue's 3,870 clothes with such a name every one is that
    character's, test_lookcodes.py). A costume piece without one: whose game outfits hold it (ONE_BODY), or whose try-on list.
    2026-12-16: then, for a piece that is neither in the catalogue nor in a game outfit of Lucia or Jason (SHARED and the other
    costume pieces both wear stay None), the body of its garment model in the NPC pieces' index (npcindex: fr1 hers, mr1 his;
    Dook's jeans c3eec7e4 never go to Lucia), else six.mics.dev's rig of the code (neon_outfits.known_ids)."""
    n = (items.ITEMS.get(g) or {}).get('n') or (garmentdata.FOUND.get('%08x' % g) or (None,))[0]
    m = re.search(r'_([fm])r\d+_', n or '')
    who = {'f': 'lucia', 'm': 'jason'}[m.group(1)] if m else ONE_BODY.get(g) or (items.TRY_ON.get('%08x' % g) or {}).get('who')
    if who or g in items.ITEMS or g in PLAYER_KITS:
        return who
    if npcindex is not None and npcindex.body(g):
        return npcindex.body(g)
    k = neon_outfits.known_ids().get(g)
    return {'fr1': 'lucia', 'mr1': 'jason'}.get(k[1]) if k else None


def needs_owning(g, who):
    """A garment nobody can be given here with an outfit: Save Garage's own rule (1.57.0, outfits.owned_only): an item of
    the game's item list it doesn't add to this character's wardrobe (the Ankle Work Boots e54125f5, two parachute bags),
    and the gun shop's body armour, which its Wardrobe adds one at a time but an outfit never gives (items.OWNER_ONLY). In an
    outfit of a character that does not own it the game can hide the whole outfit: every piece a console showed doing that
    is one of these (Lucia's The Cartel Heist with the vest aa9decef never showed for players who had bought no armour). No
    outfit slot in 430 real saves here holds one that is not owned."""
    return OE.O.owned_only(g & 0xffffffff, who)


def stays_out(who, ev, owned, g):
    """Why a piece never goes into an outfit of character `who`, whatever allowUnwritten says, or None: 'story_garment' and
    'hideout_watch' when it is not among the `owned`, 'not_compatible' for one made for the other body, unless the game itself
    put it on this character, 'hides_outfit' for one that needs owning and is not owned. ev: the save's OE._Evidence, or None
    when its wardrobe can't be read (nothing is owned then). app._oe_guard refuses by the same function."""
    if g not in owned and g in money.STORY_GARMENTS:
        return 'story_garment'
    if g not in owned and g in money.LUXURY_WATCHES:
        return 'hideout_watch'
    if body_of(g) not in (None, who) and (ev is None or g not in ev.states and g not in ev.story_states):
        return 'not_compatible'
    return 'hides_outfit' if g not in owned and needs_owning(g, who) else None


def _evidence(b, who):
    s = fl.Save(b)
    return OE._Evidence(s.text(OE.SEC), s.text(sgmoney.SEC_INV), who)


def _two_at_one(at, g, sl):
    """Whether garment g at wardrobe place sl clashes with one of those before it, at: [(garment, place or None)]. One garment
    a place; Save Garage's own rule where our copy of its engine has it as a function (1.57.0's slot_clash lets tights go
    under underwear)."""
    rule = getattr(OE, 'slot_clash', None)
    return rule(at + [(g, sl)]) if rule else sl is not None and any(x == sl for _, x in at)


def clash(b, who, kits):
    """The first piece (8 hex) of an outfit that goes where an earlier one of it already is (Save Garage's slot_clash names no
    piece), or None. kits: [[item, state]]."""
    ev, at = _evidence(b, who), []
    for g, _ in kits:
        g = equip.parse_hash(g)
        sl = equip._kit_slot(g, ev.rowmap)
        if _two_at_one(at, g, sl):
            return '%08x' % g
        at.append((g, sl))
    return None


def _added(ev, g):
    """Whether the write adds a piece to the wardrobe first (OE.apply): clothes of this character's it does not own yet,
    never the body armour (1.57.0: items.OWNER_ONLY only when owned)."""
    return ev.inv_ok and ev.catalog(g) == 'mine' and g not in ev.owned and g not in items.OWNER_ONLY


def _fit(ev, owned, usual, si, kits, room):
    """The pieces [(garment, state)] as outfit slot si takes them: ({garment: (state, whether it needs allowUnwritten)},
    {garment: why it stays out}). Save Garage's own Evidence.garment decides, with the switch on. usual(garment): the state
    the Outfit editor writes for it. room(n): whether n more things fit in the character's list. A piece left out can break
    up a whole game outfit, whose costume pieces go in without the switch: so after each one the others are looked at again."""
    left = {}
    while True:
        have = [(g, s) for g, s in kits if g not in left]
        whole = OE._whole(ev, si, have)
        out, at, new = {}, [], 0
        for g, s in have:
            why = stays_out(ev.who, ev, owned, g)
            if why is None:
                for st in dict.fromkeys([s, usual(g)] + sorted(ev.story_states.get(g, ()))):
                    says = ev.garment(g, st, True, g in whole)
                    why = next((x for x in says if x != 'unwritten_garment'), None)
                    if why is None:
                        out[g] = (st, 'unwritten_garment' in says)
                        break
            sl = equip._kit_slot(g, ev.rowmap)
            if why is None and _two_at_one(at, g, sl):
                why = 'slot_clash'
            if why is None and _added(ev, g):
                new += 1
                why = None if room(new) else 'item_limit'
            if why is not None:
                left[g] = why
                break
            at.append((g, sl))
        else:
            return out, left


# ---------------------------------------------------------------- a pasted text
def _read(text, nth, pick):
    """A pasted text -> sharecodes.read's answer, of an outfit file the same for one of its outfits ('fileName': the name the
    file gives it, 'outfits': all of them when there are more), or {'kind': 'piece', 'item'}."""
    if not isinstance(text, str) or not text.strip():
        raise _err('share_empty')
    t = text.lstrip('﻿').strip()
    if t.startswith('{'):                           # an outfit file (.sgoutfit.json): its own limits and its strict reader
        rows = osh.parse_file(t)
        if pick is None:                            # as Save Garage: the first of this character's, else the first
            pick = next((i for i, o in enumerate(rows) if o['character'] == WHO[nth]), 0)
        if not isinstance(pick, int) or isinstance(pick, bool) or not 0 <= pick < len(rows):
            raise _err('bad_request', 'pick')
        o = rows[pick]
        text = osh.encode_sg1(o['character'], o['kits'], o['label'], o['flag'])
        return dict(sharecodes._outfit_info(o, text), fileName=o.get('name'), pick=pick, outfits=[
            {'who': x['character'], 'name': x.get('name') or 'Outfit', 'pieces': len(x['kits'])} for x in rows] if len(rows) > 1 else None)
    m = HEX8.fullmatch(t.strip('`\'"*_|~<>() \t\r\n'))
    if m:
        return {'kind': 'piece', 'item': int(m.group(1), 16)}
    try:
        return sharecodes.read(text)
    except fl.FeatureError as e:
        ids = {x.lower() for x in PIECE.findall(text[:sharecodes.MAX_TEXT])} if str(e) == 'share_not_code' else ()
        if len(ids) == 1:                           # "Mascot head: 0x5E478C3C"
            return {'kind': 'piece', 'item': int(next(iter(ids)), 16)}
        raise


def edit(r):
    """The Outfit editor edit (/api/outfit_editor_check, /api/patch's outfitEditor) that puts an apply() answer's target in."""
    t = r['target']
    return {r['who']: {'slots': {r['slot']: dict({'kits': t['kits'], 'label': t['label'], 'flag': t['flag']},
                                                 **({'allowUnwritten': True} if t['allow'] else {}))}}}


def apply(b, who, outfit, text, pick=None):
    """What a pasted text gives for outfit slot `outfit` (8 hex) of character `who` in save b. Nothing is written.
    An outfit: {'kind': 'outfit', 'who', 'nth', 'slot', 'other' (it is the other character's: nothing for this slot), 'name'
      (the file's or the game's name of it, a stranger's text), 'labelName' (the name it gets in the game), 'code', 'pieces':
      [{id, name, known, pic, state, slot (wardrobe place), way, allow, add}] those that go in, 'target': {'kits', 'label',
      'flag', 'allow'} or None, 'left': [{id, name, known, pic, slot, why}], 'notes': of 'name' (a name this save does not use
      became "Outfit"), 'flag' (the sharer's own slot's number became 0), 'way' (a piece goes in the way it is usually worn),
      'allow' (costume pieces: the slot needs allowUnwritten), 'problems': ['slot_worn'] or ['slot_unknown'] when the slot
      takes nothing, else [] (app.share_apply puts the Outfit editor's check there), 'outfits', 'pick' (a file of several)}.
      way / allow / add say which piece: worn the usual way, a costume piece, not in the wardrobe yet (the write adds it).
    One piece: {'kind': 'piece', 'id', 'name', 'known', 'pic', 'who': the characters it is known for, 'state', 'slot', 'why'
      (null: it can go into this slot), 'allow', 'add'}.
    A car: {'kind': 'vehicle', 'name', 'code'}: it belongs to the Vehicles page."""
    w = sharecodes._who(who)
    nth = WHO.index(w)
    m = HEX8.fullmatch(outfit) if isinstance(outfit, str) else None
    if not m:
        raise _err('bad_request', 'outfit')
    si = int(m.group(1), 16)
    if si not in OE.O.OUTFIT_SLOTS:
        raise _err('not_offered', 'outfit')
    x = _read(text, nth, pick)
    if x['kind'] == 'vehicle':
        return {'kind': 'vehicle', 'trial': True, 'name': x['name'], 'code': x['code']}
    r = OE.read(b)
    c = r['characters'][nth]
    if c.get('problem'):
        raise _err('outfits_layout', c.get('problemDetail'))
    shown, model, guess = c['shown'], c['modelStates'], c['guessStates']
    ev = _evidence(b, w)
    owned = {g & 0xffffffff for g in ev.owned} if ev.inv_ok else set()
    have = sgmoney.item_counts(b).get(nth, 0)
    room = lambda n: not outfit_room.over(have, n)  # the limit of the Outfit editor's own add (2026-12-16: outfit_room's)

    def usual(g):                                   # the Outfit editor's own choice (app._oe_pieces, outfit_studio.state_of)
        h = '%08x' % g
        return int((shown.get(h) or [None])[0] or model.get(h) or guess.get(h) or '%08x' % OE.BASE, 16)

    def row(k, **more):
        g = int(k['item'], 16)
        sl = equip._kit_slot(g, ev.rowmap)
        return dict({'id': k['item'], 'name': k['name'], 'known': k['known'], 'pic': k.get('pic'), 'slot': '%08x' % sl if sl else None}, **more)

    if x['kind'] == 'piece':
        g = x['item']
        k = sharecodes._outfit_info({'character': w, 'label': GENERIC, 'flag': 0, 'kits': [['%08x' % g, '%08x' % usual(g)]]}, None)['kits'][0]
        out, left = _fit(ev, owned, usual, si, [(g, usual(g))], room)
        st, allow = out.get(g, (None, False))
        evs = {q: ev if q == w else _evidence(b, q) for q in WHO}
        return dict(row(k), kind='piece', trial=True, who=[
            q for q, e in evs.items() if e.catalog(g) == 'mine' or body_of(g) == q or g in SHARED or g in e.states or g in e.story_states],
            state='%08x' % st if st is not None else None, why=left.get(g), allow=allow, add=g not in left and _added(ev, g))

    if not x['kits']:
        raise _err('share_empty_outfit')
    ans = {'kind': 'outfit', 'trial': True, 'who': x['who'], 'nth': x['nth'], 'slot': '%08x' % si, 'other': x['who'] != w,
           'name': x.get('fileName') or x['labelName'] or 'Outfit', 'labelName': x['labelName'], 'code': x['code'],
           'pieces': [], 'target': None, 'left': [], 'notes': [], 'problems': [], 'outfits': x.get('outfits'), 'pick': x.get('pick')}
    stop = 'slot_worn' if c['current']['slot'] == '%08x' % si else 'slot_unknown' if si in ev.unknown else None
    if ans['other'] or stop:
        ans['pieces'] = [row(k, state=k['state'], way=False, allow=False, add=False) for k in x['kits']]
        ans['problems'] = [] if ans['other'] else [stop]
        return ans
    out, left = _fit(ev, owned, usual, si, [(int(k['item'], 16), int(k['state'], 16)) for k in x['kits']], room)
    for k in x['kits']:
        g = int(k['item'], 16)
        if g in left:
            ans['left'].append(row(k, why=left[g]))
        else:
            st, allow = out[g]
            ans['pieces'].append(row(k, state='%08x' % st, way='%08x' % st != k['state'], allow=allow, add=_added(ev, g)))
    if not ans['pieces']:
        return ans
    kits = [[p['id'], p['state']] for p in ans['pieces']]
    label, flag = int(x['label'], 16), x['flag']
    if label not in ev.labels:
        label = OE.GENERIC
        ans['notes'].append('name')
    # the flag is a number of the sharer's own slot: the check takes it only where this slot has it already, or when the
    # whole outfit is one the game has with that number
    if flag and flag != ev.recs[si][2] and (tuple((int(g, 16), int(s, 16)) for g, s in kits), label, flag) not in ev.whole:
        flag = 0
        ans['notes'].append('flag')
    ans['notes'] += [n for n in ('way', 'allow') if any(p[n] for p in ans['pieces'])]
    ans['labelName'] = ev.labels.get(label) or sharecodes._label_name(label) or 'Outfit'
    ans['target'] = {'kits': kits, 'label': '%08x' % label, 'flag': flag, 'allow': 'allow' in ans['notes']}
    return ans
