# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""The new Outfit editor's data (Trial, 2026-12-11, the owner on Save Garage's Outfit editor: "lets do the same and bring
everything ... inside our loader and even more organized and very user friendly"). READ ONLY: nothing here writes a save or
decides what may be written.

POST /api/outfit_studio {slot, who} (app.outfit_studio_read) keeps everything engine/outfit_studio.py gives and adds build()'s keys:

  cats    [{id, n}]          the picker's categories, in its order (npc: worn by other characters; a tile's own cat is never npc)
  subs    {cat: [{id, n}]}   the sub categories that hold something, in order ('more': the rest); a category with one kind has none
  tiles   one tile = one style of the game with its colours (Save Garage's garment families):
            k        its key, the same for every save            name       the game's name of the style
            cat, sub                                              words      what its model is (long sleeves, fingerless ...)
            slot     the wardrobe slot of its colours in this save, place its body place. slotGuess: true when no list says
                     the slot and it is the one of the other clothes of its kind (the Outfit editor compares known slots only).
                     2026-12-12: colours a save keeps at another slot (the vest in an armour locker) are a tile of their own,
                     k '<k>@<that slot>' (_by_slot)
            pic      the picture every one of its colours has (then no colour names one)
            npc      true: characters of the game wear it; by: their names (at most 8); find: more words a search finds it by
            v        its colours in the game's order: id, state (the way of wearing the Outfit editor would write), tone and rgb
                     (or null), why (null: the Outfit editor would write it; else its first reason, as outfit_studio gives it),
                     and only where they say something: code, pic, guess, owned, worn, story, watch, trial, sg, allow
                     guess  the colour's word was worked out by Save Garage, it is not the game's
                     pic    the stem of OUR picture (GET /pic/g/<stem>.webp): this colour's, else its style's
                     sg     this build may ask savegarage.dev for a picture (GET /pic/sg/<who>/<id>.webp; it can still be missing)
                     allow  why is unverified_garment or unowned_garment, and the Outfit editor's allowUnwritten lets it through
                            (2026-12-13, Trial: a costume or mission piece, the page marks it "Costume · Trial"): Save
                            Garage's check gives only 'unwritten_garment' with it, and our own check (app._oe_guard) lets
                            it in with it too. A piece that check keeps out gets its reason instead, never allow: one made
                            for the other body 'not_compatible' (so no colour), one only an owner can wear and the
                            character does not own 'hides_outfit'
                     name   (2026-12-13, with allow only) the piece's own name where it says more than its style's ("Police duty belt",
                            a colour of "Operation Savage Glory military belt"): the page finds it by that name and shows it
          never a colour made for the other character's body, nor (2026-12-11) one no console has shown on the character
          (neon_outfits.not_shown: the Outfit editor refuses it, not_shown)
  outfits all 11 outfit places in the save's order: slot, pos, name, label, flag, kits [[id, state]], listed (false: the game's
          wardrobe never shows it), worn, empty, unknown, lock (null, 'worn' or 'unknown': no change is possible)
  now     {slot, kits, over: [{id, off}]}    what the character wears; over: kept on top of the outfit, off: can be taken off
  pieces  {id: {name, tone, rgb, slot, place, cat, sub, pic, sg}}   the pieces of outfits, now, bare and looks no tile has
  bare    {kits, label, flag} or null        the game's bare look
  tips    {mask, armour, trunk, bare: [ids]}       of the pieces in this answer only
  space   {outfits: {used, max}, clothes: {used, max, usual, owned}, bytes}   clothes: the character's whole item list (clothes,
          guns, everything), as the game counts it; owned: the clothes in the wardrobe
  states  [{id, name}]   the ways of wearing a piece this save knows; name: plain words, null when nobody knows what it is
  ways    {id: [state id, ...]}   the ways the Outfit editor would write for a piece, only where there are two or more: those
          seen on it, and those the game's own outfits give it or its kind (a hoodie's hood, a T-shirt tucked in)

