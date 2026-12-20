# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# Owned garage layout from Save Garage's engine/garage.py (properties.give).
"""Garages & properties (Trial, 2026-12-04): list every garage the game sells or gives, show which ones the save owns,
and give the ones it does not own, by name or all at once.

What the game writes for an owned garage (found by Save Garage, GPL-3.0, NotHGM, engine/garage.py "properties.give";
checked here on 269 distinct saves on the owner's PC, 2026-12-04, research in Desktop/Astra XO/research/properties-*):
  * Lucia's inventory (0) main list: the property row (item = the property id, slot slotid_property) under the
    property_storage row; under it its garage container (slot slotid_garage_container) at GUID +1; under that the
    garage_0N row (slot slotid_garage) at GUID +2. Every owned garage in all 269 saves has exactly this shape (Garage #2
    also has a second container +3 / garage +4). Quantity 1, not equipped. Items: (row << 4) | 1 per row.
  * The unlock lists: an owned garage is at state 15 in every save (the Stockyard at 14 or 15). Unowned garages are at
    0 (not for sale yet) or already 15 (for sale), so the state only says "unlocked"; ownership is the rows.
  * The stat propertiesowned (int32, story owner) counts the garages bought: +1 per garage given here.
Port Gellhorn Station has no unlock-list entry in any save (nothing to raise). Not written (Save Garage writes it as an option): the $0 "Vice City Real Estate" line in the bank history.
Our own code; only those facts were taken. Impound lots, the Ultimate Edition and GTA+ garages and the two garages the
game never sells are not offered.

Homes (Trial, 2026-12-17): the story's safehouses, kept apart from the garages. Their rows have the same shape, with the
parking in slot slotid_garage_container_ambient (Save Garage, engine/garagedata.py PROPERTIES); no unlock-list entry, not
counted in propertiesowned. Save Garage on giving one: "They can break the story. Missions decide which safehouse you have
and when, and no game save has two at once." So one is given only when the story is finished, and one at a time. NOT
TESTED ON A PS5: the save then says the home is owned; whether the game opens its door is not known.

read(b) -> {'state', 'garages': [{id, name, owned, how, area, spots, get}], 'homes': [{id, name, owned}]}; apply(b, ids)
gives the listed ones the save lacks."""
import json

from . import money
from . import neon_variants
from .neon_vehicles import joaat

M32 = 0xffffffff
S_PROPERTY, S_CONTAINER, S_GARAGE = joaat('slotid_property'), joaat('slotid_garage_container'), joaat('slotid_garage')
PROPERTY_STORAGE = joaat('property_storage')
CONTAINER_SECOND = 0xbbaa729f                      # slotid_garage_container_ambient: parking outside (Garage #2's second, the homes')
PROPERTIES_OWNED = joaat('propertiesowned')

