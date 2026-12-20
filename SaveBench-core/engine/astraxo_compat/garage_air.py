# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage; NotHGM does not
# make, check or support it. See NOTICE.md.
"""2.1.5 Aircraft & military (Trial). The owner, 2026-12-18, after the lead read Save Garage's Discord #vehicle-support
(1,320 messages; aircraft and military vehicles were the most asked and the most broken): "do them all, make our tool
perfect, easy for beginners". What this editor knows about putting a plane, a helicopter, a tank or the APC on the Scooter
Bros list, in one place, for the page's guide card (ui/garage-page.js airGuide) and its Armed versions. Nothing here writes
a save: an Armed version goes in as the car's whole part list (pick '<id>|x=<parts>', neon_vehicles.pick_entry, the way the
car of a share code goes in) through the phone list's own writer, checks and read-back (neon_vehicles._add_phone_cars).

 armed    Save Garage 1.54.0 ARMED BUILDS (engine/sgx/garagearmed.py, NotHGM; EXPERIMENTAL there, not tested on a PS5; on an
          Xbox the Armed Valkyrie's and Buzzard's weapons fired, picked on the weapon wheel, GitHub #195 there): for five
          vehicles the game's own configuration with the most weapon mounts (Buzzard 8, Valkyrie 8, Sea Sparrow 1, APC 2, '92
          Patriot 6), less the marker and the advanced and integrated tracker words. Offered only when it checks against our
          catalog: an offered entry of that model, the same spec as our build, every weapon mount in the list, a list
          pick_entry takes as it is (no tracker word of a car, no marker, no place twice, a wheel where a road car needs one;
          an aircraft's words are the game's own: neon_vehicles.air_foreign knows these lists since 2.1.5).
 tracker  The military_tracker / aircraft_tracker word in a build (vehicle_doctor.MIL_WORDS): the page names it, and the
          Remove car trackers switch takes it out of such a vehicle in the save (save_doctor.tracker_cars, 2.1.5).
 fuel     Every vehicle the phone list adds has a full tank: its record's section 5, 1.0 (neon_vehicles.build_record).
          fuel_of(blob) reads it back; a parked car's garage-form record has no fuel section at all.
 seen     Delivered in the owner's PS5 tests through this editor's phone list: the Rhino Tank (2026-12-09: row 40 spawned,
          the PS5_ROWS_PROOF session) and the Police Maverick (AXOWLN63, added 2026-12-05; in his later game-written saves the
          game has its record out in the world, all nine sections, with the game's own placeholder plate). Read from the
          saves on the owner's PC; every other aircraft stays a Trial."""
import struct

import garagearmed

M32 = 0xffffffff
MIL_WORDS = {0x499debec: 'aircraft', 0x6cfddd3e: 'military'}      # vehicle_doctor.MIL_WORDS (Save Garage CALLED_TRACKER_WORDS)
SEEN = ('polmav', 'rhino')                                        # see 'seen' above
FUEL_FULL = 1.0
_ARMED = {}


