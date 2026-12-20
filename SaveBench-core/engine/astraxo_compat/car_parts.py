# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
r"""0.8.9: the mod slots of every car, which parts fit them, and which of those the game itself has on that car.

Data: engine\neon\car_parts.json (tools\car_parts_extract.py: Save Garage 1.56.0's mod tables, our own mods.json parts,
proof read from the owner's saves; 2026-12-11, tools\car_parts_add157.py: the part groups of Save Garage 1.57.0, with no
proof, and the game's names). Our own code; nothing is imported from Save Garage.

How the game keeps a bought part (405 to 1,000 rows a slot checked in game-made cars on 2026-12-10, 98 to 100 %% agree):
  - one word of 32 bits in the record's parts, joaat(<part name>); a mod slot never holds two;
  - and one main-list row right under the car: item joaat('vehiclemod_' + <part name>), slot
    joaat('slotid_vmod_<model>_base_<suffix>'), quantity 1, flag false. When the part changes, the old row goes and a row
    with a new guid comes. A part with no row is normal too (what the car's own configuration brings has none).
"""
import json, os, re

from .money import joaat

_DATA = {}
RIMS, LIVERY = 'rims', 'livery'                     # the two slots with fields of their own on the page
GROUPS = ('body', 'interior', 'paint', 'wheels', 'performance', 'plate', 'stance', 'other')
PLATE_DESIGN, PLATE_FRAME = 'plate_front_rear', 'plate_base'


def _hexes(t):
    if not isinstance(t, str) or len(t) % 8 or not re.fullmatch(r'[0-9a-f]*', t):
        raise ValueError('hex')
    return [int(t[k:k + 8], 16) for k in range(0, len(t), 8)]