The categories are a port of Save Garage 1.57.0's (ui/app.js W3E_TOP, W3E_SUBS, W3E_EQUIP, W3E_WD_CAT, w3eCatOf1; Copyright (C)
2026 NotHGM, GPL-3.0 with the additional terms in NOTICE-SaveGarage). It knows a garment's body part from its 3D model list;
here that comes from the type word of the garment's own name, and from its readable name when it has none. Two changes for
a player's eye: denim shorts are shorts (not jeans), and a name that says plainly what the piece is wins over a type word that
says less (_NAMED: a tank on a T-shirt model, a romper on a dress model).
"""
import copy
import hashlib
import json
import os
import re
import sys
import threading

from . import money as M
from . import neon_outfits as N
from . import outfit_catalog as OC
from . import outfit_studio as ST
import equip
import featurelib as fl
import gamewardrobeitems
import garmentdrops
import garmentfamilies as GF
import garmentnames
import items
from . import money as sgmoney
import npcgarments
import outfitdata as D
import outfiteditor as OE
import tryonpieces
try:                                     # part A2 of Outfit Studio 2: the ways of wearing real saves prove (proof 'kind')
    from . import wear_proof
except ImportError:                      # an engine without it: no colour says proof
    wear_proof = None

WHO = ST.WHO
CATS = (('tops', 'Tops'), ('bottoms', 'Bottoms'), ('shoes', 'Shoes'), ('hats', 'Hats & masks'), ('glasses', 'Glasses'),
        ('jewellery', 'Jewellery'), ('under', 'Underwear & swim'), ('full', 'Full outfits'), ('other', 'Other'),
        ('npc', 'Worn by other characters'))
# the type words of each part: the first that matches names the sub category (Save Garage's W3E_SUBS, its order kept)
_SUBS = {
    'tops': (('jackets', 'Jackets', 'jacket|coat|blazer|bomber|parka|windbreaker|puffer|anorak'), ('gilets', 'Gilets', 'gilet|vest'),
             ('hoodies', 'Hoodies', 'hood'), ('sweat', 'Sweatshirts', 'sweat|jumper|sweater|cardigan|pullover'), ('crop', 'Crop Tops', 'crop'),
             ('tshirts', 'T-Shirts', 'tshirt|teeshirt'), ('tanks', 'Tank Tops', 'tank|camisole|singlet'), ('bras', 'Bras & Bikini Tops', 'bra|bikini'),
             ('shirts', 'Shirts', 'shirt|blouse|polo'), ('swim', 'Swimsuits', 'swim'), ('base', 'Base Layers', 'base|thermal'),
             ('corsets', 'Corsets & Lingerie', 'corset|lingerie|bodysuit|bustier')),
    'bottoms': (('shorts', 'Shorts', 'short'), ('skirts', 'Skirts', 'skirt'), ('jeans', 'Jeans', 'jean'),
                ('tights', 'Leggings & Tights', 'legging|tight|stocking|basebottoms'),
                ('under', 'Underwear', 'brief|boxer|thong|string|knicker|undie|panty'), ('trousers', 'Trousers', 'pant|trouser|chino|cargo|jogger|slack')),
    'full': (('dresses', 'Dresses', 'dress|gown'),
             ('jumpsuits', 'Jumpsuits & Overalls', 'jumpsuit|overall|boiler|coverall|onesie|scrub|romper|flightsuit|fullbody')),
    'feet': (('sneakers', 'Sneakers', 'sneaker|trainer|runner|skate'), ('boots', 'Boots', 'boot'), ('sandals', 'Sandals & Flip-flops', 'sandal|flip|slide'),
             ('socks', 'Socks', 'sock'), ('shoes', 'Shoes', 'shoe|loafer|heel|flat|pump|oxford|stiletto|slipon')),
    'acc': (('hats', 'Hats', 'hat|cap|beanie|helmet|bandana|visor'), ('glasses', 'Glasses', 'glass|shade|goggle|specs'),
            ('masks', 'Masks', 'mask|balaclava|gaiter'), ('neckwear', 'Neckwear', 'neckwear|necktie|bowtie|cravat|stethoscope'),
            ('neck', 'Necklaces', 'neck|chain|choker|scarf|pendant|tie'), ('ears', 'Earrings', 'earring|piercing|stud|hoop'),
            ('wrist', 'Watches & Bracelets', 'watch|bracelet|bangle|wrist'), ('gloves', 'Gloves', 'glove'), ('bags', 'Bags', 'bag|backpack|purse|satchel')),
    'equip': (('belts', 'Belts', 'belt|attachment|pouch'), ('holsters', 'Holsters', 'holster'), ('armour', 'Armour', 'armou?r|kevlar|plate'),
              ('badges', 'Badges & Patches', 'badge|patch')),
}
SUBS = {p: tuple((k, n, re.compile(r)) for k, n, r in xs) for p, xs in _SUBS.items()}
SUB_NAME = {k: n for xs in SUBS.values() for k, n, _ in xs}
# which of them a category's chips show, in order
CAT_SUBS = {'tops': ('jackets', 'gilets', 'hoodies', 'sweat', 'crop', 'tshirts', 'tanks', 'shirts', 'base'),
            'bottoms': ('jeans', 'shorts', 'skirts', 'tights', 'trousers'), 'shoes': ('sneakers', 'boots', 'sandals', 'socks', 'shoes'),
            'hats': ('hats', 'masks'), 'glasses': (), 'jewellery': ('neck', 'neckwear', 'ears', 'wrist'),
            'under': ('bras', 'under', 'swim', 'corsets'), 'full': ('dresses', 'jumpsuits'),
            'other': ('gloves', 'bags', 'belts', 'holsters', 'armour', 'badges')}
EQUIP = re.compile(r'holster|armou?r|kevlar|badge|patch|beltattachment|dutybelt|radio')
WD_CAT = {'tops': 'tops', 'bottoms': 'bottoms', 'shoes': 'feet', 'hats': 'acc', 'glasses': 'acc', 'jewellery': 'acc', 'piercings': 'acc',
          'underwear': 'under', 'bags': 'acc'}
# where a garment goes that no list gives a category, by its type word (Save Garage reads it from its 3D models); the
# parts of the end without '^' are for a readable name ('Sports shorts'), which has no type word at its start
PARTS = tuple((p, re.compile(r)) for p, r in (
    ('full', r'^(dress(?!ing|pant|shirt)|fullbody|costumebondage|jumpsuit|coverall|romper|hospitalgown)'),
    ('under', r'^(undies|bra(?!celet)|bikini|lingerie|swimsuit|tapepasties|thong|bodice)'),
    ('feet', r'^(shoe|boot|sock|sneaker)|boots$|shoes'),
    ('acc', r'^(hat|helmet|mask|wrap|bandana|shades|specs|goggles|glove|watch|bracelet|necklace|neckwear|piercing|backpack|camerahelmet|schelmet)|goggles|waistbag'),
    ('tops', r'^(jacket|coat|gilet|hoodie|sweat|tshirt|shirt|tanktop|basetop|blazer|scuppergarment)|jacket|shirt|tanktop|top$|toplayer|blazer|straptop'),
    ('bottoms', r'^(pants|shorts|skirt|basebottom|jeans)|jeans|trousers|shorts|leggings')))
# (the sub category the type word gave, what the readable name says, the category and sub category it is then)
_NAMED = tuple((a, re.compile(r, re.I), to) for a, r, to in (
    (('tshirts',), r'\btank$', ('tops', 'tanks')), (('tshirts',), r'\bcrop top$', ('tops', 'crop')), (('tshirts',), r'\bsweatshirt$', ('tops', 'sweat')),
    (('more',), r'\bjersey$', ('tops', 'tshirts')), (('tights', 'jeans'), r'\b(shorts|cutoffs)$', ('bottoms', 'shorts')),
    (('trousers',), r'\bjeans$', ('bottoms', 'jeans')), (('dresses',), r'\b(jumpsuit|romper)$', ('full', 'jumpsuits')),
    (('hats',), r'\bmask$', ('hats', 'masks')), (('under',), r'\bonesie$', ('full', 'jumpsuits')), (('under',), r'\b(bathrobe|towel)$', ('under', 'more'))))
# the readable name is wrong for what the piece is: Lucia's Dirt Bike helmet ('Dirt Bike jacket'), and headphones of Jason the
# game itself calls 'Topolski 15 Jersey'. By their 3D model's type word and their wardrobe slot
_NAME = {'dbde4a3f': 'Motocross helmet', 'a4d436fa': 'Headphones'}
# plain words for the ways of wearing the engine has a word for (equip.STATES); no word here: the page says 'Way 2'
WAYS = {'base': 'Usual', 'down': 'Down', 'raised': 'Raised', 'open': 'Open', 'hooddown': 'Hood down', 'hoodup': 'Hood up', 'hatcapbackwards': 'Backwards',
        'no_belt': 'No belt', 'tucked_short_tshirt': 'Tucked in', 'tucked_mid_tshirt': 'Tucked in, medium', 'tucked_long_tshirt': 'Tucked in, long'}
# no clothes: hair, nails, skin and look settings. Never a tile (an outfit that holds one names it under 'pieces'), but for
# the pieces Save Garage offers to try on (Lucia's demon claws)
_NO_TILE_TYPE = re.compile(r'^(hair|fingernails|toenails|beard|eyebrow|makeup)')
_NO_TILE_NAME = re.compile(r'^hair\b|hair colour|look setting|no mesh|buzz cut|slick back|goatee|nudist|^piece [0-9a-f]{8}$', re.I)
DROPPED = {'%08x' % (g & 0xffffffff) for g in garmentdrops.DROPPED} - {'%08x' % (g & 0xffffffff) for g in tryonpieces.DROPPED_OK}
MESH = ('fingerless', 'long sleeves', 'short sleeves', 'sleeveless')


def _item(h):
    """The catalogue's row of a piece of clothing, {} for anything else."""
    e = items.ITEMS.get(int(h, 16))
    return e if e and e['l'] == 4 else {}


