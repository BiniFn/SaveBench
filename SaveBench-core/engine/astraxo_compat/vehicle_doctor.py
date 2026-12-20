# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage; NotHGM does not
# make, check or support it. See NOTICE.md.
"""Save Doctor's car repairs of 1.2.7 (Trial), kept in their own module so save_doctor.py only calls them.

 trunk     A car this editor added before 1.2.7 has no trunk row (neon_vehicles TRUNKS OF ADDED CARS): a heist bag put in
           its trunk comes back out, and the trunk count climbs past the car's size (Save Garage #136 PS5, #283). The game
           never adds the row later (232 of our rows on the owner's saves, 18 with one, all Tempesta). The fix writes the
           row the game writes under its own cars of that model (vehicle_trunk_storage_<n> at slotid_trunk, quantity 1,
           not equipped, nothing under it), as Save Garage's Trunks tab gives a car its model's size in one click. Only
           our own cars (the AXO plate, or a row still exactly as we wrote it) of a model the game gives a trunk; never a
           bike, boat, aircraft, military or emergency vehicle (Save Garage TRUNKLESS MODELS) and never a car with any row
           under it. Not in Fix all: a Trial until the owner stows a bag on his PS5.

 miltrack  An aircraft or military vehicle whose record holds aircraft_tracker (0x499debec) or military_tracker
           (0x6cfddd3e): Save Garage REMOVE TRACKER: CALLED AIRCRAFT (1.54.0, not tested on a PS5 there either) takes the
           word out as a car's tracker. One player (his #466) could not lose a wanted level in a tank. The game's own
           Buzzard configurations 15 and 21 have no such word, so a record without it is a shape the game builds. The
           game may use the word on purpose: a tip, never in Fix all, only on a car parked in a garage or out as the
           player's own, with a record of its own.

 number    Two records that share one record number (bytes 24-25): see 'number' below (Trial, never in Fix all)."""
import json
import struct

from . import money as M
from . import neon_vehicles as nv

M32 = 0xffffffff
MIL_WORDS = {0x499debec: 'aircraft', 0x6cfddd3e: 'military'}   # Save Garage garage.py CALLED_TRACKER_WORDS
_MIL = {}


def _military(model):
    """True for a model Save Garage calls CALLABLE (the Aircraft class, planes, helicopters and the Military class)."""
    if not _MIL:
        import garage as sg
        _MIL['set'] = frozenset(mh & M32 for mh, m in sg.MODELS.items() if m['class'] in ('Aircraft', 'Military')
                                or m['gameClass'] in ('VC_PLANE', 'VC_HELICOPTER', 'VC_MILITARY'))
    return (model & M32) in _MIL['set'] or nv.is_air(model)


def _ours(st, r, rec):
    return (rec['plate'] or '').startswith(nv.PLATE_PREFIX) or nv._ours(st, r, any_plate=True)


_COPIES = {}


def _copy_rows(st, r, rec, got):
    """2026-12-18: the rows (item, slot, qty, flag) under a Garage copy money._add_cars wrote from an unlocks.json record
    whose donor holds rows (the Emerus: 55 part rows, no trunk), or None for any other car. Such a copy keeps the donor's
    plate, so _ours does not know it: its record is the donor's byte for byte but the record number (bytes 24-25, fresh
    since 1.2.7), and the rows under it are exactly the donor's (tracker rows left out, as written), none at the trunk.
    Review: the donor itself is a game car (the owner's Emerus 'FX7  50U' is in vehicles/save01 and save02, with that
    very record and rows). A car whose record number and row cells are all the donor's (_add_cars writes bits 32 since
    0.8.3 and a fresh number since 1.2.7) is that car, or a copy too old to tell from it: never listed."""
    if not _COPIES:
        cells = {k: (name, enc) for k, name, enc in nv.VEH_COLS}
        for c in M.unlocks()['cars']:
            if c.get('record') and c.get('children'):
                blob = bytes.fromhex(c['record'])
                rows = [(it & M32, sl & M32, q, f) for it, sl, q, f, _ in c['children'] if it & M32 not in M.TRACKER_ROWS]
                row = [(cells[k][0], cells[k][1], nv._norm(v, cells[k][1])) for k, v in c['row'].items() if k in cells]
                _COPIES.setdefault((blob[:24], blob[26:]), []).append((rows, row, blob[24:26]))
        _COPIES.setdefault(None, [])
    blob = rec['blob']
    under = [x[:4] for x in got or ()]
    for rows, row, number in _COPIES.get((blob[:24], blob[26:]), ()):
        if rows != under or any(sl == nv.TRUNK_SLOT & M32 for _, sl, _, _ in rows):
            continue
        if blob[24:26] == number and all(nv._norm(st['cols'][name][r], enc) == v for name, enc, v in row):
            continue                              # the donor car itself (the game's own), or a copy older than 0.8.3 and 1.2.7
        return rows
    return None


