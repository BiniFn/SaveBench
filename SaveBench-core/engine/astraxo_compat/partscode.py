# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage 1.57.0: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
r"""2026-12-11 Trial: car parts codes, Save Garage's third kind of share code (SGP1-, SGP2-, SGP3-; the owner: "Update the
new codes for him so they can be applied to us, and explain how they work"). There they are the presets of the Car Editor
Studio (its idea: expcodes), "Presets > Code". The format is Save Garage's (ui/sharecode2.js presetEncode and presetDecode,
ui/app.js stPreRead, 1.57.0), read here in Python exactly as strictly, so a code made there reads here and one made here reads
there.

HOW A CODE WORKS. It holds the PARTS of a car under a name, never a car: no plate, no app name, no item, nothing of the save it
was made in.
  name    up to 40 characters, shown only
  model   the car it was made on (joaat of the model's name). Only told: the parts may go on any car
  items   1 to 255 times [list, word]
    word  one part, as a car record holds it: 32 bits, the joaat of the part's name. Our Car Studio writes the same words
    list  which list of the mod shop it is in: the joaat of the slot's suffix ('spoiler', 'rims' ...). Often '' (left out): a
          word is in one list of a car only (true for every car in both tools' data, checked 2026-12-11), so the list is
          found again from the word
    word  '' (no word) = no part in this list. Save Garage writes it for a list that is empty on the car although its data has a
          part there on every build of the model
Put on a car, each part goes where that car's own list has it; a part the car's lists do not have is left out (fit below says
which, by name). Parts of a list both cars share (rims, finishes, plates, engine stages ...) go from any car to any car; a
bumper or a hood fits its own model only. "No part" never puts a part on: Save Garage takes the car's part off where that list
can be empty on its model, and else leaves it; here the car's part stays and that is said, only a paint job comes off.

THE THREE VERSIONS, the same content in fewer characters each time (14 parts: 180, 108 and 75)
  SGP1-<base64url>  bytes, big-endian: 1, the name's length and its UTF-8 bytes, the model, the number of items, each item's
                    list and word (0 for none), then the CRC-32 of 'SGP1' and those bytes
  SGP2-<base64url>  2, the name and the model the same way, then three groups, each with its number first: words alone, lists
                    with their word, lists without a part. CRC-32 of 'SGP2' and those bytes
  SGP3-<text>       (1.57.0; what Save Garage and this editor write) SGP2's groups as a string of bits. The model, a list and a
                    word are their PLACE in tables both tools hold (engine/sgx/sharecode2_data.py: 334 models, 58 lists,
                    9,931 parts): 9, 6 and 14 bits instead of 32. One that is in no table goes in whole behind a mark, so every
                    car still has a code. A letter of the name is 6 bits, a number only as long as it is (Elias gamma). The
                    text is Crockford's base32 in groups of 5 (no I, L, O or U, so it can be typed from a picture; I and L are
                    read as 1, O as 0). Zero bits fill the last letter; in front stands a 24-bit checksum: CRC-32 of 'SGP3',
                    all those bits as bytes and their number (2 bytes), its low 24 bits
The tables only ever grow: a code says which state of them it was made with, so an old code always reads, and one made with newer
tables than ours is refused (share_version), never read wrongly.

NOTHING HERE WRITES A SAVE. fit() turns the items into the choices our own Car Studio makes (a rim, a paint job, one part per mod
slot: neon_vehicles.pick_entry's and tune_entry's options r, l and m), so a part goes into a save only through that writer and
its checks, and only a part of the car's own lists: a code can bring no other word into a record.

A PASTED CODE IS A STRANGER'S. It is found in a chat message the way sharecodes.py finds a car code (spaces, line breaks, phone
dashes, markdown); the length is capped before any work; a refusal is a featurelib.FeatureError with one short code (ERRORS), never
a traceback.
"""
import base64
import re
import struct
import unicodedata
import zlib

from . import car_parts
from . import money
from . import neon_vehicles as nv
import featurelib as fl
import garagemods as gm
import outfitshare as osh
import sharecode2 as sc2

RIMS, LIVERY = car_parts.RIMS, car_parts.LIVERY
MAX_TEXT = 32000                       # a pasted text (sharecodes.MAX_TEXT)
MAX_CODE = 6000                        # characters of an SGP3 code (the longest possible one, 255 items in no table, has 5,400)
MAX_B64 = 4000                         # characters of an SGP1 or SGP2 code: Save Garage's own cap (the longest has 2,900)
MAX_TRIES = 400                        # pieces of a code wrapped over lines in a chat
MAX_ITEMS, MAX_NAME, MAX_NAME_BYTES = 255, 40, 120
NAME64 = ' abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-'      # a name of these only: 6 bits a letter
M32 = 0xffffffff
NO_PAINT = '00000000'                  # the Car Studio's "no paint job" (option l)
ERRORS = ('share_empty', 'share_too_long', 'share_not_code', 'share_version', 'share_checksum', 'share_bad_code',
          'share_no_parts', 'bad_request', 'garage_layout', 'stale_item', 'share_no_record', 'share_unsupported',
          'share_unknown_model')
