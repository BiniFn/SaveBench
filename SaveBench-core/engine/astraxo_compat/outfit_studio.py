# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Outfit studio (Trial, 2026-12-10, the owner: "something very professional, like a dummy of Lucia and Jason ... mix and
match items, on the head, on the chest ... or like also full outfit ... save the outfit as preset").

READ ONLY. Everything the page's Outfit studio needs for one character in one call (POST /api/outfit_studio):

  places   the picker's tabs, by body place (head, face & neck, top, underwear, hands & wrists, legs, feet, extras), each
           with the wardrobe slots it holds. One piece per WARDROBE slot (the Outfit editor's slot_clash), not per place:
           layers stack inside a place (a jacket, upper_layer_06, over a top, upper_layer_02: 58% of Lucia's and 81% of
           Jason's outfits in 417 saves). Names: upper_layer_01 is "One-piece" and upper_layer_03 "Shirt (2nd layer)"
           (garments.json calls them One-pieces and Tops, money.py Base layer and Outer layer; the pieces there are
           bodysuits and boiler suits, and open shirts worn over a top).
  models   the character's garments (neon_outfits.garment_catalog), the colour versions of one model under one card
           (model = the picture stem <type>_<rig>_<style>). Each version: the catalogue index i, the item, the StateName
           the Outfit editor would write (the same choice as app._oe_pieces: seen in this save or on a PS5, else its
           model's, else Save Garage's guess), its name, owned / worn / story / watch / trial, and 'why' when the Outfit
           editor would not write it alone (its own Evidence.garment answer, unchanged, or story_garment / stall_locked for
           a story piece the character does not own: app._oe_guard and money.stall_lock; hideout_watch for a luxury watch,
           money.LUXURY_WATCHES, it does not own, app._oe_guard; watch: True for every such watch). Never listed: a 'dropped' piece
           (the game deletes it after a load), a piece that hides a whole outfit (equip.HIDES), the other character's
           pieces, and pieces the editor does not know for this character (unverified / unowned costume pieces).
  looks    ready-made whole looks, copied unchanged (garments and states as the game wrote them): what the character
           wears now, its saved outfits, the game's named outfits, the bundled Save Garage outfits and the presets.
           2026-12-11 (Trial): and the looks of the Outfits page's new views (neon_outfits.story_looks): kind 'story' (with
           group, its mission, in story order), 'modded' and 'costume'.
           A look that holds a costume piece or a dropped piece is copied whole; the check decides when one is changed.
           2026-12-11 (Trial): but a ready look (not what the character wears, not its saved outfits) leaves out body armour
           and the other pieces only an owner can wear that the character does not own, as Save Garage 1.57.0 writes it:
           'leftOut' names them.
  same     {'n' + the number of an outfit of the Outfits page that is not listed because a look with the same pieces is: that
           look's id}: its "See it in 3D" asks for an outfit by its number, also when it is what the character wears.
  others   name, slot and place of the look pieces that are no catalogue garment (costume pieces)
  slots    the outfit slots a look can be saved into (the Outfit editor's 11 less the hidden a1205245 and the one worn),
           and the name labels it may use.

Nothing here writes or decides what may be written: "Save as preset" hands the look to the Outfit editor (the page's
basket.oedit, /api/outfit_editor_check, then Prepare's 'outfitEditor'), which checks every piece again.
"""
import copy
import hashlib
import re

from . import money as M
from . import neon_outfits as N
import featurelib as fl
from . import money as sgmoney
import outfiteditor as OE
import outfitdata as D
try:                                      # 2026-12-16 (Outfit Studio 2, part A2): the ways of wearing real saves prove, joined
    from . import wear_proof# into Save Garage's wearstates before the first piece is judged here
    wear_proof.join()
except ImportError:                       # an engine without it judges as before
    pass

WHO = ('lucia', 'jason')
HIDDEN = 0xa1205245                       # the label slot the game's wardrobe never lists (outfits.HIDDEN)
GENERIC = '%08x' % OE.GENERIC
MAX_KITS = OE.MAX_KITS
WARN_PIECES = 11                          # players' own saved outfits never hold more (survey of 417 saves)

# (place, name, wardrobe slots in the order the picker shows them). Slots not named here go to 'extras'.
PLACES = (
    ('head', 'Head', ((0xa037e99f, 'Hat'), (0x31ef8d0c, 'Headwear, 2nd'), (0x54c8d2be, 'Headwear, 3rd'))),
    ('face', 'Face & neck', ((0x671df70d, 'Glasses'), (0x5f8d7725, 'Earrings & piercings'), (0x1078a25f, 'Headphones'),
                             (0xa94cdcc3, 'Necklace'))),
    ('top', 'Top', ((0x025dd593, 'Top'), (0xf3c4b861, 'Shirt (2nd layer)'), (0x106d71ba, 'Sweater & hoodie'),
                    (0x022bd537, 'Jacket'), (0xf3d6b88d, 'Vest & gilet'), (0x1023711e, 'One-piece'),
                    (0x9fd13851, 'Body armour'))),
    ('under', 'Underwear', ((0x3edc3c10, 'Bra & under top'), (0x75eb6957, 'Underwear'), (0x2d09b655, 'Swimsuit'))),
    ('hands', 'Hands & wrists', ((0xf5da1b9e, 'Gloves'), (0x01add2ee, 'Left wrist'), (0x0c065c44, 'Right wrist'),
                                 (0x259c49af, 'Rings'))),
    ('legs', 'Legs', ((0x7b3af719, 'Trousers & skirts'), (0x69705384, 'Legs, 2nd'))),
    ('feet', 'Feet', ((0x85fc2386, 'Shoes'), (0x74b680fb, 'Socks'))),
    ('extras', 'Extras', ()),
)
SLOT_PLACE = {s: p for p, _, ss in PLACES for s, _ in ss}
SLOT_NAME = {s: n for _, _, ss in PLACES for s, n in ss}
# pieces the Outfit editor never writes alone (its HARD_CODES): never offered as single pieces
NOT_OFFERED = ('hides_outfit', 'not_compatible', 'unverified_garment', 'unowned_garment', 'garment_dropped', 'bad_state')


def _hex(v):
    return '%08x' % (v & 0xffffffff)


def _place(slot):
    return SLOT_PLACE.get(slot, 'extras') if slot is not None else 'extras'


def _label(label):
    """garmentnames' 'Crewneck T-shirt, style 35, colour 62' or 'Classic Sneakers (White Mono), style 0, colour 2' -> the part
    before ', style' (display only)."""
    return re.sub(r',\s*style \d+.*$', '', label or '').strip()


def _model_name(label, fallback):
    """'Slim Crew Neck T-Shirt (White)' -> 'Slim Crew Neck T-Shirt'."""
    s = re.sub(r'\s*\([^()]*\)\s*$', '', _label(label))
    return s.strip() or fallback or ''


def _tone(label):
    """'Slim Crew Neck T-Shirt (White)' -> 'White', else None."""
    m = re.search(r'\(([^()]*)\)\s*$', _label(label))
    return m.group(1).strip() if m else None


def _clean(name):
    return re.sub(r'^garment_s01_|^garment_', '', name).replace('_', ' ') if isinstance(name, str) else name


_CACHE = {}                               # (sha1 of the save, nth) -> result: the page asks again on each visit


def studio(b, nth, r=None):
    """The same as build(b, nth), kept for the last few saves asked (a copy each time: the caller may change it). r: what
    OE.read(b) gives, when the caller has read it already (2026-12-12: outfit_builder reads it once for both parts)."""
    key = (hashlib.sha1(b).hexdigest(), nth)
    if key not in _CACHE:
        if len(_CACHE) >= 4:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = build(b, nth, r)
    return copy.deepcopy(_CACHE[key])


def build(b, nth, r=None):
    """The page's Outfit studio data for character nth (0 Lucia, 1 Jason) of save bytes b (see the module docstring).
    Raises what OE.read raises; a save whose outfits can't be read returns {'problem': ...} as OE.read says. r: what
    OE.read(b) gives, when the caller has read it already (only read here)."""
    if nth not in (0, 1):
        raise fl.FeatureError('bad_request')
    who = WHO[nth]
    r = OE.read(b) if r is None else r
    c = r['characters'][nth]
    out = {'who': who, 'n': nth, 'maxKits': MAX_KITS, 'warnPieces': WARN_PIECES, 'generic': GENERIC,
           'places': [{'id': p, 'name': name, 'slots': [{'slot': _hex(s), 'name': sn} for s, sn in ss]} for p, name, ss in PLACES],
           'models': [], 'looks': [], 'others': {}, 'slots': [], 'labels': [], 'problem': c.get('problem')}
    if c.get('problem'):
        return out
    s = fl.Save(b)
    t, inv = s.text(OE.SEC), s.text(sgmoney.SEC_INV)
    ev = OE._Evidence(t, inv, who)
    shown, model, guess = c.get('shown') or {}, c.get('modelStates') or {}, c.get('guessStates') or {}
    owned = set(c.get('owned') or [])
    try:
        ents, secs, *_ = M._load(b)
        stall = {x & 0xffffffff for x in (M.stall_lock(ents, secs).get(nth) or ())}
    except Exception:                    # noqa: BLE001 - the mission can't be read: every stall piece stays locked
        stall = {x & 0xffffffff for x in M.STALL_GARMENTS.get(nth, ())}

    def state_of(h):
        return (shown.get(h) or [None])[0] or model.get(h) or guess.get(h) or _hex(OE.BASE)

    models, order = {}, []
    for g in N.garment_catalog(nth):
        if g['dropped']:
            continue
        item = g['item'] & 0xffffffff
        h = _hex(item)
        st = state_of(h)
        why = ev.garment(item, int(st, 16))
        if any(x in NOT_OFFERED for x in why):
            continue
        x = ev.component(item, int(st, 16))
        slot = int(x['slot'], 16) if x.get('slot') else g['slot']
        have = h in owned
        code = None
        if not have and item in M.STORY_GARMENTS:
            code = 'stall_locked' if item in stall else 'story_garment'
        elif not have and item in M.LUXURY_WATCHES:
            # 2026-12-11 review (save-safety-2): a gang hideout gives this watch; owning it first can stop that hideout's
            # watch counting (the 0.6.5 rule). Not a plain piece: the Outfit editor refuses it (app._oe_guard).
            code = 'hideout_watch'
        elif why:
            code = why[0]
        parts = x.get('labelParts') or []
        label = _label(x.get('label')) or _clean(x.get('name')) or g.get('name')
        # the model: its picture stem, else its code less the colour, else its type and style, else its name less the colour
        key = g['pic'] or (re.sub(r'_\d+$', '', g['code']) if g.get('code') else None) \
            or ('%s|%s' % (parts[0], parts[1]) if len(parts) > 1 and parts[0] and parts[1] is not None else None) \
            or ('name|' + _model_name(label, '') if _model_name(label, '') else h)
        m = models.get((key, slot))
        if m is None:
            m = models[(key, slot)] = {'key': key, 'name': _model_name(label, g.get('name')) or 'Piece %s' % h, 'type': g.get('name'),
                                       'slot': _hex(slot), 'place': _place(slot), 'pic': g['pic'], 'v': []}
            order.append((key, slot))
        m['v'].append({'i': g['i'], 'id': h, 'state': st, 'name': label or m['name'], 'tone': _tone(label), 'code': g.get('code'), 'colour': g.get('colour'),
                       'owned': have, 'worn': bool(x.get('worn')), 'story': bool(g['story']), 'watch': item in M.LUXURY_WATCHES, 'trial': bool(g['trial']),
                       'why': code})
    for k in order:
        m = models[k]
        m['v'].sort(key=lambda v: (v['why'] is not None, not v['owned'], v['colour'] if isinstance(v['colour'], int) else 999, v['id']))
        out['models'].append(m)
    out['models'].sort(key=lambda m: (m['place'], m['slot'], all(v['why'] for v in m['v']), m['name'].lower()))
    known = {v['id'] for m in out['models'] for v in m['v']}

    seen = {}
    # 2026-12-11 (Trial; Save Garage 1.57.0, outfits.owned_only / OWNED_ONLY): a ready look of the game, the Outfits page or
    # a preset leaves out body armour and the other pieces only an owner can wear (neon_outfits.owner_only) that this
    # character does not own: an outfit with one did not show, and the Outfit editor refuses it. 'leftOut': those pieces.
    # When the wardrobe can't be read, all of them stay out, as in Save Garage.
    mine = {int(h, 16) for h in c['owned']} if c.get('owned') is not None else None

    def look(lid, name, kind, kits, pic=None, group=None, ready=False):
        out_ = [g for g, _ in kits if ready and (mine is None or (g & 0xffffffff) not in mine) and N.owner_only(g, nth)] if kits else []
        kits = [[_hex(g), _hex(st)] for g, st in kits if g not in out_]
        fp = frozenset(g for g, _ in kits)
        if not kits or len(kits) > MAX_KITS:
            return
        if fp in seen:                          # the same clothes once more: the Outfits page may ask for them by this id
            seen[fp].setdefault('also', []).append(lid)
            return
        seen[fp] = {'id': lid, 'name': name, 'kind': kind, 'kits': kits, 'pic': pic, **({'group': group} if group else {}),
                    **({'leftOut': [_hex(g) for g in dict.fromkeys(out_)]} if out_ else {})}
        for g, st in kits:
            if g not in known and g not in out['others']:
                x = ev.component(int(g, 16), int(st, 16))
                slot = int(x['slot'], 16) if x.get('slot') else None
                out['others'][g] = {'name': _label(x.get('label')) or _clean(x.get('name')) or 'Piece %s' % g,
                                    'slot': x.get('slot'), 'place': _place(slot)}
        out['looks'].append(seen[fp])

    cur = c.get('current') or {}
    look('worn', 'Wearing now', 'worn', [(int(k['id'], 16), int(k['state'], 16)) for k in cur.get('kits') or []])
    for k, sl in enumerate(c.get('slots') or []):
        if sl.get('kits'):
            look('s' + sl['slot'], sl.get('labelName') or 'Saved outfit %d' % (k + 1), 'saved',
                 [(int(x['id'], 16), int(x['state'], 16)) for x in sl['kits']])
    cat = N.catalog()
    for x in sorted((x for x in cat.get('named') or [] if x['nth'] == nth), key=lambda x: (bool(x['set']), x['ord'] if x['set'] == 'story' else x['n'])):
        look('n%d' % x['n'], ' · '.join(v for v in (x.get('name'), x.get('variant')) if v) or 'Game outfit', x['set'] or 'game', x['kits'], x.get('pic'), x['group'],
             ready=True)
    for o in D.OUTFITS:
        if o['who'] == who and o.get('name'):
            look('b' + o['id'], o['name'], 'game', [(int(g, 16), int(st, 16)) for g, st in o['kits']], ready=True)
    for p in cat.get('presets') or []:
        if p['nth'] == nth and not p['bodySet'] and p['i'] not in N.UNCENSORED and not p.get('adult') and p.get('name'):
            look('p%d' % p['i'], p['name'], 'preset', p['kits'], p.get('pic'), ready=True)

    worn = (cur.get('slot') or '').lower()
    for k, sl in enumerate(c.get('slots') or []):
        if int(sl['slot'], 16) == HIDDEN or sl.get('listed') is False or sl['slot'] == worn:
            continue
        out['slots'].append({'slot': sl['slot'], 'pos': k + 1, 'name': sl.get('labelName'), 'pieces': len(sl.get('kits') or []),
                             'empty': bool(sl.get('empty')) or (not sl.get('kits'))})
    out['labels'] = [{'hash': GENERIC, 'name': 'Outfit'}] + [l for l in c.get('labels') or [] if l['hash'] != GENERIC and l.get('name')]
    return out
