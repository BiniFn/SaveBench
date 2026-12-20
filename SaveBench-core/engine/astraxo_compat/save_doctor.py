# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# STORY_SETS from Save Garage's tools/gen_storyitems.py.
"""Save Doctor (Trial, 2026-12-05; the owner: "let's build them", "go all in"): finds what in a save can stop the game,
says it in one plain line, and fixes it on request. scan(b) only reads; fix(b, ids) -> (new bytes, log) is all or
nothing and checks itself before it returns (only the planned values change, every other section keeps its bytes, the
result is read again and the fixed problems are gone).

What it looks for, and the evidence (research on the 283 distinct saves on the owner's PC, read only, 2026-12-05):
 1. Story clothes owned too early (kind 'story', a problem; fix: take them out). The story hands out 7 sets of clothes
    (and, 2026-12-10, an 8th set here: the stock of the Mud Club merch stall, which Thrillbillies asks you to buy from)
    (Save Garage 1.50.0, GPL-3.0, NotHGM, tools/gen_storyitems.py STORY: found from runs of rows the game wrote for both
    characters at once in several playthroughs). Owning a set before the story gives it can stop a mission: Bird in the
    Hand's wardrobe step (a Discord report), the Mud Club race. A mission's completion is a record in
    ScriptGameCompletion (5299e475, list 7ed0c5af, id = joaat of the mission id, as engine/neon_tracker.py reads it).
    A set counts as too early only when its GATE mission (the one before which the story can not have given it) is not
    recorded AND the character owns at least half of the set (at least 2; the one-piece Cellerica cap: 1). Checked on
    every save here: no game-given piece is ever flagged (every flagged piece has unlock state 0 or no entry; the game
    writes 14 or 15 when it hands one out), while single pieces bought in shops (1 or 2 of a set) are never flagged.
    Pieces being worn or used in a saved outfit are kept (the card says so).
    2026-12-06: 10 saves that came to this PC that day own the Cellerica cap at state 15 (the game gave it) before
    Thrillbillies is recorded (bought in a shop, or the game gave it another way). So a piece at state 14/15 is never
    counted or taken out; the set's other pieces still count.
 2. Luxury watches added by a tool (kind 'watch', a tip; optional fix: take them out). Gang hideouts give the 26
    garment_s01_watch* pieces (money.LUXURY_WATCHES); owning one first may stop a hideout watch counting (Save Garage,
    gangs.py WATCHES: not proven). A watch the game gave has unlock state 14 or 15 in every save here; state 0 is only
    in edited saves. So only watches at state 0 are listed, and the fix is never part of "Fix all".
 3. Cars with a tracker (kind 'tracker'; fix: take it out). A tracker is a word in the car record's parts
    (advanced_tracker / integrated_tracker) and on some cars a row under the car (vehiclemod_*_tracker): a mod shop
    refuses the car (engine/neon_vehicles.py TRACKER_PARTS / TRACKER_ROWS; Save Garage 1.50.0 REMOVE TRACKER, tested on a
    PS5 on 5 Dec 2026: taking out the word and the row made a mod shop take the car). A problem while the save has not
    unlocked tracker removal (Randy's "¡Dale Mamba!", or our Trial neon_tracker), a tip after. Only a car parked in a
    garage spot of the player's with a record of its own is changed (as Save Garage); others are listed as "park it in a
    garage first". Our own cars (phone list, Garage copies) keep reading as ours (neon_vehicles._ours accepts both).
 4. Save too big for its PS5 slot (kind 'size', a problem, no automatic fix): app._check_size's limit, passed in as
    `room` (the slot's SAVEDATA_BLOCKS x 131,072 bytes less 1 MiB).
 5. A broken save structure (kind 'broken', a problem; 0.6.0, the owner: "detect any broken stuff", "dont detect random
    useless things"). Five rules every save the game writes keeps: checked on all 299 distinct saves on this PC and
    their ~6,300 inventories (2026-12-05), none breaks one, so a hit is real damage (most likely from a tool):
    'rows' a list whose columns have different lengths; 'dupe' two rows with one id; 'link' a row under a parent that
    is not there; 'registry' the item register (Items, (row << 4) | list) not naming every row exactly once; 'negative'
    a quantity below 0. Fixed (Trial): 'registry' when
    only rows are missing from it (they are added, as the game and this editor register a new row) and 'negative' (set
    to 0). The others are listed with no automatic fix. Checks that DO fire on game-written saves were left out on
    purpose: bank ledger and stats against the money (101-186 saves differ), an empty main outfit (16), health 248-250.
 6. Bought clothes hidden in the wardrobe (kind 'hidden', a problem; fix: show them; 2026-12-06, a user on Discord: "the
    wardrobe glitch that happens when you use unlock all clothes? all the clothes in your wardrobe are gone even tho it
    says you bought them"). A garment a character owns (a row under its wardrobe root) whose id is in an unlock list at
    state 0 is not shown in the wardrobe; 0 -> 15 shows it (Save Garage pull request #100, Flailes, PS5-confirmed; the
    game writes 15 when it hands a garment out, then 14 once seen; engine/neon_variants.py does the same for its Trial).
    Survey of the 368 distinct saves on the owner's PC (2026-12-06, read only): in normal wardrobes owned garments are
    unlisted 40,459 times (normal: no entry, shown), at 14/15 12,496 times and at 0 only 90 times (edited saves); in
    "unlock all" wardrobes (500+ garments) up to 95 at 0. Found in 66 of them, fixed and checked in all 66; the only
    normal-size wardrobe found is the owner's cheated save of 27 Nov 2026 (another tool's unlock: wardrobe 74 -> 430
    rows, 7 of Lucia's pieces at 0), no game-written save. Only garments this editor's wardrobe offers count
    (neon_variants._garments: never a piercing, phone item or the game's default pieces); luxury watches (their own
    check, 2.) and story clothes (1.) are left to their checks. Only state 0 is raised; other states stay.
 7. An aircraft the game may not deliver (kind 'aircraft', a problem; fix: its own build again; 1.1.0, 2026-12-14,
    stormfinder09 on Discord: a P-996 LAZER on the phone list came stock; after its colour was changed, "we couldn't
    deliver your vehicle", and his other cars got stuck until he reloaded). Our reading, his save was not seen: an
    aircraft on the phone list that holds parts no build of its model has (nv.air_foreign). When it is or was out (the
    game then writes all nine sections of its record, and may add words of its own), only known parts of another vehicle
    count (nv.air_other), and it is left out of Fix all. The 57 aircraft in the 391 saves on the owner's PC have none. The fix writes the part list this
    editor adds that aircraft with; every other section of its record stays.
 9. 1.2.7: two records that share one record number (kind 'number', a problem; fix: a number of its own for each car
    that may change; Trial, never in Fix all; engine/vehicle_doctor.py 'number').
 8. A car this editor added before 1.2.7 with no trunk row (kind 'trunk', a problem; fix: give it its model's trunk) and
 9. an aircraft or military vehicle holding aircraft_tracker / military_tracker (kind 'miltrack', a tip; fix: take the word
    out): both Trial and never in Fix all, see engine/vehicle_doctor.py for the evidence.

"Stuck on a mission?" (STUCK) puts the same findings under the mission or situation they can block.
Our own code; only the facts above were taken from Save Garage (credited in NOTICE.md)."""
import json
import math
import re
import struct

from . import money as M
from . import neon_outfits as no
from . import neon_tracker as nt
from . import neon_variants as nvar
from . import neon_vehicles as nv
from . import world_127 as W
from . import vehicle_doctor as vdoc# 1.2.7: the trunk and military-tracker repairs (Trial)

M32 = 0xffffffff
SEC_DONE = 0x5299e475
SCRIPT, DATA = '$0x24d043f2', '$0x45a134ec'
DONE_LIST, DONE_ID = '$0x7ed0c5af', '$0xea0ddfb4'
GAME_GAVE = (14, 15)                          # the unlock states the game writes for a piece it handed out

# Story missions this module uses, in story order, with the completion record id the game writes (each seen in the
# saves here: Slam Dunk 225 saves, Thrillbillies 182, Credit Check 155, Hidden Charges 126, Too Much Baggage 84,
# Delivery Method 84, Starting From Zero 76, Bird in the Hand 76). Climbing the Cellerichain records under another id.
MISSIONS = (
    ('gearup', W.GEARUP_RECORD, 'Gear Up'),     # 1.2.7: Jason's longarms (world_127 1.)
    ('slamdunk', 0x91e56ead, 'Slam Dunk'),
    ('thrillbillies', 0x03cdad54, 'Thrillbillies'),
    ('creditcheck', 0x75c603d9, 'Credit Check'),
    ('hiddencharges', 0x6bf5fc36, 'Hidden Charges'),
    ('toomuchbaggage', 0xc9bb6db9, 'Too Much Baggage'),
    ('deliverymethod', 0x3d819159, 'Delivery Method'),
    ('startingfromzero', 0x34a82283, 'Starting From Zero'),
    ('birdinthehand', 0x5f04e6e1, 'Bird in the Hand'),
    ('cellerichain', None, 'Climbing the Cellerichain'),
)
MISSION = {k: (h, name) for k, h, name in MISSIONS}


