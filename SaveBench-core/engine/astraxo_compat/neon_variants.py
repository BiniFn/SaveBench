# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# Weapon-variant unlock state from Save Garage.
"""Weapon variants shown in game (Trial, 2026-12-04): a weapon variant (one of the 130 named finishes in
engine/neon/weapons.json: edition, character, reward and shop kits) that a character owns is listed by the game under
Progress > Weapons > Variants and can be equipped only when its state in the save's unlock lists is 15.

Found by Save Garage (GPL-3.0, NotHGM, engine/weaponunlocks.py; PS5-confirmed by Necrul on Discord: state 0 -> 15 made
two added variants equippable). Checked here on 117 distinct saves on the owner's PC (2026-12-04): an owned variant is
at 15 1,932 times; at 0 only in 19 edited saves (705 times); a variant nobody owns is at 15 only 5 times. The owner's
"The End of the Road" save has exactly 37 owned variants at 0: the 37 the game showed as missing.
Our own code; only those facts were taken.

The unlock lists: CodeSaveBlocks sections holding UnlockItemHashArray ($0xc17a88eb, int_array) and
UnlockItemPackedDataArray ($0xd681b464, char_array, one state per id). Each id is in at most one list.
apply(): every owned variant whose state lacks a bit of 15 gets state | 15 (higher bits stay). Nothing is added or
moved: a variant in no list is left alone (the game decides where an id goes) and only counted as 'unlisted'.
Checked before it is returned: every other section keeps its bytes, the changed sections parse to the old ones with
exactly those states changed, and reading the result finds nothing left to raise.

Clothes (0.6.5): an owned garment whose id is listed at state 0 is hidden in the wardrobe too. Save Garage's pull request
#100 (Flailes, merged 3 Dec 2026): a player's 13 watches with a wardrobe row at state 0 did not show on a PS5 and did
after 0 -> 15 (the game then wrote 14, its "seen" state); the game itself writes 0 -> 15 when it hands out a garment
(the basketball reward); a game-written save never has an owned garment listed at 0; a PS5 kept 138 garments raised
0 -> 15. So apply() also raises every owned garment listed at exactly 0 to 15. Other states (1, 2, 14, 30, 31 ...) and
unlisted garments are left alone. Owned = a row under the character's wardrobe root (neon_goldcamo.owned_clothes);
garment = one this editor's wardrobe offers (neon_outfits.garment_catalog), never a piercing, a phone item or one of
the game's default pieces (SKIP_SLOTS).
Old saves edited before clothes_shown (2026-12-04) are where this matters: their added clothes stayed at 0.

0.7.4 (the owner, 2026-12-07: "unlock all variants ... even save doctor is not checking it"): an owned variant in NO
list stays locked too. The owner's "The End of the Road" save owned all 130 variants, but 26 of them (all "shop featured"
finishes, e.g. Sand Storm ES9) were in neither list, so the game kept them locked. A save of the same game that had
them (sessions up to 2026-12-06 00:39 on the owner's PC) lists 25 of them at 15, each always in the same one of the two
lists, among the other ids in the game's own order. So apply() now also adds an owned, unlisted variant to the end of
that list with state 15, as the game does when it hands one out (LIST_FOR; an id never seen listed goes by bit 15 of
its id, the rule 97% of the 3,202 listed ids follow). Trial until the owner sees them in game."""
import json

from . import money
from . import neon_weapons as nw

M32 = 0xffffffff
OWNED = 15
CODE = '$0x7a47cb05'
K_IDS, K_STATES = '$0xc17a88eb', '$0xd681b464'
P_IDS = b'"%s":{"$content":"int_array","$data":[' % K_IDS.encode()
P_STATES = b'"%s":{"$content":"char_array","$data":[' % K_STATES.encode()
# Never raised: joaat('slotid_wardrobe_piercing'), joaat('slotid_wardrobe_phone'), and slot 20f5cbcb, whose 2 pieces a
# character (28b9713f, f31883a7) are owned at state 0 in 314 of the 330 saves on the owner's PC, game-written ones too:
# the game's own default pieces, kept at 0 (Save Garage's item catalogue does not list them as clothing).
SKIP_SLOTS = frozenset((0x5f8d7725, 0x6e6ba5fe, 0x20f5cbcb))


# 0.7.4: the list each "shop featured" variant is in when the game lists it (read from a save that has them)
L_A, L_B = 0x6df5d2cf, 0x7f587594
LIST_FOR = {
    0x026f10c5: L_A, 0x0616263a: L_A, 0x0a9f3c6b: L_A, 0x1cdb2cbb: L_A, 0x1fff4d15: L_A, 0x20f85842: L_A,
    0x4c727943: L_A, 0x53371ed1: L_A, 0x5f754aa1: L_A, 0xd93f5080: L_A, 0xdae3171d: L_A, 0xe7a27cdf: L_A,
    0xfc3c459d: L_A, 0xfe7650ac: L_A,
    0x0094be96: L_B, 0x0369e5c7: L_B, 0x3761eb13: L_B, 0x3a6bbcfc: L_B, 0x4024a027: L_B, 0x64c5a615: L_B,
    0x6980d289: L_B, 0x6dbbea37: L_B, 0x7334a196: L_B, 0x80cdcb78: L_B, 0x8be3aa44: L_B,
}


