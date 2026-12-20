# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# MODIFIED part of Save Garage 1.56.0 engine/vehicleshare.py (Copyright (C) 2026 NotHGM, GPL-3.0 with the additional
# terms in NOTICE-SaveGarage, https://github.com/NotHGM/save-garage, commit 1ce831edcaab). This is a modified version.
# Ported into Astra XO in 0.8.9 (Trial): the SGV1 vehicle share code, read and written exactly as Save Garage does, so a
# code made here reads in Save Garage and the other way round. What was changed:
#   - only the code part is here (vehicleshare.py lines 75-505: the bits, the builds a code is written against, the car
#     dict, encode, clean, decode) and _code_base (as code_base). Not ported: the .sgvehicle.json file, export (Astra XO's
#     own engine/sharecodes.py car_code reads the car and cleans it the same way), catalogue_check and preview (they need
#     Save Garage 1.56.0's garagemods and garage, which engine/sgx (1.52.0) does not have).
#   - 2026-12-11: ONE rule of catalogue_check is ported after all, share_wrong_part for a car's words (SHARED_SLOTS,
#     _body_owners and _own_words as body_owners and own_words, the loop as wrong_parts): a word that garagemods knows
#     as a body part of other models only. It runs on the garagemods this engine/sgx has (1.55.0's shop slots,
#     garagemods.SHARED, count where that list exists). With 1.52.0's lists it refuses a PART of what Save Garage
#     1.56.0 refuses and never a word 1.56.0 accepts (measured 2026-12-11: no such word on any catalog model; about
#     10,000 (model, word) pairs of 1.56.0's lists are not known here); with 1.56.0's garagemods it gives its answer
#     word for word (engine/test_share_codes.py checks both). Its rules for the rows under a car are not ported: no
#     row of a code is written here.
#   - 2026-12-11: the SGV2 code of Save Garage 1.57.0 (its engine/vehicleshare.py, commit 0962b68de5fd, from "the SGV2
#     code" on: _v2 ... encode2, _decode2) is ported at the end of this file, on its sharecode2.py and
#     sharecode2_data.py (engine/sgx, 1.57.0, unchanged). Changed there: decode2 is its own function with decode's
#     errors (decode stays the SGV1 reader; its caller picks by the version in the code), the items a row can name are
#     worked out once per car and not again for every row (_row_items: the same lists in the same order), and
#     first_reading (our own) finds the code among the words of a chat without trying each reading from its start.
#     NEW_RECIPES is the one build 1.57.0 added to the 360 that codes are written against: without it a code of that
#     car would be refused here (share_base_changed). Every reader here takes it, the SGV2 writer too, the SGV1 writer
#     not: Save Garage 1.56.0 could not read that code.
#   - 2026-12-11, engine/sgx is the whole of 1.57.0 now (tools/vendor_savegarage.py), so its standoutdata.RECIPES holds
#     that build too: bases() leaves it out for the SGV1 writer, as before. The share_wrong_part rule follows 1.57.0's
#     _body_owners and _own_words: the upgrades' words (garage.UPGRADES; its induction slot offers the turbo) are no
#     model's body part, and a model's own words count every build 1.57.0 has for it.
#   - 2026-12-16 (1.2.7): Save Garage 1.58.0's police spec (f472c372, its vehicleshare.py LIVERIES AND THE POLICE SPEC):
#     the car dict may hold 'spec': 'police' (OPT_KEYS, check_car), the SGV2 writer puts one 1 bit after the rows for it
#     and the reader takes that bit instead of refusing it as "bits left over"; SGV1 has no place for it (encode refuses,
#     encode_any writes SGV2 then). A code without the bit is written and read exactly as before.
#   - imports: Save Garage's modules come from engine/sgx (all of 1.57.0 since 2026-12-11): featurelib, garage,
#     garagedata, garagelooks, garagemods, garagestock, sharecode2, standoutdata (1.56.0's builds and NEW_RECIPES),
#     vehiclenames and vehicleshare_data (the same as 1.56.0's).
#   - garagemods.words (1.56.0) is a plain hex split here (_words): garagestock's parts_hex has no '|' list references.
#   - _Reader reads from a string of bits (the same bits, the same errors; linear time on a long code).
#   - decode turns any other error into share_bad_code (input from strangers: never a traceback); _decode is the
#     original logic.
#   - the docstrings and comments are shortened; the logic is kept line for line, so it can be compared with the original.
#   - 1.2.7, from Save Garage 1.63.1 (bdf5ee11): clean() as 6ecd1937 has it (zero-width characters out, typographic
#     dashes as '-', curly quotes around a code: a code pasted from a chat read 'not a code'); _decode2 reads the one
#     trailing 1 bit SGV2 writes since 1.58.0 for a car on its model's police spec (f472c372: 'bits left over' here before)
#     and the car dict may then hold 'spec': 'police' (OPT_KEYS, as 1.58.0's); no writer here makes it.
# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Vehicle share codes, SGV1 and SGV2 (Save Garage's formats, docs/vehicle-share.md there): one car as a text code to
paste in a chat. Nothing here writes a save.

THE CAR DICT
  model   8 hex   the record's model;  preset  8 hex   OriginalPresets, 00000000 for none
  name    [8 hex, 8 hex]  the phone app's name words (vehiclenames.NAMES), 00000000 for none
  plate   8 characters (A-Z, 0-9, spaces) or the game's placeholder 'BOB  RU' + NUL or space
  words   [8 hex]  the record's part words in their order;  rows  [[item, slot, equipped, quantity]]  rows under the car

THE CODE: SGV1-<base64url>  (a big-endian bit string, then the CRC-32 of b'SGV1' + those bytes): encode, decode
THE SHORT CODE OF 1.57.0: SGV2-<base62>  (the same car, 24 bits of checksum first): encode2, decode2, at the end

