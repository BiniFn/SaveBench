# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Astra XO (JazzBuzz), 2026-12-16. GPL-3.0. Our own code and our own research.
"""Scene Builder (Testing section): the cars you own stand where you want, and objects of the game stand in the world.

WHERE THE SAVE KEEPS THIS (629 different decrypted saves on this PC, read only, 2026-12-16)
  Cars: ScriptVehicleTracking 39f9d084, list $0xe2508dec = [{Position{$x,$y,$z}, Heading, SerialNumber}], one row for
    every owned car that is OUT of a garage. The serial number is the one in the car's inventory row and in
    PersonalVehicleSaveData ($0x0e889caa). 1,393 rows in the 629 saves; a car was at the same place in the next save of
    the same game 568 times (337 times it had moved), 44 of them while the player was more than 300 m away, so the game
    keeps the place through a load. Save Garage's teleport test on a PS5 says the same ("the car the player parked stays
    where it was", sgx/teleport.py). Heading is in radians, 0 = north, growing to the west (the cars parked along one
    street: 3.02 in the southbound lane, 6.21 in the northbound lane). Positions are metres, x east, y north, z up.
  Objects: ScriptPersistentProps 63872e4a, list $0x70f131eb = [{Config{DefaultPosition, DefaultRotation, ModelName,
    Flags, ResetDistance}, Position, Rotation, Id}]. 627 saves hold one empty row; two saves hold three rows the game
    wrote: the three paint tins at Jason's house (prop_am_paint_tin_01b, flags 48, reset distance 80). ModelName is
    MurmurHash3 x64-128 (low 64 bits, seed 0) of the lower-case model name; rotation is in radians.

  Map pins: MiniMap 7dae2735, list $0x908e0d6f = [{Position, 2013716645, 0}], the pins the player set on the map (0 to 10
    in every save; 452 pins in 467 game-written saves all carry these two numbers; research helper "world").
  Season: SimpleVariables 765fb4e3 WeatherTypeSeason + WeatherTypeCycle, only ever in the pairs of SEASONS (629 saves),
    and the game's own date (day, month counted from 0, year).

WHAT IT CHANGES
  place_pins: the pin list. set_season: the season, its cycle and, when asked, day and month. Numbers in place.
  place_cars: the position and heading of rows that are there already, each number in place. Nothing else.
  place_objects: the object list, in the game's own row form.
  Every other block of the save stays byte for byte; the result is read back before it is returned.

NOT PROVEN YET: that the game puts a car at a place we wrote, and that it builds objects the game did not place itself.
Nor that it shows our pins, or that the weather follows a season we wrote. All stay "Testing" until the owner's PS5 says so.
"""
import json
import math
import re
import struct

from . import money
from .money import SaveError

SEC_TRACK, SEC_PROPS, SEC_PED, SEC_SPAWN = 0x39f9d084, 0x63872e4a, 0xe528fe31, 0xec2a7ce9
K_BODY = '$0x45a134ec'
K_PLACES, K_OWNED = '$0xe2508dec', '$0x0e889caa'
K_POS, K_HEADING, K_SERIAL = '$0x0c928991', '$0xe8abc762', '$0xfc9de891'
K_OBJECTS, K_CONFIG, K_DEF_POS, K_DEF_ROT = '$0x70f131eb', '$0xb442a806', '$0x8fee59af', '$0x2717a354'
K_MODEL, K_FLAGS, K_RESET, K_ROT, K_ID = '$0x94d6f0ef', '$0x4b621302', '$0xf24e7aeb', '$0x8d559faf', '$0xe30a73b2'
BOUNDS = (-9840.0, 2576.0, -8184.0, 9712.0)          # the map the game lets a player walk on (sgx/teleport.py bounds())
Z_MIN, Z_MAX = -60.0, 900.0
OBJECT_FLAGS, OBJECT_RESET = 48, 80.0                # what the game wrote for its own three objects
SEC_MAP, SEC_SIMPLE, K_PINS, K_PIN_AT = 0x7dae2735, 0x765fb4e3, '$0x908e0d6f', '$0x01166164'
PINS_MAX = 10
K_SEASON, K_CYCLE, K_DAY, K_MONTH = '$0xd0186cd3', '$0x48981adb', '$0xdbcb068b', '$0xbb64a995'
SEASONS = {'prologue': ('winter', 0xb0dcb669), 'winter': ('winter', 0xd74c17e3), 'spring': ('spring', 0x011cfbc6), 'spring2': ('spring', 0x6f9d6d8a),
           'summer': ('summer', 0xe402eeea), 'summer2': ('summer', 0x968b63d3), 'autumn': ('autumn', 0xb0f34e0c)}