def list_for(k):
    """The unlock list (its block hash) an unlisted variant k goes into."""
    return LIST_FOR.get(k) or (L_B if (k >> 15) & 1 else L_A)


class VariantError(money.SaveError):
    pass


def _isint(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _span(t, pat):
    """(start, end) of the inside of the one "$data":[ ... ] after pat in section t (a flat list of numbers)."""
    if t.count(pat) != 1:
        raise VariantError('layout')
    a = t.index(pat) + len(pat)
    z = t.index(b']', a)
    return a, z


def _lists(ents, secs):
    """{id: (section index, position, state)} over every unlock list. Raises VariantError('layout')."""
    found = {}
    for n, (e, t) in enumerate(zip(ents, secs)):
        has = (b'"%s"' % K_IDS.encode()) in t, (b'"%s"' % K_STATES.encode()) in t
        if not any(has):
            continue
        if not all(has):
            raise VariantError('layout')
        try:
            blk = json.loads(t)[CODE]['$0x%08x' % e[0]]
            ids, st = blk[K_IDS], blk[K_STATES]
        except (ValueError, KeyError, TypeError):
            raise VariantError('layout')
        if not (isinstance(ids, dict) and isinstance(st, dict)):
            raise VariantError('layout')
        if '$data' not in ids and '$data' not in st:             # an empty list is written with no "$data"
            continue
        ids, st = ids.get('$data'), st.get('$data')
        if not isinstance(ids, list) or not isinstance(st, list) or len(ids) != len(st):
            raise VariantError('layout')
        if not ids:
            continue
        # the text spans must hold exactly these numbers, so a state can be rewritten in place
        a, z = _span(t, P_STATES)
        toks = t[a:z].split(b',')
        if len(toks) != len(st):
            raise VariantError('layout')
        for i, (k, s) in enumerate(zip(ids, st)):
            if not (_isint(k) and _isint(s) and 0 <= s <= 255) or toks[i] != b'%d' % s:
                raise VariantError('layout')
            u = k & M32
            if u in found:
                raise VariantError('layout')
            found[u] = (n, i, s)
    return found


def _owned(b):
    """{variant kit: [character numbers that own it]}: a kit row of it under any gun of Lucia (0) or Jason (1)."""
    fins = set(nw.catalog()['fin_all'])
    out = {}
    for nth in (0, 1):
        try:
            _, secs, _, _, _, i = nw._inventory_txt(b)
            st = nw._Inv(secs[i], nth, strict=False)
            guns = st.guns()
        except (money.SaveError, ValueError, KeyError, IndexError, TypeError):
            continue
        for g in guns:
            for k in g['kits']:
                if k['item'] in fins:
                    out.setdefault(k['item'], [])
                    if nth not in out[k['item']]:
                        out[k['item']].append(nth)
    return out


_GARMENTS = []


def _garments():
    """The clothes this editor's wardrobe offers (both characters), less piercings and phone items (SKIP_SLOTS)."""
    if not _GARMENTS:
        from . import neon_outfits as no
        _GARMENTS.append(frozenset(g['item'] for nth in (0, 1) for g in no.garment_catalog(nth)
                                   if g['slot'] not in SKIP_SLOTS))
    return _GARMENTS[0]


def _owned_garments(b):
    """{garment: [character numbers that own it]}: a row of it under a character's wardrobe root (_garments only)."""
    from . import neon_goldcamo
    want, out = _garments(), {}
    for nth, items in sorted(neon_goldcamo.owned_clothes(b).items()):
        for k in sorted(items & want):
            out.setdefault(k, []).append(nth)
    return out


def _list_secs(ents, secs):
    """{block hash: section index} of the unlock lists that hold numbers (their "$data" spans can take more)."""
    out = {}
    for n, (e, t) in enumerate(zip(ents, secs)):
        if t.count(P_IDS) == 1 and t.count(P_STATES) == 1:
            out[e[0] & M32] = n
    return out


def _plan(b, clothes=True):
    """(loaded save, owned variants, {id: (section, position, old, new)} to raise, [unlisted variants that can not be
    added], owned garments, {id: section} to add at 15 (0.7.4))."""
    ents, secs, gaps, head, tail = money._load(b)
    have = _owned(b)
    wear = _owned_garments(b) if clothes else {}
    found = _lists(ents, secs) if have or wear else {}
    where = _list_secs(ents, secs) if have else {}
    todo, unlisted, adds = {}, [], {}
    for k in sorted(have):
        if k not in found:
            n = where.get(list_for(k))
            if n is None:
                unlisted.append(k)
            else:
                adds[k] = n
            continue
        n, pos, old = found[k]
        if old | OWNED != old:
            todo[k] = (n, pos, old, old | OWNED)
    for k in sorted(wear):                      # 0.6.5: an owned garment listed at exactly 0 -> 15 (Save Garage #100)
        if k not in have and k in found and found[k][2] == 0:
            n, pos, _ = found[k]
            todo[k] = (n, pos, 0, OWNED)
    return (ents, secs, gaps, head, tail), have, todo, unlisted, wear, adds


def read(b):
    """{'state': 'hidden' (owned variants or clothes the game hides) | 'shown' (none hidden) | 'none' (no variant owned,
    no garment hidden) | 'layout', 'owned': owned variants, 'hidden': hidden variants, 'unlisted': n, 'ids': [hex of the
    hidden variants], 'clothes': hidden garments (0.6.5), 'clothesIds': [hex of them]}"""
    try:
        _, have, todo, unlisted, _, adds = _plan(b)
    except money.SaveError:
        return {'state': 'layout', 'owned': 0, 'hidden': 0, 'unlisted': 0, 'ids': [], 'clothes': 0, 'clothesIds': [],
                'missing': 0}
    var = sorted([k for k in todo if k in have] + list(adds))
    cl = [k for k in todo if k not in have]
    st = 'hidden' if todo or adds else 'none' if not have else 'shown'
    return {'state': st, 'owned': len(have), 'hidden': len(var), 'unlisted': len(unlisted), 'missing': len(adds),
            'ids': ['%08x' % k for k in var], 'clothes': len(cl), 'clothesIds': ['%08x' % k for k in cl]}


def variants_hidden(b):
    """0.7.4, Save Doctor: (owned variants the game hides: state below 15 or in no list, [their ids]); (0, []) when the
    save has none or a layout this does not read."""
    try:
        _, have, todo, _, _, adds = _plan(b, clothes=False)
    except (money.SaveError, ValueError, KeyError, IndexError, TypeError):
        return 0, []
    ids = sorted([k for k in todo if k in have] + list(adds))
    return len(ids), ids


def _append(t, pat, value):
    """Section t with value added at the end of the "$data" list after pat."""
    a, z = _span(t, pat)
    add = b'%d' % value
    return t[:z] + (b',' + add if z > a else add) + t[z:]


def apply(b, clothes=True):
    """b -> (new bytes, log). clothes=False (Save Doctor's variant fix): weapon variants only.
    Raises VariantError('layout' | 'verify_failed'), writing nothing."""
    (ents, secs, gaps, head, tail), have, todo, unlisted, wear, adds = _plan(b, clothes)
    if not todo and not adds:
        return b, []
    old = list(secs)
    per = {}
    for k, (n, pos, o, new) in todo.items():
        per.setdefault(n, []).append((pos, o, new))
    for n, edits in per.items():
        t = secs[n]
        a, z = _span(t, P_STATES)
        toks = t[a:z].split(b',')
        for pos, o, new in edits:
            if toks[pos] != b'%d' % o:
                raise VariantError('verify_failed')
            toks[pos] = b'%d' % new
        secs[n] = t[:a] + b','.join(toks) + t[z:]
    app = {}
    for k, n in sorted(adds.items()):           # 0.7.4: an owned variant in no list: added at the end, state 15
        secs[n] = _append(_append(secs[n], P_IDS, k), P_STATES, OWNED)
        app.setdefault(n, []).append(k)
    out = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    _verify(old, ents, out, per, todo, app, clothes)
    log = [{'what': 'variants', 'id': '%08x' % k, 'from': o, 'to': new, 'who': have.get(k) or wear.get(k),
            'kind': 'variant' if k in have else 'garment'} for k, (_, _, o, new) in sorted(todo.items())]
    log += [{'what': 'variants', 'id': '%08x' % k, 'from': None, 'to': OWNED, 'who': have.get(k), 'kind': 'variant',
             'added': True} for k in sorted(adds)]
    return out, log


def _verify(old, ents, out, per, todo, app=None, clothes=True):
    try:
        ents2, secs2, _, _, _ = money._load(out)
        if [e[0] for e in ents2] != [e[0] for e in ents] or len(secs2) != len(old):
            raise VariantError('verify_failed')
        app = app or {}
        for i, (a, c) in enumerate(zip(old, secs2)):
            if i not in per and i not in app and a != c:
                raise VariantError('verify_failed')
        for n in set(per) | set(app):
            exp = json.loads(old[n])
            blk = exp[CODE]['$0x%08x' % ents[n][0]]
            data = blk[K_STATES]['$data']
            for pos, o, new in per.get(n, ()):
                data[pos] = new
            for k in app.get(n, ()):
                blk[K_IDS]['$data'].append(k)
                data.append(OWNED)
            if json.loads(secs2[n]) != exp:
                raise VariantError('verify_failed')
        _, _, todo2, _, _, adds2 = _plan(out, clothes)
        if todo2 or adds2:
            raise VariantError('verify_failed')
    except VariantError:
        raise
    except (money.SaveError, ValueError, KeyError, IndexError, TypeError):
        raise VariantError('verify_failed')