REFUSED (featurelib.FeatureError, .detail says more where it helps)
  share_empty, share_too_long, share_outfit_code, share_not_code, share_version, share_checksum, share_bad_code,
  share_base_changed, share_unknown_model.
"""
import base64
import difflib
import re
import struct
import zlib

import featurelib as fl
import garage as g
import garagedata as gd
import garagelooks as gl
import garagemods as gm
import garagestock as gs
import sharecode2 as sc2
import standoutdata as sd
import vehiclenames as vn
import vehicleshare_data as vd

VERSION = 1
PREFIX = 'SGV%d' % VERSION
MAX_CODE = 8000                       # characters, after taking out spaces and line breaks (the longest real car: ~1,300)
MAX_WORDS = 1024
MAX_ROWS = 256
MAX_QTY = 0xffff
M32 = 0xffffffff
J = g.J
HEX8 = re.compile(r'[0-9a-fA-F]{8}')
B64 = re.compile(r'[A-Za-z0-9_-]*')
PLATE_ALPHABET = ' 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
PLACEHOLDERS = ('BOB  RU\x00', 'BOB  RU ')            # the game's "no plate", NUL or space last, as records hold it
CAR_KEYS = {'model', 'preset', 'name', 'plate', 'words', 'rows'}
OPT_KEYS = {'spec'}                               # 1.2.7 (Save Garage 1.58.0): 'spec': 'police', only when the record is on it
ALL_KEYS = CAR_KEYS | OPT_KEYS
INVISIBLE = re.compile('[\u00ad\u200b-\u200d\u2060\ufeff]')     # Save Garage 6ecd1937: a chat's invisible characters
DASHES = re.compile('[\u2010-\u2015\u2212\ufe58\ufe63\uff0d]')   # and its typographic dashes
MARKER = 0x41c9fac3                                    # the non-spawnable marker (garage.OMITTED_PARTS)
# slots a car's own row is never at: the property, garage and parking spot slots (as garage._standout_build refuses)
NEVER_SLOTS = frozenset({g.S_PROPERTY, g.S_AMBIENT, g.S_GARAGE, *g.SPOT})
ERRORS = ('share_empty', 'share_too_long', 'share_outfit_code', 'share_not_code', 'share_version', 'share_checksum',
          'share_bad_code', 'share_base_changed', 'share_unknown_model')

WORD_INDEX = {w: i for i, w in enumerate(vd.WORDS)}
ITEM_INDEX = {w: i for i, w in enumerate(vd.ITEMS)}
SUFFIX_INDEX = {s: i for i, s in enumerate(vd.SUFFIXES)}
# word code: a prefix, then the index in vd.WORDS (tiers of 256, 4,096 and 32,768 words), or 111 and the raw word
WORD_TIERS = ((0b0, 1, 8, 0), (0b10, 2, 12, 256), (0b110, 3, 15, 256 + 4096))
ITEM_BITS = 13                                         # 0 and 13 bits for an item of vd.ITEMS (6,844 < 8,192), 1 + raw
SUFFIX_BITS = 7                                        # 0 and 7 bits for a suffix of vd.SUFFIXES (72 < 128)
BASE_NONE, BASE_STOCK, BASE_DONOR, BASE_BUILD = 0, 1, 2, 3
assert len(vd.ITEMS) <= 1 << ITEM_BITS and len(vd.SUFFIXES) <= 1 << SUFFIX_BITS
assert len(vd.WORDS) <= 256 + 4096 + (1 << 15) and len(vn.NAMES) < 128


def _err(code, detail=None):
    e = fl.FeatureError(code)
    if detail:
        e.detail = detail
    return e


def _h(v):
    return '%08x' % (v & M32)


def _words(x):
    """The words of a hex string (garagemods.words for a string without '|' references)."""
    return tuple(int(x[k:k + 8], 16) for k in range(0, len(x), 8))


# ---------------------------------------------------------------- bits
class _Writer:
    def __init__(self):
        self.v, self.n = 0, 0

    def put(self, x, k):
        self.v = (self.v << k) | (x & ((1 << k) - 1))
        self.n += k

    def gamma(self, n):
        """Elias gamma code of n + 1 (n >= 0): as many 0 bits as it has bits less one, then its bits."""
        x = n + 1
        L = x.bit_length()
        self.put(0, L - 1)
        self.put(x, L)

    def data(self):
        pad = -self.n % 8
        return (self.v << pad).to_bytes((self.n + pad) // 8, 'big')


class _Reader:
    # Astra XO: the bits as a '0'/'1' string (Save Garage keeps one big int and shifts it for every read)
    def __init__(self, data):
        self.bits, self.n, self.at = ''.join('{:08b}'.format(c) for c in data), 8 * len(data), 0

    def get(self, k):
        if self.at + k > self.n:
            raise ValueError('bytes missing')
        x = int(self.bits[self.at:self.at + k], 2) if k else 0
        self.at += k
        return x

    def gamma(self):
        z = 0
        while self.get(1) == 0:
            z += 1
            if z > 24:
                raise ValueError('number too large')
        return ((1 << z) | self.get(z)) - 1

    def end(self):
        rest = self.n - self.at
        if rest >= 8 or self.get(rest) != 0:
            raise ValueError('bytes left over')


def _put_word(w, x):
    i = WORD_INDEX.get(x)
    if i is not None:
        for prefix, plen, bits, base in WORD_TIERS:
            if i - base < 1 << bits:
                w.put(prefix, plen)
                w.put(i - base, bits)
                return
    w.put(0b111, 3)
    w.put(x, 32)


def _get_word(r):
    for prefix, plen, bits, base in WORD_TIERS:
        if r.get(1) == 0:
            i = base + r.get(bits)
            if i >= len(vd.WORDS):
                raise ValueError('word index')
            return vd.WORDS[i]
    return r.get(32)


def _word_bits(x):
    i = WORD_INDEX.get(x)
    if i is not None:
        for _, plen, bits, base in WORD_TIERS:
            if i - base < 1 << bits:
                return plen + bits
    return 35


def _gamma_bits(n):
    return 2 * (n + 1).bit_length() - 1


# ---------------------------------------------------------------- the builds a code's words can be written against
# Save Garage 1.57.0's one new build (its standoutdata.RECIPES; its other builds are 1.56.0's, compared 2026-12-11): the
# "2-Stroke Sanchez", "Save & hash provided by undercoverboss/135" as its file says. Only its part words, in their order.
NEW_RECIPES = {(0x2ef89e46, 0xa4046314): {'parts': _words(
    'a7d6341f232be68ae0f0ec50ad145442a8770f4982ee83b89fdfdd32c1c0b1045dbe22d494c044669a1abc9178389f4638928febec366eee'
    '63372268ae53da7bd5cb132d68bc3b8fe1c1726c6245668d91f603a721f9822ed9452171785d7af91771567a13dfa405e4b53d8d05f50f71'
    'bbac3e4d951d9c0cd8882d17b6831b621a0723f289f88ab3674d1aa8bcf151cd19e5410278a686bb80a306cf9dbf0777f95b2eb3d10fed8f'
    '173aa9aa09ceafdcbc628eaf339ed6ccd3b84bbb5e3342e96e48e7fb549f5634eeeae935702e66d0a6d967d034d218d4c65b24b0158f6880'
    '6c59d549bc6158e342bd327a6e1dfe0f99f16c5dd8b99985073a6a55d5e959db2e45989975bc8391b3c82c102b2c47f5e04db9f216f1ee64'
    '9aa0f688730708476f2fdc35f3228b6665e4753ec002d4c4cb07350a69f4d17a8fc2983076e19c890722449e5e7b55500f6f331dbc9e52e4'
    '582ae550c37bfb6b7a80631ecad9c1befa8e4f07a4ffeb5f549554c624aa9d2c8a41368792693f2a1cce735119acf96aea503f3b5ad7b6f6'
    'd19b3a401e729e475c7c0f631eff7cde620d6c508b5ca4568b0388f223fe509b717f85ba4a46e8b78dd00968538bb3699e6befe319a3fa89'
    '3afa08103ec79964d063ced8cd48345226c653907d72166dd935995882b443e20ae1da7456776c55')}}


def bases(mh, new=False):
    """[(kind, key, words)] of the builds Save Garage has for a model, in a fixed order: its garagestock build, its
    garagedata donor, its standout recipes and game configuration looks (key: the preset or look id). new: 1.57.0's
    builds (NEW_RECIPES too), as it lists them; else 1.56.0's (engine/sgx's standoutdata is 1.57.0's: without
    NEW_RECIPES)."""
    out = []
    d = gs.STOCK.get(mh)
    if d is not None:
        out.append((BASE_STOCK, 0, _words(d['parts_hex'])))
    d = gd.DONORS.get(mh)
    if d is not None:
        ws = g.record_words(bytes.fromhex(d['hex']))
        if ws:
            out.append((BASE_DONOR, 0, tuple(ws)))
    for table in ({**sd.RECIPES, **NEW_RECIPES} if new else {k: r for k, r in sd.RECIPES.items() if k not in NEW_RECIPES}, gl.LOOKS):
        for (m, key), r in sorted(table.items()):
            if m == mh:
                out.append((BASE_BUILD, key, tuple(r['parts'])))
    return out


def _base(mh, kind, key):
    for k, kk, ws in bases(mh, True):                  # a reader knows every build either version writes against
        if k == kind and (kind != BASE_BUILD or kk == key):
            return ws
    return None


# ------------------------------------------- a part of another car (vehicleshare.catalogue_check: share_wrong_part)
# mod slots whose parts the game shares between models (rims, liveries, aerials, tow hitches): a part of one of these
# from another model's list is no sign of a wrong code (the owner's cars carry such rims and tow hitches)
SHARED_SLOTS = frozenset({'rims', 'livery', 'aerials', 'aerial_mounts', 'towing'}) | frozenset(getattr(gm, 'SHARED', ()))
_BODY_OWNERS = []
_OWN_WORDS = {}


def body_owners():
    """{word: {model}} of the parts of every model's own body slots (garagemods.MODS, not SHARED_SLOTS). Not the
    upgrades' words (garage.UPGRADES: the same on every vehicle class), as in 1.57.0, whose induction slot offers the turbo."""
    if not _BODY_OWNERS:
        own, every = {}, {u['word'] for u in g.UPGRADES.values()}
        for mh, slots in gm.MODS.items():
            for slot, (opts, stock, _) in slots.items():
                if slot in SHARED_SLOTS:
                    continue
                for w in gm.words(opts) + gm.words(stock):
                    if w not in every:
                        own.setdefault(w, set()).add(mh)
        _BODY_OWNERS.append(own)
    return _BODY_OWNERS[0]


