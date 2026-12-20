# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# Weapon-finish unlock notes from Save Garage.
"""Gold plating + camo unlocked (Trial, 2026-12-04), and clothes the editor adds shown in game (Trial).

Research (Desktop\\Astra XO\\research\\goldcamo-2026-12-04\\FINDINGS.md; read only, 276 saves on the owner's PC):
  - Gold: 3 unlock-list ids are 15 in every save whose shooting-range gold medals are all 42 (9 saves), 0 in the save
    with 4 golds and 0 in all 266 others: 0b405a7c, f80a9e94, 1d4dfe97. No gold part row is in any save, so this
    unlocks them the way the 42 golds do. The medals themselves (and the trophy "The Shootist" they give) are NOT touched.
  - Camo: 3 of the 43 camo parts (slot 06ff21b4) have unlock-list ids: 60b03d92, 36122a02, 4c6fb916 (0, 1, 14 and 15
    seen). The other 40 are only part rows on guns (the Weapons tab gives parts).
  - Clothes: a garment the editor adds kept its unlock-list state; where the id has one below 15 (0 or 1 seen), the game
    may not show the piece (Save Garage's note; the same fix as engine/neon_variants.py, PS5-confirmed there for
    variants). clothes_shown() raises the pieces a patch added to state | 15. Owned clothes the game gave: 31,853 with
    no entry, 2,928 at 15, 860 at 14, 828 at 0 (60 saves).
What each gold/camo id unlocks in game is unproven: Trial until the owner's PS5 test.

The unlock lists are read and written as in engine/neon_variants.py (its _lists, _span, P_STATES, CODE, K_STATES):
set_owned() raises every listed id of a set to state | 15 (higher bits stay); nothing is added or moved, an id in no
list is left alone ('unlisted'). Checked before it is returned: every other section keeps its bytes, the changed
sections parse to the old ones with exactly those states changed, and reading the result finds nothing left to raise.
Our own code."""
import json

from . import money
from . import neon_variants as nv

GOLD = (0x0b405a7c, 0xf80a9e94, 0x1d4dfe97)
CAMO = (0x60b03d92, 0x36122a02, 0x4c6fb916)
IDS = GOLD + CAMO
OWNED = nv.OWNED


class GoldCamoError(money.SaveError):
    pass


def _plan(b, ids, zero=False):
    ents, secs, gaps, head, tail = money._load(b)
    found = nv._lists(ents, secs)
    todo, unlisted = {}, []
    for k in ids:
        if k not in found:
            unlisted.append(k)
            continue
        n, pos, old = found[k]
        new = (OWNED if old == 0 else old) if zero else old | OWNED
        if new != old:
            todo[k] = (n, pos, old, new)
    return (ents, secs, gaps, head, tail), todo, unlisted


def read(b):
    """{'state': 'locked' (a listed id below 15) | 'open' (every listed id at 15) | 'none' (none listed) | 'layout',
    'gold': [hex of the listed gold ids below 15], 'camo': [same for camo], 'listed': n}"""
    try:
        _, todo, unlisted = _plan(b, IDS)
    except money.SaveError:
        return {'state': 'layout', 'gold': [], 'camo': [], 'listed': 0}
    listed = len(IDS) - len(unlisted)
    st = 'none' if not listed else 'locked' if todo else 'open'
    return {'state': st, 'gold': ['%08x' % k for k in GOLD if k in todo], 'camo': ['%08x' % k for k in CAMO if k in todo],
            'listed': listed}


def set_owned(b, ids, zero=False):
    """b -> (new bytes, [{'id', 'from', 'to'}]): every listed id of `ids` whose state lacks a bit of 15 gets state | 15;
    with zero (2026-12-11, garments a character already owns, outfits_shown), only a listed id at state 0 gets 15 and any
    other state stays. Raises GoldCamoError('layout' | 'verify_failed'), writing nothing."""
    ids = tuple(dict.fromkeys(int(k) & 0xffffffff for k in ids))
    try:
        (ents, secs, gaps, head, tail), todo, _ = _plan(b, ids, zero)
    except money.SaveError:
        raise GoldCamoError('layout')
    if not todo:
        return b, []
    old = list(secs)
    per = {}
    for k, (n, pos, o, new) in todo.items():
        per.setdefault(n, []).append((pos, o, new))
    for n, edits in per.items():
        t = secs[n]
        try:
            a, z = nv._span(t, nv.P_STATES)
        except money.SaveError:
            raise GoldCamoError('layout')
        toks = t[a:z].split(b',')
        for pos, o, new in edits:
            if toks[pos] != b'%d' % o:
                raise GoldCamoError('verify_failed')
            toks[pos] = b'%d' % new
        secs[n] = t[:a] + b','.join(toks) + t[z:]
    out = money._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    _verify(old, ents, out, per, ids, zero)
    return out, [{'id': '%08x' % k, 'from': o, 'to': new} for k, (_, _, o, new) in sorted(todo.items())]


