# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage); its Car Editor Studio and Merge Cars are by
# expcodes (https://github.com/expcodes/save-garage).
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
"""Car Editor (Trial, 2026-12-14; the owner: "i want same a section only for car editor ... add all of these"): every part list of
a car, parts of other cars, one-click looks and the paint finish.

The data is engine/neon/car_editor.json (tools/car_editor_data.py, from Save Garage 1.61.0): 20,724 parts of 324 models. Each part
belongs to one place (bumper_f, tyres, wheel_camber ...), the same place on every car, and none of the 472 builds of the
game in our lists has two parts in one place. So a part goes where the car's own part of that place stood, and a place
never holds two: that is the whole rule of plan().

  f=<word>,<word>..   parts to put on: any option of the car's own lists, or a part of another car
  d=<word>,<word>..   parts to take off again: the place goes back to what the car has from the factory, or is empty
  t=<finish>          the paint finish (Save Garage's garagepaint: three type words, one a layer)

What is refused: a word that is no known part; a tracker, the marker or armour; another car's chassis, and its body shell on a
car that has one; its wheel (option r does that), paint and plate words; on a bike a part no bike has; on a boat, a bicycle or
an aircraft every part that is not its own (an aircraft with foreign parts never comes, air_foreign).
No save of the game holds a part of another car, so all of it is a Trial. Whether a part sits right is told by grade data
(Save Garage's garagepartswap: the mount points of a part and of a car).
  a=<word>,<word>..   2.1.8 Any part on any car (Trial): words of f= the user put on after the page's warning ("Not tested on this
                      car ..."): only the refusals nobody tested go for them (may anyway), never what is known to break.
Where a part sits is never in the save: a car's record holds the words of its parts and nothing else about them (tag 1 is a
count and the words; 255 records of 20 saves read again on 2026-12-18), so the game places a part of another car by its own
model data. The page's 3D view only previews it fitted (ui/carfit.js fitPart) and says so."""
import functools, json, os, re, sys

from . import car_parts
import garagepaint, garagepartswap

def _base():
    """The engine folder; in a built program the data is under _MEIPASS\\engine (1.2.0 looked beside this module: no Car Editor there)."""
    base = getattr(sys, '_MEIPASS', None)
    return os.path.join(base, 'engine') if base else os.path.dirname(os.path.abspath(__file__))


MAX = 64                                            # parts in one list; the biggest look has 6
NOT_FOREIGN = re.compile(r'^(chassis|rims(_front|_rear)?$|paint\d|manufacturer_paint|plate_|tracker$|wear|dirt$)')
NEVER = re.compile(r'^(paint\d|tracker$|rims$)')    # not even a car's own: t, r and the tracker switch do these
COLOUR = re.compile(r'^paint[123]_colour$')         # but a factory colour of the model may (wraps.factory_colour)
SHELLS = ('bodyshell', 'heli_body')
OWN_ONLY = ('boat', 'bicycle')
AIR = ('plane', 'helicopter')                        # only what its builds have (neon_vehicles.air_foreign): the Car Studio's own lists
# a setting for both axles goes off for one of one axle, and the other way round (Save Garage stFitClash)
AXLE = re.compile(r'^(wheel_(?:width|size|rim_size|spacing|camber)|rims|tyres|brakediscs|calipers|suspension)(_front|_rear)?$')
FIT = ('wheel_width', 'wheel_width_front', 'wheel_width_rear', 'wheel_size', 'wheel_size_rear', 'wheel_rim_size', 'wheel_rim_size_front', 'wheel_rim_size_rear',
       'wheel_rim_offset', 'wheel_spacing', 'wheel_spacing_front', 'wheel_spacing_rear', 'wheel_camber', 'wheel_camber_front', 'wheel_camber_rear')


def _words(x):
    return [int(x[k:k + 8], 16) for k in range(0, len(x), 8)]


@functools.lru_cache(maxsize=1)
def raw():
    """The file as it is, or None when it is missing or not ours: then there is no Car Editor, and everything else works."""
    try:
        with open(os.path.join(_base(), 'neon', 'car_editor.json'), encoding='utf-8') as f:
            d = json.load(f)
        return d if d.get('format') == 'astra-car-editor/1' else None
    except (OSError, ValueError, AttributeError):
        return None