# id: (name, [(container item, container slot, garage item)], unlock state once owned, how the game gives it: 'buy' |
# 'story' | 'reward' | 'bonus' | 'unknown'), area, spots, how to get it in the game
# Names (2026-12-04): the 8 garages sold in the Vice City Real Estate app are proven by the price the game wrote in the
# bank history when each was bought (GTABase's price list: 4,000 to 40,000); the story ones by the order the saves get
# them (Port Gellhorn Station in 223 saves > Thompson Court 114 > NE 15th Street 81, chapters 2, 4, 5); Shore Court, Del
# Rio and Southside as Save Garage names them; Domestic Timbers only likely (given after Randy's missions). Areas, spots
# and how to get them: GTABase (gtabase.com/gta-6/properties). Ids the evidence does not name keep a number.
GARAGES = {
    0x3ce76600: ('Mitchell Auto Center', [(0xeaaf1456, S_CONTAINER, 0xb614395b)], 15, 'buy', 'Historic Route 628, Kelly County', 1, 'Real Estate app, $4,000'),
    0x846ae545: ('Persistence Road Garage', [(0xfe9710ed, S_CONTAINER, 0xb614395b)], 15, 'buy', 'Belville, Leonard County', 1, 'Real Estate app, $7,600'),
    0xd11302f8: ('7th Avenue Garage', [(0x7b8b2cca, S_CONTAINER, 0xb614395b)], 15, 'buy', 'Salton, Vice City', 1, 'Real Estate app, $12,000'),
    0x4b6dc92f: ("Store n' Bolt", [(0xfe11e285, S_CONTAINER, 0xb614395b)], 15, 'buy', 'Ambrosia, Kelly County', 1, 'Real Estate app, $16,800'),
    0x7223969a: ('Wyatt Motors', [(0x8c8d5df7, S_CONTAINER, 0xb614395b)], 15, 'buy', 'Allied Crystal, Ambrosia', 1, 'Real Estate app, $21,600'),
    0x4035403b: ('Vela Rota Drive Garage', [(0x2e05a8a7, S_CONTAINER, 0xb614395b)], 15, 'buy', 'Capri, Mariana County', 1, 'Real Estate app, $24,000'),
    0x1d2920c4: ('Bonita Court Garage', [(0x3e3e4b9b, S_CONTAINER, 0xb614395b)], 15, 'buy', 'Vice Beach', 1, 'Real Estate app, $34,000'),
    0x25797657: ('Atlantic Court Garage', [(0x204cfc5a, S_CONTAINER, 0xb614395b)], 15, 'buy', 'Ocean Beach, Vice Beach', 1, 'Real Estate app, $40,000'),
    0x6b73f22b: ('Port Gellhorn Station Garage', [(0xfb720888, S_CONTAINER, 0xb614395b)], 15, 'story', 'Port Gellhorn, Kelly County', 1, 'Story: chapter 2, "Daily Driver"'),
    0x72254fb4: ('Thompson Court Garage', [(0x6dbb8edf, S_CONTAINER, 0x87d55cde)], 15, 'story', 'Ocean Beach, Vice Beach', 2, 'Story: chapter 4, "Company Cars"'),
    0xbb1c2bf6: ('NE 15th Street Garage', [(0x30824fc9, S_CONTAINER, 0x87d55cde)], 14, 'story', 'Stockyard, Vice City', 2, 'Story: chapter 5, "Operation Savage Glory"'),
    0x82398b06: ('Shore Court Garage', [(0x25f58e12, S_CONTAINER, 0xb614395b),
                                        (0x25f58e12, CONTAINER_SECOND, 0xb614395b)], 15, 'bonus', 'Ocean Beach, Vice Beach', 2, 'Pre-order bonus'),
    0x03a8c82a: ('Del Rio Boulevard Garage', [(0x1fae1f1c, S_CONTAINER, 0xb614395b)], 15, 'reward', 'La Perle, Vice City', 1, "Chapter 3: code 92665 from Vanessa's laptop"),
    0x6a1e2fa5: ('Southside Storage', [(0x7af61c90, S_CONTAINER, 0xb614395b)], 15, 'reward', 'Salton, Vice City', 1, 'Find all 5 1010 murals'),
    0x242f09fb: ('Domestic Timbers (likely)', [(0xf8639559, S_CONTAINER, 0xb614395b)], 15, 'reward', 'Balsero, Vice City', 1, "Randy's Wish List (after Randy's missions)"),
    0xba1ca319: ('Garage #8', [(0xf28b5966, S_CONTAINER, 0xb614395b)], 15, 'unknown', '', 1, "Seen only after Randy's mission Dale Mamba"),
    0x3bb3ec12: ('Garage #10', [(0xac1c7a46, S_CONTAINER, 0xb614395b)], 15, 'unknown', '', 1, ''),
    0x1d285cdb: ('Ocean Beach Garage', [(0x1323e58b, S_CONTAINER, 0x87d55cde)], 15, 'unknown', 'Ocean Beach, Vice Beach', 2, ''),
}


