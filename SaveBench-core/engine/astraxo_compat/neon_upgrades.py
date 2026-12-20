# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# UPGRADES table adapted from Save Garage's engine/garage.py.
"""Car performance upgrades (Trial, 2026-12-04): Turbo, Transmission and Nitrous for cars parked in a garage spot.

What the game writes for an installed upgrade (found by Save Garage, GPL-3.0, NotHGM, engine/garage.py UPGRADES, "Turbo,
transmission and nitrous work on parked garage cars - confirmed on a PS5"; checked here on 269 distinct saves on the
owner's PC, 2026-12-04, research in Desktop/Astra XO/research/upgrades-2026-12-04):
  * a child row in Lucia's inventory (0) main list under the car's vehicle row: item = the upgrade's mod item, slot =
    slotid_vmod_<model>_base_<slot>, quantity 1, not equipped. <model> is the record's build spec name minus
    '_base_spec' (the catalog id is not always the same). The Emerus keeps its nitrous in 0x493f91ad (every save).
  * the upgrade's word in the car record's section 1 (the part words). A row never exists without its word in any save;
    the word without a row is common (then the upgrade counts as installed and nothing is written).
  * Another item already in that slot (another stage, a blower) blocks the upgrade: nothing is written there. 2026-12-11:
    another part of the slot without a row blocks it too (the Car Studio makes no row up): a slot holds one part. Of 3,590
    car records in 331 saves none has two words of one of these slots. Six (an Elegy with a Level 2 gearbox, no row) were
    offered Transmission before; the turbo and the nitrous of these saves stay as they were.
Only a car parked in a garage spot whose record is the game's garage form (length, 0, 10, 1; section 1 then the plate
section, nothing else; its key on exactly one row and one record; its spec the model's base spec) is offered.
Our own code; only those facts were taken.

read(b) -> {'state', 'cars': [{key, name, garage, installed, canAdd, blocked}], 'skipped', 'canAdd'}
apply(b, picks) -> (new bytes, log); picks: {record key (8 hex): [upgrade ids]} or 'all'."""
import struct
import zlib

from . import money
from . import neon_properties
from . import neon_vehicles as nv
from .neon_vehicles import joaat

M32 = 0xffffffff
ORDER = ('turbo', 'transmission', 'nitrous')
# id: (label, mod item (child row), record word, slot name)
UPGRADES = {
    'turbo': ('Turbo', 0xd543d54b, 0x03b0dbd7, 'induction'),
    'transmission': ('Transmission', 0xd82793df, 0x20d4dd0a, 'transmission'),
    'nitrous': ('Nitrous', joaat('vehiclemod_nitrous_boost_basic'), joaat('nitrous_boost_basic'), 'boost'),
}
SLOT_EXCEPTIONS = {('emerus', 'nitrous'): 0x493f91ad}
GARAGE_FORM = (1, 7)


class UpgradeError(money.SaveError):
    pass


_NAMES = None


def _names():
    """{model hash: build spec name minus '_base_spec'} from the catalog (one name per model)."""
    global _NAMES
    if _NAMES is None:
        out = {}
        for e in nv.catalog_data()['offer'].values():
            s = (e.get('build') or {}).get('spec_name') or ''
            if s.endswith('_base_spec'):
                out.setdefault(int(e['hash']) & M32, s[:-len('_base_spec')])
        _NAMES = out
    return _NAMES


def slot_of(model_name, uid):
    return SLOT_EXCEPTIONS.get((model_name, uid)) or joaat('slotid_vmod_%s_base_%s' % (model_name, UPGRADES[uid][3]))


def _words(blob):
    """The part words of a garage-form record, or None when the record is not exactly that form."""
    if len(blob) < 54 or struct.unpack_from('<IIII', blob) != (len(blob), 0, 10, 1):
        return None
    parts = nv._parts_of(blob)
    if parts is None or struct.unpack_from('<H', blob, 40)[0] != 0:
        return None
    return parts