def _ids(s):
    return frozenset(int(x, 16) for x in s.split())


# The story's clothing sets (Save Garage tools/gen_storyitems.py STORY, 1.50.0): per set the gate mission (not recorded =
# the story cannot have given the set yet), the missions owning it early can block, and each character's pieces.
STORY_SETS = (
    {'key': 'ch3', 'gate': 'slamdunk', 'blocks': ('thrillbillies', 'creditcheck', 'hiddencharges'),
     0: _ids('080c9f97 0c6e1c09 19c0bda9 28d00594 2c653a69 3009898d 31b30392 324745ad 5159b317 5845b63a 6acd0b77 7bfeb245 '
             '7ed8f429 840f48ac 99834301 a0eac6b2 a1e59519 a33189a1 af27cfab ce38ac7f d88c531c da92f3d7 e7097c92 e75209b5 '
             'f41cffd6'),
     1: _ids('00663c84 0a233319 0ca46b36 0e041161 0ef64932 14f5b874 2c4957b3 31747345 3616c698 3df2b50d 3e2ab6ef 446da60c '
             '4cde554c 5cb1abb2 635f2675 6a97658e 6e7f7bae a3201269 b5eedcd7 beec3933 c2087f54 c609ab01 ce737f21 da4980bf '
             'f622a7d4 fa7c816b')},
    {'key': 'mudclub', 'gate': 'slamdunk', 'blocks': ('thrillbillies',),
     0: _ids('57091078 6970846a'),
     1: _ids('2ee206ee 3a8aaeef 9c4880c9 ac0c448a aec558f3 f927f34a')},
    {'key': 'masks', 'gate': 'creditcheck', 'blocks': ('creditcheck',),
     0: _ids('7da2183b 295fd6ea'),
     1: _ids('ac5c6ab0 96ca337c')},
    {'key': 'ch4', 'gate': 'hiddencharges', 'blocks': ('toomuchbaggage',),
     0: _ids('0e758813 1e015dba 2b2a5e7a 2beab321 3421f55b 36f36229 36f8c249 4244b86a 45e381a0 4fd5cabd 54763c5c 5dda37fc '
             '69318308 6ab504ea 715f6fd5 78331986 84807af7 86907e3f 8da49816 8e967c99 94dc8fc6 967d4685 a5ac3cfb b49856c4 '
             'bd1cca53 bed2fd9f d4abd12b d59310a4 e3c07ceb'),
     1: _ids('02c11ce8 0eb4140c 19df6e2d 2be6afc3 3266b406 3b8e026d 3ecf2f6c 588726dd 60c5bbf0 692a9f4d 6a4fcd11 7260c7bb '
             '735ad275 83a43efd 84cde3a0 98f34eb2 9e2f7319 bb5ae258 d39bb5c1 e801bee6 ecdc9233 f1c72ab8 f661a732 fbb41b17')},
    {'key': 'ch5start', 'gate': 'startingfromzero', 'blocks': ('birdinthehand',),
     0: _ids('00eb36e5 063f7dd9 1b95f267 3b3c8e1c 3bd7493f 5df2cdca 85c10cd2 8a18fa6c 8ea27e46 94d10f9b c1ad6678 d4526d76 '
             'dae69af9'),
     1: _ids('0e4ce3c3 18350895 239be3cc 46cefaec 5b9b6240 78e5ea26 80646787 edd918f6 f3922468 f81cf70e fec167a3')},
    # 'marks' (1.2.7, Save Garage 1.60.0 storyblock.py A GARMENT MARKED GIVEN, GitHub #381): before Bird in the Hand is
    # recorded, its 5 garments are unowned at unlock state 0 in every game-written save (Save Garage: 263 of 263; this PC:
    # 266 of 266), and owned at 14/15 after it (114 here). A piece nobody owns but still marked given (state & 15) is a
    # finding of its own ('storymark'), fixed by lowering it to state & ~15; the story fix lowers what it takes out too.
    # An owned piece at 14/15 still counts as the game's (an Autosave made inside the mission holds them so, 433 saves
    # checked), so this editor's own pick no longer raises them to 15 before the mission (neon_goldcamo._not_given_yet)
    {'key': 'bird', 'gate': 'birdinthehand', 'blocks': ('birdinthehand',), 'marks': True,
     0: _ids('5071bd4a 572496a3 86094201'),
     1: _ids('9e2ff786 a66d06e4')},
    {'key': 'cellerica', 'gate': 'thrillbillies', 'blocks': ('cellerichain',),
     0: _ids('8d2fbcf5'),
     1: frozenset()},
    # 2026-12-10: the Mud Club merch stall (Save Garage 1.52.0, its issue #129: the 44 garments tagged for it; Whiteshark
    # reported the softlock for this editor and sent the same 44 ids). Thrillbillies sends you to the stall to buy an
    # outfit, and the stall sells these and nothing else: with its stock owned there is nothing left to buy and the story
    # stops. "All clothing" added 42 of them until 0.8.6. The gate is the mission itself: before it is recorded the
    # stall was never open for long. These pieces never get an unlock state (bought or added), so the half rule alone
    # tells the two apart. Over the 568 distinct saves on this PC (read only): a save from before Thrillbillies is
    # recorded owns 0 to 6 of a character's stall pieces when the game wrote it (the outfit bought in the mission), and
    # 12 to 22 when a tool added them; need() asks for 12 of Lucia's 23 and 11 of Jason's 21.
    {'key': 'stall', 'gate': 'thrillbillies', 'blocks': ('thrillbillies',),
     0: M.STALL_GARMENTS[0], 1: M.STALL_GARMENTS[1]},     # the 44 ids: money.py (the clothes list's lock reads them too)
)
SET = {s['key']: s for s in STORY_SETS}

# "Stuck on a mission?": the missions and situations the user can pick, in this order, and the kinds/sets they show.
STUCK = (
    {'key': 'gearup', 'kind': 'mission'},       # 1.2.7: Gear Up's shop step (world_127 1.)
    {'key': 'thrillbillies', 'kind': 'mission'},
    {'key': 'creditcheck', 'kind': 'mission'},
    {'key': 'hiddencharges', 'kind': 'mission'},
    {'key': 'toomuchbaggage', 'kind': 'mission'},
    {'key': 'birdinthehand', 'kind': 'mission'},
    {'key': 'cellerichain', 'kind': 'mission'},
    {'key': 'other', 'kind': 'mission'},        # any other story mission: every story-clothes finding
    {'key': 'modshop', 'kind': 'situation'},    # a mod shop will not take my car: trackers
    {'key': 'hideout', 'kind': 'situation'},    # a hideout watch did not count: watches
    {'key': 'wardrobe', 'kind': 'situation'},   # bought clothes are not in the wardrobe: hidden clothes
    {'key': 'load', 'kind': 'situation'},       # the save will not load on the PS5: size
    {'key': 'kenton', 'kind': 'situation'},     # 1.2.7: Kenton's treasures do not spawn, his missions do not come
    {'key': 'full', 'kind': 'situation'},       # 1.2.7: the inventory is full, adds are refused: unused bank rows, broken rows
    {'key': 'looks', 'kind': 'situation'},      # 1.2.7: a piercing stuck on Lucia
)
WHO = ('Lucia', 'Jason')


class DoctorError(M.SaveError):
    pass


ID_FORM = re.compile(r'(gearup|kenton|piercings|storymark:[a-z0-9]+|bankrows:[01]|story:[a-z0-9]+:[01]|watch:[01]|hidden:[01]|tracker:(g\d+|[0-9a-f]{8})|wheels:[0-9a-f]{8}|aircraft:[0-9a-f]{8}|trunk:[0-9a-f]{8}|number:[0-9a-f]{4}|miltrack:[0-9a-f]{8}|size|variants|broken:[a-z]+:\d+)\Z')   # scan()'s finding ids


def need(n):
    """How many pieces of a set of n a character must own before it counts as owned too early."""
    return 0 if n == 0 else 1 if n == 1 else max(2, math.ceil(n / 2))


# ---------------------------------------------------------------- reading
def _done_ids(ents, secs):
    """The completion record ids (ScriptGameCompletion), or None when the section is not as expected (then no story
    finding is made: the doctor does not guess)."""
    hits = [i for i, e in enumerate(ents) if e[0] == SEC_DONE]
    if len(hits) != 1:
        return None
    try:
        recs = json.loads(secs[hits[0]])[SCRIPT]['$0x%08x' % SEC_DONE][DATA][DONE_LIST]
        out = set()
        for r in recs:
            v = r[DONE_ID]
            out.add(int(v['$data'], 16) & M32 if isinstance(v, dict) else v & M32)
        return out
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _outfit_items(secs, ents):
    """{character: items used in its saved outfits} (empty when the outfits are not in the known shape)."""
    try:
        e = no._outfit_entries(secs[M._sec(ents, no.SEC_LOOKS)])
    except M.SaveError:
        return {}
    return {n: {it & M32 for s in x['slots'] for it, _ in s['kits']} for n, x in e.items()}