def type_word(h):
    """A garment's type word ('hoodiepullover'): from its own name, else its family's model, else ''."""
    m = re.match(r'garment_s01_([a-z]+)_', _item(h).get('n') or '')
    f = GF.family(h)
    return m.group(1) if m else (f and f['type']) or ''


def categorize(h, label=''):
    """(category, sub category) of a garment: its type word's (_by_type), unless its readable name says more (_NAMED)."""
    c, name = _by_type(h, label), _NAME.get(h) or _name(label)
    return next((to for a, rx, to in _NAMED if c[1] in a and (c[0] != 'other') and rx.search(name)), c)


def _by_type(h, label=''):
    """(category, sub category) of a garment: Save Garage's w3eCatOf (see the module docstring). Display only."""
    t, cat = type_word(h), _item(h).get('cat')
    if cat and _NO_TILE_TYPE.match(t):                           # a name that can't be right: the catalogue's word is
        t = ''
    words = t or re.sub(r'[^a-z]', '', ST._label(label).lower())  # no type word: its readable name, letters only

    def sub(part):
        return next((k for k, _, rx in SUBS[part] if rx.search(words)), 'more')

    def under():
        return 'bras' if re.search('bra|bikinitop|racerback|pasties', words) else 'swim' if 'swimsuit' in words \
            else 'corsets' if re.search('corset|lingerie|bustier|bodice', words) else 'under'

    x = items.TRY_ON.get(h)
    if x:                                                        # a try-on piece brings its category
        top = x.get('cat') or 'full'
        part = {'shoes': 'feet', 'hats': 'acc', 'glasses': 'acc', 'other': 'equip' if EQUIP.search(words) else 'acc'}.get(top, top)
        s = x.get('sub') or (under() if top == 'under' else sub(part) if part in SUBS else 'more')
        return top, s if s in CAT_SUBS.get(top, ()) else 'more'
    derived = next((p for p, rx in PARTS if rx.search(words)), None)
    if EQUIP.search(words):
        part = 'equip'
    elif 'sock' in words:
        part = 'feet'
    elif derived == 'full' and cat in (None, 'tops', 'bottoms', 'underwear') and (t or not cat):
        part = 'full'
    elif cat in (None, 'bottoms', 'underwear') and re.search('basebottoms|legging', words):
        part = 'bottoms'
    else:
        part = WD_CAT.get(cat) or derived or 'other'
    if part == 'under':
        return 'under', under()
    if cat == 'hats':
        return 'hats', 'masks' if re.search('mask|balaclava|gaiter', words) else 'hats'
    if cat == 'glasses':
        return 'glasses', 'more'
    if cat == 'piercings':
        return 'jewellery', 'ears'
    if cat == 'jewellery':
        s = 'more' if words.startswith('rings') else 'wrist' if words.startswith(('bracelet', 'watch')) else next((k for k, _, rx in SUBS['acc'] if rx.search(words)), 'wrist')
        return 'jewellery', s if s in CAT_SUBS['jewellery'] else 'more'
    if part == 'acc' and words.startswith(('bracelet', 'watch')):     # as the jewellery rule above, for a colour without a
        return 'jewellery', 'wrist'                                   # catalogue row (1.57.0's new ones): a chain bracelet is no necklace
    if part == 'other':
        return 'other', 'more'
    if part == 'equip':
        return 'other', sub('equip')
    s = sub(part)
    if part == 'tops':
        return ('under', s) if s in ('bras', 'swim', 'corsets') else ('tops', s)
    if part == 'bottoms':
        return ('under', 'under') if s == 'under' else ('bottoms', s)
    if part == 'feet':
        return 'shoes', s
    if part == 'full':
        return 'full', s
    if re.search('mask|balaclava|gaiter', words):                # 'helmet' and 'cap' come first in the list above
        s = 'masks'
    top = 'hats' if s in ('hats', 'masks') else 'glasses' if s == 'glasses' else 'jewellery' if s in CAT_SUBS['jewellery'] else 'other'
    return top, s if s in CAT_SUBS[top] else 'more'


_ITEM_PICS = None


