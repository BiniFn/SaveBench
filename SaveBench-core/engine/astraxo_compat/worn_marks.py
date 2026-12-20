# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""The wardrobe's worn marks follow a look's clothes (Characters, Trial, 2026-12-16).

WHY
  The game marks a worn garment twice: as a kit of the outfit the character has on (PlayerAppearance), and with EquippedFlags
  true on its row in the character's wardrobe list (the inventory, list 4). A look that puts its clothes into the outfit worn
  (characters.py: _dress, _wear, his writer's 'outfit') changed only the first. Then the marks still said the old clothes: on 7
  saves read on 2026-12-16, 5 of 5 marks were in the outfit worn before a look and 0 of 5 after it, a state the game wrote in 9
  of 893 own looks. A player (Blaze, the owner's Discord, 2026-12-15) saw the partner change the whole outfit when armour went on
  from the weapon wheel, with Characters looks on. That the game dresses people again from these marks is a guess, not proved.
  Save Garage writes them the same way when it dresses a look (1.63.1 npcdress.py: "The worn marks follow, as equip.py writes
  them"); this module is ours.

WHAT IT WRITES (follow)
  Only rows of the character's wardrobe list whose item came off or went on with the edit, by the kits of the outfit worn
  before and after: a garment that came off loses its mark; one that went on gets it on its first row, and any other marked row
  at that slot loses it. A garment the character does not own has no row and gets none (another character's clothes mostly).
  Nothing else: not a garment worn in another way (a hat or glasses the game keeps outside the outfit), not a kit that is no
  garment of the wardrobe. The flags are written in the text as it is and read back (verify_failed otherwise).
"""
import hashlib
import json

from . import money
import featurelib as fl, jsonedit as je, player as P

WHO = ('lucia', 'jason')


def rows(t, who):
    """(its place among the inventories, [(item, slot, flag)] of the wardrobe list), or None when it is laid out another way."""
    try:
        invs = json.loads(t)[fl.CODE][fl.key(money.SEC_INV)][P.K_INVENTORIES]
        for nth, inv in enumerate(invs):
            if isinstance(inv, dict) and isinstance(inv.get(P.K_INVENTORY_ID), int) and inv[P.K_INVENTORY_ID] & fl.M32 == P.INVENTORY_ID[who]:
                w = inv[P.K_WARDROBE]
                its, sl, fg = (money._data(w.get(k)) for k in (money.K_ITEM, money.K_SLOT, money.K_FLAG))
                if len(its) == len(sl) == len(fg) and all(isinstance(f, bool) for f in fg):
                    return nth, [(i & fl.M32, s & fl.M32, f) for i, s, f in zip(its, sl, fg)]
                return None
    except (KeyError, ValueError, TypeError, AttributeError):
        return None
    return None


def plan(t, who, before, after):
    """{row: new flag} for the kits worn before and after ([kit hex] of the outfit worn), or {}."""
    got = rows(t, who)
    if got is None:
        return {}
    _, rs = got
    b, a = {int(k, 16) for k in before}, {int(k, 16) for k in after}
    off, on = b - a, a - b
    out = {}
    for n, (item, _, flag) in enumerate(rs):
        if item in off and flag:
            out[n] = False
    for item in on:
        first = next((n for n, (i, _, _) in enumerate(rs) if i == item), None)
        if first is None:
            continue
        slot = rs[first][1]
        for n, (i, s, f) in enumerate(rs):
            if s == slot and f and n != first and i not in a:
                out[n] = False
        if not rs[first][2]:
            out[first] = True
    return out


def follow(t, who, before, after):
    """The inventory text with the worn marks of `who` after the outfit worn went from `before` to `after` (module text)."""
    todo = plan(t, who, before, after)
    if not todo:
        return t
    nth, rs = rows(t, who)
    for n, flag in sorted(todo.items()):
        path = [fl.CODE, fl.key(money.SEC_INV), P.K_INVENTORIES, nth, P.K_WARDROBE, money.K_FLAG, n]
        if je.get(t, path) != (b'true' if rs[n][2] else b'false'):
            raise fl.FeatureError('verify_failed')
        t = je.put(t, path, b'true' if flag else b'false')
    got = rows(t, who)
    if got is None or [(i, s) for i, s, _ in got[1]] != [(i, s) for i, s, _ in rs] \
            or [f for _, _, f in got[1]] != [todo.get(n, f) for n, (_, _, f) in enumerate(rs)]:
        raise fl.FeatureError('verify_failed')
    return t


def kept(t, who):
    """The marks as they are, for the kept copy of the own look: {'sum' (of the wardrobe's items and slots), 'flags' ('0'/'1' each
    row)}, or None. "Back" with the copy puts exactly these back (put) while the wardrobe has the same rows: an exact way back,
    whatever the marks were (the editor's "wear it now" writes none)."""
    got = rows(t, who)
    if got is None:
        return None
    return {'sum': _sum(got[1]), 'flags': ''.join('1' if f else '0' for _, _, f in got[1])}


def _sum(rs):
    return hashlib.sha256(json.dumps([[i, s] for i, s, _ in rs]).encode()).hexdigest()[:16]


def kept_ok(x):
    return isinstance(x, dict) and set(x) == {'sum', 'flags'} and isinstance(x['sum'], str) and len(x['sum']) == 16 \
        and all(c in '0123456789abcdef' for c in x['sum']) and isinstance(x['flags'], str) and len(x['flags']) <= 20000 and set(x['flags']) <= {'0', '1'}


def put(t, who, k):
    """The inventory text with the kept marks back, where the wardrobe still has the same rows; else t."""
    got = rows(t, who)
    if got is None or not kept_ok(k) or _sum(got[1]) != k['sum'] or len(k['flags']) != len(got[1]):
        return t
    nth, rs = got
    for n, (_, _, f) in enumerate(rs):
        want = k['flags'][n] == '1'
        if want != f:
            path = [fl.CODE, fl.key(money.SEC_INV), P.K_INVENTORIES, nth, P.K_WARDROBE, money.K_FLAG, n]
            t = je.put(t, path, b'true' if want else b'false')
    new = rows(t, who)
    if new is None or [x[:2] for x in new[1]] != [x[:2] for x in rs] or ''.join('1' if f else '0' for _, _, f in new[1]) != k['flags']:
        raise fl.FeatureError('verify_failed')
    return t