def trunks(st):
    """(findings, plans) for our cars with no trunk row (see 'trunk' above). 2026-12-18: a Garage copy with its donor's rows
    and no trunk (_copy_rows: the Emerus) too."""
    if not st or st.get('why') == 'layout' or not st.get('cols'):
        return [], {}
    parents = M._data(st['invs'][0].get(M.K_PARENTS))
    out, plans = [], {}
    for r in range(st['rows']):
        key = st['row_keys'][r]
        rec = st['by_key'].get(key) if key else None
        if rec is None or nv._mod_rows(rec['model']) is not None or not nv.trunk_size(rec['model']):
            continue
        at, got = nv._rows_under(st, r)
        under = _copy_rows(st, r, rec, got) if got else None
        if not under and not _ours(st, r, rec):
            continue
        if got is None or got and not under:     # something hangs under it already (a trunk, a part, another list)
            continue
        if sum(1 for k in st['row_keys'] if k == key) != 1 or sum(1 for x in st['recs'] if x['key'] == key) != 1:
            continue
        m, name = nv._car_name(st, r)
        size = nv.trunk_size(rec['model'])
        pid = 'trunk:%08x' % key
        out.append({'id': pid, 'kind': 'trunk', 'level': 'problem', 'who': None, 'car': name,
                    'carId': (m or {}).get('id') or nv._model_id(rec['model']),
                    'plate': rec['plate'] or nv._raw_plate(rec['blob']), 'size': size, 'fix': True, 'auto': False,
                    'trial': True})
        plans[pid] = {'key': key, 'row': r, 'guid': st['cols']['guid'][r], 'parent': at, 'size': size, 'under': under or []}
    return out, plans


