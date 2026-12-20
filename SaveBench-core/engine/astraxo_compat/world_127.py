# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-12. This is a modified version, not the official Save Garage; NotHGM does not
# make, check or support it. See NOTICE.md.
"""World guards and repairs of 1.2.7 (Trial; the owner: "copy/port everything useful", "our tool has to be more advanced
than his"). Read by money.scan (what a bulk add leaves out) and by save_doctor (what it finds and fixes). Facts and rules
from Save Garage 1.58.0 to 1.63.1 (storyblock.py, collectibles2.py KENTON'S MISSIONS, invslots.py); the code is ours
apart from the small ports named below.

1. GEAR UP (Save Garage 1.58.0 storyblock.py, Discord report): Gear Up (Chapter 1, Jason's third mission, record
   0x5cb7db5c) asks Jason to "Purchase a longarm" at Chuck's Tackle & Shot. With every longarm owned the shop has nothing
   to sell and the story stops. GEARUP_GUNS are the gun shop's 32 longarms (shotguns, rifles, snipers, machine guns,
   launchers). While the save has no Gear Up record, bulk adds leave them out for Jason (money.unlock_items marks the rows
   'held'); a gun picked one by one is still added. Checked on the 385 distinct saves of the owner's PC (read only,
   2026-12-16): 15 have no Gear Up record; 14 of them hold no longarm for Jason, one carries two (bought in the mission,
   the mission not yet recorded: a carried gun is never taken out). Save Doctor's way out takes out the STORED ones
   (Locations 0) with every row under them, as Save Garage's items.remove_guns; a carried one stays.
2. SHOP STEPS (Save Garage 1.61.0, storyblock.py SHOP_STEPS, one Discord report): Afternoon Delight (Chapter 2, record
   0xf7fabd00) and Watch It (Chapter 4, 0xd39f75a7) send the player to a clothes shop. Which clothes those shops sell is
   not known, so nothing is left out: the page only warns before a bulk clothing add while one of them is not done.
3. KENTON'S TREASURES (Save Garage 1.60.0 collectibles2.py KENTON'S MISSIONS and 'kenton_back'; tested on an Xbox by a
   player, GitHub #215): treasures marked found before Treasure Hunter - Rivals and Maritime Disputes never spawn at their
   wrecks and his strand waits for ever. This editor's "All collectibles" marked them up to 1.2.3. The undo puts every
   treasure and N.S. del Ocio pickup a bulk edit marked (timestamp 1 or below, a timestamp 20+ entries share, or 20 found
   treasures within 150 s) back to all zero, lowers the Kenton sets counter to what the items still found give (never
   up), and the line follows. Offered only while one of his two missions is not done. 37 saves on the PC have the shape.
4. UNUSED BANK ROWS (Save Garage 1.57.1 invslots.py, Discord): saves passed around with a $1,000,000,000 bank hold
   hundreds of money rows after the first under BuckMe's own boxes. The game spends only a box's first row, so BuckMe
   shows money that can not be spent, and every row takes an inventory slot. 93 inventories on the PC hold 666 such
   rows. The cleanup sets the bank to what can be spent (bank.write: stats and ledger in step) and takes the rows out.
   What shops can spend does not change. Offered only without extra 85,000 stacks and Family Savings boxes under the bank.
5. KITS ON ONE GUN (Save Garage 1.57.0 items.py GAME_KITS): "Unlock all variants" leaves a gun at most kit_max kits.
6. INVENTORY SLOTS: rows per character and kind, against the most a save is known to load (5,832, app.ITEMS_MAX)."""
import json

from . import money as M

M32 = 0xffffffff
ITEMS_KNOWN = 5832            # app.ITEMS_MAX: the most Items a save is known to load (the owner's super save)

# ---------------------------------------------------------------- 1. and 2.: what a story mission still needs
GEARUP_RECORD = 0x5cb7db5c
GEARUP_GUNS = frozenset((     # Save Garage storyblock.GEARUP_GUNS (1.58.0): the gun shop's longarms
    0x01b42dd9, 0x13a8dc79, 0x1cdd313e, 0x1fef3cbd, 0x218cbd7d, 0x298d4e30, 0x2e40179c, 0x2f824957, 0x3a7f4de1,
    0x3db03763, 0x5694b416, 0x5dd5e66d, 0x62315124, 0x6ee185ac, 0x7115d13a, 0x73c0e6bd, 0x77080f3e, 0x8a47693c,
    0x9a605b86, 0xa4c51aae, 0xacbf3e81, 0xb371b958, 0xc4e9d4ed, 0xcf339c0d, 0xd1882243, 0xd20c3144, 0xdd26fa33,
    0xe685e32f, 0xf238661c, 0xf2fb85f4, 0xf6a49c8c, 0xf6f083a9))