def own_words(mh):
    """Every word Save Garage's lists hold for a model: the options and stock parts of its mod slots, and its builds
    (1.57.0's, as its _own_words counts them)."""
    if mh not in _OWN_WORDS:
        ws = set()
        for slot in gm.slots(mh).values():
            ws.update(slot['options'])
            ws.update(slot['stock'])
        for _, _, b in bases(mh, True):
            ws.update(b)
        _OWN_WORDS[mh] = frozenset(ws)
    return _OWN_WORDS[mh]


_BODY_SLOTS = []


def body_slots():
    """{word: {slot}}: the body slots (garagemods.MODS, not SHARED_SLOTS) each part of body_owners() is listed in."""
    if not _BODY_SLOTS:
        where, every = {}, {u['word'] for u in g.UPGRADES.values()}
        for mh, slots in gm.MODS.items():
            for slot, (opts, stock, _) in slots.items():
                if slot in SHARED_SLOTS:
                    continue
                for w in gm.words(opts) + gm.words(stock):
                    if w not in every:
                        where.setdefault(w, set()).add(slot)
        _BODY_SLOTS.append(where)
    return _BODY_SLOTS[0]


def other_parts(mh, words):
    """1.2.7, adapted from Save Garage 1.60.0 (vehicleshare.other_parts, truckcode-160, PARTS FROM OTHER CARS IN A CODE):
    (kept, skipped) of wrong_parts(mh, words), each [(word, slot)] in their order. kept: the slot is one this model has
    (garagemods.slots: the part goes in, as shared); skipped: no slot of that name on this model (left out)."""
    where, mine, kept, skipped = body_slots(), gm.slots(mh), [], []
    for w in wrong_parts(mh, words):
        slots = sorted(where.get(w, ()))
        have = [s for s in slots if s in mine]
        (kept if have else skipped).append((w, (have or slots or [None])[0]))
    return kept, skipped