# id: (name, containers as in GARAGES). A home with no name is listed only when the save has it, and never given.
HOMES = {
    0x85e736e9: ("Jason's safehouse", [(0x29a5f3a0, CONTAINER_SECOND, 0xb614395b)]),
    0x2bfc1c7d: ('Port Gellhorn motel', [(0x29a5f3a0, CONTAINER_SECOND, 0x87d55cde)]),
    0x3bbf01dd: ('Bayside Apartment', [(0x29a5f3a0, CONTAINER_SECOND, 0x87d55cde)]),
    0x5c9c70e7: ('', [(0x29a5f3a0, CONTAINER_SECOND, 0x87d55cde)]),
    0x01c675fb: ('Pegassi Towers penthouse', [(0x29a5f3a0, CONTAINER_SECOND, 0xfb904456), (0x39a4ca32, S_CONTAINER, 0xfb904456)]),
}
LAYOUT = {**{k: v[1] for k, v in GARAGES.items()}, **{k: v[1] for k, v in HOMES.items()}}


class PropertyError(money.SaveError):
    pass


def _owned(inv):
    return {r[money.K_ITEM] & M32 for r in money._rows(inv, money.K_MAIN) if r[money.K_SLOT] & M32 == S_PROPERTY}


def _ctx(b):
    ents, secs, gaps, head, tail = money._load(b)
    i_inv = money._sec(ents, money.SEC_INV)
    try:
        invs = money._invs(secs[i_inv])
        inv = invs[0]
        storage = [r for r in money._rows(inv, money.K_MAIN) if r[money.K_ITEM] & M32 == PROPERTY_STORAGE]
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise PropertyError('layout')
    if len(storage) != 1:
        raise PropertyError('layout')
    return ents, secs, gaps, head, tail, i_inv, invs, inv, storage[0][money.K_GUID]


SOUTHSIDE = 0x6a1e2fa5


def _mission_first(b):
    """2026-12-14: the 1010 garage (Southside Storage) is the prize of the '1010 x Grotti Collab' mission. A player's game
    crashed with the garage and no mission (Whiteshark; the cause is not proven), so it is given only once that mission is
    done, read as Save Garage reads it (its closing post). True: not yet, or the save does not tell."""
    from . import murals1010
    return murals1010.state(b) != 'done'


def _story_over(b):
    """Every main mission is done. False when the story does not read."""
    from . import timemachine
    at = timemachine.story(b)
    return bool(at) and at['next'] is None


def read(b):
    """{'state': 'ok' | 'layout', 'owned': n, 'garages': [{id, name, owned, how, area, spots, get}]}; 'wait': True on a garage that is not given yet (_mission_first)"""
    try:
        _, _, _, _, _, _, _, inv, _ = _ctx(b)
        have = _owned(inv)
    except money.SaveError:
        return {'state': 'layout', 'owned': 0, 'garages': [], 'homes': []}
    gs = [{'id': '%08x' % k, 'name': n, 'owned': k in have, 'how': how, 'area': area, 'spots': spots, 'get': get}
          for k, (n, _, _, how, area, spots, get) in GARAGES.items()]
    for g in gs:
        if g['id'] == '%08x' % SOUTHSIDE and not g['owned'] and _mission_first(b):
            g.update(wait=True, get='Do the 1010 mission first: Completion, Missed events')
        if int(g['id'], 16) in money.GARAGE_NOT_IN_GAME:       # 1.2.5, Save Garage 1.62.0: no garage in the game
            g.update(notInGame=True, get=('Not a garage in the game: its cars do not show on the map or in Scooter Bros. '
                                          'Move them to another garage.') if g['owned'] else 'Not a garage in the game, so it is not offered.')
            if not g['owned']:
                g['wait'] = True
    homes = [{'id': '%08x' % k, 'name': n, 'owned': k in have} for k, (n, _) in HOMES.items() if n or k in have]
    if not all(h['owned'] for h in homes) and not _story_over(b):
        homes = [h if h['owned'] else dict(h, wait=True) for h in homes]
    return {'state': 'ok', 'owned': sum(g['owned'] for g in gs), 'garages': gs, 'homes': homes}


GUID_GAP = 1000                 # new GUIDs start this far above the highest counter of the save's own prefix


def _s64(u):
    u &= 0xffffffffffffffff
    return u - (1 << 64) if u >> 63 else u