SHOP_STEPS = (('afternoondelight', 'Afternoon Delight', 2, 0xf7fabd00), ('watchit', 'Watch It', 4, 0xd39f75a7))


def done_ids(ents, secs):
    """The save's completion record ids, or None when they can not be read (save_doctor's own reading)."""
    try:
        from . import save_doctor as sd# here: save_doctor imports money, money imports this module lazily
    except ImportError:
        return None
    return sd._done_ids(ents, secs)


def story_hold(ents, secs):
    """{'known': records read, 'gearup': True while Gear Up is not recorded (also when the records can not be read: the
    longarms stay out of bulk adds), 'shopSteps': [{'id', 'title', 'chapter'}] of the clothes-shop missions not done}."""
    done = done_ids(ents, secs)
    return {'known': done is not None, 'gearup': done is None or GEARUP_RECORD not in done,
            'shopSteps': [] if done is None else [{'id': k, 'title': t, 'chapter': c} for k, t, c, h in SHOP_STEPS
                                                  if h not in done]}


def gearup_guns(inv):
    """(stored, carried) of Jason's inventory `inv` (parsed): stored [(row in the weapons list, item)] of his Gear Up
    longarms with Locations 0 (in storage), carried [item] of those he carries."""
    wl = inv.get(M.K_WEAP_LIST) or {}
    items = [x & M32 for x in M._data(wl.get(M.K_ITEM))]
    locs = M._data(wl.get(M.K_WEAP_LOC))
    if len(locs) != len(items):
        raise M.SaveError('layout_changed')
    stored = [(r, it) for r, it in enumerate(items) if it in GEARUP_GUNS and locs[r] == 0]
    carried = sorted({it for r, it in enumerate(items) if it in GEARUP_GUNS and locs[r] != 0})
    return stored, carried


def subtree(inv, start):
    """{list key: set of rows}: the rows `start` ({list key: rows}) and every row under them, any depth."""
    parents = M._data(inv.get(M.K_PARENTS))
    pidx = {}
    for i, g in enumerate(parents):
        pidx.setdefault(g, []).append(i)
    kids = {}
    for lk in M.LISTS:
        for r, p in enumerate(M._data((inv.get(lk) or {}).get(M.K_PARENT))):
            kids.setdefault(p, []).append((lk, r))
    out, todo = {}, [(lk, r) for lk, rows in start.items() for r in rows]
    while todo:
        lk, r = todo.pop()
        if r in out.setdefault(lk, set()):
            continue
        out[lk].add(r)
        g = M._data(inv[lk].get(M.K_GUID))[r]
        for i in pidx.get(g, ()):
            todo += kids.get(i, [])
    return out


# ---------------------------------------------------------------- kits on one gun
# Save Garage items.py (1.57.0, WHAT ONE GUN HOLDS / MORE VERSIONS ON SOME GUNS; a game crash after "Add all" in a
# category, Discord): the game itself writes at most 3 kits (versions) on one gun, more only on these guns, the most it
# was seen writing on each. "Unlock all variants" stops there (a finish picked by hand is still added, with a note).
GAME_MAX_KITS = 3
GAME_KITS = {0x298d4e30: 8, 0x63701876: 6, 0x241c85a2: 6, 0x5875b5dc: 5, 0x5dd5e66d: 5,
             0x362c337e: 4, 0xb0942fb7: 4, 0x13a8dc79: 4, 0xf238661c: 4, 0x817f229b: 4}


def kit_max(h):
    """The most kits (the stock version and finishes) gun h may hold after a bulk add."""
    return max(GAME_MAX_KITS, GAME_KITS.get(h & M32, 0))


# ---------------------------------------------------------------- 3. Kenton's treasures
KENTON_BURST, KENTON_BURST_S = 20, 150          # Save Garage collectibles2 (1.60.0)
KENTON_MISSIONS = (('rival', 0x8286bde8, 'Treasure Hunter - Rivals'), ('plane', 0x8acced29, 'Maritime Disputes'))