def _with_words(blob, extra):
    """blob with words appended to section 1: total length (0), section length (30), word count (38) and nothing else."""
    wc = struct.unpack_from('<I', blob, 38)[0]
    at = 42 + 4 * wc
    out = bytearray(blob[:at] + struct.pack('<%dI' % len(extra), *extra) + blob[at:])
    wc2 = wc + len(extra)
    struct.pack_into('<I', out, 0, len(out))
    struct.pack_into('<I', out, 30, 4 * wc2 + 4)
    struct.pack_into('<I', out, 38, wc2)
    return bytes(out)


def _ctx(b):
    ents, secs, gaps, head, tail, i_inv, i_veh = nv._sections(b)
    st = nv._state(secs[i_inv], secs[i_veh])
    if st['why'] == 'layout' or not st.get('cols'):
        raise UpgradeError('layout')
    return (ents, secs, gaps, head, tail, i_inv, i_veh), st


def _cars(st):
    """[{row, guid, key, rec, name, model, garage, slots {uid: (slot, has row)}, installed, canAdd, blocked}] for every
    car that can take upgrades, and the number of other rows with a record that cannot."""
    inv = st['invs'][0]
    par = money._data(inv.get(money.K_PARENTS))
    kids = {}
    for r in money._rows(inv, money.K_MAIN):
        q = r.get(money.K_PARENT, -1)
        if isinstance(q, int) and 0 <= q < len(par):
            kids.setdefault(par[q], []).append(r)
    where = nv._where(inv, st)
    keys = st['row_keys']
    rec_count = {}
    for rec in st['recs']:
        rec_count[rec['key']] = rec_count.get(rec['key'], 0) + 1
    names = _names()
    cp = nv.car_parts.load(nv._base())
    key = {v['suffix']: k for k, v in cp['slots'].items()}
    beside = {uid: cp['members'].get(key.get(UPGRADES[uid][3]), set()) for uid in ORDER}   # every word of each one's slot
    cars, skipped = [], 0
    for i in range(st['rows']):
        k = keys[i]
        rec = st['by_key'].get(k) if k else None
        if rec is None:
            continue
        name = names.get(rec['model'])
        ok = where[i][0] == 'garage' and keys.count(k) == 1 and rec_count[k] == 1 and rec['sound'] and rec['parked'] \
            and rec['layout'] == GARAGE_FORM and _words(rec['blob']) is not None and name is not None \
            and rec['spec'] == joaat(name + '_base_spec')
        if not ok:
            skipped += 1
            continue
        words = set(_words(rec['blob']))
        ch = kids.get(st['cols']['guid'][i], [])
        car = {'row': i, 'guid': st['cols']['guid'][i], 'key': k, 'rec': rec, 'name': name, 'model': rec['model'],
               'garage': where[i][1], 'place': st['cols']['prop'][i] & M32, 'slots': {}, 'installed': [], 'canAdd': [], 'blocked': []}
        for uid in ORDER:
            _, item, word, _ = UPGRADES[uid]
            sl = slot_of(name, uid)
            items = [c[money.K_ITEM] & M32 for c in ch if c[money.K_SLOT] & M32 == sl]
            car['slots'][uid] = (sl, item in items)
            if any(x != item for x in items) or word not in words and words & beside[uid]:
                car['blocked'].append(uid)
            elif word in words:
                car['installed'].append(uid)
            elif uid == 'nitrous' and rec['model'] & M32 in nv.BOOST_CRASH_MODELS:
                pass                             # 2026-12-18 (Save Garage 1.64.0, neon_vehicles BOOST CRASH): never offered
            else:
                car['canAdd'].append(uid)
        cars.append(car)
    return cars, skipped


def _label(car):
    m, nm = nv._model_name(car['model'], car['rec']['spec'])
    return nm