def give_trunks(inv_txt, veh_txt, plans):
    """Inventory text with each planned car's trunk row added: one main-list row (a fresh guid, the car's ParentGuids
    index, vehicle_trunk_storage_<n>, slotid_trunk, 1, false), registered (row << 4) | 1 at the end of Items, and the car's
    guid added to ParentGuids when it has no entry yet. Checked: the result is the old section plus exactly these values,
    and each car then has exactly that row under it."""
    st = nv._state(inv_txt, veh_txt)
    if st.get('why') == 'layout' or not st.get('cols'):
        raise M.SaveError('layout_changed')
    inv0 = st['invs'][0]
    parents = M._data(inv0.get(M.K_PARENTS))
    main_n = len(M._data((inv0.get(M.K_MAIN) or {}).get(M.K_GUID)))
    used = M._used_guids(st['invs'])
    mains, reg, new_par, done = {c: [] for c in nv.MAIN_COLS}, [], [], []
    for p in plans:
        rows = [i for i, k in enumerate(st['row_keys']) if k == p['key']]
        if len(rows) != 1 or st['cols']['guid'][rows[0]] != p['guid']:
            raise M.SaveError('stale_item')
        r = rows[0]
        at, got = nv._rows_under(st, r)
        size = nv.trunk_size(st['by_key'][p['key']]['model'])
        under = [tuple(x) for x in p.get('under') or ()]          # 2026-12-18: a Garage copy's own donor rows (Emerus)
        if got is None or [x[:4] for x in got] != under or not size or size != p['size']:
            raise M.SaveError('stale_item')
        if at is None:
            new_par.append(p['guid'])
            at = len(parents) + len(new_par) - 1
        g = M._fresh(used, 1, 2 ** 63 - 1)
        used.add(g)
        row = main_n + len(mains[M.K_GUID])
        vals = (g, at, nv.TRUNK_ITEM[size] & M32, nv.TRUNK_SLOT & M32, 1, False)
        for c, v in zip(nv.MAIN_COLS, vals):
            mains[c].append(M._text(v))
        reg.append((row << 4) | 1)
        done.append((r, vals, under))
    if not done:
        return inv_txt
    txt = M._append_rows(inv_txt, 0, M.K_MAIN, mains)
    txt = M._append(txt, 0, M.K_ITEMS, b','.join(b'%d' % x for x in reg))
    if new_par:
        txt = M._append(txt, 0, M.K_PARENTS, b','.join(b'%d' % x for x in new_par))
    want = json.loads(inv_txt)
    inv = want[M.CODE]['$0xd3f59a5e']['$0x789bdd41'][0]
    for _, vals, _ in done:
        for c, v in zip(nv.MAIN_COLS, vals):
            nv._vals(inv, M.K_MAIN, c).append(v)
    nv._vals(inv, None, M.K_ITEMS).extend(reg)
    nv._vals(inv, None, M.K_PARENTS).extend(new_par)
    if json.loads(txt) != want:
        raise M.SaveError('verify_failed')
    after = nv._state(txt, veh_txt)
    for r, vals, under in done:                   # the rows it had, then exactly the new trunk row
        _, got = nv._rows_under(after, r)
        if got is None or [x[:4] for x in got] != under + [(vals[2], vals[3], 1, False)] or got[-1][4] != vals[0]:
            raise M.SaveError('verify_failed')
    return txt


def mil_trackers(st):
    """(findings, plans) for aircraft and military vehicles with aircraft_tracker / military_tracker (see 'miltrack')."""
    if not st or st.get('why') == 'layout' or not st.get('cols'):
        return [], {}
    where = nv._where(st['invs'][0], st)
    inv = st['invs'][0]
    parents = M._data(inv.get(M.K_PARENTS))
    props = M._garage_properties(inv)
    up = lambda r: parents[st['cols']['parent'][r]] if 0 <= st['cols']['parent'][r] < len(parents) else None
    out, plans = [], {}
    for r in range(st['rows']):
        key = st['row_keys'][r]
        rec = st['by_key'].get(key) if key else None
        if rec is None or not rec['sound'] or not _military(rec['model']):
            continue
        parts = nv._parts_of(rec['blob'])
        words = [p for p in parts or () if p & M32 in MIL_WORDS]
        if not words:
            continue
        why = None
        if not (where[r][0] == 'personal' or (where[r][0] == 'garage' and props.get(up(r)) is not None)):
            why = 'not_parked'
        elif sum(1 for k in st['row_keys'] if k == key) != 1 or sum(1 for x in st['recs'] if x['key'] == key) != 1:
            why = 'shared'
        elif rec['layout'] is None:
            why = 'layout'
        m, name = nv._car_name(st, r)
        pid = 'miltrack:%08x' % key
        out.append({'id': pid, 'kind': 'miltrack', 'level': 'tip', 'who': None, 'car': name,
                    'carId': (m or {}).get('id') or nv._model_id(rec['model']),
                    'plate': rec['plate'] or nv._raw_plate(rec['blob']), 'where': where[r][0],
                    'trackerKind': MIL_WORDS[words[0] & M32], 'words': len(words),
                    'fix': why is None, 'auto': False, 'why': why, 'trial': True})
        if why is None:
            plans[pid] = {'key': key, 'words': [w & M32 for w in words]}
    return out, plans