OBJECTS_MAX = 40                                     # our own limit until the PS5 says more
TAU = 2 * math.pi
_M = 0xffffffffffffffff
_CAR = re.compile(r'\{"\$0x0c928991":\{"\$x":(-?\d+\.\d+),"\$y":(-?\d+\.\d+),"\$z":(-?\d+\.\d+)\},'
                  r'"\$0xe8abc762":(-?\d+\.\d+),"\$0xfc9de891":(-?\d+)\}')
_NAME = re.compile(r'[a-z0-9_]{3,80}\Z')


def _mix(k):
    k ^= k >> 33
    k = k * 0xff51afd7ed558ccd & _M
    k ^= k >> 33
    k = k * 0xc4ceb9fe1a85ec53 & _M
    return k ^ k >> 33


def _rot(x, n):
    return (x << n | x >> 64 - n) & _M


def model_hash(name):
    """MurmurHash3 x64-128 (public domain, Austin Appleby), low 64 bits, seed 0, of the lower-case name."""
    d = str(name).lower().encode('utf-8')
    c1, c2, a, b, n = 0x87c37b91114253d5, 0x4cf5ad432745937f, 0, 0, len(d)
    q = n & ~15
    for i in range(0, q, 16):
        k, m = struct.unpack_from('<QQ', d, i)
        a ^= _rot(k * c1 & _M, 31) * c2 & _M
        a = (_rot(a, 27) + b & _M) * 5 + 0x52dce729 & _M
        b ^= _rot(m * c2 & _M, 33) * c1 & _M
        b = (_rot(b, 31) + a & _M) * 5 + 0x38495ab5 & _M
    t = d[q:]
    if len(t) > 8:
        b ^= _rot(int.from_bytes(t[8:], 'little') * c2 & _M, 33) * c1 & _M
    if t:
        a ^= _rot(int.from_bytes(t[:8], 'little') * c1 & _M, 31) * c2 & _M
    a ^= n
    b ^= n
    a = a + b & _M
    b = b + a & _M
    return _mix(a) + _mix(b) & _M


