# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The clothes made for an NPC, as a choice in NPC swap (Save Garage 1.69.0, npcoutfits, EXPERIMENTAL). Asked for by the
owner after a player could put Mandy on but couldn't find the outfit she wears in a mission.

WHAT IT IS
  Every look of NPC swap (charlooks.PRESETS) holds the clothes its character has in the game ('outfit'). of() turns them
  into Custom hash pieces (charlookshash.py: part 'piece'), so the page stages them the way a typed hash is staged and
  "Put back" takes them off again. EXTRA holds outfits a look doesn't have: what a character wears in one mission.

WHAT IS LEFT OUT, AND SAID
  * A garment Save Garage has no drawing data for (charlooks.CUSTOM_CACHE): the game would not show it. Most are tops
    (NPC T-shirts, shirts, polos) and shorts. Their kinds are given ('missing'), so the page can name them.
  * What isn't clothing though an outfit lists it: body hair, lashes, nails, face piercings, hair, helper meshes.
  * A second garment on a place the game keeps one of (a player's own catalogue garments only).

THE PLAYER'S OWN CLOTHES (bare())
  A piece only takes the place of the garment on its own slot, so a bikini top would go under the T-shirt she has on.
  With 'bare' in the edit the character's own garments come off where the outfit brings one for that part of the body:
  AREAS says which slots each kind of piece clears. A part of the body the outfit has nothing for keeps what it has (an
  NPC whose T-shirt has no drawing data never leaves a character without a top), and underwear, watch, bracelet,
  necklace and earrings only go when the outfit has their own. Nothing leaves the wardrobe.

Not tested on a PS5 or an Xbox yet as whole outfits. The pieces of Mandy's Pipeworks outfit were found by chillybinn."""
import charlooks as L
import charlookshash as H
import items
import npcpiecedata

# what each piece covers -> the slots (charlookshash.SLOTS) of the player's own garments that come off for it
TOP = ('025dd593', 'f3c4b861', '022bd537', '106d71ba')          # top, shirt, jacket, sweater or hoodie
LOWER = ('7b3af719',)                                           # trousers, shorts or skirt
FEET = ('85fc2386', '74b680fb')                                 # shoes, socks
SWIM = ('2d09b655',)                                            # a swimsuit
AREAS = {'top': TOP + SWIM, 'lower': LOWER + SWIM, 'feet': FEET, 'full': TOP + LOWER + SWIM,
         'bra': TOP + SWIM, 'undies': LOWER + SWIM, 'hat': ('a037e99f',), 'glasses': ('671df70d',), 'mask': ('31ef8d0c',),
         'bag': ('f5da1b9e',)}
SLOT_AREA = {**{s: 'top' for s in TOP}, **{s: 'lower' for s in LOWER}, '85fc2386': 'feet', '2d09b655': 'full',
             '3edc3c10': 'bra', '75eb6957': 'undies', 'a037e99f': 'hat', '671df70d': 'glasses', '31ef8d0c': 'mask',
             'f5da1b9e': 'bag'}
LABEL_AREA = {'fullbody': 'full', 'dress': 'full', 'aprons': 'over'}
CLOTHES = {'top', 'lower', 'full', 'bra', 'undies'}
GROUP_AREA = {'tops': 'top', 'bottoms': 'lower', 'full': 'full'}
# not clothing: the category (charlookshash.where_of) or the model family (npcpiecedata) of what an outfit also lists
NOT_WORN = {'lashes', 'fingernails', 'hair', 'beard', 'Face Piercings', 'Body Piercings', 'Nipple Areola'}
NOT_FAMILY = ('bodyhair', 'leghair', 'armpithair', 'scextra', 'toenails', 'fingernails', 'piercings', 'hair', 'lashes', 'beard')

# (who, look id) -> outfits of one mission: {'id', 'name', 'kits': [(kit, state)], 'by'}. The same id never repeats.
EXTRA = {
    ('lucia', 'mandy'): [{
        'id': 'pipeworks', 'name': 'Pipeworks outfit', 'by': 'chillybinn',
        'kits': [('662d9bf7', L.BASE), ('191c995c', L.BASE), ('bcb9eef9', L.BASE), ('9690a6d0', L.BASE)]}],
}
_WHERE, _MODEL = {}, {}


def _where(kit):
    if kit not in _WHERE:
        _WHERE[kit] = H.where_of(kit)
    return _WHERE[kit]


def family(kit):
    e = npcpiecedata.PIECES.get(kit)
    return e[0].split('_')[0] if e and e[0] else ''


def worn_kind(kit):
    """Whether an outfit's kit is something to put on (not hair, lashes, nails, piercings or a helper mesh)."""
    w = _where(kit)
    f = family(kit)
    if f.startswith(NOT_FAMILY):
        return False
    if w and w['label'] in NOT_WORN:
        return False
    if w and w['part'] not in (None, 'piece'):
        return False
    return bool(f or (w and w['part'] == 'piece') or items.ITEMS.get(int(kit, 16), {}).get('k') == 'clothing')


def missing_kind(kit):
    """The kind of a garment that has no drawing data, for the page: 'top', 'lower', 'full', 'under', 'feet' or 'other'."""
    e = npcpiecedata.PIECES.get(kit)
    return {'tops': 'top', 'bottoms': 'lower', 'full': 'full', 'under': 'under', 'feet': 'feet'}.get(e[1] if e else '', 'other')


def pieces(who, kits):
    """([custom entry], [kind of each garment left out]) for an outfit's [(kit, state)], in its order."""
    out, missing, slots, seen = [], [], set(), set()
    for kit, state in kits:
        if kit in seen or not worn_kind(kit):
            continue
        seen.add(kit)
        v, _ = H.verdict(who, 'piece', kit)
        if kit not in L.CUSTOM_CACHE or v not in ('ok', 'unknown'):
            missing.append(missing_kind(kit))
            continue
        w = _where(kit)
        slot = H.piece_slot(kit, w['slot'] if w else None)
        fixed = H.piece_slot(kit, None) is not None          # a catalogue garment's own slot can't be changed
        if slot in slots:
            if fixed:
                missing.append(missing_kind(kit))
                continue
            slot = None                                      # beside the one there, as a typed hash without a slot
        if slot:
            slots.add(slot)
        e = {'part': 'piece', 'hash': kit}
        if slot and not fixed:
            e['slot'] = slot
        if v == 'unknown':
            e['anyway'] = True
        if state != L.BASE and state in H.states_of(kit):
            e['state'] = state
        out.append(e)
    return out[:H.MAX], missing


def of(p):
    """[{'id', 'name', 'custom', 'missing'}] of one look: its own clothes ('own', no name), then its EXTRA ones; only
    those that bring clothes (CLOTHES), as many characters list a watch or glasses and nothing else."""
    who, out = p['who'], []
    own = [tuple(x) for x in p.get('outfit') or p.get('npcOutfit') or []]
    for o in ([{'id': 'own', 'name': None, 'kits': own}] if own else []) + EXTRA.get((who, p['id']), []):
        got, missing = pieces(who, o['kits'])
        if any(covers(e['hash'], e.get('slot')) in CLOTHES for e in got):      # a watch or a hat alone is no outfit
            out.append({'id': o['id'], 'name': o['name'], 'custom': got, 'missing': missing,
                        **({'by': o['by']} if o.get('by') else {})})
    return out


def short(p):
    """read()'s 'wears' of a look, a string per outfit so that a thousand looks stay small:
    'id|name|by|missing kinds, comma separated|piece piece', a piece being hash[.state][:slot][!] (! unknown to the repo)."""
    return ['|'.join((o['id'], o['name'] or '', o.get('by') or '', ','.join(o['missing']), ' '.join(
        e['hash'] + ('.' + e['state'] if 'state' in e else '') + (':' + e['slot'] if 'slot' in e else '')
        + ('!' if e.get('anyway') else '') for e in o['custom']))) for o in of(p)]


def area(e):
    """The part of the body one entry of charlookshash.entries covers (a key of AREAS), or None."""
    return covers(e['kit'], e['slot']) if e['part'] == 'piece' else None


def covers(kit, slot=None):
    """The part of the body a garment covers: by its slot, else by its category or the kind of its model."""
    slot = slot or H.piece_slot(kit, None)
    if slot in SLOT_AREA:
        return SLOT_AREA[slot]
    w = _where(kit)
    if w and w['label'] in LABEL_AREA:
        return LABEL_AREA[w['label']]
    if w and w.get('slot') in SLOT_AREA:
        return SLOT_AREA[w['slot']]
    g = npcpiecedata.PIECES.get(kit)
    return GROUP_AREA.get(g[1]) if g else None


def bare(who, kits, custom):
    """The worn record's kits less the character's own garments where the entries bring something for that part of the
    body. Only catalogue clothes of this character on the slots AREAS names, never a kit the entries put on."""
    gone, mine, code = set(), {e['kit'] for e in custom}, items.WHO_CODE[who]
    for e in custom:
        if e['kit'] in L.CUSTOM_CACHE:                       # one the game may not draw uncovers nothing
            gone.update(AREAS.get(area(e), ()))

    def off(k):
        if k in mine or not H.HEX8.match(k or ''):
            return False
        x = items.ITEMS.get(int(k, 16))
        return bool(x and x.get('k') == 'clothing' and x.get('s') in gone and code in (x.get('c') or ''))
    return [x for x in kits if not off(x[0])]
