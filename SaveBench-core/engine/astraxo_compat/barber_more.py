# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""More beards for Jason (2026-12-14, Trial; by lm3dptfy): beard kits Save Garage's Barber (sgx/barber.py) already knows as
beards (its EXPLORER_BEARDS, so it reads and swaps them like a story beard: the kit only, in each look with hair, read back
after writing) but doesn't offer, because nothing named them. Mic's GTA VI Explorer (six.mics.dev, used with Mic's OK,
2026-12-14) lists every street ped's wardrobe pieces with their item ids (data/street_parts.json): that names 63 of them,
and the 6 worn kits Save Garage learnt from game saves (BEARD_WORN) have exactly the ids it gives, so the names hold.
The 7 already offered (the story beards) are left out here; 56 remain. Model names are the game's file names; the page
groups them by type ('group') with a drop-down. No picture: none of these is sold anywhere. Not tried on a PS5."""
import re
import threading

CREDIT = 'Item ids: GTA VI Explorer by Mic (six.mics.dev)'

# kit id -> the beard's model file in the game (six.mics.dev street ped pieces)
BEARDS = {
    'e2732b43': 'beardbandholz_mr1_000_straight_l05_n', '8196da4d': 'beardbox_mr1_000_curly_l02_m',
    '3b5f82c5': 'beardbox_mr1_000_curly_l04_n', 'ce2f0e77': 'beardbox_mr1_001_straight_l03_n',
    'f79c3c72': 'beardbox_mr1_003_straight_l03_n', 'f6da3b55': 'beardbox_mr1_004_curly_l04_n',
    '1f3d58e4': 'beardchops_mr1_000_straight_l02_n', '03f525d9': 'beardchops_mr1_001_curly_l02_m',
    'c845a4df': 'beardducktail_mr1_000_straight_l04_n', '006072ef': 'bearddutch_mr1_001_straight_l03_n',
    '119d2204': 'beardfull_mr1_000_straight_l04_m', 'aea95cf0': 'beardfull_mr1_000_straight_l04_m',
    '5feee44b': 'beardfull_mr1_000_straight_l06_m', '890c09a6': 'beardfull_mr1_001_wavy_l05_m',
    'a9fd96f8': 'beardfull_mr1_004_straight_l03_m', '7c1cedde': 'beardfull_mr1_005_wavy_l05_n',
    'a82b6467': 'beardfull_mr1_006_curly_l04_m', '121e4c56': 'beardfull_mr1_012_curly_l04_n',
    'f3b1c4c8': 'beardfull_mr1_014_curly_l05_n', '8c39328b': 'beardfull_mr1_015_curly_l07_n',
    '505e2cdc': 'beardfull_mr1_016_straight_l03_m', 'c768ba2d': 'beardfull_mr1_021_straight_l05_m',
    '0ac765dd': 'beardgoatee_mr1_000_wavy_l04_m', '54c2f03c': 'beardgoatee_mr1_001_straight_l02_n',
    '9690ea0f': 'beardgoatee_mr1_004_straight_l04_m', '282cf3df': 'beardgoatee_mr1_005_straight_l04_n',
    '860f28c2': 'beardgoatee_mr1_007_wavy_l02_m', '5397e557': 'beardgoatee_mr1_008_straight_l02_n',
    '1adac792': 'beardgoatee_mr1_009_curly_l02_n', 'd504f07a': 'beardgoatee_mr1_011_wavy_l04_n',
    '36e0cee5': 'beardgoatee_mr1_013_straight_l03_m', '42597cf3': 'beardgoatee_mr1_014_straight_l04_n',
    '0ca83c85': 'beardgoatee_mr1_015_curly_l03_m', 'ec60a18c': 'beardgoatee_mr1_021_straight_l01_n',
    '0d89aa50': 'beardpencil_mr1_000_straight_l01_n', '9ce0fb76': 'beardpencil_mr1_001_straight_l02_n',
    '1071ee71': 'beardsoulpatch_mr1_000_straight_l02_n', '9d63a2c2': 'beardstache_mr1_000_straight_l02_n',
    'f3f5a5a6': 'beardstache_mr1_001_straight_l04_n', '3abdf0e7': 'beardstache_mr1_002_straight_l03_n',
    '9aa1c6e6': 'beardstache_mr1_004_straight_l02_n', 'e7500cbd': 'beardstache_mr1_005_wavy_l01_m',
    'ca49803a': 'beardstache_mr1_009_straight_l04_n', '545616ca': 'beardstache_mr1_011_straight_l03_n',
    'f62e4ddb': 'beardstrip_mr1_000_straight_l03_n', 'f5c74a48': 'beardstubble_mr1_000_straight_l02_m',
    'ad47cbfb': 'beardstubble_mr1_002_straight_l02_n', '29cc4614': 'beardstubble_mr1_005_straight_l03_n',
    'f7ca2b30': 'beardvandyke_mr1_001_straight_l04_n', 'bb2786a7': 'beardvandyke_mr1_002_wavy_l05_n',
    '0e44a60a': 'cs_billy_beardgoatee_mr1_000_straight_l02_n', '06633054': 'cs_cal_beardstubble_mr1_000_straight_l04_m',
    'f201ec08': 'cs_danny_beardstache_mr1_000_straight_l02_n', 'ec5416fc': 'cs_morris_beardgoatee_mr1_000_wavy_l03_n',
    '3da96383': 'u_m_m_tower_able_00_bearddutch_mr1_000_curly_l05_n', '97901d39': 'u_m_m_tower_able_00_bearddutch_mr1_000_curly_l05_n',
}
TYPES = {'bandholz': 'Bandholz beard', 'box': 'Box beard', 'chops': 'Mutton chops', 'ducktail': 'Ducktail beard',
         'dutch': 'Dutch beard', 'full': 'Full beard', 'goatee': 'Goatee', 'pencil': 'Pencil moustache',
         'soulpatch': 'Soul patch', 'stache': 'Moustache', 'strip': 'Chin strip', 'stubble': 'Stubble', 'vandyke': 'Van Dyke'}
WHOSE = {'cs_billy': "Billy's", 'cs_cal': "Cal's", 'cs_danny': "Danny's", 'cs_morris': "Morris's", 'u_m_m_tower_able_00': "Tower guard's"}


def entries():
    """The offer entries, in the barber's shape for a story kit (no inventory row, the kit itself worn), each with
    'group' (its type: the page's drop-down) and 'file' (the model). Names: "Goatee 05 · straight", "Billy's goatee";
    the same name twice or more gets a, b, c in model then id order."""
    out = []
    for kit, model in sorted(BEARDS.items(), key=lambda x: (x[1], x[0])):
        who, kind, num, hair = re.fullmatch(r'(?:(.+)_)?beard([a-z]+)_mr1_(\d{3})_([a-z]+)_l\d\d_[mn]', model).groups()
        group = TYPES[kind]
        name = '%s %s' % (WHOSE[who], group[0].lower() + group[1:]) if who else '%s %02d · %s' % (group, int(num), hair)
        out.append({'id': kit, 'name': name, 'source': 'more', 'row': False, 'model': kit, 'wears': kit, 'tested': False,
                    'group': group, 'file': model})
    for o in out:
        twins = [x['id'] for x in out if x['name'] == o['name']]
        if len(twins) > 1:
            o['twin'] = 'abcdef'[twins.index(o['id'])]
    for o in out:
        o['name'] += (' ' + o.pop('twin')) if 'twin' in o else ''
    return out


def extend(BB):
    """Adds the beards to Save Garage's Barber, once: its offer (what /api/barber shows), BY_ID (what apply accepts) and
    NAMES (what read calls a worn one). Only kits it already reads as Jason's beards, never one it offers already."""
    with _ONCE:                          # two questions of the page at once: still added once
        if not getattr(BB, '_more_beards', False):
            _extend(BB)


_ONCE = threading.Lock()


def _extend(BB):
    have = {x['id'] for x in BB.OFFER['jason']['beard']}
    for o in entries():
        if o['id'] in have or int(o['id'], 16) not in BB.BEARD_KITS:
            continue
        BB.OFFER['jason']['beard'].append(o)
        BB.BY_ID['jason']['beard'][o['id']] = o
        BB.NAMES.setdefault(o['id'], o['name'])
    BB._more_beards = True