def _num(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise SaveError('bad_request', '%s is not a number' % what)
    return float(v)


def _place(x, y, z):
    x, y, z = _num(x, 'x'), _num(y, 'y'), _num(z, 'z')
    if not (BOUNDS[0] <= x <= BOUNDS[1] and BOUNDS[2] <= y <= BOUNDS[3] and Z_MIN <= z <= Z_MAX):
        raise SaveError('bad_request', 'that place is not on the map')
    return x, y, z


def _xyz(x, y, z):
    return '{"$x":%.6f,"$y":%.6f,"$z":%.6f}' % (x, y, z)


def _list_span(txt, key):
    """(start, end) of the JSON list under `key` in a block's text, brackets included. The key must be there once."""
    mark = '"%s":[' % key
    i = txt.find(mark)
    if i < 0 or txt.find(mark, i + 1) >= 0:
        raise SaveError('layout_changed')
    i += len(mark) - 1
    depth, j, quoted = 0, i, False
    while j < len(txt):
        c = txt[j]
        if quoted:
            if c == '\\':
                j += 1
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c in '[{':
            depth += 1
        elif c in ']}':
            depth -= 1
            if not depth:
                return i, j + 1
        j += 1
    raise SaveError('layout_changed')


def _block(secs, ents, sec):
    return secs[money._sec(ents, sec)].decode('utf-8')


def _body(txt):
    j = json.loads(txt)
    try:
        return next(iter(next(iter(j.values())).values()))[K_BODY]
    except (StopIteration, KeyError, AttributeError, TypeError):
        raise SaveError('layout_changed')


def _car_rows(txt):
    """[(start, end, serial, x, y, z, heading)] of the place list, positions in `txt`."""
    i, j = _list_span(txt, K_PLACES)
    rows = [(m.start(), m.end(), int(m.group(5)), float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)))
            for m in _CAR.finditer(txt, i, j)]
    if len(rows) != len(json.loads(txt[i:j])):
        raise SaveError('layout_changed')             # a row in another form: nothing is written
    return rows


def read(b):
    """{'player': {x, y, z} or None, 'cars': [{serial, x, y, z, heading}], 'owned': [serial], 'objects': [...]}"""
    ents, secs, gaps, head, tail = money._load(b)
    track = _block(secs, ents, SEC_TRACK)
    cars = [{'serial': s, 'x': x, 'y': y, 'z': z, 'heading': h} for _, _, s, x, y, z, h in _car_rows(track)]
    owned = [r[K_SERIAL] for r in _body(track).get(K_OWNED) or []]
    objects = []
    for r in _body(_block(secs, ents, SEC_PROPS)).get(K_OBJECTS) or []:
        model = int(r[K_CONFIG][K_MODEL]['$data'], 16)
        if model:
            p, t = r[K_POS], r[K_ROT]
            objects.append({'id': r[K_ID]['$data'], 'model': '%016x' % model, 'x': p['$x'], 'y': p['$y'], 'z': p['$z'],
                            'rx': t['$x'], 'ry': t['$y'], 'rz': t['$z'], 'flags': r[K_CONFIG][K_FLAGS], 'reset': r[K_CONFIG][K_RESET]})
    pos = None
    for v in _body(_block(secs, ents, SEC_SPAWN)).values():        # InitialSpawnSaveData: where the player was saved
        q = next((x for x in v.values() if isinstance(x, dict) and '$x' in x), None) if isinstance(v, dict) else None
        if q and (q['$x'] or q['$y']):
            pos = {'x': q['$x'], 'y': q['$y'], 'z': q['$z']}
    return {'player': pos, 'cars': cars, 'owned': owned, 'objects': objects}


def _finish(b, sec, new):
    """`b` with the text of block `sec` replaced; checks that nothing else changed."""
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, sec)
    old = list(secs)
    secs[i] = new.encode('utf-8')
    out = money._rebuild(head, ents, secs, gaps, tail)
    e2, s2, g2, h2, t2 = money._load(out)
    if [e[0] for e in e2] != [e[0] for e in ents] or g2 != gaps or t2 != tail or \
            any(s2[k] != old[k] for k in range(len(old)) if k != i) or s2[i] != secs[i]:
        raise SaveError('verify_failed')
    return out