def _raw():
    """{model hash: (words, weapon mounts, configuration number)} of garagearmed.ARMED (its parts_hex is the record's own
    bytes, little-endian words); a damaged entry is left out."""
    out = {}
    for mh, d in garagearmed.ARMED.items():
        try:
            b = bytes.fromhex(d['parts_hex'])
            if not b or len(b) % 4:
                continue
            words = list(struct.unpack('<%dI' % (len(b) // 4), b))
            if len(words) != d['words'] or d['model'] != mh:
                continue
            out[mh & M32] = (words, tuple(w & M32 for w in d['weapons']), int(d['configNumber']), d['spec'] & M32)
        except (KeyError, TypeError, ValueError, struct.error):
            continue
    return out


def armed_words(model):
    """The words of the game's own armed configuration of `model` (hash), frozenset() for a model that has none. For
    neon_vehicles.air_foreign: an aircraft's part list may hold them (they are the game's own words for that model)."""
    if 'raw' not in _ARMED:
        _ARMED['raw'] = _raw()
    x = _ARMED['raw'].get(model & M32)
    return frozenset(x[0]) if x else frozenset()


def armed():
    """{catalog id: {'parts': [...], 'hex', 'weapons': n, 'config': n, 'tracker': 'military' | 'aircraft' | None}} for the
    armed versions that check (see 'armed' above); {} without a catalog."""
    if 'ok' not in _ARMED:
        from . import neon_vehicles as nv
        if 'raw' not in _ARMED:
            _ARMED['raw'] = _raw()
        cat, out = nv.catalog_data(), {}
        for mh, (words, weapons, config, spec) in sorted(_ARMED['raw'].items()):
            m = (cat.get('by_hash') or {}).get(mh)
            e = (cat.get('offer') or {}).get(m['id']) if m else None
            if not e or (e['build'].get('spec') or 0) & M32 != spec or not set(weapons) <= set(words) \
                    or len(words) > nv.LOOK_MAX:
                continue
            hexs = nv.look_hex(words)
            x = nv.pick_entry(e['id'] + nv.CUSTOM_SEP + 'x=' + hexs)
            if x is None or x.get('refused') or x['build']['parts'] != words or x['hash'] != mh:
                continue
            kind = next((MIL_WORDS[w] for w in words if w in MIL_WORDS), None)
            out[e['id']] = {'parts': list(words), 'hex': hexs, 'weapons': len(weapons), 'config': config, 'tracker': kind}
        _ARMED['ok'] = out
    return _ARMED['ok']


def weapon_mounts():
    """Every weapon mount word of the Armed versions (07b616d2 the APC's turret, the Buzzard's guns and rockets ...): a look
    that holds one is an armed look (neon_vehicles: a version of its own, 2.1.10)."""
    if 'raw' not in _ARMED:
        _ARMED['raw'] = _raw()
    return frozenset(w for x in _ARMED['raw'].values() for w in x[1])


# 2.1.10 (Trial): builds of another car that carry the weapon mount of an Armed version, each a card of its own beside the
# Armed versions. Whiteshark (contributor) on Discord, 2026-12-19: "I found the actual hashes in our library ... APC turret
# mod 07b616d2 ... Caracara 4x4 f3a5f200 ... I'd test these two configurations independently: 1. Caracara with the APC turret
# injected. 2. Armed APC converted to a Caracara while retaining its weapon configuration." The owner: "just add both of
# them ... I will test them later on my tool". NOT tested on a PS5 (the PS5 test saves: TEST 12A and 12B in Save Swap).
# (key, car id, name, how): 'turret' = the car's own build plus the APC's turret mount; 'apc' = the Armed APC's whole list.
APC, APC_TURRET = 0x2189d250, 0x07b616d2
EXTRA = (('caracara4x4_apcturret', 'caracara4x4', 'Caracara 4x4 (APC turret)', 'turret'),
         ('caracara4x4_apcparts', 'caracara4x4', 'Caracara 4x4 (armed APC parts)', 'apc'))


def extra_words(cid):
    """2.1.13: the part lists of EXTRA built on car id `cid`, as their cards send them, without pick_entry (which asks this:
    neon_vehicles.pick_entry keeps the card's own preset for them, the bytes the owner's PS5 tests 12A and 12B had)."""
    from . import neon_vehicles as nv
    m = (nv.catalog_data().get('offer') or {}).get(cid)
    if not m:
        return []
    if 'raw' not in _ARMED:
        _ARMED['raw'] = _raw()
    apc, out = _ARMED['raw'].get(APC), []
    for key, c, name, how in EXTRA:
        if c != cid:
            continue
        if how == 'turret':
            out.append([w for w in m['build']['parts'] if w != APC_TURRET] + [APC_TURRET])
        elif how == 'apc' and apc and APC_TURRET in apc[1]:
            out.append(list(apc[0]))
    return out


def extra():
    """{key: {'id', 'name', 'parts', 'hex', 'weapons'}} of EXTRA that check: an offered car, a list pick_entry takes as it
    is with the weapon mount still in it. {} without a catalog."""
    if 'extra' not in _ARMED:
        from . import neon_vehicles as nv
        if 'raw' not in _ARMED:
            _ARMED['raw'] = _raw()
        cat, out = nv.catalog_data(), {}
        apc = _ARMED['raw'].get(APC)
        for key, cid, name, how in EXTRA:
            m = (cat.get('offer') or {}).get(cid)
            if not m:
                continue
            if how == 'turret':
                words = [w for w in m['build']['parts'] if w != APC_TURRET] + [APC_TURRET]
            elif how == 'apc' and apc and APC_TURRET in apc[1]:
                words = list(apc[0])
            else:
                continue
            if len(words) > nv.LOOK_MAX:
                continue
            hexs = nv.look_hex(words)
            x = nv.pick_entry(cid + nv.CUSTOM_SEP + 'x=' + hexs)
            if x is None or x.get('refused') or APC_TURRET not in x['build']['parts']:
                continue
            out[key] = {'id': cid, 'name': name, 'parts': list(words), 'hex': hexs, 'weapons': 1}
        _ARMED['extra'] = out
    return _ARMED['extra']


def tracker_kind(m):
    """'military' or 'aircraft' when catalog entry m's build holds that tracker word, else None."""
    for p in (m.get('build') or {}).get('parts') or ():
        k = MIL_WORDS.get(p & M32)
        if k:
            return k
    return None


def page_info():
    """What the page's guide and its Armed buttons need (app.py _vehicles_answer 'airInfo'): {'armed': {id: {'x': part
    list hex, 'weapons': n}}, 'extra': {key: {'id', 'name', 'x', 'weapons'}} (2.1.10, EXTRA), 'tracker': {id: kind} for
    every offered entry whose build holds a military or aircraft
    tracker, 'seen': SEEN (ids delivered in a PS5 test), 'fuel': FUEL_FULL}. Fails closed: {} when the catalog or the data
    does not read."""
    try:
        from . import neon_vehicles as nv
        cat = nv.catalog_data()
        if not cat.get('ok'):
            return {}
        return {'armed': {i: {'x': a['hex'], 'weapons': a['weapons']} for i, a in armed().items()},
                'extra': {k: {'id': e['id'], 'name': e['name'], 'x': e['hex'], 'weapons': e['weapons']} for k, e in extra().items()},
                'tracker': {i: k for i, k in ((i, tracker_kind(m)) for i, m in sorted(cat['offer'].items())) if k},
                'seen': [i for i in SEEN if i in cat['offer']], 'fuel': FUEL_FULL}
    except (KeyError, TypeError, ValueError, AttributeError, struct.error):
        return {}


def fuel_of(blob):
    """The fuel of a record (the float of its section 5, 1.0 = a full tank), or None when the record has no fuel section
    (the garage form a parked car has) or is not laid out as the game lays records out."""
    n, at = len(blob), 26
    while at + 12 <= n:
        sid, ln, _ = struct.unpack_from('<III', blob, at)
        if sid == M32:
            return None
        if at + 12 + ln > n:
            return None
        if sid == 5 and ln >= 4:
            return struct.unpack_from('<f', blob, at + 12)[0]
        at += 12 + ln
    return None
