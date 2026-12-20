# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Outfit Studio 2 (2026-12-16, the owner: "nice categories, nice catalogs, super advanced"): the catalogue words and rules
outfit_builder adds to POST /api/outfit_studio. READ ONLY and display only: nothing here decides what may be written into a
save (the Outfit editor's own check does, as before).

  collections(types, name) -> [ids]   the style collections a tile is in (COLLECTIONS: ids, English names, show order), by
                                      the type words of its colours and its name. A rule a player would not agree with is a
                                      bug: test_outfit_catalog.py holds yes and no examples for each
  plain_words(types, name) -> [words] the plain words of a piece's type its name lacks ('balaclava', 'cargo'): more search words
  number_tones(vs)                    two colours of one style never have the same word: 'Black', 'Black 2', 'Black 3'
  lay(h) -> 'tights' | 'undies' | None   Lucia's fishnet tights and the underwear the Outfit editor lets share one wardrobe slot
  fit(nth) -> {never, maybe}          wardrobe slots the game never wears together (fit audit, rules.json), for the page's tips
  vest(h), head(h), PHOTO_LABELS      Save Garage 1.61.0's VEST TIP, HEAD TIP and PHOTO LOCK, for the page's tips
  fallback_name(h, row)               a name for a piece the game's text has none for: our catalogue's, else the item database's

The rules for the collections were read against every style's name of both characters (2026-12-16): a word in a graphic T-shirt's
name ("Vice Beach T-Shirt", "Western Motorcycles T-Shirt") puts no shirt in a collection, "gold" in a name is no bling, a
sunglasses frame is no beach piece by itself, a mission's "costume piece" is no party costume.
"""
import re

# ---------------------------------------------------------------- collections
COLLECTIONS = (('police', 'Police'), ('heist', 'Heist & tactical'), ('beach', 'Beach & swim'), ('biker', 'Biker'), ('gym', 'Sport & gym'),
               ('formal', 'Formal & suits'), ('party', 'Party & costume'), ('night', 'Night out'), ('work', 'Work & safety'),
               ('western', 'Western'), ('medical', 'Medical'), ('winter', 'Winter'), ('bling', 'Bling'))
# the type words of printed everyday tops and caps: their names carry a shop's or a team's words ("Vice Beach", "US Army",
# "Steel Horse Motorcycles"), which say nothing about what the piece is. A name rule marked 'plain' still counts for them
PLAIN = re.compile(r'^(tshirtcrewneck|tshirtvneck|tshirtcrop|tanktopcasual|tanktopcropped|sweatshirt|hoodie|hatcapcasual|hatbucket|hatvisor)')
# (id, type words that put a piece in, name words that do, name words that do also on a printed top, name words that keep it out)
_RULES = (
    ('police', r'^(armortorsolaw|beltattachmentpolice|shirtduty|pantsduty|holsters|badge|patchpolice)',
     r'\b(police|sheriff|cop|officer|patrol|vcpd|lspd|swat|highway patrol)\b', None, r'\b(military|soldier|army|xxx)\b'),
    ('heist', r'^(wrapbalaclava|maskstactical|masksgas|masksrespirator|armortorso(swat|military)|armor(arm|leg|loadout)swat|gilettactical|'
              r'glovestactical|bootstactical|pantstactical|shirttactical|shortstactical|helmettactical|gogglestactical|'
              r'beltattachmentmilitary|hatcaparmy|gunstraps|patchswat)',
     r'\b(tactical|balaclava|ski mask|heist|swat|military|soldier|army)\b', None, r'\b(police|motocross|flannel|hiking|luchador|xxx)\b'),
    ('beach', r'^(swimsuit|brabikini|undiesswimming|shortsboard|shortsswim|shoesflipflops|hatsun|masksdiving|fullbodyscuba|'
              r'shoesflippers|backpacktank|dresssun|shirtcuban|wrapscuba)',
     r'\b(bikini|swim\w*|surf|hawaiian|aloha|board ?shorts|beach|sarong|wetsuit|flip ?flops|scuba|diving)\b', None, r'\bsports bra\b'),
    ('biker', r'^(jacketbiker|jacketracer|helmetmotor|bootsmotorcross|armorarmmotorcross|armortorsomotorcross)',
     r'\b(biker|motorcycles?|motocross|dirt bike)\b', r'\bmotocross\b', None),
    ('gym', r'^(tshirtsports|tanktopsports|brasports|shortssports|shortstrack|basetopssports|basebottomssports?|pantstrack|jackettrack|'
            r'fullbodysport|glovessports|shoessports|shadessports|helmetcycle|lightssports|sockssports)',
     r'\b(gym|sports?|athletic|running|runners|yoga|training|workout|cycle shorts|bike shorts|basketball|football|tennis|track '
     r'(pants|shorts|jacket|top)|leggings)\b|\bjersey$', r'\b(gym|basketball)\b|\bjersey$', r'\b(swat|soldier|police|motorcycle)\b'),
    ('formal', r'^(jacketsuit|jacketblazer|neckweartie|neckwearbowtie|neckwearcravat|neckwearpussybow|pantsdress|shoes(oxford|brogues|'
               r'loafers|monk|derby|courts)|dresscocktail|dressball|hattophat|hatfedora|watchdress|vestno|vestshawl)',
     r'\b(tuxedo|blazer|cocktail|evening|ball gown|stilettos?|pumps|oxfords?|brogues|suit jacket|suit trousers|bow tie|necktie)\b', None,
     r'\b(costume|uniform|panama)\b'),
    ('party', r'^(costume|masksnovelty|hatnovelty|glovesnovelty|shoesnovelty|gogglesnovelty|shadesnovelty|beltattachmentnovelty|'
              r'masksmasquerade|schelmet|schorns|scupper|capehero|wigs)',
     r'\b(mascot|clown|demon|halloween|bunny|devil|party|masquerade|novelty|furry|werewolf|zombie|luchador)\b', None,
     r'costume piece$|\b(bondage|low tops|high tops|sneakers)\b'),
    ('night', r'^(bodice|lingerie|tapepasties|brabondage|brastrapless|undies(gstring|thong|tanga)|dressmini|shortshotpants|'
              r'swimsuitplunge|costumebondage|bodychains)',
     r'\b(fishnets?|mesh|latex|lace(?![- ]?up)|sequins?|corset|bustier|sheer|satin|stripper|club ?wear|xxx|bondage|mini (skirt|dress))\b', None,
     r'\b(runners|sneakers|shoes|trainers|low tops|high tops|boots)\b'),
    ('work', r'^(gilethivis|helmetsafety|gloveswork|bootswork|bootslogger|pantswork|shortswork|apron|fullbodyboilersuit|fullbodyoveralls|'
             r'jacketchore|gogglessafety|specssafety|shadessafety|masksdust|helmetfirefighter|coatturnout|pantsturnout|gloveschemical|'
             r'glovesheatresistant|beltattachmentconstruction|fittedheadlamp)',
     r'\b(hi-?vis|safety|construction|overalls?|mechanic|hazmat|fire service|firefighter|work (boots|gloves|pants|shorts|jacket))\b',
     r'\b(fire service)\b', r'\b(tactical|soldier|swat)\b'),
    ('western', r'^(hatcowboy|bootscowboy)', r'\b(cowboy|rodeo|stetson)\b', None, None),
    ('medical', r'^(coatmedical|pantsscrubs|tshirtscrubs|dresshospital|medicaldressing|neckwearstethoscope|maskssurgical|glovesdisposable|'
                r'shoescovers|slingsmedical)',
     r'\b(scrubs|medical|hospital|nurse|doctor|surgical|stethoscope)\b', None, r'\bheist\b'),
    ('winter', r'^(hatbeanie|jacketfur|bootswinter|coatpuffer|jacketpuffer|coatparka)',
     r'\b(beanie|puffer|parka|fur|winter|snow|faux fur|shearling|earmuffs)\b', r'\bfur (bucket )?hat\b', None),
    ('bling', r'^(necklaceriviere|ringssignet|watch(crowex|blancgiroux|novak|medici)|teethaccs|ringsice)',
     r'\b(diamonds?|iced|bejeweled|jewell?ed|crystals?|rhinestones?|diamante|riviere|grills?|cuban|curb|rope chain)\b', None,
     r'\b(stripe|thrift|disposable)\b'),
)
_COLL = tuple((i, re.compile(t), re.compile(n, re.I), re.compile(p, re.I) if p else None, re.compile(x, re.I) if x else None)
              for i, t, n, p, x in _RULES)
# the name rule of 'bling' only for jewellery and watches: "Diamond Stripe Shirt" is a shirt
_JEWEL = re.compile(r'^(necklace|bracelet|rings|watch|piercing|earrings|anklets|tagname|teeth|$)')


def collections(types, name):
    """The ids of the collections a style is in, in COLLECTIONS' order. types: the type words of its colours ('' for one
    without), name: its name."""
    types = [t or '' for t in types] or ['']
    name = name or ''
    out = []
    for cid, trx, nrx, plain, never in _COLL:
        if never and never.search(name):
            continue
        hit = any(t and trx.search(t) for t in types)
        if not hit and nrx.search(name):
            printed = all(PLAIN.search(t) for t in types if t) and any(types)
            hit = (not printed or bool(plain and plain.search(name))) and (cid != 'bling' or any(_JEWEL.search(t) for t in types))
        if hit:
            out.append(cid)
    return out


# ---------------------------------------------------------------- plain words of a type
# the parts of the game's type words (hoodiepullover, pantscargo, wrapbalaclava) and the words a player types for them;
# the longest part first. A part without words here is not added (an odd or private word of the game's files)
_PARTS = {
    'tshirt': 't-shirt tee', 'tanktop': 'tank top', 'sweatshirt': 'sweatshirt sweater', 'hoodie': 'hoodie', 'shirt': 'shirt',
    'jacket': 'jacket', 'coat': 'coat', 'gilet': 'gilet vest', 'pants': 'trousers pants', 'shorts': 'shorts', 'skirt': 'skirt',
    'dress': 'dress', 'fullbody': 'one-piece', 'shoes': 'shoes', 'boots': 'boots', 'socks': 'socks', 'hat': 'hat', 'helmet': 'helmet',
    'masks': 'mask', 'shades': 'sunglasses shades', 'specs': 'glasses', 'goggles': 'goggles', 'gloves': 'gloves', 'watch': 'watch',
    'bracelet': 'bracelet', 'necklace': 'necklace', 'rings': 'ring', 'piercing': 'piercing', 'piercinginv': 'piercing',
    'neckwear': 'neckwear', 'undies': 'underwear', 'bra': 'bra', 'swimsuit': 'swimsuit', 'armortorso': 'armour vest',
    'armorarm': 'arm pads armour', 'armorleg': 'leg pads armour', 'armorloadout': 'armour vest', 'backpack': 'backpack',
    'headphones': 'headphones', 'basetops': 'base layer', 'basetop': 'base layer', 'basebottoms': 'leggings', 'basebottom': 'leggings',
    'bodice': 'bodice', 'lingerie': 'lingerie', 'beltattachment': 'belt', 'bandana': 'bandana', 'wrap': '', 'costume': 'costume',
    'towel': 'towel', 'apron': 'apron', 'anklets': 'anklet', 'tagname': 'name tag necklace', 'tape': '', 'lights': 'lights',
    'camerahelmet': 'helmet camera', 'medical': 'medical',
    'cargo': 'cargo', 'chinos': 'chinos', 'jeans': 'jeans', 'track': 'track joggers', 'leggings': 'leggings', 'tactical': 'tactical',
    'cowboy': 'cowboy', 'bucket': 'bucket hat', 'beanie': 'beanie', 'fedora': 'fedora', 'visor': 'visor', 'capcasual': 'cap baseball cap',
    'caparmy': 'army cap', 'campaign': 'campaign hat', 'tophat': 'top hat', 'uniform': 'uniform', 'novelty': 'novelty', 'balaclava': 'balaclava ski mask',
    'neckgaiter': 'neck gaiter', 'pirate': 'headscarf', 'headband': 'headband', 'sneakers': 'sneakers trainers', 'flipflops': 'flip flops',
    'sandals': 'sandals', 'loafers': 'loafers', 'oxford': 'oxford', 'brogues': 'brogues', 'clogs': 'clogs', 'slippers': 'slippers',
    'courts': 'heels pumps', 'canvas': 'canvas', 'moccasin': 'moccasins', 'monk': 'monk shoes', 'flippers': 'flippers', 'covers': 'shoe covers',
    'kneehigh': 'knee high', 'combat': 'combat', 'hiking': 'hiking', 'work': 'work', 'logger': 'logger', 'long': '', 'casual': '',
    'motorcross': 'motocross', 'motor': 'motorcycle', 'cycle': 'cycling bike', 'firefighter': 'firefighter', 'safety': 'safety',
    'aviators': 'aviators', 'cateye': 'cat eye', 'round': 'round', 'square': 'square', 'rectangle': 'rectangle', 'butterfly': 'butterfly',
    'sports': 'sport', 'sport': 'sport', 'hotpants': 'hot pants', 'board': 'board shorts', 'swim': 'swim', 'swimming': 'swim bikini bottoms',
    'polo': 'polo', 'henley': 'henley', 'vneck': 'v-neck', 'crewneck': 'crew neck', 'scoop': 'scoop neck', 'raglan': 'raglan',
    'offshoulder': 'off shoulder', 'crop': 'crop top', 'cropped': 'crop', 'scrubs': 'scrubs', 'duty': 'duty', 'law': 'police',
    'swat': 'swat', 'military': 'military', 'bomber': 'bomber', 'denim': 'denim', 'biker': 'biker', 'baseball': 'baseball',
    'harrington': 'harrington', 'field': 'field', 'fur': 'fur', 'racer': 'racer', 'suit': 'suit', 'blazer': 'blazer', 'cardigan': 'cardigan',
    'robe': 'robe', 'bustier': 'bustier', 'corset': 'corset', 'teddy': 'teddy', 'bodysuit': 'bodysuit', 'thong': 'thong',
    'gstring': 'g-string', 'tanga': 'tanga', 'briefs': 'briefs', 'boxers': 'boxers', 'chain': 'chain', 'pendant': 'pendant', 'bead': 'beads',
    'riviere': 'riviere', 'bangle': 'bangle', 'beaded': 'beads', 'woven': 'woven', 'signet': 'signet', 'assort': '', 'diving': 'diving scuba',
    'gas': 'gas mask', 'respirator': 'respirator', 'surgical': 'surgical', 'dust': 'dust mask', 'masquerade': 'masquerade',
    'hivis': 'hi-vis', 'chore': 'chore', 'boilersuit': 'boiler suit overalls', 'flightsuit': 'flight suit', 'romper': 'romper',
    'scuba': 'wetsuit scuba', 'jumpsuit': 'jumpsuit', 'mini': 'mini', 'cocktail': 'cocktail', 'sun': 'sun', 'tunic': 'tunic',
    'nightgown': 'nightgown', 'hospital': 'hospital gown', 'pencil': 'pencil', 'tube': 'tube', 'balcony': 'balcony', 'fullcup': '',
    'strapless': 'strapless', 'bondage': 'bondage', 'halter': 'halter', 'plunge': 'plunge', 'tie': 'tie', 'bowtie': 'bow tie',
    'cravat': 'cravat', 'pussybow': 'pussy bow', 'sailortie': 'sailor tie', 'stethoscope': 'stethoscope', 'chemical': 'chemical',
    'disposable': 'disposable', 'crowex': 'crowex luxury', 'blancgiroux': 'blanc giroux luxury', 'novak': 'novak luxury', 'smart': 'smart',
    'inner': 'earbuds', 'over': 'over-ear', 'stud': 'stud', 'hoop': 'hoop', 'drop': 'drop', 'dangle': 'dangle', 'multi': '',
    'zip': 'zip', 'pullover': 'pullover', 'zipneck': 'zip', 'shacket': 'shacket', 'blouson': 'blouson', 'pajama': 'pajamas pyjamas',
    'shower': '', 'tights': 'tights', 'tank': 'tank', 'harness': 'harness', 'police': 'police', 'animal': 'animal', 'tail': 'tail',
    'tech': 'tech', 'earlobes': 'ear', 'nose': 'nose', 'lip': 'lip', 'brow': 'eyebrow', 'upear': 'ear', 'prison': 'prison',
}
_TOKENS = sorted((k for k in _PARTS if k), key=len, reverse=True)


def _split(t):
    """'pantscargo' -> ['pants', 'cargo']: the longest known part first, an unknown letter skipped."""
    out, i = [], 0
    while i < len(t):
        k = next((k for k in _TOKENS if t.startswith(k, i)), None)
        if k is None:
            i += 1
            continue
        out.append(k)
        i += len(k)
    return out


def plain_words(types, name):
    """The plain words of a style's type words its name and its old words lack, lower case, in a fixed order."""
    have = set(re.findall(r"[a-z0-9'-]+", (name or '').lower().replace('t-shirt', 't-shirt tshirt')))
    out = []
    for t in sorted({t for t in types if t}):
        for part in _split(t):
            for w in _PARTS[part].split(' ') if _PARTS[part] else ():
                if w and w not in have and w not in out and not (len(w) > 3 and any(h.startswith(w) or w.startswith(h) for h in have if len(h) > 3)):
                    out.append(w)
    # two-word names stay together for the search ('ski mask', 'flip flops'): the page matches words, so both parts are there
    return out