def item_pics():
    """engine/rims/clothes_items.json, loaded once: {item id: picture stem}, only stems clothes.json lists ({} without the file)."""
    global _ITEM_PICS
    if _ITEM_PICS is None:
        d = {}
        try:
            base = getattr(sys, '_MEIPASS', None)
            root = os.path.join(base, 'engine') if base else os.path.dirname(os.path.abspath(__file__))
            with open(os.path.join(root, 'rims', 'clothes_items.json'), encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            pass
        have = N.pics()
        _ITEM_PICS = {k: v for k, v in d.items() if re.fullmatch(r'[0-9a-f]{8}', k) and isinstance(v, str) and v and have.get(v)} if isinstance(d, dict) else {}
    return _ITEM_PICS


def _look(h, g=None):
    """What never changes with the save, for one piece: {label, tone, rgb, guess, pic, cat, sub}. g: our catalogue's row."""
    label = _label_of(h, g)
    v = GF.VARIANTS.get(h)
    tone = (v and v[1]) or ST._tone(label)
    if tone and not (v and v[1]):                                # the brackets of a readable name are not always a colour
        tone = re.sub(r'^(mascot )?costume, ', '', tone, flags=re.I)
        tone = None if re.search(r'\b[0-9a-f]{8}$|^costume$|^likely', tone, re.I) else tone[:1].upper() + tone[1:]
    if tone and v and v[1] and v[2] != 'game':
        tone = tone[:1].upper() + tone[1:]
    f = GF.family(h)
    # 2026-12-11: clothes_items.json knows every piece with a picture; the older ways below it gave wrong ones (leggings for
    # two bike shorts, an empty picture for an earring), so they only count where that file is missing
    pic = (item_pics().get(h) if item_pics() else (g or {}).get('pic') or N._item_pic(int(h, 16)) or (f and N._pic(f['model']))) or None
    cat, sub = ('other', 'more') if _not_clothes(h, label) else categorize(h, label)
    return {'label': label, 'tone': tone or None, 'rgb': v[3] if v and v[3] else None, 'guess': bool(v and v[1] and v[2] == 'derived'),
            'pic': pic, 'cat': cat, 'sub': sub}


def _label_of(h, row=None):
    """A piece's readable name: garmentnames', else (2026-12-16, catalog audit F2: Lucia's Bandana headband fe12bff8 and
    Classic Foam Slides d6c55241, owned in 22 and 133 real saves, had no tile) our catalogue's or the game's item database's
    name (outfit_catalog.fallback_name), else ''. row: our catalogue's row of it."""
    return garmentnames.label(int(h, 16)) or OC.fallback_name(h, row) or ''


def _name(label):
    """The style's name in a readable name: outfit_studio's, less a ', colour 4' the label ends with."""
    return ST._model_name(re.sub(r',\s*(style|colour|variant) \d+.*$', '', label or ''), '')


def _own_name(h, label, style):
    """A colour's own name when it has a word its style's name has not (a model number and an open bracket left out), else
    None: 'Police duty belt' in the style 'Operation Savage Glory military belt'."""
    n = _NAME.get(h) or re.sub(r', model \d+$', '', re.sub(r'\s*\([^()]*$', '', _name(label) or '')).strip()
    words = lambda x: set(re.findall(r'\w+', x.lower()))
    return n if n and not re.search(r'costume piece$|^piece\b', n, re.I) and words(n) - words(style) else None


def _not_clothes(h, label):
    if h in items.TRY_ON:
        return False
    return bool(_NO_TILE_NAME.search(label or 'Piece ' + h) or _item(h).get('cat') == 'cosmetics'
                or (_NO_TILE_TYPE.match(type_word(h)) and not _item(h).get('cat')))


_STATIC = {}
# 2026-12-16 (Outfit Studio 2): what is worked out once may be asked for by the app's warm-up thread (warm) and a request at
# the same moment: the second caller waits for the first and takes its answer
_LOCK = threading.RLock()


def static(nth):
    """Character nth's styles, worked out once: {'tiles': [{k, name, cat, sub, words, npc, by, find, ids, slot (guessed from
    its kind, hex or None), col (2026-12-16: its collections, outfit_catalog)}], 'look': {id: _look}, 'own': {id: our
    catalogue's row}, 'other': ids of the tiles made for the other character's body, 'only': ids of the tiles only an owner
    can wear, 'names': {id: its own name, where that says more than its style's} (the three 2026-12-13: build's colour)}."""
    if nth in _STATIC:
        return _STATIC[nth]
    with _LOCK:
        if nth not in _STATIC:
            _STATIC[nth] = _static(nth)
    return _STATIC[nth]


def _static(nth):
    who = WHO[nth]
    own = {'%08x' % (g['item'] & 0xffffffff): g for g in N.garment_catalog(nth)}
    fams = {k: list(f[6]) for k, f in GF.FAMILIES.items() if f[0] == who}
    at = {h for xs in fams.values() for h in xs}
    for h in own:                                                # a piece of ours no family has: a style of its own
        if h not in at:
            fams['%s:i%s' % (who[0].upper(), h)] = [h]
    # a style whose colours have no model name stands in the table once a colour ('L:i<item>:<style>', 'L:d<drawable>...'):
    # it joins the family of the game's same style, the one of its model number when there are more. One tile a style
    # (never two wardrobe slots in one tile: split flared leggings come in two)
    def slot_of(k):
        return next((s for s in (equip._kit_slot(int(h, 16), {}) for h in fams[k]) if s is not None), None)
    whole, loose = {}, {}
    for k in sorted(fams):
        f = GF.FAMILIES.get(k)
        name = (f and f[4]) or _name(_label_of(fams[k][0], own.get(fams[k][0])))
        if re.match(r'[LJ]:[id][0-9a-f]{8}(:|$)', k):
            loose.setdefault(name, []).append(k)
        elif f and f[4]:
            whole.setdefault(name, []).append(k)
    for name, ks in loose.items():
        kept = []                                                # its loose ones that stay a style of their own
        if not name or ' piece' in name or name not in whole and not all((GF.FAMILIES.get(k) or [None] * 5)[4] for k in ks):
            continue
        for k in ks:
            style = (garmentnames.parts(int(fams[k][0], 16)) or [None] * 2)[1]
            near = [w for w in whole.get(name, ()) if isinstance(style, int) and w.split(':')[1].endswith('_%03d' % style)]
            to = near[:1] or ([max(whole[name], key=lambda w: len(fams[w]))] if name in whole else [])
            to = next((w for w in to + kept if slot_of(k) in (None, slot_of(w))), None)
            if to:
                fams[to] = fams[to] + fams.pop(k)
            else:
                kept.append(k)
    look, tiles = {}, []
    for k, xs in fams.items():
        xs = [h for h in xs if not own.get(h, {}).get('dropped')]
        for h in xs:
            look[h] = _look(h, own.get(h))
        xs = [h for h in xs if not _not_clothes(h, look[h]['label'])]
        if not xs:
            continue
        f = GF.FAMILIES.get(k)
        name = _NAME.get(xs[0]) or (f and f[4]) or next((x for x in (_name(look[h]['label']) for h in xs) if x), '') or 'Piece %s' % xs[0]
        c = {}
        for h in xs:
            c[(look[h]['cat'], look[h]['sub'])] = c.get((look[h]['cat'], look[h]['sub']), 0) + 1
        cat, sub = max(c, key=lambda x: (c[x], x[1] != 'more'))
        by, find = [], set()
        for h in xs:
            x = items.TRY_ON.get(h)
            for n in npcgarments.WORN_BY.get(h, []) + npcgarments.SAME_MODEL.get(h, []) + (tryonpieces.BY_ID.get(h) or {}).get('worn', []):
                if n not in by:
                    by.append(n)
            find.update((x or {}).get('words', ()))
            v = GF.VARIANTS.get(h)
            if v and v[5] and v[5] not in (look[h]['tone'] or '').lower():
                find.add(v[5])
        # 2026-12-16 (Outfit Studio 2): the plain words of its type its name lacks (a search for "balaclava" or "cargo"
        # finds it), after the old words; and its collections
        types = [type_word(h) for h in xs]
        find = sorted(find) + [w for w in OC.plain_words(types, name) if w not in find]
        tiles.append({'k': k, 'name': name, 'cat': cat, 'sub': sub, 'words': [w for w in (f[5] if f else []) if w in MESH], 'ids': xs,
                      'npc': bool(by) or any(h in items.TRY_ON for h in xs), 'by': by[:8], 'find': find, 'slot': None,
                      'col': OC.collections(types, name)})
    # the slot of a piece no list gives one: that of its type, else of its sub category, when nearly all of them share it
    count = {}
    for t in tiles:
        for h in t['ids']:
            s = equip._kit_slot(int(h, 16), {})
            if s is not None:
                for key in (('type', type_word(h)), (t['cat'], t['sub'])):
                    n = count.setdefault(key, {})
                    n[s] = n.get(s, 0) + 1
    for t in tiles:
        for key in (('type', type_word(t['ids'][0])), (t['cat'], t['sub'])):
            n = count.get(key) if key[1] and key[1] != 'more' else None
            if n and max(n.values()) >= 0.9 * sum(n.values()):
                t['slot'] = ST._hex(max(n, key=n.get))
                break
    tiles.sort(key=lambda t: (re.sub(r'\W+', ' ', t['name']).strip().lower(), t['k']))
    # 2026-12-13 (Trial, costume pieces): the pieces the Outfit editor's own check (app._oe_guard) keeps out of a place with
    # Allow, whatever Save Garage's check says there: one made for the other character's body (lookcodes.body_of, the game's
    # own name of it: Lucia's nine piercings of Jason's model, piercinginv..._mr1_) and one only an owner can wear
    # (neon_outfits.owner_only: body armour). build() never offers one of them with Allow (colour). lookcodes costs about
    # 0.3 s once (its sharecodes): here, with the rest of what is worked out once
    from . import lookcodes
    every = [h for t in tiles for h in t['ids']]
    other = frozenset(h for h in every if lookcodes.body_of(int(h, 16)) not in (None, who))
    only = frozenset(h for h in every if N.owner_only(int(h, 16), nth))
    names = {h: n for t in tiles for h in t['ids'] for n in [_own_name(h, look[h]['label'], t['name'])] if n}
    return {'tiles': tiles, 'look': look, 'own': own, 'other': other, 'only': only, 'names': names}


def ids(who):
    """Every item id the Outfit editor can show for a character ('lucia' or 'jason'): its tiles and its looks' pieces."""
    out = {h for t in static(WHO.index(who))['tiles'] for h in t['ids']}
    out.update(g for o in D.OUTFITS if o['who'] == who for g, _ in o['kits'])
    return out


def _sg(who):
    """The ids savegarage.dev may be asked for a picture of, in this build (empty when its switch is off)."""
    try:
        from . import sgpics
        if sgpics.on():
            return {h for h in sgpics.allowed(who) if (who, h) not in sgpics._MISSING}
    except Exception:                    # noqa: BLE001 - pictures only
        pass
    return frozenset()


def _items_count(inv, nth):
    try:
        return len(M._data(M._invs(inv)[nth][N.K_ITEMS]))
    except Exception:                    # noqa: BLE001 - a number to show only
        return None


def _by_slot(T, v, rowmap):
    """A tile of static() in one save: [(key, slot, slotGuess, its colours)], one entry a wardrobe slot its colours v are at.
    2026-12-12: a colour is at the slot the engine gives it in this save (equip._kit_slot: the character's wardrobe row for
    it, else the catalogue's), the slot the Outfit editor checks (one piece a wardrobe slot) and outfit_studio files it
    under. A save can keep one colour of a style at another slot than the rest (the armour vest in a locker,
    slotid_locker_armor_01; a bangle on the other wrist): that colour gets a tile of its own, key '<key>@<slot>', and the
    slot of most of the style's colours in the catalogue keeps the key (one wardrobe slot a tile, as static() joins styles).
    A colour no list gives a slot stays in that first tile. When no colour has a slot: the one of the style's other
    pieces, else the one of its kind (a guess)."""
    at = {y['id']: equip._kit_slot(int(y['id'], 16), rowmap) for y in v}
    known = list(dict.fromkeys(s for s in at.values() if s is not None))
    if not known:
        slots = {}
        for h in T['ids']:
            s = equip._kit_slot(int(h, 16), rowmap)
            if s is not None:
                slots[s] = slots.get(s, 0) + 1
        slot = max(slots, key=slots.get) if slots else int(T['slot'], 16) if T['slot'] else None
        return [(T['k'], slot, slot is not None and not slots, v)]
    usual = [equip._kit_slot(int(h, 16), {}) for h in T['ids']]
    first = max(known, key=lambda s: (usual.count(s), sum(x == s for x in at.values())))
    return [(T['k'], first, False, [y for y in v if at[y['id']] in (first, None)])] \
        + [('%s@%s' % (T['k'], ST._hex(s)), s, False, [y for y in v if at[y['id']] == s]) for s in known if s != first]


_CACHE = {}


def studio(b, nth):
    """What /api/outfit_studio answers: outfit_studio.studio(b, nth) with build()'s keys. The last few saves are kept; the
    added part is the kept one itself (the route only sends it, nobody changes it). 2026-12-12 (speed): the save's
    outfits are read once (OE.read) for outfit_studio's part and ours; two reads were a sixth of a first answer."""
    key = (hashlib.sha1(b).hexdigest(), nth)
    add = _CACHE.get(key)
    r = OE.read(b) if add is None and nth in (0, 1) else None
    d = ST.studio(b, nth, r)
    if add is None:
        add = build(b, nth, d, r)
        if len(_CACHE) >= 4:
            _CACHE.pop(next(iter(_CACHE)), None)
        _CACHE[key] = add
    return dict(d, **add)


def build(b, nth, d=None, r=None):
    """The new Outfit editor's keys (module docstring) for character nth of save bytes b. d: outfit_studio.studio's answer.
    r: what OE.read(b) gives, when the caller has read it (only read here)."""
    d = ST.studio(b, nth, r) if d is None else d
    who = WHO[nth]
    out = {'cats': [{'id': k, 'n': n} for k, n in CATS], 'subs': {}, 'tiles': [], 'outfits': [], 'now': None, 'pieces': {}, 'bare': None,
           'tips': {'mask': [], 'armour': [], 'trunk': [], 'bare': []}, 'space': {'outfits': None, 'clothes': None, 'bytes': len(b)},
           'states': [], 'ways': {}, 'collections': [], 'fit': OC.fit(nth)}
    if d.get('problem'):
        return out
    r = OE.read(b) if r is None else r
    c = r['characters'][nth]
    out['states'] = [{'id': x['hash'], 'name': WAYS.get(x['name'])} for x in c.get('states') or []]
    s = fl.Save(b)
    t, inv = s.text(OE.SEC), s.text(sgmoney.SEC_INV)
    ev = OE._Evidence(t, inv, who)
    shown, model, guess = c.get('shown') or {}, c.get('modelStates') or {}, c.get('guessStates') or {}
    owned, worn, S, sg = set(c.get('owned') or []), {'%08x' % g for g in ev.worn}, static(nth), _sg(who)
    today = {v['id']: v for m in d['models'] for v in m['v']}
    kind = ((getattr(wear_proof, 'KIND', None) or {}).get(who) or frozenset()) if wear_proof is not None else frozenset()

    def colour(h, L=None):
        """One colour of a tile, as the docstring says (2026-12-16: and a piece of 'pieces', L: its _look)."""
        g, L, v0 = int(h, 16), L or S['look'][h], today.get(h)
        if v0:
            st, why = v0['state'], v0['why']
        else:
            st = (shown.get(h) or [None])[0] or model.get(h) or guess.get(h) or (tryonpieces.BY_ID.get(h) or {}).get('state') or ST._hex(OE.BASE)
            codes = ev.garment(g, int(st, 16))
            why = codes[0] if codes else None
            if h not in owned and g in M.STORY_GARMENTS:
                why = 'story_garment'
            elif h not in owned and g in M.LUXURY_WATCHES:
                why = 'hideout_watch'
            if why is None and h in DROPPED:                     # the PS5 deletes it after a load: not offered today either
                why = 'garment_dropped'
        e = {'id': h, 'state': st, 'tone': L['tone'], 'rgb': L['rgb'], 'why': why}
        row = S['own'].get(h) or {}
        allow = why in ('unverified_garment', 'unowned_garment') and h not in DROPPED and ev.garment(g, int(st, 16), allow=True) == ['unwritten_garment']
        # 2026-12-13 (Trial, costume pieces): allow only where the Outfit editor's own check lets it in with Allow too
        # (app._oe_guard, lookcodes.stays_out): else that check's reason, as it would refuse it on saving
        other = h in S['other'] if h in S['look'] else _body_of(g) not in (None, who)
        only = h in S['only'] if h in S['look'] else N.owner_only(g, nth)
        if allow and other and g not in ev.states and g not in ev.story_states:
            e['why'], allow = 'not_compatible', False          # made for the other body (the game never put it on this one)
        elif allow and only and h not in owned:
            e['why'], allow = 'hides_outfit', False            # only an owner can wear it: shown with that reason
        # 2026-12-16 (Outfit Studio 2): lay, the two that may share one wardrobe slot (outfiteditor TIGHTS UNDER UNDERWEAR);
        # proof 'kind', a way of wearing only its kind proves (wear_proof, part A2: the page says Trial); trial also for a
        # piece the game's item database gives two slots (d6c55241, Classic Foam Slides)
        flags = {'code': row.get('code'), 'pic': L['pic'], 'guess': L['guess'], 'owned': h in owned, 'worn': h in worn,
                 'story': bool(row.get('story')) or g in M.STORY_GARMENTS, 'watch': g in M.LUXURY_WATCHES,
                 'trial': bool(row.get('trial')) or h in items.TRY_ON or h in TWO_SLOTS, 'sg': h in sg, 'allow': allow,
                 'name': allow and S['names'].get(h), 'lay': OC.lay(h, OE.TIGHTS, OE.UNDIES),
                 'proof': 'kind' if (g in kind or h in kind) and not why else None}
        e.update((k, x) for k, x in flags.items() if x)
        return e

    subs, cols = {}, {}
    shy = {'%08x' % g for g in N.not_shown()}     # 2026-12-11 (Trial): never shown on the character by a console, never written
    shy |= set((getattr(tryonpieces, 'NOT_SHOWN', None) or {}).get(who) or ())    # Save Garage 1.57.0 no longer offers them: the
    # game drops them on the character (Vicki's dancer boots on Lucia, tryonpieces NOT_SHOWN, GitHub #263): no colour either

    def keep(x):
        """Not the other body's, never shown; 2026-12-16 (fit audit, rules.json other_body_model): nor a piece made on the
        other body's model this character neither owns nor wears in this save (Lucia's nine piercings of Jason's model)."""
        g = int(x['id'], 16)
        return x['why'] != 'not_compatible' and x['id'] not in shy \
            and not (x['id'] in S['other'] and x['id'] not in owned and g not in ev.states and g not in ev.story_states)
    for T in S['tiles']:
        v = [x for x in map(colour, T['ids']) if keep(x)]
        if not v:
            continue
        for key, slot, slot_guess, vs in _by_slot(T, v, ev.rowmap):
            OC.number_tones(vs)                                          # 'Black', 'Black 2': never two the same
            x = {'k': key, 'name': T['name'], 'cat': T['cat'], 'sub': T['sub'], 'slot': ST._hex(slot) if slot is not None else None,
                 'place': ST._place(slot), 'words': T['words'], 'v': vs}
            if slot_guess:
                x['slotGuess'] = True
            if len({y.get('pic') for y in vs}) == 1 and vs[0].get('pic'):        # one name for all of them: the answer is 50 kB less
                x['pic'] = vs[0]['pic']
                for y in vs:
                    del y['pic']
            x.update((k, T[k]) for k in ('npc', 'by', 'find', 'col') if T.get(k))
            for k in T.get('col') or ():
                cols[k] = cols.get(k, 0) + 1
            subs.setdefault(T['cat'], set()).add(T['sub'])
            out['tiles'].append(x)
    out['subs'] = {k: [{'id': x, 'n': SUB_NAME[x]} for x in CAT_SUBS[k] if x in subs[k]] + ([{'id': 'more', 'n': 'Other'}] if 'more' in subs[k] else [])
                   for k, _ in CATS if subs.get(k, set()) - {'more'}}
    out['collections'] = [{'id': k, 'n': n, 'c': cols[k]} for k, n in OC.COLLECTIONS if cols.get(k)]

    def kits(xs):
        return [[k['id'], k['state']] for k in xs or []]
    cur = c.get('current') or {}
    ctx = _Ctx(ev, who, nth)
    for i, sl in enumerate(c.get('slots') or []):
        is_worn = sl['slot'] == cur.get('slot')
        o = {'slot': sl['slot'], 'pos': i + 1, 'name': sl.get('labelName'), 'label': sl['label'], 'flag': sl['flag'],
             'kits': kits(sl.get('kits')), 'listed': sl.get('listed') is not False, 'worn': is_worn, 'empty': not sl.get('kits'),
             'unknown': bool(sl.get('unknown')), 'lock': 'worn' if is_worn else 'unknown' if sl.get('unknown') else None}
        # 2026-12-16 (Outfit Studio 2, save audit 3): loose, the pieces a changed record of this place loses; once, its own
        # record could not be written again once the place held something else
        o['loose'] = ctx.loose(int(sl['slot'], 16), o['kits']) if o['kits'] else {}
        if o['kits'] and o['listed'] and not o['lock']:
            o['once'] = ctx.once(int(sl['slot'], 16), o['kits'], int(sl['label'], 16) if sl.get('label') else 0, sl['flag'] or 0)
        out['outfits'].append(o)
    off = set(cur.get('takeOff') or [])
    out['now'] = {'slot': cur.get('slot'), 'kits': kits(cur.get('kits')), 'over': [{'id': h, 'off': h in off} for h in cur.get('wornElsewhere') or []]}
    out['now']['loose'] = ctx.loose(None, out['now']['kits'])        # a change of what is worn is a copy into another place
    bare = c.get('barePreset')
    if bare:
        out['bare'] = {'kits': [list(k) for k in bare['kits']], 'label': bare['label'], 'flag': 0}

    have = {v['id'] for x in out['tiles'] for v in x['v']}
    looks = out['outfits'] + [out['now']] + ([out['bare']] if bare else []) + d['looks']
    for h in dict.fromkeys([k[0] for o in looks for k in o['kits']] + [x['id'] for x in out['now']['over']]):
        if h in have:
            continue
        L, x = S['look'].get(h) or _look(h), ev.component(int(h, 16), OE.BASE)
        y = {'name': _NAME.get(h) or _name(L['label']) or ST._clean(x.get('name')) or 'Piece %s' % h, 'tone': L['tone'], 'rgb': L['rgb'],
             'slot': x.get('slot'), 'place': ST._place(int(x['slot'], 16) if x.get('slot') else None), 'cat': L['cat'], 'sub': L['sub'], 'pic': L['pic']}
        if h in sg:
            y['sg'] = True
        # 2026-12-16 (Outfit Studio 2): why, allow, state, lay, proof and owned as a colour has them (why: the Outfit
        # editor's first reason against it once the outfit is changed, null: none)
        v = colour(h, L)
        y.update({'why': v['why'], 'state': v['state']})
        y.update((k, v[k]) for k in ('allow', 'lay', 'proof', 'owned') if v.get(k))
        out['pieces'][h] = y
    here = have | set(out['pieces'])
    for h, st in [(v['id'], v['state']) for x in out['tiles'] for v in x['v']] + [(h, None) for h in out['pieces']]:
        g = int(h, 16)
        ws = {int(x, 16) for x in (shown.get(h) or []) + ([st] if st else [])}.union(ev.game_states(g), ev.kind_states(g), ev.story_states.get(g, ()))
        if len(ws) < 2:                  # one way: nothing to offer. 2026-12-12 (speed): the check below only for the others;
            continue                     # for every piece it was a third of a first answer (2.6 MB save: 2,905 checks, 65 needed)
        # 2026-12-11 (Save Garage 1.57.0): a piece its check takes alone in its own way (a costume piece a PS5 showed in that
        # way, outfiteditor.PS5_SEEN) gets only the ways its check takes alone too: its other story ways are unowned_garment
        # there (Jason's be0ca13f in 30f6ae8b). A piece only a whole game outfit takes keeps the ways a whole outfit takes
        alone = not ev.garment(g, int(st or (shown.get(h) or [ST._hex(OE.BASE)])[0], 16))
        ws = [x for x in ws if not ev.garment(g, x, whole=not alone)]
        if len(ws) > 1:
            out['ways'][h] = [ST._hex(x) for x in sorted(ws, key=lambda x: (x != OE.BASE, x))]
    known = {x['id'] for x in out['states']}                     # a way only the game's own outfits have: no name for it
    out['states'] += [{'id': x, 'name': None} for x in sorted({x for xs in out['ways'].values() for x in xs} - known)]
    out['tips'] = {k: [h for h in r.get(n) or [] if h in here]
                   for k, n in (('mask', 'maskPieces'), ('armour', 'armourPieces'), ('trunk', 'trunkPieces'), ('bare', 'barePieces'))}
    # 2026-12-16 (Outfit Studio 2): Save Garage 1.61.0's VEST TIP, HEAD TIP and PHOTO LOCK (outfit_catalog); photo and
    # photoLabels are the same outfit labels (the page knows an outfit by its label)
    out['tips'].update({'vest': sorted(h for h in here if OC.vest(h)), 'head': sorted(h for h in here if OC.head(h)),
                        'photo': list(OC.PHOTO_LABELS), 'photoLabels': list(OC.PHOTO_LABELS)})
    out['fit'] = OC.fit(nth)
    listed, n = [o for o in out['outfits'] if o['listed']], _items_count(inv, nth)
    out['space'] = {'outfits': {'used': sum(not o['empty'] for o in listed), 'max': len(listed)}, 'bytes': len(b),
                    'clothes': None if n is None else {'used': n, 'max': _cap(n), 'usual': sgmoney.ITEM_SEEN, 'seen': _SEEN, 'owned': len(owned)}}
    return out


# 2026-12-16 (Outfit Studio 2, part B): the item list may grow to what the owner's PS5 itself wrote (outfit_room); an
# engine without that module keeps Save Garage's own stop
try:
    from . import outfit_room as _room
    _cap, _SEEN = _room.cap, _room.SEEN
except ImportError:
    _cap, _SEEN = sgmoney.item_cap, 7217
# the pieces the game's item database gives several wardrobe slots (Save Garage gamewardrobeitems.NOT_OFFERED): Trial
TWO_SLOTS = frozenset(h for h, x in gamewardrobeitems.NOT_OFFERED.items() if x[1] == 'garment' and 'several slots' in (x[3] or ''))


def _body_of(g):
    from . import lookcodes# loaded by static() already
    return lookcodes.body_of(g)


class _Ctx:
    """For one character of one save (its OE._Evidence ev): the two things a place's record says beyond its pieces' own
    reasons (2026-12-16, Outfit Studio 2; save audit 3: "a game-made outfit, once replaced, can never be written back",
    84 of 717; live audit B6: a piece of what Lucia wears blocks saving after any change).

    loose(si, kits): {piece: code} the Outfit editor refuses as soon as that record is changed: OE.check judges a changed
      record's pieces with the not-owned rule's pass only for those the place's own record holds (outfiteditor KEPT PIECES;
      si None: a copy into another place, as the page makes of what is worn), never for a whole game outfit the record
      was (UNOWNED), and app._oe_guard's refusals (story_garment, hideout_watch, not_shown, an owner's piece not owned)
      come on any write. Not judged here: app._oe_look (a character with another character's look on).
    once(si, kits, label, flag): True when that record could not be written into place si again once the place held
      something else: a piece, way of wearing, name or setting that only this record proves. Worked out on the evidence
      less this record's own part (counts kept once a save), not by reading the save again per outfit.
    """

    def __init__(self, ev, who, nth):
        self.ev, self.who, self.nth = ev, who, nth
        self.owned = {g & 0xffffffff for g in ev.owned} if ev.inv_ok else set()
        self.shy = {g & 0xffffffff for g in N.not_shown()}
        self._n = None

    def _guard(self, g, kept):
        """app._oe_guard's code for piece g (int) without Allow, or None (kept: in the place's own record)."""
        from . import lookcodes
        only = N.owner_only(g, self.nth)
        if g in self.shy:
            return 'not_shown'
        if not (g in M.STORY_GARMENTS or g in M.LUXURY_WATCHES or only):
            return None
        code = lookcodes.stays_out(self.who, self.ev if self.ev.inv_ok else None, self.owned, g)
        if code is None and g not in self.owned and only:
            code = 'hides_outfit'
        return None if code == 'hides_outfit' and kept else code

    def _codes(self, ev, g, s, whole):
        return [x for x in ev.garment(g, s, False, whole) if x not in OE.ALLOWED_CODES]

    def loose(self, si, kits):
        ev, ks = self.ev, [(int(g, 16), int(s, 16)) for g, s in kits]
        own = {g for g, _ in ev.recs.get(si, ((), 0, 0))[0]} if si is not None else set()
        out = {}
        for g, s in ks:
            code = self._guard(g, g in own) or next(iter(self._codes(ev, g, s, g in own)), None)
            if code:
                out['%08x' % g] = code
        return out

    def _counts(self):
        """The evidence's parts that one record can take away, counted once a save: (states (garment, state) -> records,
        whole records -> count, labels -> count, the bundled and story parts, every record's kits for state_for)."""
        if self._n is None:
            ev, pairs, whole, kitsets, labels = self.ev, {}, {}, {}, {}
            for slot, (kits, label, flag) in ev.recs.items():
                if label:
                    labels[label] = labels.get(label, 0) + 1
                if slot in ev.unknown:
                    continue
                for g, s in kits:
                    pairs[(g, s)] = pairs.get((g, s), 0) + 1
                e = (tuple(kits), label, flag)
                whole[e] = whole.get(e, 0) + 1
                kitsets[frozenset(g for g, _ in kits)] = kitsets.get(frozenset(g for g, _ in kits), 0) + 1
            bundled = {(int(g, 16), int(s, 16)) for o in OE.BUNDLED[self.who] for g, s in o['kits']}
            fixed = OE._Evidence.__new__(OE._Evidence)            # the bundled and story outfits' whole records alone
            fixed.whole, fixed.whole_kits = set(), set()
            for o in OE.BUNDLED[self.who] + OE.STORY[self.who]:
                OE._Evidence._add_whole(fixed, o, [(int(g, 16), int(s, 16)) for g, s in o['kits']])
            # the states known_states has whatever the records say (outfiteditor _Evidence.known_states)
            sure = set(equip.STATES) | {x for _, x in OE.PS5_SEEN[self.who]} | {x for v in ev.story_states.values() for x in v} \
                | {x for _, sts in OE.wearstates.GAME[self.who].values() for x in sts} | {s for _, s in bundled}
            self._n = (pairs, whole, kitsets, labels, bundled, fixed.whole, fixed.whole_kits, equip._records(ev.t, self.who), sure)
        return self._n

    def once(self, si, kits, label, flag):
        ev = self.ev
        pairs, whole, kitsets, labels, bundled, bwhole, bkits, recs, sure = self._counts()
        rk, rl, rf = ev.recs.get(si, ((), 0, 0))
        w = copy.copy(ev)                                         # the evidence with place si empty: only what it changes
        w.recs = dict(ev.recs)
        w.recs[si] = ((), 0, 0)
        gone = set()
        if si not in ev.unknown:
            mine = {}
            for p in rk:
                mine[p] = mine.get(p, 0) + 1
            gone = {p for p, k in mine.items() if pairs.get(p, 0) <= k and p not in bundled}
            if gone:
                w.states = {g: set(x) for g, x in ev.states.items()}
                for g, s in gone:
                    w.states[g].discard(s)
                    if not w.states[g]:
                        del w.states[g]
                left = {s for x in w.states.values() for s in x}
                w.known_states = ev.known_states - {s for _, s in gone if s not in left and s not in sure}
            e = (tuple(rk), rl, rf)
            if whole.get(e, 0) <= 1 and e not in bwhole:
                w.whole = ev.whole - {e}
            fs = frozenset(g for g, _ in rk)
            if kitsets.get(fs, 0) <= 1 and fs not in bkits:
                w.whole_kits = ev.whole_kits - {fs}
        if rl and labels.get(rl, 0) <= 1 and rl != OE.GENERIC and rl not in OE.BUNDLED_LABELS:
            w.labels = {k: x for k, x in ev.labels.items() if k != rl}
        ks = [(int(g, 16), int(s, 16)) for g, s in kits]
        whole_w = OE._whole(w, si, ks)
        left = list(recs)                                         # equip.state_for's records, less this one's kits
        for p in rk:
            if p in left:
                left.remove(p)
        for g, s in ks:
            if self._guard(g, False):
                return True
            codes = self._codes(w, g, s, g in whole_w)
            if g in ev.states and g not in w.states and s not in w.story_states.get(g, ()) and (g, s) not in OE.PS5_SEEN[self.who] \
                    and w.catalog(g) is not None and set(codes) <= {'unowned_garment', 'unknown_state'}:
                # garment() asked equip.state_for, which reads this record from the save's text: its rule on the others
                codes = [x for x in codes if x != 'unknown_state']
                slot = equip._kit_slot(g, w.rowmap)
                st = _state_for(left, self.who, g, slot, w.rowmap) if slot is not None else None
                if st != s and w.family_state(g) != s and s not in w.game_states(g) and s not in w.kind_states(g):
                    codes.append('unknown_state')
            if codes:
                return True
        if OE.slot_clash([(g, equip._kit_slot(g, w.rowmap)) for g, _ in ks]):
            return True
        if label and label not in w.labels:
            return True                                           # bad_label, or unknown_label the page never acknowledges
        return bool(flag and (tuple(ks), label, flag) not in w.whole)


def _state_for(recs, who, h, slot, rowmap):
    """equip.state_for's answer (Save Garage, 1.53.0) on these records ([(kit, state)]) instead of the save's text."""
    mine = {st for k, st in recs if k == h}
    if len(mine) == 1:
        return mine.pop()
    if mine:
        return None
    seen = {st for k, st in recs if equip._kit_slot(k, rowmap) == slot} | {int(x, 16) for x in equip.STATES_SEEN_BY.get(who, {}).get(slot, {})}
    if seen <= {equip.BASE} and equip.no_base(who, h):
        return None
    return equip.BASE if seen <= {equip.BASE} else None


def warm():
    """2026-12-16 (Outfit Studio 2, part B's warm-up thread): works out once what every first answer needs and no save
    changes (both characters' styles, lookcodes' and neon_outfits' tables, the picture switch, Save Garage's kinds), so the
    first Outfits > Create is not 20 s on a busy PC. Safe from a thread while a request does the same: static() waits for
    the first caller; the rest are module tables Python's import lock or a plain memo keeps whole."""
    for nth in (0, 1):
        static(nth)
    with _LOCK:
        from . import lookcodes# noqa: F401 - its tables (ONE_BODY, sharecodes) are made on import
        N.catalog()
        N.not_shown()
        for who in WHO:
            _sg(who)
            equip.kind_states(who, 0)
        OC.head('00000000')
