# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""The barber's hair for the Character Swap looks (Trial, editor 2.1.9; characters.py BARBER HAIR has the write and the way back).

WHY (the owner's PS5, 2026-12-19, BELLA TEST 1-6; scratchpad bella2/evidence)
  A look's own hair kit, written into the look records and the outfit worn with its drawing data (Save Garage's writer, every look
  of 2.1.8), drew as a bald head with a bandana: Save Garage 1.65.0's bella_npc15 and Mandy both did. The hair drew where it came
  from a barber hairstyle ROW with its colour row (TEST 2 and 5: "Long High-Volume Center Part" c803c0b1 with "Light Blonde"
  18661102, Save Garage's Barber with the Hair editor's item_over wrapper). After a save the game itself sets the base look's hair
  from those rows (H_game_saved_0102_after_TEST5). The JOH Hostess card (hostess.py) was the first look written so.

WHAT A LOOK GETS
  engine/look_hair_data.py (tools/gen_look_hair.py) names, for every look with hair of its own, the barber's hairstyle that comes
  closest to it (type, length, texture, parting of the game's hair model: hairlob_fr1_041_straight_l09 of Bella is the barber's
  "Straight Classic"), the barber's hair colour that comes closest by the colours' names, and for Jason the barber's beard and
  beard colour where the look has a beard. Every one is an item the barber sells, with its row. The look's own hair kit and its
  colour kits of the hair are not written; on Jason the barber's beard takes the place of the look's own (with_barber_beard). A look
  without hair of its own (the alien, the demons: 'hidden'), Niko Bellic's recipe and Donnie 2 stay as before (look_hair_data LEFT
  says why); the JOH Hostess card has its own (hostess.py)."""
from . import look_hair_data as D
import barber as BB

WHO = ('lucia', 'jason')
KINDS = ('style', 'colour', 'beard', 'beardColour')


def of(inv, look):
    """{kind: the barber's item id} for the look (only the kinds it gets), or None: the look is written as before."""
    v = D.LOOKS.get('%s/%s' % (WHO[inv], look)) if isinstance(look, str) else None
    return {k: x for k, x in zip(KINDS, v) if x} if v else None


def rows(inv, look):
    """{kind: item} of the barber's colour rows the look gives (colour_rows' kinds: 'colour', 'beardColour'; a beard colour's row
    holds the item the game writes for it, its 'rowItem'), {} for none."""
    bh = of(inv, look) or {}
    out = {}
    if bh.get('colour'):
        out['colour'] = bh['colour']
    if bh.get('beardColour'):
        out['beardColour'] = BB.BY_ID[WHO[inv]]['beardColour'][bh['beardColour']]['rowItem']
    return out


def kits(inv, look):
    """The kits the barber writes into the look records for the look: what each of its items is worn as (a beard's pieces, a beard
    colour's item kit and its four shades)."""
    out = set()
    for kind, item in (of(inv, look) or {}).items():
        o = BB.BY_ID[WHO[inv]][kind][item]
        out |= set(o.get('pieces') or [o['wears']]) | set(o.get('shades') or ())
    return out


def line(inv, look):
    """What the card's one line says: {'hair': 'Straight Classic, Bleach Blonde'}, for Jason with a beard also 'beard': 'Royale,
    Dark Chestnut Brown' (the barber's names, as the Hair editor shows them), and 'parts' {kind: name}: the page names only what goes
    into the save on the card (a colour, beard or beard colour only where the save has that row: money's 'hairRows'). None for a look
    without the barber's hair."""
    bh = of(inv, look)
    if not bh:
        return None
    hair = ', '.join(BB.name(bh[k]) for k in ('style', 'colour') if bh.get(k))
    beard = ', '.join(BB.name(bh[k]) for k in ('beard', 'beardColour') if bh.get(k))
    parts = {k: BB.name(v) for k, v in bh.items()}
    return dict({'hair': hair, 'beard': beard} if beard else {'hair': hair}, parts=parts)


def is_beard(who, kit):
    """A kit of a look's face that is its own beard or a beard colour's (Jason): written by the barber instead."""
    from . import new_looks
    import charlooks as CL
    return who == 'jason' and (kit in new_looks.BEARDS or CL._bkind(who, kit) in ('beard', 'beardColour', 'shade'))


def with_barber_beard(p, beard):
    """The look p for the writer with the barber's beard (Jason) in the place of its own: its face less its own beard and beard colour
    kits, and the kit the game wears for the barber's beard where its own beard was (the writer then keeps it there at every write:
    it is a piece of the face; the Barber gives the row, and the beard colour). Every other part as it is."""
    o = BB.BY_ID[p['who']]['beard'][beard]
    face, at = [], None
    for x in p['face']:
        if is_beard(p['who'], x[0]):
            at = len(face) if at is None else at
            continue
        face.append(x)
    at = len(face) if at is None else at
    have = {x[0] for x in face}
    return dict(p, face=face[:at] + [[k, '%08x' % BB.BASE] for k in o.get('pieces') or [o['wears']] if k not in have] + face[at:])