# ---------------------------------------------------------------- colours
def number_tones(vs):
    """Two colours of one style with the same word get a number: 'Black', 'Black 2', 'Black 3' (in the order given). vs:
    the colour dicts of one tile, changed in place."""
    seen = {}
    for v in vs:
        t = v.get('tone')
        if not t:
            continue
        k = t.lower()
        seen[k] = seen.get(k, 0) + 1
        if seen[k] > 1:
            v['tone'] = '%s %d' % (t, seen[k])


def lay(h, tights, undies):
    """'tights' or 'undies' for the pieces the Outfit editor lets share undergarments_lower (outfiteditor.TIGHTS, UNDIES:
    TIGHTS UNDER UNDERWEAR), else None. h: hex; tights, undies: the engine's frozensets of ints."""
    g = int(h, 16)
    return 'tights' if g in tights else 'undies' if g in undies else None


# ---------------------------------------------------------------- what the game never wears together
# The fit audit (research outfit-studio-2026-12-16, fit\rules.json, rule "cannot" with two different slots; 0 of 297 / 252
# saved or worn records, 0 of 466 / 457 of the game's own slots and 0 of 216 / 174 game looks hold the pair): a hoodie or
# sweatshirt with a jacket, a hoodie with an open shirt, and for Lucia a top with a bra or bikini top (1 record of 47
# expected: a see-through top). 'maybe': too few records to tell, worth a word: a helmet over a hat (2-3 helmet records).
# k: the tail of the page's message key. Soft tips only: the Outfit editor's check does not refuse them
_NEVER = (('106d71ba', '022bd537', 'hoodieJacket', (0, 1)), ('f3c4b861', '106d71ba', 'hoodieShirt', (0, 1)),
          ('025dd593', '3edc3c10', 'braTop', (0,)))