def read(b):
    """{'state': 'ok' | 'layout', 'cars': [{key, name, garage, place, plate, installed, canAdd, blocked}], 'skipped': n,
    'canAdd': n (upgrades that can be added in all)}"""
    try:
        _, st = _ctx(b)
        cars, skipped = _cars(st)
    except money.SaveError:
        return {'state': 'layout', 'cars': [], 'skipped': 0, 'canAdd': 0}
    out = [{'key': '%08x' % c['key'], 'name': _label(c), 'garage': c['garage'],
            'place': nv.PROPERTY_NAMES.get(c['place']) or 'Garage %04X' % (c['place'] >> 16), 'plate': c['rec']['plate'],
            'installed': c['installed'], 'canAdd': c['canAdd'], 'blocked': c['blocked']} for c in cars]
    return {'state': 'ok', 'cars': out, 'skipped': skipped, 'canAdd': sum(len(c['canAdd']) for c in cars)}


def _picks(picks, cars):
    """[(car, [uids to add])] in list order. 'all' = every upgrade each car can take. Raises 'unknown' (a key or id that
    is not offered) or 'slot_in_use' (a blocked one; names the car, as the Car Studio's refusals do)."""
    by_key = {c['key']: c for c in cars}
    if picks == 'all':
        return [(c, list(c['canAdd'])) for c in cars if c['canAdd']]
    if not isinstance(picks, dict):
        raise UpgradeError('unknown')
    want = {}
    for kx, uids in picks.items():
        try:
            k = int(kx, 16) if isinstance(kx, str) else int(kx)
        except (TypeError, ValueError):
            raise UpgradeError('unknown')
        if k not in by_key or not isinstance(uids, (list, tuple)):
            raise UpgradeError('unknown')
        for u in uids:
            if u not in UPGRADES:
                raise UpgradeError('unknown')
            if u in by_key[k]['blocked']:
                plate = by_key[k]['rec']['plate']
                raise nv._named(UpgradeError('slot_in_use'), _label(by_key[k]) + (' (%s)' % plate if plate else ''))
        want[k] = [u for u in ORDER if u in uids and u in by_key[k]['canAdd']]
    return [(c, want[c['key']]) for c in cars if want.get(c['key'])]


def apply(b, picks):
    """-> (new bytes, log). Raises UpgradeError('layout' | 'unknown' | 'slot_in_use' | 'verify_failed' | 'guid_room'),
    writing nothing."""
    (ents, secs, gaps, head, tail, i_inv, i_veh), st = _ctx(b)
    cars, _ = _cars(st)
    todo = _picks(picks, cars)
    if not todo:
        return b, []
    old = list(secs)
    txt, veh = secs[i_inv], secs[i_veh]
    rows_needed = sum(1 for c, uids in todo for u in uids if not c['slots'][u][1])
    storage = [r for r in money._rows(st['invs'][0], money.K_MAIN) if r[money.K_ITEM] & M32 == neon_properties.PROPERTY_STORAGE]
    if rows_needed and len(storage) != 1:
        raise UpgradeError('layout')
    try:
        nxt = neon_properties._guid_block(money._used_guids(st['invs']), storage[0][money.K_GUID], rows_needed) \
            if rows_needed else None
    except money.SaveError:
        raise UpgradeError('guid_room')
    row = len(money._inventory(txt, 0)['guid'])
    plan, log = [], []
    for c, uids in todo:
        new_rows, words = [], []
        for u in uids:
            _, item, word, _ = UPGRADES[u]
            sl, has_row = c['slots'][u]
            if not has_row:
                txt, pidx = money._parent_index(txt, 0, c['guid'])
                txt = neon_properties._write_row(txt, nxt, pidx, item, sl)
                txt = money._append(txt, 0, money.K_ITEMS, b'%d' % ((row << 4) | 1))
                new_rows.append((nxt, pidx, item, sl))
                row += 1
                nxt = neon_properties._s64(nxt + 1)
            words.append(word)
        blob0 = c['rec']['blob']
        blob = _with_words(blob0, words)
        t_old = nv._record_text(c['key'], blob0)
        if veh.count(t_old) != 1:
            raise UpgradeError('layout')
        veh = veh.replace(t_old, nv._record_text(c['key'], blob))
        plan.append((c, uids, new_rows, blob))
        log.append({'what': 'upgrade', 'key': '%08x' % c['key'], 'name': _label(c), 'add': uids, 'rows': len(new_rows)})
    secs[i_inv], secs[i_veh] = txt, veh
    out = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    _verify(out, old, i_inv, i_veh, st, plan)
    return out, log