def _kenton_swept(c2, tabs, stamps):
    """Save Garage 1.60.0 collectibles2._kenton_swept: [(table, key)] a bulk edit marked found."""
    tre = {k: c2._entry(tabs, 'U', tabs['U']['pos'][k][0]) for k in c2.KENTON_TREASURES if k in tabs['U']['pos']}
    times = [e[0] for e in tre.values() if e[1] in (c2.DONE, c2.RETURNED)]
    out = []
    for k, e in tre.items():
        if e[1] in (c2.DONE, c2.RETURNED) and (e[0] <= 1 or stamps.get(e[0], 0) >= c2.SWEEP_MIN
                                               or sum(1 for t in times if abs(t - e[0]) <= KENTON_BURST_S) >= KENTON_BURST):
            out.append(('U', k))
    for k in c2.DOUBLOONS_OCIO:
        ps = tabs['I']['pos'].get(k)
        e = c2._entry(tabs, 'I', ps[0]) if ps else None
        if e and e[1] == c2.DONE and (e[0] <= 1 or stamps.get(e[0], 0) >= c2.SWEEP_MIN):
            out.append(('I', k))
    return out


def _kenton_backed(c2, tabs, reset):
    """Save Garage 1.60.0 collectibles2._kenton_backed: the sets the items still found give once `reset` is all zero
    (the N.S. del Ocio set when its pickups hold 10 doubloons, one set per 6 treasures)."""
    gone = set(reset)
    dbl = sum(c2._entry(tabs, 'I', tabs['I']['pos'][k][0])[2] for k in c2.DOUBLOONS_OCIO
              if k in tabs['I']['pos'] and ('I', k) not in gone and c2._entry(tabs, 'I', tabs['I']['pos'][k][0])[1] == c2.DONE)
    tre = sum(1 for k in c2.KENTON_TREASURES if k in tabs['U']['pos'] and ('U', k) not in gone
              and c2._entry(tabs, 'U', tabs['U']['pos'][k][0])[1] in (c2.DONE, c2.RETURNED))
    return (1 if dbl >= 10 else 0) + tre // 6