def wrong_parts(mh, words):
    """The words (ints, in their order) that are a body part of other models only: what Save Garage's import refuses
    as share_wrong_part (it names the first one)."""
    owners, own, out = body_owners(), None, []
    for w in words:
        if w in owners and mh not in owners[w]:
            own = own if own is not None else own_words(mh)
            if w not in own:
                out.append(w)
    return out


def _fingerprint(ws):
    return zlib.crc32(b''.join(struct.pack('<I', w) for w in ws)) & 0xffff


def _diff(base, words):
    """[(copy, delete, [inserted words])] turning base into words, consuming base exactly."""
    out = []
    copy = dele = 0
    ins = []
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(a=base, b=words, autojunk=False).get_opcodes():
        if op == 'equal':
            if dele or ins:
                out.append((copy, dele, ins))
                copy, dele, ins = 0, 0, []
            copy += a1 - a0
        else:
            dele += a1 - a0
            ins = ins + list(words[b0:b1])
    out.append((copy, dele, ins))
    return out


def _diff_bits(ops):
    return sum(_gamma_bits(c) + _gamma_bits(d) + _gamma_bits(len(i)) + sum(_word_bits(x) for x in i) for c, d, i in ops)


# ---------------------------------------------------------------- the car dict
def _hex8(v, what, code):
    if not isinstance(v, str) or not HEX8.fullmatch(v):
        raise _err(code, what)
    return int(v, 16)


def _plate_ok(p):
    return isinstance(p, str) and len(p) == 8 and (p in PLACEHOLDERS or all(c in PLATE_ALPHABET for c in p))


def check_car(car, code='share_bad_code'):
    """The car dict read strictly -> the same dict, normalised (lower-case hex)."""
    if not isinstance(car, dict) or set(car) - CAR_KEYS - OPT_KEYS or not CAR_KEYS <= set(car):
        raise _err(code, 'fields')
    model = _hex8(car['model'], 'model', code)
    if 'spec' in car and (car['spec'] != 'police' or model not in g.POLICE_SPEC):
        raise _err(code, 'spec')                    # 1.2.7 (Save Garage 1.58.0 SPEC): only 'police', only on a police-spec model
    preset = _hex8(car['preset'], 'preset', code)
    name = car['name']
    if not isinstance(name, list) or len(name) != 2:
        raise _err(code, 'name')
    n = [_hex8(x, 'name', code) for x in name]
    if any(x and x not in vn.BY_HASH for x in n):
        raise _err(code, 'name')
    if not _plate_ok(car['plate']):
        raise _err(code, 'plate')
    words, rows = car['words'], car['rows']
    if not isinstance(words, list) or not 1 <= len(words) <= MAX_WORDS:
        raise _err(code, 'words')
    ws = [_hex8(x, 'words', code) for x in words]
    if any(w in (0, M32) for w in ws) or len(set(ws)) != len(ws):
        raise _err(code, 'words')
    if not model:
        raise _err(code, 'model')
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise _err(code, 'rows')
    rs = []
    for r in rows:
        if not isinstance(r, list) or len(r) != 4 or not isinstance(r[2], bool) or type(r[3]) is not int:
            raise _err(code, 'rows')
        item, slot = _hex8(r[0], 'rows', code), _hex8(r[1], 'rows', code)
        if not item or not slot or slot in NEVER_SLOTS or not 1 <= r[3] <= MAX_QTY:
            raise _err(code, 'rows')
        rs.append([_h(item), _h(slot), r[2], r[3]])
    if len({r[1] for r in rs}) != len(rs):
        raise _err(code, 'rows')
    out = {'model': _h(model), 'preset': _h(preset), 'name': [_h(x) for x in n], 'plate': car['plate'],
           'words': [_h(w) for w in ws], 'rows': rs}
    if 'spec' in car:                               # 1.2.7: kept (OPT_KEYS)
        out['spec'] = 'police'
    return out