def _guid_block(used, storage_guid, n):
    """The first of n consecutive new GUIDs. A game-made GUID is the playthrough's prefix (high 32 bits, shared by the
    property_storage row and every row the game made in that playthrough) and a 32-bit counter; the new ones take that
    prefix and counters from GUID_GAP above the highest one in use (as Save Garage found), never one any inventory uses."""
    hi = (storage_guid & 0xffffffffffffffff) >> 32
    lows = sorted({g & M32 for g in used if isinstance(g, int) and (g & 0xffffffffffffffff) >> 32 == hi})
    lo = (lows[-1] if lows else 0) + GUID_GAP
    if lo + n - 1 > M32:
        raise PropertyError('guid_room')
    taken = {_s64(g) for g in used if isinstance(g, int)}
    block = [_s64((hi << 32) | x) for x in range(lo, lo + n)]
    if any(g in taken for g in block):
        raise PropertyError('guid_room')
    return block[0]


def _write_row(txt, guid, parent_idx, item, slot):
    for key, val in ((money.K_GUID, guid), (money.K_PARENT, parent_idx), (money.K_ITEM, item & M32),
                     (money.K_SLOT, slot & M32), (money.K_QTY, 1)):
        txt = money._append(txt, 0, key, b'%d' % val)
    return money._append(txt, 0, money.K_FLAG, b'false')


def apply(b, ids):
    """ids: property ids (int or 8 hex) to give; owned ones are skipped. -> (new bytes, log). Raises
    PropertyError('unknown' | 'not_in_game' | 'layout' | 'mission_first' | 'story_first' | 'one_home' | 'verify_failed'), writing nothing."""
    want = []
    for x in ids:
        k = int(x, 16) if isinstance(x, str) else x
        if k not in GARAGES and not HOMES.get(k, ('',))[0]:
            raise PropertyError('unknown')
        if k not in want:
            want.append(k)
    ents, secs, gaps, head, tail, i_inv, invs, inv, storage_guid = _ctx(b)
    have = _owned(inv)
    give = [k for k in want if k not in have]
    if any(k in money.GARAGE_NOT_IN_GAME for k in give):     # 1.2.5: no garage in the game (Save Garage 1.62.0); owned: skipped
        raise PropertyError('not_in_game')
    if not give:
        return b, []
    if SOUTHSIDE in give and _mission_first(b):
        raise PropertyError('mission_first')
    homes = [k for k in give if k in HOMES]
    if len(homes) > 1:
        raise PropertyError('one_home')
    if homes and not _story_over(b):
        raise PropertyError('story_first')
    old = list(secs)
    txt = secs[i_inv]
    used = money._used_guids(invs)
    need = sum(1 + 2 * len(LAYOUT[k]) for k in give)
    nxt = _guid_block(used, storage_guid, need)
    v = money._inventory(txt, 0)
    row = len(v['guid'])
    plan = []
    for k in give:
        conts = LAYOUT[k]
        g = nxt
        nxt = _s64(nxt + 1 + 2 * len(conts))
        txt, p_store = money._parent_index(txt, 0, storage_guid)
        rows = [(g, p_store, k, S_PROPERTY)]
        txt, p_prop = money._parent_index(txt, 0, g)
        for j, (citem, cslot, gitem) in enumerate(conts):
            cg, gg = g + 1 + 2 * j, g + 2 + 2 * j
            txt, p_cont = money._parent_index(txt, 0, cg)
            rows += [(cg, p_prop, citem, cslot), (gg, p_cont, gitem, S_GARAGE)]
        for guid, pidx, item, slot in rows:
            txt = _write_row(txt, guid, pidx, item, slot)
            txt = money._append(txt, 0, money.K_ITEMS, b'%d' % ((row << 4) | 1))
            row += 1
        plan.append((k, rows))
    secs[i_inv] = txt
    log = [{'what': 'property', 'id': '%08x' % k, 'name': (GARAGES.get(k) or HOMES.get(k))[0], 'rows': len(r)} for k, r in plan]
    # unlock state: raised to the owned state where the id is listed (never lowered)
    found = neon_variants._lists(ents, secs)
    per = {}
    for k in give:
        if k in found and k in GARAGES:
            n, pos, o = found[k]
            new = max(o, GARAGES[k][2]) if o in (0, 1, 6, 14, 15) else o
            if new != o:
                per.setdefault(n, []).append((pos, o, new))
                log.append({'what': 'property_unlock', 'id': '%08x' % k, 'from': o, 'to': new})
    for n, edits in per.items():
        t = secs[n]
        a, z = neon_variants._span(t, neon_variants.P_STATES)
        toks = t[a:z].split(b',')
        for pos, o, new in edits:
            if toks[pos] != b'%d' % o:
                raise PropertyError('verify_failed')
            toks[pos] = b'%d' % new
        secs[n] = t[:a] + b','.join(toks) + t[z:]
    # propertiesowned +1 per garage given (a home is not counted)
    bought = len(give) - len(homes)
    i_st = money._sec(ents, money.SEC_STAT)
    st = money._stat_table(secs[i_st])
    key = (money.G_INT32, PROPERTIES_OWNED, 0, money.STORY)
    stat = None
    if key in st and bought:
        r, o = st[key]
        stat = (r, o, o + bought)
        secs[i_st] = money._stat_write(secs[i_st], money.G_INT32, {r: (o, o + bought)})
        log.append({'what': 'property_stat', 'from': o, 'to': o + bought})
    out = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    _verify(b, out, old, i_inv, per, i_st if stat else None, give, plan, stat)
    return out, log