# the code's head in a text, not inside a word or a link; underscores of chat markup before it (sharecodes.LEAD has the why)
HEAD = re.compile('(?<![A-Za-z0-9_/-])SGP' + osh.SPACE + '*(\\d{1,3})' + osh.SPACE + '*-', re.I)
LEAD = re.compile('(?<!_)_+(?=SG[VP]?' + osh.SPACE + '*\\d{1,3}' + osh.SPACE + '*-)', re.I)
PIECE = re.compile(osh.SPACE + '*([A-Za-z0-9_-]+)')
CROCK = re.compile('[%s-]*' % ''.join(sorted(sc2._CROCK_IN)))
_TO32 = {ord(c): '0123456789abcdefghijklmnopqrstuv'[i] for c, i in sc2._CROCK_IN.items()}
HEX8 = re.compile(r'[0-9a-f]{8}')


def _err(code, detail=None):
    return fl.FeatureError(code, detail)


def _h(v):
    return '%08x' % (v & M32)


def _j(s):
    return money.joaat(s) & M32


# ---------------------------------------------------------------- finding a code in a text
def find(text, others=()):
    """Where an SGP code stands in a pasted text: (the text as the readers look at it, the match of its head), or None when
    there is none, or when the text has the head of another code as well (`others`: sharecodes' car and outfit heads): such
    a text reads as it always did."""
    t = osh.DASHES.sub('-', osh.INVISIBLE.sub('', text))
    forms = (t, LEAD.sub('', t))                 # _SGP3-..._ in chat markup; a text with a head as it is is never touched
    if any(h.search(x) for h in others for x in forms):
        return None
    return next(((x, m) for x in forms for m in [HEAD.search(x)] if m), None)


def _pieces(t, at, cap):
    """The runs of a code's characters from place `at` on, over spaces and line breaks: up to MAX_TRIES, none after `cap`
    characters."""
    out, size = [], 0
    while len(out) < MAX_TRIES and size <= cap:
        p = PIECE.match(t, at)
        if not p:
            break
        out.append(p.group(1))
        at, size = p.end(), size + len(p.group(1))
    return out


def _adds_up(data):
    """True when the checksum of SGP3 data (Crockford's characters and dashes only) adds up: sharecode2.from_crockford's sum,
    worked out in one go, as a pasted text can have hundreds of readings."""
    s = data.replace('-', '')
    n = 5 * len(s) - sc2.CHECK_BITS
    if n <= 0:
        return False
    v = int(s.translate(_TO32), 32)
    return sc2.check('SGP3', v & ((1 << n) - 1), n) == v >> n


def _raw(ver, data):
    """The bytes of an SGP1 or SGP2 code's data without their checksum, or None when it does not add up or the data is not
    written the one way base64 writes it (Save Garage's stPreRead)."""
    if len(data) < 14 or len(data) > MAX_B64 or len(data) % 4 == 1:
        return None
    raw = base64.urlsafe_b64decode(data + '=' * (-len(data) % 4))
    if base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=') != data:
        return None
    body, crc = raw[:-4], struct.unpack('>I', raw[-4:])[0]
    return body if zlib.crc32(b'SGP%d' % ver + body) & M32 == crc else None


def _decode_at(t, m):
    """The code whose head is `m` in text t: its pieces joined one after the other, the first joining whose checksum adds up
    (a wrong one adds up once in 16 million tries for SGP3, in 4 billion for the others), then read strictly."""
    ver = int(m.group(1))
    if ver not in (1, 2, 3):
        raise _err('share_version', 'SGP%d' % ver)
    cap, data = MAX_CODE if ver == 3 else MAX_B64, ''
    for p in _pieces(t, m.end(), cap):
        x = p.rstrip('_') if ver == 3 else p                # __bold__ in markdown: its underscores after the code
        if not data and len(x) > cap:
            raise _err('share_too_long')
        data += x
        if len(data) > cap or ver == 3 and not CROCK.fullmatch(x):
            break                                           # a character no such code has: nothing after it belongs to it
        if ver == 3:
            if _adds_up(data):
                return _strict(3, lambda d=data: _read3(d))
            if x != p:
                break
            continue
        for y in (data, data.rstrip('_')):
            body = _raw(ver, y)
            if body is not None:
                return _strict(ver, lambda b=body: _read12(ver, b))
    raise _err('share_checksum')


def _strict(ver, fn):
    """What a code holds, checked as Save Garage checks it (stPreOk and "no list twice"): {'version', 'name', 'model',
    'items'}. Its checksum adds up, so anything wrong now was made wrong: share_bad_code."""
    try:
        name, model, items = fn()
        if not 1 <= len(items) <= MAX_ITEMS or len({h or 'w:' + w for h, w in items}) != len(items):
            raise ValueError('items')
    except (ValueError, struct.error, IndexError) as e:     # UnicodeDecodeError is a ValueError
        raise _err('share_bad_code', str(e)[:60]) from e
    return {'version': ver, 'name': plain(name), 'model': model, 'items': items}