# ---------------------------------------------------------------- the code
def encode(car, use_base=True):
    """A car dict -> its code. use_base False writes the words without a build to start from (for measuring)."""
    car = check_car(car)
    mh = int(car['model'], 16)
    m = g.MODELS.get(mh)
    if m is None:
        raise _err('share_unknown_model')
    if 'spec' in car:
        raise _err('share_bad_code', 'spec')            # 1.2.7: SGV1 has no place for it (Save Garage 1.58.0); encode_any
    w = _Writer()
    w.put(mh, 32)
    preset = int(car['preset'], 16)
    w.put(1 if preset else 0, 1)
    if preset:
        w.put(preset, 32)
    n1, n2 = (int(x, 16) for x in car['name'])
    w.put(1 if (n1 or n2) else 0, 1)
    if n1 or n2:
        w.put(vn.INDEX[n1] if n1 else 0, 7)
        w.put(vn.INDEX[n2] if n2 else 0, 7)
    plate = car['plate']
    if plate in PLACEHOLDERS:
        w.put(PLACEHOLDERS.index(plate), 2)
    else:
        w.put(2, 2)
        for c in plate:
            w.put(PLATE_ALPHABET.index(c), 6)
    words = [int(x, 16) for x in car['words']]
    best = (_gamma_bits(len(words) - 1) + sum(_word_bits(x) for x in words), None)
    if use_base:
        for kind, key, base in bases(mh):
            ops = _diff(base, words)
            bits = 2 + (32 if kind == BASE_BUILD else 0) + 16 + _diff_bits(ops)
            if bits < best[0]:
                best = (bits, (kind, key, base, ops))
    if best[1] is None:
        w.put(BASE_NONE, 2)
        w.gamma(len(words) - 1)
        for x in words:
            _put_word(w, x)
    else:
        kind, key, base, ops = best[1]
        w.put(kind, 2)
        if kind == BASE_BUILD:
            w.put(key, 32)
        w.put(_fingerprint(base), 16)
        for c, d, ins in ops:
            w.gamma(c)
            w.gamma(d)
            w.gamma(len(ins))
            for x in ins:
                _put_word(w, x)
    sfx = {J('slotid_vmod_%s_base_%s' % (m['name'], s)) & M32: i for s, i in SUFFIX_INDEX.items()} if m['name'] else {}
    w.gamma(len(car['rows']))
    for item, slot, eq, qty in car['rows']:
        item, slot = int(item, 16), int(slot, 16)
        if item in ITEM_INDEX:
            w.put(0, 1)
            w.put(ITEM_INDEX[item], ITEM_BITS)
        else:
            w.put(1, 1)
            w.put(item, 32)
        if slot in sfx:
            w.put(0, 1)
            w.put(sfx[slot], SUFFIX_BITS)
        elif slot == g.S_TRUNK:
            w.put(0b10, 2)
        elif slot == g.S_REGISTRATION:
            w.put(0b110, 3)
        else:
            w.put(0b111, 3)
            w.put(slot, 32)
        w.put(1 if eq else 0, 1)
        w.put(1 if qty != 1 else 0, 1)
        if qty != 1:
            w.gamma(qty - 2)
    body = w.data()
    crc = zlib.crc32(PREFIX.encode('ascii') + body) & M32
    return '%s-%s' % (PREFIX, base64.urlsafe_b64encode(body + struct.pack('>I', crc)).decode('ascii').rstrip('='))


def clean(text):
    """A pasted code without the chat's wrapping: spaces and line breaks out, backticks or quotes around it."""
    if not isinstance(text, str):
        raise _err('share_empty')
    if len(text) > MAX_CODE * 4:
        raise _err('share_too_long')
    t = re.sub(r'\s+', '', DASHES.sub('-', INVISIBLE.sub('', text))).strip('`\'"<>\u201c\u201d\u2018\u2019')
    if not t:
        raise _err('share_empty')
    if len(t) > MAX_CODE:
        raise _err('share_too_long')
    return t


def decode(text):
    """A code -> the car dict. Raises featurelib.FeatureError with one of ERRORS, nothing else (Astra XO)."""
    try:
        return _decode(text)
    except fl.FeatureError as e:
        if str(e) in ERRORS:
            raise
        raise _err('share_bad_code', str(e)) from e
    except Exception as e:                          # noqa: BLE001 - untrusted input: never a traceback
        raise _err('share_bad_code', type(e).__name__) from e


def _decode(text):
    """Save Garage's decode, line for line."""
    t = clean(text)
    if re.fullmatch(r'(?i)SG\d{1,3}-[LJ]-.*', t):
        raise _err('share_outfit_code')
    m = re.fullmatch(r'(?i)SGV(\d{1,3})-(.*)', t)
    if not m:
        raise _err('share_not_code')
    if int(m.group(1)) != VERSION:
        raise _err('share_version', m.group(1))
    data = m.group(2)
    if not B64.fullmatch(data) or len(data) % 4 == 1:
        raise _err('share_checksum')
    raw = base64.urlsafe_b64decode(data + '=' * (-len(data) % 4))
    if base64.urlsafe_b64encode(raw).decode('ascii').rstrip('=') != data or len(raw) < 5:
        raise _err('share_checksum')
    body, (crc,) = raw[:-4], struct.unpack('>I', raw[-4:])
    if zlib.crc32(PREFIX.encode('ascii') + body) & M32 != crc:
        raise _err('share_checksum')
    try:
        r = _Reader(body)
        mh = r.get(32)
        preset = r.get(32) if r.get(1) else 0
        n1 = n2 = 0
        if r.get(1):
            i1, i2 = r.get(7), r.get(7)
            if i1 > len(vn.NAMES) or i2 > len(vn.NAMES) or not (i1 or i2):
                raise ValueError('name')
            n1 = vn.NAMES[i1 - 1][1] if i1 else 0
            n2 = vn.NAMES[i2 - 1][1] if i2 else 0
        pk = r.get(2)
        if pk == 3:
            raise ValueError('plate')
        plate = PLACEHOLDERS[pk] if pk < 2 else ''.join(PLATE_ALPHABET[_index(r.get(6), len(PLATE_ALPHABET))] for _ in range(8))
        kind = r.get(2)
        if kind == BASE_NONE:
            n = r.gamma() + 1
            if n > MAX_WORDS:
                raise ValueError('words')
            words = [_get_word(r) for _ in range(n)]
        else:
            key = r.get(32) if kind == BASE_BUILD else 0
            fp = r.get(16)
            m = g.MODELS.get(mh)
            if m is None:
                raise _err('share_unknown_model')
            base = _base(mh, kind, key)
            if base is None or _fingerprint(base) != fp:
                raise _err('share_base_changed')
            words, at = [], 0
            while True:
                c, d, k = r.gamma(), r.gamma(), r.gamma()
                if at + c + d > len(base) or len(words) + c + k > MAX_WORDS:
                    raise ValueError('words')
                words += base[at:at + c]
                at += c + d
                words += [_get_word(r) for _ in range(k)]
                if at == len(base):
                    break
        m = g.MODELS.get(mh)
        if m is None:
            raise _err('share_unknown_model')
        sfx = vd.SUFFIXES
        nrows = r.gamma()
        if nrows > MAX_ROWS:
            raise ValueError('rows')
        rows = []
        for _ in range(nrows):
            item = vd.ITEMS[_index(r.get(ITEM_BITS), len(vd.ITEMS))] if r.get(1) == 0 else r.get(32)
            if r.get(1) == 0:
                if not m['name']:
                    raise ValueError('slot')
                slot = J('slotid_vmod_%s_base_%s' % (m['name'], sfx[_index(r.get(SUFFIX_BITS), len(sfx))])) & M32
            elif r.get(1) == 0:
                slot = g.S_TRUNK
            elif r.get(1) == 0:
                slot = g.S_REGISTRATION
            else:
                slot = r.get(32)
            eq = bool(r.get(1))
            qty = r.gamma() + 2 if r.get(1) else 1
            rows.append([_h(item), _h(slot), eq, qty])
        r.end()
    except ValueError as e:
        raise _err('share_bad_code', str(e)) from e
    car = {'model': _h(mh), 'preset': _h(preset), 'name': [_h(n1), _h(n2)], 'plate': plate,
           'words': [_h(w) for w in words], 'rows': rows}
    return check_car(car)