def _verify(b, out, old, i_inv, per, i_st, give, plan, stat):
    try:
        ents2, secs2, _, _, _ = money._load(out)
        if len(secs2) != len(old):
            raise PropertyError('verify_failed')
        for i, (a, c) in enumerate(zip(old, secs2)):
            if i not in per and i != i_inv and i != i_st and a != c:
                raise PropertyError('verify_failed')
        inv0, inv1 = money._invs(old[i_inv])[0], money._invs(secs2[i_inv])[0]
        m0, m1 = money._rows(inv0, money.K_MAIN), money._rows(inv1, money.K_MAIN)
        new_rows = [r for _, rows in plan for r in rows]
        if m1[:len(m0)] != m0 or len(m1) != len(m0) + len(new_rows):
            raise PropertyError('verify_failed')
        par = money._data(inv1.get(money.K_PARENTS))
        for r, (guid, pidx, item, slot) in zip(m1[len(m0):], new_rows):
            if (r[money.K_GUID], r[money.K_PARENT], r[money.K_ITEM] & M32, r[money.K_SLOT] & M32, r[money.K_QTY]) != \
                    (guid, pidx, item & M32, slot & M32, 1) or r.get(money.K_FLAG) is not False:
                raise PropertyError('verify_failed')
        byg = {r[money.K_GUID]: r for r in m1}
        for k, rows in plan:
            g = rows[0][0]
            if par[byg[g][money.K_PARENT]] not in byg or byg[par[byg[g][money.K_PARENT]]][money.K_ITEM] & M32 != PROPERTY_STORAGE:
                raise PropertyError('verify_failed')
            for guid, pidx, item, slot in rows[1:]:
                up = byg[par[pidx]]
                if slot == S_GARAGE:
                    if up[money.K_SLOT] & M32 not in (S_CONTAINER, CONTAINER_SECOND):
                        raise PropertyError('verify_failed')
                elif par[pidx] != g:
                    raise PropertyError('verify_failed')
        reg0, reg1 = money._data(inv0.get(money.K_ITEMS)), money._data(inv1.get(money.K_ITEMS))
        if reg1[:len(reg0)] != reg0 or sorted(x >> 4 for x in reg1 if x & 15 == 1) != list(range(len(m1))):
            raise PropertyError('verify_failed')
        if len(money._invs(old[i_inv])) != len(money._invs(secs2[i_inv])) or \
                money._invs(old[i_inv])[1:] != money._invs(secs2[i_inv])[1:]:
            raise PropertyError('verify_failed')
        if stat:
            st2 = money._stat_table(secs2[i_st])
            if st2[(money.G_INT32, PROPERTIES_OWNED, 0, money.STORY)][1] != stat[2]:
                raise PropertyError('verify_failed')
        r2 = read(out)
        own = {int(g['id'], 16) for g in r2['garages'] + r2['homes'] if g['owned']}
        if r2['state'] != 'ok' or not set(give) <= own:
            raise PropertyError('verify_failed')
    except PropertyError:
        raise
    except (money.SaveError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise PropertyError('verify_failed')
