# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""JOH Hostess (blonde, fit): one card of Character Swap (Trial, editor 2.1.8). The owner, 2026-12-19: the look he tested and liked on
his PS5 that night ("BELLA TEST 5"). One pick writes the whole look; "Back" gives the save back as it was, with the copy of the own
look this editor keeps (characters.py THE WAY BACK).

WHERE IT IS FROM
  FACE     Save Garage 1.65.0 by NotHGM (GPL-3.0 with the additional terms in NOTICE-SaveGarage, commit 633a011, charlooks.py
           EXPERIMENTAL): his look 'bella_npc15' "Bella (JOH Hostess)", which the community made with the "add an NPC from a hash
           line" method (model 0x08DF843E0D78A193). Only its six face kits (FACE), copied here as data. They are written by his
           1.64.0 writer that this editor has (engine/sgx164), with the part 'face' only: on the owner's saves G, E and C that
           gives exactly what his 1.65.0 apply() gives (the work notes of 2026-12-19). His four hair kits are not written
           (NPC_HAIR): on the owner's PS5 they drew a bald head with a bandana.
  HAIR     Save Garage's Barber (engine/sgx164/barber.py), as the Hair editor writes it: "Long High-Volume Center Part" c803c0b1
           and "Light Blonde" 18661102, the rows in the inventory and the kits in the looks with hair. On the PS5 the hair drew
           only from a barber hairstyle row.
  BODY     15 of the game's body controls (Save Garage's Body sliders, engine/sgx164/bodysliders.py, by name and amount), written
           by characters.py's sliders after the hair, as TEST 5 wrote them.
  TATTOOS  every tattoo Lucia wears comes off, the row and the kits (Save Garage's tattoos.py, as the Tattoo editor takes one off).
           Not one whose kit is also in a look record that the kept copy does not hold ("Significant Other" in 765d2dbe): it stays.
  PHOTO    the owner's own, from his PS5 (ui/characters/joh_hostess.webp).
  The four parts go on in this order, as TEST 5 did (engine/test_hostess.py writes TEST 5 again from the save it started from).

WHAT THE GAME DID WITH IT (H: the game's own save after loading TEST 5, read on 2026-12-19)
  Hair, body and the tattoos off stayed. It took the brows 32e6191c out of every look record (Lucia's own brows 2e50b2e8 went back
  into her base look), and the head, eyes and lashes out of the outfit worn (9d26590d); they stayed in the four look records and in
  the render cache. In the base look it put the barber's style and colour kits in the place of the old ones. So read() counts the
  look as on with the head, eyes and lashes in every look record with a face and the two barber rows (on): such a save is not
  "written another way".

THE WAY BACK (characters.py calls rows_back when this look comes off, to the own look or to another one)
  PlayerAppearance comes back as for every look (the kept copy, else the start look). The inventory too: the card's hairstyle row
  goes and the kept one comes back in its place (exactly, else the nearest place); the colour row gets the kept item and number
  back; the tattoo rows the card took out come back exactly where they were, with their flags, from the copy (own(): 'tattoos'
  since this card), where its records hold their kits. Where that cannot be (the inventory changed meanwhile, or no copy kept
  them) each tattoo goes back the way the game writes a bought one (Save Garage's tattoos.py add). Without any copy the tattoos
  stay off: the page says so. A tattoo bought in the game while the card is on stays on when the card is picked again
  (bought_since); "Back" then puts the copy's look records back, as for every look: its row stays, its kit goes with the card's
  records (known, the same for every look of this page; the review of 2026-12-19).
"""
import json

from . import barber_shop
from . import colour_rows as CR
import featurelib as fl, guns, items, tattoos as TT
import barber as BB, charlooks as CL
from . import bodysliders
from . import money

ID = 'joh_hostess'
NAME = 'JOH Hostess (blonde, fit)'
WHO, INV = 'lucia', 0
SG_ID, SG_MODEL = 'bella_npc15', '0x08DF843E0D78A193'            # Save Garage 1.65.0's look (module text, FACE)
FACE = ('3cd8ba84', '9a20772d', 'adb206b7', '0729c39e', '2c95832e', '32e6191c')     # eyes, teeth, eye caps, head, lashes, brows
NPC_HAIR = ('9b192bf8', 'd7a20425', '076fa456', '103632d5')      # his hair of that look: never written here
DRAWN = ('0729c39e', '3cd8ba84', '2c95832e')                     # head, eyes, lashes: what the game kept in every look record
STYLE, COLOUR = 'c803c0b1', '18661102'                           # Long High-Volume Center Part, Light Blonde
BODY = (('Muscle: belly', 0.6), ('Muscle: obliques', 0.6), ('Muscle: shoulder', 0.4), ('Muscle: biceps', 0.4), ('Muscle: triceps', 0.4),
        ('Muscle: thigh', 0.6), ('Muscle: calf', 0.4), ('Muscle: butt', 0.6), ('Muscle: back', 0.4), ('Weight: belly', -0.6),
        ('Weight: obliques', -0.4), ('Chest: volume', 0.5), ('Chest: lift', 0.4), ('Breasts: plastic', 0.4), ('Butt: shape', 0.6))
TATTOO_SLOT = TT.SLOT
NTH = guns.NTH[WHO]


def _shape():
    """{layer: kit} of BODY, by the table's names and amounts."""
    by, out = {s['name']: s for s in bodysliders.DATA['sliders']}, {}
    for name, amount in BODY:
        got = [k for a, k in by[name]['opts'] if abs(a - amount) < 1e-9]
        if len(got) != 1:
            raise ValueError('hostess: %s %s is not in the table of the body sliders' % (name, amount))
        out[by[name]['id']] = got[0]
    return out


SHAPE = _shape()


def preset():
    """The look for Save Garage's table in memory: its face; no hair (the Barber writes it); the body sliders, so that read() and the
    Body Editor know the look's body. 'hostess' marks it for characters.py."""
    base = CL.BASE
    return {'id': ID, 'model': SG_MODEL, 'who': WHO, 'fit': 'fr1', 'name': NAME, 'about': '', 'src': 'gen', 'gen': True,
            'kind': 'cast', 'outfits': 1, 'face': [[k, base] for k in FACE], 'hair': [],
            'body': [[k, base] for k in sorted(SHAPE.values(), key=lambda k: CL.SHAPE_LAYER.get(k, ''))], 'outfit': [], 'hostess': True}


def register():
    """Puts the look into his table in memory (as new_looks.register does for its looks). Once: a second call changes nothing."""
    if (WHO, ID) in CL.PRESETS:
        return
    p = preset()
    p['worn'], p['faceOnly'] = CL.worn_of(p), CL.face_only(p)
    CL.PRESETS[(WHO, ID)] = p
    CL.WORN_KITS.update(k for k, _ in p['worn'])
    for g in CL.GROUPS:
        for k, _ in p[g]:
            CL._PRESET_KITS.setdefault(k, g)
    CL._BRINGS.clear()


class _NoStop:
    """Save Garage's items module as his Barber and tattoos.py see it here: everything as it is, but item_over never stops an add
    (app.py's _BarberItems and _TattooItems: the owner's PS5 saves carry more Items than his stop, 5,792)."""

    def __init__(self, mod):
        self._mod = mod

    def __getattr__(self, name):
        return getattr(self._mod, name)

    @staticmethod
    def item_over(n, add, who=None):
        return False


def _mods():
    if not hasattr(BB.items, '_mod'):
        BB.items = _NoStop(BB.items)
    if not hasattr(TT.items, '_mod'):
        TT.items = _NoStop(TT.items)
    return BB, TT


def _error(e):
    from . import play_as
    return play_as.PlayAsError('verify_failed' if str(e) == 'verify_failed' else 'layout')


# ---- putting it on ----

def face(C, b, t):
    """PlayerAppearance with the face (module text, FACE): the outfit she has on goes into 9d26590d first, as for every look
    (characters._wear), then Save Garage's writer with the part 'face'."""
    return C._charlooks(b, C._wear(t, C._state(t, INV)), INV, ID, ['face'])


def _off_list(C, b, s, keep=frozenset()):
    """The tattoos that come off: every one Lucia wears (her parlours' and any other), but one with a kit in a look record the kept
    copy does not hold, and those of keep."""
    r = TT.read(b)['characters'].get(WHO) or {}
    if r.get('problem'):
        return []
    copied = {k for k in dict.fromkeys(C.FIVE + tuple(s['faces']))}
    outside = {x for k, kits in s['kits'].items() if k not in copied for x, _ in kits}
    worn = [h for part in ('have', 'otherHave') for h, v in sorted((r.get(part) or {}).items()) if v['worn']]
    return [h for h in worn if h not in outside and h not in keep]


def bought_since(was, kept, b):
    """The tattoos Lucia wears that were bought while this card was on (was: the look before this choice): the ones the copy's tattoo
    rows (kept) do not have. They stay when the card is picked again, as a hairstyle bought while a look is on stays: else the next
    "Back" could not give them back (only the copy's rows come back). Without a copy with tattoo rows: none."""
    if was != ID or not kept:
        return frozenset()
    r = TT.read(b)['characters'].get(WHO) or {}
    have = {x['item'] for x in kept['rows']}
    return frozenset(h for part in ('have', 'otherHave') for h, v in (r.get(part) or {}).items() if v['worn'] and h not in have)


def rest_on(C, b, txt, pick, keep=frozenset()):
    """The hair, the body and the tattoos, on the save b with the sections of txt (the face is on): -> ({section: text}, what was
    done). pick: the body sliders, {layer: kit or ''} (SHAPE, with what the page moved); keep: tattoos that stay on (bought_since)."""
    BB_, TT_ = _mods()
    cur = C._file(b, {k: v for k, v in txt.items() if v is not None})
    try:
        cur, hair = barber_shop.apply(BB_, cur, {WHO: {'style': STYLE, 'colour': COLOUR}})
        cur = C._file(cur, C._shape(C._section(cur), INV, pick))
        off = _off_list(C, cur, C._state(C._section(cur), INV), keep)
        if off:
            cur, _ = TT_.apply(cur, {'remove': [{'owner': WHO, 'item': h} for h in off]})
    except fl.FeatureError as e:
        raise _error(e)
    return {C.SEC: C._section(cur), C.INV: C._text_of(cur, C.INV)}, {'hair': bool(hair), 'tattoos': len(off)}


def on(C, b, s):
    """The look is on as the game keeps it (module text, WHAT THE GAME DID): head, eyes and lashes in every look record with a face,
    and the two barber rows of the card."""
    if not s['faces'] or any(not set(DRAWN) <= {x for x, _ in s['kits'][k]} for k in s['faces']):
        return False
    t = C._text_of(b, C.INV) or b''
    row = C._style(t, WHO)
    return bool(row) and row['item'] == STYLE and CR.rows(t, WHO).get('colour', {}).get('item') == COLOUR


# ---- the tattoo rows of the kept copy ----

def tattoo_copy(t):
    """Lucia's tattoo rows as the inventory text t holds them, to put back byte for byte: {'rows': [{'pos', 'row' (the token of each
    main-list column), 'at', 'entry' (its Items index and token), 'item', 'guid'}], 'n', 'items' (the main list's and Items'
    lengths), 'flags' {guid: '1' | '0'}, 'style': her hairstyle row in the same inventory (barber.style_row) or None}; None without
    any tattoo row, or with one not stored as the game stores one. The hairstyle row is kept here too because the card's goes and
    this one comes back with the tattoos, all in the places of this one inventory (rows_back)."""
    try:
        _, invs = guns._inventories(t)
        st, rows = TT._inventory(invs, WHO)
        if not rows:
            return None
        mem, cols = BB._inv_spans(t, WHO)
        toks = [items._array_tokens(t, cvs) for _, cvs, _ in cols]
        its = items._array_tokens(t, next(vs for k, vs, _ in mem if k == money.K_ITEMS))
    except (fl.FeatureError, money.SaveError, KeyError, ValueError, IndexError, TypeError, StopIteration):
        return None
    n = len(toks[0])
    if any(len(x) != n for x in toks):
        return None
    out = []
    for r in rows:
        at = [i for i, x in enumerate(its) if int(x) == (r['pos'] << 4) | 1]
        if len(at) != 1 or not 0 <= r['pos'] < n:
            return None
        row = [x[r['pos']].decode() for x in toks]
        if not all(BB.ROW_TOKEN.match(x) for x in row + [its[at[0]].decode()]):
            return None
        out.append({'pos': r['pos'], 'row': row, 'at': at[0], 'entry': its[at[0]].decode(), 'item': '%08x' % (r['item'] & fl.M32),
                    'guid': str(r['guid'])})
    style, _ = BB.style_row(t, WHO)
    return {'rows': out, 'n': n, 'items': len(its), 'flags': {str(r['guid']): '1' if st.eq.get(r['guid']) is True else '0' for r in rows},
            'style': style, 'sum': _inv_sum(t)}


def _inv_sum(t):
    """A short checksum of Lucia's inventory where the rows go back: the GUIDs of her main list in their order and her Items list. A
    row goes back "exactly" only when the inventory is that one again afterwards (rows_back)."""
    import hashlib
    mem, cols = BB._inv_spans(t, WHO)
    guids = next(items._array_tokens(t, cvs) for k, cvs, _ in cols if k == money.K_GUID)
    its = items._array_tokens(t, next(vs for k, vs, _ in mem if k == money.K_ITEMS))
    return hashlib.sha256(b','.join(guids) + b'|' + b','.join(its)).hexdigest()[:16]


def tattoo_copy_ok(x):
    """A kept tattoo_copy() as it comes from a file."""
    try:
        return isinstance(x, dict) and set(x) == {'rows', 'n', 'items', 'flags', 'style', 'sum'} and isinstance(x['rows'], list) and 0 < len(x['rows']) <= 400 \
            and isinstance(x['sum'], str) and len(x['sum']) == 16 and all(c in '0123456789abcdef' for c in x['sum']) \
            and (x['style'] is None or CL._row_copy_ok(WHO, x['style']) and (x['style']['n'], x['style']['items']) == (x['n'], x['items'])) \
            and all(type(x[k]) is int and 0 < x[k] < 1 << 24 for k in ('n', 'items')) and isinstance(x['flags'], dict) \
            and all(CL._row_copy_ok(WHO, dict(r, n=x['n'], items=x['items'])) for r in x['rows']) \
            and len({r['guid'] for r in x['rows']}) == len(x['rows']) and len({r['pos'] for r in x['rows']}) == len(x['rows']) \
            and all(isinstance(k, str) and v in ('0', '1') for k, v in x['flags'].items()) and {r['guid'] for r in x['rows']} <= set(x['flags'])
    except (TypeError, KeyError, AttributeError):
        return False


def _put_one(t, c, also):
    """The inventory text t with the kept row c back in its place, every token as it was; also: the kept rows that are still out
    (the places are counted without them). Save Garage's put_style (engine/sgx164/barber.py, by NotHGM, GPL-3.0) for a tattoo
    row, as colour_rows.put_back is for the colour's: fl.FeatureError('restore_mismatch') when the inventory is not the one the
    copy was made of; verify_failed when the result does not read back as asked."""
    import copy as cp
    dp, da = sum(1 for x in also if x['pos'] < c['pos']), sum(1 for x in also if x['at'] < c['at'])
    n_, items_ = c['n'] - len(also), c['items'] - len(also)
    pos, at = c['pos'] - dp, c['at'] - da
    entry = str((pos << 4) | 1) if c['entry'] == str((c['pos'] << 4) | 1) else c['entry']
    _, invs = guns._inventories(t)
    inv = invs[NTH]
    if any(str(r['guid']) == c['guid'] for r in guns._view(inv, WHO)['rows']):
        raise fl.FeatureError('restore_mismatch', 'tattoo row')
    mem, cols = BB._inv_spans(t, WHO)
    toks = [items._array_tokens(t, cvs) for _, cvs, _ in cols]
    ivs = next(vs for k, vs, _ in mem if k == money.K_ITEMS)
    its = items._array_tokens(t, ivs)
    if (len(cols) != len(c['row']) or any(len(x) != n_ - 1 for x in toks) or len(its) != items_ - 1
            or not 0 <= pos < n_ or not 0 <= at < items_):
        raise fl.FeatureError('restore_mismatch', 'tattoo row')
    new_its = [b'%d' % (((int(x) >> 4) + 1) << 4 | 1) if int(x) & 0xf == 1 and int(x) >> 4 >= pos else x for x in its]
    new_its.insert(at, entry.encode())
    t2 = t
    for (_, cvs, _), old, tok in reversed(list(zip(cols, toks, c['row']))):
        t2 = items._rewrite_array(t2, cvs, old[:pos] + [tok.encode()] + old[pos:])
    if ivs < cols[0][1]:
        t2 = items._rewrite_array(t2, ivs, new_its)
    else:                                    # Items after the main list: its span moved with the columns' new tokens
        t2 = items._rewrite_array(t2, next(vs for k, vs, _ in BB._inv_spans(t2, WHO)[0] if k == money.K_ITEMS), new_its)
    exp = cp.deepcopy(inv)
    for (ck, _, _), tok in zip(cols, c['row']):
        v = exp[guns.LISTS[0]][ck]
        (v if isinstance(v, list) else v['$data']).insert(pos, json.loads(tok))
    iv = exp[money.K_ITEMS]
    (iv if isinstance(iv, list) else iv['$data'])[:] = [int(x) for x in new_its]
    if guns._inventories(t2)[1][NTH] != exp or not BB._same_outside(t, t2, WHO):
        raise fl.FeatureError('verify_failed')
    return t2


def _put_rows(t, out, go, flags):
    """t with the kept rows `go` back in their places: out is every kept row that is out now (copies of one inventory, each with
    its 'n' and 'items'), go those of them that come back here; the others stay out (the places are counted without them). Then
    every tattoo row's flag as kept (flags {guid: '1' | '0'}). fl.FeatureError (restore_mismatch: the inventory changed since)."""
    go = sorted(go, key=lambda x: x['pos'])
    later = [x for x in out if x not in go]                  # out for good (they go back the game's way, or not at all)
    for i, c in enumerate(go):
        t = _put_one(t, c, go[i + 1:] + later)
    _, invs = guns._inventories(t)
    st, rows = TT._inventory(invs, WHO)
    setf = {r['pos']: flags[str(r['guid'])] == '1' for r in rows
            if str(r['guid']) in flags and (st.eq.get(r['guid']) is True) != (flags[str(r['guid'])] == '1')}
    t = TT._list1_flags(t, NTH, invs[NTH], setf)
    _, invs = guns._inventories(t)
    st, rows = TT._inventory(invs, WHO)
    have = {str(r['guid']): '%08x' % (r['item'] & fl.M32) for r in guns._view(invs[NTH], WHO)['rows']}
    if any(have.get(c['guid']) != c['item'] for c in go) or any(
            (st.eq.get(r['guid']) is True) != (flags[str(r['guid'])] == '1') for r in rows if str(r['guid']) in flags):
        raise fl.FeatureError('verify_failed')
    return t


def _put_last(t, row):
    """t with the kept hairstyle row back the way the game puts a bought one: after the last main-list row of her wardrobe, its Items
    entry after the last one of the wardrobe's rows (Save Garage's tattoos.py _places), the row's own tokens but for the wardrobe's
    place in the list of parents, which the game may have moved (as characters._put_row writes it); checked by barber.put_style."""
    _, invs = guns._inventories(t)
    inv = invs[NTH]
    st = items._State(inv, WHO)
    row_at, item_at = TT._places(inv, st)
    n, n_items = len(items._column(inv[guns.LISTS[0]][money.K_GUID])), len(items._column(inv[money.K_ITEMS]))
    toks = list(row['row'])
    toks[list(inv[guns.LISTS[0]]).index(money.K_PARENT)] = str(items._column(inv[money.K_PARENTS]).index(st.wardrobe))
    return BB.put_style(t, WHO, dict(row, row=toks, n=n + 1, items=n_items + 1, pos=row_at, at=item_at, entry=str((row_at << 4) | 1)))


def _put_game(t, rows):
    """t with the kept tattoo rows back where the game puts a bought one (after the wardrobe's last main-list row, Save Garage's
    tattoos.py _places), each with its own tokens but for the wardrobe's place in the list of parents, then the flag on the last
    tattoo row, as the game keeps it (tattoos.py _flag_plan). For an inventory that changed since the copy: the look records hold
    their kits already (the copy's), so only the rows go in, with their own GUIDs."""
    for c in rows:
        _, invs = guns._inventories(t)
        inv = invs[NTH]
        st = items._State(inv, WHO)
        if any(str(r['guid']) == c['guid'] for r in guns._view(inv, WHO)['rows']):
            raise fl.FeatureError('restore_mismatch', 'tattoo row')
        row_at, item_at = TT._places(inv, st)
        n, n_items = len(items._column(inv[guns.LISTS[0]][money.K_GUID])), len(items._column(inv[money.K_ITEMS]))
        toks = list(c['row'])
        toks[list(inv[guns.LISTS[0]]).index(money.K_PARENT)] = str(items._column(inv[money.K_PARENTS]).index(st.wardrobe))
        t = _put_one(t, dict(c, row=toks, pos=row_at, at=item_at, n=n + 1, items=n_items + 1, entry=str((row_at << 4) | 1)), [])
    _, invs = guns._inventories(t)
    st, trows = TT._inventory(invs, WHO)
    t = TT._list1_flags(t, NTH, invs[NTH], TT._flag_plan(st, trows, trows[-1]['pos']))
    _, invs = guns._inventories(t)
    st, trows = TT._inventory(invs, WHO)
    if [r for r in trows if st.eq.get(r['guid']) is True] != trows[-1:] or not {c['guid'] for c in rows} <= {str(r['guid']) for r in trows}:
        raise fl.FeatureError('verify_failed')
    return t


# ---- taking it off ----

def rows_back(C, b, txt, w, kept):
    """The inventory (and, for tattoos put back the game's way, PlayerAppearance) after this look came off: txt is {section: text}
    with PlayerAppearance already the own look's (or the start look's), w the choice (characters._wants), kept what was kept
    (characters._kept). -> what was done, for the log: {'tattoos': how many came back, 'tattoosWay': 'exact' | 'game' | None,
    'tattoosLeft': how many stay off}. Module text, THE WAY BACK."""
    BB_, TT_ = _mods()
    t = txt.get(C.INV) or C._text_of(b, C.INV)
    if not t:
        return {}
    mine = w['here'] and w['own']                            # this save's own copy: its rows are this save's own
    bad = (fl.FeatureError, KeyError, ValueError, IndexError, TypeError)
    # 1. the card's hairstyle row goes (the kept one comes back in 3.)
    row = C._style(t, WHO)
    krow = kept.get('row') if mine or 'row' in w['rest'] else None
    if row and row['item'] == STYLE and not (krow and (krow['item'], krow['guid']) == (row['item'], row['guid'])):
        try:
            t = BB_.cut_style(t, WHO)[0]
        except bad:
            pass
    krow = krow if krow and not C._style(t, WHO) else None
    # 2. the colour row: the kept item and number in place (the Barber changed only those two); a row the card added where this
    #    save's copy says there was none goes; without a copy of this save the own colour of the look records
    now = CR.rows(t, WHO).get('colour')
    if now and now['item'] == COLOUR:
        kc = kept.get('shades', {}).get('colour') if mine or 'shades' in w['rest'] else None
        krc = kept.get('colourRow') if mine or 'colourRow' in w['rest'] else None
        want = kc or krc and {'item': krc['item'], 'guid': krc['guid']}
        try:
            if want and (want['item'], want['guid']) != (now['item'], now['guid']):
                t = CR.put(t, WHO, {'colour': want})
            elif not want and mine:
                t = CR.cut(t, WHO)[0]
            elif not want:
                own = C._own_colours(INV, C._state(txt[C.SEC], INV)['kits']).get('colour')
                if own and own != COLOUR:
                    t = CR.put(t, WHO, {'colour': {'item': own, 'guid': None}})
        except bad:
            pass
    # 3. the rows that are out come back where they were, every token as it was: the kept hairstyle row and the tattoos, where the
    #    look records hold their kits again and the inventory is afterwards exactly the one the copy was made of (_inv_sum). Else
    #    the hairstyle row goes where the game puts a bought one (_put_last), and then the tattoo rows the same way, each with its
    #    own tokens, where the records hold their kits (_put_game); where they do not (the start look), each tattoo as the game
    #    writes a bought one (Save Garage's tattoos.py add: row and kit). Without tattoo rows kept (she had none): the hairstyle
    #    row as for every look (characters._put_row)
    tat = kept.get('tattoos') if mine or 'tattoos' in w['rest'] else None
    if tat:                                                  # (its hairstyle row is the one of the inventory the card started from)
        krow = tat['style'] if tat['style'] and not C._style(t, WHO) else None
    try:
        _, invs = guns._inventories(t)
        have = {str(r['guid']) for r in guns._view(invs[NTH], WHO)['rows']}
    except bad:
        have = None
    out = [dict(r, n=tat['n'], items=tat['items']) for r in tat['rows'] if have is None or r['guid'] not in have] if tat else []
    s = C._state(txt[C.SEC], INV)
    kits = {x for k in s['faces'] for x, _ in s['kits'][k]}
    way, done = None, []
    if tat and have is not None and (out or krow) and all(r['item'] in kits for r in out):
        try:
            t2 = _put_rows(t, out + ([krow] if krow else []), out + ([krow] if krow else []), tat['flags'])
            if _inv_sum(t2) == tat['sum']:
                t, way, done, krow = t2, 'exact', out, None
        except bad:
            pass
    if krow and not tat:                                     # no tattoo rows kept: as for every look, the very same place, else the nearest
        t = C._put_row(t, WHO, krow)
    elif krow:                                               # the inventory is another one: where the game puts a bought hairstyle row
        try:
            t = _put_last(t, krow)
        except bad:
            later = [x for x in out if x not in done]
            dp, da = sum(1 for x in later if x['pos'] < krow['pos']), sum(1 for x in later if x['at'] < krow['at'])
            pos = krow['pos'] - dp
            t = C._put_row(t, WHO, dict(krow, pos=pos, at=krow['at'] - da, n=krow['n'] - len(later), items=krow['items'] - len(later),
                                        entry=str((pos << 4) | 1) if krow['entry'] == str((krow['pos'] << 4) | 1) else krow['entry']))
    back = [r for r in out if r not in done and r['item'] in kits]
    if back and have is not None:                            # their kits are back (the copy's records): the rows, the game's way
        try:
            t = _put_game(t, back)
            way, done = way or 'game', done + back
        except bad:
            pass
    txt[C.INV] = t
    add = [r for r in out if r not in done and (TT.OFFER.get(int(r['item'], 16)) or {}).get('who') == WHO]
    if add:                                                  # no kit either (the start look): row and kit, as the game writes a bought one
        try:
            cur, _ = TT_.apply(C._file(b, {k: v for k, v in txt.items() if v is not None}), {'add': [{'owner': WHO, 'item': r['item']} for r in add]})
            txt[C.SEC], txt[C.INV] = C._section(cur), C._text_of(cur, C.INV)
            way, done = way or 'game', done + add
        except fl.FeatureError:
            pass
    return {'tattoos': len(done), 'tattoosWay': way, 'tattoosLeft': len(out) - len(done)} if tat else {'tattoos': 0}