def _index(i, n):
    if i >= n:
        raise ValueError('index')
    return i


def code_base(code):
    """'stock', 'donor', 'build' or None: what the words of a (valid) code are written against (Save Garage's _code_base)."""
    raw = base64.urlsafe_b64decode(code.split('-', 1)[1] + '=' * (-len(code.split('-', 1)[1]) % 4))
    r = _Reader(raw[:-4])
    r.get(32)
    if r.get(1):
        r.get(32)
    if r.get(1):
        r.get(14)
    if r.get(2) == 2:
        r.get(48)
    return {BASE_NONE: None, BASE_STOCK: 'stock', BASE_DONOR: 'donor', BASE_BUILD: 'build'}[r.get(2)]


def base_key(code):
    """(kind, key, fingerprint) of a valid code's words (key and fingerprint None for BASE_NONE): for the page and tests."""
    raw = base64.urlsafe_b64decode(code.split('-', 1)[1] + '=' * (-len(code.split('-', 1)[1]) % 4))
    r = _Reader(raw[:-4])
    r.get(32)
    if r.get(1):
        r.get(32)
    if r.get(1):
        r.get(14)
    if r.get(2) == 2:
        r.get(48)
    kind = r.get(2)
    if kind == BASE_NONE:
        return kind, None, None
    key = r.get(32) if kind == BASE_BUILD else 0
    return kind, key, r.get(16)


# ---------------------------------------------------------------- the SGV2 code (Save Garage 1.57.0, its sharecode2.py)
# After the checksum (sharecode2.to_base62), as bits:
#   gamma(set - 1)                       the table set (sharecode2.py TABLE SETS)
#   ref MODELS                           the model
#   1 bit (+ ref PRESETS)                the preset, or none
#   1 bit (+7+7), 2 bits (+48)           the name and the plate, as SGV1
#   2 bits and the words                 as SGV1 (a build's key as ref PRESETS), a word against WORDS2: SGV1's frozen
#                                        words, then the set's sharecode2 words, in SGV1's tiers
#   gamma(rows), then each row: its slot (SGV1's codes, the suffix against SUFFIXES2), its item, equipped, quantity (SGV1)
#   An item: where the car has part words whose mod-shop item goes at this slot (ROWITEMS, "cands"), 0 and its place
#   among them (1 bit and no more for most rows); else where it is the item of one of the car's part words (any slot,
#   "own"), 10 and its place among those; else 11 and ref ITEMS2 (SGV1's frozen items, then the set's). A choice that
#   can't be taken isn't written (no cands: no first bit; no own: no second).
VERSION2 = 2
PREFIX2 = 'SGV%d' % VERSION2
_V2 = {}


def _v2(t):
    """The SGV2 tables of set t: (word index, words, item index, items, suffixes, {word: [(item, suffix)]})."""
    if t not in _V2:
        words = vd.WORDS + sc2.table('words', t)
        items = vd.ITEMS + sc2.table('items', t)
        rows = {}
        for w, it, s in sc2.table('rowitems', t):
            rows.setdefault(w, []).append((it, s))
        _V2[t] = ({w: i for i, w in enumerate(words)}, words, {x: i for i, x in enumerate(items)}, items,
                  vd.SUFFIXES + sc2.table('suffixes', t), rows)
    return _V2[t]


def _put_word2(w, x, T):
    i = T[0].get(x)
    if i is not None:
        for prefix, plen, bits, base in WORD_TIERS:
            if i - base < 1 << bits:
                w.put(prefix, plen)
                w.put(i - base, bits)
                return
    w.put(0b111, 3)
    w.put(x, 32)


def _word2_bits(x, T):
    i = T[0].get(x)
    if i is not None:
        for _, plen, bits, base in WORD_TIERS:
            if i - base < 1 << bits:
                return plen + bits
    return 35