def _states(ents, secs):
    try:
        return nvar._lists(ents, secs)
    except M.SaveError:
        return {}


def _clothes(invs, nth, used, states):
    """Character nth's wardrobe: {item: row dict} of the pieces under its wardrobe root, each with 'keep' (None when it
    can be taken out, else 'worn' / 'outfit' / 'parent') and 'state' (unlock state or None); None for another layout."""
    try:
        cl = no._closet(invs[nth], nth)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        cl = None
    if cl is None:
        return None
    par = set(cl['parents'])
    out = {}
    for x in cl['rows']:
        if x['where'] != 'wardrobe':
            continue
        it = x['item']
        keep = 'worn' if x['worn'] else 'outfit' if it in used else 'parent' if x['guid'] in par else None
        hit = states.get(it)
        prev = out.get(it)
        if prev is not None:                     # the same piece twice: never taken out (not a shape the game writes)
            prev['keep'] = prev['keep'] or 'twice'
            continue
        out[it] = dict(x, keep=keep, ustate=hit[2] if hit else None)
    return out


def _story(done, wards):
    out = []
    if done is None:
        return out
    for s in STORY_SETS:
        gate = MISSION[s['gate']][0]
        if gate in done:
            continue
        ids = s[0] | s[1]
        for nth in (0, 1):
            w = wards.get(nth)
            size = len(s[nth])
            if w is None or not size:
                continue
            have = sorted(it for it in w if it in ids and w[it]['ustate'] not in GAME_GAVE)   # 14/15: the game gave it
            if len(have) < need(size):
                continue
            take = [it for it in have if w[it]['keep'] is None]
            kept = [it for it in have if w[it]['keep'] is not None]
            out.append({'id': 'story:%s:%d' % (s['key'], nth), 'kind': 'story', 'level': 'problem', 'who': nth,
                        'set': s['key'], 'mission': s['blocks'][-1], 'gate': s['gate'], 'blocks': list(s['blocks']),
                        'n': len(have), 'of': size, 'fix': bool(take), 'auto': bool(take), 'take': len(take),
                        'kept': len(kept), 'keptWhy': sorted({w[it]['keep'] for it in kept}),
                        'items': ['%08x' % it for it in have]})
    return out


def _watches(wards):
    out = []
    for nth in (0, 1):
        w = wards.get(nth)
        if w is None:
            continue
        tool = sorted(it for it in w if it in M.LUXURY_WATCHES and w[it]['ustate'] is not None and w[it]['ustate'] not in GAME_GAVE)
        if not tool:
            continue
        take = [it for it in tool if w[it]['keep'] is None]
        out.append({'id': 'watch:%d' % nth, 'kind': 'watch', 'level': 'tip', 'who': nth, 'n': len(tool),
                    'fix': bool(take), 'auto': False, 'take': len(take), 'kept': len(tool) - len(take),
                    'keptWhy': sorted({w[it]['keep'] for it in tool if w[it]['keep']}), 'items': ['%08x' % it for it in tool]})
    return out


STORY_PIECES = frozenset().union(*(s[0] | s[1] for s in STORY_SETS))


def _hidden(wards):
    """Bought clothes the wardrobe hides (see 6. at the top): per character the owned garments listed at state 0."""
    want, out = nvar._garments(), []
    for nth in (0, 1):
        w = wards.get(nth)
        if w is None:
            continue
        hid = sorted(it for it in w if w[it]['ustate'] == 0 and it in want and it not in M.LUXURY_WATCHES
                     and it not in STORY_PIECES)
        if hid:
            out.append({'id': 'hidden:%d' % nth, 'kind': 'hidden', 'level': 'problem', 'who': nth, 'n': len(hid),
                        'owned': len(w), 'fix': True, 'auto': True, 'take': 0, 'kept': 0, 'items': ['%08x' % it for it in hid]})
    return out


def _held_anywhere(invs):
    """Every item a row of any inventory (any list) holds."""
    out = set()
    for inv in invs:
        for lk in M.LISTS:
            out |= {x & M32 for x in M._data((inv.get(lk) or {}).get(M.K_ITEM))}
    return out


def _storymark(done, invs, states):
    """1.2.7 (STORY_SETS 'marks'): per set with 'marks' whose gate is not recorded, its garments nobody holds a row of
    whose unlock state still says handed out (any of bits 0-3): Save Garage 1.60.0 storyblock.py A GARMENT MARKED GIVEN.
    The fix lowers them to state & ~15, the state of every game-written save before the mission."""
    out = []
    if done is None or not states:
        return out
    held = None
    for s in STORY_SETS:
        if not s.get('marks') or MISSION[s['gate']][0] in done:
            continue
        held = _held_anywhere(invs) if held is None else held
        ids = sorted(it for it in s[0] | s[1] if it in states and states[it][2] & 15 and it not in held)
        if ids:
            out.append({'id': 'storymark:%s' % s['key'], 'kind': 'storymark', 'level': 'problem', 'who': None,
                        'set': s['key'], 'mission': s['blocks'][-1], 'gate': s['gate'], 'blocks': list(s['blocks']),
                        'n': len(ids), 'fix': True, 'auto': False, 'trial': True,
                        'items': ['%08x' % it for it in ids], 'states': [states[it][2] for it in ids]})
    return out


def _gearup(done, invs):
    """1.2.7 (world_127 1.): Jason's stored Gear Up longarms while the save has no Gear Up record -> (findings, plans).
    Carried ones are never taken out (one save here carries two in the mission itself)."""
    if done is None or W.GEARUP_RECORD in done or len(invs) < 2:
        return [], {}
    try:
        stored, carried = W.gearup_guns(invs[1])
    except M.SaveError:
        return [], {}
    if not stored:
        return [], {}
    p = {'id': 'gearup', 'kind': 'gearup', 'level': 'problem', 'who': 1, 'mission': 'gearup', 'blocks': ['gearup'],
         'n': len(stored), 'carried': len(carried), 'fix': True, 'auto': False, 'trial': True,
         'items': sorted({'%08x' % it for _, it in stored})}
    return [p], {'gearup': {'items': sorted({it for _, it in stored})}}


def _relist(ents, secs, changes):
    """{section index: new section text} with the unlock state of each item in `changes` ({item: (old state, new state)})
    rewritten in its unlock list. Checked: each changed section parses to the old one with exactly those states changed."""
    found = nvar._lists(ents, secs)
    per = {}
    for it in sorted(changes):
        hit = found.get(it)
        if hit is None or hit[2] != changes[it][0]:
            raise DoctorError('stale_item')
        per.setdefault(hit[0], []).append((hit[1], changes[it][0], changes[it][1]))
    out = {}
    for n, edits in per.items():
        t = secs[n]
        a, z = nvar._span(t, nvar.P_STATES)
        toks = t[a:z].split(b',')
        want = json.loads(t)
        data = want[nvar.CODE]['$0x%08x' % ents[n][0]][nvar.K_STATES]['$data']
        for pos, old, new in edits:
            if toks[pos] != b'%d' % old or data[pos] != old:
                raise DoctorError('verify_failed')
            toks[pos] = b'%d' % new
            data[pos] = new
        new_t = t[:a] + b','.join(toks) + t[z:]
        if json.loads(new_t) != want:
            raise DoctorError('verify_failed')
        out[n] = new_t
    return out


def _show(ents, secs, items):
    """{section index: new section text} with every garment in `items` raised from state 0 to 15 in its unlock list."""
    return _relist(ents, secs, {it: (0, nvar.OWNED) for it in items})


def _tracker_slot(model):
    mid = nv._model_id(model)
    return M.joaat('slotid_vmod_%s_base_tracker' % mid) if mid else None


def _cars(st, unlocked):
    """Every car on the player's list with a tracker: its finding, and the plan to take it out (or why not)."""
    if st.get('why') == 'layout' or not st.get('cols'):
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
        parts = nv._parts_of(rec['blob']) if rec is not None and rec['sound'] else None
        words = [p for p in parts or () if p in nv.TRACKER_PARTS]
        _, under = nv._rows_under(st, r)
        trows = [x for x in under or () if x[0] in nv.TRACKER_ROWS]
        if not words and not trows:
            continue
        m, name = nv._car_name(st, r)
        kinds = {'advanced' if w == 0xbcd8a25f else 'integrated' for w in words} | \
                {'advanced' if x[0] == 0x2650b00f else 'integrated' for x in trows}
        why = None
        # 2026-12-05 (the owner: "the car I sat in had an advanced tracker, remove it"): his own cars out in the world
        # (personal, a record of their own) too, not only cars parked in a garage spot. Trial.
        if not (where[r][0] == 'personal' or (where[r][0] == 'garage' and props.get(up(r)) is not None)):
            why = 'not_parked'
        elif rec is None or not key:
            why = 'no_record'
        elif sum(1 for k in st['row_keys'] if k == key) != 1 or sum(1 for x in st['recs'] if x['key'] == key) != 1:
            why = 'shared'
        elif under is None or parts is None or rec['layout'] is None or len(trows) > 1 \
                or any(x[1] != _tracker_slot(rec['model']) or x[4] in set(parents) for x in trows):
            why = 'layout'
        g = st['cols']['guid'][r]
        pid = 'tracker:%08x' % key if key else 'tracker:g%d' % g
        out.append({'id': pid, 'kind': 'tracker', 'level': 'tip' if unlocked else 'problem', 'who': None,
                    'car': name, 'carId': (m or {}).get('id') or nv._model_id(rec['model']) if rec else (m or {}).get('id'),
                    'plate': (rec['plate'] or nv._raw_plate(rec['blob'])) if rec else None,
                    'where': where[r][0], 'garage': where[r][1],
                    'garageName': (nv.PROPERTY_NAMES.get(props.get(up(r))) if props.get(up(r)) is not None else None),
                    'trackerKind': 'advanced' if 'advanced' in kinds else 'integrated',
                    'words': len(words), 'rows': len(trows), 'fix': why is None, 'auto': why is None, 'why': why})
        if why is None:
            plans[pid] = {'key': key, 'row': r, 'guid': g, 'words': words, 'trows': [x[4] for x in trows]}
    return out, plans