def _read(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def load(base):
    """The data, read once from <base>\\neon\\car_parts.json: {ok, slots {key: {suffix, label, group}}, models {id: {slot:
    [part hash]}}, proof {id: {slot: set}}, names {hash: text}, paint_names, rim_names, items {part: item}, members {slot: set
    of every word of that slot on any car}, extra {model hash: {id, base, suffix}}, plates}. ok False when the file does not
    check: then the older mods.json parts alone are offered (no proof, no new slot)."""
    if _DATA:
        return _DATA
    empty = dict(ok=False, slots={}, models={}, proof={}, names={}, paint_names={}, rim_names={}, items={}, members={}, extra={},
                 plates={'design': set(), 'more': set(), 'bike': set(), 'frame': set(), 'pair': {}, 'class_pair': {}, 'no_plate': set(), 'no_plate_class': set()})
    try:
        d = _read(os.path.join(base, 'neon', 'car_parts.json'))
        slots = {k: {'suffix': v['suffix'], 'label': v['label'], 'group': v['group']} for k, v in d['slots'].items()}
        if not all(v['group'] in GROUPS and isinstance(v['label'], str) for v in slots.values()):
            raise ValueError('slots')
        lists = {k: _hexes(v) for k, v in d['lists'].items()}
        models = {}
        for mid, x in d['models'].items():
            row, seen = {}, set()
            for s, t in x.items():
                own, *refs = t.split('|')
                ws = _hexes(own) + [w for r in refs for w in lists[r]]
                if s not in slots or len(set(ws)) != len(ws) or seen & set(ws):
                    raise ValueError('%s %s' % (mid, s))          # one part, one slot
                seen |= set(ws)
                row[s] = ws
            models[mid] = row
        # a body variant the game keeps as a model of its own (the Elegy's GTA+ widebody): known here as '<base>_<suffix>'
        extra = {int(h, 16): dict(v, id='%s_%s' % (v['base'], v['suffix'])) for h, v in d['extra'].items()}
        for h, v in extra.items():
            models[v['id']] = models.pop('%08x' % h)
            d['proof'][v['id']] = d['proof'].pop('%08x' % h, {})
        key = {v['suffix']: k for k, v in slots.items() if v['suffix']}
        members = {key[s]: set(_hexes(t)) for s, t in d['members'].items() if s in key}
        it = _hexes(d['items'])
        p = d['plates']
        plates = {'design': set(_hexes(p['design'] + p.get('more', ''))), 'more': set(_hexes(p.get('more', ''))),
                  'bike': set(_hexes(p.get('bike', ''))), 'frame': set(_hexes(p['frame'])),
                  'pair': {k: tuple(int(x, 16) for x in v) for k, v in p['pair'].items()},
                  'class_pair': {k: tuple(int(x, 16) for x in v) for k, v in p['class_pair'].items()},
                  'no_plate': set(p['no_plate']), 'no_plate_class': set(p['no_plate_class'])}
        if any(len(v) != 2 or v[0] not in plates['design'] or v[1] not in plates['frame']
               for v in list(plates['pair'].values()) + list(plates['class_pair'].values())):
            raise ValueError('plates')
        names = dict(d['names'], **d.get('game_names', {}))       # the game's name where ours came from the part's file name
        _DATA.update(ok=True, slots=slots, models=models, names={int(k, 16): v for k, v in names.items()},
                     rim_names={int(k, 16): v for k, v in d.get('rim_names', {}).items()},
                     proof={m: {s: set(_hexes(t)) for s, t in x.items()} for m, x in d['proof'].items()},
                     paint_names={int(k, 16): v for k, v in d['paint_names'].items()}, items=dict(zip(it[::2], it[1::2])),
                     members=members, extra=extra, plates=plates)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        _DATA.clear()
        _DATA.update(empty)
    return _DATA


def merged(data, mods):
    """rims_data()['mods']: {model id: {slot key: {part hash: [part name or None, shown name]}}} from car_parts.json, with the
    part names of mods.json ({model: {slot: {hash: [part, label]}}}); mods.json alone when car_parts.json is not there.
    2026-12-11: no two parts of one list show the same name. A plate design is two words, one for a car's plate and one for
    a bike's (2,920 of 2,920 plates in the owner's saves are on their own kind): the other kind says so. Any other name
    that comes again gets a number ("Yellow Atomic (2)": the game's data does not say how the two differ)."""
    if not data['ok']:
        return mods
    part = {h: n[0] for x in mods.values() for o in x.values() for h, n in o.items()}
    design, bikes = data['plates']['design'], data['plates']['bike']
    out = {}
    for mid, x in data['models'].items():
        row = {}
        for s, ws in x.items():
            lab, n, o, seen = data['slots'][s]['label'], 0, {}, {}
            bike = 2 * len(bikes.intersection(ws)) > len(ws)             # a bike's list has every design for a bike
            for w in ws:
                name = data['names'].get(w)
                if name is None:
                    n += 1
                    name = '%s %d' % (lab, n)       # the game's data has no name for it: a number
                elif w in design and bikes and (w in bikes) != bike:
                    name += ' (car)' if bike else ' (bike)'
                k = seen[name] = seen.get(name, 0) + 1
                o[w] = [part.get(w), name if k == 1 else '%s (%d)' % (name, k)]
            row[s] = o
        if row:
            out[mid] = row
    return out


def natural(text):
    """Sort key: 'Sizing: 9' before 'Sizing: 10'."""
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', str(text))]


def members(data, slots, slot):
    """Every word that is a part of `slot` on a car whose own slots are `slots` ({slot: {hash: ..}}): its options and the
    words other cars have in the slot of the same name, less what the car's own lists put in another slot."""
    other = {w for s, o in slots.items() if s != slot for w in o}
    return (set(slots.get(slot, ())) | data['members'].get(slot, set())) - other


def item_of(data, word, name=None):
    """The shop item of a part: the game's own list, else its naming rule when the part's name is known; None when neither."""
    return data['items'].get(word) or (joaat('vehiclemod_' + name) if name else None)


def slot_hash(mid, suffix):
    return joaat('slotid_vmod_%s_base_%s' % (mid, suffix)) if suffix else None