def _verify(out, old, i_inv, i_veh, st, plan):
    try:
        ents2, secs2, _, _, _ = money._load(out)
        if len(secs2) != len(old) or any(a != c for i, (a, c) in enumerate(zip(old, secs2)) if i not in (i_inv, i_veh)):
            raise UpgradeError('verify_failed')
        st2 = nv._state(secs2[i_inv], secs2[i_veh])
        if st2['why'] != st['why'] or st2['row_keys'] != st['row_keys'] or st2['cols'] != st['cols']:
            raise UpgradeError('verify_failed')
        # records: the same keys in order; the upgraded ones exactly as built, every other one byte for byte
        want = {c['key']: blob for c, _, _, blob in plan}
        if [r['key'] for r in st2['recs']] != [r['key'] for r in st['recs']]:
            raise UpgradeError('verify_failed')
        for a, r in zip(st['recs'], st2['recs']):
            if a['key'] in want:
                w0, w1 = _words(a['blob']), _words(r['blob'])
                if r['blob'] != want[a['key']] or not r['sound'] or r['layout'] != GARAGE_FORM or not r['parked'] \
                        or w1 is None or w1[:len(w0)] != w0 or r['plate'] != a['plate'] or r['footer'] != a['footer'] \
                        or r['blob'][42 + 4 * len(w1):] != a['blob'][42 + 4 * len(w0):]:
                    raise UpgradeError('verify_failed')
            elif r['blob'] != a['blob'] or r['crc'] != a['crc']:
                raise UpgradeError('verify_failed')
        # inventory: old main rows unchanged, the new ones exactly as planned, Items in order, other inventories unchanged
        inv0, inv1 = st['invs'][0], st2['invs'][0]
        m0, m1 = money._rows(inv0, money.K_MAIN), money._rows(inv1, money.K_MAIN)
        new_rows = [r for _, _, rows, _ in plan for r in rows]
        if m1[:len(m0)] != m0 or len(m1) != len(m0) + len(new_rows):
            raise UpgradeError('verify_failed')
        par = money._data(inv1.get(money.K_PARENTS))
        for r, (guid, pidx, item, slot) in zip(m1[len(m0):], new_rows):
            if (r[money.K_GUID], r[money.K_PARENT], r[money.K_ITEM] & M32, r[money.K_SLOT] & M32, r[money.K_QTY]) != \
                    (guid, pidx, item & M32, slot & M32, 1) or r.get(money.K_FLAG) is not False:
                raise UpgradeError('verify_failed')
        for c, _, rows, _ in plan:
            if any(par[p] != c['guid'] for _, p, _, _ in rows):
                raise UpgradeError('verify_failed')
        reg0, reg1 = money._data(inv0.get(money.K_ITEMS)), money._data(inv1.get(money.K_ITEMS))
        if reg1[:len(reg0)] != reg0 or sorted(x >> 4 for x in reg1 if x & 15 == 1) != list(range(len(m1))):
            raise UpgradeError('verify_failed')
        if st['invs'][1:] != st2['invs'][1:]:
            raise UpgradeError('verify_failed')
        # read back: every picked upgrade installed, nothing left of what was picked
        cars2 = {c['key']: c for c in _cars(st2)[0]}
        for c, uids, _, _ in plan:
            c2 = cars2.get(c['key'])
            if c2 is None or not set(uids) <= set(c2['installed']) or set(c2['installed']) - set(c['installed']) != set(uids):
                raise UpgradeError('verify_failed')
    except UpgradeError:
        raise
    except (money.SaveError, ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error):
        raise UpgradeError('verify_failed')