@functools.lru_cache(maxsize=1)
def load():
    """{'home': {word: place}, 'cars': {model hash: {place: (word, ..)}}, 'names': {word: name}}; empty without the file."""
    d = raw() or {'cars': {}, 'handling': {}, 'names': {}, 'hwords': {}}
    cars = {int(h, 16): {s: tuple(_words(x)) for s, x in o.items()} for h, o in d['cars'].items()}
    home = {w: s for o in cars.values() for s, ws in o.items() for w in ws}
    for k in d['handling'].values():                # the hidden handling options: places of their own
        for w in _words(k['w'] + k['x']):
            home.setdefault(w, k['s'])
    # and the parts only our own lists know (a factory paint word, say): a place with one of them is taken too
    from . import neon_vehicles as nv# (which imports this module)
    rd, cp, theirs = nv.rims_data(), car_parts.load(nv._base()), set(home)
    more = [(cp['slots'][s]['suffix'], ws) for s, ws in cp['members'].items()] \
        + [((cp['slots'].get(s) or {}).get('suffix'), ws) for o in rd['mods'].values() for s, ws in o.items()] \
        + [('rims', rd['rims'])] + [('livery', ws) for ws in rd['liveries'].values()]
    # 1.2.7 (crash study 3a): Save Garage's shared lists (sgx garagemods.LOOSE, by NotHGM) name the place of words no list of
    # ours has: 478 liveries (1,785 of 8,873 real records hold one: Ganado, Cheetah2, Penumbra FF ...). Without a place a
    # new paint job was put next to the old one: two liveries in one slot
    import garagemods as gm
    more += [(slot, gm.words(v)) for slot, v in sorted(gm.LOOSE.items())]
    for s, ws in more:
        for w in ws if s and cars else ():
            home.setdefault(w & 0xffffffff, s)
    names = {int(w, 16): n for w, n in d['names'].items()}
    names.update({int(w, 16): x[1] for w, x in d['hwords'].items()})
    return {'home': home, 'cars': cars, 'names': names, 'ours': {w: s for w, s in home.items() if w not in theirs}}


def place_of(word):
    return load()['home'].get(word & 0xffffffff)