def kenton(b):
    """None, or what the undo would do: {'treasures', 'ocio' (entries put back), 'counter': [now, after], 'waitingFor':
    [mission titles not done]}. Only while one of Kenton's two missions is not recorded (records that can not be read:
    nothing is offered)."""
    import collectibles2 as c2, featurelib as fl
    try:
        s = fl.Save(b)
        ents, secs, *_ = M._load(b)
        done = done_ids(ents, secs)
        if done is None:
            return None
        waiting = [t for _, h, t in KENTON_MISSIONS if h not in done]
        if not waiting:
            return None
        tabs = c2._tables(s.text(c2.SEC))
        reset = _kenton_swept(c2, tabs, c2._stamps(tabs))
        if not reset:
            return None
        st = fl.Stats(s.text(fl.STATS))
        cur = st.value(*c2.KENTON_SETS)
    except (fl.FeatureError, M.SaveError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None
    new = None if cur is None else min(cur, _kenton_backed(c2, tabs, reset))
    return {'treasures': sum(1 for t, _ in reset if t == 'U'), 'ocio': sum(1 for t, _ in reset if t == 'I'),
            'counter': [cur, new], 'waitingFor': waiting, 'reset': reset}


def kenton_back(b):
    """The undo (3. above) -> (new bytes, log entry). Changes only the collectibles section and the stats section (the
    counter, its line and the 100% overall figure, as Save Garage's repair), checked: every reset entry reads all zero,
    every other entry of both tables and every other section as before. M.SaveError('verify_failed') otherwise."""
    import checklist, collectibles2 as c2, featurelib as fl
    plan = kenton(b)
    if plan is None:
        return b, None
    s = fl.Save(b)
    t = s.text(c2.SEC)
    tabs = c2._tables(t)
    edits = {}
    for name, k in plan['reset']:
        c2._reset(tabs, name, tabs[name]['pos'][k][0], edits)
    s.set_text(c2.SEC, c2._write(t, tabs, edits))
    st = fl.Stats(s.text(fl.STATS))
    cur, new = plan['counter']
    if cur is not None and new is not None:
        if new != cur and not st.set(c2.KENTON_SETS[0], c2.KENTON_SETS[1], new, 'Kenton sets completed'):
            raise M.SaveError('verify_failed')
        if not st.set(c2.TP, 'soldkentontreasures', fl.pct32(min(new, 5), 5), 'Kenton sets, part of 100% completion'):
            raise M.SaveError('verify_failed')
        if checklist.refresh_overall(st) is None:
            raise M.SaveError('verify_failed')
        txt, _ = st.apply()
        s.set_text(fl.STATS, txt)
    out = s.build()
    # the check: both tables entry by entry, every other section byte for byte
    s0, s1 = fl.Save(b), fl.Save(out)
    if len(s0.secs) != len(s1.secs):
        raise M.SaveError('verify_failed')
    keep = {s0.index(c2.SEC), s0.index(fl.STATS)}
    if any(x != y for i, (x, y) in enumerate(zip(s0.secs, s1.secs)) if i not in keep):
        raise M.SaveError('verify_failed')
    t1 = c2._tables(s1.text(c2.SEC))
    gone = {(name, tabs[name]['pos'][k][0]) for name, k in plan['reset']}
    for name in ('U', 'I'):
        for i in range(len(tabs[name]['cols'][c2.K_KEYS][1])):
            a, z = c2._entry(tabs, name, i), c2._entry(t1, name, i)
            if (name, i) in gone:
                if any(z):
                    raise M.SaveError('verify_failed')
            elif a != z:
                raise M.SaveError('verify_failed')
        if tabs[name]['cols'][c2.K_KEYS][1] != t1[name]['cols'][c2.K_KEYS][1]:
            raise M.SaveError('verify_failed')
    if cur is not None and new is not None and fl.Stats(s1.text(fl.STATS)).value(*c2.KENTON_SETS) != new:
        raise M.SaveError('verify_failed')
    return out, {'treasures': plan['treasures'], 'ocio': plan['ocio'], 'counter': plan['counter']}


# ---------------------------------------------------------------- 4. unused bank rows
def bankrows(b):
    """{nth: {'rows': [main-list rows], 'shown': what BuckMe shows now, 'after': what it shows after (what shops can
    spend, unchanged), 'items': Items now}} of the inventories whose bank holds money rows the game never uses."""
    from . import money as sgm
    out = {}
    try:
        ents, secs, *_ = sgm._load(b)
        txt = secs[sgm._sec(ents, sgm.SEC_INV)]
        n_inv = len(M._invs(txt))
    except (M.SaveError, sgm.SaveError, ValueError, KeyError, TypeError, IndexError):
        return out
    own = {box for box, _, _ in sgm.CHECKING_BOXES} - {sgm.STACK_BOX}
    for nth in range(min(2, n_inv)):
        try:
            v = sgm._inventory(txt, nth)
            boxes = sgm._account(v, 'bank') if v['qty'] else None
        except (sgm.SaveError, ValueError, KeyError, TypeError, IndexError):
            continue
        if not boxes or any(x['foreign'] for x in boxes):
            continue
        if any(x['box'] == sgm.STACK_BOX and len(x['rows']) > 1 for x in boxes):
            continue                              # extra 85,000 stacks: the Money page's own fix handles those
        rows = [r for x in boxes if x['box'] in own for r in x['rows'][1:]]
        if not rows or any(sgm._children(v, r) for r in rows):
            continue
        shown = sum(x['qty'] for x in boxes)
        out[nth] = {'rows': rows, 'shown': shown, 'after': shown - sum(v['qty'][r] for r in rows),
                    'items': v['items_n']}
    return out


def bankrows_apply(b, nths):
    """Take the unused bank rows of the inventories `nths` out (4. above) -> (new bytes, [log entries]). Checked: BuckMe
    shows what shops could spend before, what shops can spend is the same, every other row of the inventories and every
    other section is as before (bank.write's own checks, then the rows' removal), and Items went down by the rows."""
    from . import bank
    from . import money as sgm
    log = []
    for nth in sorted(set(nths)):
        plan = bankrows(b).get(nth)
        if plan is None:
            continue
        before = bank._read(b)
        it = next((x for x in before if x['kind'] == 'bank' and x['inv'] == nth), None)
        if it is None or it['value'] != plan['shown']:
            raise M.SaveError('stale_item')
        spend = it['spend']
        if plan['after'] != spend:                # the first rows are what shops spend: the rest is the plan's money
            raise M.SaveError('layout_changed')
        ents0, secs0, *_ = M._load(b)
        n0 = len(M._data(M._invs(secs0[M._sec(ents0, M.SEC_INV)])[nth].get(M.K_ITEMS)))
        # the rows go with their money (it could never be spent); the money stats and the ledger as a bank edit to that
        # amount sets them (bank._figures), every other row and section as it was
        s = bank._Save(b)
        flog = []
        bank._figures(s, nth, plan['shown'], spend, spend, spend, flog)
        s.secs[s.i_inv] = sgm._remove_rows(s.secs[s.i_inv], nth, plan['rows'])
        new = s.done()
        e2, s2, *_ = M._load(new)
        keep = {s.i_inv, s.i_stat, M._sec(ents0, M.SEC_LEDGER)}
        if len(s2) != len(secs0) or any(x != y for i, (x, y) in enumerate(zip(secs0, s2)) if i not in keep):
            raise M.SaveError('verify_failed')
        if bank._others(b) != bank._others(new):
            raise M.SaveError('verify_failed')
        after = next((x for x in bank._read(new) if x['kind'] == 'bank' and x['inv'] == nth), None)
        n1 = len(M._data(M._invs(s2[M._sec(e2, M.SEC_INV)])[nth].get(M.K_ITEMS)))
        if after is None or after['value'] != spend or after['spend'] != spend or n1 != n0 - len(plan['rows']) \
                or bankrows(new).get(nth):
            raise M.SaveError('verify_failed')
        log.append({'inv': nth, 'rows': len(plan['rows']), 'shownFrom': plan['shown'], 'shownTo': spend, 'itemsFrom': n0,
                    'itemsTo': n1})
        b = new
    return b, log


# ---------------------------------------------------------------- 5. inventory slots
GROUPS = ('clothing', 'looks', 'weapons', 'vehicles', 'money', 'other')


def slots(b):
    """[{'who': 0|1, 'items': Items entries, 'known': ITEMS_KNOWN, 'left': known - items, 'groups': {group: rows}}] for
    Lucia and Jason (read only). Rows are sorted by what they hang under: the wardrobe list's garments (clothing), the
    wardrobe root's other rows (looks: hair, make-up, tattoos, piercings), the weapon container, the vehicle list and the
    rows under its cars, BuckMe and the wallet (money), and the rest."""
    from . import money as sgm
    ents, secs, *_ = M._load(b)
    invs = M._invs(secs[M._sec(ents, M.SEC_INV)])
    out = []
    money_roots = {sgm.ACCOUNTS[k][0] for k in ('bank', 'savings')} | {M.joaat('wallet'), sgm.PENDING_ACCOUNT}
    for nth in (0, 1):
        if nth >= len(invs):
            continue
        inv = invs[nth]
        n = dict.fromkeys(GROUPS, 0)
        main = M._rows(inv, M.K_MAIN)
        ward = M._wardrobe_root(inv)
        weap = M._weapon_container(inv)
        roots = {'looks': {M.K_MAIN: {r for r, x in enumerate(main) if x[M.K_GUID] == ward}},
                 'weapons': {M.K_MAIN: {r for r, x in enumerate(main) if x[M.K_GUID] == weap}},
                 'money': {M.K_MAIN: {r for r, x in enumerate(main) if x[M.K_ITEM] & M32 in money_roots}},
                 'vehicles': {M.K_CAR_LIST: set(range(len(M._data((inv.get(M.K_CAR_LIST) or {}).get(M.K_GUID)))))}}
        taken = set()
        for g in ('vehicles', 'weapons', 'money', 'looks'):
            for lk, rows in subtree(inv, roots[g]).items():
                for r in rows:
                    if (lk, r) in taken:
                        continue
                    taken.add((lk, r))
                    n['clothing' if lk == M.K_WARD_LIST else g] += 1
        total = 0
        for lk in M.LISTS:
            k = len(M._data((inv.get(lk) or {}).get(M.K_GUID)))
            total += k
            n['other'] += sum(1 for r in range(k) if (lk, r) not in taken)
        items = len(M._data(inv.get(M.K_ITEMS)))
        out.append({'who': nth, 'items': items, 'rows': total, 'known': ITEMS_KNOWN, 'left': ITEMS_KNOWN - items,
                    'groups': n})
    return out