def _wheels(st):
    """2026-12-05 (the owner: "I spawned a car from the phone, it came without wheels"): a player's car whose record has no
    rim part (engine\\rims\\rims.json) while the catalog build of its model has one. Seen: a Jubilee the game built for a
    record-less garage copy (money._add_cars stock car), 140 parts and no rim; the game's own Jubilees: 15 of 17 with a rim
    (the 2 without: that car).

    0.6.1 (the owner, after loading the 0.6.0 fix on his PS5: "this car is still broken, the wheels ... no tires"): adding
    the rim alone did not give the car its tyres. The game's own part list for that car is wrong as a whole, so the fix
    now gives the car the full catalog build (nv.stock_build, the build money._add_cars writes for a stock car since
    2026-12-05) and keeps the car's own tracker parts; every other section of the record (state, plate) stays. A car
    0.6.0 already "fixed" is found too: its only rim is the very last part, which the game never writes (0 of 1,014
    cars with a rim in the owner's 301 saves; the one such car is the 0.6.0 fix). Trial."""
    if st.get('why') == 'layout' or not st.get('cols'):
        return [], {}
    rims = set(nv.rims_data().get('rims') or ())
    cat = nv.catalog_data().get('by_hash') or {}
    where = nv._where(st['invs'][0], st)
    out, plans = [], {}
    for r in range(st['rows']):
        key = st['row_keys'][r]
        rec = st['by_key'].get(key) if key else None
        if rec is None or not rec['sound'] or where[r][0] not in ('garage', 'personal'):
            continue
        parts = nv._parts_of(rec['blob'])
        m = cat.get(rec['model'])
        stock = nv.stock_build(m['id']) if m and m.get('id') else None
        if parts is None or stock is None:
            continue
        at = [i for i, x in enumerate(parts) if x in rims]
        new = list(stock[2]) + [x for x in parts if (x & 0xffffffff) in nv.TRACKER_PARTS]
        if at and (at != [len(parts) - 1] or parts == new):     # a rim the game put there, or already the stock build
            continue
        name = nv._car_name(st, r)[1]
        why = None
        if not (sum(1 for k in st['row_keys'] if k == key) == 1 and sum(1 for x in st['recs'] if x['key'] == key) == 1
                and rec['layout'] is not None):
            why = 'shared'
        elif rec['spec'] != stock[0] or rec['model'] != stock[1]:
            why = 'other_build'                      # a police or other version: the stock build is not its build
        pid = 'wheels:%08x' % key
        out.append({'id': pid, 'kind': 'wheels', 'level': 'problem', 'who': None, 'car': name, 'carId': m.get('id'),
                    'where': where[r][0], 'fix': why is None, 'auto': why is None, 'why': why})
        if why is None:
            plans[pid] = {'key': key, 'parts': new}
    return out, plans


def _aircraft(st):
    """7. in the docstring: (findings, plans for _rewheel). 'why' 'shared' / 'other_build': listed, no automatic fix."""
    if st.get('why') == 'layout' or not st.get('cols'):
        return [], {}
    where = nv._where(st['invs'][0], st)
    out, plans = [], {}
    for r in range(st['rows']):
        key = st['row_keys'][r]
        rec = st['by_key'].get(key) if key else None
        if rec is None or not nv._tunable(rec, {key}) or where[r][0] not in ('personal', 'pool'):
            continue
        parts = nv._parts_of(rec['blob'])
        # one that is or was out: only known parts of another vehicle count (nv.air_other), and as the game may have changed it
        # there itself, it has its own Fix button and no place in Fix all
        home = rec['layout'] in nv.REC_LAYOUTS
        bad = nv.air_foreign if home else nv.air_other
        if not parts or not bad(rec['model'], parts):
            continue
        e = nv._version_of(rec, nv._row_preset(st, r))
        b = (e or {}).get('build') or {}
        new = nv._no_plate_words([p for p in b.get('parts') or () if p != nv.OMITTED_PART])
        if new:                                   # a word the game itself puts on this model stays
            new = new + [p for p in parts if p & 0xffffffff in nv.AIR_GAME_WORDS.get(nv._model_id(rec['model']), ()) and p not in new]
        why = None
        if sum(1 for k in st['row_keys'] if k == key) != 1 or sum(1 for x in st['recs'] if x['key'] == key) != 1:
            why = 'shared'
        elif not new or rec['spec'] != b.get('spec'):
            why = 'other_build'
        pid = 'aircraft:%08x' % key
        out.append({'id': pid, 'kind': 'aircraft', 'level': 'problem', 'who': None, 'car': nv._name(e) if e else None,
                    'carId': (e or {}).get('id'), 'where': where[r][0],
                    'fix': why is None, 'auto': why is None and home, 'why': why})
        if why is None:
            plans[pid] = {'key': key, 'parts': new}
    return out, plans


def _rewheel(inv_txt, veh_txt, plans):
    """Give each planned car's record its planned part list (the catalog build and its own tracker parts, see _wheels and _aircraft;
    length and CRC follow, every other section of the record and every other record as it was). Checked."""
    st = nv._state(inv_txt, veh_txt)
    if st['why'] == 'layout':
        raise DoctorError('layout')
    new_veh, done = veh_txt, {}
    for p in plans:
        rec = st['by_key'].get(p['key'])
        if rec is None:
            raise DoctorError('stale_item')
        parts = list(p['parts'])
        blob = nv._retuned(rec['blob'], parts)
        old = nv._record_text(p['key'], rec['blob'])
        if new_veh.count(old) != 1:
            raise DoctorError('layout')
        new_veh = new_veh.replace(old, nv._record_text(p['key'], blob))
        done[p['key']] = (blob, parts)
    after = nv._state(inv_txt, new_veh)
    if after['why'] != st['why'] or [r['key'] for r in after['recs']] != [r['key'] for r in st['recs']] \
            or after['rows'] != st['rows'] or after['row_keys'] != st['row_keys']:
        raise DoctorError('verify_failed')
    for a, b in zip(st['recs'], after['recs']):
        if a['key'] not in done:
            if a['blob'] != b['blob'] or a['crc'] != b['crc']:
                raise DoctorError('verify_failed')
            continue
        blob, parts = done[a['key']]
        if b['blob'] != blob or not b['sound'] or b['layout'] != a['layout'] or nv._parts_of(b['blob']) != parts \
                or b['model'] != a['model'] or b['spec'] != a['spec'] or b['footer'] != a['footer']:
            raise DoctorError('verify_failed')
    return new_veh


BROKEN = ('rows', 'dupe', 'link', 'registry', 'negative')    # the order cards show them in
BROKEN_FIX = ('registry', 'negative')


def _broken(invs):
    """(problems, plans) for a broken save structure (see 5. at the top). Every inventory is read, not only the two
    characters' (who is None for the others)."""
    out, plans = [], {}

    def add(nth, what, n, plan=None):
        pid = 'broken:%s:%d' % (what, nth)
        out.append({'id': pid, 'kind': 'broken', 'level': 'problem', 'who': nth if nth < 2 else None, 'inv': nth,
                    'what': what, 'n': n, 'fix': plan is not None, 'auto': plan is not None})
        if plan is not None:
            plans[pid] = dict(plan, nth=nth, what=what)
    for nth, inv in enumerate(invs):
        guids, cnt, uneven = [], [], 0
        for key in M.LISTS:
            f = inv.get(key) or {}
            cols = {k: len(M._data(v)) for k, v in f.items() if isinstance(v, (dict, list))}
            if cols and len(set(cols.values())) != 1:
                uneven += 1
            g = M._data(f.get(M.K_GUID))
            guids += g
            cnt.append(len(g))
        if uneven:                                 # the rows can not be told apart: the other rules would only guess
            add(nth, 'rows', uneven)
            continue
        if len(guids) != len(set(guids)):
            add(nth, 'dupe', len(guids) - len(set(guids)))
        par, have = M._data(inv.get(M.K_PARENTS)), set(guids)
        bad = sum(1 for x in par if x not in have)
        for key in M.LISTS:
            bad += sum(1 for x in M._data((inv.get(key) or {}).get(M.K_PARENT)) if not (x == -1 or 0 <= x < len(par)))
        if bad:
            add(nth, 'link', bad)
        items = M._data(inv.get(M.K_ITEMS))
        if items:                                  # an inventory with no register at all is normal (897 here)
            seen = set(items)
            wrong = sum(1 for x in items if not (1 <= (x & 15) <= 5 and (x >> 4) < cnt[(x & 15) - 1]))
            wrong += len(items) - len(seen)
            missing = [(r << 4) | (li + 1) for li in range(len(M.LISTS)) for r in range(cnt[li]) if (r << 4) | (li + 1) not in seen]
            if wrong or missing:
                add(nth, 'registry', wrong + len(missing), None if wrong else {'missing': missing})
        qty = M._data((inv.get(M.K_MAIN) or {}).get(M.K_QTY))
        neg = [(r, q) for r, q in enumerate(qty) if isinstance(q, int) and not isinstance(q, bool) and q < 0]
        if neg:
            add(nth, 'negative', len(neg), {'rows': neg})
    out.sort(key=lambda p: (BROKEN.index(p['what']), p['inv']))
    return out, plans


