# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Weapons for 0.4.0 (the Neon Tide port): read a character's guns with their kits, parts, finishes and ammo; add catalog
guns built from their stock kit with picked parts and named finishes; add or wear a finish on a gun the character has;
raise ammo; undo exactly what an edit added. A new module: engine/money.py is used (its _load, _rebuild, _sec, _sk,
_data, _at, _members, _fresh, _used_guids ...) and never changed.

THE FORMAT (inventory section 0xd3f59a5e, $0x7a47cb05.$0xd3f59a5e.$0x789bdd41[n], n = 0 Lucia, 1 Jason)
  - weapon_container: one main-list row (item joaat('weapon_container'), slot joaat('slotid_weapon_container')).
    - a gun: one row of the weapons list $0xc500ddf4 (list 3, exactly the 14 WEAPON_COLUMNS), slot slotid_owned_weapons_0,
      registered in Items $0xabb1e011 as (row << 4) | 3;
      - its kits: main-list rows under the gun (the stock kit, and every named finish as one more kit row in the same kit
        slot); exactly ONE kit of a gun has flag true: the one in use;
        - the parts: main-list rows under the stock kit, flag true = fitted (at most one per slot), false = owned spare;
          a finish kit has no parts.
  - ammo: one main-list row per type under the character root (the one row of list 5), slot slotid_ammo, qty = rounds.
  - every row of lists 1..5 is registered once in Items as (row << 4) | list; a parent column holds an index into
    ParentGuids $0xd558e4da, and a guid is put there when it first gets a child, never left without one.
  - OwnedWeaponsHistory $0x62edb0ef: [{"$data":"0x%08x"}...], lowercase weapon items, strictly ascending.
Evidence: Neon Tide 0.5.18 save.rs (parse_arsenal, inventory_meta, with_edits, add_main_row, catalog_kit) and the guns
research's invariants on 143 distinct decrypted saves / 286 inventories (notes/weapons.md); re-checked by
engine/test_neon_weapons.py on copies of real saves (testdata/weapons).

WHAT IS GAME EVIDENCE (notes/weapons.md "Evidence"): gun_kits.json, built by engine/build_gun_kits.py from the clean
decrypted saves on this PC (the super-save family and every save our editor wrote left out by sha256; every row our
editor added, or that first appears in the super-save family, left out by guid). It says, per weapon, which stock kit the
game writes for each character, which parts the game puts in which slot, and which finishes the game puts under it. Neon
Tide's tables (weapons.json) come second: where the game's rows contradict them, the game wins (a part in another slot
or under another weapon, a finish under another weapon: PART_MOVES / PART_DROPS / PART_UNSEEN / FINISH_MOVES, and the
same rule in part_options / finishes_of), and Neon Tide's 'seen' flag never clears a Trial for such an entry.
FAIL CLOSED: without gun_kits.json (missing or broken) nothing new is built (gunkit_row None, 'catalog_missing'); only an
explicit kits argument (the owner build) overrides that. TRIALS: a kit, part or finish the game never wrote that way and
the owner's PS5 test has not passed (engine/tested.json) is a trial; add()/edit_section() refuse it ('trial_not_allowed')
unless allow_trial=True (the owner build), and the receipt names every trial it wrote.

