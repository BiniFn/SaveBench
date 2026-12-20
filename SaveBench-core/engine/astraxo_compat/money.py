# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# STORY_GARMENTS and LUXURY_WATCHES from Save Garage's engine/itemcatalog.py; COLL_SHELLS and COLL_HIDEOUT_WATCHES
# from its engine/collectibles2.py.
"""GTA VI 解密后 JSAV 存档的金额读取与修改。

存档里钱的结构（2026-11 在 PS5 真机上逐项验证）：

  库存 Inventories[n]（n = 0 / 1，两位主角）主列表是 6 个并列数组：
    Guids / ParentGuidIndices / ItemIds / SlotIds / Quantities / EquippedFlags
  ParentGuidIndices 是 ParentGuids 数组的下标，ParentGuids[下标] 是父物品的 Guid。
  每一行还要在 Items 数组里登记一项 (行号 << 4) | 1，没登记的行游戏直接忽略。

  钱是物品 currency_cash，数量就是金额。它放在「钱箱」物品里，钱箱挂在账户下面：

    bank_checking ─ 钱箱 ─ currency_cash      活期
    bank_savings  ─ 钱箱 ─ currency_cash      家庭储蓄，每完成一个储蓄目标游戏多给一个钱箱
    钱包          ─ 钱箱 ─ currency_cash      现金（格子 slotid_currency_cash_20000）

  游戏里的「限额」就是钱箱的容量：金额超过容量，读档时被压回容量。
  要超过限额，得在账户下面加钱箱。物品和格子的编号是名字的 Jenkins one-at-a-time 哈希（joaat）。

  另有三处镜像要跟着改，否则数字对不上：统计区（编号 262 活期、274 现金+活期、275 家庭储蓄）、
  活期流水最后一条、储蓄流水最后一条。
"""
import json, os, random, re, struct, sys, zlib


def joaat(name):
    h = 0
    for c in name.encode():
        h = (h + c) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


MONEY_CAT = joaat('currency_cash')                      # 2084597891
BOX_SLOT = joaat('slotid_currency_cash_container')      # 钱箱在账户下面占的格子
CASH_SLOT = joaat('slotid_currency_cash_20000')         # 4163145158
CASH_MAX = 20000
# 三个大钱箱 (钱箱物品, 钱的格子, 容量)。编号由前两档储蓄钱箱的命名规律推出，游戏自带的解锁目录里有这三项。
# 挂在储蓄账户和活期账户下面都有效（真机：储蓄 2,000,000，活期 1,985,000）。
BIG_BOXES = ((0xa61b8949, joaat('slotid_currency_cash_400000'), 400000),
             (0x6ab81283, joaat('slotid_currency_cash_500000'), 500000),
             (0x88e64edf, joaat('slotid_currency_cash_1000000'), 1000000))
ACCOUNTS = {
    # 活期第 2 档钱箱的格子名没破解出来，只知道编号和容量。账户下还有一个空钱箱 0x26457c8e（推测 15,000），不动它。
    'bank': (joaat('bank_checking'), ((0x33894998, 2177639769, 85000),) + BIG_BOXES),
    'savings': (joaat('bank_savings'), ((0xcfefdcf1, joaat('slotid_currency_cash_5000'), 5000),
                                        (0xb84a2da6, joaat('slotid_currency_cash_95000'), 95000)) + BIG_BOXES),
}
MONEY_KINDS = ('bank', 'savings', 'cash', 'pending', 'stash')         # bank.KINDS: what patch leaves to bank.write
# Experimental: above the normal limit, extra copies of the 1,000,000 box are added under the account.
# Not yet verified on a PS5 that the game honours more than one box of the same kind.
EXTRA_BOX = BIG_BOXES[2]
ACCOUNT_MAX = 999999999
# Character stat bars: section 0x22a87829 keeps one 37-int array per character (Lucia's set, then Jason's). Indexes 0-3
# are the capacities healthmax, staminamax, meleestaminamax and specialabilitymax (Focus, the game's name for the special
# ability), mirrored at 30-33. The stats section keeps two more copies per character, points.<name> and rank.<name>; in
# every game-written save they are equal and never below the bar (the bar can sit below them), so raising a bar raises
# them too (checked on the 85 distinct saves on this PC, 2026-11-29; names are joaat matches of Save Garage's stat names).
SEC_SKILL, K_SKILL_LIST, K_SKILL_VALS, SKILL_MIRROR, SKILL_MAX = 0x22a87829, '$0xdad204f6', '$0x749dbb9e', 30, 100
SKILL_NAMES = ('Health', 'Stamina', 'Melee stamina', 'Focus')
SKILL_QUALS = ('healthmax', 'staminamax', 'meleestaminamax', 'specialabilitymax')
# Ammo: main-list rows at slotid_ammo under the character root; the quantity is the round count. These are the 21 types the
# user's finished save holds (2026-11-28) with the amount it holds of each, the full load that Max fills to. Names are
# joaat matches; 0x6d3194f3 has no known name.
AMMO_FULL = [(joaat('ammo_' + n), label, full) for n, label, full in (
    ('pistol', 'Pistol', 100), ('revolver', 'Revolver', 100), ('shotgun', 'Shotgun', 100), ('smg', 'SMG', 300),
    ('rifle', 'Rifle', 300), ('mg', 'Machine gun', 200), ('sniper', 'Sniper', 80), ('sporting', 'Sporting rifle', 200),
    ('marksman', 'Marksman', 120), ('minigun', 'Minigun', 300), ('launched_spear', 'Spear gun', 10), ('launched_rpg', 'RPG', 5),
    ('launched_grenade', 'Grenade launcher', 12), ('thrown_grenade', 'Grenades', 5), ('thrown_bomb', 'Sticky bombs', 5),
    ('thrown_flashbang', 'Flashbangs', 3), ('molotov', 'Molotovs', 5), ('special_flare', 'Flares', 3),
    ('special_stun', 'Stun rounds', 12), ('fuel', 'Fuel', 999))] + [(0x6d3194f3, 'Special ammo', 8)]
AMMO = {h: label for h, label, _ in AMMO_FULL}
AMMO_CAP = {h: full for h, _, full in AMMO_FULL}
STAT_CASH = (552, 3273)
STAT_CHECKING, STAT_CASH_PLUS_CHECKING, STAT_SAVINGS = 262, 274, 275
SEC_INV, SEC_STAT, SEC_LEDGER = 0xd3f59a5e, 0x0635cbd9, 0x6296c122
K_MAIN, K_GUID, K_PARENT, K_ITEM, K_SLOT, K_QTY, K_FLAG = '$0xfc8f2620', '$0xb4bfeab1', '$0xc5730137', '$0xbe8e255c', '$0x12ae4287', '$0xe3fead7a', '$0x63b44f39'
K_ITEMS, K_PARENTS = '$0xabb1e011', '$0xd558e4da'
K_SUBLISTS = ('$0x6ebbccb1', '$0xc500ddf4', '$0x9098d12e', '$0x1085013f')
LEDGER_CHECKING, LEDGER_SAVINGS = '$0x1e1e8a08', '$0xf4a14422'
K_ENTRY, K_OWNER, K_DELTA, K_BALANCE = '$0x9d8e7980', '$0x6d0bd92f', '$0xa662d8be', '$0x818f6f6d'


class SaveError(Exception):
    pass


# The JSON document ends right after the last section with ']\r\n}' (it closes the section list and the document), then
# only zero bytes follow: all 170 distinct saves on this PC, game-written or ours (2026-12-01; engine/test_tail_check.py
# checks it). A save cut short, or damaged there, has other bytes or none: _rebuild would put them back, then the game's
# zero bytes, and an edit or a Save Swap would write a file the game cannot read. _load refuses it as layout_changed
# (0.3.2): read_slot shows the slot locked, an edit or a Save Swap ends as save_layout_changed and nothing is written.
TAIL = b']\r\n}'


def _load(b):
    if b[:4] != b'JSAV':
        raise SaveError('not_jsav')
    n = sum(struct.unpack_from('<II', b, 8))
    ents = [list(struct.unpack_from('<IIIII', b, 16 + 20 * i)) for i in range(n)]
    secs = [b[e[3]:e[3] + e[4]] for e in ents]
    gaps = [b[ents[i][3] + ents[i][4]:ents[i + 1][3]] for i in range(n - 1)]
    end = ents[-1][3] + ents[-1][4]
    if b[end:end + 4] != TAIL:      # cut short (a section, or the whole tail, missing) or damaged after the last section
        raise SaveError('layout_changed')
    return ents, secs, gaps, b[:ents[0][3]], b[end:end + 4]


# Zero bytes after the JSON, as the game writes them: the JSON document ends at `end` (just past its closing '}'), then
# come at least 2 zero bytes and more up to the next multiple of 16, so 2..17 of them and the file is
# 16 * ceil((end + 2) / 16) bytes. Measured 2026-12-01 on the 116 distinct game-written saves on this PC (memory.dat and
# SARC slots, all 16 values of end % 16, no exception; engine/test_padding.py checks it). The game never writes 0 or 1
# zero bytes (the old 16-byte padding wrote 0 at end % 16 = 0 and 1 at 15) and never more than 17, so the size follows
# from the JSON alone: a save whose JSON got shorter gets shorter too, as when the game writes it (it used to be padded
# back to its original length).
def _padding(end):
    return 2 + (-(end + 2)) % 16


def _rebuild(head, ents, secs, gaps, tail):
    out = bytearray(head)
    for i, s in enumerate(secs):
        json.loads(s)
        ents[i][3], ents[i][4] = len(out), len(s); out += s
        if i < len(secs) - 1:
            out += gaps[i]
    out += tail
    for i, e in enumerate(ents):
        struct.pack_into('<IIIII', out, 16 + 20 * i, *e)
    out += b'\0' * _padding(len(out))
    return bytes(out)


def _sec(ents, h):
    for i, e in enumerate(ents):
        if e[0] == h:
            return i
    raise SaveError('layout_changed')


# ---- 按字节改，不重排 JSON：游戏对格式敏感，原文保持不动最稳 ----

def _main(txt, nth):
    """第 nth 个库存主列表的起始位置。"""
    p = txt.index(b'"$0x789bdd41":')
    for _ in range(nth + 1):
        p = txt.index(b'"%s":' % K_MAIN.encode(), p + 1)
    return p


def _array_end(txt, nth, key):
    """第 nth 个库存里（主列表起）第一个 key 数组的 ']' 位置。"""
    return txt.index(b']', txt.index(b'"%s":' % key.encode(), _main(txt, nth)))


def _append(txt, nth, key, value):
    e = _array_end(txt, nth, key)
    return txt[:e] + b',' + value + txt[e:]


def _set(txt, span, idx, old, new):
    it = txt[span[0]:span[1]].split(b',')
    if it[idx] != str(old).encode():
        raise SaveError('verify_failed')
    it[idx] = str(new).encode()
    return txt[:span[0]] + b','.join(it) + txt[span[1]:]


def _qty_span(txt, nth):
    e = _array_end(txt, nth, K_QTY)
    return txt.rindex(b'[', 0, e) + 1, e


def _stat_span(txt):
    p = txt.index(b'"$0x97232209":'); p = txt.index(b'"$0x450ce2f0":', p)
    s = txt.index(b'[', p) + 1
    return s, txt.index(b']', s)


def _ledger_set(txt, list_key, entry_id, delta, balance, new_delta, new_balance):
    s = txt.index(b'"%s":[' % list_key.encode()); e = txt.index(b']', s)
    k = txt.rfind(b'"%s":%d,' % (K_ENTRY.encode(), entry_id), s, e)
    old = b'"%s":%d,"%s":%d}' % (K_DELTA.encode(), delta, K_BALANCE.encode(), balance)
    k = txt.find(old, k, e) if k >= 0 else -1
    if k < 0:
        raise SaveError('ledger_not_found')
    return txt[:k] + b'"%s":%d,"%s":%d}' % (K_DELTA.encode(), new_delta, K_BALANCE.encode(), new_balance) + txt[k + len(old):]


# ---- 读 ----

def _data(x):
    return (x.get('$data') or []) if isinstance(x, dict) else (x or [])