def _fix_broken(txt, plans):
    """The inventory section with the 'registry' and 'negative' plans applied (before any row is taken out)."""
    for pl in plans:
        if pl['what'] == 'registry':
            txt = M._append(txt, pl['nth'], M.K_ITEMS, b','.join(b'%d' % x for x in pl['missing']))
        else:
            for r, q in pl['rows']:
                txt = M._set(txt, M._qty_span(txt, pl['nth']), r, q, 0)
    return txt


def _read(b, room=None):
    """(result, plans): everything scan() reports, and what fix() needs to act on it."""
    ents, secs, gaps, head, tail = M._load(b)
    i_inv = M._sec(ents, M.SEC_INV)
    invs = M._invs(secs[i_inv])
    done = _done_ids(ents, secs)
    used = _outfit_items(secs, ents)
    states = _states(ents, secs)
    wards = {}
    for nth in (0, 1):
        if nth < len(invs):
            w = _clothes(invs, nth, used.get(nth, set()), states)
            if w is not None:
                wards[nth] = w
    problems = _story(done, wards) + _watches(wards) + _hidden(wards)
    problems += _storymark(done, invs, states)          # 1.2.7
    gear, gplans = _gearup(done, invs)                 # 1.2.7
    problems += gear
    broken, bplans = _broken(invs)
    problems += broken
    try:
        tstate = nt.read(b)['state']
    except Exception:                            # a save the tracker Trial does not read: removal counts as not unlocked
        tstate = 'layout'
    unlocked = tstate in ('done', 'unlocked')
    plans = {}
    try:
        i_veh = M._sec(ents, M.SEC_VEH)
        st = nv._state(secs[i_inv], secs[i_veh])
        cars, plans = _cars(st, unlocked)
        problems += cars
        wheels, wplans = _wheels(st)
        problems += wheels
        plans.update(wplans)
        air, aplans = _aircraft(st)
        problems += air
        plans.update(aplans)
        for found, more in (vdoc.trunks(st), vdoc.mil_trackers(st), vdoc.numbers(st)):   # 1.2.7 (Trial, never in Fix all)
            problems += found
            plans.update(more)
    except M.SaveError:
        pass
    plans.update(bplans)
    plans.update(gplans)
    extras = []
    _world(b, problems, plans, extras)                 # 1.2.7: Kenton, bank rows, piercings, inventory repair
    # 0.7.4 (the owner: "even save doctor is not checking it"): owned weapon variants the game keeps locked (unlock state
    # below 15, or in no unlock list at all); the fix is neon_variants.apply(clothes=False)
    nvh, vids = nvar.variants_hidden(b)
    if nvh:
        problems.append({'id': 'variants', 'kind': 'variants', 'level': 'problem', 'who': None, 'n': nvh,
                         'items': ['%08x' % k for k in vids], 'fix': True, 'auto': True})
        plans['variants'] = {'n': nvh}
    if room and len(b) > room:
        problems.append({'id': 'size', 'kind': 'size', 'level': 'problem', 'who': None, 'size': len(b), 'room': room,
                         'fix': False, 'auto': False})
    for p in problems:
        if p['kind'] in ('story', 'watch'):
            plans[p['id']] = {'nth': p['who'], 'items': [int(x, 16) for x in p['items']
                                                         if wards[p['who']][int(x, 16)]['keep'] is None]}
            if p['kind'] == 'story' and SET[p['set']].get('marks'):     # 1.2.7: what it takes out goes back to unmarked
                plans[p['id']]['lower'] = {it: wards[p['who']][it]['ustate'] for it in plans[p['id']]['items']
                                           if (wards[p['who']][it]['ustate'] or 0) & 15}
        elif p['kind'] == 'storymark':
            plans[p['id']] = {'lower': {int(x, 16): st for x, st in zip(p['items'], p['states'])}}
        elif p['kind'] == 'hidden':
            plans[p['id']] = {'nth': p['who'], 'items': [int(x, 16) for x in p['items']]}
    missions = {k: (None if h is None or done is None else h in done) for k, h, _ in MISSIONS}
    stuck = []
    for s in STUCK:
        k = s['key']
        if k == 'other':
            ids = [p['id'] for p in problems if p['kind'] in ('story', 'storymark', 'gearup')]
        elif k == 'modshop':
            ids = [p['id'] for p in problems if p['kind'] == 'tracker']
        elif k == 'hideout':
            ids = [p['id'] for p in problems if p['kind'] == 'watch']
        elif k == 'wardrobe':
            ids = [p['id'] for p in problems if p['kind'] == 'hidden']
        elif k == 'load':
            ids = [p['id'] for p in problems if p['kind'] in ('size', 'broken')]
        elif k == 'kenton':
            ids = [p['id'] for p in problems if p['kind'] == 'kenton']
        elif k == 'full':
            ids = [p['id'] for p in problems if p['kind'] in ('bankrows', 'broken')]
        elif k == 'looks':
            ids = [p['id'] for p in extras if p['kind'] == 'piercings']
        else:
            ids = [p['id'] for p in problems if p['kind'] in ('story', 'storymark', 'gearup') and k in p['blocks']]
        stuck.append({'key': k, 'kind': s['kind'], 'name': MISSION[k][1] if k in MISSION else None,
                      'done': missions.get(k), 'ids': ids})
    order = {'problem': 0, 'tip': 1}
    problems.sort(key=lambda p: (order[p['level']], KINDS.index(p['kind'])))
    count, tips = sum(1 for p in problems if p['level'] == 'problem'), sum(1 for p in problems if p['level'] == 'tip')
    checks = [{'key': k, 'n': sum(1 for p in problems if p['kind'] in kinds),
               'bad': sum(1 for p in problems if p['kind'] in kinds and p['level'] == 'problem')} for k, kinds in CHECKS
              if k != 'size' or room]
    res = {'ok': True, 'size': len(b), 'room': room or None, 'problems': problems, 'checks': checks,
           'score': _score(problems),
           'count': sum(1 for p in problems if p['level'] == 'problem'), 'tips': sum(1 for p in problems if p['level'] == 'tip'),
           'fixable': sum(1 for p in problems if p['auto']), 'missions': missions, 'missionsKnown': done is not None,
           'trackerRemoval': tstate, 'stuck': stuck, 'extras': extras}
    try:
        res['slots'] = W.slots(b)                      # 1.2.7: the inventory meter (rows per character and kind)
    except (M.SaveError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        res['slots'] = []
    return res, plans


# the order cards show the kinds in (problems first, then tips)
KINDS = ('broken', 'size', 'aircraft', 'wheels', 'trunk', 'number', 'gearup', 'story', 'storymark', 'kenton', 'hidden', 'variants', 'tracker',
         'miltrack', 'bankrows', 'piercings', 'watch')


def _world(b, problems, plans, extras):
    """1.2.7 (engine/world_127.py; Save Garage 1.57.1-1.60.0 by NotHGM): the findings of the vendored and ported repairs.
    'kenton': treasures a bulk edit marked before Kenton's missions (world_127 3.). 'bankrows': money rows BuckMe never
    spends (world_127 4.; a tip: BuckMe then shows only what shops can spend; a problem when the inventory is past the
    most Items a save is known to load). 'piercings': stray piercings in Lucia's looks and outfits that the game's
    wardrobe can not take off (Save Garage lookrepair.py, PS5-tested there on 6 Dec 2026): an optional repair in `extras`,
    not a finding (no score, not in Fix all): 73 of the 385 saves here hold such kits, most with nothing to see until a
    hair change, and writing another character's look takes them out too (charlooks). A 'broken' finding of
    Lucia's or Jason's inventory becomes fixable when Save Garage's invrepair.py says that inventory breaks only the rules
    it repairs (rows written twice, Items listed twice, rows under a container that is gone)."""
    kt = W.kenton(b)
    if kt:
        problems.append({'id': 'kenton', 'kind': 'kenton', 'level': 'problem', 'who': None, 'mission': 'kenton',
                         'blocks': [], 'n': kt['treasures'] + kt['ocio'], 'treasures': kt['treasures'], 'ocio': kt['ocio'],
                         'counter': kt['counter'], 'waitingFor': kt['waitingFor'], 'fix': True, 'auto': False, 'trial': True})
        plans['kenton'] = {}
    for nth, x in sorted(W.bankrows(b).items()):
        pid = 'bankrows:%d' % nth
        problems.append({'id': pid, 'kind': 'bankrows', 'level': 'problem' if x['items'] > W.ITEMS_KNOWN else 'tip',
                         'who': nth, 'n': len(x['rows']), 'shown': x['shown'], 'after': x['after'],
                         'fix': True, 'auto': False, 'trial': True})
        plans[pid] = {'nth': nth}
    try:
        import lookrepair
        r = lookrepair.read(b)
    except Exception:                              # a look layout the repair does not read: nothing is said
        r = {'problem': 'layout'}
    if not r.get('problem') and r.get('lucia'):
        acts = [x['action'] for x in r['lucia']]
        extras.append({'id': 'piercings', 'kind': 'piercings', 'level': 'tip', 'who': 0, 'n': acts.count('removed'),
                         'base': acts.count('base'), 'records': len({x['record'] for x in r['lucia']}),
                         'fix': True, 'auto': False, 'trial': True})
        plans['piercings'] = {}
    bad = [p for p in problems if p['kind'] == 'broken' and p['inv'] in (0, 1) and p['what'] in ('dupe', 'registry', 'link')]
    if bad:
        try:
            import invrepair
            ok = {c['key'] for c in invrepair.read(b)['characters'] if c['state'] == 'repairable'}
        except Exception:
            ok = set()
        for p in bad:
            who = ('lucia', 'jason')[p['inv']]
            if who in ok:
                p['fix'] = p['auto'] = True
                p['via'] = 'invrepair'
                plans[p['id']] = {'invrepair': who, 'nth': p['inv'], 'what': p['what']}


def _score(problems):
    """Save health 0-100: a kind of problem costs 20 and 2 more for each further one of it (at most 30), a kind of tip 5;
    never below 5. By kind, so ten trackers do not read as a dead save."""
    lost = 0
    for k in {p['kind'] for p in problems}:
        bad = sum(1 for p in problems if p['kind'] == k and p['level'] == 'problem')
        lost += min(30, 18 + 2 * bad) if bad else 5
    return max(5, 100 - lost)


# What the report lists as checked, each with the finding kinds it covers (the page names them).
CHECKS = (('structure', ('broken',)), ('story', ('story', 'storymark', 'gearup')), ('wardrobe', ('hidden',)), ('variants', ('variants',)), ('cars', ('tracker', 'aircraft', 'trunk', 'number', 'miltrack')),
          ('wheels', ('wheels',)), ('watch', ('watch',)), ('kenton', ('kenton',)), ('bank', ('bankrows',)),
          ('size', ('size',)))


def scan(b, room=None):
    """What Save Doctor finds in save b (bytes): {'ok', 'size', 'room', 'problems': [...], 'checks': [{key, n, bad}],
    'score' (0-100, _score), 'count' (problems), 'tips',
    'fixable' (in Fix all), 'missions': {key: done True/False/None}, 'missionsKnown', 'trackerRemoval', 'stuck': [...]}.
    A save this editor cannot read: {'ok': False, 'error': code}. Never changes anything."""
    try:
        return _read(b, room)[0]
    except M.SaveError as e:
        return {'ok': False, 'error': str(e) or 'layout_changed', 'problems': [], 'count': 0, 'tips': 0, 'fixable': 0}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error):
        return {'ok': False, 'error': 'layout_changed', 'problems': [], 'count': 0, 'tips': 0, 'fixable': 0}