_MAYBE = (('a037e99f', '54c8d2be', 'hatHelmet', (0, 1)),)


def fit(nth):
    """{never: [{a, b, k}], maybe: [{a, b, k}]} for character nth (0 Lucia, 1 Jason)."""
    return {'never': [{'a': a, 'b': b, 'k': k} for a, b, k, who in _NEVER if nth in who],
            'maybe': [{'a': a, 'b': b, 'k': k} for a, b, k, who in _MAYBE if nth in who]}


# ---------------------------------------------------------------- Save Garage 1.61.0's tips
# Save Garage by NotHGM (https://github.com/NotHGM/save-garage), GPL-3.0 with the terms in NOTICE-SaveGarage, changed: the
# rules of its 1.61.0 outfits.py (vest_piece, HEAD_PIECES, PHOTO_LOCK_LABELS), here as functions of our engine/sgx (1.57.0).
# VEST TIP: the Body Armor model (armortorsomilitary) the game manages itself (it takes the vest off on its own, and a worn
# vest stays on over the next outfit). HEAD TIP: the novelty heads and masks the game often takes off (the Mascot outfit's
# head b6f2da7a and every try-on piece of a masksnovelty model). PHOTO LOCK: the outfit labels the game greys out Photo
# Studio for (Nudist e4cdbfa1, Stripper fb4c383c, GitHub #401). For the page's notes only.
PHOTO_LABELS = ('e4cdbfa1', 'fb4c383c')
_HEADS = None