def apply(b):
    """Gold plating + camo unlocked: b -> (new bytes, log)."""
    return set_owned(b, IDS)


def owned_clothes(b):
    """{character: set of garment items under its wardrobe root}; a character whose clothing table has another layout
    (or a save that does not load) is left out."""
    from . import neon_outfits as no
    try:
        ents, secs, *_ = money._load(b)
        invs = money._invs(secs[money._sec(ents, no.SEC_INV)])
    except (money.SaveError, ValueError, KeyError, IndexError, TypeError):
        return {}
    out = {}
    for nth in (0, 1):
        try:
            cl = no._closet(invs[nth], nth)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            cl = None
        if cl:
            out[nth] = set(cl['owned'])
    return out


def _not_given_yet(b):
    """1.2.7 (Save Garage 1.60.0 storyblock.py A GARMENT MARKED GIVEN, #381): the garments of a story set whose unlock state
    follows the game's grant ('marks': Bird in the Hand's 5) while its mission is not recorded, or the records can not be
    read. Every game-written save holds them at 0 then; a piece picked by hand keeps 0 too, so Save Doctor still sees it
    as owned too early (at 15 it would read as given by the game)."""
    try:
        from . import save_doctor as sd
        ents, secs, *_ = money._load(b)
        done = sd._done_ids(ents, secs)
    except Exception:
        return frozenset()
    return frozenset(it for s in sd.STORY_SETS if s.get('marks') and (done is None or sd.MISSION[s['gate']][0] not in done)
                     for it in s[0] | s[1])


def clothes_shown(before, out):
    """The garments a patch added (owned in `out`, not in `before`, either character) whose unlock-list state lacks a
    bit of 15 get state | 15. (new bytes, log); raises GoldCamoError, writing nothing."""
    a, z = owned_clothes(before), owned_clothes(out)
    new = set()
    for nth, items in z.items():
        new |= items - a.get(nth, set())
    new -= _not_given_yet(out)
    if not new:
        return out, []
    return set_owned(out, sorted(new))


def outfits_shown(out, named):
    """2026-12-11 (Trial; the lead's decision): the unlock state Save Garage 1.57.0 writes for the clothes of a ready outfit
    a character already owns. When its Wardrobe adds the clothes an outfit needs, Save Garage raises every owned catalogue
    garment at state 0 to 15 (engine/sgx weaponunlocks GARMENTS, after_edit; by NotHGM: the game shows no owned garment
    listed at 0), as on save06 where Lucia's Cooties lifts her own 0e8a9c30 from 0 to 15. Here, only for the outfits a
    'named' change wrote: named are its log entries that gave clothes ({'inv', 'slots'}); each piece of the records now in
    those places that the character owns in `out` (Save Garage's reading: lockers too) and that is catalogue clothing, at
    state 0, gets 15; any other state stays. (new bytes, log); raises GoldCamoError, writing nothing."""
    from . import neon_outfits as no
    import weaponunlocks as WU
    try:
        ents, secs, *_ = money._load(out)
        i_inv, i_look = money._sec(ents, no.SEC_INV), money._sec(ents, no.SEC_LOOKS)
        es = no._outfit_entries(secs[i_look])
    except (money.SaveError, ValueError, KeyError, IndexError, TypeError):
        raise GoldCamoError('layout')
    ids = []
    for x in named:
        e, own = es.get(x.get('inv')), no._owned_by(secs, i_inv, x.get('inv'))
        if e is None or not own:
            continue
        by = {'%08x' % s['key']: s for s in e['slots']}
        for sl in x.get('slots') or ():
            ids += [g for g, _ in (by[sl]['kits'] if sl in by else ()) if g in own and g in WU.GARMENTS and g not in ids]
    return set_owned(out, ids, zero=True) if ids else (out, [])


def _verify(old, ents, out, per, ids, zero=False):
    try:
        ents2, secs2, _, _, _ = money._load(out)
        if [e[0] for e in ents2] != [e[0] for e in ents] or len(secs2) != len(old):
            raise GoldCamoError('verify_failed')
        for i, (a, c) in enumerate(zip(old, secs2)):
            if i not in per and a != c:
                raise GoldCamoError('verify_failed')
        for n, edits in per.items():
            exp = json.loads(old[n])
            data = exp[nv.CODE]['$0x%08x' % ents[n][0]][nv.K_STATES]['$data']
            for pos, o, new in edits:
                data[pos] = new
            if json.loads(secs2[n]) != exp:
                raise GoldCamoError('verify_failed')
        _, todo2, _ = _plan(out, ids, zero)
        if todo2:
            raise GoldCamoError('verify_failed')
    except GoldCamoError:
        raise
    except (money.SaveError, ValueError, KeyError, IndexError, TypeError):
        raise GoldCamoError('verify_failed')