# ---------------------------------------------------------------- writing
def _array(txt, s, e, key):
    k = txt.find(b'"%s":' % key.encode(), s, e)
    q = txt.find(b']', k, e) if k >= 0 else -1
    if k < 0 or q < 0:
        raise DoctorError('layout')
    return txt.rindex(b'[', k, q) + 1, q


def _toks(txt, a, q, n):
    body = txt[a:q]
    vals = body.split(b',') if body else []
    if len(vals) != n:
        raise DoctorError('layout')
    return vals


def _drop_rows(txt, nth, drop, tree=False):
    """Inventory section text `txt` with the rows `drop` {list key: set of row positions} of inventory nth taken out, as
    the game would have written it without them: every column of the list loses those values, the Items entries of the
    removed rows go and later entries of that list move down, and a ParentGuids entry no row hangs under any more goes too
    (every parent index after it, in every list, moves down; Save Garage and engine/neon_vehicles._drop_vehicles do the
    same). A removed row must not be a parent itself; with tree (1.2.7, a gun with its kits and parts) it may be, when
    every row under it goes too: its own ParentGuids entry goes then. Checked against the parsed old section before it
    is returned."""
    inv = M._invs(txt)[nth]
    parents = M._data(inv.get(M.K_PARENTS))
    lists = {lk: inv[lk] for lk in M.LISTS if isinstance(inv.get(lk), dict)}
    nrows = {lk: len(M._data(lst.get(M.K_GUID))) for lk, lst in lists.items()}
    drop = {lk: set(rows) for lk, rows in drop.items() if rows}
    if not drop:
        return txt
    pset = set(parents)
    gone_from, gone_guids = set(), set()
    for lk, rows in drop.items():
        if lk not in lists or any(not 0 <= r < nrows[lk] for r in rows) or len(rows) >= nrows[lk]:
            raise DoctorError('layout')
        g, p = M._data(lists[lk].get(M.K_GUID)), M._data(lists[lk].get(M.K_PARENT))
        for r in rows:
            if g[r] in pset and not tree:
                raise DoctorError('stale_item')
            gone_from.add(p[r])
            gone_guids.add(g[r])
    left = set()
    for lk, lst in lists.items():
        p = M._data(lst.get(M.K_PARENT))
        left |= {v for r, v in enumerate(p) if r not in drop.get(lk, ())}
    gone_par = sorted(x for x in gone_from if x not in left)
    if tree:
        own = {i for i, g in enumerate(parents) if g in gone_guids}
        if own & left:
            raise DoctorError('stale_item')          # a row that stays hangs under a removed one
        gone_par = sorted(set(gone_par) | own)
    fix = lambda v: v - sum(1 for g in gone_par if g < v)
    old = txt
    for lk, lst in lists.items():
        gone = drop.get(lk, set())
        if (not gone and not gone_par) or not nrows[lk]:
            continue
        cols = [c for c, v in lst.items() if isinstance(v, (dict, list))] if gone else [M.K_PARENT]
        for c in cols:
            s, e = M._list_bounds(txt, nth, lk)
            a, q = _array(txt, s, e, c)
            toks = _toks(txt, a, q, nrows[lk])
            if c == M.K_PARENT and gone_par:
                toks = [b'%d' % fix(int(t)) if fix(int(t)) != int(t) else t for t in toks]
            txt = txt[:a] + b','.join(t for r, t in enumerate(toks) if r not in gone) + txt[q:]
    by_list = {M.LISTS.index(lk) + 1: rows for lk, rows in drop.items()}
    q = M._array_end(txt, nth, M.K_ITEMS)
    a = txt.rindex(b'[', 0, q) + 1
    out = []
    for t in txt[a:q].split(b','):
        v = int(t)
        g = by_list.get(v & 15)
        if g:
            if v >> 4 in g:
                continue
            t = b'%d' % (((v >> 4) - sum(1 for x in g if x < v >> 4)) << 4 | (v & 15))
        out.append(t)
    txt = txt[:a] + b','.join(out) + txt[q:]
    if gone_par:
        q = M._array_end(txt, nth, M.K_PARENTS)
        a = txt.rindex(b'[', 0, q) + 1
        toks = txt[a:q].split(b',')
        if len(toks) != len(parents):
            raise DoctorError('layout')
        txt = txt[:a] + b','.join(t for i, t in enumerate(toks) if i not in gone_par) + txt[q:]
    # the check: the parsed result must equal the parsed old section with exactly these changes
    want = json.loads(old)
    winv = want[M.CODE][M._sk(M.SEC_INV)]['$0x789bdd41'][nth]
    for lk in lists:
        gone = drop.get(lk, set())
        for c, col in winv[lk].items():
            vals = col.get('$data') if isinstance(col, dict) else col if isinstance(col, list) else None
            if vals is not None:
                vals[:] = [fix(v) if c == M.K_PARENT else v for r, v in enumerate(vals) if r not in gone]
    reg = winv[M.K_ITEMS].get('$data') if isinstance(winv[M.K_ITEMS], dict) else winv[M.K_ITEMS]
    reg[:] = [(((v >> 4) - sum(1 for x in by_list[v & 15] if x < v >> 4)) << 4 | (v & 15)) if (v & 15) in by_list else v
              for v in reg if not ((v & 15) in by_list and v >> 4 in by_list[v & 15])]
    par = winv[M.K_PARENTS].get('$data') if isinstance(winv[M.K_PARENTS], dict) else winv[M.K_PARENTS]
    par[:] = [g for i, g in enumerate(par) if i not in gone_par]
    if json.loads(txt) != want:
        raise DoctorError('verify_failed')
    return txt