def _json(name):
    """engine/neon/<name> when it is there and reads, else None (files other helpers make: the editor works without them)."""
    try:
        with open(os.path.join(_base(), 'neon', name), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


@functools.lru_cache(maxsize=1)
def base_models():
    """{variant model hash: base model hash}: a body variant the game keeps as a model of its own (the GTA+ Elegy 88093e1b, car_parts
    'extra') has its base model's lists (2026-12-16: its own rear rims were refused on 18 cars)."""
    from . import neon_vehicles as nv
    return {h: nv.joaat(v['base']) for h, v in car_parts.load(nv._base())['extra'].items()}


def base_model(model):
    return base_models().get(model, model)


@functools.lru_cache(maxsize=1)
def more():
    """engine/neon/car_own_more.json {model hash: {place: [word]}} (2026-12-16: own words our lists miss, made by another tool), as
    {model: {place: frozenset(word)}}; {} without it. Only places and words we know are taken."""
    d, home, out = _json('car_own_more.json'), load()['home'], {}
    for h, o in (d.items() if isinstance(d, dict) else ()):
        if not (isinstance(h, str) and re.fullmatch(r'[0-9a-f]{8}', h) and isinstance(o, dict)):
            continue
        for s, ws in o.items():
            got = frozenset(int(w, 16) for w in ws if isinstance(w, str) and re.fullmatch(r'[0-9a-f]{8}', w)) if isinstance(ws, list) else frozenset()
            if got:
                out.setdefault(int(h, 16), {})[s] = got
    return out


def own(model, word):
    """True when `word` is an option of the model's own lists (a body variant: of its base model's; car_own_more.json too)."""
    m, s = base_model(model), place_of(word)
    return word in load()['cars'].get(m, {}).get(s, ()) or word in more().get(m, {}).get(s, ())


@functools.lru_cache(maxsize=1)
def _handling_places():
    return frozenset(k['s'] for k in (raw() or {}).get('handling', {}).values())


@functools.lru_cache(maxsize=1)
def places_of():
    """engine/neon/car_places.json {model hash: [place]} (which places a model really has, made by another tool), or {}."""
    d = _json('car_places.json')
    return {int(h, 16): frozenset(p for p in ps if isinstance(p, str)) for h, ps in (d.items() if isinstance(d, dict) else ())
            if isinstance(h, str) and re.fullmatch(r'[0-9a-f]{8}', h) and isinstance(ps, list)}


@functools.lru_cache(maxsize=1)
def kept():
    """engine/neon/car_kept.json: (model, part) pairs real saves show the game kept on a car of that model after it took the car
    out (tools/car_kept_data.py from the save study's seen_kept.json): never refused."""
    d = _json('car_kept.json') or {}
    return frozenset((int(h, 16), w) for h, ws in (d.get('kept') or {}).items() if isinstance(ws, str) for w in _words(ws))


@functools.lru_cache(maxsize=1)
def seen():
    """2.1.5 (Trial): engine/car_seen_data.py SEEN (made by tools/car_seen_data.py; a module, so every build carries it), what the
    distinct car records of the real saves on the owner's PC hold: {'records': n, 'places': {place: records with a word there},
    'pairs': frozenset((model, word))}, the tail light tints a model's own lists lack that its cars held in the saves of two or more
    players (the game's own shop work: the Thrax's "Rear black light tint 70" in 30 records of 15 players). Empty without it."""
    try:
        from .car_seen_data import SEEN as d
    except ImportError:
        d = None
    if not isinstance(d, dict) or d.get('format') != 'astra-car-seen/1':
        return {'records': 0, 'places': {}, 'pairs': frozenset()}
    places = {s: n for s, n in (d.get('places') or {}).items() if isinstance(s, str) and isinstance(n, int) and n >= 0}
    pairs = frozenset((int(h, 16), w) for h, ws in (d.get('pairs') or {}).items()
                      if isinstance(h, str) and re.fullmatch(r'[0-9a-f]{8}', h) and isinstance(ws, str) and re.fullmatch(r'(?:[0-9a-f]{8})+', ws)
                      for w in _words(ws))
    return {'records': d.get('records') if isinstance(d.get('records'), int) else 0, 'places': places, 'pairs': pairs}


def _seen_pair(model, word):
    m = base_model(model)
    return (model, word) in seen()['pairs'] or (m, word) in seen()['pairs']


def has_place(model, place, word=None):
    """True when a car of this model has the place: one of its own lists, a handling setting every car takes, car_own_more.json,
    car_places.json, or the game kept that very part on such a car (car_kept.json; 2.1.5: or its cars held it, car_seen_data.py)."""
    m = base_model(model)
    if place in load()['cars'].get(m, {}) or place in _handling_places() or place in more().get(m, {}) or place in places_of().get(m, ()):
        return True
    return word is not None and ((model, word) in kept() or (m, word) in kept() or _seen_pair(model, word))


def parse(text):
    """The words of an f= or d= option, or None when its form does not check."""
    ws = text.split(',') if isinstance(text, str) else []
    if not 0 < len(ws) <= MAX or len(set(ws)) != len(ws) or not all(re.fullmatch(r'[0-9a-f]{8}', w) for w in ws):
        return None
    return [int(w, 16) for w in ws]


@functools.lru_cache(maxsize=1)
def _bike_words():
    from . import neon_vehicles as nv# (which imports this module)
    bikes = {m['hash'] for m in nv.catalog_data()['offer'].values() if nv.body_kind(m) == 'motorcycle'}
    return frozenset(w for h in bikes for ws in load()['cars'].get(h, {}).values() for w in ws), frozenset(bikes)


MAX_WORDS = 211                                     # the longest part list the game ever wrote (629 saves on the owner's PC)
NEVER_FOREIGN = re.compile(r'^(bodyshell|heli_body|turret|chassis\w*)$')      # another model's body, never (crash study 3c)
# 2026-12-16 (join, review of cars-fit item 2): the police kit is a set of WORDS (Save Garage's POLICE_MARKERS and ROOF_BARS,
# sgx garagepolice, by NotHGM), not places; 5d95d924 and e98f6ca0 are two of them (places 3b15e7e2 and 6bb95519). One rule with
# neon_vehicles._police_kept (crash study 3b): another model's kit word never goes on; a car that holds a kit word keeps it, and
# that place takes no other word; plan() never takes a kit word off.


@functools.lru_cache(maxsize=1)
def police_kit():
    """{kit word: its place} of Save Garage's police markers and roof light bars."""
    import garagepolice as gp
    return {w & 0xffffffff: place_of(w & 0xffffffff) for w in list(gp.POLICE_MARKERS) + [w for w, _ in gp.ROOF_BARS]}


# 2.1.5 police looks (Trial): the places that make a car look like the game's own patrol car of its model: the police kit (light
# bar, lights, siren, markers), the search light, sirens, roof and front lights, the push bar, the paint job and the body colours
# (the two-tone: black body, white doors is paint1 + paint2 + the "White panel" paint job of the '19 Buffalo's patrol car).
POLICE_LOOK = re.compile(r'^(3b15e7e2|2964c66a|6bb95519|searchlight|sirens_\w+|lights_(roof|front)|bullbars|livery(_roof)?|paint[123]_colour)$')


@functools.lru_cache(maxsize=1)
def police_looks():
    """{model hash: [[catalog id, name, slicktop, words (8 hex each, in one text)]]}: the game's own police versions of a model that
    our catalog offers as a police look on the normal car ('<id>_police' and '<id>_pv<config>', neon_vehicles POLICE_LOOKS and
    police_variants.json: the game's configurations, Save Garage 1.51.0 data), as the words of POLICE_LOOK and the police kit.
    The page offers them on a car of that model; car_editor.may() still decides each word at Done (never another model's kit)."""
    from . import neon_vehicles as nv
    kit, out = police_kit(), {}
    for i, m in sorted(nv.catalog_data()['offer'].items()):
        if not (i.endswith(nv.POLICE_SUFFIX) or nv.PV_SEP in i) or m.get('class') != 'Police' or (m.get('build') or {}).get('air'):
            continue
        ws = []
        for p in (m.get('build') or {}).get('parts') or ():
            w = p & 0xffffffff
            s = place_of(w)
            if s and (POLICE_LOOK.match(s) or w in kit) and w not in ws:
                ws.append(w)
        if ws:
            slick = bool((m.get('variant') or {}).get('slicktop')) or not any(place_of(w) == '3b15e7e2' or w in kit and kit[w] == '3b15e7e2' for w in ws)
            out.setdefault(m['hash'] & 0xffffffff, []).append([i, m.get('name') or i, slick, ''.join('%08x' % w for w in ws)])
    return out


def _kit_held(parts, place, word=None):
    """True when `parts` hold a police kit word in `place` (other than `word`)."""
    kit = police_kit()
    return any(kit.get(p & 0xffffffff) == place and (p & 0xffffffff) != word for p in parts)


STANCE = re.compile(r'^(wheel_\w+|suspension(_front|_rear)?)$')
# what the game did after driving with another car's part there (save study: dropped 2 of 2, 1 of 1, 1 of 1); the page says so
DROPS = {'46268fee': 'stickers', 'cargo': 'cargo', 'roof_attachments': 'roofbox'}


@functools.lru_cache(maxsize=1)
def proven_places():
    """Places a part of another model may go to (2026-12-16, the crash study): Save Garage's 26 (garagepartswap.SLOTS), every
    place where the game kept a part no data set gives the model after taking the car out (car_kept.json foreign_spawned), the
    handling settings and the stance words."""
    out = set(garagepartswap.SLOTS) | set(_handling_places())
    d = _json('car_kept.json') or {}
    out |= {place_of(w) for ws in (d.get('foreign_spawned') or {}).values() if isinstance(ws, str) for w in _words(ws)} - {None}
    out |= {s for s in load()['home'].values() if STANCE.match(s)}
    return frozenset(out)


@functools.lru_cache(maxsize=4096)
def _family(model, place, word):
    """The word belongs to this model's family: a model that lists it lists one of this model's own words of that place too."""
    cars, mine = load()['cars'], set(load()['cars'].get(base_model(model), {}).get(place, ()))
    return bool(mine) and any(word in o.get(place, ()) and mine & set(o.get(place, ())) for h, o in cars.items() if h != base_model(model))


# 2.1.8 Any part on any car (Trial; the owner, 2026-12-18: "Even like parts that doesn't go on the car, people still can add
# them, but they say like not tested yet. Maybe it will not work"). A part of another model that may() refuses ONLY because
# nobody has tried it on this car goes on when the user said yes to the page's warning for that very part (option a=):
#   own_only  the place is not proven for parts of other models (outside Save Garage's 26, never kept or seen, not the family)
#   no_place  this model has no such place (Save Garage: no_slot)
#   bike      a car part on a motorcycle, a motorcycle part on a car
# and only in a place of the body with a shape and a name (any_place: bumpers, spoilers, skirts, hoods, roofs, exhausts,
# grilles, fenders, lights, bars, racks, arches, seats ...). What is known to break stays refused whatever the page sends:
# another model's body, chassis or turret (crash study 3c), wheels (r= does rims), paint, plate, tracker, wear and dirt, the
# police kit (3b), two body shells, two parts in one place (the game keeps one), more than 211 words, every part of another
# model on an aircraft (it never came: couldn't deliver), a boat or a bicycle; stickers, paint jobs and cargo are not offered
# (the game dropped another car's 2 of 2, 1 of 1, 1 of 1). Places without a name (wear overlays, a digger's boom ...) neither.
ANY_WHY = ('own_only', 'no_place', 'bike')
ANY_NOT = re.compile(r'^(livery\w*|46268fee|sticker\w*|stickers_\w+|badges_sticker|mudflaps_stickers|plate_\w+|cargo|kits|chassis\w*|'
                     r'bodyshell|heli_body|turret|paint\w*|manufacturer_paint\w*|wear\w*|dirt|tracker)$')


@functools.lru_cache(maxsize=1)
def any_places():
    """The places where Any part on any car may put a part nobody tried on this car: named places of the body whose parts have a
    3D shape (shape_places), not a wheel part, a setting or one of ANY_NOT."""
    return frozenset(s for s in shape_places() if not re.fullmatch(r'[0-9a-f]{8}', s) and _shape(s) and not ANY_NOT.match(s))


@functools.lru_cache(maxsize=1)
def _bike_places():
    """The places of a motorcycle's frame (forks, handlebars, mudguards, fairings, sprocket: bike_* and sprocket, which only
    motorcycles, a bicycle and a quad have) and the places only motorcycles' own lists have."""
    bikes, cars = _bike_words()[1], load()['cars']
    on_bikes = {s for h in bikes for s in cars.get(h, {})}
    frame = {s for o in cars.values() for s in o if re.match(r'^(bike_\w+|sprocket)$', s)}
    return frozenset(frame | (on_bikes - {s for h, o in cars.items() if h not in bikes for s in o}))


@functools.lru_cache(maxsize=1)
def air_only():
    """The words only aircraft's own lists have (a helicopter's body kit, a jet's wing): Any part on any car never puts one on
    another vehicle (aircraft are where parts of other vehicles are known to break: air_foreign)."""
    from . import neon_vehicles as nv
    air = {m['hash'] & 0xffffffff for m in nv.catalog_data()['offer'].values() if (m.get('build') or {}).get('air')}
    cars = load()['cars']
    on_air = {w for h in air for ws in cars.get(h, {}).values() for w in ws}
    return frozenset(on_air - {w for h, o in cars.items() if h not in air for ws in o.values() for w in ws})


def _any_lift(model, place, word=None):
    """True when Any part on any car may lift may()'s untested refusals for a part in `place` on a car of this model: an
    any_places place; a place only motorcycles have (forks, handlebars ...) only on a motorcycle; never a part only aircraft have."""
    return place in any_places() and not (place in _bike_places() and model not in _bike_words()[1]) and word not in air_only()


def may(model, kind, word, parts=(), factory=(), anyway=False):
    """None when `word` may go on a car of this model and kind (catalog class), else why not: 'unknown', 'own_only', 'bike',
    'never', 'not_foreign', 'no_place' (the model has no such place), 'police_kit', 'too_many', 'shell'. anyway (2.1.8 Any part
    on any car, Trial): the user said yes to the warning for this part, so ANY_WHY's refusals go in an any_places place."""
    s = place_of(word)
    if s is None:
        return 'unknown'
    if NEVER.match(s):
        from . import wraps# 2026-12-16 Wraps & stickers (Trial): a body colour of the game's common
        if not wraps.known_colour(model, word):     # colours (wraps.json, cmn_paint1_colour_...) may go on; an aircraft only
            return 'never'                          # keeps its own build's
        return None if word in factory or kind not in AIR else 'own_only'
    if word in factory:
        return None
    if kind in AIR:
        return 'own_only'
    if _kit_held(parts, s, word):
        return 'police_kit'                         # the car holds a police kit word there: it stays (even for an own word)
    if own(model, word):
        return None
    if kind in OWN_ONLY:
        return 'own_only'
    if NOT_FOREIGN.match(s) or NEVER_FOREIGN.match(s):
        return 'not_foreign'
    if word in police_kit():
        return 'police_kit'                         # another model's police light bar or marker: own only
    if s in SHELLS and any(place_of(p) in SHELLS for p in parts):
        return 'shell'
    words, bikes = _bike_words()
    lift = bool(anyway) and _any_lift(model, s, word)     # 2.1.8: only the three untested refusals below, nothing above
    if not lift and (model in bikes) != (word in words) and (model in bikes or not _car_word(word)):
        return 'bike'
    if not lift and s not in proven_places() and (model, word) not in kept() and not _seen_pair(model, word) and not _family(model, s, word):
        return 'own_only'                           # 2026-12-16: a place nobody proved for parts of other models, outside the family
    if not lift and _shape(s, word) and not has_place(model, s, word):
        return 'no_place'                           # 2026-12-16: a body part where this model has no such place (Save Garage: no_slot)
    if parts and len([p for p in parts if place_of(p) != s]) + 1 > MAX_WORDS:
        return 'too_many'
    return None


WHEELISH = re.compile(r'^(rims|tyres|brakediscs|calipers|lights_rims)(_front|_rear)?$')


@functools.lru_cache(maxsize=1)
def _draws():
    return frozenset(_words((raw() or {}).get('draws') or ''))


@functools.lru_cache(maxsize=1)
def shape_places():
    """Places where any word has a 3D shape (the plan: decided per place, not per word: 8,073 words of these places have no file)."""
    d = _draws()
    return frozenset(s for s in {*load()['home'].values()} if any(w in d for o in load()['cars'].values() for w in o.get(s, ())))


def _shape(place, word=None):
    """A place of shapes on the body, not a setting and not a wheel part: only there the model must have the place. Settings
    (camber, spacing, engine ...) and wheel parts are judged by their own rules: the game kept a wheel_camber_front of another list on
    a Carbonizzare after spawning it (save study, 2026-12-15)."""
    return place in shape_places() and not WHEELISH.match(place) and place not in _handling_places()


@functools.lru_cache(maxsize=1)
def _not_bikes():
    words, bikes = _bike_words()
    return frozenset(w for h, o in load()['cars'].items() if h not in bikes for ws in o.values() for w in ws)


def _car_word(word):
    """True when some car that is no bike has the word, or no list of any model does (a handling option)."""
    return word in _not_bikes() or word not in _bike_words()[0]


def _clash(a, b):
    """Two places that set the same thing on the same axle: wheel_camber with wheel_camber_front (not _front with _rear), and
    (2026-12-16, Stance) the height for both axles with the height of one: no build of the game has both, and how the game
    would add them is not known."""
    x, y = AXLE.match(a), AXLE.match(b)
    return bool(x and y and x.group(1) == y.group(1) and a != b and (x.group(2) is None or y.group(2) is None)
                and ((a in FIT and b in FIT) or x.group(1) == 'suspension'))


def plan(parts, model, kind, put=(), off=(), finish=None, factory=(), anyway=()):
    """The parts list with `put` on, `off` taken off and the paint finish `finish` ('8 hex'): (new parts, {'on': n, 'off': n, 'other':
    n of other cars, 'any': n not tested on this model, 'finish': name}, words of other cars). Raises ValueError(why) when something
    may not be: nothing is guessed or left out without a word. factory: the parts of the car's own build. anyway (2.1.8, Trial):
    words of `put` the user put on through Any part on any car (may(anyway=True)); a word not in `put` is refused."""
    factory = [p & 0xffffffff for p in factory]
    anyway = {w & 0xffffffff for w in anyway}
    if not anyway <= {w & 0xffffffff for w in put}:
        raise ValueError('unknown')
    untested = set()
    home, out = load()['home'], [p & 0xffffffff for p in parts]
    places = [home.get(w) for w in put]
    if None in places or len(set(places)) != len(places):
        raise ValueError('unknown' if None in places else 'same_place')
    if any(_clash(a, b) for i, a in enumerate(places) for b in places[i + 1:]):
        raise ValueError('same_place')
    other = set()
    build = {home[p]: p for p in factory if p in home}
    for w in off:
        s = home.get(w)
        if s is None:
            raise ValueError('unknown')
        never = NEVER.match(s) and not COLOUR.match(s)  # (a body colour may come off again: Wraps & stickers, Trial)
        if never or s in places:
            raise ValueError('never' if never else 'same_place')
        if w not in out:
            raise ValueError('not_on_car')
        if w == build.get(s):
            raise ValueError('factory')
        if w in police_kit():
            raise ValueError('police_kit')          # a police car keeps its kit (crash study 3b)
        i = out.index(w)
        out[i:i + 1] = [build[s]] if s in build and build[s] not in out else []
    for w, s in zip(put, places):
        rest = [p for p in out if p != w]
        why = may(model, kind, w, rest, factory, anyway=w in anyway)
        if why:
            raise ValueError(why)
        if w in anyway and may(model, kind, w, rest, factory) is not None:
            untested.add(w)                         # 2.1.8: on only because the user said yes to "Not tested on this car"
        if not own(model, w) and w not in factory:
            other.add(w)
        if w in out and sum(home.get(p) == s for p in out) == 1:
            continue                                # (the '24 Schutzen has two stitching words, one car of the game in 11,130: one for both)
        old = [i for i, p in enumerate(out) if home.get(p) == s or (home.get(p) and _clash(home[p], s) and not own(model, p))]
        if any(out[i] in police_kit() and out[i] != w for i in old):
            raise ValueError('police_kit')          # a police car keeps its kit (crash study 3b)
        here = old[0] if old else len(out)
        out = [p for i, p in enumerate(out) if i not in old]
        out.insert(min(here, len(out)), w)
    if len(out) > MAX_WORDS and len(out) > len(parts):
        raise ValueError('too_many')
    what = {}
    if put:
        what['on'] = len(put)
    if off:
        what['off'] = len(off)
    if other:
        what['other'] = len(other)
    if untested:
        what['any'] = len(untested)
    if finish is not None:
        if kind in AIR:
            raise ValueError('own_only')
        out, what['finish'] = paint(out, finish)
    return out, what, other


# ---------------- the paint finish (Save Garage 1.57.0 PAINT FINISH) ----------------
LAYERS = tuple(frozenset(x['parts'][k] for x in garagepaint.FINISHES.values()) for k in range(3))
PAINT_ITEMS = frozenset(garagepaint.FINISHES)


def finish_name(h):
    x = garagepaint.FINISHES[h]
    return x['name'] or '%s %d' % ('Colour shift' if x['shift'] else 'Finish', sorted(k for k, v in garagepaint.FINISHES.items() if not v['name'] and v['shift'] == x['shift']).index(h) + 1)


def layers(parts):
    """The places of the car's three paint type words in `parts`, or None when it does not hold one for each layer."""
    got = [[i for i, p in enumerate(parts) if p in L] for L in LAYERS]
    return [x[0] for x in got] if all(len(x) == 1 for x in got) else None


def finish_now(parts):
    """The finish (8 hex) a car has, or None: its three type words are those of exactly this finish."""
    at = layers(parts)
    if at is None:
        return None
    have = tuple(parts[i] for i in at)
    hit = [h for h, x in garagepaint.FINISHES.items() if x['parts'] == have]
    hit.sort(key=lambda h: garagepaint.FINISHES[h]['name'] is None)
    return '%08x' % hit[0] if hit else None


def paint(parts, finish):
    if not isinstance(finish, str) or not re.fullmatch(r'[0-9a-f]{8}', finish) or int(finish, 16) not in garagepaint.FINISHES:
        raise ValueError('unknown')
    at = layers(parts)
    if at is None:
        raise ValueError('paint_layout')
    out = list(parts)
    for i, w in zip(at, garagepaint.FINISHES[int(finish, 16)]['parts']):
        out[i] = w
    return out, finish_name(int(finish, 16))


# ---------------- the page ----------------
def differs(parts, factory):
    """{place: the factory build's part there (8 hex) or ''} for every place where `parts` has another one than the factory, or none."""
    home = load()['home']
    a, b = ({home[p & 0xffffffff]: p & 0xffffffff for p in ps if (p & 0xffffffff) in home} for ps in (parts, factory))
    return {s: '%08x' % b[s] if s in b else '' for s in sorted({*a, *b}) if a.get(s) != b.get(s)} if b else {}


def doubled(parts):
    """The places that hold more than one word of `parts`."""
    seen, two = set(), set()
    for p in parts:
        s = place_of(p)
        if s is not None:
            (two if s in seen else seen).add(s)
    return two


def car(model_id):
    """/api/careditor_car: the part words of a car of the list as it comes, and its class by its body; or None."""
    from . import neon_vehicles as nv
    m = nv.catalog_data()['offer'].get(model_id) if isinstance(model_id, str) else None
    return None if m is None else {'ok': True, 'id': model_id, 'w': ''.join('%08x' % (p & 0xffffffff) for p in m['build']['parts'])}


@functools.lru_cache(maxsize=1)
def _page():
    d = raw()
    if d is None:
        return None
    fin = [{'h': '%08x' % h, 'n': finish_name(h), 'shift': x['shift'], 'shop': x['shop'], 'p': ''.join('%08x' % w for w in x['parts']), 'f': x['flakes']}
           for h, x in garagepaint.FINISHES.items() if x['shop'] or x['shift'] and h in garagepaint.OFFER]
    fin.sort(key=lambda x: (not x['shop'], x['shift'], x['n']))
    mounts = {}
    for w, b in garagepartswap.MOUNT.items():
        mounts.setdefault(''.join('%02x' % garagepartswap.BONES.index(x) for x in sorted(b, key=garagepartswap.BONES.index)), []).append('%08x' % w)
    from . import neon_vehicles as nv
    ours = {}
    for w, s in load()['ours'].items():
        ours.setdefault(s, []).append('%08x' % w)
    cp = car_parts.load(nv._base())
    cat = nv.catalog_data()
    ids = {m['id']: ['%08x' % m['hash'], nv.body_kind(m)] for m in cat['offer'].values()}
    # 1.2.7: the cars the catalog lists beside the offer, as a save has them (neon_vehicles._extra_entry: the Elegy's widebody;
    # _held_entries: a Boxville kept for no_wheels), so the page opens every owned car the old Car Studio opened
    for h, v in cp['extra'].items():
        base = cat['by_id'].get(v['base'])
        if base is not None:
            ids.setdefault(v['id'], ['%08x' % h, nv.body_kind(base)])
    for i, m in cat['held'].items():
        ids.setdefault(i, ['%08x' % m['hash'], nv.body_kind(m)])
    # 2.1.13: the plain cars of a model whose card is a one-off that comes beside them (neon_vehicles._plain_entries)
    for i in sorted(nv.PLAIN_BESIDE):
        if i in cat['offer']:
            ids.setdefault(i + nv.PLAIN_SUFFIX, ['%08x' % cat['offer'][i]['hash'], nv.body_kind(cat['offer'][i])])
    fit = _fit_page(d)
    return json.dumps(dict({k: v for k, v in d.items()}, ok=True, ours={s: ''.join(v) for s, v in ours.items()}, **fit,
                           ids=ids, bikes=['%08x' % h for h in sorted(_bike_words()[1])],
                           places={k: v['suffix'] for k, v in cp['slots'].items() if v['suffix']}, finishes=fin, mounts={k: ''.join(v) for k, v in mounts.items()},
                           bones={'%08x' % h: x for h, x in garagepartswap.SKELETON.items()}), ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def _fit_page(d):
    """2026-12-16 (fit check, Trial): what the page's ui/carfit.js needs: geo (engine/neon/car_geometry.json: joints, place boxes and
    ground of the measured cars, the measured verdicts, the limits), more (car_own_more.json), placesOf (car_places.json), kept
    (car_kept.json), base (body variants), handlingPlaces, bonehash (the mount points' joint hashes by number), and from
    car_names.json: xnames (a name where the game has none), dmg (damaged parts) and made (the model a part was made for)."""
    hx = lambda h: '%08x' % h
    out = {'geo': _json('car_geometry.json'), 'more': {hx(h): {s: ''.join(hx(w) for w in sorted(ws)) for s, ws in o.items()} for h, o in more().items()},
           'placesOf': {hx(h): sorted(ps) for h, ps in places_of().items()}, 'base': {hx(a): hx(b) for a, b in base_models().items()},
           'handlingPlaces': sorted(_handling_places()), 'bonehash': [hx(b) for b in garagepartswap.BONES], 'kept': {},
           'shapePlaces': sorted(s for s in shape_places() if not WHEELISH.match(s) and s not in _handling_places()), 'drops': DROPS,
           'maxWords': MAX_WORDS, 'proven': sorted(proven_places()), 'neverForeign': NEVER_FOREIGN.pattern, 'policeKit': {'%08x' % w: s for w, s in police_kit().items() if s},
           # 2.1.8 Any part on any car (Trial): where the page may offer a part nobody tried on this car, behind its warning (may
           # anyway); anyBike: of those, the places only motorcycles have (never on a car); anyAir: the parts only aircraft have (never)
           'anyPlaces': sorted(any_places()), 'anyBike': sorted(_bike_places() & any_places()), 'anyAir': ''.join('%08x' % w for w in sorted(air_only()))}
    for h, w in sorted(kept() | seen()['pairs']):                 # 2.1.5: the seen pairs go on as kept ones (may, has_place)
        out['kept'][hx(h)] = out['kept'].get(hx(h), '') + hx(w)
    # 2.1.5 (Trial): "What the game will show" (records per place of the real saves), the police looks of each model, and the
    # ground gap of the measured models (engine/neon/stance.json gaps: cm between the lowest body point and the ground), so the
    # Stance presets and the safe range know the ground also without the 3D view
    sn = seen()
    out['seen'] = {'records': sn['records'], 'places': sn['places']}
    out['police'] = {hx(h): v for h, v in sorted(police_looks().items())}
    st = _json('stance.json') or {}
    out['gaps'] = {h: g for h, g in (st.get('gaps') or {}).items() if isinstance(h, str) and re.fullmatch(r'[0-9a-f]{8}', h) and isinstance(g, (int, float)) and 0 < g < 200}
    # the Stance card's safe range: {place: [lo, hi]} of the steps any model's own lists hold (the game's own mod shop), as the
    # game's values (heights cm, wheel steps from no step); ui/car-stance.js shopRanges() makes the same from the lists
    shop, steps = {}, st.get('steps') or {}
    for o in load()['cars'].values():
        for s, ws in o.items():
            for w in ws if STANCE.match(s) else ():
                x = steps.get('%08x' % w)
                if isinstance(x, list) and len(x) >= 2 and x[0] == s and isinstance(x[1], int):
                    r = shop.setdefault(s, [x[1], x[1]])
                    r[0], r[1] = min(r[0], x[1]), max(r[1], x[1])
    out['stanceShop'] = dict(sorted(shop.items()))
    names = _json('car_names.json')
    if isinstance(names, dict) and isinstance(names.get('names'), dict):
        names = names['names']                      # 2.1.5: the file is {format, source, counts, names} since allcars (14164c9):
    xn, dmg, made = {}, [], {}                      # read as it was, xnames, dmg and made came out empty
    if isinstance(names, dict):
        have, draws = d.get('names') or {}, set(re.findall('.{8}', d.get('draws') or ''))
        for w, x in names.items():
            if not (isinstance(w, str) and re.fullmatch(r'[0-9a-f]{8}', w) and isinstance(x, dict)):
                continue
            if isinstance(x.get('n'), str) and x['n'] and w not in have:
                xn[w] = x['n'][:80]
            if x.get('k') == 'dmg':
                dmg.append(w)
            if w in draws and isinstance(x.get('m'), str) and re.fullmatch(r'[0-9a-f]{8}', x['m']):
                made[w] = x['m']
            elif w in draws and isinstance(x.get('m'), str) and re.fullmatch(r'[a-z0-9_]{1,40}', x['m']):
                from . import neon_vehicles as nv# 2.1.5: the file names the model ('digger'); the page wants its hash
                made[w] = '%08x' % (nv.joaat(x['m']) & 0xffffffff)
    out.update(xnames=xn, dmg=''.join(sorted(dmg)), made=made)
    return out


def page():
    """/api/careditor: the data for the page as JSON bytes (about 1 MB, the same for every save), or None."""
    return _page()