def place_cars(b, places):
    """`places` = {serial: (x, y, z, heading)} for cars that are out of a garage -> the new save."""
    want = {}
    for serial, p in dict(places).items():
        x, y, z = _place(*p[:3])
        want[int(serial)] = (x, y, z, _num(p[3], 'heading') % TAU)
    if not want:
        return b
    ents, secs, gaps, head, tail = money._load(b)
    txt = _block(secs, ents, SEC_TRACK)
    rows = _car_rows(txt)
    have = [r[2] for r in rows]
    if len(set(have)) != len(have):
        raise SaveError('layout_changed')
    if set(want) - set(have):
        raise SaveError('stale_item', 'that car is not outside in this save')
    for s, e, serial, *_ in reversed(rows):
        if serial in want:
            x, y, z, h = want[serial]
            txt = txt[:s] + '{"%s":%s,"%s":%.6f,"%s":%d}' % (K_POS, _xyz(x, y, z), K_HEADING, h, K_SERIAL, serial) + txt[e:]
    out = _finish(b, SEC_TRACK, txt)
    back = {c['serial']: c for c in read(out)['cars']}
    for serial, p in want.items():
        c = back[serial]
        if any(abs(a - v) > 2e-6 for a, v in zip((c['x'], c['y'], c['z'], c['heading']), p)):
            raise SaveError('verify_failed')
    return out


def _object_row(o, used):
    name = str(o.get('model') or '')
    if not _NAME.match(name):
        raise SaveError('bad_request', 'that object has no valid name')
    x, y, z = _place(o.get('x'), o.get('y'), o.get('z'))
    rot = [((_num(o.get(k, 0), k) + math.pi) % TAU) - math.pi for k in ('rx', 'ry', 'rz')]
    oid = o.get('id')
    oid = int(str(oid), 16) if oid else money.joaat('axo_scene_%s_%d' % (name, len(used)))
    while not oid or oid in used:
        oid = oid + 1 & 0xffffffff
    used.add(oid)
    flags, reset = o.get('flags', OBJECT_FLAGS), _num(o.get('reset', OBJECT_RESET), 'reset')
    if isinstance(flags, bool) or not isinstance(flags, int) or not 0 <= flags < 1 << 31 or not 0 <= reset <= 100000:
        raise SaveError('bad_request')
    p, r = _xyz(x, y, z), _xyz(*rot)
    return '{"%s":{"%s":%s,"%s":%s,"%s":{"$data":"0x%016x"},"%s":%d,"%s":%.6f},"%s":%s,"%s":%s,"%s":{"$data":"0x%08x"}}' % (
        K_CONFIG, K_DEF_POS, p, K_DEF_ROT, r, K_MODEL, model_hash(name), K_FLAGS, flags, K_RESET, reset, K_POS, p, K_ROT, r, K_ID, oid)


EMPTY_ROW = ('{"%s":{"%s":%s,"%s":%s,"%s":{"$data":"0x0000000000000000"},"%s":0,"%s":0.000000},"%s":%s,"%s":%s,"%s":{"$data":"0x00000000"}}'
             % (K_CONFIG, K_DEF_POS, _xyz(0, 0, 0), K_DEF_ROT, _xyz(0, 0, 0), K_MODEL, K_FLAGS, K_RESET,
                K_POS, _xyz(0, 0, 0), K_ROT, _xyz(0, 0, 0), K_ID))


def place_objects(b, objects, keep=True):
    """Objects [{model, x, y, z, rz...}] added to the object list (keep=True keeps the rows the game wrote). An empty list
    with keep=False gives the list back as the game writes it when there is nothing (one empty row)."""
    ents, secs, gaps, head, tail = money._load(b)
    txt = _block(secs, ents, SEC_PROPS)
    i, j = _list_span(txt, K_OBJECTS)
    rows, used = [], set()
    if keep:
        for r in json.loads(txt[i:j]):
            if int(r[K_CONFIG][K_MODEL]['$data'], 16):
                used.add(int(r[K_ID]['$data'], 16))
        # the rows as the game wrote them, byte for byte
        depth, start, body = 0, None, txt[i + 1:j - 1]
        for k, c in enumerate(body):
            if c == '{':
                start = k if not depth else start
                depth += 1
            elif c == '}':
                depth -= 1
                if not depth and '"%s":{"$data":"0x0000000000000000"}' % K_MODEL not in body[start:k + 1]:
                    rows.append(body[start:k + 1])
    rows += [_object_row(o, used) for o in objects]
    if len(rows) > OBJECTS_MAX:
        raise SaveError('too_many', 'up to %d objects' % OBJECTS_MAX)
    out = _finish(b, SEC_PROPS, txt[:i] + '[' + ','.join(rows or [EMPTY_ROW]) + ']' + txt[j:])
    got = read(out)['objects']
    if len(got) != len(rows):
        raise SaveError('verify_failed')
    return out