def _take_clothes(txt, nth, items):
    """Take the wardrobe pieces `items` of character nth out (their clothing rows), checked."""
    cl = no._closet(M._invs(txt)[nth], nth)
    if cl is None:
        raise DoctorError('layout')
    rows = [x['row'] for x in cl['rows'] if x['where'] == 'wardrobe' and x['item'] in items and not x['worn']]
    if len(rows) != len(items):
        raise DoctorError('stale_item')
    new = _drop_rows(txt, nth, {no.K_WARD_LIST: set(rows)})
    after = no._closet(M._invs(new)[nth], nth)
    if after is None or after['owned'] != cl['owned'] - set(items) or after['n'] != cl['n'] - len(rows):
        raise DoctorError('verify_failed')
    return new


def _take_guns(txt, items):
    """1.2.7: take Jason's stored guns `items` out, each with every row under it (its kits and their parts), as Save
    Garage's items.remove_guns (1.58.0): only rows of the main list may hang under a gun. Checked."""
    inv = M._invs(txt)[1]
    stored, _ = W.gearup_guns(inv)
    rows = {r for r, it in stored if it in items}
    if not rows:
        raise DoctorError('stale_item')
    drop = W.subtree(inv, {M.K_WEAP_LIST: rows})
    if set(drop) - {M.K_WEAP_LIST, M.K_MAIN} or drop.get(M.K_WEAP_LIST) != rows:
        raise DoctorError('layout')
    new = _drop_rows(txt, 1, drop, tree=True)
    left, carried = W.gearup_guns(M._invs(new)[1])
    if any(it in items for _, it in left):
        raise DoctorError('verify_failed')
    n_old = sum(len(M._data((inv.get(lk) or {}).get(M.K_GUID))) for lk in M.LISTS)
    inv2 = M._invs(new)[1]
    n_new = sum(len(M._data((inv2.get(lk) or {}).get(M.K_GUID))) for lk in M.LISTS)
    if n_old - n_new != sum(len(v) for v in drop.values()):
        raise DoctorError('verify_failed')
    return new


def _untrack(inv_txt, veh_txt, plans):
    """Take the tracker out of each planned car: the tracker words out of its record's parts (record length and CRC
    follow, every other byte as it was) and its tracker row out from under it. Checked."""
    st = nv._state(inv_txt, veh_txt)
    if st['why'] == 'layout':
        raise DoctorError('layout')
    new_veh, done = veh_txt, {}
    for p in plans:
        rec = st['by_key'].get(p['key'])
        if rec is None or not p['words']:
            continue
        parts = nv._parts_of(rec['blob'])
        keep = [x for x in parts if x not in nv.TRACKER_PARTS]
        blob = nv._retuned(rec['blob'], keep)
        old = nv._record_text(p['key'], rec['blob'])
        if new_veh.count(old) != 1:
            raise DoctorError('layout')
        new_veh = new_veh.replace(old, nv._record_text(p['key'], blob))
        done[p['key']] = (blob, keep)
    main_guid = M._data((st['invs'][0].get(M.K_MAIN) or {}).get(M.K_GUID))
    at = {g: r for r, g in enumerate(main_guid)}
    rows = {at[g] for p in plans for g in p['trows']}
    new_inv = _drop_rows(inv_txt, 0, {M.K_MAIN: rows}) if rows else inv_txt
    after = nv._state(new_inv, new_veh)
    if after['why'] != st['why'] or [r['key'] for r in after['recs']] != [r['key'] for r in st['recs']] \
            or after['rows'] != st['rows'] or after['row_keys'] != st['row_keys']:
        raise DoctorError('verify_failed')
    for a, b in zip(st['recs'], after['recs']):
        if a['key'] not in done:
            if a['blob'] != b['blob'] or a['crc'] != b['crc']:
                raise DoctorError('verify_failed')
            continue
        blob, keep = done[a['key']]
        if b['blob'] != blob or not b['sound'] or b['layout'] != a['layout'] or nv._parts_of(b['blob']) != keep \
                or b['model'] != a['model'] or b['spec'] != a['spec'] or b['parked'] != a['parked'] or b['footer'] != a['footer'] \
                or (b['plate'] or nv._raw_plate(b['blob'])) != (a['plate'] or nv._raw_plate(a['blob'])):
            raise DoctorError('verify_failed')
    return new_inv, new_veh