def untrack_mil(veh_txt, inv_txt, plans):
    """Vehicle text with the planned words taken out of each planned record (length, word count and CRC follow through
    nv._retuned; every other byte and record as it was). Checked."""
    st = nv._state(inv_txt, veh_txt)
    if st.get('why') == 'layout':
        raise M.SaveError('layout_changed')
    new_veh, done = veh_txt, {}
    for p in plans:
        rec = st['by_key'].get(p['key'])
        if rec is None:
            raise M.SaveError('stale_item')
        parts = nv._parts_of(rec['blob'])
        keep = [x for x in parts if x & M32 not in MIL_WORDS]
        if len(keep) == len(parts):
            raise M.SaveError('stale_item')
        blob = nv._retuned(rec['blob'], keep)
        old = nv._record_text(p['key'], rec['blob'])
        if new_veh.count(old) != 1:
            raise M.SaveError('layout_changed')
        new_veh = new_veh.replace(old, nv._record_text(p['key'], blob))
        done[p['key']] = (blob, keep)
    after = nv._state(inv_txt, new_veh)
    if [r['key'] for r in after['recs']] != [r['key'] for r in st['recs']] or after['row_keys'] != st['row_keys']:
        raise M.SaveError('verify_failed')
    for a, b in zip(st['recs'], after['recs']):
        if a['key'] not in done:
            if a['blob'] != b['blob'] or a['crc'] != b['crc']:
                raise M.SaveError('verify_failed')
            continue
        blob, keep = done[a['key']]
        if b['blob'] != blob or not b['sound'] or b['layout'] != a['layout'] or nv._parts_of(b['blob']) != keep \
                or b['model'] != a['model'] or b['spec'] != a['spec'] or b['footer'] != a['footer'] \
                or (b['plate'] or nv._raw_plate(b['blob'])) != (a['plate'] or nv._raw_plate(a['blob'])):
            raise M.SaveError('verify_failed')
    return new_veh


# ---------------- number (1.2.7, Trial): two records that share one record number ----------------
# Adapted from Save Garage 1.58.0 by NotHGM (engine/garage.py RECORD NUMBERS, 96e2c4bf, _number_clashes / _plan_renumber /
# _fresh_number; tests/test_garage_callcar_158.py). The 16-bit number in a record's bytes 24-25 is the car's own: the game
# never writes two records of one save with the same nonzero one (Save Garage: 2,306 records of 162 saves). Editors that
# copy a donor record kept its number, and a player then got the other car from Scooter Bros, whose plate was lost
# (Discord, Save Garage 1.57.0; LIKELY that the game finds the car by this number, not proven). 10 of the 626 real saves
# on this PC hold such a clash, none made by this editor (our adds pick a number no record has: neon_vehicles
# _add_phone_cars). The fix gives each car it may change a number of its own: bytes 24-25 and the CRC of its record,
# nothing else. Only a garage-form record (sections 1 and 7) that exactly one vehicle row names, not the edition storage
# and not ours (our number is how we know our cars); a car out in the world, a record two rows share or no row names
# stays. When every car of a clash could change, the first keeps its number. A Trial, never in Fix all: Save Garage's
# own repair is Experimental and not tested on a PS5 either.
def _number_kinds(st):
    """{number: [{'key', 'row', 'kind', 'renumber'}]} of the nonzero record numbers two or more records share."""
    groups, ids = {}, {}
    for x in st['recs']:
        ids[x['key']] = ids.get(x['key'], 0) + 1
        if x['b24']:
            groups.setdefault(x['b24'], []).append(x)
    where = nv._where(st['invs'][0], st) if st.get('cols') else []
    out = {}
    for n, recs in groups.items():
        if len(recs) < 2:
            continue
        mem = []
        for x in recs:
            rows = [r for r, k in enumerate(st['row_keys']) if k == x['key']]
            kind = 'shared' if len(rows) > 1 or ids[x['key']] > 1 else 'unnamed' if not rows \
                else 'edition' if where[rows[0]][0] == 'exclusive' else 'street' if x['layout'] != nv.GARAGE_FORM \
                else 'ours' if _ours(st, rows[0], x) else 'car'
            mem.append({'key': x['key'], 'row': rows[0] if len(rows) == 1 else None, 'kind': kind, 'renumber': kind == 'car'})
        if all(m['kind'] == 'car' for m in mem):
            mem[0]['renumber'] = False                    # the first the game knew keeps it
        out[n] = mem
    return out