def vest(h):
    """Whether piece h (hex) is the Body Armor model (VEST TIP)."""
    import outfits as O
    return O._kind(int(h, 16))[0] == 'armortorsomilitary'


def head(h):
    """Whether piece h (hex) is a novelty head or mask the game often takes off (HEAD TIP)."""
    global _HEADS
    if _HEADS is None:
        import tryonpieces
        _HEADS = frozenset({'b6f2da7a'} | {p['id'] for p in tryonpieces.PIECES if p['model'].startswith('masksnovelty_')})
    return h in _HEADS


# ---------------------------------------------------------------- names
# Jason's Body Armor (Brown) a51741f8 and (Brown Camo) 92501c6a: armour only an owner can wear, with two slots in the item
# database (catalog audit F2): never a tile, though the item database names them
NO_TILE = frozenset(('a51741f8', '92501c6a'))


def fallback_name(h, row=None):
    """A readable name for a piece the game's text has none for (catalog audit F2): our catalogue's (row: its
    neon_outfits.garment_catalog row: 'Bandana headband' fe12bff8), else the game's item database's (Save Garage's
    gamewardrobeitems.NOT_OFFERED: 'Classic Foam Slides (Slate Blue)' d6c55241), else ''."""
    if h in NO_TILE:
        return ''
    n = (row or {}).get('name')
    if isinstance(n, str) and n.strip():
        return n.strip()
    import gamewardrobeitems as GW
    x = GW.NOT_OFFERED.get(h)
    return x[0] if x and isinstance(x[0], str) and x[1] == 'garment' else ''