def _inventory(sec_txt, nth):
    inv = json.loads(sec_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'][nth]
    f = inv.get(K_MAIN) or {}
    v = {'guid': _data(f.get(K_GUID)), 'parent': _data(f.get(K_PARENT)), 'item': _data(f.get(K_ITEM)), 'slot': _data(f.get(K_SLOT)),
         'qty': _data(f.get(K_QTY)), 'parents': _data(inv.get(K_PARENTS))}
    v['used'] = set(v['guid']) | set(v['parents'])
    for k in K_SUBLISTS:
        v['used'] |= set(_data((inv.get(k) or {}).get(K_GUID)))
    return v


def _children(v, row):
    """挂在第 row 行物品下面的行号。"""
    g = v['guid'][row]
    if g not in v['parents']:
        return []
    p = v['parents'].index(g)
    return [r for r in range(len(v['guid'])) if v['parent'][r] == p and r != row]


def _account(v, kind):
    """账户下的钱箱：[{box 物品, box_row, money_row 或 None, qty, qty1, rows, cap 或 None}]，没有这个账户返回 None。
    0.5.6 (2026-12-05, the owner: "it have to be exact the same amount in the game"): a box can hold more than one money
    row. The game's own box 0xdb44180c does (his save: 666 rows, $4,000,000; the app read only the first, $1,500,000, and
    showed $998,999,764 where the game shows $1,001,499,764). The game counts every row: on the 30 game-written saves of
    this PC with such a box, the last checking ledger balance is the sum of all rows. `qty` is that sum, `qty1` the first
    row's amount, `rows` every money row (money_row = rows[0])."""
    root_item, table = ACCOUNTS[kind]
    if root_item not in v['item']:
        return None
    caps = {box: cap for box, _, cap in table}
    out = []
    for r in _children(v, v['item'].index(root_item)):
        if v['slot'][r] != BOX_SLOT:
            continue
        rows = [c for c in _children(v, r) if v['item'][c] == MONEY_CAT]
        m = rows[0] if rows else None
        out.append({'box': v['item'][r], 'box_row': r, 'money_row': m, 'qty': sum(v['qty'][c] for c in rows),
                    'qty1': v['qty'][m] if m is not None else 0, 'rows': [(c, v['qty'][c]) for c in rows],
                    'cap': caps.get(v['item'][r])})
    return out


def scan(b, policy=None):
    ents, secs, _, _, _ = _load(b)
    inv_txt = secs[_sec(ents, SEC_INV)]
    n_inv = len(json.loads(inv_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41'])
    items = []
    from . import bank# 2026-12-11: bank, Family Savings, BuckMe pending and the bed stash, with
    for n in range(n_inv):                       # what of it shops can spend
        v = _inventory(inv_txt, n)
        if not v['qty']:
            continue
        got, seen = bank.rows(v, n)              # 'value' is every row of an account's boxes, 'max' what the game can show
        items += got
        for k, q in enumerate(v['qty']):
            if v['item'][k] in AMMO:
                items.append({'inv': n, 'idx': k, 'type': v['slot'][k], 'kind': 'ammo', 'name': AMMO[v['item'][k]], 'value': q,
                              'max': max(AMMO_CAP[v['item'][k]], q)})
            if v['item'][k] == MONEY_CAT and k not in seen:
                cash = v['slot'][k] == CASH_SLOT
                items.append(dict({'inv': n, 'idx': k, 'type': v['slot'][k], 'kind': 'cash' if cash else 'other', 'value': q}, **({'max': CASH_MAX} if cash else {})))
    try:
        chars = json.loads(secs[_sec(ents, SEC_SKILL)])['$0x7a47cb05']['$0x22a87829'][K_SKILL_LIST]
        for c, ch in enumerate(chars):
            vals = ch[K_SKILL_VALS]['$data']
            for k in range(4):
                items.append({'src': 'skill', 'inv': c, 'idx': k, 'kind': 'skill', 'name': SKILL_NAMES[k], 'value': vals[k], 'max': SKILL_MAX})
    except (SaveError, KeyError, IndexError, TypeError):
        pass
    items += character_items(ents, secs)
    items += collectible_items(ents, secs)
    items += carfix_items(ents, secs)
    items += garagemove_items(ents, secs)
    items += phonefix_items(ents, secs, policy)
    items += _phone_items(ents, secs, policy)
    if _kind_on(policy, 'gangops'):
        items += gang_items(ents, secs)
    extra = {}
    try:
        from . import world_127# 1.2.7: what an unfinished story mission still needs (Gear Up, shop steps)
        hold = world_127.story_hold(ents, secs)
    except Exception:                            # never in the way of reading the save: then nothing is held back
        hold = {'known': False, 'gearup': False, 'shopSteps': []}
    try:
        items += unlock_items(_invs(inv_txt), extra, worn_kits(ents, secs), hold)
        items += record_items(ents, secs)
    except (KeyError, IndexError, TypeError, ValueError):
        pass
    items += _outfit_items(ents, secs)
    try:
        regions, want = _fog(secs[_sec(ents, SEC_FOG)]), unlocks().get('fog') or []
        if regions is not None and want:
            have = {r for r, _ in regions}
            items.append({'src': 'fog', 'inv': 0, 'idx': 0, 'kind': 'fog', 'name': 'Full map revealed',
                          'value': sum(1 for r, _ in want if r in have), 'max': len(want)})
    except SaveError:
        pass
    items += tracker_items(b)
    items += variant_items(b)
    items += goldcamo_items(b)
    items += medal_items(b)
    items += property_items(b)
    items += upgrade_items(b)
    items += profile_items(b)
    items += playtime_items(secs[_sec(ents, SEC_STAT)])
    if _kind_on(policy, 'playas'):               # 2026-12-10 Trial: Play as an NPC (play_as): Lucia as Mandy. Under the
        items += playas_items(b)                 # policy only (app.money_policy: the owner build, until he says otherwise)
    if _kind_on(policy, 'characters'):           # 2026-12-11 Trial: the Characters category (characters), the same rule
        items += npc_look_items(b)
    if _kind_on(policy, 'explore'):              # 2026-12-10 Trial: the exploration pack (explore_trials); it runs each
        items += explore_items(b)                # feature on a copy to see what is left, so only the editor's scan asks
    items.sort(key=lambda x: (x.get('src', 'inv'), x['inv'], x['idx']))
    st = json.loads(secs[_sec(ents, SEC_STAT)])['$0x7a47cb05']['$0x0635cbd9']['$0x97232209']
    stats = st['$0x450ce2f0']['$data']
    info = {'items': items, 'stats': stats, 'statIds': st['$0x92f37a48']['$data'], 'statChars': st['$0x46be9d78']['$data'],
            'statCash': [stats[i] for i in STAT_CASH], 'ledger': None, 'savings': None, 'ledgers': {}, 'garageFree': extra.get('garageFree'),
            'storyHold': hold}
    book = None
    try:
        book = json.loads(secs[_sec(ents, SEC_LEDGER)])['$0x24d043f2']['$0x6296c122']['$0x45a134ec']
        for l in book[LEDGER_CHECKING]:                     # 两位主角的活期流水混在一起，各取最后一条
            info['ledgers'][l[K_OWNER] - 0xc0000002] = {'entry': l[K_ENTRY], 'amount': l[K_DELTA], 'balance': l[K_BALANCE]}
        info['ledger'] = info['ledgers'].get(0)
        l = book[LEDGER_SAVINGS][-1]
        info['savings'] = {'entry': l[K_ENTRY], 'amount': l[K_DELTA], 'balance': l[K_BALANCE]}
    except Exception:
        pass
    info['items'] = bank.with_queue(items, book)
    return info


# ---- Unlocks: wardrobe items, weapons, ammo types and garage cars, copied from a save the game wrote (engine/unlocks.json,
# built by tools/build_unlock_catalog.py from the user's "super cars" save, 2026-11-28). Inventory lists: 1 main, 2 cars,
# 3 weapons, 4 wardrobe, 5 character; every row is registered in Items as (row << 4) | list. A wardrobe item is a list-4 row
# under the character's wardrobe root. A weapon is a list-3 row under the weapon container with its kit and mods as main-list
# rows under it; no other section refers to weapon, wardrobe or car rows by guid (checked on the super save). A car is a
# record in section 0x7e56d644 (its bytes carry joaat(model) at byte 20; $0x5405a4f4 is the CRC32 of the bytes) plus a
# list-2 row in Lucia's inventory that names the record ($0xd65b1f97, signed) and parks it in a garage_0N row (N spots,
# slotid_vehicle_0..N-1), with its trunk and mods as main-list rows under it. Row guids are random 64-bit numbers, as the
# game writes them. Items counts: the super save holds 5,832 in Lucia's inventory and loads, so Save Garage's 4,095 limit
# is not the game's. ----
K_CAR_LIST, K_WEAP_LIST, K_WARD_LIST = K_SUBLISTS[0], K_SUBLISTS[1], K_SUBLISTS[2]
K_LINK, K_SEED, K_WARD_EXTRA = '$0xd65b1f97', '$0x851442d9', '$0x9dac6294'
K_CAR_BITS = '$0x28ce0fff'                     # VehicleBitSets (neon_vehicles VEH_COLS 'bits')
LISTS = (K_MAIN,) + K_SUBLISTS                      # list ids 1..5
SEC_VEH = 0x7e56d644
WARDROBE_ROOT, WARDROBE_SLOT = joaat('wardrobe'), joaat('slotid_wardrobe')
WEAPON_CONTAINER, WEAPON_CONTAINER_SLOT = joaat('weapon_container'), joaat('slotid_weapon_container')
OWNED_WEAPON_SLOT, UNOWNED_WEAPON_SLOT, K_WEAP_LOC = joaat('slotid_owned_weapons_0'), joaat('slotid_unowned_weapons_0'), '$0xce559722'
INVENTORY_ID = (0xc0000002, 0xc0000003)             # Lucia's and Jason's InventoryId
# A grenade or sticky bomb row always comes with its ammo row in game saves (Save Garage's evidence); the rest is unknown.
THROWN_AMMO = {joaat('weaponspec_thrown_grenade_default'): joaat('ammo_thrown_grenade'),
               joaat('weaponspec_thrown_bomb_default'): joaat('ammo_thrown_bomb'),
               # 2026-12-08 (a user: "no ammo for coil shocker when I added it"): these come with their ammo row too
               joaat('weaponspec_special_stungun_default'): joaat('ammo_special_stun'),
               joaat('weaponspec_special_flaregun_default'): joaat('ammo_special_flare'),
               joaat('weaponspec_thrown_molotov_default'): joaat('ammo_molotov')}
CHARACTER_ROOT, AMMO_SLOT = joaat('character'), joaat('slotid_ammo')
GARAGES = {joaat('garage_0%d' % n): n for n in range(1, 10)}
IMPOUND = {joaat('garage_container_impound'), joaat('garage_container_impound_ambient')}
INV_KEYS = ('$0x3e226822',) + LISTS + (K_ITEMS, K_PARENTS, '$0x767f4a33', '$0x62edb0ef')
_UNLOCKS = {}
_RNG = random.SystemRandom()


def unlocks():
    if not _UNLOCKS:
        base = getattr(sys, '_MEIPASS', None)
        path = os.path.join(base, 'engine', 'unlocks.json') if base else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'unlocks.json')
        try:
            with open(path, encoding='utf-8') as f:
                _UNLOCKS.update(json.load(f))
        except (OSError, ValueError):
            _UNLOCKS.update(wardrobe={}, weapons={}, ammo={}, cars=[])
    return _UNLOCKS


def _invs(sec_txt):
    return json.loads(sec_txt)['$0x7a47cb05']['$0xd3f59a5e']['$0x789bdd41']


def _rows(inv, key):
    cols = {k: _data(v) for k, v in (inv.get(key) or {}).items() if isinstance(v, (dict, list))}
    return [{k: c[i] for k, c in cols.items()} for i in range(len(cols.get(K_GUID, [])))]


def _wardrobe_root(inv):
    return next((r[K_GUID] for r in _rows(inv, K_MAIN) if r[K_ITEM] == WARDROBE_ROOT and r[K_SLOT] == WARDROBE_SLOT), None)


def _wardrobe_owned(inv, root):
    parents = _data(inv.get(K_PARENTS))
    return {r[K_ITEM] for r in _rows(inv, K_WARD_LIST) if r[K_PARENT] < len(parents) and parents[r[K_PARENT]] == root}


# 2026-12-15 (a player on Discord, owner: "fix it"): calling a ride in the Scooter Bros app crashed the game when every
# parking spot was filled with added cars; with some left empty it does not. Garage copies always leave this many spots of
# Lucia's garages free (Trial: not tested on a PS5 by us). A save the game itself filled is left as it is.
KEEP_FREE = 1


# 1.2.5 (2026-12-15), Save Garage 1.62.0 by NotHGM: 1d285cdb (property_ocean_beach_garage) is no garage of the game. Ocean
# Beach's garages are Thompson Court, Shore Court and Atlantic Court; cars put in its spots don't show on the map or in
# Scooter Bros. It is never given (neon_properties) and its spots never take a car.
GARAGE_NOT_IN_GAME = frozenset({0x1d285cdb})


def _garage_spots(inv):
    """Free car spots, as (garage row guid, n), for every garage_0N row that is not part of an impound and belongs to a
    property, in save order."""
    parents = _data(inv.get(K_PARENTS))
    main = _rows(inv, K_MAIN)
    item_of = {r[K_GUID]: r[K_ITEM] for r in main}
    taken = {(parents[r[K_PARENT]], r[K_SLOT]) for r in _rows(inv, K_CAR_LIST) if r[K_PARENT] < len(parents)}
    taken |= _named_spots(inv)                                     # 1.2.7: spots another car still names
    props, story = _garage_properties(inv), _story_parking(inv)
    out = []
    for r in main:
        n = GARAGES.get(r[K_ITEM])
        if not n or r[K_GUID] in story or r[K_PARENT] >= len(parents) or item_of.get(parents[r[K_PARENT]]) in IMPOUND or props.get(r[K_GUID]) is None:
            continue
        if props[r[K_GUID]] & 0xffffffff in GARAGE_NOT_IN_GAME:      # 1.2.5: no garage in the game
            continue
        out += [(r[K_GUID], k) for k in range(n) if (r[K_GUID], joaat('slotid_vehicle_%d' % k)) not in taken]
    return out


# Where a car is parked: a car row carries Properties = the item of the property its garage belongs to and ParkingSpots =
# its own slot (joaat slotid_vehicle_<n>), both as signed 32-bit numbers: the game writes them that way for 78 of 79
# garage-parked cars checked (2026-11-29). The cars added before that fix kept the donor save's values, so they pointed at
# a garage the player may not own and the Scooter Bros app could not deliver them ("unable to spawn").
K_CAR_PROP, K_CAR_SPOT, SLOT_PROPERTY = '$0xb4ca9f4d', '$0xc63eb2eb', joaat('slotid_property')
AMBIENT_PARKING = joaat('slotid_garage_container_ambient')


def _s32(h):
    h &= 0xffffffff
    return h - (1 << 32) if h >= 1 << 31 else h


def _story_parking(inv):
    """0.8.9: the guids of the garage rows that are a safehouse's own parking (they hang under a row in slot
    slotid_garage_container_ambient): the game parks its story cars there. No car is ever put or moved there (up to 0.8.8
    Garage copies and the planner took those spots for free ones)."""
    parents = _data(inv.get(K_PARENTS))
    rows = _rows(inv, K_MAIN)
    ambient = {r[K_GUID] for r in rows if r[K_SLOT] == AMBIENT_PARKING}
    return {r[K_GUID] for r in rows if r[K_ITEM] in GARAGES and 0 <= r[K_PARENT] < len(parents) and parents[r[K_PARENT]] in ambient}


SPOT_SLOTS = {joaat('slotid_vehicle_%d' % k) & 0xffffffff for k in range(16)}


def _named_spots(inv):
    """1.2.7 (Save Garage garage.py _taken, CHOOSING A SPOT 1.57.x, 6d9e1293; a player there: added cars landed "in spot 1
    when there is already a car there"): {(garage row guid, slot)} that a car row names in its Properties / ParkingSpots
    columns while it does not stand in that property's garage (an edition car in exclusive storage, a car on the phone
    list or out, an impounded car, a car standing in another property's garage). Such a spot counts as taken in every
    garage of that property, as Save Garage counts it. 112 of 385 saves on this PC hold one (most are the edition cars
    naming Thompson Court spot 0, which the game itself also uses; that spot then stays free, as at Save Garage)."""
    parents = _data(inv.get(K_PARENTS))
    props = _garage_properties(inv)
    by_prop = {}
    for g, p in props.items():
        if p is not None:
            by_prop.setdefault(p & 0xffffffff, []).append(g)
    out = set()
    for r in _rows(inv, K_CAR_LIST):
        pid, spot = (r.get(K_CAR_PROP) or 0) & 0xffffffff, (r.get(K_CAR_SPOT) or 0) & 0xffffffff
        if not pid or spot not in SPOT_SLOTS:
            continue
        here = props.get(parents[r[K_PARENT]]) if 0 <= r[K_PARENT] < len(parents) else None
        if here is not None and here & 0xffffffff == pid:
            continue                                # it stands in that property: (its garage, its slot) counts already
        for g in by_prop.get(pid, ()):
            out.add((g, spot))
    return out


def _garage_properties(inv):
    """{garage_0N row guid: item of the property row it belongs to (None when it belongs to none)}."""
    parents = _data(inv.get(K_PARENTS))
    node = {r[K_GUID]: (r[K_ITEM], r[K_SLOT], parents[r[K_PARENT]] if 0 <= r[K_PARENT] < len(parents) else None)
            for r in _rows(inv, K_MAIN)}
    out = {}
    for g, (item, _, up) in node.items():
        if item not in GARAGES:
            continue
        prop, seen = None, set()
        while up in node and up not in seen:
            seen.add(up)
            if node[up][1] == SLOT_PROPERTY:
                prop = node[up][0]
                break
            up = node[up][2]
        out[g] = prop
    return out


def _cars_misplaced(inv):
    """[(car row, (Properties, ParkingSpots) now, (Properties, ParkingSpots) where it is parked)] for every catalog car in a
    garage whose two values are still the donor's and do not match its own garage: cars added before the fix."""
    cat = {joaat('vehiclespec_%s_base_spec_item' % c['model']): (c['row'].get(K_CAR_PROP), c['row'].get(K_CAR_SPOT))
           for c in unlocks().get('cars') or []}
    parents = _data(inv.get(K_PARENTS))
    props = _garage_properties(inv)
    out = []
    for n, r in enumerate(_rows(inv, K_CAR_LIST)):
        if r.get(K_ITEM) not in cat or K_CAR_PROP not in r or K_CAR_SPOT not in r or not 0 <= r[K_PARENT] < len(parents):
            continue
        prop = props.get(parents[r[K_PARENT]])
        if prop is None:
            continue
        now, right = (r[K_CAR_PROP], r[K_CAR_SPOT]), (_s32(prop), _s32(r[K_SLOT]))
        if now == cat[r[K_ITEM]] and now != right:
            out.append((n, now, right))
    return out


def garagemove_items(ents, secs):
    """2026-12-04 Garage planner: one row (value 0) when the save has a car parked in one of the player's garages; a change
    to 1 carries the moves (neon_vehicles.move_garage_cars) and/or cars taken out (swap). 0.8.5: also when the save has
    any car on its list at all, so Remove on the Scooter Bros list works in a save without a garage car (the game keeps
    only the first 40 rows, PS5_ROWS_PROOF: a list over 40 needs cars taken out). A trial until tested on a PS5."""
    try:
        from . import neon_vehicles
        st = neon_vehicles._state(secs[_sec(ents, SEC_INV)], secs[_sec(ents, neon_vehicles.SEC_VEH)])
        gm = neon_vehicles.garage_map(st)
    except (ImportError, SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return []
    if not any(x['cars'] for x in gm) and not (st.get('why') != 'layout' and st.get('rows')):
        return []
    return [{'src': 'garagemove', 'inv': 0, 'idx': 0, 'kind': 'garagemove', 'name': 'Cars moved between garages',
             'value': 0, 'max': 1, 'garages': len(gm)}]


def carfix_items(ents, secs):
    """One edit row when cars added before the fix are in this save (value 0 = not repaired yet), else none."""
    try:
        bad = _cars_misplaced(_invs(secs[_sec(ents, SEC_INV)])[0])
    except (SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return []
    if not bad:
        return []
    return [{'src': 'carfix', 'inv': 0, 'idx': 0, 'kind': 'carfix', 'name': 'Added cars: garage and spot repaired',
             'value': 0, 'max': 1, 'cars': len(bad)}]


def phonefix_items(ents, secs, policy=None):
    """2026-12-03: one edit row when cars an editor put under the pool are in this save (Scooter Bros does not show them;
    neon_vehicles.move_to_personal moves them into personal storage), only with the phone list on."""
    if not _phone_on(policy):
        return []
    try:
        from . import neon_vehicles
        n = neon_vehicles.pool_fix_count(secs[_sec(ents, SEC_INV)], secs[_sec(ents, neon_vehicles.SEC_VEH)])
    except (ImportError, SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return []
    if not n:
        return []
    return [{'src': 'phonefix', 'inv': 0, 'idx': 0, 'kind': 'phonefix', 'name': 'Added cars: moved into Scooter Bros',
             'value': 0, 'max': 1, 'cars': n}]


def _phone_on(policy):
    """0.4.0: the build's policy turns the phone list on (neon_vehicles.build_policy; None, the default, keeps it off)."""
    return isinstance(policy, dict) and policy.get('phone') is True


def _phone_items(ents, secs, policy=None):
    """0.4.0 phone-list vehicles (engine/neon_vehicles.py): its one 'phonecars' row, only when the policy turns the phone
    list on; none without that module."""
    if not _phone_on(policy):
        return []
    try:
        from . import neon_vehicles
    except ImportError:
        return []
    return neon_vehicles.phone_items(ents, secs, policy)


# 0.4.0 kinds (engine/neon_vehicles.py, neon_weapons.py, neon_outfits.py): picked on the page's catalog lists, each change
# carries its picks. money.patch writes one only when the policy (app.policy_now, as app.money_policy passes it) turns
# its kind on; no policy (tools, the 0.3.x callers) leaves every one of them off (fail closed).
NEW_KINDS = ('phonecars', 'gunkits', 'presets', 'outfitwear', 'garments', 'gangops', 'named')
OUTFIT_KINDS = ('presets', 'outfitwear', 'garments', 'named')          # neon_outfits.KINDS ('named': 0.6.5, the game's list)


def _kind_on(policy, kind):
    """The policy releases 0.4.0 kind `kind` (phonecars: neon_vehicles' own switch 'phone')."""
    if kind == 'phonecars':
        return _phone_on(policy)
    if kind == 'named':                  # 0.6.5 the game's Saved Outfits list: released with the saved outfits
        kind = 'presets'
    return isinstance(policy, dict) and policy.get(kind) is True


def _outfit_items(ents, secs):
    """0.4.0 saved outfits and the garments.json clothes (engine/neon_outfits.py hook 1): its 'presets', 'outfitwear' and
    'garments' rows; none without that module or its catalog. unlock_rows never raises."""
    try:
        from . import neon_outfits
    except ImportError:
        return []
    return neon_outfits.unlock_rows(ents, secs)


def _repair_cars(txt):
    """Give every misplaced added car the Properties and ParkingSpots of the garage spot it is in -> (text, cars fixed)."""
    old = _invs(txt)[0]
    bad = _cars_misplaced(old)
    if not bad:
        return txt, 0
    s, e = _list_bounds(txt, 0, K_CAR_LIST)
    for col, pos in ((K_CAR_PROP, 0), (K_CAR_SPOT, 1)):
        k = txt.find(b'"%s":' % col.encode(), s, e)
        a = txt.find(b'[', k, e) if k >= 0 else -1
        q = txt.find(b']', a, e) if a >= 0 else -1
        if q < 0:
            raise SaveError('layout_changed')
        toks = txt[a + 1:q].split(b',')
        for n, now, right in bad:
            if toks[n] != b'%d' % now[pos]:
                raise SaveError('verify_failed')
            toks[n] = b'%d' % right[pos]
        new = txt[:a + 1] + b','.join(toks) + txt[q:]
        e += len(new) - len(txt)
        txt = new
    want = _invs(txt)[0]
    for n, now, right in bad:                    # read back: only those cells changed
        old_c = old[K_CAR_LIST]
        for col, pos in ((K_CAR_PROP, 0), (K_CAR_SPOT, 1)):
            vals = _data(old_c[col])
            vals[n] = right[pos]
    if old != want:
        raise SaveError('verify_failed')
    return txt, len(bad)


def _weapon_container(inv):
    return next((r[K_GUID] for r in _rows(inv, K_MAIN) if r[K_ITEM] == WEAPON_CONTAINER and r[K_SLOT] == WEAPON_CONTAINER_SLOT), None)


def _weapons_owned(inv):
    """Every weapon the character has a row of, in any slot (a second copy of a gun is never added)."""
    return {r[K_ITEM] for r in _rows(inv, K_WEAP_LIST)}


def _weapon_catalog(nth):
    """One catalog weapon per item for character nth: its owned-weapons row when the super save has one (that save keeps
    some guns twice, the second copy in another slot that points at storage 0xc0000102/3), else the row it has."""
    pick = {}
    for w in unlocks().get('weapons', {}).get(str(nth)) or []:
        cur = pick.get(w['item'])
        if cur is None or (cur['row'][K_SLOT] != OWNED_WEAPON_SLOT and w['row'][K_SLOT] == OWNED_WEAPON_SLOT):
            pick[w['item']] = w
    return list(pick.values())


def _character_root(inv, nth):
    slot = joaat('slotid_character_%d' % nth)
    return next((r[K_GUID] for r in _rows(inv, K_SUBLISTS[3]) if r[K_ITEM] == CHARACTER_ROOT and r[K_SLOT] == slot), None)


def _ammo_owned(inv, root):
    parents = _data(inv.get(K_PARENTS))
    return {r[K_ITEM] for r in _rows(inv, K_MAIN) if r[K_SLOT] == AMMO_SLOT and r[K_PARENT] < len(parents) and parents[r[K_PARENT]] == root}


# Story clothes (2026-12-05 audit; refreshed to Save Garage 1.52.0 on 2026-12-10): the 238 items tagged 'story' in Save
# Garage's item catalogue (GPL-3.0, NotHGM, engine/itemcatalog.py, from tools/gen_storyitems.py; our copy is
# engine/sgx/itemcatalog.py): 191 garments the story itself hands out or sells once, and 47 weapon kits (never wardrobe
# pieces, so they change nothing here). Among the garments: the 8 Mud Club race pieces (Thrillbillies), Lucia's Cellerica
# cap, Jason's Blue Surgeon Gloves (Fresh Evidence), and the 44 garments of the Mud Club merch stall in Thrillbillies.
# Owning one before its mission can stop that mission (Bird in the Hand's wardrobe step, Chapter 5; the Mud Club race;
# Thrillbillies asks you to buy an outfit at the stall, and with its stock owned there is nothing left to buy), so "All
# clothing" and the tiers leave out the ones a character does not own yet; they still come with the story, and the
# Unlocks panel can still add one picked by hand.
# 2026-12-10: the gloves and the 44 stall garments were missing here (the list was Save Garage 1.50.0's); "All clothing"
# added 42 of the stall's pieces. Whiteshark reported the softlock and sent the 44 ids (Discord); they are exactly the
# 44 Save Garage 1.52.0 tagged for its issue #129.
STORY_GARMENTS = frozenset((
    0x00663c84, 0x00e292b5, 0x00eb36e5, 0x02c11ce8, 0x03a335c5, 0x063f7dd9, 0x080c9f97, 0x0894970c, 0x0a233319,
    0x0c6e1c09, 0x0ca46b36, 0x0cb1ac53, 0x0e041161, 0x0e4ce3c3, 0x0e758813, 0x0eb4140c, 0x0ef64932, 0x14f5b874,
    0x18350895, 0x19c0bda9, 0x19df6e2d, 0x1b95f267, 0x1e015dba, 0x1eac0ce3, 0x239be3cc, 0x26f77cef, 0x2734929a,
    0x28d00594, 0x295fd6ea, 0x2b2a5e7a, 0x2be6afc3, 0x2beab321, 0x2c4957b3, 0x2c653a69, 0x2c65966e, 0x2d4b3165,
    0x2ee206ee, 0x2f1c94e7, 0x3009898d, 0x31747345, 0x31b30392, 0x31d5a7e2, 0x324745ad, 0x3266b406, 0x33c695c7,
    0x3421f55b, 0x342b975b, 0x349c8d36, 0x3616c698, 0x36f36229, 0x36f8c249, 0x37327447, 0x38065d83, 0x3a8aaeef,
    0x3b3c8e1c, 0x3b8e026d, 0x3bd7493f, 0x3df2b50d, 0x3e2ab6ef, 0x3ecf2f6c, 0x4244b86a, 0x434e35a0, 0x446da60c,
    0x45e381a0, 0x4665b0c8, 0x46cefaec, 0x4b76ed28, 0x4cde554c, 0x4fd5cabd, 0x5028444d, 0x5071bd4a, 0x5090d025,
    0x50f88a6e, 0x5159b317, 0x520e3438, 0x54763c5c, 0x555e2464, 0x57091078, 0x572496a3, 0x5845b63a, 0x5871bdc2,
    0x588726dd, 0x5b9b6240, 0x5cb1abb2, 0x5dda37fc, 0x5df2cdca, 0x60c5bbf0, 0x60daf863, 0x62ae0a73, 0x635f2675,
    0x639ca278, 0x6413ce09, 0x64572c77, 0x65540ede, 0x65761b58, 0x6856d78e, 0x692a9f4d, 0x69318308, 0x6970846a,
    0x6a4fcd11, 0x6a97658e, 0x6ab504ea, 0x6acd0b77, 0x6e7f7bae, 0x6ec63d37, 0x6ff3db61, 0x70bbc12e, 0x70c4d65d,
    0x71500633, 0x715f6fd5, 0x71ce2f14, 0x7260c7bb, 0x735ad275, 0x78331986, 0x78e5ea26, 0x79e5735b, 0x7bfeb245,
    0x7da2183b, 0x7ed8f429, 0x7f18c348, 0x80646787, 0x8126e940, 0x83a43efd, 0x84054c40, 0x840f48ac, 0x84807af7,
    0x84cde3a0, 0x85c10cd2, 0x86094201, 0x86907e3f, 0x87421b52, 0x87ddef72, 0x8a18fa6c, 0x8af6ecb7, 0x8c8642bf,
    0x8d2fbcf5, 0x8d88af91, 0x8da49816, 0x8e967c99, 0x8ea27e46, 0x916767e5, 0x91e0d92f, 0x92ac39dc, 0x9319ea69,
    0x94af362c, 0x94d10f9b, 0x94dc8fc6, 0x95587c52, 0x96178be5, 0x967d4685, 0x96ca337c, 0x97e22c2f, 0x98f34eb2,
    0x99834301, 0x9b775a81, 0x9c1bf672, 0x9c4880c9, 0x9d09b5d0, 0x9e2f7319, 0x9e2ff786, 0x9f65abb0, 0xa0bb0fa6,
    0xa0eac6b2, 0xa1e59519, 0xa3201269, 0xa33189a1, 0xa5ac3cfb, 0xa66d06e4, 0xa76cb8ab, 0xa9d4522f, 0xab657cd9,
    0xac0c448a, 0xac5c6ab0, 0xaec558f3, 0xaf27cfab, 0xb49856c4, 0xb5eedcd7, 0xb5efd5b1, 0xbb5ae258, 0xbd1cca53,
    0xbdfd1079, 0xbed2fd9f, 0xbeec3933, 0xc019b5a0, 0xc0eac5b3, 0xc1ad6678, 0xc2087f54, 0xc487db86, 0xc4d5737c,
    0xc609ab01, 0xc8db537a, 0xce38ac7f, 0xce737f21, 0xcfe4614a, 0xd39bb5c1, 0xd4526d76, 0xd4abd12b, 0xd4ffd87f,
    0xd59310a4, 0xd6587a06, 0xd7af164b, 0xd88c531c, 0xd9dae922, 0xda248785, 0xda4980bf, 0xda92f3d7, 0xdae69af9,
    0xdd6a1fb3, 0xe055d3ce, 0xe2d331af, 0xe2e00556, 0xe3c07ceb, 0xe4e24e72, 0xe7097c92, 0xe75209b5, 0xe801bee6,
    0xea653bb7, 0xec552a26, 0xecdc9233, 0xedd918f6, 0xf03ef4fc, 0xf0ec9058, 0xf1c72ab8, 0xf2abae5d, 0xf3922468,
    0xf41cffd6, 0xf5f852dd, 0xf622a7d4, 0xf661a732, 0xf71dd6de, 0xf81cf70e, 0xf823d5f4, 0xf927f34a, 0xfa7c816b,
    0xfbb41b17, 0xfc7c62c9, 0xfec167a3, 0xffb3151d,
))

# Luxury watches (2026-12-05, Save Garage 1.50.0 tag 'watch', their issue #116): the 26 garment_s01_watch* pieces (14 for
# Lucia, 12 for Jason) that gang hideouts hand out. Owning one already can stop the hideout's watch counting as picked up,
# so "All clothing" leaves them out the same way (owned ones stay; one picked by hand still goes in).
LUXURY_WATCHES = frozenset((
    0x0f864f0d, 0x147077f4, 0x1ccf08bd, 0x1dbc24ac, 0x2c012721, 0x3ca00518, 0x484bb7db, 0x4a5c93b6, 0x4fe62ba4,
    0x5bee36d9, 0x617aea39, 0x7b0f8c4a, 0x7df8abe8, 0x89072839, 0x9287928c, 0x96bcbc6a, 0x98d147cd, 0xa01e4c13,
    0xa7c2bd02, 0xc4b12183, 0xd05adc09, 0xd683c528, 0xd9bfe381, 0xddaa75d6, 0xde00e343, 0xfe46ac8e,
))


# 1.2.5 (2026-12-15), Save Garage 1.58.0 by NotHGM (items.py WORN NOW, worn_kits; olireed on Discord, PS5): the outfit a
# character has on can hold a garment the character does not own yet (the story dresses Jason in an undershirt it gives
# him later; a Hawaiian shirt is worn open over a T-shirt). "All clothing" gave such a garment a wardrobe row not marked
# worn: the outfit says it is on, the row says it is not, a pair the game never writes. The game's wardrobe then ticks it
# as worn and picking it takes it off. So "All clothing" leaves out a garment (Save Garage catalogue kind 'clothing',
# exactly its rule) whose kit is among the IncludedKits of the outfit the character has on and that it does not own;
# once the character wears something else in the game, the same add gives it. Not tested on a PS5 (nor by Save Garage).
# Save Garage 1.57.0 by NotHGM ("Lucia's piercings kept coming back", vitherenegade): its Add everything leaves out the
# shop's face piercings, the catalogue's piercings in the MAIN list (kind 'piercing', list 1; 28, all Lucia's). Our
# "All clothing" writes wardrobe-list rows only, and unlocks.json holds none of those 28 (its 18 + 5 piercings are the
# game's own wardrobe-list ones, list 4, which Save Garage keeps adding): nothing to leave out here; the test pins it.
LOOKS_SEC = 0x9653b39d                     # Save Garage player.LOOKS: the section with the characters' outfits
_SG_CLOTHING = []


def _sg_clothing():
    """The items Save Garage's catalogue (sgx/itemcatalog.py, 1.57.0; the kinds are the same in 1.58.0) calls clothing."""
    if not _SG_CLOTHING:
        try:
            import itemcatalog
            _SG_CLOTHING.append(frozenset(int(e['id'], 16) for e in itemcatalog.ITEMS if e.get('k') == 'clothing'))
        except Exception:                  # no catalogue: nothing is left out, as before
            _SG_CLOTHING.append(frozenset())
    return _SG_CLOTHING[0]


def worn_kits(ents, secs):
    """{nth: frozenset of the KitNames of the outfit character nth has on} (Save Garage 1.58.0 items.worn_kits, through
    its player._active_outfit_kits). A character whose outfit cannot be read gets an empty set (nothing left out)."""
    try:
        import player as sgp
        lt = secs[_sec(ents, LOOKS_SEC)]
    except Exception:
        return {0: frozenset(), 1: frozenset()}
    out = {}
    for nth, who in ((0, 'lucia'), (1, 'jason')):
        try:
            r = sgp._active_outfit_kits(lt, who)
        except Exception:
            r = None
        out[nth] = frozenset(h & 0xffffffff for h in (r[2] if r else ()) if h is not None)
    return out


# ONE VEST ROW (2026-12-18; Save Garage 1.64.0 by NotHGM, 15a79d3 and 5b773fd, items.py ONE VEST ROW; lilchungus999 on its
# Discord: body armour bought in a colour came back black after "Unlock all clothing"). The game keeps exactly one vest at
# slotid_wardrobe_armor_torso and treats its colour as permanent; more rows there make it fall back to the black vest on
# load. "All clothing" gave every character every colour (Lucia 5 rows, Jason 4, on all 18 test saves). So no bulk add
# gives a vest (_ward_want; the page's Add all and Max everything leave the vest slot out), and picked pieces bring one
# only when the character holds none there and the same edit adds no other (_add_wardrobe; the rest is left out and
# named in the log). Save Garage's list: the 8 named vests and the two unnamed ones at that slot.
VEST_SLOT = joaat('slotid_wardrobe_armor_torso') & 0xffffffff
VEST_GARMENTS = frozenset({joaat('garment_s01_armortorsomilitary_%s_000_%03d' % (g, v)) & 0xffffffff
                           for g in ('fr1', 'mr1') for v in (1, 2, 3, 4)} | {0xc07229a3, 0x6ef3077f})


def _is_vest(item, slot):
    return item & 0xffffffff in VEST_GARMENTS and slot & 0xffffffff == VEST_SLOT


def _has_vest(inv):
    """True when inventory `inv` holds a vest row at the wardrobe's armour slot (any parent), as Save Garage looks."""
    w = inv.get(K_WARD_LIST) or {}
    return any(isinstance(i, int) and isinstance(s, int) and _is_vest(i, s)
               for i, s in zip(_data(w.get(K_ITEM)), _data(w.get(K_SLOT))))


def _ward_want(nth, have, worn=frozenset()):
    """The catalog wardrobe pieces "All clothing" counts for character nth: every piece but the story ones, the luxury
    watches, (1.2.5, Save Garage 1.58.0) the garments of the outfit it has on (worn: worn_kits(...)[nth]) not owned yet and
    (2026-12-18, Save Garage 1.64.0 ONE VEST ROW) the body armour vests it does not own."""
    clothing = _sg_clothing() if worn else frozenset()
    return [(item, slot) for item, slot in unlocks()['wardrobe'].get(str(nth), [])
            if item in have or (item & 0xffffffff) not in STORY_GARMENTS and (item & 0xffffffff) not in LUXURY_WATCHES
            and not ((item & 0xffffffff) in worn and (item & 0xffffffff) in clothing) and not _is_vest(item, slot)]


# The Mud Club merch stall's stock, per character (Save Garage 1.52.0, its issue #129; Whiteshark sent the same 44 ids):
# 23 of Lucia's and 21 of Jason's, every one a story piece (STORY_GARMENTS; tested). save_doctor's 'stall' set is this list.
STALL_GARMENTS = {
    0: frozenset(int(x, 16) for x in (
        '03a335c5 0894970c 26f77cef 31d5a7e2 33c695c7 342b975b 37327447 434e35a0 5090d025 6413ce09 65540ede 8126e940 '
        '84054c40 9319ea69 a76cb8ab b5efd5b1 c4d5737c d4ffd87f d7af164b ea653bb7 f0ec9058 f5f852dd fc7c62c9').split()),
    1: frozenset(int(x, 16) for x in (
        '349c8d36 4665b0c8 5028444d 5871bdc2 62ae0a73 6ec63d37 70bbc12e 7f18c348 87421b52 87ddef72 8d88af91 916767e5 '
        '91e0d92f 94af362c 96178be5 bdfd1079 c019b5a0 c0eac5b3 d9dae922 e055d3ce f03ef4fc').split()),
}


def stall_lock(ents, secs):
    """2026-12-10 (the owner's yes): the Mud Club merch stall pieces (STALL_GARMENTS) that may not be added by hand yet:
    {nth: items} while the save has no Thrillbillies record, or its records cannot be read (save_doctor's own reading,
    _done_ids); {} once Thrillbillies is done. Owning the stall's stock before that mission stops it."""
    try:
        from . import save_doctor as sd# here, not at the top: save_doctor imports this module
    except ImportError:                          # a build without Save Doctor: the mission cannot be read, the stall stays locked
        return dict(STALL_GARMENTS)
    done = sd._done_ids(ents, secs)
    if done is not None and sd.MISSION['thrillbillies'][0] in done:
        return {}
    return dict(STALL_GARMENTS)


def stall_refuse(ents, secs, nth, items):
    """SaveError('stall_locked') when `items` (picked, typed or worn by hand for character nth) names a stall piece that
    stall_lock holds back, of either character (a typed code can name the other one's), and that character nth does not
    own yet; a piece it owns already changes nothing, as before."""
    want = {it & 0xffffffff for it in items} & STORY_GARMENTS        # every stall piece is a story piece (tested)
    if want:
        want &= frozenset().union(*stall_lock(ents, secs).values())
    if not want:
        return
    inv = _invs(secs[_sec(ents, SEC_INV)])[nth]
    root = _wardrobe_root(inv)
    have = {x & 0xffffffff for x in _wardrobe_owned(inv, root)} if root is not None else set()
    if want - have:
        raise SaveError('stall_locked')


def unlock_items(invs, info, worn=None, hold=None):
    """Edit rows: per character one wardrobe row (owned / all catalog items), one row per catalog weapon (1 = has it; idx =
    its place in _weapon_catalog) and one ammo-types row (types held / all 21); one row per catalog car (1 = Lucia already
    has that model); info['garageFree'] = free garage spots. worn: worn_kits() of the save (1.2.5), None for none.
    hold: world_127.story_hold() of the save (1.2.7): while Gear Up is not done, Jason's longarms the gun shop sells in it
    that he does not own yet carry 'storyHeld': 'gearup' (bulk adds leave them out; one picked by hand is still added)."""
    cat, items = unlocks(), []
    for n, who in ((0, 'Lucia'), (1, 'Jason')):
        root = _wardrobe_root(invs[n]) if n < len(invs) else None
        if cat['wardrobe'].get(str(n)) and root is not None:
            have = _wardrobe_owned(invs[n], root)
            want = _ward_want(n, have, (worn or {}).get(n, frozenset()))
            items.append({'src': 'wardrobe', 'inv': n, 'idx': 0, 'kind': 'wardrobe', 'name': '%s’s clothing' % who,
                          'value': sum(1 for item, _ in want if item in have), 'max': len(want)})
            if (hold or {}).get('shopSteps'):    # 1.2.7: clothes-shop story steps not done yet: the page warns before a bulk add
                items[-1]['shopSteps'] = [x['title'] for x in hold['shopSteps']]
    for n, who in ((0, 'Lucia'), (1, 'Jason')):
        want = _weapon_catalog(n)
        container = _weapon_container(invs[n]) if n < len(invs) else None
        if want and container is not None:
            have = _weapons_owned(invs[n])
            gear = n == 1 and bool((hold or {}).get('gearup'))
            if gear:
                from . import world_127
            for k, w in enumerate(want):
                row = {'src': 'gun', 'inv': n, 'idx': k, 'kind': 'gun', 'name': w.get('label', 'Weapon'),
                       'cls': w.get('cls', 'Other'), 'parts': w.get('parts', 0), 'value': int(w['item'] in have), 'max': 1}
                if gear and w['item'] not in have and w['item'] & 0xffffffff in world_127.GEARUP_GUNS:
                    row['storyHeld'] = 'gearup'
                items.append(row)
        want = cat.get('ammo', {}).get(str(n)) or []
        root = _character_root(invs[n], n) if n < len(invs) else None
        if want and root is not None:
            have = _ammo_owned(invs[n], root)
            items.append({'src': 'ammotypes', 'inv': n, 'idx': 0, 'kind': 'ammotypes', 'name': '%s’s ammo types' % who,
                          'value': sum(1 for a in want if a[0] in have), 'max': len(want)})
    for n in (0, 1):
        want = cat.get('outfits', {}).get(str(n)) or []
        root = _wardrobe_root(invs[n]) if n < len(invs) else None
        if want and root is not None:
            have = _outfits_owned(invs[n], root)
            for k, o in enumerate(want):
                items.append({'src': 'outfit', 'inv': n, 'idx': k, 'kind': 'outfit', 'name': 'Outfit %d' % (k + 1),
                              'item': '%08x' % (o['item'] & 0xffffffff), 'value': int(o['item'] in have), 'max': 1})
    items += _gunkit_items(invs)
    if cat['cars'] and invs and _rows(invs[0], K_CAR_LIST):
        have = set(_data(invs[0][K_CAR_LIST].get(K_ITEM)))
        info['garageFree'] = max(0, len(_garage_spots(invs[0])) - KEEP_FREE)   # KEEP_FREE stay empty
        for k, c in enumerate(cat['cars']):
            if c['model'] in GARAGE_HIDDEN or _buildless(c):
                continue                         # 0.4.0: not offered as a Garage copy (owner, 2026-12-01)
            item = c.get('item') or joaat('vehiclespec_%s_base_spec_item' % c['model'])      # 'item': cars whose model name is unknown
            items.append({'src': 'car', 'inv': 0, 'idx': k, 'kind': 'car', 'name': c['name'], 'model': c['model'],
                          'cls': c.get('cls') or 'Cars', 'value': int(_s32(item) in have or item in have), 'max': 1,
                          'rec': bool(c.get('record'))})     # 0.4.0: a copy with a record counts toward the phone list's cars
    return items


# 0.4.0 (owner, 2026-12-01): Garage copies stay, but not their 8 aircraft (the phone list offers aircraft, as trials) and
# not the Blade 500 boat. unlocks.json 'cars' model names; the 'Unnamed car' entries named by their Neon Tide model.
GARAGE_HIDDEN = frozenset(('buzzard', 'cargobob', 'polmav',
                           'car_76a6c58c',       # jet2
                           'car_8c75e61f',       # duster2
                           'car_609e6002',       # mallard
                           'car_97f01789',       # lazer
                           'car_c4132b34',       # valkyrie
                           'car_e2d35a72'))      # blade500, a boat


def _gunkit_items(invs):
    """0.4.0 weapon parts & finishes (engine/neon_weapons.py): one 'gunkits' row per character, when the catalog, the
    game's kits (engine/gun_kits.json) and the weapon_container are there; none otherwise (fail closed). A broken part
    of that data leaves out these rows only, never the other unlock rows."""
    try:
        from . import neon_weapons
    except ImportError:
        return []
    out = []
    for n in (0, 1):
        try:
            row = neon_weapons.gunkit_row(invs[n], n) if n < len(invs) else None     # None without gun_kits.json
        except (SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
            row = None
        if row:
            out.append(row)
    return out


def _fresh(used, lo, hi):
    while True:
        v = _RNG.randint(lo, hi)
        if v not in used:
            used.add(v)
            return v


def _used_guids(invs):
    used = set()
    for inv in invs:
        for key in LISTS:
            used |= set(_data((inv.get(key) or {}).get(K_GUID)))
        used |= set(_data(inv.get(K_PARENTS)))
    return used


def _list_bounds(txt, nth, key):
    """Where list `key` of inventory nth sits in the section text: from its key to the next key of that inventory."""
    m = _main(txt, nth)
    s = m if key == K_MAIN else txt.index(b'"%s":' % key.encode(), m)
    later = [txt.find(b'"%s":' % k.encode(), s + 1) for k in INV_KEYS[INV_KEYS.index(key) + 1:]]
    later = [x for x in later if x > 0]
    if not later or s > txt.index(b'"%s":' % K_ITEMS.encode(), m):
        raise SaveError('layout_changed')
    return s, min(later)


def _append_rows(txt, nth, key, cols):
    """Append rows to list `key` of inventory nth; cols holds the text of every value, for exactly the list's columns."""
    have = [k for k, v in (_invs(txt)[nth].get(key) or {}).items() if isinstance(v, (dict, list))]
    if set(have) != set(cols) or len({len(v) for v in cols.values()}) != 1:
        raise SaveError('layout_changed')
    for col, vals in cols.items():
        s, e = _list_bounds(txt, nth, key)
        k = txt.find(b'"%s":' % col.encode(), s, e)
        q = txt.find(b']', k, e) if k >= 0 else -1
        if q < 0:
            raise SaveError('layout_changed')
        sep = b',' if txt[txt.rindex(b'[', k, q) + 1:q].strip() else b''
        txt = txt[:q] + sep + b','.join(vals) + txt[q:]
    return txt


def _text(v):
    return b'true' if v is True else b'false' if v is False else b'%d' % v


# Wardrobe categories from the game's own slot names (joaat of slotid_wardrobe_*); a slot not named here is "Other".
WARD_CATEGORIES = (('Tops', ('upper_layer_02',)), ('Outer layer', ('upper_layer_03',)), ('Base layer', ('upper_layer_01',)),
                   ('Bottoms', ('lower_layer_02', 'lower_layer_01')), ('Shoes', ('footwear_02', 'footwear_01')),
                   ('Hats & headwear', ('headwear_02', 'headwear_03', 'headwear_04')), ('Eyewear', ('eyewear',)),
                   ('Accessories', ('necklace', 'piercing', 'gloves', 'bag_02', 'phone')))
WARD_SLOT_CAT = {joaat('slotid_wardrobe_' + s) & 0xffffffff: c for c, ss in WARD_CATEGORIES for s in ss}
WARD_LABEL = {'Tops': 'Top', 'Outer layer': 'Outer layer', 'Base layer': 'Base layer', 'Bottoms': 'Bottoms', 'Shoes': 'Shoes',
              'Hats & headwear': 'Headwear', 'Eyewear': 'Eyewear', 'Accessories': 'Accessory', 'Other': 'Piece'}


OUTFIT_SLOT = 0x1e13e02c        # joaat('slotid_tattoo'): tattoos (one item each), under the wardrobe root. The page calls them
                                # Tattoos from 0.4.0 on; the kind stays 'outfit', so old History entries keep their meaning.
                                # The game's saved outfits are neon_outfits.py (kind 'presets').


def _outfits_owned(inv, root):
    """The whole-outfit items character inventory `inv` has under its wardrobe root."""
    if root is None:
        return set()
    parents = _data(inv.get(K_PARENTS))
    lst = inv.get(K_MAIN) or {}
    its, sls, pas = _data(lst.get(K_ITEM)), _data(lst.get(K_SLOT)), _data(lst.get(K_PARENT))
    return {it for it, sl, pa in zip(its, sls, pas) if (sl & 0xffffffff) == OUTFIT_SLOT and pa < len(parents) and parents[pa] == root}


def _add_outfits(txt, nth, picks, used):
    """Give character nth the catalog's whole outfits at places `picks` that it does not have, unworn, under its wardrobe."""
    inv = _invs(txt)[nth]
    root = _wardrobe_root(inv)
    if root is None:
        raise SaveError('layout_changed')
    have = _outfits_owned(inv, root)
    cat = unlocks().get('outfits', {}).get(str(nth)) or []
    missing = [cat[k] for k in sorted(set(picks)) if 0 <= k < len(cat) and cat[k]['item'] not in have]
    if not missing:
        return txt, 0
    main_cols = [k for k, v in inv[K_MAIN].items() if isinstance(v, (dict, list))]
    first = len(_data(inv[K_MAIN].get(K_GUID)))
    txt, pidx = _parent_index(txt, nth, root)
    cols = {k: [] for k in main_cols}
    for o in missing:
        row = dict(o['row'])
        row.update({K_GUID: _fresh(used, 1, 2 ** 63 - 1), K_PARENT: pidx, K_FLAG: False})
        if set(row) != set(cols):
            raise SaveError('layout_changed')
        for k, v in row.items():
            cols[k].append(_text(v))
    txt = _append_rows(txt, nth, K_MAIN, cols)
    txt = _append(txt, nth, K_ITEMS, b','.join(b'%d' % (((first + i) << 4) | (LISTS.index(K_MAIN) + 1)) for i in range(len(missing))))
    return txt, len(missing)


# Trophy and challenge records ("platinum records"): section 0x3000010d holds a fixed list of 11 sets with the same ids in
# every save: achievements (54), action awards (16), cheat unlocks (62) and 8 challenge sets of 10, each record with a
# done flag. Giving a set = putting the set of a 100% save (catalog 'records', exact text) in place of the same set;
# nothing else changes. Trophies are granted by the console, not the save: they may or may not pop.
SEC_RECORDS = 0x3000010d
K_SAVED_LIST = b'"$0x0d01aa6b":['
CHEAT_SET = 0xd6d53427                     # the cheat unlock trackers (Save Garage challenges.CHEAT_SET): see patch


def _record_spans(txt):
    """[(start, end)] of every set of the records list in section text `txt` (bytes)."""
    i = txt.find(K_SAVED_LIST)
    if i < 0:
        raise SaveError('layout_changed')
    i += len(K_SAVED_LIST)
    s, spans = txt.decode('latin-1'), []
    while s[i] != ']':
        if s[i] == ',':
            i += 1
        _, end = _DEC.raw_decode(s, i)
        spans.append((i, end)); i = end
    return spans


def record_items(ents, secs):
    """One row per catalog record set: done/total in this save (total only when it is exactly the 100% save's set)."""
    cat = unlocks().get('records') or []
    if not cat or SEC_RECORDS not in [e[0] for e in ents]:
        return []
    txt = secs[_sec(ents, SEC_RECORDS)]
    try:
        spans = _record_spans(txt)
    except (SaveError, ValueError, IndexError):
        return []
    items = []
    for k, o in enumerate(cat):
        if o['idx'] >= len(spans):
            continue
        a, b = spans[o['idx']]
        cur = txt[a:b].decode('latin-1'); j = json.loads(cur)
        if j['$0xe3232852']['$data'] != o['id']:
            continue                               # not the same list as the catalog's: never offered
        recs = j['$0x272d68ad']
        done = sum(1 for r in recs if r.get('$0x5b6d61b8'))
        best = o.get('on', len(recs))                # the most the catalog's copy has done (Action awards: 11 of 16)
        value = best if cur == o['entry'] or done >= best else done   # never offers a set that would go down
        items.append({'src': 'trophyset', 'inv': 0, 'idx': k, 'kind': 'trophyset', 'name': o['name'], 'value': value, 'max': best,
                      'total': len(recs), 'done': done})
    return items


def _put_records(txt, picks):
    """Put the catalog entries `picks` (catalog indexes) in place of the same entries; checked: ids, and valid JSON."""
    cat = unlocks().get('records') or []
    spans = _record_spans(txt)
    done = []
    for k in sorted(set(picks), key=lambda k: -cat[k]['idx']):
        o = cat[k]; a, b = spans[o['idx']]
        if json.loads(txt[a:b])['$0xe3232852']['$data'] != o['id']:
            raise SaveError('layout_changed')
        txt = txt[:a] + o['entry'].encode('ascii') + txt[b:]
        done.append(o['name'])
    new = json.loads(txt)['$0x7a47cb05']['$0x3000010d']['$0x0d01aa6b']
    if len(new) != len(spans) or any(json.dumps(new[cat[k]['idx']], separators=(',', ':')) != json.dumps(json.loads(cat[k]['entry']), separators=(',', ':')) for k in picks):
        raise SaveError('verify_failed')
    return txt, done


_GARMENT_NAMES = {}


def garment_names():
    """{item hash (8 hex digits): the game's own name} from engine/garment_names.json (Save Garage 1.50.0's garmentnames.py,
    GPL-3.0, NotHGM; its 'game' and 'tested' names). DISPLAY ONLY: nothing that checks or writes a save reads it. {} when
    the file is missing or broken."""
    if not _GARMENT_NAMES:
        base = getattr(sys, '_MEIPASS', None)
        path = os.path.join(base, 'engine', 'garment_names.json') if base else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'garment_names.json')
        try:
            with open(path, encoding='utf-8') as f:
                names = json.load(f).get('names')
            _GARMENT_NAMES.update({k: v for k, v in names.items() if isinstance(k, str) and len(k) == 8 and isinstance(v, str) and v})
        except (OSError, ValueError, AttributeError):
            pass
        _GARMENT_NAMES.setdefault('', '')          # loaded once, even when empty
    return _GARMENT_NAMES


def wardrobe_list(b, nth):
    """Every catalog wardrobe piece for character nth of save b: [{i (catalog index), cat, label, owned, game}], for the
    Unlocks panel. Pieces have no names in the save, so each is its category plus a number within that category; game is
    the game's own name of the piece when garment_names() has it (display only), else None."""
    ents, secs, *_ = _load(b)
    inv = _invs(secs[_sec(ents, SEC_INV)])[nth]
    root = _wardrobe_root(inv)
    have = _wardrobe_owned(inv, root) if root is not None else set()
    out, counts, names = [], {}, garment_names()
    lock = stall_lock(ents, secs).get(nth) or frozenset()     # 2026-12-10: the stall pieces held back until Thrillbillies
    for k, (item, slot) in enumerate(unlocks()['wardrobe'].get(str(nth), [])):
        c = WARD_SLOT_CAT.get(slot & 0xffffffff, 'Other')
        counts[c] = counts.get(c, 0) + 1
        out.append({'i': k, 'cat': c, 'label': '%s %04d' % (WARD_LABEL[c], counts[c]), 'owned': item in have,
                    'game': names.get('%08x' % (item & 0xffffffff)) or None})
        if item not in have and (item & 0xffffffff) in lock:
            out[-1]['locked'] = 'thrillbillies'
    return out


def _add_wardrobe(txt, nth, count, used, worn=frozenset(), left=None):
    """Give character nth the catalog's wardrobe items it does not own (`count` of them, or all), as unworn items.
    worn (1.2.5): the kits of the outfit it has on (worn_kits), whose garments "all" leaves out (_ward_want).
    2026-12-18 (Save Garage 1.58.0 WORN NOW and 1.64.0 ONE VEST ROW, every add): picked pieces leave out the same garments
    of the outfit worn now, and every vest but one when the character holds none (all when it holds one); `left` (a dict,
    when given) gets their items: 'worn' and 'vest'."""
    inv = _invs(txt)[nth]
    root = _wardrobe_root(inv)
    if root is None:
        raise SaveError('layout_changed')
    have = _wardrobe_owned(inv, root)
    cat = unlocks()['wardrobe'].get(str(nth), [])
    if isinstance(count, frozenset):              # picked pieces: catalog indexes chosen in the Unlocks panel
        missing = [(item, slot) for k, (item, slot) in enumerate(cat) if k in count and item not in have]
        clothing = _sg_clothing() if worn else frozenset()
        out_worn = [item for item, _ in missing if item & 0xffffffff in worn and item & 0xffffffff in clothing]
        vest, out_vest = _has_vest(inv), []
        for item, slot in missing:
            if _is_vest(item, slot) and item not in out_worn:
                if vest:
                    out_vest.append(item)
                vest = True
        missing = [(item, slot) for item, slot in missing if item not in out_worn and item not in out_vest]
        if left is not None:
            left.update(worn=out_worn, vest=out_vest)
    else:
        missing = [(item, slot) for item, slot in _ward_want(nth, have, worn) if item not in have]   # no story clothes
        missing = missing if count is None else missing[:count]
    if not missing:
        return txt, 0
    first, n = len(_data(inv[K_WARD_LIST].get(K_GUID))), len(missing)
    txt, pidx = _parent_index(txt, nth, root)
    txt = _append_rows(txt, nth, K_WARD_LIST, {
        K_GUID: [b'%d' % _fresh(used, 1, 2 ** 63 - 1) for _ in missing], K_PARENT: [b'%d' % pidx] * n,
        K_ITEM: [b'%d' % item for item, _ in missing], K_SLOT: [b'%d' % slot for _, slot in missing],
        K_QTY: [b'1'] * n, K_FLAG: [b'false'] * n, K_WARD_EXTRA: [b'0'] * n})
    txt = _append(txt, nth, K_ITEMS, b','.join(b'%d' % (((first + i) << 4) | 4) for i in range(n)))
    return txt, n


def _add_ammo_types(txt, nth, count, used, only=None):
    """Give character nth the catalog's ammo types it has no row of (`count` of them, or all; `only`: just these items),
    each at the full load, as main-list rows under the character root."""
    inv = _invs(txt)[nth]
    root = _character_root(inv, nth)
    if root is None:
        raise SaveError('layout_changed')
    have = _ammo_owned(inv, root)
    missing = [a for a in unlocks().get('ammo', {}).get(str(nth)) or [] if a[0] not in have and (only is None or a[0] in only)]
    missing = missing if count is None else missing[:count]
    if not missing:
        return txt, 0
    first, n = len(_data(inv[K_MAIN].get(K_GUID))), len(missing)
    txt, pidx = _parent_index(txt, nth, root)
    txt = _append_rows(txt, nth, K_MAIN, {
        K_GUID: [b'%d' % _fresh(used, 1, 2 ** 63 - 1) for _ in missing], K_PARENT: [b'%d' % pidx] * n,
        K_ITEM: [b'%d' % a[0] for a in missing], K_SLOT: [b'%d' % a[1] for a in missing],
        K_QTY: [b'%d' % a[2] for a in missing], K_FLAG: [_text(a[3]) for a in missing]})
    txt = _append(txt, nth, K_ITEMS, b','.join(b'%d' % (((first + i) << 4) | 1) for i in range(n)))
    return txt, n


def _add_weapons(txt, nth, picks, used, gunrows=False):
    """Give character nth the catalog weapons at places `picks` of _weapon_catalog that it has no row of, with their kits
    and mods, and the ammo row a new grenade or sticky bomb comes with. gunrows (0.4.0, the policy's release.gunrows,
    after the owner's PS5 test P7): owned-slot copies take Neon Tide's template cells instead of the donor's and get their
    OwnedWeaponsHistory entry (engine/neon_weapons.py); off, the result is 0.3.3's byte for byte."""
    inv = _invs(txt)[nth]
    container = _weapon_container(inv)
    if container is None:
        raise SaveError('layout_changed')
    have = _weapons_owned(inv)
    cat = _weapon_catalog(nth)
    missing = [cat[k] for k in sorted(set(picks)) if 0 <= k < len(cat) and cat[k]['item'] not in have]
    if not missing:
        return txt, 0
    weap_cols = [k for k, v in inv[K_WEAP_LIST].items() if isinstance(v, (dict, list))]
    main_cols = [k for k, v in inv[K_MAIN].items() if isinstance(v, (dict, list))]
    parents, new_par = _data(inv.get(K_PARENTS)), []
    rows = {K_MAIN: len(_data(inv[K_MAIN].get(K_GUID))), K_WEAP_LIST: len(_data(inv[K_WEAP_LIST].get(K_GUID)))}
    cols = {K_MAIN: {k: [] for k in main_cols}, K_WEAP_LIST: {k: [] for k in weap_cols}}
    items = []

    def pidx(g):
        if g in parents:
            return parents.index(g)
        if g not in new_par:
            new_par.append(g)
        return len(parents) + new_par.index(g)

    def put(key, row):
        if set(row) != set(cols[key]):
            raise SaveError('layout_changed')
        for k, v in row.items():
            cols[key][k].append(_text(v))
        items.append((rows[key] << 4) | (LISTS.index(key) + 1))
        rows[key] += 1

    def children(subs, parent):
        for item, slot, qty, flag, sub in subs:
            g = _fresh(used, 1, 2 ** 63 - 1)
            put(K_MAIN, {K_GUID: g, K_PARENT: pidx(parent), K_ITEM: item, K_SLOT: slot, K_QTY: qty, K_FLAG: flag})
            children(sub, g)

    for w in missing:
        g = _fresh(used, 1, 2 ** 63 - 1)
        row = dict(w['row'])
        row[K_GUID] = g
        row[K_PARENT] = pidx(container)
        if row[K_SLOT] == UNOWNED_WEAPON_SLOT and nth < len(INVENTORY_ID):
            row[K_WEAP_LOC] = INVENTORY_ID[nth]         # a thrown weapon lies in its own character's inventory
        elif gunrows and row[K_SLOT] == OWNED_WEAPON_SLOT and nth < len(INVENTORY_ID):   # 0.4.0: Neon Tide's template
            from . import neon_weapons
            row.update(neon_weapons.template_cells(nth))     # all 10 cells, $0x0882cd47 true included
        put(K_WEAP_LIST, row)
        children(w['children'], g)
    txt = _append_rows(txt, nth, K_WEAP_LIST, cols[K_WEAP_LIST])
    if cols[K_MAIN][K_GUID]:
        txt = _append_rows(txt, nth, K_MAIN, cols[K_MAIN])
    txt = _append(txt, nth, K_ITEMS, b','.join(b'%d' % x for x in items))
    if new_par:
        txt = _append(txt, nth, K_PARENTS, b','.join(b'%d' % x for x in new_par))
    need = {THROWN_AMMO[w['item']] for w in missing if w['item'] in THROWN_AMMO}
    if need:
        txt, _ = _add_ammo_types(txt, nth, None, used, only=need)
    if gunrows:                                  # 0.4.0: history only for guns copied into the owned-weapons slot
        from . import neon_weapons
        try:
            txt, _ = neon_weapons.history_insert(txt, nth, [w['item'] for w in missing if w['row'][K_SLOT] == OWNED_WEAPON_SLOT])
        except neon_weapons.WeaponError:
            pass                                 # a save the strict guard refuses keeps today's result (no entry)
    return txt, len(missing)


def _add_cars(txt, vtxt, models, used, want=None, keep=KEEP_FREE):
    """Park a copy of each catalog car in a free spot of Lucia's garages: its record, its row and the rows under it.
    want (2026-12-04 Garage planner): per model its chosen free spot {'to': garage row guid (text), 'k'} or None; the
    others take the free spots left, in save order (spot_taken for a chosen spot that is not free, or chosen twice)."""
    cat = {c['model']: c for c in unlocks()['cars']}
    inv = _invs(txt)[0]
    spots = _garage_spots(inv)
    if len(models) > len(spots) - keep:              # keep (KEEP_FREE) spots stay empty: the Scooter Bros ride crash
        raise SaveError('garage_full')
    if want and any(w is not None for w in want):
        if len(want) != len(models):
            raise SaveError('stale_item')
        free, chosen = list(spots), []
        for w in want:
            if w is None:
                chosen.append(None); continue
            try:
                key = (int(w['to']), w['k'])
            except (ValueError, KeyError, TypeError):
                raise SaveError('stale_item')
            if key not in free:
                raise SaveError('spot_taken')
            free.remove(key); chosen.append(key)
        rest = iter(free)
        spots = [c if c is not None else next(rest, None) for c in chosen]
        if None in spots:
            raise SaveError('garage_full')
    car_cols = [k for k, v in inv[K_CAR_LIST].items() if isinstance(v, (dict, list))]
    main_cols = [k for k, v in inv[K_MAIN].items() if isinstance(v, (dict, list))]
    parents, new_par = _data(inv.get(K_PARENTS)), []
    rows = {K_MAIN: len(_data(inv[K_MAIN].get(K_GUID))), K_CAR_LIST: len(_data(inv[K_CAR_LIST].get(K_GUID)))}
    cols = {K_MAIN: {k: [] for k in main_cols}, K_CAR_LIST: {k: [] for k in car_cols}}
    items, recs = [], []
    rec_list = json.loads(vtxt)['$0x7a47cb05']['$0x7e56d644']['$0x74b31be3']
    rec_used = {r['$0x1b60404d'] & 0xffffffff for r in rec_list}
    # 1.2.7 (Save Garage RECORD NUMBERS 1.58.0, 96e2c4bf): bytes 24-25 of a record are the car's own number, and a copy kept
    # the donor's (two Emerus with 0xf368 in one save here). Every copy gets a number no record of the save has.
    numbers = {(d[24] | d[25] << 8) for d in (r['$0x08ccb621']['$data'] for r in rec_list) if len(d) >= 26} | {0}
    seeds = set(_data(inv[K_CAR_LIST].get(K_SEED)))

    def pidx(g):
        if g in parents:
            return parents.index(g)
        if g not in new_par:
            new_par.append(g)
        return len(parents) + new_par.index(g)

    def put(key, row):
        if set(row) != set(cols[key]):
            raise SaveError('layout_changed')
        for k, v in row.items():
            cols[key][k].append(_text(v))
        items.append((rows[key] << 4) | (LISTS.index(key) + 1))
        rows[key] += 1

    def children(subs, parent):
        for item, slot, qty, flag, sub in subs:
            if item & 0xffffffff in TRACKER_ROWS:        # 0.8.9: the Dubsta and Toros copies brought their donor's tracker
                continue                                 # along: a mod shop refuses a car with one
            g = _fresh(used, 1, 2 ** 63 - 1)
            put(K_MAIN, {K_GUID: g, K_PARENT: pidx(parent), K_ITEM: item, K_SLOT: slot, K_QTY: qty, K_FLAG: flag})
            if slot & 0xffffffff == TRUNK_SLOT:          # 1.2.7: the trunk row, never the donor's cargo (the '90 Elegy
                continue                                 # brought 2 Narcotics stash bags, the Montagne XL a Jewelry one)
            children(sub, g)

    props = _garage_properties(inv)
    vst = plates = None
    try:                                             # 2026-12-18: the trunk row and the boost rule below
        from . import neon_vehicles as nv
    except ImportError:
        nv = None
    for model, (garage, k) in zip(models, spots):
        c = cat[model]
        sb = None if c.get('record') else _stock_build(model, c.get('item'))
        # a stock car: the game keeps it with no vehicle record (link 0), so the copy did too, and the game then built a
        # Jubilee without wheels (2026-12-05). Now one the catalog has a build for gets that build as its record.
        stock = not c.get('record') and sb is None
        rid, g = (0 if stock else _fresh(rec_used, 1, 2 ** 32 - 1)), _fresh(used, 1, 2 ** 63 - 1)
        row = dict(c['row'])
        row.update({K_GUID: g, K_PARENT: pidx(garage), K_SLOT: joaat('slotid_vehicle_%d' % k),
                    K_LINK: rid - (1 << 32) if rid >= 1 << 31 else rid, K_SEED: _fresh(seeds, -2 ** 31, 2 ** 31 - 1)})
        if K_CAR_BITS in row:                            # 0.8.3 (car audit, Save Garage RED TAG / PARKED_BITS): the game's
            row[K_CAR_BITS] = 0 if stock else 32         # value for a car it parks (the donor's could carry 0x10, the likely
                                                         # red tag, or a car-out / at-a-shop bit); 0 without a record
        if K_CAR_PROP in row and K_CAR_SPOT in row:      # parked where it really is (see _garage_properties)
            row[K_CAR_PROP], row[K_CAR_SPOT] = _s32(props[garage]), _s32(joaat('slotid_vehicle_%d' % k))
        put(K_CAR_LIST, row)
        children(c['children'], g)
        # 2026-12-18 (Save Garage 1.57.0 by NotHGM, 281e81b and d5cec50, TRUNKS OF ADDED CARS; its #283): every added car gets
        # its model's trunk row, the one the phone list writes (neon_vehicles._trunk_row). The copies of the '64 Coquette,
        # the Emerus, the Marshall and the '64 Mamba GT had none (their donors hold no trunk row), so the trunk count climbed
        # and a bag past the second could not be taken out
        mh = sb[1] if sb is not None else struct.unpack_from('<I', bytes.fromhex(c['record']), 20)[0] if c.get('record') else None
        trunk = nv._trunk_row(mh) if nv is not None and mh is not None else None
        if trunk and not any(sl & 0xffffffff == TRUNK_SLOT for _, sl, _, _, _ in c['children']):
            put(K_MAIN, {K_GUID: _fresh(used, 1, 2 ** 63 - 1), K_PARENT: pidx(g), K_ITEM: trunk[0], K_SLOT: trunk[1], K_QTY: 1,
                         K_FLAG: trunk[2]})
        if stock:
            continue
        if sb is not None:
            if vst is None:
                vst = nv._state(txt, vtxt)
                plates = set(vst['plates'])
            number = nv._number(rid, sb[1])
            number = number if number not in numbers else _fresh(numbers, 1, 0xffff)   # 1.2.7: never one in use
            # 2026-12-18 BOOST CRASH (neon_vehicles.boost_free): never a nitrous or KERS boost on a new Pumper or wheelchair
            blob = nv.build_record(sb[0], sb[1], nv.boost_free(sb[1], sb[2])[0], nv._plate(plates), vst['footer'], number,
                                   layout=(1, 7))   # 0.8.3: numbered as the game's
        else:
            blob = bytearray(bytes.fromhex(c['record']))
            number = _fresh(numbers, 1, 0xffff)          # 1.2.7: a number of its own (RECORD NUMBERS), CRC below
            blob[24:26] = number.to_bytes(2, 'little')
            blob = bytes(blob)
            words = nv._parts_of(blob) if nv is not None else None     # 2026-12-18 BOOST CRASH: the Pumper's donor
            if words is not None and nv.boost_free(mh, words)[1]:           # record holds nitrous: written without it
                blob = nv._retuned(blob, nv.boost_free(mh, words)[0])
        numbers.add(number)
        recs.append(b'{"$0x1b60404d":%d,"$0x68c27e33":1,"$0x5405a4f4":%d,"$0x08ccb621":{"$content":"char_array","$data":[%s]}}'
                    % (rid, zlib.crc32(blob) & 0xffffffff, b','.join(b'%d' % x for x in blob)))
    txt = _append_rows(txt, 0, K_CAR_LIST, cols[K_CAR_LIST])
    if cols[K_MAIN][K_GUID]:
        txt = _append_rows(txt, 0, K_MAIN, cols[K_MAIN])
    txt = _append(txt, 0, K_ITEMS, b','.join(b'%d' % x for x in items))
    if new_par:
        txt = _append(txt, 0, K_PARENTS, b','.join(b'%d' % x for x in new_par))
    if recs:
        e = vtxt.rindex(b']')
        if vtxt[e + 1:].strip() != b'}}}':
            raise SaveError('layout_changed')
        vtxt = vtxt[:e] + (b',' if vtxt[:e].rstrip()[-1:] != b'[' else b'') + b','.join(recs) + vtxt[e:]
    return txt, vtxt, list(models)


TRACKER_ROWS = frozenset((0x2650b00f, 0x24532939))       # vehiclemod_advanced_tracker, vehiclemod_integrated_tracker
TRUNK_SLOT = joaat('slotid_trunk') & 0xffffffff


def _buildless(c):
    """0.8.9: a Garage copy (an unlocks.json car) without a record of its own and without a build in the catalog: the game would
    build the car by itself from nothing (a Jubilee came without wheels, 2026-12-05), so it is not offered or written."""
    return not c.get('record') and _stock_build(c['model'], c.get('item')) is None


def _stock_build(model, item=None):
    """neon_vehicles.stock_build(model, item), or None when the catalog cannot be read."""
    try:
        from . import neon_vehicles
        return neon_vehicles.stock_build(model, item)
    except Exception:
        return None


def _verify_unlocks(old_inv, new_inv, old_veh=None, new_veh=None, cars=0):
    """The edit must be the old save plus new rows: every old value in place, every list's columns the same length, each
    new row registered once in Items with a valid parent, and (for cars) the old records plus valid new ones."""
    old, new = _invs(old_inv), _invs(new_inv)
    if len(old) != len(new):
        raise SaveError('verify_failed')
    for o, n in zip(old, new):
        if list(o) != list(n):
            raise SaveError('verify_failed')
        parents, added = _data(n.get(K_PARENTS)), []
        for key in n:
            if key in LISTS:
                oc, nc = o.get(key) or {}, n.get(key) or {}
                lens = {len(_data(v)) for v in nc.values() if isinstance(v, (dict, list))}
                if list(oc) != list(nc) or len(lens) > 1:
                    raise SaveError('verify_failed')
                for col, v in nc.items():
                    a, b = _data(oc.get(col)), _data(v)
                    if b[:len(a)] != a:
                        raise SaveError('verify_failed')
                was, now = len(_data(oc.get(K_GUID))), len(_data(nc.get(K_GUID)))
                added += [(r << 4) | (LISTS.index(key) + 1) for r in range(was, now)]
                if any(p >= len(parents) for p in _data(nc.get(K_PARENT))[was:]):
                    raise SaveError('verify_failed')
            elif key in (K_ITEMS, K_PARENTS):
                a, b = _data(o[key]), _data(n[key])
                if b[:len(a)] != a:
                    raise SaveError('verify_failed')
            elif key == '$0x62edb0ef' and o[key] != n[key]:      # OwnedWeaponsHistory (0.4.0 gunrows): only added, in
                from . import neon_weapons# order, owned-slot guns only
                if neon_weapons.history_problems(o, n):
                    raise SaveError('verify_failed')
            elif o[key] != n[key]:
                raise SaveError('verify_failed')
        tail = _data(n.get(K_ITEMS))[len(_data(o.get(K_ITEMS))):]
        if sorted(tail) != sorted(added):
            raise SaveError('verify_failed')
    if old_veh is not None:
        a = json.loads(old_veh)['$0x7a47cb05']['$0x7e56d644']['$0x74b31be3']
        b = json.loads(new_veh)['$0x7a47cb05']['$0x7e56d644']['$0x74b31be3']
        if b[:len(a)] != a or len(b) != len(a) + cars:
            raise SaveError('verify_failed')
        for r in b[len(a):]:
            if zlib.crc32(bytes(r['$0x08ccb621']['$data'])) & 0xffffffff != r['$0x5405a4f4']:
                raise SaveError('verify_failed')


# Map: section 0x6ac593ca (FogOfWar, version 9) lists every revealed region as {id, type} (1 = cell, 2 = named area);
# a region's type never changes, no stat counts them, and the game writes the list in no particular order, so revealing
# the map is appending the catalog's regions the save lacks (888 of the 889, all the super save has).
SEC_FOG = 0x6ac593ca
K_FOG_VER, K_FOG_LIST, K_FOG_ID, K_FOG_TYPE = '$0x3521b964', '$0x31bfd061', '$0xbf2c8a79', '$0x9e96c714'


def _fog(txt):
    """The revealed regions as [(id, type)], or None when the section is not the known shape."""
    try:
        j = json.loads(txt)['$0x7a47cb05']['$0x6ac593ca']
        if list(j) != [K_FOG_VER, K_FOG_LIST] or j[K_FOG_VER] != 9:
            return None
        return [(e[K_FOG_ID], e[K_FOG_TYPE]) for e in j[K_FOG_LIST]]
    except (KeyError, TypeError, ValueError):
        return None


def _reveal_map(txt, count):
    """Append the catalog's regions the save lacks (`count` of them, or all); every listed region stays as it is."""
    regions, want = _fog(txt), unlocks().get('fog') or []
    if regions is None:
        raise SaveError('layout_changed')
    have = dict(regions)
    if any(have[r] != t for r, t in want if r in have):
        raise SaveError('layout_changed')
    missing = [(r, t) for r, t in want if r not in have]
    missing = missing if count is None else missing[:count]
    if not missing:
        return txt, 0
    e = txt.rindex(b']')
    if txt[e + 1:].strip() != b'}}}':
        raise SaveError('layout_changed')
    new = txt[:e] + (b',' if txt[:e].rstrip()[-1:] != b'[' else b'') + b','.join(
        b'{"%s":%d,"%s":%d}' % (K_FOG_ID.encode(), r, K_FOG_TYPE.encode(), t) for r, t in missing) + txt[e:]
    after = _fog(new)
    if after is None or after[:len(regions)] != regions or after[len(regions):] != missing or len(dict(after)) != len(after):
        raise SaveError('verify_failed')
    return new, len(missing)


# ---- Character features (2026-11-29): 240 health, full body armour, a full Focus meter, the Hot Together relationship, a
# cleared death & arrest record, scars & grime removed. Each writes a state the game itself writes: checked on the 85
# distinct game-written saves on this PC (consoles/*/sessions/*/dec, 2026-11-25..29). Key and stat names are joaat
# matches, many first read from Save Garage's name tables (Save Garage, Copyright (C) 2026 NotHGM, GPL-3.0 with the
# additional terms in its NOTICE, https://github.com/NotHGM/save-garage; names used as data, none of its code).
#   Health: PlayerPed 0xe528fe31 fHealth is the health of the character the save was made as ($0x4e97df33 = joaat of that
#     character's ped, player_lucia / player_jason). fMaxHealth is 100 in every save; the game writes fHealth up to 240.
#   Body armour: PlayerAppearance 0x9653b39d PlayerSavedOutfits, one entry per character ($key = joaat of the ped), holds
#     6 ArmourParts; part 1 is the vest (fMaxArmour 150 in all 50 armoured states, every other part 0/0, every part flag
#     false). bCachedArmourValues is true in an armoured state exactly when the character owns its vest garment.
#   Focus meter: slot 24 of the character's 37 attributes is 50 or 100 in every save (100 in 19 states); Save Garage
#     reads it as the special ability meter, which the game calls Focus.
#   Relationship: relationship 0-100 with relationshipLevel 0-3, where 3 is Hot Together (the game's levels: Running on
#     Empty, Partners in Crime, Crazy in Love, Hot Together). Game-written pairs: level 1 at 25-54, 2 at 66-85, 3 at
#     90-100. relationshipScriptCap (69 early in the story, then 100) is the most the story allows at that point; a
#     locked or disabled relationship belongs to the story and is left alone.
#   Death & arrest record: the stats menu's TOTAL DEATHS and DEATHS BY ... (stat deaths, every qualifier and owner),
#     TOTAL ARRESTS (busted), diedinmission, LOST ON DEATH and LOST ON ARREST (lifetimemoneylost.wasted / .busted; the
#     unqualified lifetimemoneylost is the sum of its qualifiers in every save, so it drops by the same amount). All 0 is
#     how a game starts: 15 saves have no death yet, and deaths = Lucia's + Jason's in every save.
#   Scars & grime: each character's RPGData SweatScale, WetnessWhole/Rain/Hair, DirtinessSkin and Dirtiness to 0, its
#     ProjDecalDataList (wounds and blood: decals that age) emptied, and its decals in PersChars 0x56e4cf96
#     PackedDecalArray (persCharName = its ped) removed. All of these come and go between saves; clean is common.
# Every edit replaces values in place (or drops whole array elements), then reads the section back and checks that it
# equals the old one with only the intended values changed. A feature only raises a value (or cleans), never the reverse.
CODE = '$0x7a47cb05'
SEC_PED, SEC_LOOKS, SEC_PERS = 0xe528fe31, 0x9653b39d, 0x56e4cf96
K_HEALTH, K_PED = '$0x0834e1d0', '$0x4e97df33'
HEALTH_FULL = 240
PEDS, WHO = (joaat('player_lucia'), joaat('player_jason')), ('Lucia', 'Jason')     # character 0 / 1, as the inventories
K_OUTFITS, K_PARTS, K_ARMOUR, K_ARMOUR_MAX, K_PART_FLAG, K_ARMOUR_CACHED = ('$0x32fe6867', '$0x5e8a4ee1', '$0x45b925e3',
                                                                           '$0x9f8e2fa0', '$0x8034969a', '$0x65be54f8')
VEST_PART, VEST_FULL, N_PARTS = 1, 150, 6
VEST = (joaat('garment_s01_armortorsomilitary_fr1_000_001'), joaat('garment_s01_armortorsomilitary_mr1_000_001'))
K_INV_ID, K_SET_NAME, SET_NAMES = '$0x3e226822', '$0xacec22be', (joaat('lucia'), joaat('jason'))
FOCUS_SLOT, FOCUS_FULL = 24, 100
K_REL, K_REL_LEVEL, K_REL_CAP, K_REL_LOCKED, K_REL_OFF = '$0xab1347a3', '$0x650b110b', '$0x41319109', '$0x5a51aa09', '$0xa166f47a'
REL_LEVELS, REL_FULL = ((90, 3), (66, 2), (25, 1)), 100      # the lowest value the game writes with each level
# 2026-12-04 Trial "Locked relationship: Hot Together" (a user's idea on Discord: change it even when the story has locked
# it). The lock is the story's and it is temporary: one playthrough on this PC went open (62.0%, 95) -> locked (62.9%,
# 100) -> open again (63.3%). In 211 distinct saves the game wrote 40 locked states: 37 at value 100 / level 3 with both
# counters below at 0, and 3 (one game, 73.9%) at 85 / level 2 with them at 6. Every time the game locked at 100 it also
# set those two counters to 0. So the trial writes exactly that game-written state: value 100, level 3, the two counters
# 0, and leaves the lock, the cap and everything else as they are. Offered only when locked, not disabled, below 100.
# The two counters are relationshipLucia $0x3ad16e12 and relationshipJason $0x4dd72bd6 (joaat names, 0-6 in all saves).
# Save Garage has a "relationshipForce" (untested on a PS5) that clears the lock and writes level 4; level 4 is in none of
# the 211 saves (levels 0-3 only), so this trial keeps the lock and writes only a state the game itself writes.
K_REL_COUNTERS = ('$0x3ad16e12', '$0x4dd72bd6')
K_RPG, K_DECALS, K_PACKED, K_PERS_NAME = '$0x86a96822', '$0x80f2b967', '$0xcb9a5ac1', '$0xbdd63bb7'
GRIME = ('$0x0a320cad', '$0x2fd8f0da', '$0xc769678b', '$0xb7389809', '$0x7f35453e', '$0x00621e80')
G_INT32, G_INT64 = '$0x085ee24c', '$0x97232209'
K_ST_BASE, K_ST_QUAL, K_ST_OWNER, K_ST_VAL = '$0x92f37a48', '$0x4d20ff5b', '$0x46be9d78', '$0x450ce2f0'
T_BASE, T_QUAL, T_OWNER = '$0x50983a95', '$0x592f1d24', '$0xe93457ea'
OWNERS, STORY = (joaat('charlucia'), joaat('charjason')), joaat('story000')
DEATHS, BUSTED = joaat('deaths'), joaat('busted')
RECORD_BASES = (DEATHS, BUSTED, joaat('diedinmission'))                  # int32 rows, every qualifier and owner
LOST, LOST_QUALS = joaat('lifetimemoneylost'), (joaat('wasted'), joaat('busted'))   # int64
POINTS, RANK = joaat('points'), joaat('rank')
CHAR_KINDS = ('health', 'armour', 'focus', 'relationship', 'record', 'clean', 'collect', 'carfix', 'gangops', 'phonefix',
              'rellock')
# Gang operations (Test-mode trial, 2026-12-02): the stats menu's GANG OPERATIONS CLEARED x / 39 is the int32 stat
# 0x66c83505 . 0x336165a1, story owner. It is 39 in all 7 distinct 100% saves on this PC and 0-24 in the 95 others.
# Only this counter is raised to 39: the operations themselves stay as they are in the world (the owner's choice).
GANG_KEY, GANG_ALL = (G_INT32, 0x66c83505, 0x336165a1, 0x5b5eeffe), 39
_DEC = json.JSONDecoder()
_FLOAT = re.compile(r'-?[0-9]+\.[0-9]+')
_INT = re.compile(r'-?(?:0|[1-9][0-9]*)')


def _sk(h):
    return '$0x%08x' % h


def _members(s, i):
    """[(key, start, end)] of the members of the JSON object that opens at s[i]. s is a section's text decoded as latin-1,
    so its indexes are byte offsets in the section."""
    try:
        if s[i] != '{':
            raise SaveError('layout_changed')
        out, i = [], i + 1
        if s[i] != '}':
            while True:
                k, i = _DEC.raw_decode(s, i)
                if not isinstance(k, str) or s[i] != ':':
                    raise SaveError('layout_changed')
                _, e = _DEC.raw_decode(s, i + 1)
                out.append((k, i + 1, e))
                if s[e] == '}':
                    break
                if s[e] != ',':
                    raise SaveError('layout_changed')
                i = e + 1
    except (ValueError, IndexError):
        raise SaveError('layout_changed')
    if len({k for k, _, _ in out}) != len(out):
        raise SaveError('layout_changed')
    return out


def _elements(s, i):
    """[(start, end)] of the elements of the JSON array that opens at s[i]."""
    try:
        if s[i] != '[':
            raise SaveError('layout_changed')
        out, i = [], i + 1
        if s[i] == ']':
            return out
        while True:
            _, e = _DEC.raw_decode(s, i)
            out.append((i, e))
            if s[e] == ']':
                return out
            if s[e] != ',':
                raise SaveError('layout_changed')
            i = e + 1
    except (ValueError, IndexError):
        raise SaveError('layout_changed')


def _at(s, *path):
    """(start, end) of the value at `path` (object keys and array indexes) from the root of section text s."""
    a, b = 0, len(s)
    for k in path:
        if isinstance(k, int):
            el = _elements(s, a)
            if not 0 <= k < len(el):
                raise SaveError('layout_changed')
            a, b = el[k]
        else:
            m = {x: (p, q) for x, p, q in _members(s, a)}
            if k not in m:
                raise SaveError('layout_changed')
            a, b = m[k]
    return a, b


def _splice(txt, edits):
    """Replace the (start, end, new bytes) spans of txt, the last one first so the others stay where they are."""
    last = len(txt) + 1
    for a, b, new in sorted(edits, reverse=True):
        if b > last:
            raise SaveError('verify_failed')
        txt, last = txt[:a] + new + txt[b:], a
    return txt


def _check(old, new, change):
    """new must read back as old with `change` (a function that edits the parsed old section) applied, nothing else."""
    try:
        want, got = json.loads(old), json.loads(new)
    except ValueError:
        raise SaveError('verify_failed')
    change(want)
    if want != got:
        raise SaveError('verify_failed')


def _health(txt):
    """((start, end) of fHealth, its value, character 0 / 1 or None), or None when the section is not the known shape."""
    s = txt.decode('latin-1')
    a, b = _at(s, CODE, _sk(SEC_PED), K_HEALTH)
    ped = json.loads(txt)[CODE][_sk(SEC_PED)].get(K_PED)
    if not _FLOAT.fullmatch(s[a:b]) or json.loads(txt)[CODE][_sk(SEC_PED)].get('$0x4802abf7') != 100:
        return None
    who = PEDS.index(ped & 0xffffffff) if isinstance(ped, int) and ped & 0xffffffff in PEDS else None
    return (a, b), float(s[a:b]), who


def _vest_owned(inv_txt):
    """{character: whether a wardrobe row of its vest garment is in its inventory (InventoryId 0xC0000002 / 3)}."""
    out = {}
    for inv in _invs(inv_txt):
        iid = inv.get(K_INV_ID)
        n = INVENTORY_ID.index(iid & 0xffffffff) if isinstance(iid, int) and iid & 0xffffffff in INVENTORY_ID else None
        if n is not None:
            out[n] = VEST[n] in {x & 0xffffffff for x in _data((inv.get(K_WARD_LIST) or {}).get(K_ITEM)) if isinstance(x, int)}
    return out


def _armour(txt):
    """{character: its vest state} for every character whose saved outfit is the known shape: six armour parts, all 0/0
    but the vest part, which is 0/0 (bare) or x/150; with the spans of the vest part's values and bCachedArmourValues."""
    s, out = txt.decode('latin-1'), {}
    outfits = json.loads(txt)[CODE][_sk(SEC_LOOKS)][K_OUTFITS]
    a, _ = _at(s, CODE, _sk(SEC_LOOKS), K_OUTFITS)
    keys = [o.get('$key') for o in outfits]
    for pos, (ea, _) in enumerate(_elements(s, a)):
        o = outfits[pos]
        try:
            n = PEDS.index(int(o['$key'], 16))
        except (KeyError, TypeError, ValueError):
            continue
        parts = o.get(K_PARTS)
        if keys.count(o['$key']) != 1 or not isinstance(parts, list) or len(parts) != N_PARTS or o.get(K_ARMOUR_CACHED) not in (True, False):
            continue
        if any(set(p) != {K_ARMOUR, K_ARMOUR_MAX, K_PART_FLAG} or p[K_PART_FLAG] is not False for p in parts):
            continue
        if any((p[K_ARMOUR], p[K_ARMOUR_MAX]) != (0, 0) for k, p in enumerate(parts) if k != VEST_PART):
            continue
        cur, top = parts[VEST_PART][K_ARMOUR], parts[VEST_PART][K_ARMOUR_MAX]
        if not ((cur, top) == (0, 0) or (top == VEST_FULL and 0 <= cur <= VEST_FULL)):
            continue
        m = {k: (p, q) for k, p, q in _members(s, ea)}
        pa, _ = m[K_PARTS]
        va, _ = _elements(s, pa)[VEST_PART]
        vm = {k: (p, q) for k, p, q in _members(s, va)}
        if not (_FLOAT.fullmatch(s[slice(*vm[K_ARMOUR])]) and _FLOAT.fullmatch(s[slice(*vm[K_ARMOUR_MAX])])):
            continue
        out[n] = {'pos': pos, 'armour': cur, 'max': top, 'cached': o[K_ARMOUR_CACHED], 'span': vm[K_ARMOUR],
                  'max_span': vm[K_ARMOUR_MAX], 'cached_span': m[K_ARMOUR_CACHED]}
    return out


def _attr_sets(txt):
    """{character: position of its attribute set} when there is exactly one 37-int set named lucia and one named jason."""
    sets = json.loads(txt)[CODE][_sk(SEC_SKILL)][K_SKILL_LIST]
    names = []
    for x in sets:
        nm = (x.get(K_SET_NAME) or {}).get('$data') if isinstance(x.get(K_SET_NAME), dict) else None
        names.append(int(nm, 16) if isinstance(nm, str) and nm.startswith('0x') else None)
    out = {}
    for n, h in enumerate(SET_NAMES):
        if names.count(h) == 1:
            pos = names.index(h)
            vals = _data(sets[pos].get(K_SKILL_VALS))
            if len(vals) == 37 and all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
                out[n] = pos
    return out


def _relationship(txt):
    """{value, level, cap, locked, disabled} plus the spans of value and level, or None when not the known shape."""
    s = txt.decode('latin-1')
    a, _ = _at(s, CODE, _sk(SEC_SKILL))
    m = {k: (p, q) for k, p, q in _members(s, a)}
    if any(k not in m for k in (K_REL, K_REL_LEVEL, K_REL_CAP, K_REL_LOCKED, K_REL_OFF)):
        return None
    if not all(_INT.fullmatch(s[slice(*m[k])]) for k in (K_REL, K_REL_LEVEL, K_REL_CAP)):
        return None
    if any(s[slice(*m[k])] not in ('true', 'false') for k in (K_REL_LOCKED, K_REL_OFF)):
        return None
    r = {'value': int(s[slice(*m[K_REL])]), 'level': int(s[slice(*m[K_REL_LEVEL])]), 'cap': int(s[slice(*m[K_REL_CAP])]),
         'locked': s[slice(*m[K_REL_LOCKED])] == 'true', 'disabled': s[slice(*m[K_REL_OFF])] == 'true',
         'span': m[K_REL], 'level_span': m[K_REL_LEVEL]}
    if not (0 <= r['value'] <= REL_FULL and 0 <= r['level'] <= 3 and 0 <= r['cap'] <= REL_FULL):
        return None
    return r


def _rel_counters(txt):
    """[(span, value)] of the two counters the game zeroes when it locks the relationship at 100, or None."""
    s = txt.decode('latin-1')
    a, _ = _at(s, CODE, _sk(SEC_SKILL))
    m = {k: (p, q) for k, p, q in _members(s, a)}
    if any(k not in m or not _INT.fullmatch(s[slice(*m[k])]) for k in K_REL_COUNTERS):
        return None
    out = [(m[k], int(s[slice(*m[k])])) for k in K_REL_COUNTERS]
    return out if all(0 <= v <= 1000 for _, v in out) else None


def _rel_level(value):
    return next((lv for lo, lv in REL_LEVELS if value >= lo), 0)


def _stat_table(txt):
    """{(group, base, qualifier or 0, owner): (row, value)} for the int32 and int64 stats groups (32-bit name hashes)."""
    try:
        root = json.loads(txt)[CODE][_sk(SEC_STAT)]
        tb, tq, to = ([h & 0xffffffff for h in _data(root.get(k))] for k in (T_BASE, T_QUAL, T_OWNER))
        out = {}
        for g in (G_INT32, G_INT64):
            cols = [_data((root.get(g) or {}).get(k)) for k in (K_ST_BASE, K_ST_QUAL, K_ST_OWNER, K_ST_VAL)]
            if len({len(c) for c in cols}) != 1:
                raise SaveError('layout_changed')
            for r, (b, q, o, v) in enumerate(zip(*cols)):
                k = (g, tb[b], tq[q], to[o])
                if k in out or isinstance(v, bool) or not isinstance(v, int):
                    raise SaveError('layout_changed')
                out[k] = (r, v)
        return out
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise SaveError('layout_changed')


def _stat_write(txt, group, rows):
    """Replace values of stats group `group`: rows = {row: (old, new)}, every old value checked."""
    key = b'"%s":' % group.encode()
    g = txt.find(key)
    if g < 0 or txt.find(key, g + 1) >= 0:
        raise SaveError('layout_changed')
    s = txt.decode('latin-1')
    m = {k: (p, q) for k, p, q in _members(s, g + len(key))}
    if K_ST_VAL not in m:
        raise SaveError('layout_changed')
    a, b = m[K_ST_VAL]
    if s[a] == '{':
        a, b = {k: (p, q) for k, p, q in _members(s, a)}.get('$data', (a, a))
    if s[a:a + 1] != '[' or s[b - 1:b] != ']':
        raise SaveError('layout_changed')
    toks = txt[a + 1:b - 1].split(b',')
    for r, (old, new) in rows.items():
        if not 0 <= r < len(toks) or toks[r] != b'%d' % old:
            raise SaveError('verify_failed')
        toks[r] = b'%d' % new
    return txt[:a + 1] + b','.join(toks) + txt[b - 1:]


def _record(st):
    """{(group, row): (old, new)} that clear the death & arrest record, and (deaths, arrests) as the stats menu shows them."""
    edits, lost = {}, {}
    for (g, b, q, o), (r, v) in st.items():
        if v and ((g == G_INT32 and b in RECORD_BASES) or (g == G_INT64 and b == LOST and q in LOST_QUALS)):
            edits[(g, r)] = (v, 0)
            if g == G_INT64:
                lost[o] = lost.get(o, 0) + v
    for o, v in lost.items():
        if (G_INT64, LOST, 0, o) not in st:
            raise SaveError('layout_changed')
        r, t = st[(G_INT64, LOST, 0, o)]
        edits[(G_INT64, r)] = (t, max(0, t - v))
    return edits, st.get((G_INT32, DEATHS, 0, STORY), (0, 0))[1], st.get((G_INT32, BUSTED, 0, STORY), (0, 0))[1]


def _grime(looks_txt, pers_txt):
    """What removing scars & grime changes: ([(start, end, new)] for PlayerAppearance, the elements of PersChars'
    PackedDecalArray to keep or None when nothing goes, and the marks (decals) and dirt counted)."""
    s, edits, marks, dirt = looks_txt.decode('latin-1'), [], 0, 0
    outfits = json.loads(looks_txt)[CODE][_sk(SEC_LOOKS)][K_OUTFITS]
    a, _ = _at(s, CODE, _sk(SEC_LOOKS), K_OUTFITS)
    for pos, (ea, _) in enumerate(_elements(s, a)):
        try:
            if int(outfits[pos]['$key'], 16) not in PEDS:
                continue
        except (KeyError, TypeError, ValueError):
            continue
        m = {k: (p, q) for k, p, q in _members(s, ea)}
        if K_RPG not in m or K_DECALS not in m:
            raise SaveError('layout_changed')
        rm = {k: (p, q) for k, p, q in _members(s, m[K_RPG][0])}
        for k in GRIME:
            if k not in rm:
                raise SaveError('layout_changed')
            tok = s[slice(*rm[k])]
            if not (_FLOAT.fullmatch(tok) or _INT.fullmatch(tok)):
                raise SaveError('layout_changed')
            if float(tok):
                if k in GRIME[-2:]:                      # DirtinessSkin, Dirtiness: the dirt the page shows
                    dirt = max(dirt, int(float(tok)))
                edits.append(rm[k] + (b'0.000000' if '.' in tok else b'0',))
        n = len(_elements(s, m[K_DECALS][0]))
        if n:
            marks += n
            edits.append(m[K_DECALS] + (b'[]',))
    p = pers_txt.decode('latin-1')
    pa, _ = _at(p, CODE, _sk(SEC_PERS), K_PACKED)
    keep, gone = [], 0
    for e in _elements(p, pa):
        d = json.loads(p[e[0]:e[1]])
        if isinstance(d, dict) and isinstance(d.get(K_PERS_NAME), int) and d[K_PERS_NAME] & 0xffffffff in PEDS:
            gone += 1
        else:
            keep.append(e)
    marks += gone
    return edits, (keep if gone else None), marks, dirt


def character_items(ents, secs):
    """Edit rows for the character features; a feature whose data is not the known shape is left out."""
    items = []
    try:
        h = _health(secs[_sec(ents, SEC_PED)])
        if h:
            v, who = int(round(h[1])), h[2]
            items.append({'src': 'health', 'inv': who or 0, 'idx': 0, 'kind': 'health',
                          'name': '%s’s health' % WHO[who] if who is not None else 'Health', 'value': v, 'max': max(HEALTH_FULL, v)})
    except (SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        pass
    try:
        for n, c in sorted(_armour(secs[_sec(ents, SEC_LOOKS)]).items()):
            v = int(round(c['armour']))
            items.append({'src': 'armour', 'inv': n, 'idx': 0, 'kind': 'armour', 'name': '%s’s body armor' % WHO[n], 'value': v,
                          'max': max(VEST_FULL, v)})
    except (SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        pass
    try:
        txt = secs[_sec(ents, SEC_SKILL)]
        sets = json.loads(txt)[CODE][_sk(SEC_SKILL)][K_SKILL_LIST]
        for n, pos in sorted(_attr_sets(txt).items()):
            v = sets[pos][K_SKILL_VALS]['$data'][FOCUS_SLOT]
            if 0 <= v <= FOCUS_FULL:
                items.append({'src': 'focus', 'inv': n, 'idx': 0, 'kind': 'focus', 'name': '%s’s Focus meter' % WHO[n], 'value': v,
                              'max': FOCUS_FULL})
        r = _relationship(txt)
        if r and not r['locked'] and not r['disabled']:
            items.append({'src': 'relationship', 'inv': 0, 'idx': 0, 'kind': 'relationship', 'name': 'Jason & Lucia relationship',
                          'value': r['value'], 'max': max(r['value'], r['cap']), 'level': r['level']})
        elif r and r['locked'] and not r['disabled'] and r['value'] < REL_FULL and _rel_counters(txt) is not None:
            items.append({'src': 'rellock', 'inv': 0, 'idx': 0, 'kind': 'rellock', 'name': 'Locked relationship: Hot Together',
                          'value': 0, 'max': 1, 'rel': r['value'], 'level': r['level']})
    except (SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        pass
    try:
        edits, deaths, arrests = _record(_stat_table(secs[_sec(ents, SEC_STAT)]))
        items.append({'src': 'record', 'inv': 0, 'idx': 0, 'kind': 'record', 'name': 'Death & arrest record cleared',
                      'value': 0 if edits else 1, 'max': 1, 'deaths': deaths, 'arrests': arrests})
    except (SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        pass
    try:
        edits, keep, marks, dirt = _grime(secs[_sec(ents, SEC_LOOKS)], secs[_sec(ents, SEC_PERS)])
        items.append({'src': 'clean', 'inv': 0, 'idx': 0, 'kind': 'clean', 'name': 'Scars & grime removed',
                      'value': 0 if edits or keep is not None else 1, 'max': 1, 'marks': marks, 'dirt': dirt})
    except (SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        pass
    return items


def _apply_character(ents, secs, edits, log, wardrobe=False):
    """Write the character features' changes [(scan item, new value)] and the stats copies of raised stat bars into secs;
    every section is read back and compared with its old text. Runs after the unlocks, so a vest the wardrobe just
    added counts as owned (wardrobe=True: the wardrobe unlock ran, so an armoured character's flag may need to follow)."""
    by = {}
    for it, nv in edits:
        by.setdefault(it['kind'], []).append((it, nv))
    if by.get('skill') or by.get('record') or by.get('gangops'):
        i = _sec(ents, SEC_STAT)
        txt, rows = secs[i], {}
        st = _stat_table(txt)
        sets = {pos: n for n, pos in _attr_sets(secs[_sec(ents, SEC_SKILL)]).items()}
        for it, nv in by.get('skill', []):         # the bar's points / rank copies: raised with it, never lowered
            if it['inv'] not in sets:
                continue
            for base in (POINTS, RANK):
                k = (G_INT32, base, joaat(SKILL_QUALS[it['idx']]), OWNERS[sets[it['inv']]])
                if k in st and st[k][1] < nv:
                    rows[(G_INT32, st[k][0])] = (st[k][1], nv)
        if rows:
            log.append({'what': 'skill_stats', 'rows': len(rows)})
        if by.get('record'):
            rec, deaths, arrests = _record(st)
            if set(rec) & set(rows):
                raise SaveError('verify_failed')
            rows.update(rec)
            log.append({'what': 'record', 'deaths': deaths, 'arrests': arrests, 'rows': len(rec)})
        for it, nv in by.get('gangops', []):     # the counter only, to 39 (never lowered)
            if GANG_KEY not in st or st[GANG_KEY][1] != it['value'] or nv != GANG_ALL or (G_INT32, st[GANG_KEY][0]) in rows:
                raise SaveError('stale_item')
            rows[(G_INT32, st[GANG_KEY][0])] = (it['value'], GANG_ALL)
            log.append({'what': 'gangops', 'from': it['value'], 'to': GANG_ALL})
        if rows:
            new = txt
            for g in (G_INT32, G_INT64):
                part = {r: v for (gg, r), v in rows.items() if gg == g}
                if part:
                    new = _stat_write(new, g, part)

            def change(j):
                root = j[CODE][_sk(SEC_STAT)]
                for (g, r), (old, nv) in rows.items():
                    vals = _data(root[g][K_ST_VAL])
                    if vals[r] != old:
                        raise SaveError('verify_failed')
                    vals[r] = nv
            _check(txt, new, change)
            secs[i] = new
    if by.get('health'):
        i = _sec(ents, SEC_PED)
        it, nv = by['health'][0]
        h = _health(secs[i])
        if not h or int(round(h[1])) != it['value']:
            raise SaveError('stale_item')
        (a, b), _, _ = h
        new = _splice(secs[i], [(a, b, b'%.6f' % nv)])
        _check(secs[i], new, lambda j: j[CODE][_sk(SEC_PED)].__setitem__(K_HEALTH, float(nv)))
        secs[i] = new
        log.append({'what': 'health', 'from': it['value'], 'to': nv})
    if not by.get('armour') and wardrobe:        # only the vest-flag sync: never let it stop a wardrobe edit
        try:
            if not any(c['max'] == VEST_FULL and not c['cached'] for c in _armour(secs[_sec(ents, SEC_LOOKS)]).values()):
                wardrobe = False
        except (SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
            wardrobe = False
    if by.get('armour') or wardrobe:
        i = _sec(ents, SEC_LOOKS)
        state, owns, spl, done = _armour(secs[i]), _vest_owned(secs[_sec(ents, SEC_INV)]), [], []
        for it, nv in by.get('armour', []):
            c = state.pop(it['inv'], None)
            if not c or int(round(c['armour'])) != it['value']:
                raise SaveError('stale_item')
            spl.append(c['span'] + (b'%.6f' % nv,))
            cache = c['cached']
            if c['max'] == 0:                    # bare: the vest part gets its maximum
                spl.append(c['max_span'] + (b'%.6f' % VEST_FULL,))
            if owns.get(it['inv']) and not cache:    # armoured and owning the vest garment: the game has the flag on
                spl.append(c['cached_span'] + (b'true',))
                cache = True
            done.append((c['pos'], float(nv), cache))
            log.append({'what': 'armour', 'inv': it['inv'], 'from': it['value'], 'to': nv})
        for n, c in state.items():               # armour left as it is, but the wardrobe unlock just added the vest garment
            if wardrobe and c['max'] == VEST_FULL and owns.get(n) and not c['cached']:
                spl.append(c['cached_span'] + (b'true',))
                done.append((c['pos'], c['armour'], True))
                log.append({'what': 'armour_cache', 'inv': n})
        new = _splice(secs[i], spl)

        def change(j):
            outfits = j[CODE][_sk(SEC_LOOKS)][K_OUTFITS]
            for pos, armour, cache in done:
                outfits[pos][K_PARTS][VEST_PART][K_ARMOUR] = armour
                outfits[pos][K_PARTS][VEST_PART][K_ARMOUR_MAX] = float(VEST_FULL)
                outfits[pos][K_ARMOUR_CACHED] = cache
        _check(secs[i], new, change)
        secs[i] = new
    if by.get('focus') or by.get('relationship') or by.get('rellock'):
        i = _sec(ents, SEC_SKILL)
        txt = secs[i]
        s, spl, done, sets = txt.decode('latin-1'), [], [], _attr_sets(txt)
        for it, nv in by.get('focus', []):
            if it['inv'] not in sets:
                raise SaveError('layout_changed')
            pos = sets[it['inv']]
            a, _ = _at(s, CODE, _sk(SEC_SKILL), K_SKILL_LIST, pos, K_SKILL_VALS, '$data')
            ea, eb = _elements(s, a)[FOCUS_SLOT]
            if s[ea:eb] != str(it['value']):
                raise SaveError('stale_item')
            spl.append((ea, eb, b'%d' % nv))
            done.append(('focus', pos, nv))
            log.append({'what': 'focus', 'inv': it['inv'], 'from': it['value'], 'to': nv})
        for it, nv in by.get('relationship', []):
            r = _relationship(txt)
            if not r or r['value'] != it['value'] or r['locked'] or r['disabled'] or nv > r['cap']:
                raise SaveError('stale_item')
            level = max(r['level'], _rel_level(nv))
            spl.append(r['span'] + (b'%d' % nv,))
            if level != r['level']:
                spl.append(r['level_span'] + (b'%d' % level,))
            done.append(('relationship', level, nv))
            log.append({'what': 'relationship', 'from': it['value'], 'to': nv, 'level': level})
        for it, nv in by.get('rellock', []):     # 2026-12-04 Trial: the game's own locked Hot Together state
            r, cnt = _relationship(txt), _rel_counters(txt)
            if (not r or not r['locked'] or r['disabled'] or r['value'] != it['rel'] or r['value'] >= REL_FULL
                    or cnt is None or nv != 1):
                raise SaveError('stale_item')
            spl.append(r['span'] + (b'%d' % REL_FULL,))
            if r['level'] != 3:
                spl.append(r['level_span'] + (b'3',))
            spl += [span + (b'0',) for span, v in cnt if v != 0]
            done.append(('rellock', 3, REL_FULL))
            log.append({'what': 'rellock', 'from': r['value'], 'to': REL_FULL, 'level': 3, 'trial': True})
        new = _splice(txt, spl)

        def change(j):
            root = j[CODE][_sk(SEC_SKILL)]
            for what, x, nv in done:
                if what == 'focus':
                    root[K_SKILL_LIST][x][K_SKILL_VALS]['$data'][FOCUS_SLOT] = nv
                else:
                    root[K_REL], root[K_REL_LEVEL] = nv, x
                    if what == 'rellock':
                        for k in K_REL_COUNTERS:
                            root[k] = 0
        _check(txt, new, change)
        secs[i] = new
    if by.get('clean'):
        il, ip = _sec(ents, SEC_LOOKS), _sec(ents, SEC_PERS)
        edits_l, keep, marks, dirt = _grime(secs[il], secs[ip])
        new_l = _splice(secs[il], edits_l)

        def change_l(j):
            for o in j[CODE][_sk(SEC_LOOKS)][K_OUTFITS]:
                try:
                    if int(o['$key'], 16) not in PEDS:
                        continue
                except (KeyError, TypeError, ValueError):
                    continue
                for k in GRIME:
                    o[K_RPG][k] = 0
                o[K_DECALS] = []
        _check(secs[il], new_l, change_l)
        new_p = secs[ip]
        if keep is not None:
            p = new_p.decode('latin-1')
            pa, pb = _at(p, CODE, _sk(SEC_PERS), K_PACKED)
            new_p = new_p[:pa] + b'[' + b','.join(new_p[a:b] for a, b in keep) + b']' + new_p[pb:]

            def change_p(j):
                root = j[CODE][_sk(SEC_PERS)]
                root[K_PACKED] = [d for d in root[K_PACKED] if not (isinstance(d.get(K_PERS_NAME), int) and d[K_PERS_NAME] & 0xffffffff in PEDS)]
            _check(secs[ip], new_p, change_p)
        secs[il], secs[ip] = new_l, new_p
        log.append({'what': 'clean', 'marks': marks, 'dirt': dirt})
    if by.get('collect'):
        it, nv = by['collect'][0]
        _apply_collectibles(ents, secs, it, nv, log)
    if by.get('phonefix'):                       # cars an editor put under the pool: into personal storage (Scooter Bros)
        from . import neon_vehicles
        i, iv = _sec(ents, SEC_INV), _sec(ents, neon_vehicles.SEC_VEH)
        secs[i], n = neon_vehicles.move_to_personal(secs[i], secs[iv])
        log.append({'what': 'phonecars_moved', 'cars': n})
    if by.get('carfix'):                         # cars added before the parking fix: point them at their own garage spot
        i = _sec(ents, SEC_INV)
        secs[i], n = _repair_cars(secs[i])
        log.append({'what': 'cars_repaired', 'cars': n})


# ---- Collectibles (2026-11-29). Section 0xe4fcc5fa keeps UniqueCollectibles (722 entries: keys, timestampsSec, stateFlags)
# and InfiniteCollectibles (887: the same plus foundCounts and $0x9607f9af), the same keys in the same order in all 85
# distinct saves on this PC; an unfound entry is all 0. 722 + 887 = the competitor's "1,609 collectibles". Key 0xbb37d528
# is listed twice and no save has it found, not even the ones where everything else is, so 1,607 can be found.
# A found entry is written the way the game writes one when the player finds it: timestamp = the save's real time
# (ScriptInitialSpawn ... $0xebeb1c7f, Unix seconds), state 5, foundCount 1. The keys the game writes differently get
# their own shape, as learned from the 75 naturally played saves here: timestamp 1 (12 keys, magazines among them; the
# other magazines follow them), state 7 (12 keys), foundCount 3 (3 keys), state 7 with $0x9607f9af 1 (2 keys).
# Evidence it loads: the user's own account kept all 1,607 found (set by an earlier tool) through many game re-saves,
# sessions 20261125-111950 to 20261127-231006. The checklist percentages for these collections are cached stats
# (totalprogressmade.<line>, owner story000) that the game rebuilds when it saves (Save Garage's research); when every
# collectible is found, the nine lines that account holds at 100 are raised to 100 and the overall figure with them
# (weight 1 each, Save Garage's checklist research). Collected-item counters (numcollected.*) stay as they are, as there.
SEC_COLL, SEC_SPAWN = 0xe4fcc5fa, 0xec2a7ce9


def stamp_saved(b, when):
    """0.6.0 Trial (the owner: "which one is the one I just updated? make it easy"): the save's own "saved at" time (the
    game writes it each time it saves; SPAWN_TIME, Unix seconds) set to `when`, so an edited save shows as just saved.
    Only a 10-digit value is replaced by a 10-digit value (the same bytes long); a save without it is returned as it is.
    -> (bytes, the time written or None). Every other section keeps its bytes (read back and checked)."""
    try:
        ents, secs, gaps, head, tail = _load(b)
        i = _sec(ents, SEC_SPAWN)
        s = secs[i].decode('latin-1')
        a, e = _at(s, *SPAWN_TIME)
    except (SaveError, KeyError, IndexError, TypeError, ValueError, struct.error):   # 0.6.4: a file too short for a table
        return b, None
    old, new = s[a:e], '%d' % int(when)
    if not (old.isdigit() and len(old) == 10 and len(new) == 10):
        return b, None
    secs[i] = (s[:a] + new + s[e:]).encode('latin-1')
    out = _rebuild(head, [list(x) for x in ents], secs, gaps, tail)
    e2, s2, *_ = _load(out)
    if [x[0] for x in e2] != [x[0] for x in ents] or any(x != y for n, (x, y) in enumerate(zip(_load(b)[1], s2)) if n != i):
        return b, None
    j = json.loads(s2[i])
    for k in SPAWN_TIME:
        j = j[k]
    return (out, int(when)) if j == int(when) else (b, None)
K_UNIQUE, K_INFINITE = '$0xbc515b02', '$0xa474d047'
K_CKEYS, K_CTIME, K_CFLAGS, K_CCOUNT, K_CX = '$0x2c99b768', '$0xa7cc5745', '$0xcab27d5f', '$0x69e24cfe', '$0x9607f9af'
SPAWN_TIME = ('$0x24d043f2', '$0xec2a7ce9', '$0x45a134ec', '$0xdee94c27', '$0xebeb1c7f')
COLL_SKIP = {0xbb37d528}
COLL_TS1 = {0x01832c64, 0x252dbd4a, 0x3e112002, 0x4b05caad, 0x71722012, 0x970debe3, 0x9bc2e95d, 0xbddb04f2, 0xd2ab4b7d,
            0xdcda07aa, 0xf117fc1a, 0xf23c4e7e} | {joaat('collectiblemagazine' + t) for t in (
                'cars', 'conspiracy', 'fishing', 'fitness', 'guns', 'prepper', 'superrich', 'wealth')}
COLL_FLAG7 = {0x2b67b3f1, 0x52b83662, 0x5e98f6be, 0x6582624d, 0x74265e93, 0xa2f04a0d, 0xa539f30a, 0xab4a4eeb, 0xad2576d1,
              0xd6057100, 0xdf7ca845, 0xee45df9f}
COLL_COUNT3, COLL_SOLD = {0x398596a0, 0x4753323b, 0x62d8e946}, {0x16d5af68, 0x7020e158}
G_FLOAT, TOTAL_PROGRESS = '$0x0d49085d', joaat('totalprogressmade')
COLL_LINES = (0x3c1ff692, 0x66d7b9dd, 0x69ed6abb, joaat('basketballhoopalllocations'), joaat('booksandmagazines'),
              joaat('soldkentontreasures'), joaat('soldsportscards'), joaat('styles'), joaat('wainklocations'))


def _f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def _collectibles(txt):
    """{'U' / 'I': {column key: list}} of the two tables, or SaveError when they are not the known shape."""
    try:
        root = json.loads(txt)[CODE][_sk(SEC_COLL)]
        out = {}
        for name, key, cols in (('U', K_UNIQUE, (K_CKEYS, K_CTIME, K_CFLAGS)), ('I', K_INFINITE, (K_CKEYS, K_CTIME, K_CFLAGS, K_CCOUNT, K_CX))):
            t = root[key]
            if set(t) != set(cols):
                raise SaveError('layout_changed')
            out[name] = {k: list(_data(t[k])) for k in cols}
            if len({len(v) for v in out[name].values()}) != 1 or not all(isinstance(x, int) and not isinstance(x, bool)
                                                                       for v in out[name].values() for x in v):
                raise SaveError('layout_changed')
        return out
    except (KeyError, TypeError, ValueError, AttributeError):
        raise SaveError('layout_changed')


# 0.8.9 (2026-12-10), two more sets the editor leaves to the game; both lists and reasons are Save Garage 1.55.0's
# (collectibles2.py, WYMAN'S SHELLS and HIDEOUT WATCHES; GitHub #166, #116, #138):
#   * the 15 wreck shells of Wyman's Classic Car Collection. They are outside the 146-key scan family, so the guard of
#     0.8.7 missed them: marked found, the wrecks are off the map and the mission can wait for them for ever;
#   * the 8 luxury watches that lie in a gang hideout. Marked found before the hideout gave its watch, the pickup never
#     registers and the hideout never counts as cleared (the game marks the key itself when the watch is taken).
COLL_SHELLS = frozenset((0x19bdda73, 0x572e80f9, 0x0860b7b9, 0x6c6cab75, 0xe821aa64, 0x459290fb, 0xf6181328, 0xd2637ee8,
                         0xa0159a4d, 0x50c8c888, 0x33c441b0, 0xcefaf090, 0x53c7ad65, 0xb02ce62e, 0xabd9fea9))
COLL_HIDEOUT_WATCHES = frozenset((0xe3ac8044, 0xb24d97bb, 0x13495f7d, 0x5866552d, 0xd5795e0e, 0x1d3b4c56, 0x02a4a9ab,
                                  0x751a8e9d))


def _coll_guard():
    """(scan keys, Wyman keys): the collectibles this editor leaves to the game (2026-12-10, the owner with Whiteshark:
    "the wynants cars need also to be excluded").
      * Wyman's five Classic Car Collection cars (wyman<car>vehicle): mission items, never marked found here;
      * the 146-key scan family (WAiNK locations, underwater discoveries and mission scans; a save does not tell
        them apart): marked only with Save Garage's scan gate open (_coll_gate).
    Wyman's 15 wreck shells and the 8 hideout watches are sets of their own, outside that family (COLL_SHELLS and
    COLL_HIDEOUT_WATCHES above): _coll_open never marks them.
    Both lists are Save Garage's (sgx/collectibles2.py, THE SCAN FAMILY AND THE MISSIONS): a sweep of the family on a
    save inside Wyman's chain took the wrecks off the map and the chain never moved again."""
    import collectibles2 as c2
    return (frozenset(k & 0xffffffff for k in c2.SCAN146), frozenset(k & 0xffffffff for k in c2.WYMAN.values()))


# 1.2.4 (2026-12-15), Save Garage 1.60.0 by NotHGM (collectibles2.py, KENTON'S MISSIONS; Discord, .trepidation: "Some
# people marked all treasures found and now the Kenton mission is stuck"): the game counts a treasure only when it is
# handed in at Kenton's shop. Marked found before Treasure Hunter - Rivals and Maritime Disputes, the treasures never
# spawn at their wrecks and his strand waits for ever. So his 30 treasures and the 4 N.S. del Ocio doubloon pickups are
# left to the game until the save has both missions' completion records; a save whose records cannot be read keeps them.
KENTON_MISSIONS = (0x8286bde8, 0x8acced29)      # csc_trh_rival (Treasure Hunter - Rivals), csc_trh_plane (Maritime Disputes)


def kenton_held(ents, secs):
    """The Kenton keys "mark all" leaves alone now: all of them until both KENTON_MISSIONS are done, else none."""
    import collectibles2 as c2
    keys = frozenset(k & 0xffffffff for k in c2.KENTON_TREASURES) | frozenset(k & 0xffffffff for k in c2.DOUBLOONS_OCIO)
    try:
        import tasks

        class _S:
            def text(self, h):
                return secs[_sec(ents, h)]
        done = {h & 0xffffffff for h, _ in tasks.records(_S())}
    except Exception:                           # records that cannot be read: kept, as Save Garage does
        return keys
    return frozenset() if all(m in done for m in KENTON_MISSIONS) else keys


SCAN_GATE = 'unidentified'   # Save Garage's gate that waits for the story AND Wyman's five cars (collectibles2.GATE_NEEDS)


def _coll_gate(ents, secs):
    """(open, waiting) of Save Garage's scan gate for this save: open only with the story at 100% and Wyman's five
    cars collected; waiting = what is missing, of 'story' and 'wyman'. Shut when it cannot be told.
    2026-12-11: Save Garage 1.57.0's gate opens its scan family ('scantargets', its default) on the story alone; its
    'unidentified' gate still waits for both. We keep our rule, story and Wyman, for the whole family: that one."""
    try:
        import collectibles2 as c2, featurelib as fl
        g = c2.scan_gate(c2._tables(secs[_sec(ents, SEC_COLL)]), fl.Stats(secs[_sec(ents, SEC_STAT)]), SCAN_GATE)
        return g['open'] is True, [w for w in g['waitingFor'] if w in ('story', 'wyman')]
    except Exception:
        return False, []


# 2026-12-18, two more sets "All collectibles" leaves to the game, from Save Garage by NotHGM (sgx/collectibles2.py):
#   * CARD SETS (1.50.0-1.56.0, 1f4deaa and 06b37d3; its #121, PS5: with all 480 cards marked found the trophy Don't Touch
#     My Deck stayed at 0 of 3, as a set counts only when a pickup completes it). Of each card set one player stays on the
#     map, the one Save Garage's CARD SETS plan leaves (_sets_plan: a player with no card found, the fewest cards first),
#     and a set where every player has a card found already is left as it is. The pickups then complete the sets.
#   * MAGAZINE STYLES (1.57.0, f04a4d8): a scanned style magazine also unlocks its style in the salon (unlock state 0 ->
#     15); marked found by an edit, the styles stayed locked and the magazine could not be scanned again. The hair and
#     make-up groups are unlocked after marking (_magstyles_unlock, Save Garage's magstyleunlocks.unlock); its 17 tattoo
#     magazines can not be (no file of the game says which tattoos a magazine gives), so they stay on the map for WAiNK. On
#     a save whose unlock lists Save Garage's reader does not know, all 39 stay on the map.
def coll_held_sets(ents, secs):
    """(card keys, magazine keys) "All collectibles" leaves to the game in this save (see above): the cards but those
    Save Garage's CARD SETS plan marks (all of them when the table is not read); the 17 tattoo magazines, or all 39 style
    magazines when the unlock lists are not as Save Garage reads them (magstyleunlocks.status)."""
    from types import SimpleNamespace
    import collectibles2 as c2, magstyleunlocks as MU
    cards = frozenset(k & 0xffffffff for k in c2.CARDS)
    mags = frozenset(v & 0xffffffff for n, v in c2.MAGSTYLES.items() if n[:-3] in MU.GROUPS_NOT_WRITTEN)
    try:
        tabs = c2._tables(secs[_sec(ents, SEC_COLL)])
        cards -= {k & 0xffffffff for p in c2._sets_plan(tabs) for k in p['mark']}
        MU.status(SimpleNamespace(ents=ents, secs=secs), c2._magstyle_complete(tabs))
    except Exception:                            # not read: no card and no style magazine is marked
        mags = frozenset(v & 0xffffffff for v in c2.MAGSTYLES.values())
    return cards, mags


def _magstyles_unlock(b, out):
    """(out, log entries): Save Garage's magstyleunlocks.unlock (1.57.0) on the finished save for each hair or make-up
    magazine group the edit b -> out completed, as its magazinestyles pick does after marking. Only called when the edit
    marked a style magazine (patch). Review: it never refuses the Prepare: when Save Garage's reader or the unlock does
    not go, the save stays as written and the log says so ('skipped'); coll_held_sets marks no magazine on a save that
    reader refuses."""
    import collectibles2 as c2, featurelib as fl, magstyleunlocks as MU
    try:
        was = c2._magstyle_complete(c2._tables(fl.Save(b).text(c2.SEC)))
        now = c2._magstyle_complete(c2._tables(fl.Save(out).text(c2.SEC)))
        groups = [g for g in MU.GROUP_ITEMS if now[g] and not was[g]]
        return MU.unlock(out, groups) if groups else (out, [])
    except Exception as e:                       # Save Garage's strict reader or its unlock refused: as written, said
        return out, [{'what': 'magazine_styles_unlocked', 'skipped': str(e) or type(e).__name__}]


def _coll_open(tabs, scans_open=False, held=frozenset()):
    """[(table, position)] of every entry the editor may mark found and that is not found yet, in table order (unique
    first): never one of Wyman's cars, their wreck shells or a hideout's watch, and a key of the scan family only with the
    scan gate open (_coll_guard); never one of `held` (the 1010 mission's murals while it is open, murals1010.py; Kenton's
    treasures until his missions are done, kenton_held)."""
    scans, wyman = _coll_guard()
    return [(name, n) for name in ('U', 'I') for n, k in enumerate(tabs[name][K_CKEYS])
            if k & 0xffffffff not in COLL_SKIP and not tabs[name][K_CFLAGS][n]
            and k & 0xffffffff not in wyman and k & 0xffffffff not in COLL_SHELLS
            and k & 0xffffffff not in COLL_HIDEOUT_WATCHES and (scans_open or k & 0xffffffff not in scans)
            and k & 0xffffffff not in held]


def _coll_count(tabs):
    """(found, findable) over both tables."""
    findable = [(name, n) for name in ('U', 'I') for n, k in enumerate(tabs[name][K_CKEYS]) if k & 0xffffffff not in COLL_SKIP]
    return sum(1 for name, n in findable if tabs[name][K_CFLAGS][n]), len(findable)


def gang_items(ents, secs):
    """The Gang operations row (Test-mode trial): the counter GANG_KEY, 0..39, or nothing when the save lacks it."""
    try:
        st = _stat_table(secs[_sec(ents, SEC_STAT)])
    except (SaveError, TypeError):
        return []
    if GANG_KEY not in st or not 0 <= st[GANG_KEY][1] <= GANG_ALL:
        return []
    return [{'src': 'gangops', 'inv': 0, 'idx': 0, 'kind': 'gangops', 'name': 'Gang operations cleared',
             'value': st[GANG_KEY][1], 'max': GANG_ALL}]


def tracker_items(b):
    """2026-12-05 Trial: "Advanced trackers removable" (engine/neon_tracker.py). 0.6.5 (the owner, 2026-12-06: "tracker
    removal is confirmed not working by our users"): the switch only unlocked the mod shop's removal of an ADVANCED
    tracker (what Randy's "¡Dale Mamba!" unlocks, paid in the game); a car with the standard (integrated) tracker stayed
    refused and no car lost its tracker. Now "Remove car trackers": that unlock where the save can get it, AND the tracker
    taken out of every car Save Doctor can take it out of (save_doctor.untrack_all, Save Garage 1.50.0's Remove tracker).
    value 0 when either is still to do, 1 when both are done; 'cars' the cars with a tracker now, 'fixable' how many of
    them come out, 'carNames' their names. No row when neither applies (no car with a tracker, and the unlock done, not
    reachable yet before Randy is met, or a layout that differs)."""
    from . import neon_tracker
    from . import save_doctor
    try:
        st = neon_tracker.read(b)['state']
    except Exception:                            # a save the unlock does not read: the cars can still lose their trackers
        st = 'layout'
    cars = save_doctor.tracker_cars(b)
    fixable = [c for c in cars if c['fix']]
    if st not in ('available', 'unlocked', 'done') and not cars:
        return []
    todo = st == 'available' or bool(fixable)
    return [{'src': 'tracker', 'inv': 0, 'idx': 0, 'kind': 'tracker', 'name': 'Remove car trackers',
             'value': 0 if todo else 1, 'max': 1, 'state': st, 'cars': len(cars), 'fixable': len(fixable),
             'carNames': [c['car'] for c in fixable]}]


def variant_items(b):
    """2026-12-04 Trial: "Weapon variants + clothes shown in game" (engine/neon_variants.py): value 0 when owned weapon
    variants (unlock state not 15) or owned clothes (state 0, 0.6.5) are hidden by the game, 1 when every listed one is
    shown; no row when no variant is owned and no garment hidden, or the layout differs. 'hidden': variants the game hides
    now; 'clothes': clothes it hides now."""
    from . import neon_variants
    r = neon_variants.read(b)
    if r['state'] not in ('hidden', 'shown'):
        return []
    return [{'src': 'variants', 'inv': 0, 'idx': 0, 'kind': 'variants', 'name': 'Weapon variants + clothes shown in game',
             'value': 0 if r['state'] == 'hidden' else 1, 'max': 1, 'hidden': r['hidden'], 'owned': r['owned'],
             'unlisted': r['unlisted'], 'clothes': r['clothes']}]


def goldcamo_items(b):
    """2026-12-04 Trial: "Gold plating + camo unlocked" (engine/neon_goldcamo.py): value 0 when a gold or camo unlock id
    of the save's unlock lists is below 15, 1 when all are 15; no row when none is listed or the layout differs."""
    from . import neon_goldcamo
    r = neon_goldcamo.read(b)
    if r['state'] not in ('locked', 'open'):
        return []
    return [{'src': 'goldcamo', 'inv': 0, 'idx': 0, 'kind': 'goldcamo', 'name': 'Gold plating + camo unlocked',
             'value': 0 if r['state'] == 'locked' else 1, 'max': 1, 'gold': len(r['gold']), 'camo': len(r['camo']),
             'listed': r['listed']}]


def medal_items(b):
    """2026-12-05 Trial: "Gold medals: shooting range" (engine/neon_medals.py): value = challenges at gold now, max 42; no
    row when the save lacks one of the range stats, its layout differs or range_medals.json is missing.
    2.1.9 (a user: "it didn't work in the save files and I cant untoggle or toggle it back on"): value = the challenges
    the game SHOWS at gold (neon_medals.status 'shown': the stats, the map and the challenges, the 100% list), no longer
    the stats alone, which read 42 after a write on a save with ranges never opened and closed the card for good.
    'gold' (the stats: Progress, the trophy), 'map' (the courses' records), 'can' (value after the write) and 'closed'
    (ranges never opened, {id, name, venue}) say why; 'locked': True when the stats are all gold and only ranges never
    opened are left (value == can < max): nothing to write until the game opens them, and patch writes nothing for it.
    A save whose stats are below gold stays open even with no range opened: the write gives the stats' 42 (Progress, the
    trophy, the range cheats) and the card says the map's part comes once the ranges are opened (Save Garage's way,
    NotHGM, GitHub #117: records only where the game made them, Apply again once a course was started there)."""
    from . import neon_medals
    r = neon_medals.status(b)
    if r['state'] not in ('locked', 'open'):
        return []
    return [{'src': 'medals', 'inv': 0, 'idx': 0, 'kind': 'medals', 'name': 'Gold medals: shooting range',
             'value': r['shown'], 'max': r['all'], 'gold': r['stats'], 'map': r['map'], 'can': r['can'],
             'closed': r['closed'], 'locked': r['shown'] < r['all'] and r['stats'] >= r['all'] and r['can'] <= r['shown']}]


EXPLORE_KINDS = ('uniquecars', 'stunts', 'waink', 'activities', 'fishing', 'explore')   # explore_trials.IDS


def explore_items(b):
    """2026-12-10 Trial: the exploration pack by Whiteshark (engine/explore_trials.py, engine/contrib): one row per
    feature (src = kind = one of EXPLORE_KINDS), value 0 = something to do, 1 = done, max 1, with the numbers its card
    shows. WAiNK with the scan gate closed: 'locked': True and 'waiting' (story / wyman); patch refuses it. No rows when
    the pack cannot read the save. Only in a scan whose policy has 'explore' on (scan)."""
    try:
        from . import explore_trials
        return explore_trials.rows(b)
    except Exception:                            # a missing module or a save it cannot read: no rows, the scan goes on
        return []


def property_items(b):
    """2026-12-04 Trial: "Garages & properties" (engine/neon_properties.py): value = garages owned of the 'max' the game
    sells or gives; 'garages': [{id, name, owned, story}]. A change gives the ids it names ('ids'); none is taken away."""
    from . import neon_properties
    r = neon_properties.read(b)
    if r['state'] != 'ok':
        return []
    return [{'src': 'properties', 'inv': 0, 'idx': 0, 'kind': 'properties', 'name': 'Garages & properties',
             'value': r['owned'], 'max': len([g for g in r['garages'] if g['owned'] or not g.get('notInGame')]), 'garages': r['garages'],
             'homes': r['homes']}]


def upgrade_items(b):
    """2026-12-04 Trial: "Car upgrades: Turbo, Transmission, Nitrous" (engine/neon_upgrades.py) for cars parked in a
    garage spot: value = upgrades installed on them, max = installed + what can be added; 'cars': [{key, name, place,
    plate, installed, canAdd, blocked}]. A change adds the upgrades it names ('picks': {record key: [ids]})."""
    from . import neon_upgrades
    r = neon_upgrades.read(b)
    if r['state'] != 'ok' or not r['cars']:
        return []
    have = sum(len(c['installed']) for c in r['cars'])
    return [{'src': 'upgrades', 'inv': 0, 'idx': 0, 'kind': 'upgrades', 'name': 'Car upgrades: Turbo, Transmission, Nitrous',
             'value': have, 'max': have + r['canAdd'], 'cars': r['cars']}]


# Playtime (Trial, issue #18). Only the unqualified int64 millisecond rows.
# totalplayinggametimesec is a different clock. Qualified rows include arcade time.
_PLAY_MIN = 60000
_PLAY_LIMIT = 99999 * 60 + 59
# 2026-12-18 (Save Garage 1.32.0 by NotHGM, 4384676, savedit DEFAULT_MAX 'ms'; a PS5 showed 9,999 hours as 454:37:42): the
# game counts time in 32-bit milliseconds, which wraps past 1,193 hours. Each character gets at most 596 hours, so the
# total, Lucia's plus Jason's, still fits. _PLAY_LIMIT stays what a save may hold (one an older version raised can be lowered).
_PLAY_MAX = 596 * 60
_PLAY_WRAP = 1 << 32                             # the total in milliseconds stays under it


def _play_rows(section):
    import savedit
    from . import money as sg_money
    groups, tables = savedit.stat_rows(section)
    base = sg_money.joaat('totalplayingtimems')
    rows = {}
    for group, cols in groups.items():
        for r, idx in enumerate(cols['base']):
            owner = cols['owner'][r]
            if owner not in (0, 1, 2) or cols['qual'][r] != 0 or not 0 <= idx < len(tables['base']) or tables['base'][idx] != base:
                continue
            value = cols['value'][r]
            if owner in rows or cols['type'] != 'int64' or type(value) is not int or not 0 <= value // _PLAY_MIN <= _PLAY_LIMIT:
                return {}
            rows[owner] = dict(group=group, row=r, base=idx, owner=owner, qual=0, value=value)
    if len(rows) != 3 or rows[0]['value'] != rows[1]['value'] + rows[2]['value']:
        return {}
    return rows


def playtime_items(section):
    import savedit
    try:
        rows = _play_rows(section)
    except (savedit.SaveError, KeyError, TypeError, ValueError, IndexError):
        return []
    return [dict(src='playtime', kind='playtime', inv=n, idx=0, name='Playtime: ' + name,
                 value=rows[n+1]['value'] // _PLAY_MIN, remainder=rows[n+1]['value'] % _PLAY_MIN,
                 max=_PLAY_MAX) for n, name in enumerate(('Lucia', 'Jason'))] if rows else []


def _play_write(data, wanted):
    import savedit
    try:
        rows = _play_rows(savedit.section(data, SEC_STAT))
        if not rows:
            raise SaveError('stale_item')
        expected = {o: r['value'] for o, r in rows.items()}
        for owner, (item, minutes) in wanted.items():
            if expected[owner] != item['value'] * _PLAY_MIN + item['remainder']:
                raise SaveError('stale_item')
            if minutes > _PLAY_MAX:              # 2026-12-18: 596 hours a character (Save Garage 4384676)
                raise SaveError('out_of_range')
            expected[owner] = minutes * _PLAY_MIN
        expected[0] = expected[1] + expected[2]
        if expected[0] // _PLAY_MIN > _PLAY_LIMIT or expected[0] >= _PLAY_WRAP:
            raise SaveError('out_of_range')
        changes = [dict(rows[o], newValue=v, label='Playtime') for o, v in expected.items() if rows[o]['value'] != v]
        out, log = savedit.apply(data, {'stats': changes})
        actual = _play_rows(savedit.section(out, SEC_STAT))
        if {o: r['value'] for o, r in actual.items()} != expected:
            raise SaveError('stale_item')
        return out, log
    except savedit.SaveError as e:
        raise SaveError(str(e)) from e


def profile_items(b):
    """2026-12-05 Trial: "Criminal profile: Professional" (engine/neon_profile.py), one row per character: value 0, or 1
    when the profile is at neon_profile.TARGET already. 0.6.9: a character held at Irredeemable gets a row too
    ('locked': the fix also clears the hold)."""
    from . import neon_profile
    return [{'src': 'profile', 'inv': r['inv'], 'idx': 0, 'kind': 'profile', 'name': 'Criminal profile: Professional',
             'value': 1 if r['done'] else 0, 'max': 1, 'profile': round(r['value'], 2), 'locked': r['locked']}
            for r in neon_profile.read(b)]


def playas_items(b):
    """2026-12-10 Trial: "Play as" (engine/play_as.py), one row per look the save can take (today one: Lucia as Mandy,
    after saves shared in the community): value 0, or 1 when the character's base look holds the look already. 'inv' is
    the character, 'idx' the look's place in the list, 'look' its id, 'have' / 'all' the look's kits her base look holds.
    No rows when the look data (play_as_looks) is missing or the save's PlayerAppearance is not laid out as the look's
    source was. Only in a scan whose policy has 'playas' on (scan). While a row says 1, patch refuses saved outfits and
    "wear it now" for that character (playas_look_on): they would put her own look next to the other one. That guard is
    part of the feature: it works where the policy has 'playas' on (patch reads the row), so a build without the card
    edits such a save as it always did. The game's outfit list ('named') and clothes for the wardrobe are not refused."""
    try:
        from . import play_as
        return [{'src': 'playas', 'inv': r['inv'], 'idx': i, 'kind': 'playas', 'name': 'Play as %s' % r['name'],
                 'value': 1 if r['on'] else 0, 'max': 1, 'look': r['look'], 'who': r['who'], 'have': r['have'],
                 'all': r['all']} for i, r in enumerate(play_as.read(b))]
    except Exception:                            # a missing module: no rows, the scan goes on
        return []


def npc_look_items(b):
    """2026-12-11 Trial: the Characters category (engine/characters.py), one row for Lucia (inv 0) and one for Jason (1):
    'now' is the look the save has ('own' | a look's id | 'mixed' | None), 'clothes' whether that look's clothes are on,
    'problem' what stops a look here (None | 'layout'), 'again' whether the look that is on can be put on once more to repair
    it (2026-12-14: an older version wrote it), 'fell' the look that the game took off when it loaded the save, or None (2026-12-16);
    'game' and 'own' (which game the save is of, a mark of the own look
    that is on) are for the app alone: it finds the kept copy with them (app._characters_view). The row says 0 and a change
    sends 1, with 'look' (a look's id, or 'own' for the own look back), 'clothes' (True | False) and 'now' as the row had it.
    1.2.6 Body sliders (Trial, characters.py BODY SLIDERS): 'shape', 'shapeSame', 'wornShape', 'lookShape' of the save; a change
    may carry 'shape' ({layer: kit or ''} or 'reset') with 'shapeNow' as the row had it, and then 'look' may be None: the
    sliders alone, which keep the look, and which saved outfits and "wear it now" may go with (they touch other records). 1.2.7:
    'build' (characters._build_of: the build kit of the base look record and the save's own body value, read only, for the Body
    Editor). 2.1.9 'hairRows' (characters._hair_rows): the barber's rows a look's barber hair changes in this save, for the card's line.
    While 'now' is another look, patch refuses saved outfits and "wear it now" for that character, as with playas_items. Only
    in a scan whose policy has 'characters' on; no rows without the module (a build that does not have it)."""
    try:
        from . import characters
        return [{'src': 'characters', 'inv': r['inv'], 'idx': 0, 'kind': 'characters', 'name': 'Look of %s' % characters.NAME[r['inv']],
                 'value': 0, 'max': 1, 'now': r['now'], 'clothes': r['clothes'], 'problem': r['problem'], 'game': r['game'],
                 'own': r['own'], 'again': r['again'], 'fell': r.get('fell'), 'shape': r.get('shape', {}), 'shapeSame': r.get('shapeSame', True),
                 'wornShape': r.get('wornShape', {}), 'lookShape': r.get('lookShape'), 'build': r.get('build'),
                 'hairRows': r.get('hairRows', [])} for r in characters.read(b)]
    except Exception:                            # a missing module: no rows, the scan goes on
        return []


def collectible_items(ents, secs):
    """The Collectibles row: value = entries found, max = found + what "all" adds now. 2026-12-10: Wyman's cars are
    never added and the scan keys only with the scan gate open (_coll_guard). While some are left to the game the
    row says so: 'held' (how many), 'heldScans', 'heldShells' and 'heldWatches' (how many of them are scan keys, Wyman's
    wreck shells and hideout watches; the others are Wyman's cars) and
    'waiting' (what the scans wait for, of 'story', 'wyman'); a save with none held has the row of before."""
    try:
        tabs = _collectibles(secs[_sec(ents, SEC_COLL)])
        found, findable = _coll_count(tabs)
        gate, waiting = _coll_gate(ents, secs)
        from . import murals1010
        murals = murals1010.held(ents, secs)
        kenton = kenton_held(ents, secs)
        cards, mags = coll_held_sets(ents, secs)     # 2026-12-18: one player of each card set, the tattoo magazines
        can = len(_coll_open(tabs, gate, murals | kenton | cards | mags))
        row = {'src': 'collect', 'inv': 0, 'idx': 0, 'kind': 'collect', 'name': 'Collectibles', 'value': found, 'max': found + can}
        if found + can < findable:
            scans = _coll_guard()[0]
            left = lambda keys: sum(1 for name in ('U', 'I') for n, k in enumerate(tabs[name][K_CKEYS])
                                    if k & 0xffffffff in keys and not tabs[name][K_CFLAGS][n])
            row.update(held=findable - found - can, heldScans=0 if gate else left(scans), heldShells=left(COLL_SHELLS),
                       heldWatches=left(COLL_HIDEOUT_WATCHES), waiting=waiting)
            if gate and left(murals):            # with the gate shut they are among heldScans
                row['heldMurals'] = left(murals)
            if left(kenton):                     # 1.2.4: no Kenton key is a scan key, so they are never among heldScans
                row['heldKenton'] = left(kenton)
            if left(cards):                      # 2026-12-18: no card or style magazine is a scan key either
                row['heldCards'] = left(cards)
            if left(mags):
                row['heldStyles'] = left(mags)
        return [row]
    except (SaveError, KeyError, IndexError, TypeError, ValueError, ImportError):
        return []


def _apply_collectibles(ents, secs, it, nv, log):
    """Mark `nv - value` more collectibles found (every one the editor may mark when nv is the max), as the game writes
    a find; when all are found, raise their checklist percentages to 100 and the overall figure with them. Read back and
    checked. 2026-12-10: never Wyman's cars, their shells or a hideout's watch, and the scan keys only with the scan gate open (_coll_guard); while some
    are left to the game no checklist line is raised, as for every part-way add before (not seen on a PS5 yet: whether
    the game then shows the finished lines, such as the hoops, as full by itself)."""
    i = _sec(ents, SEC_COLL)
    txt = secs[i]
    tabs = _collectibles(txt)
    found, findable = _coll_count(tabs)
    if found != it['value']:
        raise SaveError('stale_item')
    try:
        from . import murals1010
        murals = murals1010.held(ents, secs)
        cards, mags = coll_held_sets(ents, secs)     # 2026-12-18: card sets (Don't Touch My Deck), tattoo magazines
        todo = _coll_open(tabs, _coll_gate(ents, secs)[0], murals | kenton_held(ents, secs) | cards | mags)
    except ImportError:
        raise SaveError('layout_changed')
    held = findable - found - len(todo)
    todo = todo if nv >= found + len(todo) else todo[:nv - found]
    if not todo:
        return
    j = json.loads(secs[_sec(ents, SEC_SPAWN)])
    for k in SPAWN_TIME:
        j = j[k]
    if not isinstance(j, int) or j <= 1:
        raise SaveError('layout_changed')
    now, s, spl = j, txt.decode('latin-1'), []
    want = {name: {k: list(v) for k, v in tabs[name].items()} for name in tabs}
    for name, n in todo:
        key = tabs[name][K_CKEYS][n] & 0xffffffff
        w = want[name]
        w[K_CTIME][n] = 1 if key in COLL_TS1 else now
        w[K_CFLAGS][n] = 7 if key in COLL_FLAG7 or key in COLL_SOLD else 5
        if name == 'I':
            w[K_CCOUNT][n] = 3 if key in COLL_COUNT3 else 1
            w[K_CX][n] = 1 if key in COLL_SOLD else 0
    for name, key in (('U', K_UNIQUE), ('I', K_INFINITE)):
        for col, vals in want[name].items():
            if vals == tabs[name][col]:
                continue
            a, b = _at(s, CODE, _sk(SEC_COLL), key, col, '$data')
            if s[a] != '[' or s[b - 1] != ']':
                raise SaveError('layout_changed')
            toks = txt[a + 1:b - 1].split(b',')
            if [int(x) for x in toks] != tabs[name][col]:
                raise SaveError('verify_failed')
            spl.append((a + 1, b - 1, b','.join(b'%d' % v for v in vals)))
    new = _splice(txt, spl)

    def change(jj):
        root = jj[CODE][_sk(SEC_COLL)]
        for name, key in (('U', K_UNIQUE), ('I', K_INFINITE)):
            for col, vals in want[name].items():
                root[key][col]['$data'] = vals
    _check(txt, new, change)
    secs[i] = new
    import collectibles2 as c2
    mags = {v & 0xffffffff for v in c2.MAGSTYLES.values()}
    marked = sum(1 for name, n in todo if tabs[name][K_CKEYS][n] & 0xffffffff in mags)    # 2026-12-18: style magazines marked
    log.append(dict({'what': 'collectibles', 'added': len(todo)}, **({'held': held} if held else {}),
                    **({'magazines': marked} if marked else {})))
    left = sum(1 for n, k in enumerate(tabs['U'][K_CKEYS]) if k & 0xffffffff in murals and not tabs['U'][K_CFLAGS][n])
    if found + len(todo) + left < findable:      # an open 1010 mission's murals are no part of the lines (murals1010.py)
        return
    # every collectible found: the checklist lines for them to 100, the overall figure up by 1% of each line's rise
    si = _sec(ents, SEC_STAT)
    stx = secs[si]
    try:
        root = json.loads(stx)[CODE][_sk(SEC_STAT)]
        tb, tq, to = ([h & 0xffffffff for h in _data(root.get(k))] for k in (T_BASE, T_QUAL, T_OWNER))
        cols = [_data(root[G_FLOAT].get(k)) for k in (K_ST_BASE, K_ST_QUAL, K_ST_OWNER, K_ST_VAL)]
        rows = {(tb[b], tq[q], to[o]): r for r, (b, q, o) in enumerate(zip(*cols[:3]))}
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return                                   # no known checklist cache: the game rebuilds it when it saves
    vals, raise_rows = cols[3], {}
    for q in COLL_LINES:
        r = rows.get((TOTAL_PROGRESS, q, STORY))
        if r is not None and isinstance(vals[r], float) and vals[r] < 100.0:
            raise_rows[r] = 100.0
    overall = rows.get((TOTAL_PROGRESS, 0, STORY))
    if not raise_rows or overall is None or not isinstance(vals[overall], float):
        return
    total = _f32(vals[overall])
    for r in sorted(raise_rows):
        total = _f32(total + _f32(_f32(0.01) * _f32(100.0 - vals[r])))
    raise_rows[overall] = min(total, 100.0)
    key = b'"%s":' % G_FLOAT.encode()
    g = stx.find(key)
    if g < 0 or stx.find(key, g + 1) >= 0:
        raise SaveError('layout_changed')
    ss = stx.decode('latin-1')
    m = {k: (p, q) for k, p, q in _members(ss, g + len(key))}
    a, b = m[K_ST_VAL]
    if ss[a] == '{':
        a, b = {k: (p, q) for k, p, q in _members(ss, a)}['$data']
    toks = stx[a + 1:b - 1].split(b',')
    for r, v in raise_rows.items():
        if not _FLOAT.fullmatch(toks[r].decode('latin-1')) or float(toks[r]) != vals[r]:
            raise SaveError('verify_failed')
        toks[r] = b'%.6f' % v
    new_st = stx[:a + 1] + b','.join(toks) + stx[b - 1:]

    def change_st(jj):
        v = _data(jj[CODE][_sk(SEC_STAT)][G_FLOAT][K_ST_VAL])
        for r, x in raise_rows.items():
            v[r] = float(b'%.6f' % x)
    _check(stx, new_st, change_st)
    secs[si] = new_st
    log.append({'what': 'checklist', 'lines': len(raise_rows) - 1, 'overall': round(raise_rows[overall], 6)})


def same_item(item, change):
    return item.get('src', 'inv') == change.get('src', 'inv') and item['inv'] == change['inv'] and item['idx'] == change['idx']


# ---- 改 ----

def _fresh_guid(v):
    g = max(v['guid']) + 1
    while g in v['used']:
        g += 1
    v['used'].add(g)
    return g


def _add_row(txt, nth, v, parent_idx, item, slot, qty):
    """主列表加一行并登记到 Items，返回 (新文本, 行号, Guid)。"""
    g = _fresh_guid(v); row = len(v['guid'])
    for key, val in ((K_GUID, g), (K_PARENT, parent_idx), (K_ITEM, item), (K_SLOT, slot), (K_QTY, qty)):
        txt = _append(txt, nth, key, b'%d' % val)
    txt = _append(txt, nth, K_FLAG, b'false')
    txt = _append(txt, nth, K_ITEMS, b'%d' % ((row << 4) | 1))
    return txt, row, g


def _parent_index(txt, nth, guid):
    """Guid 在 ParentGuids 里的下标，没有就加在末尾。"""
    v = _inventory(txt, nth)
    if guid in v['parents']:
        return txt, v['parents'].index(guid)
    return _append(txt, nth, K_PARENTS, b'%d' % guid), len(v['parents'])


def _set_account(txt, nth, kind, target):
    """把账户合计改成 target：先装满已有的钱箱，不够再按容量从小到大加钱箱。"""
    root_item, table = ACCOUNTS[kind]
    boxes = _account(_inventory(txt, nth), kind)
    # Money this function never raises: every row of a box whose limit is unknown, and the 2nd and later rows of any box
    # (0.5.6: the game's box 0xdb44180c keeps many rows). Only the first row of a known box is filled to its limit.
    fixed = [r for x in boxes for r in (x['rows'] if x['cap'] is None else x['rows'][1:])]
    left = target - sum(q for _, q in fixed)
    if left < 0:
        # 2026-12-04, the owner: typed money is exact, also when it goes down. That money is only lowered here (never
        # raised), the last row first, by just enough to reach the target.
        for row, q in reversed(fixed):
            cut = min(q, -left)
            if cut:
                txt = _set(txt, _qty_span(txt, nth), row, q, q - cut)
                left += cut
            if left >= 0:
                break
    if left < 0:
        raise SaveError('out_of_range')
    for box, slot, cap in table:
        amount = min(cap, left); left -= amount
        v = _inventory(txt, nth)
        cur = next((x for x in _account(v, kind) if x['box'] == box), None)
        if cur and cur['money_row'] is not None:
            if cur['qty1'] != amount:
                txt = _set(txt, _qty_span(txt, nth), cur['money_row'], cur['qty1'], amount)
            continue
        if not amount:
            continue
        if cur:
            box_guid = v['guid'][cur['box_row']]
        else:
            txt, root_idx = _parent_index(txt, nth, v['guid'][v['item'].index(root_item)])
            txt, _, box_guid = _add_row(txt, nth, _inventory(txt, nth), root_idx, box, BOX_SLOT, 1)
        txt, box_idx = _parent_index(txt, nth, box_guid)
        txt, _, _ = _add_row(txt, nth, _inventory(txt, nth), box_idx, MONEY_CAT, slot, amount)
    return _set_extra_boxes(txt, nth, kind, left)


def _set_extra_boxes(txt, nth, kind, left):
    """Put what is above the normal limit into extra 1,000,000 boxes: refill existing extras first, then add new ones in one pass."""
    box, slot, cap = EXTRA_BOX
    v = _inventory(txt, nth)
    extras = [x for x in _account(v, kind) if x['box'] == box][1:]      # the first one belongs to the normal table
    for x in extras:
        amount = min(cap, left); left -= amount
        if x['money_row'] is not None and x['qty1'] != amount:
            txt = _set(txt, _qty_span(txt, nth), x['money_row'], x['qty1'], amount)
        elif x['money_row'] is None and amount:
            raise SaveError('layout_changed')
    if not left:
        return txt
    txt, root_idx = _parent_index(txt, nth, v['guid'][v['item'].index(ACCOUNTS[kind][0])])
    v = _inventory(txt, nth)
    row, pidx, guid = len(v['guid']), len(v['parents']), max(v['used']) + 1
    cols = {K_GUID: [], K_PARENT: [], K_ITEM: [], K_SLOT: [], K_QTY: [], K_FLAG: [], K_ITEMS: [], K_PARENTS: []}

    def add(parent, item, slot_id, qty):
        nonlocal row, guid
        for key, val in ((K_GUID, guid), (K_PARENT, parent), (K_ITEM, item), (K_SLOT, slot_id), (K_QTY, qty)):
            cols[key].append(b'%d' % val)
        cols[K_FLAG].append(b'false'); cols[K_ITEMS].append(b'%d' % ((row << 4) | 1))
        row += 1; guid += 1
        return guid - 1

    while left:
        amount = min(cap, left); left -= amount
        cols[K_PARENTS].append(b'%d' % add(root_idx, box, BOX_SLOT, 1))
        add(pidx, MONEY_CAT, slot, amount); pidx += 1
    for key, vals in cols.items():
        txt = _append(txt, nth, key, b','.join(vals))
    return txt


SEC_TRACK = 0x39f9d084                           # ScriptVehicleTracking: the cars out on the street, by serial


def _untrack_gone(ents, secs, serials, log):
    """0.8.3: ScriptVehicleTracking without the serials of cars a Swap takes out (Save Garage garage._clean_tracking,
    GPL-3.0, engine/sgx: the forms the game writes, checked against the expected section). vehicle_active when the car
    is a character's only personal car or the last with a world position: drive another car in the game first."""
    if not serials or not any(e[0] == SEC_TRACK for e in ents):
        return
    import garage as sgg, featurelib as sgfl
    i = _sec(ents, SEC_TRACK)
    try:
        secs[i], changed = sgg._clean_tracking(secs[i], serials)
    except sgfl.FeatureError as e:
        raise SaveError(str(e) if str(e) == 'vehicle_active' else 'verify_failed')
    if changed:
        log.append({'what': 'tracking_cleaned', 'serials': len(serials)})


def patch(b, changes, policy=None):
    """changes: [{inv, idx, value(旧值), newValue}] -> (新文件 bytes, 说明列表)。超过上限的数按上限写。
    policy: the build's 0.4.0 phone-list switches (neon_vehicles.build_policy); None keeps the phone list off."""
    # 0.4.0 merge: the editor passes app.money_policy(): neon_vehicles' phone keys, neon_weapons' items_max_new and
    # allow_trial, neon_outfits' preset_kinds and body_sets, and the release of each new kind and of gunrows. None keeps
    # every 0.4.0 kind off (phone_not_enabled / not_released) and the old kinds exactly as in 0.3.3.
    ents, secs, gaps, head, tail = _load(b)
    info = scan(b, policy); log = []; add_wardrobe, add_guns, add_ammo, add_cars, add_outfits, add_records = [], {}, [], [], {}, []
    add_phone = []
    want_playtime = {}
    time_seen = set()
    want_profile = []                            # 2026-12-05 Trial: Criminal profile: Professional (neon_profile.apply)
    want_tracker = False                         # 2026-12-05 Trial: Advanced trackers removable (neon_tracker.apply)
    want_variants = False                        # 2026-12-04 Trial: Weapon variants shown in game (neon_variants.apply)
    want_goldcamo = False                        # 2026-12-04 Trial: Gold plating + camo unlocked (neon_goldcamo.apply)
    want_medals = False                          # 2026-12-05 Trial: Gold medals: shooting range (neon_medals.apply)
    want_explore = []                            # 2026-12-10 Trial: exploration pack features (explore_trials.apply)
    want_playas = []                             # 2026-12-10 Trial: Play as an NPC: [(character, look id)] (play_as.apply)
    want_looks = []                              # 2026-12-11 Trial: the Characters category: one choice each (characters.apply)
    want_money = []                              # 2026-12-11 Trial: money: [(row, new amount)] (bank.write)
    look_on = {x['inv'] for x in info['items'] if x['kind'] == 'playas' and x['value'] == 1     # ... who has a look on now
               or x['kind'] == 'characters' and x['now'] not in (None, 'own')}
    outfit_for = set()                           # ... whose saved outfits / worn outfit this edit changes
    look_held = set()                            # 2.1.8 ... who wear a look and get saved outfits only (npc_dress.guard)
    want_props = []                              # 2026-12-04 Trial: Garages & properties to give (neon_properties.apply)
    want_upgrades = {}                           # 2026-12-04 Trial: car upgrades to add {record key: [ids]} (neon_upgrades.apply)
    add_tune = []                                # Car Studio changes to cars already owned (neon_vehicles.tune_entry)
    swap_out = []                                # 2026-12-03 Replace: cars taken out first (row guids, neon_vehicles.swap_out)
    garage_moves = []                            # 2026-12-04 Garage planner: [{g, to, k}] (neon_vehicles.move_garage_cars)
    add_spot = []                                # 2026-12-04 Garage planner: per Garage copy added, its chosen spot or None
    swap_phone = []                              # ... for a phone pick: out first only when the list has no room
    phone_groups, car_swaps = [], {}             # 0.6.2: which cars out belong to which picks (drop_duplicates below)
    i_inv = _sec(ents, SEC_INV)
    char_edits = []                              # character features and stat-bar copies, written after the unlocks
    gun_kits, neon_changes = {}, []              # 0.4.0: {inv: gun picks} (neon_weapons); presets, outfitwear, garments
    gunrows = isinstance(policy, dict) and policy.get('gunrows') is True     # 0.4.0 Tier 1 rows and ammo as Neon Tide's

    for ch in changes:
        if (ch.get('src') == 'phone' or ch.get('kind') == 'phonecars') and not _phone_on(policy):
            raise SaveError('phone_not_enabled')     # 0.4.0: phone cars only in a build whose policy turns them on
        it = next((x for x in info['items'] if same_item(x, ch)), None)
        if not it or it['value'] != ch['value']:
            raise SaveError('stale_item')
        swap = ch.get('swap') or []              # Replace: a phone pick or a Garage copy that takes another car's place
        if not isinstance(swap, list) or not all(isinstance(x, str) for x in swap)                 or (swap and it['kind'] not in ('phonecars', 'car', 'garagemove')):
            raise SaveError('stale_item')
        (swap_phone if it['kind'] == 'phonecars' else swap_out).extend(swap)
        if it['kind'] == 'playtime':
            owner, minutes = it['inv'] + 1, ch.get('newValue')
            if type(minutes) is not int or not 0 <= minutes <= _PLAY_LIMIT or owner in time_seen \
                    or minutes != it['value'] and minutes > _PLAY_MAX:      # 2026-12-18: 596 hours a character at most
                raise SaveError('out_of_range')
            time_seen.add(owner)
            if minutes != it['value']:
                want_playtime[owner] = (it, minutes)
            continue
        if it['kind'] == 'garagemove':             # 2026-12-04 Garage planner: cars to other garage spots, written first
            if ch['newValue'] != 1 or not isinstance(ch.get('moves', []), list) or not (ch.get('moves') or swap):
                raise SaveError('stale_item')        # moves, and/or cars taken out (swap: removed with nothing in their place)
            garage_moves.extend(ch.get('moves') or [])
            continue
        if it['kind'] == 'phonecars' and swap:    # each car out has its new car in (pick), tunes may come along
            pick, tune = ch.get('pick') or [], ch.get('tune') or []
            if not isinstance(pick, list) or not isinstance(tune, list) or not all(isinstance(x, str) for x in pick + tune)                     or len(pick) < len(swap) or ch['newValue'] != it['value'] + len(pick) - len(swap):
                raise SaveError('stale_item')
            phone_groups.append((len(add_phone), len(pick), list(swap)))
            add_phone += pick
            add_tune += tune
            continue
        if it['kind'] == 'phonecars' and ch.get('tune'):     # 2026-12-03: tunes (owned cars changed in place, the count
            pick, tune = ch.get('pick') or [], ch['tune']    # stays), with or without new picks
            if not isinstance(pick, list) or not isinstance(tune, list) or not all(isinstance(x, str) for x in pick + tune)                     or ch['newValue'] != it['value'] + len(pick):
                raise SaveError('stale_item')
            add_phone += pick
            add_tune += tune
            continue
        if it['kind'] == 'phonecars':            # 0.4.0: exactly the picked catalog vehicles (model ids), before the cap
            pick = ch.get('pick') or []
            if not pick or not all(isinstance(x, str) for x in pick) or ch['newValue'] != it['value'] + len(pick):
                raise SaveError('stale_item')
            add_phone += pick
            continue
        if it['kind'] in NEW_KINDS and not _kind_on(policy, it['kind']):
            raise SaveError('not_released')     # 0.4.0: a kind the build's policy has not released
        if it['kind'] == 'gunkits':              # 0.4.0, read before the newValue cap: newValue = value + len(pick)
            pick = ch.get('pick') or []
            if not isinstance(pick, list) or ch['newValue'] != it['value'] + len(pick):
                raise SaveError('stale_item')
            if pick:
                gun_kits.setdefault(it['inv'], []).extend(pick)
            continue
        if it['kind'] in OUTFIT_KINDS:           # 0.4.0 presets, outfitwear, garments: never capped (neon_outfits hook 2)
            if it['kind'] in ('presets', 'outfitwear'):      # 2026-12-10 Play as an NPC: saved outfits and "wear it now"
                if it['inv'] in look_on:         # write the look records and the worn-outfit slots that look fills. Never
                    if it['kind'] == 'outfitwear' or ch.get('wear') is not None or ch.get('pieces'):
                        raise SaveError('playas_look_on')    # on a character who has the look on, and never in one edit
                    look_held.add(it['inv'])     # 2.1.8: saved outfits only (added or taken out, nothing worn now): the
                                                 # look is held and checked (npc_dress.guard, below)
                if it['inv'] in [n for n, _ in want_playas] + [w['inv'] for w in want_looks if w['look'] is not None]:    # with a look. The wardrobe's
                    raise SaveError('playas_with_outfits')   # clothes ('garments') and the game's outfit list ('named': only its
                outfit_for.add(it['inv'])        # own label slots, neon_outfits._put_named) touch none of them: allowed
            neon_changes.append(ch)
            continue
        nv = int(round(ch['newValue']))
        if not 0 <= nv <= 2147483647:
            raise SaveError('out_of_range')
        cap = it.get('max', nv)
        if it['kind'] == 'properties' and any(not h['owned'] and not h.get('wait') for h in it.get('homes') or []):
            cap += 1                             # 2.1.2 Homes (Trial): max counts garages; one home comes on top (a save
        nv = min(nv, cap); old = it['value']     # with every garage already had its home cut off here, silently)
        if it['kind'] == 'ammo' and gunrows:
            nv = max(1, nv)                      # the game drops an ammo row of 0 (Neon Tide save.rs with_edits "Ammunition")
        repair = ch.get('repair', False)         # 2026-12-11 the bank only: its money into the boxes shops spend from, also
        if not isinstance(repair, bool) or (repair and it['kind'] != 'bank'):        # when the amount stays the same
            raise SaveError('stale_item')
        if it['kind'] in MONEY_KINDS:            # 2026-12-11 Trial: written last, on the finished save (bank)
            if nv != old or (repair and (it['stuck'] or it['wrongBoxes'])):
                want_money.append((it, nv))
            continue
        if nv == old:
            continue
        if it['kind'] == 'wardrobe':             # only adds; never takes clothes away
            if ch.get('pick'):                   # the pieces picked in the Unlocks panel (catalog indexes), exactly those
                ward_picks, ward_cat = frozenset(int(i) for i in ch['pick']), unlocks()['wardrobe'].get(str(it['inv']), [])
                # 2026-12-10: a Mud Club stall piece before Thrillbillies is refused, the whole change with it
                stall_refuse(ents, secs, it['inv'], [ward_cat[k][0] for k in ward_picks if 0 <= k < len(ward_cat)])
                add_wardrobe.append((it['inv'], ward_picks))
            elif nv > old:
                add_wardrobe.append((it['inv'], None if nv >= it['max'] else nv - old))
            continue
        if it['kind'] == 'trophyset':            # a trophy/challenge record set: only completes it, never takes progress away
            if nv > old:
                add_records.append(it['idx'])
            continue
        if it['kind'] == 'outfit':               # only adds; never takes an outfit away
            if nv > old:
                add_outfits.setdefault(it['inv'], []).append(it['idx'])
            continue
        if it['kind'] == 'gun':                  # only adds; never takes a weapon away
            if nv > old:
                add_guns.setdefault(it['inv'], []).append(it['idx'])
            continue
        if it['kind'] == 'ammotypes':
            if nv > old:
                add_ammo.append((it['inv'], None if nv >= it['max'] else nv - old))
            continue
        if it['kind'] == 'car':
            if swap and (nv <= old or len(swap) != 1):
                raise SaveError('stale_item')        # a Garage copy replaces one car at most
            if nv > old:
                if swap:
                    car_swaps[len(add_cars)] = list(swap)
                add_cars.append(it['model'])
                spot = ch.get('spot')            # 2026-12-04 Garage planner: the exact free spot it goes to (optional)
                if spot is not None and not (isinstance(spot, dict) and isinstance(spot.get('to'), str) and type(spot.get('k')) is int):
                    raise SaveError('stale_item')
                add_spot.append(spot)
            continue
        if it['kind'] == 'profile':              # 2026-12-05 Trial: written last, on the finished save (neon_profile)
            if ch['newValue'] not in (0, 1):
                raise SaveError('stale_item')
            if ch['newValue'] > it['value']:
                want_profile.append(it['inv'])
            continue
        if it['kind'] == 'tracker':              # 2026-12-05 Trial: written last, on the finished save (neon_tracker)
            if ch['newValue'] not in (0, 1):
                raise SaveError('stale_item')
            want_tracker = want_tracker or ch['newValue'] > it['value']
            continue
        if it['kind'] == 'properties':           # 2026-12-04 Trial: written last, on the finished save (neon_properties)
            ids = ch.get('ids')
            own = {g['id'] for g in it['garages'] + it['homes'] if g['owned']}
            if not isinstance(ids, list) or not ids or not all(isinstance(x, str) for x in ids)                     or any(x not in {g['id'] for g in it['garages'] + it['homes'] if not g.get('wait')} for x in ids)                     or ch['newValue'] != it['value'] + len(set(ids) - own):
                raise SaveError('stale_item')
            want_props += [x for x in ids if x not in own and x not in want_props]
            continue
        if it['kind'] == 'upgrades':             # 2026-12-04 Trial: written last, on the finished save (neon_upgrades)
            picks = ch.get('picks')
            cars = {c['key']: c for c in it['cars']}
            if not isinstance(picks, dict) or not picks or any(k not in cars or not isinstance(v, list) or not v
                                                               or any(u not in cars[k]['canAdd'] for u in v)
                                                               for k, v in picks.items())                     or ch['newValue'] != it['value'] + sum(len(set(v)) for v in picks.values()):
                raise SaveError('stale_item')
            for k, v in picks.items():
                want_upgrades.setdefault(k, [])
                want_upgrades[k] += [u for u in v if u not in want_upgrades[k]]
            continue
        if it['kind'] == 'variants':             # 2026-12-04 Trial: written last, on the finished save (neon_variants)
            if ch['newValue'] not in (0, 1):
                raise SaveError('stale_item')
            want_variants = want_variants or ch['newValue'] > it['value']
            continue
        if it['kind'] == 'goldcamo':             # 2026-12-04 Trial: written last, on the finished save (neon_goldcamo)
            if ch['newValue'] not in (0, 1):
                raise SaveError('stale_item')
            want_goldcamo = want_goldcamo or ch['newValue'] > it['value']
            continue
        if it['kind'] in EXPLORE_KINDS:          # 2026-12-10 Trial: written last, on the finished save (explore_trials)
            if ch['newValue'] not in (0, 1):
                raise SaveError('stale_item')
            if ch['newValue'] > it['value']:
                if it.get('locked'):             # WAiNK while the scan gate is closed: never forced
                    raise SaveError('explore_locked')
                want_explore.append(it['kind'])
            continue
        if it['kind'] == 'playas':               # 2026-12-10 Trial: written on the finished save, below (play_as)
            if ch['newValue'] not in (0, 1):
                raise SaveError('stale_item')
            if ch['newValue'] > it['value']:
                if it['inv'] in outfit_for:      # the same refusal, the other way round (see OUTFIT_KINDS above)
                    raise SaveError('playas_with_outfits')
                if any(w['inv'] == it['inv'] for w in want_looks):       # two looks for one character in one go
                    raise SaveError('playas_unknown')
                want_playas.append((it['inv'], it['look']))
            continue
        if it['kind'] == 'characters':           # 2026-12-11 Trial: the same place and the same rules (characters)
            body = ch.get('shape') is not None   # 1.2.6 Body sliders: with a look, or alone (look None)
            if ch['newValue'] != 1 or ch.get('now') != it['now'] or not (isinstance(ch.get('look'), str) or body and ch.get('look') is None) \
                    or body and ch.get('shapeNow') != it.get('shape'):
                raise SaveError('stale_item')    # the choice was made on a save with another look (or other sliders)
            if it['inv'] in outfit_for and ch.get('look') is not None:
                raise SaveError('playas_with_outfits')
            if any(n == it['inv'] for n, _ in want_playas):
                raise SaveError('playas_unknown')
            want_looks.append({'inv': it['inv'], 'look': ch['look'], 'clothes': ch.get('clothes', True), 'own': ch.get('own'),
                               'here': ch.get('here', True), 'rest': ch.get('rest'),        # rest: own_looks.py
                               **({'shape': ch['shape']} if body else {}),
                               **({'npc': ch.get('npc')} if ch.get('look') == 'npc' else {})})   # 2.1.3 Build from IDs (characters.py)
            continue
        if it['kind'] == 'medals':               # 2026-12-05 Trial: all 42 or nothing, on the finished save (neon_medals)
            if ch['newValue'] not in (it['value'], it['max']):
                raise SaveError('stale_item')
            # 2.1.9: a locked row (only ranges never opened are left) has nothing to write; the same Prepare's Completion
            # pick may have written it all already (app._after_completion keeps the change), so it is no refusal
            want_medals = want_medals or (ch['newValue'] > it['value'] and not it.get('locked'))
            continue
        if it['kind'] == 'fog':                  # only reveals; never covers the map again
            if nv > old:
                i_fog = _sec(ents, SEC_FOG)
                secs[i_fog], n = _reveal_map(secs[i_fog], None if nv >= it['max'] else nv - old)
                log.append({'what': 'fog', 'added': n})
            continue
        if it['kind'] == 'skill':
            i_sk = _sec(ents, SEC_SKILL)
            txt = secs[i_sk]; p = 0
            for _ in range(it['inv'] + 1):
                p = txt.index(b'"%s":' % K_SKILL_VALS.encode(), p + 1)
            span = (txt.index(b'[', p) + 1, txt.index(b']', p))
            vals = json.loads(b'[' + txt[span[0]:span[1]] + b']')
            txt = _set(txt, span, it['idx'], old, nv)
            if vals[it['idx'] + SKILL_MIRROR] == old:
                txt = _set(txt, span, it['idx'] + SKILL_MIRROR, old, nv)
            secs[i_sk] = txt; log.append({'what': 'skill', 'from': old, 'to': nv})
            if nv > old:
                char_edits.append((it, nv))      # its points / rank copies in the stats section
            continue
        if it['kind'] in CHAR_KINDS:             # health, armour, Focus meter, relationship, record, scars: raise or clean only
            if nv > old:
                char_edits.append((it, nv))
            continue
        secs[i_inv] = _set(secs[i_inv], _qty_span(secs[i_inv], it['inv']), it['idx'], old, nv)      # ammo, unnamed money
        log.append({'what': 'inventory', 'kind': it['kind'], 'from': old, 'to': nv})
    if gun_kits and add_guns:                    # a gun a gunkits pick builds is not also copied from the donor (Tier 1)
        from . import neon_weapons
        for nth, picks in gun_kits.items():
            built = {w['hash'] for w in (neon_weapons.weapon(p.get('w') if isinstance(p, dict) else p) for p in picks) if w}
            cat = _weapon_catalog(nth)
            add_guns[nth] = [k for k in add_guns.get(nth, []) if not (0 <= k < len(cat) and cat[k]['item'] in built)]
    phone_kept = list(range(len(add_phone)))    # 0.8.5e: add_phone's indexes from before drop_duplicates that stay
    if add_phone or add_cars:                    # 0.6.2 (the owner: "It should automatically remove it, like fix and continue"):
        try:                                     # a car the save already has, or one picked twice, is left out and named
            from . import neon_vehicles# in the log (the page shows the names); the rest goes on
        except ImportError:
            neon_vehicles = None
        if neon_vehicles is not None:
            kp, kg, skipped = neon_vehicles.drop_duplicates(secs[i_inv], secs[_sec(ents, SEC_VEH)], add_phone, add_cars,
                                                             neon_vehicles.phone_policy(policy)['phone_trials'])
            if skipped:
                kp, kg = set(kp), set(kg)
                phone_kept = sorted(kp)
                for start, n, sw in phone_groups:    # a car Replace takes off the phone list stays when its OWN new car is left out
                    for j, x in enumerate(sw):       # (swap[j] goes out for pick[j]; 2026-12-10: it was the last ones, the wrong car)
                        if start + j not in kp:
                            swap_phone.remove(x)
                for j, sw in car_swaps.items():      # ... and a car in a garage
                    if j not in kg:
                        for x in sw:
                            swap_out.remove(x)
                add_phone = [x for j, x in enumerate(add_phone) if j in kp]
                add_spot = [x for j, x in enumerate(add_spot) if j in kg]
                add_cars = [x for j, x in enumerate(add_cars) if j in kg]
                log.append({'what': 'cars_skipped', 'cars': [x['name'] for x in skipped], 'skipped': skipped})
    # 0.8.5e (the owner, 2026-12-09: "im switching cars also nothing is working!"): which new phone car replaces which car
    # (its index in add_phone, the old car's row guid). On a list already past the 40 rows the game keeps (PS5_ROWS_PROOF)
    # the new car takes that car's row instead of the end of the list (neon_vehicles.place_swapped)
    new_at = {j: i for i, j in enumerate(phone_kept)}
    swap_pairs = []
    for p0, pn, sw in phone_groups:
        swap_pairs += [(new_at[p0 + j], x) for j, x in enumerate(sw) if p0 + j in new_at]
    car_rows0 = [r[K_GUID] for r in _rows(_invs(secs[i_inv])[0], K_CAR_LIST)] if swap_pairs else []
    plog = None
    gone, gone_serials = set(), set()
    if add_tune and (swap_out or swap_phone):    # 2026-12-09 (a user's Prepare: "A pick is not in the editor's list"): a car
        from . import neon_vehicles# tuned (plate, rims ...) and also taken out is gone, so its tune is skipped
        try:
            out_ids = set(swap_out + swap_phone)
            st = neon_vehicles._state(secs[i_inv], secs[_sec(ents, SEC_VEH)])
            keys = st.get('row_keys') or []
            out_keys = {keys[x] for x, r in enumerate(_rows(_invs(secs[i_inv])[0], K_CAR_LIST))
                        if x < len(keys) and str(r[K_GUID]) in out_ids and keys[x]}
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            out_keys = set()                     # not read: the tunes go as they are (patch_tune checks each)
        kept = [t for t in add_tune if (neon_vehicles.tune_entry(t) or (None,))[0] not in out_keys]
        if len(kept) != len(add_tune):
            log.append({'what': 'tunes_skipped', 'reason': 'car_removed', 'cars': len(add_tune) - len(kept)})
            add_tune = kept
    # 1.2.5 review: the spots left empty are KEEP_FREE, but never more than were empty before any car went out, so a
    # Replace on a full garage (a car out, one in) still works; only cars on top of the ones replaced need the free spot
    keep_free = min(KEEP_FREE, len(_garage_spots(_invs(secs[i_inv])[0]))) if add_cars else KEEP_FREE
    if swap_out or swap_phone:                 # Replace: a car out, the picked one in (neon_vehicles.swap_out)
        from . import neon_vehicles
        if len(set(swap_out + swap_phone)) != len(swap_out + swap_phone):
            raise SaveError('stale_item')
        i_vs = _sec(ents, SEC_VEH)
        gone = {r[K_GUID] for r in _rows(_invs(secs[i_inv])[0], K_CAR_LIST) if str(r[K_GUID]) in swap_out + swap_phone}
        # 0.8.3 (car audit, Save Garage garage.py _clean_tracking, PS5-tested by NexusRisen for phone-list cars): a car
        # taken out may be the one Jason or Lucia drives or drove last. ScriptVehicleTracking names it by its serial;
        # those entries go the way the game empties them, or vehicle_active (nothing written) when it is a character's
        # only personal car, so no ghost car is left behind.
        gone_serials = {r[K_SEED] & 0xffffffff for r in _rows(_invs(secs[i_inv])[0], K_CAR_LIST)
                        if str(r[K_GUID]) in swap_out + swap_phone and r.get(K_SEED)}
        # a Garage copy needs the freed spot: out first. A phone pick goes in first while the list has room, so it can be
        # put beside the car it replaces when that is the only car out of a garage; out first only on a full list
        if swap_phone and neon_vehicles.phone_room(secs[i_inv], secs[i_vs], policy) < len(add_phone) + len(add_cars):
            swap_out, swap_phone = swap_out + swap_phone, []
        if swap_out:
            secs[i_inv], secs[i_vs], slog = neon_vehicles.swap_out(secs[i_inv], secs[i_vs], swap_out, policy)
            log.append(slog)
    if garage_moves:                             # Garage planner: after the cars taken out (their spots are free), before any car comes in
        from . import neon_vehicles
        if {str(m.get('g')) for m in garage_moves if isinstance(m, dict)} & set(swap_out + swap_phone):
            raise SaveError('stale_item')         # a car that is replaced is not also moved
        secs[i_inv], n = neon_vehicles.move_garage_cars(secs[i_inv], secs[_sec(ents, neon_vehicles.SEC_VEH)], garage_moves)
        log.append({'what': 'garage_cars_moved', 'cars': n})
    if add_tune:                                 # before any car is added: a new car's random plate sees the tuned plates
        from . import neon_vehicles
        i_vt = _sec(ents, SEC_VEH)
        secs[i_inv], secs[i_vt], tlog = neon_vehicles.patch_tune(secs[i_inv], secs[i_vt], add_tune, policy, swap_phone)   # 0.8.9: a car's part rows too
        log.append(tlog)
    if add_wardrobe or add_guns or add_ammo or add_cars or add_outfits or add_phone:
        before, used = secs[i_inv], _used_guids(_invs(secs[i_inv])) | gone   # a replaced car's guid is never reused
        worn = worn_kits(ents, secs) if add_wardrobe else {}     # 1.2.5: as scan() counted them (Save Garage 1.58.0)
        for nth, count in add_wardrobe:
            left = {}                            # 2026-12-18: what the picks left out (WORN NOW, ONE VEST ROW), said in the log
            secs[i_inv], n = _add_wardrobe(secs[i_inv], nth, count, used, worn.get(nth, frozenset()), left)
            log.append(dict({'what': 'wardrobe', 'inv': nth, 'added': n},
                            **{k: ['%08x' % (x & 0xffffffff) for x in left[w]] for k, w in (('wornLeft', 'worn'), ('vestLeft', 'vest'))
                               if left.get(w)}))
        for nth, picks in sorted(add_outfits.items()):
            secs[i_inv], n = _add_outfits(secs[i_inv], nth, picks, used)
            log.append({'what': 'outfits', 'inv': nth, 'added': n})
        for nth, picks in sorted(add_guns.items()):
            secs[i_inv], n = _add_weapons(secs[i_inv], nth, picks, used, gunrows)
            log.append({'what': 'weapons', 'inv': nth, 'added': n})
        for nth, count in add_ammo:
            secs[i_inv], n = _add_ammo_types(secs[i_inv], nth, count, used)
            log.append({'what': 'ammo_types', 'inv': nth, 'added': n})
        i_veh = _sec(ents, SEC_VEH) if add_cars or add_phone else None
        veh_before = secs[i_veh] if i_veh is not None else None
        if add_cars:
            try:
                from . import neon_vehicles# 0.4.0: one owned test for Garage copies and the phone list
            except ImportError:
                neon_vehicles = None
            if neon_vehicles:
                neon_vehicles.check_garage_picks(secs[i_inv], secs[i_veh], add_cars, add_phone)
            secs[i_inv], secs[i_veh], placed = _add_cars(secs[i_inv], secs[i_veh], add_cars, used, add_spot, keep_free)
            log.append({'what': 'cars', 'added': placed})
        recorded = sum(1 for m in add_cars if not _buildless({c['model']: c for c in unlocks()['cars']}[m]))   # stock cars: only with a catalog build
        if add_phone:                            # after the garage copies: they count toward the 40 and as owned
            from . import neon_vehicles# the policy's rule, trials and Items ceiling (fail closed)
            # 0.8.5e: on a list already past the 40 rows, cars swapped (no more in than out) keep its length (cap)
            cap = len(car_rows0) if swap_pairs and len(car_rows0) > neon_vehicles.LIMIT \
                and len(add_phone) + len(add_cars) <= len(set(swap_out + swap_phone)) else None
            if swap_phone:                       # 0.8.9: these cars go out after the add: a new car may keep the plate of one
                policy = dict(policy or {}, leaving=tuple(swap_phone))
            secs[i_inv], secs[i_veh], plog = neon_vehicles.patch_phone(secs[i_inv], secs[i_veh], add_phone, used, policy, cap)
            log.append(plog)
            recorded += plog['records']
        _verify_unlocks(before, secs[i_inv], veh_before, secs[i_veh] if i_veh is not None else None, recorded)
    if swap_phone:                               # Replace on a phone list with room: the new car is in, now the old one goes
        i_vs = _sec(ents, SEC_VEH)
        secs[i_inv], secs[i_vs], slog = neon_vehicles.swap_out(secs[i_inv], secs[i_vs], swap_phone, policy)
        log.append(slog)
    if swap_pairs and plog is not None:          # 0.8.5e: a new car past the 40th row goes into its old car's row
        keys = [v['key'] for v in plog['vehicles']]
        secs[i_inv], wlog = neon_vehicles.place_swapped(secs[i_inv], secs[_sec(ents, SEC_VEH)], car_rows0,
                                                        [(keys[j], g) for j, g in swap_pairs if j < len(keys)])
        if wlog:
            log.append(wlog)
    if gun_kits:                                 # 0.4.0, the last inventory write: its Items ceiling sees the final count
        from . import neon_weapons
        secs[i_inv], entries = neon_weapons.patch_gunkits(secs[i_inv], gun_kits, policy)
        log.extend(entries)                      # {'what':'gunkits', ..., 'trials', 'receipt'}
    if add_records:
        i_rec = _sec(ents, SEC_RECORDS)
        secs[i_rec], names = _put_records(secs[i_rec], add_records)
        log.append({'what': 'records', 'added': names})
    if neon_changes:                             # 0.4.0 (neon_outfits hook 2): before _apply_character, which reads the
        from . import neon_outfits# appearance section again; all or nothing
        pol = policy if isinstance(policy, dict) else {}
        neon_outfits.apply_changes(ents, secs, neon_changes, log, body_sets=pol.get('body_sets') is True,
                                   kinds=pol.get('preset_kinds'), items_max=pol.get('items_max_new'))
    if char_edits or add_wardrobe:
        _apply_character(ents, secs, char_edits, log, wardrobe=bool(add_wardrobe))
    _untrack_gone(ents, secs, gone_serials, log)    # 0.8.3: after every removal (and its policy check) went through
    if time_seen and len(time_seen) == len(changes):
        return _play_write(b, want_playtime) if want_playtime else (b, [])
    out = _rebuild(head, ents, secs, gaps, tail)
    if any(x.get('what') == 'collectibles' and x.get('magazines') for x in log):     # 2026-12-18 (Save Garage 1.57.0 MAGAZINE STYLES): the salon
        out, mlog = _magstyles_unlock(b, out)                  # styles of the magazine groups just completed
        log.extend(mlog)
    cheat_set = next((k for k, o in enumerate(unlocks().get('records') or []) if o.get('id') == '0x%08x' % CHEAT_SET), None)
    if cheat_set is not None and cheat_set in add_records:     # 2026-12-18 (Save Garage, challenges.apply_cheats; its PS5 test:
        import challenges, featurelib as sgfl        # a tracker done alone unlocks no cheat): the 62 cheats' unlock
        try:                                                   # states too, never the story flag (Completion > Cheats asks)
            out, clog = challenges.apply_cheats(out, {'cheats': 'all'})
            if clog:
                log.append({'what': 'cheats', 'unlocked': sum(1 for x in clog if x.get('state')), 'trial': True})
        except sgfl.FeatureError as e:                         # unlock lists its reader does not know: the record set as
            log.append({'what': 'cheats', 'unlocked': 0, 'skipped': str(e), 'trial': True})     # before, said in the log
    if look_held:                                # 2.1.8: saved outfits for a character who wears another character's look
        from . import npc_dress# (Save Garage's npcdress guard): the look as before, or nothing is written
        try:
            out, glog = npc_dress.guard(b, out, look_held)
        except npc_dress.DressError:
            raise SaveError('playas_look_on')
        log.extend(dict(x, what='look_kept') for x in glog)
    if want_tracker:                             # 2026-12-05 Trial: on the finished save; checks itself, all or nothing
        from . import neon_tracker
        from . import save_doctor
        try:
            st = neon_tracker.read(out)['state']
        except Exception:
            st = 'layout'
        if st == 'available':                    # 0.6.5: only where the save can get the unlock (not before Randy)
            try:
                out, tlog = neon_tracker.apply(out)
            except neon_tracker.TrackerError as e:
                raise SaveError('tracker_%s' % e)
            log.append({'what': 'tracker', 'changes': tlog, 'trial': True})
        try:                                     # 0.6.5: and the tracker out of every car (save_doctor.untrack_all)
            out, ulog = save_doctor.untrack_all(out)
        except save_doctor.DoctorError as e:
            raise SaveError('tracker_%s' % e)
        if ulog:
            log.append({'what': 'untrack', 'cars': [x.get('car') for x in ulog], 'changes': ulog, 'trial': True})
    if want_props:                               # 2026-12-04 Trial: on the finished save; checks itself, all or nothing
        from . import neon_properties
        try:
            out, plog = neon_properties.apply(out, want_props)
        except neon_properties.PropertyError as e:
            raise SaveError('properties_%s' % e)
        log.append({'what': 'properties', 'changes': plog, 'trial': True})
    if want_upgrades:                            # 2026-12-04 Trial: on the finished save; checks itself, all or nothing
        from . import neon_upgrades
        try:
            out, ulog = neon_upgrades.apply(out, want_upgrades)
        except neon_upgrades.UpgradeError as e:
            x = SaveError('upgrades_%s' % e)
            x.detail = getattr(e, 'detail', '')      # slot_in_use names the car
            raise x
        log.append({'what': 'upgrades', 'changes': ulog, 'trial': True})
    if want_variants:                            # 2026-12-04 Trial: on the finished save; checks itself, all or nothing
        from . import neon_variants
        try:
            out, vlog = neon_variants.apply(out)
        except neon_variants.VariantError as e:
            raise SaveError('variants_%s' % e)
        log.append({'what': 'variants', 'changes': vlog, 'trial': True})
    elif gun_kits or add_guns:                   # 0.6.9 (a Discord user: "unlock all the gun variants" did not work):
        from . import neon_variants# added variant kits stayed at unlock state 0 = hidden in game unless
        try:                                     # the separate "shown in game" fix was also ticked. Now they are shown.
            out, vlog = neon_variants.apply(out)
            if vlog:
                log.append({'what': 'variants', 'changes': vlog, 'trial': True, 'auto': True})
        except neon_variants.VariantError:       # an unknown layout: the guns are still added, only not raised
            log.append({'what': 'variants', 'changes': [], 'trial': True, 'auto': True, 'skipped': 'layout'})
    if want_goldcamo:                            # 2026-12-04 Trial: on the finished save; checks itself, all or nothing
        from . import neon_goldcamo
        try:
            out, glog = neon_goldcamo.apply(out)
        except neon_goldcamo.GoldCamoError as e:
            raise SaveError('goldcamo_%s' % e)
        log.append({'what': 'goldcamo', 'changes': glog, 'trial': True})
    if want_medals:                              # 2026-12-05 Trial: on the finished save; checks itself, all or nothing
        from . import neon_medals
        try:
            out, mlog = neon_medals.apply(out)
        except neon_medals.MedalError as e:
            raise SaveError('medals_%s' % e)
        log.append(dict(mlog, what='medals', trial=True))
    if add_wardrobe or any(c.get('src') == 'garment' for c in neon_changes) \
            or any(x.get('what') == 'named' and x.get('clothes') for x in log):      # 2026-12-11: clothes that came with a saved outfit
        from . import neon_goldcamo# 2026-12-04 Trial: clothes this patch added get unlock state 15 so the
        try:                                     # game shows them (neon_goldcamo.clothes_shown); all or nothing
            out, slog = neon_goldcamo.clothes_shown(b, out)
            named = [x for x in log if x.get('what') == 'named' and x.get('clothes')]
            if named:                            # 2026-12-11: and, as Save Garage writes it when it adds an outfit's
                out, olog = neon_goldcamo.outfits_shown(out, named)     # clothes, the outfit's pieces the character
                slog = slog + olog               # already owned at state 0 get 15 (neon_goldcamo.outfits_shown)
        except neon_goldcamo.GoldCamoError as e:
            raise SaveError('clothesshown_%s' % e)
        if slog:
            log.append({'what': 'clothesshown', 'changes': slog, 'trial': True})
    if want_profile:                             # 2026-12-05 Trial: on the finished save; checks itself, all or nothing
        from . import neon_profile
        try:
            out, plog = neon_profile.apply(out, want_profile)
        except neon_profile.ProfileError as e:
            raise SaveError('profile_%s' % e)
        log.extend(plog)
    if want_playas:                              # 2026-12-10 Trial: a character takes an NPC's look, on the finished
        from . import play_as# save (only the exploration pack comes after it, and that never touches
        try:                                     # PlayerAppearance); checks itself, all or nothing
            out, plog = play_as.apply(out, [look for _, look in want_playas])
        except play_as.PlayAsError as e:
            raise SaveError('playas_%s' % e)
        log.extend(plog)
    if want_looks:                               # 2026-12-11 Trial: another character's look on Lucia or Jason, or the own
        from . import characters# look back; checks itself, all or nothing, as play_as does
        try:
            out, plog = characters.apply(out, want_looks)
        except characters.PlayAsError as e:
            raise SaveError('playas_%s' % e)
        log.extend(plog)
    if want_explore:                             # 2026-12-10 Trial: the exploration pack, after everything else, on the
        from . import explore_trials# finished save; checks itself, all or nothing
        try:
            out, xlog = explore_trials.apply(out, want_explore)
        except explore_trials.ExploreError as e:
            raise SaveError('explore_%s' % e)
        log.append(dict(xlog, what='explore', trial=True))
    if want_money:                               # 2026-12-11 Trial: money, on the finished save: the bank's own boxes first,
        from . import bank# so shops can spend it; checks itself, all or nothing
        try:
            out, mlog = bank.write(out, info['items'], want_money)
        except bank.BankError as e:
            x = SaveError(str(e))
            x.detail = e.detail
            raise x
        log.extend(mlog)
    if want_playtime:
        out, time_log = _play_write(out, want_playtime)
        log.extend(time_log)
    if log and all(x.get('what') == 'cars_skipped' for x in log):   # 0.6.2: every pick was a car the save already has:
        e = SaveError('phone_duplicate')                            # nothing to prepare, and the names say which
        e.detail = 'Already in this save: %s. Nothing else was picked, so nothing changed.' % ', '.join(n for x in log for n in x['cars'])
        raise e
    return out, log