def _code_body(txt):
    try:
        return next(iter(next(iter(json.loads(txt).values())).values()))
    except (StopIteration, AttributeError, TypeError):
        raise SaveError('layout_changed')


def pins(b):
    ents, secs, gaps, head, tail = money._load(b)
    return [(p[K_PIN_AT]['$x'], p[K_PIN_AT]['$y'], p[K_PIN_AT]['$z']) for p in _code_body(_block(secs, ents, SEC_MAP)).get(K_PINS) or []]


def place_pins(b, points, keep=False):
    """Up to 10 pins [(x, y, z)] on the player's own map; keep=True puts them after the pins that are there."""
    new = [_place(*p) for p in points]
    ents, secs, gaps, head, tail = money._load(b)
    txt = _block(secs, ents, SEC_MAP)
    i, j = _list_span(txt, K_PINS)
    old = txt[i + 1:j - 1] if keep else ''
    if len(new) + (len(json.loads('[' + old + ']')) if old else 0) > PINS_MAX:
        raise SaveError('too_many', 'the game keeps up to %d pins' % PINS_MAX)
    rows = ([old] if old else []) + ['{"%s":%s,"$0xfa037334":2013716645,"$0xa9473ab4":0}' % (K_PIN_AT, _xyz(*p)) for p in new]
    out = _finish(b, SEC_MAP, txt[:i] + '[' + ','.join(rows) + ']' + txt[j:])
    if any(abs(a - c) > 2e-6 for p, q in zip(pins(out)[-len(new):] if new else [], new) for a, c in zip(p, q)):
        raise SaveError('verify_failed')
    return out


def season(b):
    """{'season': key of SEASONS or None, 'day', 'month' (1-12), 'year'}"""
    ents, secs, gaps, head, tail = money._load(b)
    v = _code_body(_block(secs, ents, SEC_SIMPLE))
    word = {money.joaat(w): w for w in ('winter', 'spring', 'summer', 'autumn')}.get(v[K_SEASON] & 0xffffffff)
    return {'season': next((k for k, (w, c) in SEASONS.items() if w == word and c == v[K_CYCLE] & 0xffffffff), None),
            'day': v[K_DAY], 'month': v[K_MONTH] + 1, 'year': v['$0x9ebbbabf']}


def set_season(b, key, day=None, month=None):
    """The season `key` (SEASONS) with the weather cycle the game pairs it with; day (1-28) and month (1-12) when given."""
    if key not in SEASONS:
        raise SaveError('bad_request')
    word, cycle = SEASONS[key]
    put = {K_SEASON: money.joaat(word), K_CYCLE: cycle}
    if day is not None or month is not None:
        if isinstance(day, bool) or isinstance(month, bool) or not isinstance(day, int) or not isinstance(month, int) or not (1 <= day <= 28 and 1 <= month <= 12):
            raise SaveError('bad_request')
        put.update({K_DAY: day, K_MONTH: month - 1})
    ents, secs, gaps, head, tail = money._load(b)
    txt = _block(secs, ents, SEC_SIMPLE)
    for k, v in put.items():
        txt, n = re.subn(r'("%s":)\d+(?=[,}])' % re.escape(k), lambda m: m.group(1) + str(v), txt)
        if n != 1:
            raise SaveError('layout_changed')
    out = _finish(b, SEC_SIMPLE, txt)
    got = season(out)
    if got['season'] != key or (day is not None and (got['day'], got['month']) != (day, month)):
        raise SaveError('verify_failed')
    return out