def numbers(st):
    """(findings, plans) for the record numbers two cars share (see 'number' above)."""
    if not st or st.get('why') == 'layout' or not st.get('cols') or not st.get('recs'):
        return [], {}
    out, plans = [], {}
    for n, mem in sorted(_number_kinds(st).items()):
        names = [nv._car_name(st, m['row'])[1] if m['row'] is not None else nv._model_name(st['by_key'][m['key']]['model'],
                 st['by_key'][m['key']]['spec'])[1] for m in mem]
        todo = [m['key'] for m in mem if m['renumber']]
        pid = 'number:%04x' % n
        out.append({'id': pid, 'kind': 'number', 'level': 'problem', 'who': None, 'car': ', '.join(names), 'cars': names,
                    'number': n, 'n': len(mem), 'change': len(todo), 'fix': bool(todo), 'auto': False,
                    'why': None if todo else 'cannot_change', 'trial': True})
        if todo:
            plans[pid] = {'number': n, 'keys': todo}
    return out, plans


def _fresh_number(key, taken):
    """A nonzero record number no record has: neon_vehicles._number(key) when free, else the next one derived from the key
    (the same save and car always get the same). Marks it taken."""
    n, k = nv._number(key, 0), 0
    while n in taken or not n:
        k += 1
        n = M.joaat('astraxo/number/%08x/%d' % (key & M32, k)) & 0xffff
    taken.add(n)
    return n


def renumber(veh_txt, inv_txt, plans):
    """Vehicle text with each planned record given a number of its own (bytes 24-25; the record's CRC follows in
    nv._record_text). Checked: every other record and byte as it was, and no planned car shares its number after."""
    st = nv._state(inv_txt, veh_txt)
    if st.get('why') == 'layout':
        raise M.SaveError('layout_changed')
    kinds = _number_kinds(st)
    taken = {x['b24'] for x in st['recs'] if x['b24'] is not None}
    new_veh, done = veh_txt, {}
    for p in plans:
        mem = {m['key']: m for m in kinds.get(p['number'], [])}
        for key in p['keys']:
            if key not in mem or not mem[key]['renumber'] or key in done:
                raise M.SaveError('stale_item')
            rec = st['by_key'][key]
            blob = bytearray(rec['blob'])
            n = _fresh_number(key, taken)
            struct.pack_into('<H', blob, 24, n)
            old = nv._record_text(key, rec['blob'])
            if new_veh.count(old) != 1:
                raise M.SaveError('layout_changed')
            new_veh = new_veh.replace(old, nv._record_text(key, bytes(blob)))
            done[key] = n
    after = nv._state(inv_txt, new_veh)
    if [r['key'] for r in after['recs']] != [r['key'] for r in st['recs']] or after['row_keys'] != st['row_keys']:
        raise M.SaveError('verify_failed')
    count = {}
    for r in after['recs']:
        count[r['b24']] = count.get(r['b24'], 0) + 1
    for a, b in zip(st['recs'], after['recs']):
        if a['key'] not in done:
            if a['blob'] != b['blob'] or a['crc'] != b['crc']:
                raise M.SaveError('verify_failed')
            continue
        if not b['sound'] or b['b24'] != done[a['key']] or count[b['b24']] != 1 \
                or b['blob'][:24] != a['blob'][:24] or b['blob'][26:] != a['blob'][26:]:
            raise M.SaveError('verify_failed')
    return new_veh