def plain(text, n=MAX_NAME):
    """A stranger's name for the page: n characters, without control and direction characters."""
    return ''.join(c for c in text[:n] if unicodedata.category(c) not in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp') or c == '\u200d')


def _read12(ver, body):
    """(name, model, items) of an SGP1 or SGP2 code's bytes."""
    at = 0

    def take(n):
        nonlocal at
        if at + n > len(body):
            raise ValueError('bytes missing')
        at += n
        return body[at - n:at]
    byte = lambda: take(1)[0]                               # noqa: E731
    word = lambda: take(4).hex()                            # noqa: E731
    if byte() != ver:
        raise _err('share_version', 'SGP%d' % ver)
    name = take(byte()).decode('utf-8-sig')
    model, items = word(), []
    if ver == 1:
        for _ in range(byte()):
            h, w = word(), word()
            items.append([h, '' if w == NO_PAINT else w])
    else:
        items += [['', word()] for _ in range(byte())]
        items += [[word(), word()] for _ in range(byte())]
        items += [[word(), ''] for _ in range(byte())]
    if at != len(body):
        raise ValueError('bytes left over')
    return name, model, items


def _read3(data):
    """(name, model, items) of an SGP3 code's data."""
    r = sc2.Reader(*sc2.from_crockford('SGP3', data))
    t = sc2.get_set(r)                                      # share_version: a state of the tables this copy does not have
    model = _h(sc2.get_ref(r, 'models', t))
    if r.get(1) == 0:
        n = r.gamma()
        if n > MAX_NAME:
            raise ValueError('name')
        name = ''.join(NAME64[r.get(6)] for _ in range(n))
    else:
        n = r.gamma()
        if n > MAX_NAME_BYTES:
            raise ValueError('name')
        name = bytes(r.get(8) for _ in range(n)).decode('utf-8-sig')
        if all(c in NAME64 for c in name):
            raise ValueError('not the way it is written')
    items = []
    for kind in ('alone', 'pair', 'empty'):
        for _ in range(r.gamma()):
            if len(items) >= MAX_ITEMS:
                raise ValueError('items')
            h = '' if kind == 'alone' else _h(sc2.get_ref(r, 'pslots', t))
            items.append([h, '' if kind == 'empty' else _h(sc2.get_ref(r, 'parts', t))])
    sc2.end(r)
    return name, model, items


def decode(text):
    """A pasted text -> {'version': 1, 2 or 3, 'name', 'model': 8 hex, 'items': [[list or '', word or '']]} of the SGP code in
    it. Raises share_empty, share_too_long, share_not_code, share_version, share_checksum, share_bad_code."""
    if not isinstance(text, str) or not text.strip():
        raise _err('share_empty')
    if len(text) > MAX_TEXT:
        raise _err('share_too_long')
    hit = find(text)
    if hit is None:
        raise _err('share_not_code')
    return _decode_at(*hit)


# ---------------------------------------------------------------- writing a code
def encode(name, model, items, lists=None):
    """The SGP3 code of `items` [[list, word]] (8 hex; list '' = not told, word '' = no part) made on `model` (8 hex), the same
    text Save Garage writes. lists: the words (8 hex) of each mod shop list of the model, where known; a word in one of them
    only goes in without its list (shorter). Of the table states the one that gives the shortest code, the oldest of equals."""
    name = str(name or '').encode('utf-8', 'replace').decode('utf-8')[:MAX_NAME]
    while len(name.encode('utf-8')) > MAX_NAME_BYTES:
        name = name[:-1]
    if not isinstance(model, str) or not HEX8.fullmatch(model) or not 1 <= len(items) <= MAX_ITEMS \
            or not all(HEX8.fullmatch(w) if not h else HEX8.fullmatch(h) and (not w or HEX8.fullmatch(w)) for h, w in items) \
            or len({h or 'w:' + w for h, w in items}) != len(items):
        raise _err('share_bad_code', 'parts')
    count = {}
    for words in lists or ():
        for w in words:
            count[w] = count.get(w, 0) + 1
    alone, pairs, stock = [], [], []
    for h, w in items:
        if not w:
            stock.append(int(h, 16))
        elif not h or count.get(w) == 1:
            alone.append(int(w, 16))
        else:
            pairs.append((int(h, 16), int(w, 16)))
    best = None
    for t in range(1, sc2.SETS + 1):
        x = sc2.Writer()
        sc2.put_set(x, t)
        sc2.put_ref(x, 'models', t, int(model, 16))
        if all(c in NAME64 for c in name):
            x.put(0, 1)
            x.gamma(len(name))
            for c in name:
                x.put(NAME64.index(c), 6)
        else:
            raw = name.encode('utf-8')
            x.put(1, 1)
            x.gamma(len(raw))
            for c in raw:
                x.put(c, 8)
        x.gamma(len(alone))
        for w in alone:
            sc2.put_ref(x, 'parts', t, w)
        x.gamma(len(pairs))
        for h, w in pairs:
            sc2.put_ref(x, 'pslots', t, h)
            sc2.put_ref(x, 'parts', t, w)
        x.gamma(len(stock))
        for h in stock:
            sc2.put_ref(x, 'pslots', t, h)
        if best is None or x.n < best[1]:
            best = x.bits()
    return 'SGP3-' + sc2.to_crockford('SGP3', *best)


# ---------------------------------------------------------------- what the lists say about a part
# Save Garage 1.57.0's lists our Car Studio has no slot for: their names, for what is left out. Data first (_lists): a slot that
# engine/neon/car_parts.json gets later is used by itself, with its own name.
MORE_LISTS = {'bumper_f_canards': 'Canards', 'sidesteps': 'Side steps', 'interior_rollcage': 'Roll cage', 'steering': 'Steering wheel',
              'interior_shifter_head': 'Shifter', 'plaques': 'Plaque', 'tyres_sidewall_sticker': 'Tyre lettering'}
# The lists the shop gives many cars the same parts in (Save Garage 1.57.0: garagemods.SHARED, vehicleshare.SHARED_SLOTS). What our
# list for one car has of them is not all it can have: 39 of the 81 cars of the 8 test saves hold a part that their own list for that
# place lacks, and every one is in one of these lists (stitching, engine stages, tow hooks, plate designs ...; 2026-12-11)
SHARED = frozenset(gm.SHARED) | {'aerials', 'aerial_mounts', 'towing', 'bonnet_catches', 'interior_shifter_head', 'plaques', 'steering',
                                 'tyres_sidewall_sticker'}
# wheels of these rim families are for their own kind of vehicle; every other family is a car's
WHEEL_KIND = {'Motorbike': 'bike', 'Bicycle': 'bike', 'Quad bike': 'quad', 'Train': 'train', 'Spare wheel': 'spare'}
_DATA = {}


def _cp():
    return car_parts.load(nv._base())


def _rim_name(r):
    """A rim's name: the game's own with ours behind it where the rims data has both ("Sakiyama Cup Hero Rims (Race 008)", as
    Inspect save shows it), else ours."""
    ours = r.get('label') or r['m']
    return '%s (%s)' % (r['name'], ours) if r.get('name') else ours


def _lists():
    """{joaat(suffix): (our slot or None, its name)} of every mod shop list known here."""
    if 'lists' not in _DATA:
        out = {_j(s): (None, n) for s, n in MORE_LISTS.items()}
        out.update({_j(x['suffix']): (k, x['label']) for k, x in _cp()['slots'].items() if x['suffix']})
        out.update({_j('rims'): (RIMS, 'Rims'), _j('livery'): (LIVERY, 'Paint job')})
        _DATA['lists'] = out
    return _DATA['lists']


def _known():
    """{word: (our slot or None, the list's name, the part's name or None, True when a list of OURS has it)} of every part
    some list knows on any car: ours, then Save Garage's as engine/sgx has them (words our lists leave out)."""
    if 'known' not in _DATA:
        rd, cp, out = nv.rims_data(), _cp(), {}
        for mh, slots in gm.MODS.items():
            for s, (opts, stock, _) in slots.items():
                k, n = _lists().get(_j(s), (None, s))
                for w in gm.words(opts) + gm.words(stock):
                    out.setdefault(w, (k, n, cp['names'].get(w), False))
        for s, words in cp['members'].items():
            for w in words:
                out[w] = (s, cp['slots'][s]['label'], cp['names'].get(w), True)
        for slots in rd['mods'].values():
            for s, opts in slots.items():
                for w in opts:
                    if not out.get(w, (0, 0, 0, False))[3]:
                        out[w] = (s, (cp['slots'].get(s) or {'label': s})['label'], cp['names'].get(w), True)
        for words in rd['liveries'].values():
            for w in words:
                out[w] = (LIVERY, 'Paint job', cp['paint_names'].get(w), True)
        for w, r in rd['rims'].items():
            if not nv._is_cover(r):
                out[w] = (RIMS, 'Rims', _rim_name(r), True)
        _DATA['known'] = out
    return _DATA['known']


def _label(s):
    """The name of one of our slots."""
    return 'Rims' if s == RIMS else 'Paint job' if s == LIVERY else (_cp()['slots'].get(s) or {'label': s})['label']


def _suffix(s):
    """A slot's suffix, as a code names its list; None for a slot of ours without one."""
    return s if s in (RIMS, LIVERY) else (_cp()['slots'].get(s) or {}).get('suffix')


def _his_lists(mh):
    """{suffix: {'options': frozenset(words), 'stock': (words), 'nullable'}} of a model's mod shop lists as Save Garage has them
    (engine/sgx), or {}. stock: the parts its factory builds have there; nullable: a build can have none."""
    if ('his', mh) not in _DATA:
        _DATA[('his', mh)] = {s: dict(x, options=frozenset(x['options'])) for s, x in gm.slots(mh).items()}
    return _DATA[('his', mh)]


def _his_list(mh, s):
    """One of our slots in _his_lists, or {} (a slot of ours without a suffix, or one that model has no list for)."""
    return _his_lists(mh).get(_suffix(s)) or {}


def _wheel_of(parts):
    """The word of a parts list's wheel (never an aero cover), or None (neon_vehicles._wheel gives its model's name)."""
    rims = nv.rims_data()['rims']
    return next((p for p in parts if p in rims and not nv._is_cover(rims[p])), None)


def _rim_fits(mh, now, w):
    """Our writer takes any rim for any car with a wheel (neon_vehicles._choices); a code made on a car must not put a car's
    rim on a motorbike. A rim fits when Save Garage's list for this model has it, or when it is the same kind of wheel as
    the one on the car (their lists agree with the kinds on all 215 models, but for six golf carts and buggies that
    have quad rims too)."""
    rims = nv.rims_data()['rims']
    kind = lambda x: WHEEL_KIND.get(rims[x].get('family'), 'car')                  # noqa: E731
    return kind(w) == kind(now) or w in _his_list(mh, RIMS).get('options', ())


# ---------------------------------------------------------------- putting parts on a car
def plain_parts(mid):
    """The parts of a model's plain build (our catalog's), [] when it has none. A body variant (the Elegy's widebody) has
    its base model's."""
    cat = nv.catalog_data()
    mid = next((x['base'] for x in _cp()['extra'].values() if x['id'] == mid), mid)
    m = cat['offer'].get(mid) or cat['by_id'].get(mid) or {}
    return [p & M32 for p in (m.get('build') or {}).get('parts') or ()]


def _part_in(car, s, parts):
    """The word of slot s in a parts list of this car (its own, or its plain build's), or None. A word that any car has in that
    slot counts, as for our writer (car_parts.members): a car can hold a part its own list does not have (SHARED)."""
    rd = nv.rims_data()
    if s == RIMS:
        return _wheel_of(parts)
    words = rd['liveries'].get(car['id'], ()) if s == LIVERY else car_parts.members(_cp(), rd['mods'].get(car['id'], {}), s)
    return next((p for p in parts if p in words), None)


def new_car(mid):
    """Catalog entry `mid` as fit() takes it, or None when the phone list has no such car."""
    m = nv.catalog_data()['offer'].get(mid)
    if m is None or not (m.get('build') or {}).get('parts'):
        return None
    base = m.get('base') or m['id']
    return {'id': base, 'hash': m['hash'] & M32, 'parts': [p & M32 for p in m['build']['parts']], 'plain': plain_parts(base)}


def owned_car(rec):
    """A car record of a save as fit() takes it, or None for a model without lists here."""
    mid = nv._model_id(rec['model'])
    parts = nv._parts_of(rec['blob'])
    return None if mid is None or parts is None else {'id': mid, 'hash': rec['model'] & M32, 'parts': parts, 'plain': plain_parts(mid)}


def choice(base, pick):
    """The Car Studio's text for a car and fit()'s 'set': '<id>|r=..|l=..|m=..' for a new car (neon_vehicles.pick_entry), '<record
    key>|...' for an owned one (tune_entry)."""
    o = ['%s=%s' % (k, pick[k]) for k in ('r', 'l') if pick.get(k)]
    if pick.get('m'):
        o.append('m=' + ','.join(pick['m'].values()))
    return '|'.join([base] + o)


def fit(car, items, made_on=None):
    """The items of a code on one car (new_car or owned_car): {'set': {'r', 'l', 'm'}, 'used', 'left'}. made_on: the model hash
    the code was made on.
    set   the Car Studio choices that change the car: r a rim, l a paint job ('00000000': none), m {slot: part}; only those it
          has (a part that is on the car already needs no choice)
    used  [{slot, label, name, hex, now}]: what goes on, in the code's order; hex '' for "no part". now: it is so already
    left  [{slot or None, label or None, name or None, hex, why}]: what does not. why:
          'not_on_car'   only another model's list has the part, or this car has no such list
          'no_list'      our list for this car does not have it yet: no list of ours does, or only another car's though the code
                         was made on this very model, Save Garage's list for this car has it, or it is a list cars share (SHARED)
          'stock_empty'  "no part" where the car has one: it stays
          'same_slot'    a later item of the code is for the same place
    Save Garage does the same (stPreApply): the list by its name or from the word, a part the car's list does not have is
    skipped, and of two items for one list the later one stays. "No part" never puts a part on there either. It takes the part
    off (leaves it where no build of the model is without one); our writer swaps parts and never takes one off, except a paint
    job, so only that comes off here, on a car that can be without one."""
    rd, cp, mid, parts = nv.rims_data(), _cp(), car['id'], car['parts']
    mine, paints = rd['mods'].get(mid, {}), rd['liveries'].get(mid, set())
    have, wheel, same = set(parts), _wheel_of(parts), made_on is not None and car['hash'] == made_on
    on, left = {}, []

    def name(s, w):
        if s == RIMS:
            return _rim_name(rd['rims'][w])
        if s == LIVERY:
            return cp['paint_names'].get(w)
        return mine[s][w][1]

    def out(s, n, lab, w, why):
        left.append({'slot': s, 'label': lab, 'name': n, 'hex': w, 'why': why})

    for h, w in items:
        stays = False
        if not w:                                            # no part in this list
            s, lab = _lists().get(int(h, 16), (None, None))
            here = (wheel or _wheel_of(car['plain'])) if s == RIMS else paints if s == LIVERY else s in mine
            if not here:
                out(s, None, lab, '', 'no_list' if s is None or same else 'not_on_car')
                continue
            n, now = None, _part_in(car, s, parts) is None
            stays = not now and not (s == LIVERY and _his_list(car['hash'], s).get('nullable'))
            w = NO_PAINT if s == LIVERY and not stays else ''
        else:
            want = int(w, 16)
            now = want in have
            if want in rd['rims'] and not nv._is_cover(rd['rims'][want]):
                s = RIMS if wheel is not None and _rim_fits(car['hash'], wheel, want) else None
            elif want in paints:
                s = LIVERY
            else:
                s = next((k for k, opts in mine.items() if want in opts), None)
            if s is not None:
                lab, n = _label(s), name(s, want)
            else:
                s, lab, n, ours = _known().get(want, (None, None, None, False))
                if lab is None and h:
                    s, lab = _lists().get(int(h, 16), (None, None))
                if not now:
                    yet = not ours or same or s in mine and _suffix(s) in SHARED or any(want in x['options'] for x in _his_lists(car['hash']).values())
                    out(s, n, lab, w, 'no_list' if yet and not (s == RIMS and wheel is None) else 'not_on_car')
                    continue
        was = on.pop(s or w, None)                           # of two items for one place the later one counts
        if was is None and s:                                # (the earlier one can be a "no part" that was told as staying)
            was = next((left.pop(i) for i, x in enumerate(left) if (x['slot'], x['why']) == (s, 'stock_empty')), None)
        if was is not None and was['hex'] != w:
            out(was['slot'], was['name'], was['label'], was['hex'], 'same_slot')
        if stays:
            out(s, None, lab, '', 'stock_empty')
        else:
            on[s or w] = {'slot': s, 'label': lab, 'name': n, 'hex': w, 'now': now}
    # the writer's own rule on the choices, the one it will use: what it does not take is never offered (not seen on any car)
    pick = _pick_of(on)
    if pick and nv._choices(parts, mid, _options(pick)) is None:
        for s in [s for s, u in on.items() if not u['now'] and nv._choices(parts, mid, _options(_pick_of({s: u}))) is None]:
            u = on.pop(s)
            out(s, u['name'], u['label'], u['hex'], 'no_list')
        pick = _pick_of(on)
    return {'set': pick, 'used': list(on.values()), 'left': left}


def _pick_of(on):
    """The Car Studio choices {'r', 'l', 'm': {slot: hex}} of fit()'s used parts: those that change the car."""
    pick = {}
    for s, u in on.items():
        if u['now']:
            continue
        if s in (RIMS, LIVERY):
            pick['r' if s == RIMS else 'l'] = u['hex']
        else:
            pick.setdefault('m', {})[s] = u['hex']
    return pick


def _options(pick):
    return {k: ','.join(v.values()) if k == 'm' else v for k, v in pick.items()}


def fit_owned(st, k, items, made_on=None):
    """fit() on the car with record key k (an int) of a save (neon_vehicles._state), with one why more: 'rows', the save's rows
    for that part under the car are not as the game writes them (two of them, or an editor's leftovers), so the writer
    does not touch it (neon_vehicles._row_plan, car_rows_changed; 2 of the 81 cars in the test saves). Told here: at
    Prepare it would refuse everything prepared with it. None for a car without lists here."""
    rec = st['by_key'][k]
    car = owned_car(rec)
    if car is None:
        return None
    f, at = fit(car, items, made_on), [r for r, x in enumerate(st['row_keys']) if x == k]

    def writes(pick):
        new, _, slots = nv._choices(car['parts'], car['id'], _options(pick))
        try:
            nv._row_plan(st, at[0], car['id'], car['parts'], new, slots)
            return True
        except money.SaveError:
            return False
    if f['set'] and len(at) == 1 and not writes(f['set']):
        bad = [u for u in f['used'] if not u['now'] and not writes(_pick_of({u['slot']: u}))]
        keep = [u for u in f['used'] if u not in bad]
        if not writes(_pick_of({u['slot']: u for u in keep})):
            bad, keep = [u for u in f['used'] if not u['now']], [u for u in f['used'] if u['now']]
        f['left'] += [{'slot': u['slot'], 'label': u['label'], 'name': u['name'], 'hex': u['hex'], 'why': 'rows'} for u in bad]
        f['used'], f['set'] = keep, _pick_of({u['slot']: u for u in keep})
    return f


# ---------------------------------------------------------------- the answers for the page
def car_of(mh):
    """(our lists' id, the phone list's id, the car's name) of the model hash a code names; None for each one not known here."""
    cat, mid = nv.catalog_data(), nv._model_id(mh)
    m = cat['offer'].get(mid) if mid else None
    if m is not None and m['hash'] & M32 == mh:
        return mid, m['id'], nv.game_name(m)
    x = _cp()['extra'].get(mh)                               # a body variant with lists of its own (the Elegy's GTA+ widebody)
    base = cat['by_id'].get(x['base']) if x else cat['by_hash'].get(mh)
    if base is None:
        return mid, None, None
    return mid, None, '%s (%s)' % (nv.game_name(base), cat['variants'].get(mh, 'variant')) if x else nv.game_name(base)


def info(p):
    """What a decoded code holds, for the page (sharecodes.read's answer): {'kind': 'parts', 'trial': True, 'code' (the same
    parts as a clean SGP3 code), 'version', 'name', 'model', 'id' (our car, or None), 'car' (its name, or None), 'n',
    'items': [{slot, label, name, hex ('' for "no part"), known}]}."""
    mid, entry, car = car_of(int(p['model'], 16))
    mine, rows = nv.rims_data()['mods'].get(mid, {}) if mid else {}, []
    for h, w in p['items']:
        s, lab, n, ours = _known().get(int(w, 16), (None, None, None, False)) if w else (None, None, None, False)
        if lab is None and h:
            s, lab = _lists().get(int(h, 16), (None, None))
            ours = ours or not w and s is not None
        if w and s in mine and int(w, 16) in mine[s]:
            n = mine[s][int(w, 16)][1]                       # the name this car's own list gives it
        rows.append({'slot': s, 'label': lab, 'name': n, 'hex': w, 'known': ours})
    return {'kind': 'parts', 'trial': True, 'code': encode(p['name'], p['model'], p['items']), 'version': p['version'],
            'name': p['name'], 'model': p['model'], 'id': entry, 'car': car, 'n': len(p['items']), 'items': rows}


def read_at(hit):
    """find()'s answer -> info(). For sharecodes.read: any other error is share_bad_code, never a traceback."""
    try:
        return info(_decode_at(*hit))
    except fl.FeatureError:
        raise
    except Exception as e:                       # noqa: BLE001 - untrusted input
        raise _err('share_bad_code', type(e).__name__) from e


def read(text):
    """A pasted text -> info(), or one of ERRORS."""
    if not isinstance(text, str) or not text.strip():
        raise _err('share_empty')
    if len(text) > MAX_TEXT:
        raise _err('share_too_long')
    hit = find(text)
    if hit is None:
        raise _err('share_not_code')
    return read_at(hit)


def _state(b):
    try:
        _, secs, _, _, _, i_inv, i_veh = nv._sections(b)
        st = nv._state(secs[i_inv], secs[i_veh])
    except (money.SaveError, KeyError, IndexError, TypeError, ValueError):
        raise _err('garage_layout')
    if st.get('why') == 'layout' or not st.get('cols'):
        raise _err('garage_layout')
    return st


def fits(b, text, also=None):
    """/api/share_parts_fit: the parts of a code on the cars of save b, read only: {'code', 'name', 'model', 'id', 'car', 'n',
    'cars': [{'k' (record key, None for a new car), 'id', 'name', 'plate', 'same' (the code's own model), 'set', 'used', 'left'
    (fit)}]}: every car on the list the Car Studio can change, those of the code's model first, then by how many of its items go
    on (used), then in the list's order; last the plain new car of that model when the phone list has it. also (2026-12-13, a
    code pasted in the Car Studio): the phone-list id of the new car that is open there; it stands after that one."""
    p = decode(text)
    x, mh, st = info(p), int(p['model'], 16), _state(b)
    cars = []
    for c in nv.my_cars(st):
        f = fit_owned(st, int(c['k'], 16), p['items'], mh) if c.get('k') else None
        if f is not None:
            cars.append(dict({'k': c['k'], 'id': c['id'], 'name': c['name'], 'plate': c['plate'],
                              'same': st['by_key'][int(c['k'], 16)]['model'] & M32 == mh}, **f))
    cars.sort(key=lambda c: (not c['same'], -len(c['used'])))
    for mid in [x['id']] + [also] * (isinstance(also, str) and also != x['id']):
        car = new_car(mid) if mid else None
        if car is None:
            continue
        f = fit(car, p['items'], mh)
        e = nv.pick_entry(choice(mid, f['set']))
        if e is not None and not e.get('refused'):
            cars.append(dict({'k': None, 'id': mid, 'name': nv._name(e), 'plate': None, 'same': car['hash'] == mh}, **f))
    return dict({k: x[k] for k in ('code', 'name', 'model', 'id', 'car', 'n')}, cars=cars)


def car_code(b, key):
    """/api/share_parts_code: the SGP3 code of the parts of the car with record key `key` (8 hex) in save b that differ from its
    model's plain build: its rim, its paint job and the part of every mod slot. {'code', 'key', 'id', 'model', 'name', 'n',
    'items', 'off', 'length', 'trial'}. A list where the plain build has a part and this car has none goes in as "no part"
    (Save Garage writes only those that are never empty on the model; it reads the others too). off: the names of these lists,
    also of one the code has no word for (a slot of ours without a suffix: none today). Refuses: bad_request, garage_layout,
    stale_item, share_no_record, share_unsupported (a record the Car Studio cannot read), share_unknown_model, share_no_parts
    (nothing differs)."""
    k = nv._hex8(key.strip()) if isinstance(key, str) else None
    if not k:
        raise _err('bad_request', 'key')
    st = _state(b)
    if k not in st['row_keys']:
        raise _err('stale_item')
    rec = st['by_key'].get(k)
    if rec is None:
        raise _err('share_no_record')
    if not nv._tunable(rec, set(st['row_keys'])):
        raise _err('share_unsupported', 'record')
    car = owned_car(rec)
    if car is None:
        raise _err('share_unknown_model')
    return dict(_made(car, nv._car_name(st, st['row_keys'].index(k))[1]), key=_h(k))


def _made(car, name, was=None):
    """car_code's answer (without 'key') for a car as owned_car or new_car give it: its parts that differ from its plain build.
    was: the parts of a new car before the picks: a special version (the police Tempesta) may come without a part the plain
    car has, and that part picked for it is told too."""
    items, off = [], []
    for s in [RIMS, LIVERY] + list(nv._studio_slots(car['id'])):          # the mod slots in the Car Studio's order
        now, stock, suffix = _part_in(car, s, car['parts']), _part_in(car, s, car['plain']), _suffix(s)
        if now == stock and (was is None or now == _part_in(car, s, was)):
            continue
        if now is None:
            off.append(_label(s))
        if now is not None or suffix:
            items.append([_h(_j(suffix)) if suffix else '', _h(now) if now is not None else ''])
    if not items:
        raise _err('share_no_parts')
    name = str(name or '')
    code = encode(name, _h(car['hash']), items, [[_h(w) for w in x['options']] for x in _his_lists(car['hash']).values()])
    return {'code': code, 'id': car['id'], 'model': _h(car['hash']), 'name': name[:MAX_NAME], 'n': len(items),
            'items': items, 'off': off, 'length': len(code), 'trial': True}


def build_code(b, pick):
    """2026-12-13, Car Studio 3D (Trial), /api/share_build_code: car_code of a car as it stands in the Car Studio now, with
    the picks that are not in the save yet. pick: the Car Studio's own text (ui/app.js studioPick), '<catalog id>|r=..|l=..|m=..'
    or '<id>|x=<a shared build>' for a new car, '<record key>|...' for a car of save b; alone without a pick. A typed plate (p)
    and Bulletproof (b, 1.1.0) are left out: a parts code has neither (armour is no slot of a shop; a whole car code,
    sharecodes.car_code, carries it). 'key' is None for a new car. Refuses as car_code does, and what the Car Studio
    itself would not take (bad_request)."""
    if not isinstance(pick, str) or len(pick) > MAX_TEXT:
        raise _err('bad_request', 'pick')
    head, *opts = pick.split(nv.CUSTOM_SEP)
    opts = [x for x in opts if not x.startswith(('p=', 'b='))]
    text = nv.CUSTOM_SEP.join([head] + opts)
    car = new_car(head)
    if car is not None:
        e = nv.pick_entry(text)
        if e is None or e.get('refused'):
            raise _err('bad_request', 'pick')
        return dict(_made(dict(car, parts=[p & M32 for p in e['build']['parts']]), nv.game_name(e), car['parts']), key=None)
    if not opts:
        return car_code(b, head)
    t = nv.tune_entry(text)
    if t is None:
        raise _err('bad_request', 'pick')
    k, o = t
    st = _state(b)
    if k not in st['row_keys']:
        raise _err('stale_item')
    rec = st['by_key'].get(k)
    if rec is None:
        raise _err('share_no_record')
    if not nv._tunable(rec, set(st['row_keys'])):
        raise _err('share_unsupported', 'record')
    car = owned_car(rec)
    if car is None:
        raise _err('share_unknown_model')
    got = nv._tuned_parts(car['parts'], car['id'], o)
    if got is None:
        raise _err('bad_request', 'pick')
    return dict(_made(dict(car, parts=[p & M32 for p in got[0]]), nv._car_name(st, st['row_keys'].index(k))[1]), key=_h(k))