def _get_word2(r, T):
    for prefix, plen, bits, base in WORD_TIERS:
        if r.get(1) == 0:
            i = base + r.get(bits)
            if i >= len(T[1]):
                raise ValueError('word index')
            return T[1][i]
    return r.get(32)


def _row_items(words, mname, T):
    """({slot: cands}, own): for each slot the items the car's part words put there, and the items of any of its part
    words, each once, in the order of the words. Save Garage's _row_choices gives the same two lists for one slot; a
    code may have 1,024 words and 256 rows, so here the slots' names are hashed once per car (Astra XO)."""
    own, at, slots = {}, {}, {}
    for wd in words:
        for it, s in T[5].get(wd, ()):
            own[it] = True
            if mname:
                if s not in slots:
                    slots[s] = J('slotid_vmod_%s_base_%s' % (mname, s)) & M32
                at.setdefault(slots[s], {})[it] = True
    return {sl: list(v) for sl, v in at.items()}, list(own)


def _width(n):
    return max(n - 1, 0).bit_length()


def _put_item2(w, item, cands, own, T):
    if cands:
        if item in cands:
            w.put(0, 1)
            w.put(cands.index(item), _width(len(cands)))
            return
        w.put(1, 1)
    if own:
        if item in own:
            w.put(0, 1)
            w.put(own.index(item), _width(len(own)))
            return
        w.put(1, 1)
    n = len(T[3])
    k = n.bit_length()
    i = T[2].get(item)
    if i is None:
        w.put(n, k)
        w.put(item, 32)
    else:
        w.put(i, k)


def _get_item2(r, cands, own, T):
    if cands and r.get(1) == 0:
        return cands[_index(r.get(_width(len(cands))), len(cands))]
    if own and r.get(1) == 0:
        return own[_index(r.get(_width(len(own))), len(own))]
    n = len(T[3])
    i = r.get(n.bit_length())
    if i == n:
        return r.get(32)
    return T[3][_index(i, n)]


def _bits2(car, t):
    T = _v2(t)
    mh = int(car['model'], 16)
    m = g.MODELS[mh]
    w = sc2.Writer()
    sc2.put_set(w, t)
    sc2.put_ref(w, 'models', t, mh)
    preset = int(car['preset'], 16)
    w.put(1 if preset else 0, 1)
    if preset:
        sc2.put_ref(w, 'presets', t, preset)
    n1, n2 = (int(x, 16) for x in car['name'])
    w.put(1 if (n1 or n2) else 0, 1)
    if n1 or n2:
        w.put(vn.INDEX[n1] if n1 else 0, 7)
        w.put(vn.INDEX[n2] if n2 else 0, 7)
    plate = car['plate']
    if plate in PLACEHOLDERS:
        w.put(PLACEHOLDERS.index(plate), 2)
    else:
        w.put(2, 2)
        for c in plate:
            w.put(PLATE_ALPHABET.index(c), 6)
    words = [int(x, 16) for x in car['words']]
    best = (_gamma_bits(len(words) - 1) + sum(_word2_bits(x, T) for x in words), None)
    for kind, key, base in bases(mh, True):
        ops = _diff(base, words)
        bits = 2 + (sc2.ref_bits('presets', t, key) if kind == BASE_BUILD else 0) + 16 + \
            sum(_gamma_bits(c) + _gamma_bits(d) + _gamma_bits(len(i)) + sum(_word2_bits(x, T) for x in i) for c, d, i in ops)
        if bits < best[0]:
            best = (bits, (kind, key, base, ops))
    if best[1] is None:
        w.put(BASE_NONE, 2)
        w.gamma(len(words) - 1)
        for x in words:
            _put_word2(w, x, T)
    else:
        kind, key, base, ops = best[1]
        w.put(kind, 2)
        if kind == BASE_BUILD:
            sc2.put_ref(w, 'presets', t, key)
        w.put(_fingerprint(base), 16)
        for c, d, ins in ops:
            w.gamma(c)
            w.gamma(d)
            w.gamma(len(ins))
            for x in ins:
                _put_word2(w, x, T)
    sfx = {J('slotid_vmod_%s_base_%s' % (m['name'], s)) & M32: i for i, s in enumerate(T[4])} if m['name'] else {}
    sw = _width(len(T[4]))
    at, own = _row_items(words, m['name'], T)
    w.gamma(len(car['rows']))
    for item, slot, eq, qty in car['rows']:
        item, slot = int(item, 16), int(slot, 16)
        if slot in sfx:
            w.put(0, 1)
            w.put(sfx[slot], sw)
        elif slot == g.S_TRUNK:
            w.put(0b10, 2)
        elif slot == g.S_REGISTRATION:
            w.put(0b110, 3)
        else:
            w.put(0b111, 3)
            w.put(slot, 32)
        _put_item2(w, item, at.get(slot), own, T)
        w.put(1 if eq else 0, 1)
        w.put(1 if qty != 1 else 0, 1)
        if qty != 1:
            w.gamma(qty - 2)
    if car.get('spec') == 'police':                     # 1.2.7 (Save Garage 1.58.0): one 1 bit after the rows, only then
        w.put(1, 1)
    return w.bits()


def encode_any(car):
    """1.2.7: the long code every version reads (SGV1), or for a car on its police spec the SGV2 code: SGV1 has no place
    for the spec (Save Garage 1.58.0 refuses SGV1 for it too)."""
    return encode2(car) if isinstance(car, dict) and 'spec' in car else encode(car)


def decode_any(text):
    """1.2.7: an SGV1 or SGV2 code -> the car dict, by the version in its head (decode or decode2, their errors)."""
    m = re.match(r'(?i)\s*SGV(\d{1,3})-', text) if isinstance(text, str) else None
    return decode2(text) if m and int(m.group(1)) == VERSION2 else decode(text)