def fix(b, ids, room=None):
    """Fix the problems `ids` (scan()'s ids; an id the save no longer has is skipped, so fixing again changes nothing).
    -> (new bytes, log). Raises DoctorError (nothing written): 'bad_id' for an id of an unknown form, 'cannot_fix' for a
    finding without a fix, 'layout' / 'stale_item' / 'verify_failed' from the checks."""
    ids = [str(x) for x in ids or ()]
    if not ids:
        return b, []
    if not all(ID_FORM.match(x) for x in ids):
        raise DoctorError('bad_id')
    try:
        res, plans = _read(b, room)
    except DoctorError:
        raise
    except M.SaveError as e:
        raise DoctorError(str(e) or 'layout')
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error):
        raise DoctorError('layout')
    by_id = {p['id']: p for p in res['problems'] + res.get('extras', [])}
    todo = []
    for x in dict.fromkeys(ids):
        p = by_id.get(x)
        if p is None:
            continue
        if not p['fix'] or x not in plans:
            raise DoctorError('cannot_fix')
        todo.append(p)
    if not todo:
        return b, []
    # 1.2.7: an inventory Save Garage's invrepair can repair is repaired first, on its own; the rest is fixed on the result
    inv_fix = [p for p in todo if p['kind'] == 'broken' and plans[p['id']].get('invrepair')]
    if inv_fix:
        import featurelib as fl, invrepair
        try:
            b2, _ilog = invrepair.apply(b, {'characters': sorted({plans[p['id']]['invrepair'] for p in inv_fix})})
        except fl.FeatureError:
            raise DoctorError('verify_failed')
        # its inventory section, written back the way this editor writes a save (head, gaps and padding as they were)
        ents0, secs0, gaps0, head0, tail0 = M._load(b)
        e2, s2, *_ = M._load(b2)
        i0 = M._sec(ents0, M.SEC_INV)
        if len(s2) != len(secs0) or any(x != y for n, (x, y) in enumerate(zip(secs0, s2)) if n != i0):
            raise DoctorError('verify_failed')
        secs0[i0] = s2[i0]
        b2 = M._rebuild(head0, [list(e) for e in ents0], secs0, gaps0, tail0)
        left = {p['id'] for p in _read(b2, room)[0]['problems']}
        if any(p['id'] in left for p in inv_fix) or left - set(by_id):
            raise DoctorError('verify_failed')         # each repaired finding is gone and nothing new came
        rest = [p['id'] for p in todo if p not in inv_fix]
        out, log = fix(b2, rest, room) if rest else (b2, [])
        return out, [{'what': 'doctor', 'kind': 'broken', 'id': p['id'], 'part': p['what'], 'inv': p['inv'], 'n': p['n'],
                      'trial': True, 'line': 'inventory %d repaired (%s: %d; rows written twice, Items listed twice or rows '
                      'under a container that is gone)' % (p['inv'], p['what'], p['n'])}
                     for p in inv_fix] + log
    ents, secs, gaps, head, tail = M._load(b)
    i_inv, i_veh = M._sec(ents, M.SEC_INV), M._sec(ents, M.SEC_VEH)
    old = list(secs)
    log = []
    clothes = {0: set(), 1: set()}
    for p in todo:
        if p['kind'] in ('story', 'watch'):
            clothes[p['who']] |= set(plans[p['id']]['items'])
    txt = _fix_broken(secs[i_inv], [plans[p['id']] for p in todo if p['kind'] == 'broken'])
    for nth in (0, 1):
        if clothes[nth]:
            txt = _take_clothes(txt, nth, clothes[nth])
    if any(p['kind'] == 'gearup' for p in todo):     # 1.2.7: Jason's stored Gear Up longarms
        txt = _take_guns(txt, set(plans['gearup']['items']))
    cars = [plans[p['id']] for p in todo if p['kind'] == 'tracker']
    veh = secs[i_veh]
    if cars:
        txt, veh = _untrack(txt, veh, cars)
    wheels = [plans[p['id']] for p in todo if p['kind'] in ('wheels', 'aircraft')]
    if wheels:
        veh = _rewheel(txt, veh, wheels)
    try:                                         # 1.2.7 (Trial): trunk rows and the aircraft / military trackers
        trunk = [plans[p['id']] for p in todo if p['kind'] == 'trunk']
        if trunk:
            txt = vdoc.give_trunks(txt, veh, trunk)
        mil = [plans[p['id']] for p in todo if p['kind'] == 'miltrack']
        if mil:
            veh = vdoc.untrack_mil(veh, txt, mil)
        num = [plans[p['id']] for p in todo if p['kind'] == 'number']
        if num:
            veh = vdoc.renumber(veh, txt, num)
    except M.SaveError as e:
        raise DoctorError({'layout_changed': 'layout'}.get(str(e), str(e) or 'layout'))
    states = {}
    for p in todo:
        if p['kind'] == 'hidden':
            states.update({it: (0, nvar.OWNED) for it in plans[p['id']]['items']})
        lower = plans[p['id']].get('lower') if p['kind'] in ('story', 'storymark') else None
        for it, st in (lower or {}).items():         # 1.2.7: Bird in the Hand's garments back to "not given yet"
            states[it] = (st, st & ~15)
    lists = _relist(ents, secs, states) if states else {}
    if i_inv in lists or i_veh in lists:
        raise DoctorError('layout')
    secs[i_inv], secs[i_veh] = txt, veh
    for n, t in lists.items():
        secs[n] = t
    out = M._rebuild(head, [list(e) for e in ents], secs, gaps, tail)
    # read again: every other section byte for byte, and each fixed problem gone (or only its kept part left)
    e2, s2, *_ = M._load(out)
    if len(e2) != len(ents) or any(a[0] != c[0] for a, c in zip(ents, e2)):
        raise DoctorError('verify_failed')
    for n, (a, c) in enumerate(zip(old, s2)):
        if n not in (i_inv, i_veh) and a != c and lists.get(n) != c:
            raise DoctorError('verify_failed')
    if any(p['kind'] == 'variants' for p in todo):   # 0.7.4: last, on the finished save; neon_variants checks its own work
        try:
            out, _vlog = nvar.apply(out, clothes=False)
        except M.SaveError:
            raise DoctorError('verify_failed')
    # 1.2.7: the world repairs, each on the finished save and each checking its own work (world_127, Save Garage's
    # lookrepair): only their own sections change
    wlog = {}
    try:
        if any(p['kind'] == 'kenton' for p in todo):
            out, wlog['kenton'] = W.kenton_back(out)
        banks = [plans[p['id']]['nth'] for p in todo if p['kind'] == 'bankrows']
        if banks:
            out, wlog['bankrows'] = W.bankrows_apply(out, banks)
        if any(p['kind'] == 'piercings' for p in todo):
            import lookrepair
            out, wlog['piercings'] = lookrepair.apply(out)
    except M.SaveError as e:                         # featurelib.FeatureError is a SaveError too
        raise DoctorError(str(e) if str(e) in ('stale_item', 'layout') else 'verify_failed')
    again = _read(out, room)[0]
    left = {p['id']: p for p in again['problems'] + again.get('extras', [])}
    for p in todo:
        q = left.get(p['id'])
        if q is None:
            continue
        # still listed: only a clothing finding may stay, holding exactly the pieces that were kept (worn, in an outfit)
        if p['kind'] in ('tracker', 'wheels', 'aircraft', 'trunk', 'number', 'miltrack', 'broken', 'hidden', 'variants', 'gearup', 'storymark', 'kenton',
                         'bankrows', 'piercings') or q['take'] or q['n'] != p['kept']:
            raise DoctorError('verify_failed')
    before = {p['id'] for p in res['problems']}
    if any(p['id'] not in before for p in again['problems']):
        raise DoctorError('verify_failed')           # a fix never makes a new finding
    for p in todo:
        if p['kind'] == 'tracker':
            log.append({'what': 'doctor', 'kind': 'tracker', 'id': p['id'], 'car': p['car'], 'words': p['words'],
                        'rows': p['rows'], 'trial': True})
        elif p['kind'] in ('wheels', 'aircraft'):
            log.append({'what': 'doctor', 'kind': p['kind'], 'id': p['id'], 'car': p['car'], 'trial': True})
        elif p['kind'] == 'trunk':
            log.append({'what': 'doctor', 'kind': 'trunk', 'id': p['id'], 'car': p['car'], 'size': p['size'], 'trial': True})
        elif p['kind'] == 'miltrack':
            log.append({'what': 'doctor', 'kind': 'miltrack', 'id': p['id'], 'car': p['car'], 'words': p['words'], 'trial': True})
        elif p['kind'] == 'number':
            log.append({'what': 'doctor', 'kind': 'number', 'id': p['id'], 'car': p['car'], 'changed': p['change'], 'trial': True})
        elif p['kind'] == 'broken':
            log.append({'what': 'doctor', 'kind': 'broken', 'id': p['id'], 'part': p['what'], 'inv': p['inv'], 'n': p['n'],
                        'trial': True})
        elif p['kind'] == 'variants':
            log.append({'what': 'doctor', 'kind': 'variants', 'id': p['id'], 'shown': p['n'], 'trial': True})
        elif p['kind'] == 'hidden':
            log.append({'what': 'doctor', 'kind': 'hidden', 'id': p['id'], 'who': WHO[p['who']], 'shown': p['n'],
                        'trial': True})
        elif p['kind'] == 'gearup':
            log.append({'what': 'doctor', 'kind': 'gearup', 'id': p['id'], 'who': 'Jason', 'removed': p['n'], 'trial': True,
                        'line': "Jason - %d stored longarm(s) taken out, so Gear Up's shop has one to sell" % p['n']})
        elif p['kind'] == 'storymark':
            log.append({'what': 'doctor', 'kind': 'storymark', 'id': p['id'], 'set': p['set'], 'lowered': p['n'], 'trial': True,
                        'line': '%d Bird in the Hand garment(s) marked "not given yet" again' % p['n']})
        elif p['kind'] == 'kenton':
            x = wlog.get('kenton') or {}
            log.append({'what': 'doctor', 'kind': 'kenton', 'id': p['id'], 'trial': True, 'treasures': x.get('treasures'),
                        'ocio': x.get('ocio'), 'counter': x.get('counter'),
                        'line': "Kenton's treasures put back at their wrecks (%s treasures, %s N.S. del Ocio pickups)"
                                % (x.get('treasures'), x.get('ocio'))})
        elif p['kind'] == 'bankrows':
            x = next((y for y in wlog.get('bankrows') or () if y['inv'] == p['who']), {})
            log.append({'what': 'doctor', 'kind': 'bankrows', 'id': p['id'], 'who': WHO[p['who']], 'trial': True,
                        'rows': x.get('rows'), 'shown': [x.get('shownFrom'), x.get('shownTo')],
                        'items': [x.get('itemsFrom'), x.get('itemsTo')],
                        'line': '%s - %s unused bank rows taken out (Items %s -> %s; BuckMe shows %s, all of it can be spent)'
                                % (WHO[p['who']], x.get('rows'), x.get('itemsFrom'), x.get('itemsTo'), x.get('shownTo'))})
        elif p['kind'] == 'piercings':
            log.append({'what': 'doctor', 'kind': 'piercings', 'id': p['id'], 'who': 'Lucia', 'trial': True,
                        'line': "Lucia - %d stray piercing(s) taken out of her looks and outfits" % p['n']})
        else:
            log.append({'what': 'doctor', 'kind': p['kind'], 'id': p['id'], 'who': WHO[p['who']], 'set': p.get('set'),
                        'removed': p['take'], 'kept': p['kept'], 'trial': True})
    return out, log


def tracker_cars(b):
    """0.6.5: the player's cars with a tracker, exactly scan()'s 'tracker' findings (only the car list is read). [] when
    the save has no car list or a layout this does not read.
    2.1.5 (Trial; Save Garage's Discord #vehicle-support: "military tracker on the tank, the Lazer, the Valkyrie", a wanted
    level that never goes): and after them scan()'s 'miltrack' findings, the aircraft and military vehicles whose record
    holds the aircraft or military tracker word (vehicle_doctor.mil_trackers: on the 404 saves on the owner's PC 74, every
    one fixable), with 'rows' 0 (that tracker is a word only). So Remove car trackers (money.tracker_items, untrack_all)
    names them and takes the word out of them too, with fix()'s own checks (vehicle_doctor.untrack_mil)."""
    try:
        ents, secs, _, _, _ = M._load(b)
        st = nv._state(secs[M._sec(ents, M.SEC_INV)], secs[M._sec(ents, M.SEC_VEH)])
        return _cars(st, False)[0] + [dict(p, rows=0) for p in vdoc.mil_trackers(st)[0]]
    except (M.SaveError, ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error):
        return []


def untrack_all(b, room=None):
    """0.6.5 (the owner, 2026-12-06: "tracker removal is confirmed not working by our users ... remove tracker is very
    important"): take the tracker out of every car fix() can take it out of, all at once, with fix()'s checks (Save
    Garage 1.50.0 "Remove tracker", engine/garage.py REMOVE TRACKER: the tracker words out of the car's record and its
    tracker row out from under it, PS5-tested there on 5 Dec 2026). -> (new bytes, log); (b, []) when no car has one.
    2.1.5: the aircraft and military vehicles of tracker_cars too (their 'miltrack' ids: the word out, Trial)."""
    ids = [p['id'] for p in tracker_cars(b) if p['fix']]
    return fix(b, ids, room) if ids else (b, [])


def fix_all(b, room=None):
    """Every finding "Fix all" covers (auto): fix(b, those ids)."""
    res = scan(b, room)
    if not res.get('ok'):
        raise DoctorError(res.get('error') or 'layout')
    return fix(b, [p['id'] for p in res['problems'] if p['auto']], room)