Ideas taken from Neon Tide 0.5.18 (GPL-3.0-or-later, https://github.com/NeonTideVI/neon-tide), written anew here
(NOTICE.md):
  - the new weapon row template, its kit under the gun row and the parts under the kit:
    neon-save-editor/src/save.rs, Save::with_edits ("Weapons copied from the other character ...") and add_main_row;
  - a picked part takes the place of the stock part of its slot, or is added when the kit has none there:
    save.rs, catalog_kit (we REFUSE a part the catalog does not list; Neon Tide skips it silently);
  - a named finish is one more kit row under the gun, in the slot of its kits, with no parts; wearing it flips the kit
    flags so only it is true: save.rs, Save::with_edits ("Named finishes") and Save::can_finish;
  - the sorted insert into OwnedWeaponsHistory: save.rs, Save::with_edits;
  - the layout guards (14 columns of one length, list-3 rows registered as rows 0..n-1, history strictly ascending,
    one weapon_container, a gun the character has no row of): save.rs, parse_arsenal, inventory_meta, can_add_weapon;
  - ammo is one row per type under the character, never written as 0: save.rs, with_edits ("Ammunition"), parse_arsenal;
  - weapon kinds and their ammo: neon-save-editor/src/weapons.rs, kind(); part slots and names: weapons.rs MODS and
    SLOTS; finish names and owners: weapons.rs, kit_name() and finishes() (as extracted into engine/neon/weapons.json by
    tools/neon_extract.py), corrected by the game's rows as above.
Where we differ from Neon Tide (evidence in notes/weapons.md): stock kits, part slots and finish owners come from
game-written saves first (derive_game_kits / engine/gun_kits.json), Neon Tide's tables only where the game's rows say
nothing; no 4,095 item cap (the game loads 5,832; ITEMS_MAX); full loads are our money.AMMO_CAP (game-written maxima);
the trial gate; undo().
"""
import bisect, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
# SaveBench: keep astraxo_compat isolated; do not insert HERE into sys.path (would shadow native Save Garage money.py).
from . import money# noqa: E402
from .money import SaveError, joaat                # noqa: E402

# ---- the layout ----
INV_PATH = (money.CODE, money._sk(money.SEC_INV), '$0x789bdd41')
K_MAIN, K_WEAP, K_CHAR = money.K_MAIN, money.K_WEAP_LIST, money.K_SUBLISTS[3]
K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG = (money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT, money.K_QTY,
                                                  money.K_FLAG)
K_ITEMS, K_PARENTS, K_INV_ID, K_HIST = money.K_ITEMS, money.K_PARENTS, '$0x3e226822', '$0x62edb0ef'
LISTS = money.LISTS                               # list ids 1..5: main, cars, weapons, wardrobe, character
MAIN_COLUMNS = (K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG)
# Neon Tide save.rs WEAPON_COLUMNS; the same 14 keys in this order in 286/286 inventories (guns research invariants)
WEAPON_COLUMNS = (K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG, '$0x4b22373a', '$0xc0251e62', '$0x73d707b5',
                  '$0xce559722', '$0x37cd3fc1', '$0xc84eb3e9', '$0x0882cd47', '$0x590ad213')
BOOL_COLUMNS = frozenset((K_FLAG, '$0xc84eb3e9', '$0x0882cd47', '$0x590ad213'))
SLOT_OWNED, SLOT_UNOWNED = money.OWNED_WEAPON_SLOT, money.UNOWNED_WEAPON_SLOT       # 0x7a78c04d, 0x1d2757a5
SLOT_STORAGE, SLOT_TOOL = 0xb0d77466, 0xc4de1c03  # a second copy kept in storage (Locations 0xC0000102/3); tools (unnamed)
SLOT_KIND = {SLOT_OWNED: 'owned', SLOT_UNOWNED: 'unowned', SLOT_STORAGE: 'storage', SLOT_TOOL: 'tool'}
CONTAINER, CONTAINER_SLOT = money.WEAPON_CONTAINER, money.WEAPON_CONTAINER_SLOT
ROOT_ITEM, AMMO_SLOT = money.CHARACTER_ROOT, money.AMMO_SLOT

# ---- limits ----
ITEMS_MAX = 5832        # the most Items the game is known to load (the owner's super save, Lucia); None = no limit
PICKS_MAX = 120         # gun picks in one edit (the draft plan's 'gunkits' pick size)
CREDIT = '(c) GTABase.com'
CREDIT_WIKI = 'via GTA Wiki'            # 2026-12-05: 3 weapon pictures from the GTA Wiki (the owner's permission)
_WIKI_FILE = re.compile(r"https://gta\.wiki/w/File:[A-Za-z0-9._'-]+\.(?:png|jpe?g|webp)")
CREDIT_MICS = 'via six.mics.dev'       # 2026-12-05: weapon pictures from GTA VI Explorer (Mic Scripts, their permission)
_MICS_PAGE = re.compile(r'https://six\.mics\.dev/(?:weapons|props)(?:/[a-z0-9-]+|\?item=[a-z0-9_]+)')


def _credit_of(page):
    """A weapon picture's label from its index.json page: a GTA Wiki File: page = "via GTA Wiki", else GTABase's
    (neon_catalog decides the same way, and serves a picture only when the two agree)."""
    if isinstance(page, str) and _WIKI_FILE.fullmatch(page):
        return CREDIT_WIKI
    return CREDIT_MICS if isinstance(page, str) and _MICS_PAGE.fullmatch(page) else CREDIT


UNDO_VERSION = 1

# ---- kit sources (kit_for), in the order they are used; the ones that carry a Trial badge and need allow_trial ----
#   game        the stock kit the game wrote for this character (gun_kits.json, game rows only)
#   game_other  the one the game wrote for the other character
#   seen        Neon Tide's stock kit, which Neon Tide saw in a game-written save, and no game row contradicts
#   editor      a kit seen only on guns OUR editor added (0.3.x Tier 1 copies of the donor super save), re-saved by the game
#   trial       Neon Tide's stock kit built from the hash names only (or contradicted by the game's rows)
KIT_SOURCES = ('game', 'game_other', 'seen', 'editor', 'trial')
TRIAL_SOURCES = frozenset(('game_other', 'editor', 'trial'))
# A Neon Tide mod that no clean game row holds (222 of the 562 today): its Trial is cleared by Neon Tide's seen flag (the
# draft plan's rule). False makes every such part a Trial until tested.json lists it (Neon Tide's flag was wrong about
# the slot of 4 optics: PART_MOVES).
NT_SEEN_CLEARS_TRIAL = True

# ---- corrections of Neon Tide's tables by the game's own rows (weapons red-team findings 1 and 2) ----
# Counted in the game rows of the 126 clean distinct saves on this PC (engine/build_gun_kits.py: the super-save family and
# every editor output left out by sha256, every row our editor added left out by guid); engine/test_neon_weapons.py checks
# each one against testdata/weapons/gun_kits_pc.json. Applied when weapons.json is loaded, so they hold without
# gun_kits.json too; part_options() and finishes_of() run the same rule on whatever gun_kits.json says. A moved part never
# keeps Neon Tide's seen flag. They are no-ops once tools/neon_extract.py makes the same fix at the source
# (notes/weapons.md, "Source fix").
PART_MOVES = {           # (weapon, part): (slot in Neon Tide weapons.rs MODS, the slot every game row puts it in)
    ('autorifle_carbine_default', 0x8d379dbb): (0x0b2c9ad2, 0xa801cf6d),   # Duke 556 'Dot': Sight -> Optic (8 game rows)
    ('autorifle_special_default', 0xa774730f): (0x07ef6cf5, 0xf208c2f0),   # VF-G1 'Holo': Sight -> Optic (5)
    ('smg_combatpdw_default', 0x0a128596): (0x42d8c40d, 0x9858187f),       # 'Holo': Sight -> Optic (3)
    ('smg_compact_default', 0x5ed6296c): (0x0bd4da2f, 0xff43f038),         # 'Dot': Sight -> Optic. No clean game row holds
}                                                                          # it; all 7 rows anywhere (the super family's,
                                                                           # both variants) are in Optic: so a Trial here
PART_DROPS = {           # (weapon, part): the only weapon game rows put it under, in a slot this weapon does not have
    ('autorifle_assault_default', 0xf4bac2a0): 'autorifle_assault_short',  # Barrel 'Regular 4' (29 game rows)
    ('autorifle_assault_default', 0xcdba5e7a): 'autorifle_assault_short',  # Handguard 'Regular 4' (29)
    ('autorifle_assault_default', 0xfda206a2): 'autorifle_assault_short',  # Muzzle 'Regular 3' (29)
    ('autorifle_assault_default', 0x3a32a110): 'autorifle_assault_short',  # Stock (29; the _short's stock part)
    ('shotgun_double_default', 0xd0095c5c): 'shotgun_double_short',        # Barrel 'Sawed' (2; the _short's stock part)
    ('shotgun_sbs_default', 0xe45a9c68): 'shotgun_sbs_short',              # Barrel 'Sawed' (84; the _short's stock part)
    ('shotgun_semiauto_default', 0x8550178b): 'shotgun_semiauto_short',    # Barrel 'Regular 3' (3)
    ('shotgun_semiauto_default', 0x96728c19): 'shotgun_semiauto_short',    # Magazine 'Short' (3)
    ('smg_compact_default', 0x1ae3c596): 'smg_compact_short',              # Barrel 'Regular 2' (8)
    ('smg_compact_default', 0xe8f5609a): 'smg_compact_short',              # Handguard 'Regular 3' (8)
}
PART_UNSEEN = {          # (weapon, part): game rows hold it only under the _short variant, in a slot both variants have
    ('shotgun_semiauto_default', 0xf414bf6d),                              # (Optic 1cbb0a19: Dot, Dot 3, Holo, Holo 2;
    ('shotgun_semiauto_default', 0x4660e404),                              # 1 game row each): kept in that slot, but
    ('shotgun_semiauto_default', 0x5b2282c2),                              # Neon Tide's seen flag does not clear its
    ('shotgun_semiauto_default', 0x7168af4e),                              # Trial
}
FINISH_MOVES = {         # finish kit: (weapon Neon Tide's finishes() gives it to, the weapon every game row puts it under)
    0x65761b58: ('melee_bat_default', 'melee_bat_metal'),   # Bae-Luxe's Bat: 76 game rows, all on the Aluminum Bat
}

_INT = re.compile(rb'-?(?:0|[1-9][0-9]*)')
_BOOL = re.compile(rb'true|false')
_HIST = re.compile(rb'\{"\$data":"0x([0-9a-f]{8})"\}')
_HIST_S = re.compile(r'0x[0-9a-f]{8}')
_HEX = re.compile(r'(?:0x)?([0-9a-fA-F]{1,8})')


class WeaponError(SaveError):
    """A refused gun edit. str(e) is the bare code, so app.py's Fail('save_' + str(e)) works as for money's errors;
    .detail says what was refused."""

    def __init__(self, code, detail=''):
        super().__init__(code)
        self.code, self.detail = code, detail


def _u(x):
    return x & 0xffffffff


def _hex(x):
    return '%08x' % _u(x)


def _tok(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _json_sha(b):
    """sha256 of the save up to the end of its JSON (']\\r\\n}'): the padding after it is the game's rule, which
    money._rebuild writes, so a save another tool padded wrongly comes back with the same JSON, not the same bytes."""
    ents = money._load(b)[0]
    return _sha(b[:ents[-1][3] + ents[-1][4] + len(money.TAIL)])


# =====================================================================================================================
# Catalog: engine/neon/weapons.json (Neon Tide's data, extracted by tools/neon_extract.py) with the corrections above, the
# weapon pictures, and the game-written evidence (engine/gun_kits.json, see derive_game_kits). Loads once; fails closed
# (ok False, no weapons: nothing can be added).
# =====================================================================================================================
_CAT = {}
_GAME_KITS = {}
_NORM_CACHE = []                # [(document, GameKits)]: the last few explicit documents, normalized once
_TESTED = {}
CLS = {'Pistol': 'pistol', 'Revolver': 'revolver', 'SMG': 'smg', 'Assault rifle': 'assault', 'Tactical rifle': 'tactical',
       'Sporting rifle': 'sporting', 'Shotgun': 'shotgun', 'Sniper rifle': 'sniper', 'Machine gun': 'mg',
       'Launcher': 'launcher', 'Thrown': 'thrown', 'Melee': 'melee', 'Tool': 'tool', 'Sports': 'sports'}


def _engine_dir():
    base = getattr(sys, '_MEIPASS', None)
    return os.path.join(base, 'engine') if base else HERE


def catalog():
    """The weapon catalog, indexed. {'ok', 'version', 'weapons': {hash: weapon}, 'ids': {id or short id: hash},
    'ammo': {hash: ammo}, 'slots': {slot: name}, 'pics': {short id: page}, 'fin_info': {finish kit: {kit, id, name,
    paid, owner}}, 'fin_all': {every finish kit}, 'fixes': [the corrections applied]}."""
    if not _CAT:
        try:
            _CAT.update(_load_catalog(os.path.join(_engine_dir(), 'neon')))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _CAT.clear()
            _CAT.update(ok=False, version=None, weapons={}, ids={}, ammo={}, slots={}, pics={}, fin_info={},
                        fin_all=frozenset(), fixes=[])
    return _CAT


def _load_catalog(neon):
    with open(os.path.join(neon, 'weapons.json'), 'rb') as f:
        raw = f.read()
    d = json.loads(raw)
    pics = {}
    try:
        with open(os.path.join(neon, 'pictures', 'weapons', 'index.json'), encoding='utf-8') as f:
            pics = {k: v.get('page') for k, v in json.load(f).items()
                    if os.path.isfile(os.path.join(neon, 'pictures', 'weapons', k + '.webp'))}
    except (OSError, ValueError, AttributeError):
        pics = {}
    slots = {_u(p['hash']): p['name'] for p in d.get('part_slots') or []}
    ammo = {}
    for h, label, full in money.AMMO_FULL:      # our full loads: the game-written maxima (guns research, ammo_out.txt)
        ammo[_u(h)] = {'hash': _u(h), 'id': None, 'name': label, 'full': full}
    for a in d.get('ammo') or []:
        e = ammo.setdefault(_u(a['hash']), {'hash': _u(a['hash']), 'name': a['name'], 'full': None})
        e['id'] = a['id']
    for e in ammo.values():
        e['cap'] = money.AMMO_CAP.get(e['hash'])
    weapons, ids, by_short = {}, {}, {}
    for w in d['weapons']:
        h = _u(w['hash'])
        if joaat(w['id']) != h:
            raise ValueError('weapon hash')
        short = w['id'][len('weaponspec_'):] if w['id'].startswith('weaponspec_') else w['id']
        st = w.get('stock')
        stock = None
        if st:
            stock = {'kit': _u(st['kit']), 'kit_slot': _u(st['kit_slot']), 'seen': bool(st.get('seen')),
                     'parts': [(_u(p['part']), _u(p['slot'])) for p in st['parts']]}
        options = {}                            # slot -> {part: (name, seen)}
        for m in w.get('mods') or []:
            options.setdefault(_u(m['slot']), {})[_u(m['part'])] = (m.get('name'), bool(m.get('seen')))
        fins, paid = {}, {}
        for f in w.get('finishes') or []:
            (paid if f.get('paid_edition') else fins)[_u(f['kit'])] = {'kit': _u(f['kit']), 'id': f.get('kit_id'),
                                                                        'name': f.get('name')}
        weapons[h] = by_short[short] = {
            'hash': h, 'id': w['id'], 'short': short, 'name': w.get('name') or short, 'kind': w.get('kind'),
            'cls': CLS.get(w.get('kind'), 'other'), 'ammo': _u(joaat(w['ammo'])) if w.get('ammo') else None,
            'stock': stock, 'options': options, 'finishes': fins, 'paid': paid,
            'pic': short if short in pics else None, 'credit': _credit_of(pics.get(short)) if short in pics else None}
        ids[w['id']] = ids[short] = h
    fixes = _apply_fixes(by_short)
    fin_info = {}
    for w in weapons.values():
        for k, f in w['finishes'].items():
            fin_info.setdefault(k, dict(f, paid=False, owner=w['hash']))
        for k, f in w['paid'].items():
            fin_info.setdefault(k, dict(f, paid=True, owner=w['hash']))
    return {'ok': True, 'version': hashlib.sha256(raw).hexdigest()[:8], 'weapons': weapons, 'ids': ids, 'ammo': ammo,
            'slots': slots, 'pics': pics, 'fin_info': fin_info, 'fin_all': frozenset(fin_info), 'fixes': fixes}


def _apply_fixes(by_short):
    """PART_MOVES, PART_DROPS, PART_UNSEEN and FINISH_MOVES on the loaded weapons (in place) -> what was changed.
    Idempotent: an entry that is already right (the source was fixed) changes nothing."""
    fixes = []
    for (short, part), (old, new) in sorted(PART_MOVES.items()):
        w = by_short.get(short)
        o = w['options'] if w else {}
        if part in o.get(old, {}):
            name = o[old].pop(part)[0]
            if not o[old]:
                del o[old]
            o.setdefault(new, {}).setdefault(part, (name, False))      # Neon Tide's seen flag was about the wrong slot
            fixes.append(['part_moved', short, _hex(part), _hex(old), _hex(new)])
    for (short, part), where in sorted(PART_DROPS.items()):
        w = by_short.get(short)
        o = w['options'] if w else {}
        for slot in sorted(s for s, ps in o.items() if part in ps):
            del o[slot][part]
            if not o[slot]:
                del o[slot]
            fixes.append(['part_dropped', short, _hex(part), _hex(slot), where])
    for short, part in sorted(PART_UNSEEN):
        w = by_short.get(short)
        for slot, ps in sorted((w['options'] if w else {}).items()):
            if part in ps and ps[part][1]:
                ps[part] = (ps[part][0], False)
                fixes.append(['part_unseen', short, _hex(part), _hex(slot)])
    for kit, (frm, to) in sorted(FINISH_MOVES.items()):
        a, b = by_short.get(frm), by_short.get(to)
        if a and b and kit in a['finishes']:
            b['finishes'].setdefault(kit, a['finishes'].pop(kit))
            fixes.append(['finish_moved', frm, _hex(kit), to])
    return fixes


def _parse_hex(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return _u(x)
    if isinstance(x, str):
        m = _HEX.fullmatch(x.strip())
        if m:
            return int(m.group(1), 16)
    return None


def weapon(key):
    """A catalog weapon by id ('revolver_long_default' or 'weaponspec_revolver_long_default'), hex ('796a1f2a') or int;
    None when it is not in the catalog."""
    cat = catalog()
    if isinstance(key, str) and key in cat['ids']:
        return cat['weapons'][cat['ids'][key]]
    h = _parse_hex(key)
    return cat['weapons'].get(h) if h is not None else None


def ammo_type(key):
    """A known ammo type by id ('ammo_rifle'), hex or int: {'hash','id','name','full','cap'}, or None."""
    cat = catalog()
    if isinstance(key, str) and not _HEX.fullmatch(key.strip()):
        key = joaat(key.strip())
    h = _parse_hex(key)
    a = cat['ammo'].get(h) if h is not None else None
    return a if a and a.get('cap') else None


def ammo_for(w):
    """The ammo type a catalog weapon shoots (weapons.json, Neon Tide weapons.rs kind()), or None."""
    w = weapon(w) if not isinstance(w, dict) else w
    return ammo_type(w['ammo']) if w and w['ammo'] else None


# ---- game-written evidence ----
def derive_game_kits(saves, label=None, exclude_guids=()):
    """What the game writes, from decrypted saves the game wrote (the caller leaves out whole saves that are not the
    game's: engine/build_gun_kits.py), with every weapon or kit row whose guid is in `exclude_guids` (rows our editor
    added) counted apart as 'editor'. -> the engine/gun_kits.json document:
      {'_meta': {...}, 'weapons': {weapon id (or '0x' + hex when the catalog lacks it): {
          'kits': {'0'|'1': {'kit', 'kit_slot', 'parts': [[part, slot]...], 'kits', 'saves', 'neon_stock', 'sets',
                             'source': 'game' | 'editor', 'game_kits', 'editor_kits'}},
          'parts': [[slot, part]...]   every part a game row holds under a stock kit of this weapon (any slot of the gun),
          'finishes': [kit...]}}}       every named finish a game row holds under this weapon (hex strings).
    The kit per (weapon, character), from the stock kits (the kit that is not a named finish) of owned-slot guns: among
    the game's sets, Neon Tide's stock set when the game wrote exactly that set, else the most common set; only when the
    game wrote none for that character, the most common set of the editor's rows ('source': 'editor', a trial).
    'kits'/'saves' count the chosen set in its own pool; 'game_kits' is its game-only count (0 for 'editor')."""
    cat = catalog()
    fin_all = cat['fin_all']
    ex = frozenset(exclude_guids or ())
    sets, saves_of, parts, fins = {}, {}, {}, {}
    n_saves = n_editor = 0
    for k, b in enumerate(saves):
        try:
            ents, secs, *_ = money._load(b)
            invs = money._invs(secs[money._sec(ents, money.SEC_INV)])
        except (SaveError, ValueError, KeyError, IndexError, TypeError):
            continue
        n_saves += 1
        for nth in (0, 1):
            if nth >= len(invs):
                continue
            inv = invs[nth]
            try:
                m = {c: money._data(inv[K_MAIN][c]) for c in MAIN_COLUMNS}
                wl = {c: money._data(inv[K_WEAP][c]) for c in (K_GUID, K_ITEM, K_SLOT)}
                par = money._data(inv[K_PARENTS])
            except (KeyError, TypeError):
                continue
            kids = {}
            for r, p in enumerate(m[K_PARENT]):
                if 0 <= p < len(par):
                    kids.setdefault(par[p], []).append(r)
            for g, item, slot in zip(wl[K_GUID], wl[K_ITEM], wl[K_SLOT]):
                wh, ed_w = _u(item), g in ex
                n_editor += ed_w
                for kr in kids.get(g, []):
                    kit = _u(m[K_ITEM][kr])
                    sub = kids.get(m[K_GUID][kr], [])
                    ed = ed_w or m[K_GUID][kr] in ex or any(m[K_GUID][c] in ex for c in sub)
                    if kit in fin_all:
                        if not ed:
                            fins.setdefault(wh, set()).add(kit)
                        continue
                    if not ed:
                        parts.setdefault(wh, set()).update((_u(m[K_SLOT][c]), _u(m[K_ITEM][c])) for c in sub)
                    if _u(slot) != SLOT_OWNED:
                        continue
                    fitted = tuple(sorted((_u(m[K_ITEM][c]), _u(m[K_SLOT][c])) for c in sub if m[K_FLAG][c] is True))
                    key = (wh, nth, kit, _u(m[K_SLOT][kr]), fitted)
                    sets.setdefault(key, [0, 0])[ed] += 1
                    saves_of.setdefault(key, (set(), set()))[ed].add(k)
    # The pick per (weapon, character): any game set before any editor set; among them Neon Tide's stock set (the
    # regular part of each slot) when it is there, else the most common. Most common alone would often be the player's
    # own upgraded gun, repeated in every save of one playthrough (Lucia's KZ-59: a 23-part set in 10 saves).
    best = {}
    for key, counts in sets.items():
        wh, nth = key[0], key[1]
        w = cat['weapons'].get(wh)
        st = w['stock'] if w else None
        stock = bool(st) and key[2] == st['kit'] and key[4] == tuple(sorted(st['parts']))
        for pool in (0, 1):
            if counts[pool]:
                rank = (pool == 0, stock, counts[pool], len(saves_of[key][pool]), -len(key[4]), key[4])
                if (wh, nth) not in best or rank > best[(wh, nth)][0]:
                    best[(wh, nth)] = (rank, key, pool)
    out = {}

    def entry(wh):
        w = cat['weapons'].get(wh)
        return out.setdefault(w['id'] if w else '0x' + _hex(wh), {
            'kits': {}, 'parts': sorted([_hex(s), _hex(p)] for s, p in parts.get(wh, ())),
            'finishes': sorted(_hex(x) for x in fins.get(wh, ()))})
    for (wh, nth), (rank, key, pool) in sorted(best.items()):
        entry(wh)['kits'][str(nth)] = {
            'kit': _hex(key[2]), 'kit_slot': _hex(key[3]), 'parts': [[_hex(p), _hex(s)] for p, s in key[4]],
            'kits': sets[key][pool], 'saves': len(saves_of[key][pool]), 'neon_stock': rank[1],
            'sets': sum(1 for x, c in sets.items() if x[:2] == (wh, nth) and c[pool]),
            'source': ('game', 'editor')[pool], 'game_kits': sets[key][0], 'editor_kits': sets[key][1]}
    for wh in sorted(set(parts) | set(fins)):
        entry(wh)
    return {'_meta': {'what': 'what the game writes, per weapon: the stock kit per character (game rows first: Neon '
                              'Tide\'s stock set when the game wrote exactly that set, neon_stock true, else the most '
                              'common fitted set; a set seen only on rows our editor added is source editor), every part '
                              'the game puts in each slot, every finish the game puts under it (neon_weapons.'
                              'derive_game_kits)',
                      'saves': n_saves, 'label': label, 'editor_rows': n_editor, 'exclude_guids': len(ex)},
            'weapons': out}


class GameKits(dict):
    """The game-written evidence in use: {weapon hash: {'kits': {nth: {'kit', 'kit_slot', 'parts': [(part, slot)],
    'kits', 'saves', 'source', 'game_kits'}}, 'parts': {(slot, part)}, 'finishes': {kit}}} for the catalog's weapons, with
    .ok (False: no evidence could be loaded; fail closed), .source ('file' | 'arg' | 'missing'), .part_index {part:
    {(weapon hash, slot)}} and .fin_index {finish kit: {weapon hash}} over every weapon of the document (also those the
    catalog does not list). A dict: the explicit empty document is {} (the owner build's 'use none')."""

    def __init__(self, data=(), ok=True, source='arg', part_index=None, fin_index=None, meta=None):
        super().__init__(data)
        self.ok, self.source, self.meta = ok, source, meta or {}
        self.part_index, self.fin_index = part_index or {}, fin_index or {}


def _norm_kits(doc, source='arg'):
    """gun_kits.json document -> GameKits."""
    out, pidx, fidx = {}, {}, {}
    for wid, e in ((doc or {}).get('weapons') or {}).items():
        w = weapon(wid)
        if w:
            h = w['hash']
        elif isinstance(wid, str) and wid.startswith('0x'):
            h = int(wid, 16)
        else:
            continue
        kits = {}
        for n, k in (e.get('kits') or {}).items():
            kits[int(n)] = {'kit': int(k['kit'], 16), 'kit_slot': int(k['kit_slot'], 16),
                            'parts': [(int(p, 16), int(s, 16)) for p, s in k['parts']], 'kits': k.get('kits'),
                            'saves': k.get('saves'), 'source': k.get('source', 'game'),
                            'game_kits': k.get('game_kits', k.get('kits'))}
        parts = {(int(s, 16), int(p, 16)) for s, p in e.get('parts') or []}
        fins = {int(x, 16) for x in e.get('finishes') or []}
        for s, p in parts:
            pidx.setdefault(p, set()).add((h, s))
        for f in fins:
            fidx.setdefault(f, set()).add(h)
        if w:
            out[h] = {'kits': kits, 'parts': parts, 'finishes': fins}
    return GameKits(out, True, source, pidx, fidx, (doc or {}).get('_meta'))


def game_kits(kits=None):
    """The game-written evidence in use, as GameKits:
      - kits given (a derive_game_kits document, or {} = use none, Neon Tide's kits only): that, explicitly (ok);
      - else engine/gun_kits.json (built by engine/build_gun_kits.py, see notes/weapons.md);
      - else ok False: nothing new is built (fail closed, the draft plan's A).
    A document is read once per object (the last few are kept): pass a new object after changing one."""
    if isinstance(kits, GameKits):
        return kits
    if kits is not None:
        if not isinstance(kits, dict):
            raise TypeError('kits: a gun_kits.json document')
        if not kits:
            return GameKits()
        for doc, gk in _NORM_CACHE:
            if doc is kits:
                return gk
        gk = _norm_kits(kits, 'arg')
        _NORM_CACHE[:] = ([(kits, gk)] + _NORM_CACHE)[:6]
        return gk
    if 'gk' not in _GAME_KITS:
        try:
            with open(os.path.join(_engine_dir(), 'gun_kits.json'), encoding='utf-8') as f:
                gk = _norm_kits(json.load(f), 'file')
            if not gk:
                raise ValueError('gun_kits.json holds no catalog weapon')
            _GAME_KITS['gk'] = gk
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _GAME_KITS['gk'] = GameKits(ok=False, source='missing')
    return _GAME_KITS['gk']


def _contradicted(w, parts, gk):
    """(part, slot) pairs of a kit that the game's rows say do not go there: the part is in game rows, never in that slot
    of that weapon."""
    return [(p, s) for p, s in parts if p in gk.part_index and (w['hash'], s) not in gk.part_index[p]]


def kit_for(w, nth, kits=None):
    """How a new gun is built for character nth: {'kit', 'kit_slot', 'parts': [(part, slot)], 'source', 'kits', 'saves',
    'trial'} or None. source (KIT_SOURCES, in this order): 'game' = the stock kit the game wrote for this character;
    'game_other' = the one it wrote for the other character; 'seen' = Neon Tide's stock kit, seen by Neon Tide in a
    game-written save and not contradicted by the game's rows here; 'editor' = a kit seen only on guns our editor added;
    'trial' = Neon Tide's stock kit otherwise. trial: the source carries a Trial badge (TRIAL_SOURCES)."""
    w = weapon(w) if not isinstance(w, dict) else w
    if not w:
        return None
    gk = game_kits(kits)
    ks = (gk.get(w['hash']) or {}).get('kits') or {}

    def mine(k, src):
        return {'kit': k['kit'], 'kit_slot': k['kit_slot'], 'parts': list(k['parts']), 'source': src, 'kits': k['kits'],
                'saves': k['saves'], 'trial': src in TRIAL_SOURCES}
    for n, src in ((nth, 'game'), (1 - nth, 'game_other')):
        if n in ks and ks[n]['source'] == 'game':
            return mine(ks[n], src)
    st = w['stock']
    nt = None
    if st:
        src = 'seen' if st['seen'] and not _contradicted(w, st['parts'], gk) else 'trial'
        nt = {'kit': st['kit'], 'kit_slot': st['kit_slot'], 'parts': list(st['parts']), 'source': src, 'kits': None,
              'saves': None, 'trial': src in TRIAL_SOURCES}
        if src == 'seen':
            return nt
    for n in (nth, 1 - nth):
        if n in ks:
            return mine(ks[n], 'editor')
    return nt


def part_options(w, nth=0, kits=None):
    """Every part a gun may be built with: {slot: {part: {'name', 'trial', 'game'}}}.
      - Neon Tide's mods (weapons.json, PART_MOVES / PART_DROPS / PART_UNSEEN applied), placed by the game's rows:
          * the game's rows hold the part under this weapon: in the slot(s) they use ('game' True, no trial);
          * they hold it only under other weapons (a _short variant): in such a slot when this weapon has that slot too,
            as a trial; else it is left out (refused as not_in_catalog);
          * no game row holds it: where Neon Tide lists it, trial unless Neon Tide saw it (the draft plan's rule);
      - the parts of the gun's kit (kit_for) and of Neon Tide's stock kit, unless the game's rows put them elsewhere.
    trial: no game row holds it there under this weapon, and no uncontradicted Neon Tide sighting either."""
    w = weapon(w) if not isinstance(w, dict) else w
    if not w:
        return {}
    gk = game_kits(kits)
    seen = (gk.get(w['hash']) or {}).get('parts') or set()
    idx = gk.part_index
    mine_slots = set(w['options']) | {s for s, _ in seen} | {s for _, s in (w['stock'] or {}).get('parts') or []}
    out = {}

    def put(slot, part, name, trial):
        game = (slot, part) in seen
        e = out.setdefault(slot, {}).get(part)
        if e is None:
            out[slot][part] = {'name': name, 'trial': trial and not game, 'game': game}
        else:
            e['trial'] = e['trial'] and trial and not game
            e['name'] = e['name'] if e['name'] is not None else name

    def where(slot, part, nt_seen):
        """[(slot, trial)] where this weapon offers a Neon Tide mod listed in `slot` ([] = not at all)."""
        if (slot, part) in seen or part not in idx:
            return [(slot, not (nt_seen and NT_SEEN_CLEARS_TRIAL))]
        here = sorted(s for x, s in idx[part] if x == w['hash'])
        if here:                                        # the game puts it in another slot of this weapon
            return [(s, False) for s in here]
        return [(s, True) for s in sorted({s for _, s in idx[part]} & mine_slots)]   # only under a sibling gun
    for slot, parts in w['options'].items():
        for part, (name, nt_seen) in parts.items():
            for s, trial in where(slot, part, nt_seen):
                put(s, part, name, trial)
    kit = kit_for(w, nth, gk)
    for part, slot in (kit or {}).get('parts') or []:
        if (slot, part) in seen or part not in idx:
            put(slot, part, part_name(w, slot, part), kit['source'] not in ('game', 'game_other', 'seen'))
    if w['stock']:
        bad = set(_contradicted(w, w['stock']['parts'], gk))
        for part, slot in w['stock']['parts']:
            if (part, slot) not in bad:
                put(slot, part, part_name(w, slot, part), not w['stock']['seen'] or bool(bad))
    return out


def _kit_max(h):
    try:
        from . import world_127
        return world_127.kit_max(h)
    except ImportError:
        return 3


def finishes_of(w, kits=None):
    """The named finishes offered for weapon w: {kit: {'kit', 'id', 'name', 'game'}}: weapons.json's (FINISH_MOVES
    applied) minus those the game's rows put only under other weapons, plus every finish the game's rows put under w.
    Paid-edition finishes are never offered (Neon Tide offers none). game: a game row holds it under this weapon; the
    others are trials until engine/tested.json lists them."""
    w = weapon(w) if not isinstance(w, dict) else w
    if not w:
        return {}
    gk, info = game_kits(kits), catalog()['fin_info']
    mine = (gk.get(w['hash']) or {}).get('finishes') or set()
    out = {}
    for k, f in w['finishes'].items():
        owners = gk.fin_index.get(k) or set()
        if owners and w['hash'] not in owners:
            continue
        out[k] = {'kit': k, 'id': f['id'], 'name': f['name'], 'game': w['hash'] in owners}
    for k in sorted(mine):
        f = info.get(k)
        if k not in out and f and not f['paid']:
            out[k] = {'kit': k, 'id': f['id'], 'name': f['name'], 'game': True}
    return out


def part_name(w, slot, part):
    """A part's name (weapons.json, Neon Tide weapons.rs MODS): in that slot of the weapon, else in any slot of it."""
    w = weapon(w) if not isinstance(w, dict) else w
    if not w:
        return None
    if slot in w['options'] and part in w['options'][slot]:
        return w['options'][slot][part][0]
    return next((ps[part][0] for _, ps in sorted(w['options'].items()) if part in ps), None)


def kit_name(w, kit):
    """A named finish's name (weapons.json, from Neon Tide weapons.rs kit_name; any weapon's: a finish has one name), or
    None for a stock kit."""
    f = catalog()['fin_info'].get(_u(kit)) if isinstance(kit, int) else None
    return f['name'] if f else None


# ---- what the owner's PS5 tests passed ----
def tested_data(tested=None):
    """engine/tested.json (hand-edited, the draft plan's G) as sets: {'kits': {weapon hash}, 'parts': {part},
    'weapon_parts': {(weapon hash, part)}, 'finishes': {kit}}. Keys: kits by weapon id (short or full) or hex; parts by
    '<8 hex>' or '<weapon id>:<8 hex>'; finishes by '<8 hex>'. tested: that document instead ({} = nothing tested).
    A missing or broken file: nothing is tested, so every trial stays a trial (fail closed)."""
    if tested is None:
        if 'doc' not in _TESTED:
            try:
                with open(os.path.join(_engine_dir(), 'tested.json'), encoding='utf-8') as f:
                    doc = json.load(f)
                _TESTED['doc'] = doc if isinstance(doc, dict) else {}
            except (OSError, ValueError):
                _TESTED['doc'] = {}
        tested = _TESTED['doc']
    out = {'kits': set(), 'parts': set(), 'weapon_parts': set(), 'finishes': set()}
    if not isinstance(tested, dict):
        return out
    for k in tested.get('kits') or {}:
        w = weapon(k)
        if w:
            out['kits'].add(w['hash'])
    for k in tested.get('parts') or {}:
        if not isinstance(k, str):
            continue
        a, _, b = k.rpartition(':')
        p = _parse_hex(b)
        if p is not None and not a:
            out['parts'].add(p)
        elif p is not None and weapon(a):
            out['weapon_parts'].add((weapon(a)['hash'], p))
    for k in tested.get('finishes') or {}:
        f = _parse_hex(k) if isinstance(k, str) else None
        if f is not None:
            out['finishes'].add(f)
    return out


def _part_tested(td, w, part):
    return part in td['parts'] or (w['hash'], part) in td['weapon_parts']


# =====================================================================================================================
# One inventory of an inventory-section text: its values, where its arrays are, and the guards
# =====================================================================================================================
def _array(s, p, q):
    """Span of the JSON array a column value holds: the value itself ([...]) or its "$data" member. None for an empty
    typed column, which the game writes as {"$content":"int_array"} with no "$data" (e.g. Jason's car list)."""
    if s[p] == '[':
        return p, q
    if s[p] == '{':
        mem = money._members(s, p)
        for k, a, b in mem:
            if k == '$data' and s[a] == '[':
                return a, b
        if [k for k, _, _ in mem] == ['$content']:
            return None
    raise WeaponError('layout_changed', 'column is not an array')


def _splice_arrays(txt, spans, edits):
    """Write each array's new element texts ({key: [token]}) between its brackets, with money._splice."""
    if any(spans[k] is None for k in edits):
        raise WeaponError('layout_changed', 'an empty typed column cannot be written here')
    return money._splice(txt, [(spans[k][0] + 1, spans[k][1] - 1, b','.join(v)) for k, v in edits.items()])


class _Inv:
    """Inventory nth of section text `txt` (bytes). strict: refuse (layout_changed) anything that is not laid out the
    way the game writes it; else read what can be read and list the problems in .problems."""

    def __init__(self, txt, nth, strict=True):
        if nth not in (0, 1):
            raise WeaponError('layout_changed', 'only inventories 0 (Lucia) and 1 (Jason) hold the guns')
        self.txt, self.nth, self.problems = txt, nth, []
        try:
            sec = json.loads(txt)
            self.invs = sec[money.CODE][money._sk(money.SEC_INV)]['$0x789bdd41']
            inv = self.invs[nth]
            s = txt.decode('latin-1')
            self.span = money._at(s, *INV_PATH, nth)
            mem = {k: (p, q) for k, p, q in money._members(s, self.span[0])}
            self.arr, self.cols = {}, {}
            for lk in LISTS:
                if lk not in mem or not isinstance(inv.get(lk), dict):
                    raise WeaponError('layout_changed', 'list %s missing' % lk)
                self.cols[lk] = {c: money._data(v) for c, v in inv[lk].items()}
                for c, p, q in money._members(s, mem[lk][0]):
                    if lk in (K_MAIN, K_WEAP) or c == K_PARENT:      # the only columns ever written here
                        self.arr[(lk, c)] = _array(s, p, q)
            for k in (K_ITEMS, K_PARENTS, K_HIST):
                if k not in mem:
                    raise WeaponError('layout_changed', '%s missing' % k)
                self.arr[k] = _array(s, *mem[k])
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise WeaponError('layout_changed', 'inventory not readable')
        self.inv, self._toks = inv, {}
        self.reg = money._data(inv[K_ITEMS])
        self.parents = money._data(inv[K_PARENTS])
        self.inv_id = inv.get(K_INV_ID)
        m, w = self.cols[K_MAIN], self.cols[K_WEAP]
        self.n_main, self.n_weap = len(m.get(K_GUID, [])), len(w.get(K_GUID, []))
        # ---- guards (Neon Tide save.rs parse_arsenal / inventory_meta; guns research format_spec D) ----
        bad = self.problems
        if tuple(inv[K_MAIN]) != MAIN_COLUMNS:
            bad.append('main list columns differ')
        if tuple(inv[K_WEAP]) != WEAPON_COLUMNS:
            bad.append('weapons list columns differ')
        for lk in LISTS:
            if len({len(v) for v in self.cols[lk].values() if isinstance(v, list)}) > 1:
                bad.append('list %s columns of different lengths' % lk)
        if self.inv_id != money._s32(money.INVENTORY_ID[nth]):
            bad.append('InventoryId is not %08x' % money.INVENTORY_ID[nth])
        if len(set(self.reg)) != len(self.reg):
            bad.append('Items registry has a repeated entry')
        for lid, n in ((1, self.n_main), (3, self.n_weap)):
            if sorted(e >> 4 for e in self.reg if e & 15 == lid) != list(range(n)):
                bad.append('list %d rows are not registered as rows 0..n-1' % lid)
        for lk in (K_MAIN, K_WEAP):
            if any(not 0 <= p < len(self.parents) for p in self.cols[lk].get(K_PARENT, [])):
                bad.append('a %s parent index is out of range' % lk)
        try:
            self.history = [int(_HIST.fullmatch(t).group(1), 16) for t in self.toks(K_HIST)]
            if any(a >= b for a, b in zip(self.history, self.history[1:])):
                bad.append('OwnedWeaponsHistory is not strictly ascending')
        except WeaponError:
            self.history = []
            bad.append('OwnedWeaponsHistory is not [{"$data":"0x%08x"}...]')
        if not bad:
            for key in self.arr:            # every array we may write is compact and holds plain tokens
                try:
                    self.toks(key)
                except WeaponError:
                    bad.append('array %s is not written as the game writes it' % (key,))
        cont = [r for r in range(self.n_main) if _u(m[K_ITEM][r]) == CONTAINER and _u(m[K_SLOT][r]) == CONTAINER_SLOT]
        self.container = m[K_GUID][cont[0]] if len(cont) == 1 else None
        if len(cont) != 1:
            bad.append('not exactly one weapon_container')
        ch = self.cols[K_CHAR]
        want = (ROOT_ITEM, joaat('slotid_character_%d' % nth))
        self.root = (ch[K_GUID][0] if len(ch.get(K_GUID, [])) == 1 and (_u(ch[K_ITEM][0]), _u(ch[K_SLOT][0])) == want
                     else None)
        if strict and bad:
            raise WeaponError('layout_changed', '; '.join(bad))
        # ---- the tree ----
        self.kids = {}                       # parent guid -> [main rows]
        for r, p in enumerate(m.get(K_PARENT, [])):
            if 0 <= p < len(self.parents):
                self.kids.setdefault(self.parents[p], []).append(r)
        self.used = money._used_guids(self.invs)
        self._new_rows = {K_MAIN: [], K_WEAP: []}
        self._new_reg, self._new_par, self._hist_add = [], [], []
        self._flags, self._qty = {}, {}      # main row -> new flag / new qty

    # ---- tokens ----
    def toks(self, key):
        """The element texts of array `key` ((list, column), K_ITEMS, K_PARENTS or K_HIST): compact, one token each."""
        if key not in self._toks:
            if self.arr[key] is None:                    # an empty typed column without "$data": nothing to read
                self._toks[key] = []
                return self._toks[key]
            p, q = self.arr[key]
            body = self.txt[p + 1:q - 1]
            toks = body.split(b',') if body else []
            if key == K_HIST:
                pat = _HIST
            elif key in (K_ITEMS, K_PARENTS):
                pat = _INT
            else:
                pat = _BOOL if key[0] in (K_MAIN, K_WEAP) and key[1] in BOOL_COLUMNS else _INT
            if not all(pat.fullmatch(t) for t in toks):
                raise WeaponError('layout_changed', 'array %s is not written the way the game writes it' % (key,))
            self._toks[key] = toks
        return self._toks[key]

    # ---- reading ----
    def guns(self):
        """Every row of the weapons list: {'row', 'guid', 'item', 'slot', 'cells', 'kits': [...], 'kitOk'}. A kit is a
        'finish' when it is a named finish of ANY catalog weapon (a finish has one name, whichever gun wears it)."""
        m, w = self.cols[K_MAIN], self.cols[K_WEAP]
        fin_all = catalog()['fin_all']
        out = []
        for r in range(self.n_weap):
            g, item = w[K_GUID][r], _u(w[K_ITEM][r])
            kits = []
            for kr in self.kids.get(g, []):
                kit = _u(m[K_ITEM][kr])
                parts = [{'row': c, 'guid': m[K_GUID][c], 'part': _u(m[K_ITEM][c]), 'slot': _u(m[K_SLOT][c]),
                          'qty': m[K_QTY][c], 'fitted': m[K_FLAG][c] is True, 'kids': len(self.kids.get(m[K_GUID][c], []))}
                         for c in self.kids.get(m[K_GUID][kr], [])]
                kits.append({'row': kr, 'guid': m[K_GUID][kr], 'item': kit, 'slot': _u(m[K_SLOT][kr]), 'qty': m[K_QTY][kr],
                             'worn': m[K_FLAG][kr] is True, 'finish': kit in fin_all, 'parts': parts})
            ok = bool(kits) and sum(k['worn'] for k in kits) == 1 and len({k['slot'] for k in kits}) == 1
            out.append({'row': r, 'guid': g, 'item': item, 'slot': _u(w[K_SLOT][r]), 'parent': w[K_PARENT][r],
                        'cells': {c: w[c][r] for c in WEAPON_COLUMNS[4:] if c in w}, 'kits': kits, 'kitOk': ok})
        return out

    def ammo_rows(self):
        """Ammo rows (slot slotid_ammo) in the main list: [{'row', 'item', 'qty', 'under_root'}]."""
        m = self.cols[K_MAIN]
        out = []
        for r in range(self.n_main):
            if _u(m[K_SLOT][r]) == AMMO_SLOT:
                p = m[K_PARENT][r]
                out.append({'row': r, 'guid': m[K_GUID][r], 'item': _u(m[K_ITEM][r]), 'qty': m[K_QTY][r],
                            'flag': m[K_FLAG][r], 'under_root': 0 <= p < len(self.parents) and self.parents[p] == self.root})
        return out

    # ---- writing (collected, then rendered once) ----
    def pidx(self, guid):
        if guid in self.parents:
            return self.parents.index(guid)
        if guid not in self._new_par:
            self._new_par.append(guid)
        return len(self.parents) + self._new_par.index(guid)

    def fresh(self):
        return money._fresh(self.used, 1, 2 ** 63 - 1)     # a random 63-bit guid, as money._add_weapons writes them

    def add_main(self, parent, item, slot, qty, flag):
        """Append a main-list row under guid `parent` (Neon Tide save.rs add_main_row) -> its guid."""
        g = self.fresh()
        row = self.n_main + len(self._new_rows[K_MAIN])
        self._new_rows[K_MAIN].append([g, self.pidx(parent), _u(item), _u(slot), qty, flag])
        self._new_reg.append((row << 4) | 1)
        return g

    def add_weapon(self, spec):
        """Append a gun row with Neon Tide's template (save.rs with_edits: [guid, ParentGuids index of the container,
        spec, slotid_owned_weapons_0, then template_cells]) -> its guid."""
        g = self.fresh()
        row = self.n_weap + len(self._new_rows[K_WEAP])
        cells = template_cells(self.nth)
        cells['$0x37cd3fc1'] = _u(self.inv_id)           # the guard made sure it is this character's own InventoryId
        self._new_rows[K_WEAP].append([g, self.pidx(self.container), _u(spec), SLOT_OWNED]
                                      + [cells[c] for c in WEAPON_COLUMNS[4:]])
        self._new_reg.append((row << 4) | 3)
        return g

    def set_flag(self, row, flag):
        if self.cols[K_MAIN][K_FLAG][row] is not flag:
            self._flags[row] = flag
        else:
            self._flags.pop(row, None)

    def set_qty(self, row, qty):
        self._qty[row] = qty

    def changed(self):
        return bool(self._new_rows[K_MAIN] or self._new_rows[K_WEAP] or self._hist_add or self._flags or self._qty)

    def render(self):
        """The section text with every collected change written into its arrays: new rows appended at the end of each
        column, new Items and ParentGuids entries appended, history entries inserted in order, flag and quantity tokens
        replaced. Nothing else is touched."""
        edits = {}
        for lk in (K_MAIN, K_WEAP):
            cols = WEAPON_COLUMNS if lk == K_WEAP else MAIN_COLUMNS
            for i, c in enumerate(cols):
                add = [_tok(row[i]) for row in self._new_rows[lk]]
                toks = self.toks((lk, c))
                if lk == K_MAIN and c == K_FLAG and self._flags:
                    toks = list(toks)
                    for r, v in self._flags.items():
                        toks[r] = _tok(v)
                if lk == K_MAIN and c == K_QTY and self._qty:
                    toks = list(toks)
                    for r, v in self._qty.items():
                        toks[r] = _tok(v)
                if add or toks is not self.toks((lk, c)):
                    edits[(lk, c)] = list(toks) + add
        if self._new_reg:
            edits[K_ITEMS] = self.toks(K_ITEMS) + [_tok(x) for x in self._new_reg]
        if self._new_par:
            edits[K_PARENTS] = self.toks(K_PARENTS) + [_tok(x) for x in self._new_par]
        if self._hist_add:
            have = self.toks(K_HIST)
            new = sorted(set(self.history) | set(self._hist_add))
            old = dict(zip(self.history, have))
            edits[K_HIST] = [old.get(h) or b'{"$data":"0x%08x"}' % h for h in new]
        return _splice_arrays(self.txt, self.arr, edits)

    def expect(self):
        """The inventory as it must read after render(): for _verify."""
        inv = json.loads(json.dumps(self.inv))
        for lk in (K_MAIN, K_WEAP):
            cols = WEAPON_COLUMNS if lk == K_WEAP else MAIN_COLUMNS
            for i, c in enumerate(cols):
                col = inv[lk][c]
                vals = col['$data'] if isinstance(col, dict) else col
                if lk == K_MAIN and c == K_FLAG:
                    for r, v in self._flags.items():
                        vals[r] = v
                if lk == K_MAIN and c == K_QTY:
                    for r, v in self._qty.items():
                        vals[r] = v
                vals.extend(row[i] for row in self._new_rows[lk])
        for k, add in ((K_ITEMS, self._new_reg), (K_PARENTS, self._new_par)):
            col = inv[k]
            (col['$data'] if isinstance(col, dict) else col).extend(add)
        inv[K_HIST] = [{'$data': '0x%08x' % h} for h in sorted(set(self.history) | set(self._hist_add))]
        return inv


def _verify(old_txt, new_txt, st, expected):
    """new_txt must be old_txt with only inventory st.nth changed, and that inventory must read back exactly as
    `expected` (money._check's idea: compare what was written with the intended change, nothing else)."""
    a, e = st.span
    tail = len(old_txt) - e
    if new_txt[:a] != old_txt[:a] or new_txt[len(new_txt) - tail:] != old_txt[e:]:
        raise WeaponError('verify_failed', 'bytes outside the inventory changed')
    try:
        got = json.loads(new_txt[a:len(new_txt) - tail])
    except ValueError:
        raise WeaponError('verify_failed', 'the inventory does not parse')
    if got != expected:
        raise WeaponError('verify_failed', 'the inventory does not read back as intended')
    return got


# =====================================================================================================================
# Invariants (guns research invariants.py, 286 inventories): used after every edit and by the tests
# =====================================================================================================================
def audit(inv, nth, specs=None):
    """Problems of parsed inventory `inv` (a dict) against the rules every game-written inventory keeps. Per-gun rules
    only for guns whose item is in `specs` (None = every gun): the owner's super-save family breaks some of them on
    guns nobody touched."""
    out = []
    D = money._data
    fin_all = catalog()['fin_all']
    cols = {lk: {c: D(v) for c, v in (inv.get(lk) or {}).items()} for lk in LISTS}
    reg, parents = D(inv.get(K_ITEMS)), D(inv.get(K_PARENTS))
    n = {lk: len(cols[lk].get(K_GUID, [])) for lk in LISTS}
    for i, lk in enumerate(LISTS):
        if sorted(e >> 4 for e in reg if e & 15 == i + 1) != list(range(n[lk])):
            out.append('list %d rows not registered exactly once' % (i + 1))
    if any(not 1 <= e & 15 <= 5 for e in reg) or len(set(reg)) != len(reg):
        out.append('registry has other list ids or repeats')
    guids = [g for lk in LISTS for g in cols[lk].get(K_GUID, [])]
    if len(set(guids)) != len(guids):
        out.append('guids not unique')
    users = {}
    for lk in LISTS:
        for p in cols[lk].get(K_PARENT, []):
            users[p] = users.get(p, 0) + 1
    if any(p < 0 or p >= len(parents) for p in users):
        out.append('a parent index out of range')
    gs = set(guids)
    for i, g in enumerate(parents):
        if g not in gs or not users.get(i):
            out.append('ParentGuids entry %d is not a row with children' % i)
            break
    if len(set(parents)) != len(parents):
        out.append('ParentGuids repeats a guid')
    hist = [int(x['$data'], 16) for x in inv.get(K_HIST) or []]
    if any(a >= b for a, b in zip(hist, hist[1:])):
        out.append('history not strictly ascending')
    m, w = cols[K_MAIN], cols[K_WEAP]
    cont = [r for r in range(n[K_MAIN]) if _u(m[K_ITEM][r]) == CONTAINER and _u(m[K_SLOT][r]) == CONTAINER_SLOT]
    if len(cont) != 1:
        out.append('not one weapon_container')
    kids = {}
    for r, p in enumerate(m.get(K_PARENT, [])):
        if 0 <= p < len(parents):
            kids.setdefault(parents[p], []).append(r)
    up = lambda p: parents[p] if 0 <= p < len(parents) else None
    for r in range(n[K_WEAP]):
        item = _u(w[K_ITEM][r])
        if specs is not None and item not in specs:
            continue
        tag = 'gun %08x' % item
        if _u(w[K_SLOT][r]) == SLOT_OWNED and (len(cont) != 1 or up(w[K_PARENT][r]) != m[K_GUID][cont[0]]):
            out.append(tag + ': owned gun not under the weapon_container')
        if w[K_QTY][r] != 1 or w[K_FLAG][r] is not False:
            out.append(tag + ': gun row not qty 1 / flag false')
        ks = kids.get(w[K_GUID][r], [])
        if ks:
            if sum(1 for k in ks if m[K_FLAG][k] is True) != 1:
                out.append(tag + ': not exactly one kit in use')
            if len({_u(m[K_SLOT][k]) for k in ks}) != 1:
                out.append(tag + ': kits in more than one slot')
        for k in ks:
            if m[K_QTY][k] != 1:
                out.append(tag + ': kit qty not 1')
            ps = kids.get(m[K_GUID][k], [])
            if _u(m[K_ITEM][k]) in fin_all and ps:
                out.append(tag + ': a finish kit has parts')
            fitted = [_u(m[K_SLOT][c]) for c in ps if m[K_FLAG][c] is True]
            if len(set(fitted)) != len(fitted):
                out.append(tag + ': two fitted parts in one slot')
            pairs = [(_u(m[K_ITEM][c]), _u(m[K_SLOT][c])) for c in ps]
            if len(set(pairs)) != len(pairs):
                out.append(tag + ': a part row repeated')
            if any(m[K_QTY][c] != 1 or kids.get(m[K_GUID][c]) for c in ps):
                out.append(tag + ': part row not qty 1 or has children')
    ch = cols[K_CHAR]
    root = ch[K_GUID][0] if len(ch.get(K_GUID, [])) == 1 else None
    seen = set()
    for r in range(n[K_MAIN]):
        if _u(m[K_SLOT][r]) != AMMO_SLOT:
            continue
        if up(m[K_PARENT][r]) != root:
            out.append('ammo row %d not under the character root' % r)
        if m[K_FLAG][r] is not False or m[K_QTY][r] < 1:
            out.append('ammo row %d flag not false or qty < 1' % r)
        if _u(m[K_ITEM][r]) in seen:
            out.append('two rows of ammo %08x' % _u(m[K_ITEM][r]))
        seen.add(_u(m[K_ITEM][r]))
    return out


# =====================================================================================================================
# Read
# =====================================================================================================================
def _inventory_txt(b):
    ents, secs, gaps, head, tail = money._load(b)
    i = money._sec(ents, money.SEC_INV)
    return ents, secs, gaps, head, tail, i


def guns(b, nth):
    """What character nth of save b has: {'inv', 'ok', 'problems', 'items', 'guns': [...], 'ammo': [...], 'history'}.
    Each gun: id, hash, name, kind, cls, slot ('owned' | 'unowned' | 'storage' | 'tool' | hex), ammo (its type), pic,
    credit, kitOk, worn (the worn finish's name or None) and kits [{item, name, finish, worn, slot, parts [{part, slot,
    slotName, name, fitted}]}]. Ammo: [{id, hash, name, qty, cap, underRoot}]. Hashes are 8-digit hex strings."""
    ents, secs, gaps, head, tail, i = _inventory_txt(b)
    st = _Inv(secs[i], nth, strict=False)
    cat = catalog()
    out = []
    for g in st.guns():
        cw = weapon(g['item'])
        kits = []
        for k in g['kits']:
            kits.append({'item': _hex(k['item']), 'name': kit_name(cw, k['item']), 'finish': k['finish'],
                         'worn': k['worn'], 'slot': _hex(k['slot']),
                         'parts': [{'part': _hex(p['part']), 'slot': _hex(p['slot']), 'slotName': cat['slots'].get(p['slot']),
                                    'name': part_name(cw, p['slot'], p['part']) if cw else None, 'fitted': p['fitted']}
                                   for p in k['parts']]})
        worn = next((k for k in kits if k['worn']), None)
        a = ammo_for(cw) if cw else None
        out.append({'id': cw['short'] if cw else None, 'hash': _hex(g['item']), 'name': cw['name'] if cw else None,
                    'kind': cw['kind'] if cw else None, 'cls': cw['cls'] if cw else 'other',
                    'slot': SLOT_KIND.get(g['slot'], _hex(g['slot'])), 'ammo': (a['id'] or _hex(a['hash'])) if a else None,
                    'pic': cw['pic'] if cw else None, 'credit': cw['credit'] if cw else None, 'kitOk': g['kitOk'],
                    'worn': worn['name'] if worn and worn['finish'] else None, 'kits': kits})
    ammo = []
    for r in st.ammo_rows():
        a = cat['ammo'].get(r['item'])
        ammo.append({'id': a['id'] if a else None, 'hash': _hex(r['item']), 'name': a['name'] if a else None, 'qty': r['qty'],
                     'cap': a['cap'] if a else None, 'underRoot': r['under_root']})
    return {'inv': nth, 'ok': not st.problems, 'problems': st.problems, 'items': len(st.reg), 'guns': out, 'ammo': ammo,
            'history': ['%08x' % h for h in st.history]}


def offer(b, nth, kits=None, tested=None):
    """The Weapons tab for character nth of save b (the draft plan's /api/catalog kind 'weapons'): every catalog gun
    with what can be picked. owned guns: finishes only (parts on owned guns are M4); guns not owned: kit source, parts
    per slot (stock part + options, trial flags) and finishes. tested: an engine/tested.json document (default: the
    file). ok False (why 'catalog': weapons.json or gun_kits.json missing; 'layout': the save) = nothing addable."""
    ents, secs, gaps, head, tail, i = _inventory_txt(b)
    st = _Inv(secs[i], nth, strict=False)
    gk, td = game_kits(kits), tested_data(tested)
    rows = {}
    for g in st.guns():
        rows.setdefault(g['item'], []).append(g)
    cat, items = catalog(), []
    ok = cat['ok'] and gk.ok and not st.problems
    for w in cat['weapons'].values():
        have = rows.get(w['hash'], [])
        own = [g for g in have if g['slot'] == SLOT_OWNED]
        kit = kit_for(w, nth, gk)
        gun = own[0] if len(own) == 1 else None
        owned_kits = {k['item']: k for k in gun['kits']} if gun else {}
        fins = [{'id': _hex(k), 'name': f['name'], 'owned': k in owned_kits, 'worn': bool(owned_kits.get(k, {}).get('worn')),
                 'trial': k not in td['finishes'], 'game': f['game']} for k, f in finishes_of(w, gk).items()]
        parts = []
        if not have and kit:
            stock = {s: p for p, s in kit['parts']}
            for slot, opts in sorted(part_options(w, nth, gk).items(), key=lambda x: (cat['slots'].get(x[0]) or '~', x[0])):
                o = [{'id': _hex(p), 'name': v['name'], 'trial': v['trial'] and not _part_tested(td, w, p)}
                     for p, v in opts.items() if p != stock.get(slot)]
                if o:
                    parts.append({'slot': _hex(slot), 'name': cat['slots'].get(slot), 'stock': _hex(stock[slot]) if slot in stock else None,
                                  'options': o})
        items.append({'id': w['short'], 'name': w['name'], 'kind': w['kind'], 'cls': w['cls'], 'pic': w['pic'],
                      'credit': w['credit'], 'owned': bool(have), 'kit': kit['source'] if kit else None,
                      'kitTrial': bool(kit) and kit['trial'] and w['hash'] not in td['kits'],
                      'kitOk': (gun['kitOk'] if gun else False) if have else bool(kit),
                      'addable': not have and bool(kit) and ok, 'parts': parts if not have else [],
                      'finishes': fins if (gun and gun['kits']) or (not have and kit) else [],
                      # 1.2.7 (world_127 5.): the most kits a bulk add leaves on this gun, and the kits it holds now
                      'kitMax': _kit_max(w['hash']), 'kits': len(gun['kits']) if gun else 0})
    return {'kind': 'weapons', 'inv': nth, 'version': cat['version'], 'ok': ok,
            'why': None if ok else 'catalog' if not (cat['ok'] and gk.ok) else 'layout',
            'items': len(st.reg), 'itemsMax': ITEMS_MAX, 'weapons': items}


# =====================================================================================================================
# Add
# =====================================================================================================================
def _resolve_parts(w, opts, spec):
    """[(slot, part)] of a pick's parts, each checked against the gun's part_options (refuse anything else)."""
    out, slots = [], set()
    for x in spec or []:
        if isinstance(x, dict):
            slot, part = _parse_hex(x.get('slot')), _parse_hex(x.get('part') if 'part' in x else x.get('id'))
        elif isinstance(x, (list, tuple)) and len(x) == 2:
            slot, part = _parse_hex(x[0]), _parse_hex(x[1])
        else:
            slot, part = None, _parse_hex(x)
        if part is None:
            raise WeaponError('not_in_catalog', 'part %r' % (x,))
        if slot is None:
            where = [s for s, ps in opts.items() if part in ps]
            if len(where) != 1:
                raise WeaponError('not_in_catalog', 'part %08x is not a part of %s' % (part, w['short']) if not where
                                  else 'part %08x fits more than one slot: name the slot' % part)
            slot = where[0]
        if part not in opts.get(slot, {}):
            raise WeaponError('not_in_catalog', 'part %08x in slot %08x is not a part of %s' % (part, slot, w['short']))
        if slot in slots:
            raise WeaponError('slot_twice', 'two parts for slot %08x of %s' % (slot, w['short']))
        slots.add(slot)
        out.append((slot, part))
    return out


def _resolve_finishes(w, pick, gk):
    fins = pick.get('finishes')
    if fins is None:
        fins = [pick['finish']] if pick.get('finish') not in (None, False, '') else []
    if isinstance(fins, (str, int)):
        fins = [fins]
    offered = finishes_of(w, gk)
    out = []
    for f in fins:
        k = _parse_hex(f)
        if k is None or k not in offered:
            info = catalog()['fin_info'].get(k) if k is not None else None
            raise WeaponError('not_in_catalog', 'finish %r is not a finish of %s%s' % (
                f, w['short'], ' (paid edition)' if info and info['paid'] else
                ' (the game puts it under %s)' % ', '.join(sorted(x['short'] for x in map(weapon, gk.fin_index.get(k) or ())
                                                                  if x)) if k in gk.fin_index else ''))
        if k not in out:
            out.append(k)
    return out


def _resolve_wear(w, pick, fins, owned_kits=()):
    """None (leave), 'stock', or a finish kit."""
    wear = pick.get('wear')
    if wear in (None, False, ''):
        return None
    if wear is True:
        if len(fins) != 1:
            raise WeaponError('wear_unclear', '%s: wear=True needs exactly one finish in the pick' % w['short'])
        return fins[0]
    if wear == 'stock':
        return 'stock'
    k = _parse_hex(wear)
    if k is None or (k not in fins and k not in owned_kits):
        raise WeaponError('wear_unclear', '%s: the finish to wear is not in the pick and not owned' % w['short'])
    return k


def _gate(w, trials, allow_trial):
    """Refuse a pick that writes a trial while trials are not allowed (the user build: tested.json trials_for_users)."""
    if trials and not allow_trial:
        raise WeaponError('trial_not_allowed', '%s: %s (not tested in the game yet)' % (w['short'], ', '.join(trials)))


def edit_section(txt, nth, picks=(), ammo=None, kits=None, items_max=ITEMS_MAX, owned_parts=False, allow_trial=False,
                 tested=None):
    """The gun edit on inventory-section text `txt` (bytes) -> (new text, receipt). For money.patch, which writes
    several edits into one section in one pass (patch_gunkits); add() is the whole-save wrapper. See add()."""
    picks = list(picks or [])
    if len(picks) > PICKS_MAX:
        raise WeaponError('too_many', '%d picks, at most %d' % (len(picks), PICKS_MAX))
    if picks and not catalog()['ok']:
        raise WeaponError('catalog_missing', 'the weapon catalog (engine/neon/weapons.json) is missing or broken')
    st = _Inv(txt, nth)
    if st.container is None:
        raise WeaponError('layout_changed', 'no weapon_container')
    bad = audit(st.inv, nth, specs=set())          # the inventory-wide rules hold before we write anything
    if bad:
        raise WeaponError('layout_changed', '; '.join(bad))
    gk, td = game_kits(kits), tested_data(tested)
    m = st.cols[K_MAIN]
    rows = {}
    for g in st.guns():
        rows.setdefault(g['item'], []).append(g)
    report, seen_w, touched = [], set(), set()
    for raw in picks:
        pick = raw if isinstance(raw, dict) else {'w': raw}
        w = weapon(pick.get('w', pick.get('weapon', pick.get('id'))))
        if not w:
            raise WeaponError('not_in_catalog', 'weapon %r' % (pick.get('w'),))
        if w['hash'] in seen_w:
            raise WeaponError('duplicate_pick', '%s is picked twice' % w['short'])
        seen_w.add(w['hash'])
        have = rows.get(w['hash'], [])
        if not have:                                                # ---- a gun the character has no row of ----
            if not gk.ok:
                raise WeaponError('catalog_missing', 'engine/gun_kits.json is missing or broken: %s is not built from '
                                                     'Neon Tide\'s kits (fail closed)' % w['short'])
            kit = kit_for(w, nth, gk)
            if not kit:
                raise WeaponError('not_in_catalog', '%s has no kit to build it with' % w['short'])
            opts = part_options(w, nth, gk)
            parts = _resolve_parts(w, opts, pick.get('parts'))
            fins = _resolve_finishes(w, pick, gk)
            wear = _resolve_wear(w, pick, fins)
            if wear == 'stock':
                wear = None
            trials = (['kit:' + kit['source']] if kit['trial'] and w['hash'] not in td['kits'] else []) \
                + ['part:%08x' % p for s, p in parts if opts[s][p]['trial'] and not _part_tested(td, w, p)] \
                + ['finish:%08x' % f for f in fins if f not in td['finishes']]
            _gate(w, trials, allow_trial)
            built = list(kit['parts'])                          # [(part, slot)], Neon Tide save.rs catalog_kit
            changed = []
            for slot, part in parts:
                at = next((i for i, (_, s) in enumerate(built) if s == slot), None)
                if at is None:
                    built.append((part, slot))
                    changed.append((slot, None, part))
                elif built[at][0] != part:
                    changed.append((slot, built[at][0], part))
                    built[at] = (part, slot)
            g = st.add_weapon(w['hash'])
            kg = st.add_main(g, kit['kit'], kit['kit_slot'], 1, wear is None)
            for part, slot in built:
                st.add_main(kg, part, slot, 1, True)
            for f in fins:                                      # a finish: one more kit row, same slot, no parts
                st.add_main(g, f, kit['kit_slot'], 1, f == wear)
            if w['hash'] not in st.history and w['hash'] not in st._hist_add:
                st._hist_add.append(w['hash'])
            if w['hash'] in money.THROWN_AMMO:                  # a grenade / sticky bomb comes with its ammo row
                ammo = dict(ammo or {})
                ammo.setdefault(_hex(money.THROWN_AMMO[w['hash']]), 'full')
            touched.add(w['hash'])
            report.append({'w': w['short'], 'name': w['name'], 'new': True, 'kit': _hex(kit['kit']), 'source': kit['source'],
                           'parts': [[_hex(s), _hex(o) if o is not None else None, _hex(p)] for s, o, p in changed],
                           'rows': 1 + 1 + len(built) + len(fins), 'finishes': [_hex(f) for f in fins],
                           'wear': _hex(wear) if isinstance(wear, int) else None, 'trial': bool(trials), 'trials': trials})
            continue
        # ---- a gun the character has a row of (in any slot: Neon Tide save.rs can_add_weapon never adds a second) ----
        opts = part_options(w, nth, gk)
        parts = _resolve_parts(w, opts, pick.get('parts'))
        fins = _resolve_finishes(w, pick, gk)
        if not (fins or parts or pick.get('wear') not in (None, False, '')):
            report.append({'w': w['short'], 'name': w['name'], 'new': False, 'rows': 0,
                           'held': [SLOT_KIND.get(g['slot'], _hex(g['slot'])) for g in have], 'trial': False, 'trials': []})
            continue
        own = [g for g in have if g['slot'] == SLOT_OWNED]
        if len(own) != 1:
            raise WeaponError('kit_layout', '%s: not exactly one row in the owned-weapons slot' % w['short'])
        gun = own[0]
        kits_have = {k['item']: k for k in gun['kits']}
        wear = _resolve_wear(w, pick, fins, kits_have)
        stock = [k for k in gun['kits'] if not k['finish']]
        if len(stock) > 1 and w['stock']:                     # an unknown kit beside the stock kit: the catalog's is stock
            stock = [k for k in stock if k['item'] == w['stock']['kit']] or stock
        target = None
        if wear is not None:
            if wear == 'stock' and len(stock) != 1:
                raise WeaponError('wear_unclear', '%s has no single stock kit to go back to' % w['short'])
            target = stock[0]['item'] if wear == 'stock' else wear
        need_f = [f for f in fins if f not in kits_have]
        need_p = []                        # parts not already fitted (alone) in their slot
        for slot_, part in parts:
            fitted = [p for p in stock[0]['parts'] if p['slot'] == slot_ and p['fitted']] if len(stock) == 1 else []
            if not (len(fitted) == 1 and fitted[0]['part'] == part):
                need_p.append((slot_, part))
        need_w = target is not None and any((k['item'] == target) != k['worn'] for k in gun['kits'])
        if not (need_f or need_p or need_w):     # the save already holds what was picked: nothing to write
            report.append({'w': w['short'], 'name': w['name'], 'new': False, 'rows': 0, 'trial': False, 'trials': []})
            continue
        if not gun['kitOk']:
            raise WeaponError('kit_layout', '%s: its kits are not laid out the way the game writes them' % w['short'])
        if need_p and not owned_parts:
            raise WeaponError('owned_parts', '%s: parts for a gun the character has are not offered yet (M4)' % w['short'])
        if need_p and len(stock) != 1:
            raise WeaponError('kit_layout', '%s: no single stock kit to fit parts on' % w['short'])
        if (need_f or need_p) and not gk.ok:
            raise WeaponError('catalog_missing', 'engine/gun_kits.json is missing or broken: no new kit or part rows '
                                                 '(fail closed)')
        trials = ['finish:%08x' % f for f in need_f if f not in td['finishes']] + (['owned_parts'] if need_p else [])
        _gate(w, trials, allow_trial)
        added_f, added_p, flips = [], [], 0
        slot = gun['kits'][0]['slot']
        new_kit = {}
        for f in need_f:                   # a finish: one more kit row beside the gun's kits (Neon Tide "Named finishes")
            new_kit[f] = st.add_main(gun['guid'], f, slot, 1, False)
            added_f.append(f)
        if need_p:                         # our own extension (M4, trial): fit a part on a gun the character has
            k = stock[0]
            for slot_, part in need_p:
                here = [p for p in k['parts'] if p['slot'] == slot_]
                mine = next((p for p in here if p['part'] == part), None)
                for p in here:                                  # the old part stays owned, as the game keeps it
                    if p['fitted'] and p is not mine:
                        st.set_flag(p['row'], False)
                        flips += 1
                if mine is None:
                    st.add_main(k['guid'], part, slot_, 1, True)
                    added_p.append((slot_, part))
                elif not mine['fitted']:
                    st.set_flag(mine['row'], True)
                    flips += 1
        if target is not None:
            for k in gun['kits']:
                if (k['item'] == target) != k['worn']:
                    st.set_flag(k['row'], k['item'] == target)
                    flips += 1
            if target in new_kit:                               # the new finish row is the one in use
                for row in st._new_rows[K_MAIN]:
                    if row[0] == new_kit[target]:
                        row[5] = True
        if added_f or added_p or flips:
            touched.add(w['hash'])
        report.append({'w': w['short'], 'name': w['name'], 'new': False, 'rows': len(added_f) + len(added_p),
                       'finishes': [_hex(f) for f in added_f], 'parts': [[_hex(s), None, _hex(p)] for s, p in added_p],
                       'wear': (_hex(wear) if isinstance(wear, int) else wear), 'flips': flips,
                       'trial': bool(trials), 'trials': trials})
    # 2026-12-08 (a user: "no ammo for coil shocker when I added it"): a picked gun that comes with its ammo (money.THROWN_AMMO)
    # gets it full also when the character already had a row of the gun (the Coil Shocker often has one, without ammo)
    for h in sorted(seen_w):
        if h in money.THROWN_AMMO and not any((ammo_type(k) or {}).get('hash') == money.THROWN_AMMO[h] for k in (ammo or {})):
            ammo = dict(ammo or {})
            ammo[_hex(money.THROWN_AMMO[h])] = 'full'
    # ---- ammo: raise only, at least 1, at most the type's full load; a type the character has no row of gets one ----
    ammo_log, seen_a = [], set()
    for key, want in (ammo or {}).items():
        a = ammo_type(key)
        if not a:
            raise WeaponError('not_in_catalog', 'ammo %r' % (key,))
        if a['hash'] in seen_a:
            raise WeaponError('duplicate_pick', 'ammo %r is named twice' % (key,))
        seen_a.add(a['hash'])
        if want == 'full':
            amount = a['cap']
        elif isinstance(want, int) and not isinstance(want, bool):
            amount = max(1, min(want, a['cap']))
        else:
            raise WeaponError('not_in_catalog', 'ammo amount %r' % (want,))
        if st.root is None:
            raise WeaponError('layout_changed', 'no character root for the ammo')
        mine = [r for r in st.ammo_rows() if r['item'] == a['hash'] and r['under_root']]
        if len(mine) > 1:
            raise WeaponError('layout_changed', 'two rows of one ammo type')
        if mine:
            r = mine[0]
            if amount > r['qty']:
                st.set_qty(r['row'], amount)
                ammo_log.append({'ammo': a['id'] or _hex(a['hash']), 'from': r['qty'], 'to': amount})
        else:
            st.add_main(st.root, a['hash'], AMMO_SLOT, amount, False)
            ammo_log.append({'ammo': a['id'] or _hex(a['hash']), 'from': None, 'to': amount})
    items_after = len(st.reg) + len(st._new_reg)
    if items_max is not None and len(st._new_reg) and items_after > items_max:
        raise WeaponError('items_limit', 'Items %d -> %d, above %d' % (len(st.reg), items_after, items_max))
    receipt = {'what': 'neon_weapons', 'v': UNDO_VERSION, 'inv': nth, 'guns': report, 'ammo': ammo_log,
               'items': [len(st.reg), items_after], 'trials': sum(1 for x in report if x.get('trial')),
               'weapons': [str(r[0]) for r in st._new_rows[K_WEAP]], 'main': [str(r[0]) for r in st._new_rows[K_MAIN]],
               'parents': [str(g) for g in st._new_par], 'history': ['%08x' % h for h in st._hist_add],
               'flags': [[str(m[K_GUID][r]), m[K_FLAG][r], v] for r, v in sorted(st._flags.items())],
               'qty': [[str(m[K_GUID][r]), m[K_QTY][r], v] for r, v in sorted(st._qty.items())]}
    receipt['touched'] = sorted(_hex(h) for h in touched)
    if not st.changed():
        return txt, receipt
    new = st.render()
    got = _verify(txt, new, st, st.expect())
    bad = audit(got, nth, specs=touched)
    if bad:
        raise WeaponError('verify_failed', '; '.join(bad))
    return new, receipt


def add(b, nth, picks=(), ammo=None, kits=None, items_max=ITEMS_MAX, owned_parts=False, allow_trial=False, tested=None):
    """Give character nth (0 Lucia, 1 Jason) of save b the picked guns, finishes and ammo -> (new save bytes, receipt).

    picks: [{'w': weapon id/hash, 'parts': [part | {'slot', 'part'} | [slot, part]], 'finishes': [kit] (or 'finish':
            kit), 'wear': True | kit | 'stock' | None}]
      - a gun the character has no row of (any slot) is built new: one weapons-list row (Neon Tide's template), its
        stock kit (kit_for: the game's kit first) with each picked part in the place of the kit's part of that slot,
        the picked finishes as kit rows beside it, and its OwnedWeaponsHistory entry;
      - a gun the character has: the picked finishes are added beside its kits (and worn when asked); parts only with
        owned_parts=True (our own extension, trial, M4): the old part of the slot stays owned, unfitted.
      Refused (WeaponError, nothing written): a weapon, part or finish not in that gun's catalog ('not_in_catalog'; a
      part or finish the game's rows put elsewhere counts as not in it), two parts for one slot ('slot_twice'), the same
      gun or ammo type twice ('duplicate_pick'), more than PICKS_MAX ('too_many'), an unclear wear ('wear_unclear'), a
      gun whose kits are not laid out as the game writes them ('kit_layout'), parts on an owned gun while owned_parts is
      off ('owned_parts'), no game evidence for something new ('catalog_missing'), a trial while allow_trial is off
      ('trial_not_allowed'), Items above items_max ('items_limit'; None = no limit), a save not laid out as the game
      writes it ('layout_changed').
    ammo: {ammo id/hash: amount | 'full'}: raise only, at least 1, at most the type's full load (money.AMMO_CAP); a type
      the character has no row of gets one under the character.
    kits: a gun_kits.json document (default engine/gun_kits.json; {} = Neon Tide's kits only, the owner's override).
    allow_trial: write trials (kit sources game_other / editor / trial, trial parts, finishes and owned_parts that
      engine/tested.json, or `tested`, does not list); the receipt names each one under 'trials'.
    Nothing the character has is removed or lowered. Picking what the save already has changes nothing, so adding the
    same thing again makes no duplicates. The receipt lists exactly what was written; undo(new, receipt) takes it out.
    Written the way the editor writes edits: money._load, the change in the inventory section, money._rebuild."""
    ents, secs, gaps, head, tail, i = _inventory_txt(b)
    new, receipt = edit_section(secs[i], nth, picks, ammo, kits, items_max, owned_parts, allow_trial, tested)
    receipt['sha_before'], receipt['json_before'] = _sha(b), _json_sha(b)
    if new == secs[i]:
        receipt['sha_after'] = receipt['sha_before']
        return b, receipt
    secs[i] = new
    out = money._rebuild(head, ents, secs, gaps, tail)
    receipt['sha_after'] = _sha(out)
    return out, receipt


# =====================================================================================================================
# For the merge into money.py (notes/weapons.md, "money.py: the merge patch")
# =====================================================================================================================
def template_cells(nth):
    """The cells after the slot of a new owned gun row, {column: value} for WEAPON_COLUMNS[4:] (Neon Tide save.rs
    with_edits' row array; the most common value of every column over ~4,940 game-written owned rows): Qty 1, flag
    false, DamageModes 0, AttachPoints 4294967295, $0x73d707b5 0, Locations 0, SourceLocations = the character's own
    InventoryId (u32), IsFavourite true, $0x0882cd47 true, $0x590ad213 false. The 0.3.x Tier 1 copy path
    (money._add_weapons) puts these on every owned-slot copy instead of the donor's cells."""
    return dict(zip(WEAPON_COLUMNS[4:], (1, False, 0, 0xffffffff, 0, 0, money.INVENTORY_ID[nth], True, True, False)))


def policy_items_max(policy):
    """The Items ceiling for new 0.4.0 rows: policy['items_max_new'] (None = no ceiling: the owner build; an int: the
    user build's 5,832). No policy, no such key, or a value that is not a whole number >= 0: ITEMS_MAX (fail closed)."""
    if isinstance(policy, dict) and 'items_max_new' in policy:
        v = policy['items_max_new']
        if v is None or (isinstance(v, int) and not isinstance(v, bool) and v >= 0):
            return v
    return ITEMS_MAX


def policy_allow_trial(policy):
    """Trials allowed: policy['allow_trial'] is True (the owner build; the user build: tested.json trials_for_users).
    No policy: no trials (fail closed)."""
    return isinstance(policy, dict) and policy.get('allow_trial') is True


def patch_gunkits(txt, picks_by_inv, policy=None, kits=None, tested=None):
    """money.patch's 'gunkits' step (merge patch): the gun edit of every character on the inventory-section text,
    after every other inventory write of the same patch (Tier 1 copies, phone cars), so the Items ceiling sees the
    final count -> (new text, log entries [summary + receipt]). policy: {'items_max_new': int | None, 'allow_trial':
    bool} (policy_items_max / policy_allow_trial; None = the user build's limits). picks_by_inv: {nth: picks}."""
    items_max, allow = policy_items_max(policy), policy_allow_trial(policy)
    log = []
    for nth, picks in sorted((picks_by_inv or {}).items()):
        txt, rec = edit_section(txt, nth, picks, kits=kits, items_max=items_max, allow_trial=allow, tested=tested)
        log.append(dict(summary(rec), receipt=rec))
    return txt, log


def history_insert(txt, nth, specs):
    """Put the weapon items `specs` that OwnedWeaponsHistory of inventory nth lacks into it, in order (Neon Tide
    save.rs with_edits: the history is kept sorted by the game) -> (new section text, the hex entries added). Only a
    weapon with a row in the owned-weapons slot gets one. In the game rows of the 126 clean saves (notes/weapons.md) the
    history holds every owned-slot weapon (3,515 of 3,515), no thrown-only weapon (0 of 223), and few storage-only ones
    (104 of 487) or tools (12 of 472); weapons red-team finding 6. For the 0.3.x Tier 1 copy path (money._add_weapons),
    which never wrote them."""
    st = _Inv(txt, nth)
    owned = {g['item'] for g in st.guns() if g['slot'] == SLOT_OWNED}
    st._hist_add = sorted(({_u(h) for h in specs} & owned) - set(st.history))
    if not st._hist_add:
        return txt, []
    new = st.render()
    _verify(txt, new, st, st.expect())
    return new, ['%08x' % h for h in st._hist_add]


def history_problems(old_inv, new_inv):
    """For money._verify_unlocks (merge patch), on one inventory before and after the edit: OwnedWeaponsHistory may only
    gain entries; every entry is {"$data": "0x%08x"} (lowercase), the list stays strictly ascending, and every entry it
    gains names a weapon that has a row in the owned-weapons slot after the edit (history_insert's rule). -> [] when
    all hold, else what is wrong."""
    def entries(inv):
        h = inv.get(K_HIST)
        if not isinstance(h, list) or any(not isinstance(x, dict) or list(x) != ['$data'] or not isinstance(x['$data'], str)
                                          or not _HIST_S.fullmatch(x['$data']) for x in h):
            return None
        return [x['$data'] for x in h]
    a, b = entries(old_inv), entries(new_inv)
    if a is None or b is None:
        return ['OwnedWeaponsHistory is not [{"$data":"0x%08x"}...]']
    out = []
    if not set(a) <= set(b):
        out.append('an OwnedWeaponsHistory entry was taken out')
    if any(x >= y for x, y in zip(b, b[1:])):
        out.append('OwnedWeaponsHistory is not strictly ascending')
    w = new_inv.get(K_WEAP) or {}
    owned = {_u(i) for i, s in zip(money._data(w.get(K_ITEM)), money._data(w.get(K_SLOT))) if _u(s) == SLOT_OWNED}
    for x in sorted(set(b) - set(a)):
        if int(x, 16) not in owned:
            out.append('history entry %s added for a weapon with no owned-slot row' % x)
    return out


def gunkit_row(inv, nth, kits=None):
    """The draft plan's 'gunkits' edit row for money.unlock_items, from parsed inventory `inv`: value = weapon items the
    character has a row of, max = value + PICKS_MAX (a change sends newValue = value + len(pick)). None (fail closed)
    when there is no catalog, no game evidence (engine/gun_kits.json missing or broken, and no explicit kits) or no
    weapon_container."""
    if nth not in (0, 1) or not catalog()['ok'] or not isinstance(inv, dict) or not game_kits(kits).ok:
        return None
    m = inv.get(K_MAIN) or {}
    its, sls = money._data(m.get(K_ITEM)), money._data(m.get(K_SLOT))
    if sum(1 for i, s in zip(its, sls) if _u(i) == CONTAINER and _u(s) == CONTAINER_SLOT) != 1:
        return None
    have = {_u(x) for x in money._data((inv.get(K_WEAP) or {}).get(K_ITEM))}
    return {'src': 'gunkit', 'inv': nth, 'idx': 0, 'kind': 'gunkits', 'name': '%s’s weapon parts & finishes' % ('Lucia', 'Jason')[nth],
            'value': len(have), 'max': len(have) + PICKS_MAX}


def summary(receipt):
    """The patch-log line of the draft plan: {'what':'gunkits','inv','guns','parts','finishes','worn','ammo','items',
    'trials'} (trials: picks that wrote a trial; the receipt's guns[].trials say which)."""
    g = receipt.get('guns') or []
    return {'what': 'gunkits', 'inv': receipt.get('inv'), 'guns': sum(1 for x in g if x.get('new')),
            'parts': sum(len(x.get('parts') or []) for x in g), 'finishes': sum(len(x.get('finishes') or []) for x in g),
            'worn': sum(1 for x in g if x.get('wear')), 'ammo': len(receipt.get('ammo') or []), 'items': receipt.get('items'),
            'trials': sum(1 for x in g if x.get('trial'))}


# =====================================================================================================================
# Undo
# =====================================================================================================================
def undo_section(txt, receipt):
    """Take out of section text `txt` exactly what the edit of `receipt` wrote -> new text. Rows are found by guid,
    so it also works when other edits came later (their rows are renumbered); refused ('undo_stale') when the save no
    longer holds those rows as written (the game re-saved it with changes under them, or it is another save), or when
    taking them out would break a game rule (e.g. a later edit wore another new finish on the same gun: undo that one
    first)."""
    if not isinstance(receipt, dict) or receipt.get('what') != 'neon_weapons' or receipt.get('v') != UNDO_VERSION:
        raise WeaponError('undo_stale', 'not a receipt of this module')
    nth = receipt['inv']
    st = _Inv(txt, nth)
    W, M = [int(g) for g in receipt['weapons']], [int(g) for g in receipt['main']]
    P = [int(g) for g in receipt['parents']]
    if not (W or M or receipt['flags'] or receipt['qty'] or receipt['history']):
        return txt
    m, w = st.cols[K_MAIN], st.cols[K_WEAP]
    rw = sorted(r for r, g in enumerate(w[K_GUID]) if g in set(W))
    rm = sorted(r for r, g in enumerate(m[K_GUID]) if g in set(M))
    if len(rw) != len(set(W)) or len(rm) != len(set(M)):
        raise WeaponError('undo_stale', 'the rows of that edit are not all in this save')
    gone = set(W) | set(M)
    drop = {K_MAIN: set(rm), K_WEAP: set(rw)}
    for lk in LISTS:                                   # nothing else may hang under what goes
        rows = st.cols[lk].get(K_PARENT, [])
        for r, p in enumerate(rows):
            if r not in drop.get(lk, ()) and 0 <= p < len(st.parents) and st.parents[p] in gone:
                raise WeaponError('undo_stale', 'something else now hangs under a row of that edit')
    if any(st.parents.count(g) != 1 for g in P):
        raise WeaponError('undo_stale', 'a ParentGuids entry of that edit is not there once')
    rp = sorted(st.parents.index(g) for g in P)
    for lk in LISTS:
        for r, p in enumerate(st.cols[lk].get(K_PARENT, [])):
            if r not in drop.get(lk, ()) and p in rp:
                raise WeaponError('undo_stale', 'a ParentGuids entry of that edit is still in use')
    edits, exp = {}, json.loads(json.dumps(st.inv))
    D = money._data

    def put(key, toks, vals_holder, vals):
        edits[key] = toks
        col = vals_holder
        if isinstance(col, dict):
            col['$data'][:] = vals
        else:
            col[:] = vals

    shift = lambda p: p - bisect.bisect_left(rp, p)
    flags = {int(g): (old, new) for g, old, new in receipt['flags']}
    qty = {int(g): (old, new) for g, old, new in receipt['qty']}
    for lk in LISTS:
        cols = WEAPON_COLUMNS if lk == K_WEAP else MAIN_COLUMNS if lk == K_MAIN else (K_PARENT,)
        dr = drop.get(lk, set())
        if not dr and not rp and lk not in (K_MAIN,):
            continue
        for c in cols:
            if (lk, c) not in st.arr:
                continue
            toks, vals = list(st.toks((lk, c))), list(D(st.inv[lk][c]))
            keep = [r for r in range(len(vals)) if r not in dr]
            nt, nv = [toks[r] for r in keep], [vals[r] for r in keep]
            if c == K_PARENT and rp:
                nv = [shift(p) for p in nv]
                nt = [t if int(t) == p else _tok(p) for t, p in zip(nt, nv)]
            if lk == K_MAIN and c in (K_FLAG, K_QTY):
                gk = [m[K_GUID][r] for r in keep]
                book = flags if c == K_FLAG else qty
                for i, g in enumerate(gk):
                    if g in book and nv[i] == book[g][1]:
                        nv[i] = book[g][0]
                        nt[i] = _tok(nv[i])
            if nt != toks:
                put((lk, c), nt, exp[lk][c], nv)
    toks, vals = st.toks(K_ITEMS), list(st.reg)
    nt, nv = [], []
    for t, e in zip(toks, vals):
        lid, row = e & 15, e >> 4
        if (lid == 1 and row in drop[K_MAIN]) or (lid == 3 and row in drop[K_WEAP]):
            continue
        new = e
        if lid == 1 and rm:
            new = ((row - bisect.bisect_left(rm, row)) << 4) | 1
        elif lid == 3 and rw:
            new = ((row - bisect.bisect_left(rw, row)) << 4) | 3
        nt.append(t if new == e else _tok(new))
        nv.append(new)
    if nt != toks:
        put(K_ITEMS, nt, exp[K_ITEMS], nv)
    if rp:
        toks = st.toks(K_PARENTS)
        keep = [i for i in range(len(toks)) if i not in set(rp)]
        put(K_PARENTS, [toks[i] for i in keep], exp[K_PARENTS], [st.parents[i] for i in keep])
    still = {_u(w[K_ITEM][r]) for r in range(st.n_weap) if r not in drop[K_WEAP]}
    gone_h = {int(h, 16) for h in receipt['history']} - still
    if gone_h & set(st.history):
        keep = [i for i, h in enumerate(st.history) if h not in gone_h]
        edits[K_HIST] = [st.toks(K_HIST)[i] for i in keep]
        exp[K_HIST] = [exp[K_HIST][i] for i in keep]
    new = _splice_arrays(txt, st.arr, edits)
    got = _verify(txt, new, st, exp)
    bad = audit(got, nth, specs={int(h, 16) for h in receipt.get('touched') or []})
    if bad:
        raise WeaponError('undo_stale', '; '.join(bad))
    return new


def undo(b, receipt):
    """Take out of save b exactly what add() wrote (its receipt) -> new save bytes. On the save add() returned it
    gives back the original bytes; written the editor's way (money._load, the change, money._rebuild)."""
    ents, secs, gaps, head, tail, i = _inventory_txt(b)
    new = undo_section(secs[i], receipt)
    if new == secs[i]:
        return b
    secs[i] = new
    out = money._rebuild(head, ents, secs, gaps, tail)
    if receipt.get('sha_after') == _sha(b) and receipt.get('json_before') and _json_sha(out) != receipt['json_before']:
        raise WeaponError('verify_failed', 'undo did not give back the original save')
    return out