def encode2(car):
    """A car dict -> its SGV2 code, with the table set that gives the shortest code (ties: the oldest)."""
    car = check_car(car)
    if int(car['model'], 16) not in g.MODELS:
        raise _err('share_unknown_model')
    best = None
    for t in range(1, sc2.SETS + 1):
        v, n = _bits2(car, t)
        if best is None or n < best[1]:
            best = (v, n)
    return '%s-%s' % (PREFIX2, sc2.to_base62(PREFIX2, *best))


def first_reading(pieces):
    """The data of an SGV2 code among the pieces of a chat text after its head (Astra XO): the first of "piece 1",
    "piece 1 + piece 2" ... whose checksum adds up, else None. The number the pieces spell is carried on from one
    reading to the next: a wrong code with 400 words behind it, each reading worked out from its start, took seconds."""
    v, data = 0, ''
    for p in pieces:
        x = p.rstrip('_')                              # chat markup after the code (__bold__): nothing can follow it
        if not x or any(c not in sc2._B62_IN for c in x):
            break
        for k in range(0, len(x), 64):                 # 64 characters at a time, then one large step
            part, n = x[k:k + 64], 0
            for c in part:
                n = n * 62 + sc2._B62_IN[c]
            v = v * 62 ** len(part) + n
        data += x
        n = v.bit_length() - 1 - sc2.CHECK_BITS
        if n > 0:
            bits = v ^ (1 << (n + sc2.CHECK_BITS))
            if sc2.check(PREFIX2, bits & ((1 << n) - 1), n) == bits >> n:
                return data
        if x != p:
            break
    return None


def decode2(text):
    """An SGV2 code -> the car dict. Raises featurelib.FeatureError with one of ERRORS, nothing else (as decode)."""
    try:
        t = clean(text)
        m = re.fullmatch(r'(?i)SGV(\d{1,3})-(.*)', t)
        if not m:
            raise _err('share_not_code')
        if int(m.group(1)) != VERSION2:
            raise _err('share_version', m.group(1))
        return _decode2(m.group(2))
    except fl.FeatureError as e:
        if str(e) in ERRORS:
            raise
        raise _err('share_bad_code', str(e)) from e
    except Exception as e:                          # noqa: BLE001 - untrusted input: never a traceback
        raise _err('share_bad_code', type(e).__name__) from e


def _decode2(data):
    """The base62 data of an SGV2 code -> the car dict (Save Garage's _decode2, line for line)."""
    v, n = sc2.from_base62(PREFIX2, data)
    try:
        r = sc2.Reader(v, n)
        t = sc2.get_set(r)
        T = _v2(t)
        mh = sc2.get_ref(r, 'models', t)
        preset = sc2.get_ref(r, 'presets', t) if r.get(1) else 0
        n1 = n2 = 0
        if r.get(1):
            i1, i2 = r.get(7), r.get(7)
            if i1 > len(vn.NAMES) or i2 > len(vn.NAMES) or not (i1 or i2):
                raise ValueError('name')
            n1 = vn.NAMES[i1 - 1][1] if i1 else 0
            n2 = vn.NAMES[i2 - 1][1] if i2 else 0
        pk = r.get(2)
        if pk == 3:
            raise ValueError('plate')
        plate = PLACEHOLDERS[pk] if pk < 2 else ''.join(PLATE_ALPHABET[_index(r.get(6), len(PLATE_ALPHABET))] for _ in range(8))
        m = g.MODELS.get(mh)
        if m is None:
            raise _err('share_unknown_model')
        kind = r.get(2)
        if kind == BASE_NONE:
            nw = r.gamma() + 1
            if nw > MAX_WORDS:
                raise ValueError('words')
            words = [_get_word2(r, T) for _ in range(nw)]
        else:
            key = sc2.get_ref(r, 'presets', t) if kind == BASE_BUILD else 0
            fp = r.get(16)
            base = _base(mh, kind, key)
            if base is None or _fingerprint(base) != fp:
                raise _err('share_base_changed')
            words, at = [], 0
            while True:
                c, d, k = r.gamma(), r.gamma(), r.gamma()
                if at + c + d > len(base) or len(words) + c + k > MAX_WORDS:
                    raise ValueError('words')
                words += base[at:at + c]
                at += c + d
                words += [_get_word2(r, T) for _ in range(k)]
                if at == len(base):
                    break
        sw = _width(len(T[4]))
        nrows = r.gamma()
        if nrows > MAX_ROWS:
            raise ValueError('rows')
        cands, own = _row_items(words, m['name'], T)
        rows = []
        for _ in range(nrows):
            if r.get(1) == 0:
                if not m['name']:
                    raise ValueError('slot')
                slot = J('slotid_vmod_%s_base_%s' % (m['name'], T[4][_index(r.get(sw), len(T[4]))])) & M32
            elif r.get(1) == 0:
                slot = g.S_TRUNK
            elif r.get(1) == 0:
                slot = g.S_REGISTRATION
            else:
                slot = r.get(32)
            item = _get_item2(r, cands.get(slot), own, T)
            eq = bool(r.get(1))
            qty = r.gamma() + 2 if r.get(1) else 1
            rows.append([_h(item), _h(slot), eq, qty])
        police = False
        if r.left():                                # 1.2.7 (Save Garage 1.58.0 SPEC): one 1 bit, the police spec, nothing after
            if r.get(1) != 1 or r.left() or mh not in g.POLICE_SPEC:
                raise ValueError('bits left over')
            police = True
    except ValueError as e:
        raise _err('share_bad_code', str(e)) from e
    car = {'model': _h(mh), 'preset': _h(preset), 'name': [_h(n1), _h(n2)], 'plate': plate,
           'words': [_h(w) for w in words], 'rows': rows}
    if police:
        car['spec'] = 'police'
    return check_car(car)
