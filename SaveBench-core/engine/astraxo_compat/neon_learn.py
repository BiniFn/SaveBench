# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""Learn a car by plate (0.4.0): find the record of a vehicle the game itself wrote into a save, by its licence plate,
and turn it into a build the phone list can add (engine\\neon_vehicles.py). Our own Python, written from the save
format. Read only: nothing here writes a save, a file or anything else, and no byte of the save is changed (the bytes
are copied before they are read).

The owner's way to get ANY car, police cars included:
  1. In the game, sit in the car (it does not have to be his own).
  2. Save while sitting in it, and note its licence plate.
  3. The save then holds that car's record, written by the game itself, with the plate in section 7.
find_by_plate(save, plate) finds that record; learn(save, plate) turns it into a learned build: the spec (record byte
16), the model (byte 20), the part list (section 1) and the item the car's row on the phone list must name, derived
from the model id the way Neon Tide derives it (see _item).

The record (section 0x7e56d644, list $0x74b31be3, each {key, 1, CRC-32 of the bytes, char_array}): u32 length, 0, 10,
1, u32 spec @16, u32 model @20 (joaat of the model id), u16 number @24; from byte 26 sections (u32 id, u32 length, u32
flag, the bytes), closed by FF FF FF FF, a footer word and 0. Section 1: u32 count, then the parts (the paint and every
mod are parts). Section 7: the plate, 8 bytes. A row of an inventory's vehicle table ($0x6ebbccb1) names its record by
SaveKeys: that row is the car on the player's phone list; a record no row names is a car only in the world (one the
player drove, such as a patrol car). What is fitted to a listed car (its kit, livery, trunk, registration, wear and
mod rows) hangs under its row in the inventory's main list, not in the record.
Survey of the 157 distinct decrypted saves on this PC (2026-12-01; engine\\test_neon_learn.py --all repeats it): 1,286
records, all sound; layouts 1,7 (parked, 762), 1..9 (out in the world, 523) and 1,5,7 (written by a tool, 1); section 7
always 8 bytes, flag 0; section 1 always 4 * (count + 1) bytes; 1,085 records joined to a row (all in Lucia's
inventory, one row each), 201 only in the world. The row's item is vehiclespec_<id>_base_spec_item of the model the
record's spec names in all 1,062 rows of cars (29 of them rows of the Elegy widebody, a body variant under the Elegy's
spec); the 23 aircraft rows name a borrowed car's item (21 named "Flying ...", 2 written by another tool without that
name). Against Neon Tide's builds (1,106 records of models it has one of): the spec and model are the build's in every
one; the part list is the build's exactly in 175, and a median 56% of the build's parts are in the game's record. The
game builds each car in one of several configurations (the row's SerialNumbers): where the row's configuration is the
build's (432 rows), a median 92% are. Plates repeat: one save holds the same plate on 15 records of 15 models, 90
plates are on more than one record, so a plate can name several cars. 1,005 of the 1,085 listed cars have rows fitted
under their row (24,740 in all: 432 kits, 441 liveries, 872 trunks, 100 registrations, 2,730 wear rows and 20,165
others, mods mostly; 7 of the liveries sit in another model's slot, the Carbonizzare's under an Emerus): a learned build
carries only the record, so learn() reports them (fitted, warnings) and a car added from it arrives without them.
Record keys print as 8 hex digits (%08X); 22 of the 1,286 print as 8 decimal digits (06667435), so a key given as text
is always read as hex.

Errors: a save that does not read raises money.SaveError: 'not_jsav' (not a JSAV file) or 'layout_changed' (a JSAV cut
short or damaged: its header, section index, text or JSON); learn() raises LearnError (a SaveError) when it cannot pick
one car, and ValueError for a key= it cannot read.

Ideas taken from Neon Tide 0.5.18 (GPL-3.0-or-later, Desktop\\neon-tide-0.5.18: neon-save-editor\\src and
vehicle-dump.cjs), by file and function, for NOTICE.md:
  save.rs parse_vehicles      the record walk, the plate (the last section 7 of 8 bytes and flag 0) and "listed": a row
                              of any inventory's vehicle table with the record's key in SaveKeys
  save.rs spec_hash, spec_item_hash, Save::pending   <id>_base_spec; the row's item vehiclespec_<id>_base_spec_item, or
                              for 14 models vehiclespec_<id>_base_spec; "a build knows its own" item
  save.rs police_row_item, POLICE_ITEM_SEEN, service_item   a police build's row names vehiclespec_<id>_police_spec_item
                              only for the models the game is known to take it for, else the civilian car's item
  save.rs vehicle_name, vehicles.rs VARIANTS and SERVICE   "(police)" for a service spec; a body variant is a model of
                              its own under its base model's spec, named after it
  save.rs Save::with_edits ("New vehicles")   an aircraft's row borrows a car's item; a police build takes the stock
                              build's config and preset 0; a copied vehicle brings a row for each thing fitted to it
  save.rs look_slot, TRUNK_SLOT, basic_rows   a kit or livery sits under the vehicle in slotid_vmod_<id>_base_kits or
                              _livery; the trunk, registration and wear slots
  saved_build.rs SavedBuild   a vehicle copied from a save keeps its row's item, config and preset, and the rows fitted
                              under it (what is inside its trunk excepted)
  vehicle-dump.cjs            a read-only look at the vehicles with given plates, held against the tool's builds
"""
import argparse, copy, hashlib, json, os, re, struct, sys, threading, zlib
from collections import Counter

from . import money
from .money import SaveError, joaat

CODE = money.CODE
SEC_INV, SEC_VEH = money.SEC_INV, money.SEC_VEH
K_INVS, K_INV_ID = '$0x789bdd41', '$0x3e226822'
K_TABLE = money.K_CAR_LIST                     # an inventory's vehicle table: one row per car on the phone list
K_VEH_BLOCK, K_RECS = '$0x7e56d644', '$0x74b31be3'
K_REC_KEY, K_REC_CRC, K_REC_DATA = '$0x1b60404d', '$0x5405a4f4', '$0x08ccb621'
# The vehicle-table columns read here (Neon Tide save.rs VEHICLE_COLUMNS names them); guid is the row's own GUID, the
# parent of what is fitted to the car in the inventory's main list
COLS = (('key', '$0xd65b1f97'), ('item', '$0xbe8e255c'), ('serial', '$0x851442d9'), ('preset', '$0xcba9e511'),
        ('nick1', '$0xb3d46c50'), ('nick2', '$0xa5a2cfed'), ('out', '$0x63b44f39'), ('guid', money.K_GUID))
WHO = {0xC0000002: 'Lucia', 0xC0000003: 'Jason'}        # InventoryId (money.INVENTORY_ID)
HEADER, END, PLATE_LEN = 26, 0xffffffff, 8
SEC_PARTS, SEC_PLATE = 1, 7
# The layouts: the two the game writes, and Neon Tide's build_record (1, 5, 7), which only tools write
FORMS = {(1, 7): 'parked', (1, 2, 3, 4, 5, 6, 7, 8, 9): 'world', (1, 5, 7): 'tool'}
SOURCE = 'learned from save'
ON_LIST, IN_WORLD = 'phone list', 'in the world'
SERVICE_KINDS = ('police', 'taxi', 'lifeguard')         # vehicles.rs SERVICE: the game's <id>_<kind>_spec
# save.rs POLICE_ITEM_SEEN: the models whose police spec item the game is known to take in a vehicle list (a police build
# of each, added by Neon Tide, was delivered). vehicles.json builder.police_item_seen, when present, is used instead.
POLICE_ITEM_SEEN = ('stanierg2', 'buffalo', 'bison1800')
NICK_FLYING = 85553288                                  # builds.rs NICK_FLYING: an aircraft row's first phone word
AIR_CLASSES = ('Plane', 'Helicopter')
OMITTED_PART = 0xbcd8a25f                               # save.rs OMITTED_PART: left out of every record a tool builds
# What hangs under a car's row in the main list (save.rs TRUNK_SLOT, basic_rows, look_slot)
TRUNK_SLOT, REG_SLOT = joaat('slotid_trunk'), joaat('slotid_registration')
WEAR_KINDS = ('bodywork', 'engine', 'interior', 'wheels', 'tires')
NAME_LIST = 'a name list such as the DurtyFree dumps (DurtyFree/gta-vi-data-dumps), passed as known_names'
GUESSED = 'civilian item, guessed'
CACHE_SIZE = 4                                          # parsed saves kept, by the sha256 of their bytes
_CAT = None                                             # vehicles.json once it loaded (a failed load is not kept)
_CACHE = {}
_LOCK = threading.Lock()


class LearnError(SaveError):
    """learn() could not pick one car: 'plate_ambiguous' (the plate names several different cars, or some of its records
    have a part list and some do not; .candidates lists them all, learn again with key=) or 'no_part_list' (no record
    with the plate has a section 1 that reads)."""

    def __init__(self, code, candidates=()):
        super().__init__(code)
        self.candidates = list(candidates)


# ---------------- vehicles.json (Neon Tide's models and builds) ----------------
def _base():
    base = getattr(sys, '_MEIPASS', None)               # as money.unlocks(): the frozen build keeps engine\ under _MEIPASS
    return os.path.join(base, 'engine') if base else os.path.dirname(os.path.abspath(__file__))


def _load_catalog():
    """vehicles.json read now: the catalog, or the failed one (ok False) when it is missing or does not read."""
    try:
        with open(os.path.join(_base(), 'neon', 'vehicles.json'), 'rb') as f:
            raw = f.read()
        d = json.loads(raw)
        models = [m for m in d['models'] if isinstance(m, dict) and isinstance(m.get('id'), str)
                  and isinstance(m.get('hash'), int)]
        builder = d.get('builder') if isinstance(d.get('builder'), dict) else {}
        specs, spec_builds = {}, {}

        def add(h, mid, kind):
            if isinstance(h, int) and (mid, kind) not in specs.setdefault(h & 0xffffffff, []):
                specs[h & 0xffffffff].append((mid, kind))
        for m in models:                                # base specs first: a variant is built on one
            add(joaat('%s_base_spec' % m['id']), m['id'], 'base')
        for m in models:
            for s in m.get('service') or []:
                if isinstance(s, dict) and s.get('kind') in SERVICE_KINDS:
                    add(s.get('spec'), m['id'], s['kind'])
            for kind in SERVICE_KINDS:                  # vehicle-dump.cjs names every <id>_<kind>_spec it can make
                add(joaat('%s_%s_spec' % (m['id'], kind)), m['id'], kind)
            b = m.get('build')
            if isinstance(b, dict) and b.get('spec') != joaat('%s_base_spec' % m['id']):
                add(b.get('spec'), m['id'], 'build')
            if isinstance(b, dict) and isinstance(b.get('spec'), int) and isinstance(b.get('item'), int):
                spec_builds.setdefault(b['spec'] & 0xffffffff, []).append((m['id'], b))
        seen = builder.get('police_item_seen')
        ids = [m['id'] for m in models] + [v['model_id'].lower() for v in builder.get('variants') or []
                                           if isinstance(v, dict) and isinstance(v.get('model_id'), str)]
        slot = lambda what: frozenset(joaat('slotid_vmod_%s_%s_%s' % (i, k, what))
                                      for i in ids for k in ('base',) + SERVICE_KINDS)
        return dict(ok=bool(models), version=hashlib.sha256(raw).hexdigest()[:8],
                    by_hash={m['hash'] & 0xffffffff: m for m in models}, by_id={m['id']: m for m in models},
                    variants={v['hash'] & 0xffffffff: v for v in builder.get('variants') or []
                              if isinstance(v, dict) and isinstance(v.get('hash'), int)},
                    specs=specs, spec_builds=spec_builds, kit_slots=slot('kits'), livery_slots=slot('livery'),
                    police_item_seen=tuple(x for x in seen if isinstance(x, str)) if isinstance(seen, list)
                    else POLICE_ITEM_SEEN)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return dict(ok=False, version=None, by_hash={}, by_id={}, variants={}, specs={}, spec_builds={},
                    kit_slots=frozenset(), livery_slots=frozenset(), police_item_seen=POLICE_ITEM_SEEN)


def catalog_data():
    """engine\\neon\\vehicles.json: {ok, version, by_hash, by_id, variants, specs, spec_builds, kit_slots, livery_slots,
    police_item_seen}. specs: spec hash -> [(model id, kind)], kind 'base' (<id>_base_spec), a service kind
    (<id>_<kind>_spec) or 'build' (a build's own spec that is not its base spec: ambulance2, montagne_police, riot);
    spec_builds: spec hash -> [(model id, build)] of every Neon Tide build; kit_slots and livery_slots: every model's
    slotid_vmod_<id>_<base or service kind>_kits and _livery (save.rs look_slot). Kept once it loads. Fails closed:
    when the file is missing or does not read, ok is False and every model is unknown (no id, so no item); that is not
    kept, so the next call tries again."""
    global _CAT
    with _LOCK:
        if _CAT is not None:
            return _CAT
        cat = _load_catalog()
        if cat['ok']:
            _CAT = cat
        return cat


def _name(m):
    return m.get('name') or m.get('label') or m['id']        # as neon_vehicles._name


# ---------------- hashes and keys given as text ----------------
def _readings(k):
    """The unsigned 32-bit values a hash given as k can mean, most likely first: an int (signed or not); '0x' + hex; 8
    hex digits (also when all eight are digits: '06667435' is 0x06667435, the form this module prints), then, for text
    of digits, the decimal reading. [] when it reads as none."""
    if isinstance(k, bool):
        return []
    if isinstance(k, int):
        return [k & 0xffffffff] if -0x80000000 <= k <= 0xffffffff else []
    if not isinstance(k, str):
        return []
    s = k.strip().lower()
    if re.fullmatch(r'0x[0-9a-f]{1,8}', s):
        return [int(s, 16)]
    out = [int(s, 16)] if re.fullmatch(r'[0-9a-f]{8}', s) else []
    if re.fullmatch(r'-?[0-9]{1,10}', s) and -0x80000000 <= int(s) <= 0xffffffff and int(s) & 0xffffffff not in out:
        out.append(int(s) & 0xffffffff)
    return out


def hash_of(k):
    """A hash given as an int, '0x' + hex, 8 hex digits (tried before decimal, so '06667435' is 0x06667435) or decimal
    text, as an unsigned 32-bit int; None otherwise."""
    r = _readings(k)
    return r[0] if r else None


def key_of(k):
    """A record key as find_by_plate gives it (an int) or as the CLI prints it (hex text, %08X: '06667435'; '0x' and
    fewer digits allowed), as an unsigned 32-bit int. ValueError for anything else (decimal text is never a key)."""
    if isinstance(k, int) and not isinstance(k, bool) and -0x80000000 <= k <= 0xffffffff:
        return k & 0xffffffff
    s = k.strip().lower() if isinstance(k, str) else None
    if s is not None and s.startswith('0x'):
        s = s[2:]
    if s is None or not re.fullmatch(r'[0-9a-f]{1,8}', s):
        raise ValueError('bad_key: %r is not a record key (an int, or hex as the CLI prints it, such as 06667435)' % (k,))
    return int(s, 16)


# ---------------- known_names: extra hash -> name pairs (a name list) ----------------
def known(names):
    """known_names as {hash: name}: a mapping of hashes (int, '0x' hex, 8 hex digits or decimal text) to names, or a list
    of names (each hashed here, lower case, as the game hashes ids). A key of 8 digits is read both ways, hex and
    decimal. A mapping's names are also hashed, so a name list keyed any way still names what it hashes to."""
    out = {}
    if not names:
        return out
    if isinstance(names, dict):
        for k, v in names.items():
            if isinstance(v, str) and v.strip():
                for h in _readings(k):
                    out.setdefault(h, v.strip())
                out.setdefault(joaat(v.strip().lower()), v.strip())
    else:
        for v in names:
            if isinstance(v, str) and v.strip():
                out.setdefault(joaat(v.strip().lower()), v.strip())
    return out


def load_names(path):
    """A name list file for known_names (the CLI's --names): JSON (any shape: every string in it is hashed, and an
    object's keys that read as hashes name their values) or text (every word is a name). Read only."""
    with open(path, 'rb') as f:
        raw = f.read()
    try:
        doc = json.loads(raw)
    except ValueError:
        return known(re.split(r'[\s,;]+', raw.decode('utf-8', 'replace')))
    out = {}

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                hs = _readings(k)
                if isinstance(v, str) and v.strip():
                    for h in hs:
                        out.setdefault(h, v.strip())
                if isinstance(k, str) and not hs:
                    walk(k)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and x.strip() and len(x) <= 96:
            out.setdefault(joaat(x.strip().lower()), x.strip())
    walk(doc)
    return out


def _spec_name_parts(name):
    """(id, kind) of a spec name: <id>_base_spec, <id>_<kind>_spec for a service kind, else (<name minus _spec>, 'named')."""
    n = name.lower()
    if n.endswith('_base_spec') and len(n) > 10:
        return n[:-10], 'base'
    for kind in SERVICE_KINDS:
        tail = '_%s_spec' % kind
        if n.endswith(tail) and len(n) > len(tail):
            return n[:-len(tail)], kind
    return n[:-5], 'named'


# ---------------- reading a save (read only) ----------------
def norm_plate(text):
    """The plate as compared: capitals, without spaces, NULs or other blanks anywhere in it (str or bytes in)."""
    if isinstance(text, (bytes, bytearray, memoryview)):
        text = bytes(text).decode('latin-1')
    if not isinstance(text, str):
        return ''
    return re.sub(r'[\s\x00]+', '', text).upper()


def _walk(blob):
    """The record's sections [(id, length, flag, start)] and the footer word, as Neon Tide save.rs parse_vehicles walks
    them: after the 26-byte header, each section ends before the 12-byte trailer, and FF FF FF FF sits exactly 12 bytes
    before the end; (None, None) otherwise."""
    n, at, out = len(blob), HEADER, []
    while at + 12 <= n:
        sid, ln, fl = struct.unpack_from('<III', blob, at)
        if sid == END:
            return (out, struct.unpack_from('<I', blob, at + 4)[0]) if at + 12 == n else (None, None)
        if at + 12 + ln > n - 12:
            return None, None
        out.append((sid, ln, fl, at + 12))
        at += 12 + ln
    return None, None


def _parts(blob, secs):
    """Section 1: u32 count, then the parts; None when there is none or it is not 4 * (count + 1) bytes."""
    s = next((x for x in secs if x[0] == SEC_PARTS), None)
    if s is None or s[1] < 4:
        return None
    count = struct.unpack_from('<I', blob, s[3])[0]
    if s[1] != 4 * (count + 1):
        return None
    return list(struct.unpack_from('<%dI' % count, blob, s[3] + 4))


def _plate(blob, secs):
    """The 8 plate bytes: the last section 7 of 8 bytes and flag 0 (Neon Tide save.rs parse_vehicles); None without."""
    p = [x for x in secs if x[0] == SEC_PLATE and x[1] == PLATE_LEN and x[2] == 0]
    return blob[p[-1][3]:p[-1][3] + PLATE_LEN] if p else None


def _plate_text(raw):
    """The plate as stored, for showing it: up to the first NUL, trailing spaces off (Neon Tide parse_vehicles)."""
    return raw.split(b'\0')[0].decode('latin-1').rstrip()


def _u32(v):
    return v & 0xffffffff if isinstance(v, int) and not isinstance(v, bool) else None


def _main_list(inv):
    """An inventory's main list as (children by parent GUID, guid, item, slot columns); None when it does not read."""
    main = inv.get(money.K_MAIN)
    if not isinstance(main, dict):
        return None
    g, p, it, sl = (money._data(main.get(k)) for k in (money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT))
    parents = money._data(inv.get(money.K_PARENTS))
    if not all(isinstance(x, list) for x in (g, p, it, sl, parents)) or not len(g) == len(p) == len(it) == len(sl):
        return None
    under = {}
    for j, q in enumerate(p):
        if isinstance(q, int) and not isinstance(q, bool) and 0 <= q < len(parents) and isinstance(parents[q], int):
            under.setdefault(parents[q], []).append(j)
    return under, g, it, sl


def _fitted(main, guid):
    """The main-list rows fitted under the vehicle row whose GUID is guid, in save order, as [{item, slot}]: its children,
    theirs, and so on, but not what is inside a trunk (Neon Tide saved_build.rs SavedBuild)."""
    under, g, it, sl = main
    found, todo, seen = [], [guid], {guid}
    while todo:
        for j in under.get(todo.pop(), ()):
            if not isinstance(g[j], int) or g[j] in seen:
                continue
            seen.add(g[j])
            found.append((j, _u32(it[j]), _u32(sl[j])))
            if _u32(sl[j]) != TRUNK_SLOT:
                todo.append(g[j])
    return [{'item': item, 'slot': slot} for _, item, slot in sorted(found)]


def _rows(invs):
    """{record key: [rows that name it]} over every inventory's vehicle table (Neon Tide parse_vehicles reads them all),
    and the set of every row's item. A table whose key and item columns differ in length is left out, as Neon Tide does.
    Each row: inv, who, row, item, serial, preset, nick1, nick2, out, flying, guid and fitted (the main-list rows under
    it, None when the main list does not read)."""
    by_key, items = {}, set()
    for i, inv in enumerate(invs):
        t = inv.get(K_TABLE) if isinstance(inv, dict) else None
        if not isinstance(t, dict):
            continue
        col = {name: money._data(t.get(k)) for name, k in COLS}
        col = {name: v if isinstance(v, list) else [] for name, v in col.items()}
        n = len(col['key'])
        if len(col['item']) != n:
            continue
        who = WHO.get((inv.get(K_INV_ID) or 0) & 0xffffffff if isinstance(inv.get(K_INV_ID), int) else 0)
        main = None
        for r in range(n):
            item = col['item'][r]
            if _u32(item) is not None:
                items.add(_u32(item))
            k = col['key'][r]
            if not isinstance(k, int) or isinstance(k, bool) or not k & 0xffffffff:
                continue
            cell = lambda name: col[name][r] if r < len(col[name]) else None
            if main is None:
                main = _main_list(inv) or False
            guid = cell('guid') if isinstance(cell('guid'), int) and not isinstance(cell('guid'), bool) else None
            row = {'inv': i, 'who': who, 'row': r, 'item': _u32(item), 'serial': _u32(cell('serial')),
                   'preset': _u32(cell('preset')), 'nick1': _u32(cell('nick1')), 'nick2': _u32(cell('nick2')),
                   'out': cell('out') if isinstance(cell('out'), bool) else None, 'guid': guid,
                   'fitted': _fitted(main, guid) if main and guid is not None else None}
            row['flying'] = row['nick1'] == NICK_FLYING
            by_key.setdefault(k & 0xffffffff, []).append(row)
    return by_key, items


def _read(b):
    """Every vehicle record of save b (bytes), with the rows that name it: {'records': [...], 'items': set}. A JSAV whose
    header, section index, text or JSON does not read raises SaveError('layout_changed'), never another error."""
    try:
        ents, secs, _, _, _ = money._load(b)             # SaveError not_jsav / layout_changed
    except (struct.error, IndexError, ValueError, OverflowError):
        raise SaveError('layout_changed') from None      # a JSAV cut short or damaged in its header or index
    try:
        veh = json.loads(secs[money._sec(ents, SEC_VEH)])
        inv_doc = json.loads(secs[money._sec(ents, SEC_INV)])
    except (ValueError, RecursionError):                 # UnicodeDecodeError and JSONDecodeError are ValueErrors
        raise SaveError('layout_changed') from None
    try:
        recs = veh[CODE][K_VEH_BLOCK][K_RECS]
        invs = inv_doc[CODE]['$0xd3f59a5e'][K_INVS]
    except (KeyError, TypeError, IndexError):
        raise SaveError('layout_changed') from None
    if not isinstance(recs, list):
        raise SaveError('layout_changed')
    by_key, items = _rows(invs if isinstance(invs, list) else [])
    out = []
    for j, r in enumerate(recs):
        rec = {'index': j, 'key': None, 'sound': False, 'length': None, 'model_hash': None, 'spec_hash': None,
               'number': None, 'layout': None, 'form': None, 'sections': None, 'footer': None, 'parts': None,
               'plate': None, 'plate_raw': None, 'plate_key': '', 'on_list': False, 'where': IN_WORLD, 'rows': []}
        out.append(rec)
        d = r.get(K_REC_DATA) if isinstance(r, dict) else None
        vals = d.get('$data') if isinstance(d, dict) else None
        key, crc = (r.get(K_REC_KEY), r.get(K_REC_CRC)) if isinstance(r, dict) else (None, None)
        if not isinstance(vals, list) or not all(isinstance(x, int) and 0 <= x <= 255 for x in vals) \
                or not isinstance(key, int) or not isinstance(crc, int):
            continue
        blob = bytes(vals)
        rec['key'], rec['length'] = key & 0xffffffff, len(blob)
        rows = by_key.get(rec['key'], [])
        rec.update(on_list=bool(rows), where=ON_LIST if rows else IN_WORLD, rows=rows)
        if len(blob) < 64 or struct.unpack_from('<I', blob, 0)[0] != len(blob) or zlib.crc32(blob) != crc & 0xffffffff:
            continue                                     # not sound: its plate and parts are not read (parse_vehicles)
        rec.update(sound=True, spec_hash=struct.unpack_from('<I', blob, 16)[0],
                   model_hash=struct.unpack_from('<I', blob, 20)[0], number=struct.unpack_from('<H', blob, 24)[0])
        secs_, footer = _walk(blob)
        if secs_ is None:
            continue
        layout = [s[0] for s in secs_]
        raw = _plate(blob, secs_)
        rec.update(layout=layout, form=FORMS.get(tuple(layout), 'other'), footer=footer,
                   sections=[{'id': s[0], 'length': s[1], 'flag': s[2]} for s in secs_], parts=_parts(blob, secs_))
        if raw is not None:
            rec.update(plate=_plate_text(raw), plate_raw=raw.hex(), plate_key=norm_plate(raw))
    return {'records': out, 'items': items}


def _parsed(save_bytes):
    """_read of a private copy of the bytes, kept for the next call with the same bytes (by sha256). Callers never hand
    out its lists: every result is a copy."""
    if not isinstance(save_bytes, (bytes, bytearray, memoryview)):
        raise TypeError('save_bytes must be bytes')
    b = bytes(save_bytes)                                # a copy: the caller's buffer is never touched
    h = hashlib.sha256(b).digest()
    with _LOCK:
        hit = _CACHE.get(h)
    if hit is None:
        hit = _read(b)
        with _LOCK:
            while len(_CACHE) >= CACHE_SIZE:
                _CACHE.pop(next(iter(_CACHE)))
            _CACHE[h] = hit
    return hit


# ---------------- what a record is ----------------
def _identify(model, spec, names, cat):
    """{model_id, named_by, label, m, spec, spec_id, kind, spec_name, cls}: the record's model (vehicles.json, its
    variants, or a name known_names gives that hashes to it) and the model and kind the spec names, the record's own
    model first, else a base spec (a body variant is built on one)."""
    m = cat['by_hash'].get(model)
    v = cat['variants'].get(model)
    out = {'model_id': None, 'named_by': None, 'label': None, 'm': m, 'spec': spec, 'spec_id': None, 'kind': None,
           'spec_name': None, 'cls': None}
    if m is not None:
        out.update(model_id=m['id'], named_by='vehicles.json')
    elif v is not None and isinstance(v.get('model_id'), str) and joaat(v['model_id'].lower()) == model:
        out.update(model_id=v['model_id'].lower(), named_by='vehicles.json variants')
    elif model in names:
        n = names[model]
        if joaat(n.lower()) == model:
            out.update(model_id=n.lower(), named_by='known_names')
        else:
            out['label'] = n                             # a name that does not hash to the model: shown, never an id
    cands = list(cat['specs'].get(spec, []))
    n = names.get(spec)
    if n is not None and joaat(n.lower()) == spec and n.lower().endswith('_spec'):
        c = _spec_name_parts(n)
        if c not in cands:
            cands.append(c)
    mid = out['model_id']
    if mid is not None:                                  # a model vehicles.json does not list: its own spec names
        for kind in ('base',) + SERVICE_KINDS:
            if spec == joaat('%s_%s_spec' % (mid, kind)) and (mid, kind) not in cands:
                cands.append((mid, kind))
    own = [c for c in cands if c[0] == mid]
    pick = own[0] if own else next((c for c in cands if c[1] == 'base'), cands[0] if cands else None)
    if pick is not None:
        out.update(spec_id=pick[0], kind=pick[1], spec_name=_spec_label(pick, cat))
    base = cat['by_id'].get(out['spec_id']) if out['spec_id'] else None
    out['cls'] = (m or base or {}).get('class')
    return out


def _spec_label(c, cat):
    """The spec's name: <id>_base_spec, <id>_<kind>_spec, a build's own (vehicles.json spec_name) or a known_names one."""
    mid, kind = c
    if kind == 'base':
        return '%s_base_spec' % mid
    if kind in SERVICE_KINDS:
        return '%s_%s_spec' % (mid, kind)
    if kind == 'named':
        return '%s_spec' % mid
    b = (cat['by_id'].get(mid) or {}).get('build')
    return b.get('spec_name') if isinstance(b, dict) else None


def _display(ident, model, cat):
    """The name a car goes by (Neon Tide save.rs vehicle_name): its model's name, "(police)" (or the service kind) for a
    service spec of its own model, a body variant after its base model, else 'Unknown vehicle XXXXXXXX'."""
    m, mid, sid, kind = ident['m'], ident['model_id'], ident['spec_id'], ident['kind']
    base = cat['by_id'].get(sid) if sid else None
    if m is not None:
        own = (m.get('build') or {}).get('spec') == ident['spec']
        return '%s (%s)' % (_name(m), kind) if kind in SERVICE_KINDS and sid == mid and not own else _name(m)
    if base is not None and sid != mid:
        v = cat['variants'].get(model) or {}
        return '%s (%s)' % (_name(base), v.get('suffix') or (mid if mid else 'variant'))
    if mid:
        return mid
    return ident['label'] or 'Unknown vehicle %08X' % (model or 0)


def _describe(rec, names, cat):
    """A record as find_by_plate gives it (a copy: nothing in it is shared with the parse cache): the record's own
    values plus model_id, name, class, spec_id, spec_kind."""
    out = {k: copy.deepcopy(v) for k, v in rec.items() if k != 'plate_key'}
    if not rec['sound']:
        out.update(model_id=None, name=None, cls=None, spec_id=None, spec_name=None, spec_kind=None)
        return out
    ident = _identify(rec['model_hash'], rec['spec_hash'], names, cat)
    out.update(model_id=ident['model_id'], name=_display(ident, rec['model_hash'], cat), cls=ident['cls'],
               spec_id=ident['spec_id'], spec_name=ident['spec_name'], spec_kind=ident['kind'])
    return out


def records(save_bytes, known_names=None):
    """Every vehicle record of the save, in save order: {index, key, sound, length, model_hash, spec_hash, number,
    layout, form, sections, footer, parts, plate, plate_raw, on_list, where, rows, model_id, name, cls, spec_id,
    spec_kind}. A record that is not sound (length word or CRC wrong) has only index, key and its rows. Read only."""
    cat = catalog_data()
    names = known(known_names)
    return [_describe(r, names, cat) for r in _parsed(save_bytes)['records']]


def find_by_plate(save_bytes, plate, known_names=None):
    """The vehicle records whose plate is `plate`, compared in capitals without spaces or NULs, in save order; [] when no
    record has it (or the plate is blank). Each: key (the record key), model_hash, spec_hash, layout (the section ids,
    [1, 7] parked, [1..9] out in the world), form ('parked', 'world', 'tool' or 'other'), parts (section 1), plate (as
    stored), plate_raw (its 8 bytes in hex), on_list (a vehicle-table row names it by SaveKeys: the car is on the phone
    list) and where ('phone list' or 'in the world'), rows (the rows that name it: inv, who, row, item, serial, preset,
    nick1, nick2, out, flying, guid, fitted), model_id and name (when the model hash is joaat of a vehicles.json model id;
    a body variant by its base model; known_names may name others), cls, spec_id and spec_kind (the model and kind the
    spec names), index, number (bytes 24-25), footer, sections. Read only: save_bytes is never changed, and the results
    are copies (changing one changes nothing else)."""
    want = norm_plate(plate)
    if not want:
        return []
    cat = catalog_data()
    names = known(known_names)
    return [_describe(r, names, cat) for r in _parsed(save_bytes)['records'] if r['sound'] and r['plate_key'] == want]


# ---------------- the learned build ----------------
def _derived(sid, items):
    """The item a row names for <sid>_base_spec (Neon Tide save.rs spec_item_hash): vehiclespec_<sid>_base_spec_item.
    Save::pending knows 14 models whose item is vehiclespec_<sid>_base_spec instead (5 of them have builds here: apc,
    duster2, jet2, ridgway, wymankitcar); when the save's own rows name that spelling and never the usual one, the save
    decides."""
    usual, short = joaat('vehiclespec_%s_base_spec_item' % sid), joaat('vehiclespec_%s_base_spec' % sid)
    if usual not in items and short in items:
        return short, 'seen in this save'
    return usual, 'derived'


def _spec_build(cat, spec):
    """(model id, build) of the first Neon Tide build whose spec is this one, or None."""
    return (cat['spec_builds'].get(spec) or [None])[0]


def _item(ident, spec, items, cat):
    """(item hash or None, rule): the item the car's row on the phone list names, as Neon Tide derives it.
      'build'              the record's model has a Neon Tide build with this very spec: a build knows its own item
                           (builds.rs Build.item; the 5 models without _item, and the police-built ambulance2,
                           montagne_police and riot, whose items are their police spec's)
      'derived'            vehiclespec_<id>_base_spec_item of the model the spec names (save.rs spec_item_hash); a body
                           variant's row names its base model's (the game writes the Elegy widebody's that way)
      'seen in this save'  the save's rows name vehiclespec_<id>_base_spec (the 14 models of Save::pending)
      'police item seen'   a police spec of a model in POLICE_ITEM_SEEN: vehiclespec_<id>_police_spec_item
      'civilian item'      any other service spec of a model with a stock build: that build's item, the civilian car's,
                           which the game is known to take (save.rs police_row_item: the phone lists the car under the
                           civilian name and the record decides what is delivered)
      'build of this spec' a service spec of a model without a stock build when another model's Neon Tide build has
                           this very spec (montagne_police_spec: the montagne_police build's item)
      'civilian item, guessed'  any other service spec of a model without a stock build (airgator, blast, coastguard,
                           coquette4, dinghy, lurepredator, rhode and skivvy police, minivan taxi): Neon Tide has no rule
                           for it (police_row_item needs a stock build), so vehiclespec_<id>_base_spec_item is only a
                           guess, and the learned build's needs say so
    (None, None) when the record names no model this module knows."""
    m, sid, kind = ident['m'], ident['spec_id'], ident['kind']
    if ident['model_id'] is None or sid is None:         # the id is unknown: no item (a name list names it)
        return None, None
    b = (m or {}).get('build')
    if isinstance(b, dict) and b.get('spec') == spec and isinstance(b.get('item'), int):
        return b['item'], 'build'
    sm = cat['by_id'].get(sid)
    sb = (sm or {}).get('build')
    if kind in ('base', 'build'):
        if isinstance(sb, dict) and sb.get('spec') == spec and isinstance(sb.get('item'), int):
            return sb['item'], 'build'
        return _derived(sid, items) if kind == 'base' else (None, None)
    if kind == 'named':                                  # a spec only known_names names: the game's pattern
        return joaat('vehiclespec_%s_spec_item' % sid), 'derived'
    if kind == 'police' and sid in cat['police_item_seen']:
        return joaat('vehiclespec_%s_police_spec_item' % sid), 'police item seen'
    if isinstance(sb, dict) and isinstance(sb.get('item'), int):
        return sb['item'], 'civilian item'
    shared = _spec_build(cat, spec)
    if shared is not None:
        return shared[1]['item'], 'build of this spec'
    return _derived(sid, items)[0], GUESSED


def _neon(m, spec, parts):
    """The record held against Neon Tide's build of its model (vehicle-dump.cjs): its police build when the record has
    that spec, else its stock or shared-car build. None when Neon Tide has no build of the model."""
    if not m or parts is None:
        return None
    pb, b = m.get('police_build'), m.get('build')
    if isinstance(pb, dict) and pb.get('spec') == spec and isinstance(pb.get('parts'), list):
        kind, ref = 'police build', pb
    elif isinstance(b, dict) and isinstance(b.get('parts'), list):
        kind, ref = ('shared car' if b.get('donor') else 'stock build'), b
    else:
        return None
    bp = ref['parts']
    mine, theirs = set(parts), set(bp)
    match = ('exact' if parts == bp else 'same parts, other order' if Counter(parts) == Counter(bp)
             else 'build parts all present' if theirs <= mine else 'differs')
    return {'build': kind, 'spec_hash': ref.get('spec'), 'same_spec': ref.get('spec') == spec, 'model_hash': m['hash'],
            'match': match, 'parts': len(bp), 'common': len(mine & theirs), 'only_save': len(mine - theirs),
            'only_build': len(theirs - mine), 'sure': bool(isinstance(b, dict) and b.get('sure')),
            'item': b.get('item') if isinstance(b, dict) else None}


def _same_model_serial(recs, rec):
    """The SerialNumbers value of another listed car of the same model and spec in this save, or None."""
    for r in recs:
        if r is not rec and r['sound'] and r['model_hash'] == rec['model_hash'] and r['spec_hash'] == rec['spec_hash']:
            for row in r['rows']:
                if row['serial'] is not None:
                    return row['serial']
    return None


def _fitted_summary(row, ident, cat):
    """What is fitted under the car's row on the phone list (Neon Tide saved_build.rs: every main-list row under the
    vehicle's row, not what is inside its trunk): rows (how many), kits and liveries (their items: the rows in a
    slotid_vmod_<spec>_kits or _livery slot, save.rs look_slot; the car's own, or another model's, as the game names
    some shared slots: the Emerus's livery can sit in the Carbonizzare's), trunks (slotid_trunk), registrations
    (slotid_registration), wear (slotid_vmod_<spec>_wear_<kind>) and other (mods and the rest). A car only in the world
    has no row, so nothing fitted; read is False when the inventory's main list does not read."""
    out = {'rows': 0, 'kits': [], 'liveries': [], 'trunks': 0, 'registrations': 0, 'wear': 0, 'other': 0, 'read': True}
    if row is None:
        return out
    if row.get('fitted') is None:
        out['read'] = False
        return out
    pre = set()
    if (ident['spec_name'] or '').endswith('_spec'):
        pre.add('slotid_vmod_%s_' % ident['spec_name'][:-5])
    if ident['model_id']:
        pre.add('slotid_vmod_%s_base_' % ident['model_id'])
    kits = {joaat(p + 'kits') for p in pre} | cat['kit_slots']
    livs = {joaat(p + 'livery') for p in pre} | cat['livery_slots']
    wear = {joaat(p + 'wear_' + k) for p in pre for k in WEAR_KINDS}
    for f in row['fitted']:
        s = f['slot']
        if s in kits:
            out['kits'].append(f['item'])
        elif s in livs:
            out['liveries'].append(f['item'])
        elif s == TRUNK_SLOT:
            out['trunks'] += 1
        elif s == REG_SLOT:
            out['registrations'] += 1
        elif s in wear:
            out['wear'] += 1
        else:
            out['other'] += 1
    out['rows'] = len(row['fitted'])
    return out


def _fitted_warning(f):
    if not f['read']:
        return ('the main list of the car\'s inventory does not read, so what is fitted under its row (kit, livery, '
                'trunk and the rest) is unknown; a learned build carries only the record')
    if not f['rows']:
        return None
    what = ['kit %s' % ', '.join('%08X' % x for x in f['kits'])] if f['kits'] else []
    what += ['livery %s' % ', '.join('%08X' % x for x in f['liveries'])] if f['liveries'] else []
    what += ['%d %s' % (f[k], label) for k, label in (('trunks', 'trunk'), ('registrations', 'registration'),
                                                     ('wear', 'wear'), ('other', 'other')) if f[k]]
    return ('the car on the phone list has %d row%s fitted under its row (%s): a learned build carries only the record, '
            'so a car added from it arrives without them' % (f['rows'], '' if f['rows'] == 1 else 's', ', '.join(what)))


def _learned(rec, names, parsed, cat):
    """The learned build of one sound record of parsed['records'] whose part list reads: see learn()."""
    ident = _identify(rec['model_hash'], rec['spec_hash'], names, cat)
    m, kind = ident['m'], ident['kind']
    item, rule = _item(ident, rec['spec_hash'], parsed['items'], cat)
    b = (m or {}).get('build') if isinstance((m or {}).get('build'), dict) else None
    sm = cat['by_id'].get(ident['spec_id']) if ident['spec_id'] else None
    shared = _spec_build(cat, rec['spec_hash'])
    cls = ident['cls']
    air = bool(b.get('air')) if b else cls in AIR_CLASSES
    row = next((r for r in rec['rows'] if r['serial'] is not None), None)
    # SerialNumbers (config) and OriginalPresets (preset) for the row neon_vehicles writes: the game's own values when the
    # car is on the list (saved_build.rs SavedBuild keeps its row's; Neon Tide's own aircraft rows carry the aircraft's
    # config under the borrowed item), else Neon Tide's build of the model, of the model its spec names or with this very
    # spec (with_edits: a police build takes the stock config and preset 0), else another listed car of the same model
    # and spec in this save
    sb = b or ((sm or {}).get('build') if isinstance((sm or {}).get('build'), dict) else None) \
        or (shared[1] if shared else None)
    if row is not None:
        config, preset, config_from = row['serial'], row['preset'] or 0, 'row'
    elif sb is not None and isinstance(sb.get('config'), int):
        same = sb.get('spec') == rec['spec_hash']
        config, preset, config_from = sb['config'], (sb.get('preset') or 0) if same else 0, 'neon tide build'
    else:
        config = _same_model_serial(parsed['records'], rec)
        preset, config_from = 0, 'another car of this model in this save' if config is not None else None
    flags = ['learned']
    if air:
        flags.append('aircraft')
    if kind == 'police' or bool(m and (m.get('police_built') or m.get('class') == 'Police')) \
            or (ident['spec_name'] or '').endswith('_police_spec'):
        flags.append('police')
    if cls == 'Boat':
        flags.append('boat')
    needs = []
    if not cat['ok']:
        needs.append('vehicles.json did not load (engine\\neon\\vehicles.json is missing or does not read), so the '
                     'model, its build and its item cannot be checked: learn the car again once it loads')
    elif ident['model_id'] is None:
        hint = ''
        if ident['spec_id'] is not None:
            alt = _item(dict(ident, model_id=ident['spec_id']), rec['spec_hash'], parsed['items'], cat)[0]
            hint = ('; its spec is %s, so the row would name %08X (as the game names a body variant\'s row)'
                    % (ident.get('spec_name') or ident['spec_id'], alt)) if alt is not None else ''
        needs.append('the model %08X is not in vehicles.json: %s names it%s' % (rec['model_hash'], NAME_LIST, hint))
    elif ident['spec_id'] is None:
        needs.append('the spec %08X names no model this module knows: %s with the spec name (<id>_base_spec) names it'
                     % (rec['spec_hash'], NAME_LIST))
    if rule == GUESSED:
        needs.append('the row item %08X (vehiclespec_%s_base_spec_item, the civilian car\'s) is a guess: Neon Tide has no '
                     'rule for the item of %s on a model without a stock build (police_row_item needs one), and no build '
                     'has this spec; it is untried in the game' % (item, ident['spec_id'], ident['spec_name']))
    if config is None:
        needs.append('a SerialNumbers value: the car is not on the phone list, Neon Tide has no build of its model and no '
                     'other car of the model is listed in this save (learn it from a save where one is)')
    fitted = _fitted_summary(row or (rec['rows'][0] if rec['rows'] else None), ident, cat)
    warning = _fitted_warning(fitted)
    seen = rec['rows'][0]['item'] if rec['rows'] else None
    return {'model_id': ident['model_id'], 'model_hash': rec['model_hash'], 'spec_hash': rec['spec_hash'],
            'parts': list(rec['parts']), 'item_hash': item, 'source': SOURCE, 'plate': rec['plate'],
            'layout': list(rec['layout']),
            'name': _display(ident, rec['model_hash'], cat), 'class': cls, 'key': rec['key'], 'where': rec['where'],
            'form': rec['form'], 'spec_id': ident['spec_id'], 'spec_name': ident.get('spec_name'), 'spec_kind': kind,
            'named_by': ident['named_by'], 'item_rule': rule,
            'item_seen': seen, 'air': air, 'config': config, 'config_from': config_from, 'preset': preset,
            'flags': flags, 'needs': needs, 'fitted': fitted, 'warnings': [warning] if warning else [],
            'neon': _neon(m, rec['spec_hash'], rec['parts']), 'omitted_part': OMITTED_PART in rec['parts']}


def _candidate(rec, names, cat):
    """One car a plate names, as a plate_ambiguous or no_part_list error lists it: enough to tell two cars of one model
    apart (part_count, number, the row, its serial, form and where), and readable (whether its part list reads)."""
    x = _describe(rec, names, cat)
    row = next((r for r in rec['rows'] if r['serial'] is not None), rec['rows'][0] if rec['rows'] else None)
    return {'key': x['key'], 'index': x['index'], 'model_id': x['model_id'], 'name': x['name'],
            'model_hash': x['model_hash'], 'spec_hash': x['spec_hash'], 'where': x['where'], 'form': x['form'],
            'layout': x['layout'], 'plate': x['plate'], 'readable': x['parts'] is not None,
            'part_count': len(x['parts']) if x['parts'] is not None else None, 'number': x['number'],
            'row': row['row'] if row else None, 'serial': row['serial'] if row else None, 'who': row['who'] if row else None}


def learn(save_bytes, plate, known_names=None, key=None):
    """The learned build of the car with this plate, or None when no record has it (or none with this key):
    {model_id (None when unknown), model_hash, spec_hash, parts, item_hash (None when the id is unknown), source:
    'learned from save', plate, layout} and, for neon_vehicles and the page: name, class, key, where ('phone list' or
    'in the world'), form, spec_id, spec_name, spec_kind, named_by, item_rule (see _item), item_seen (the item the car's
    own row names, when it is on the list), air (its row must borrow a car's item, as neon_vehicles does for an
    aircraft), config and config_from, preset (the row's SerialNumbers and OriginalPresets), flags ('learned' and
    'aircraft', 'police', 'boat'), needs (what is missing before it can be added: an unknown model needs a name list such
    as the DurtyFree dumps; a guessed item, a missing config or a vehicles.json that did not load also block it), fitted
    and warnings (what is fitted under a listed car's row: a learned build arrives without it), neon (the record held
    against Neon Tide's build of the model), omitted_part, matches and keys.
    known_names maps extra hashes to names (or lists names); a name is the model's id only when joaat(name) is the hash.
    key: the record key, an int as find_by_plate gives it or hex as the CLI prints it (06667435, 0x optional); ValueError
    for a key that does not read. A plate that names several different cars, or whose records do not all have a part
    list, raises LearnError('plate_ambiguous') with .candidates (all of them; learn again with key=); no part list at all
    raises LearnError('no_part_list'). Several records of one build give that build (the first in save order, with
    'matches' and 'keys'). Read only."""
    want = norm_plate(plate)
    k = key_of(key) if key is not None else None
    if not want:
        return None
    cat = catalog_data()
    names = known(known_names)
    parsed = _parsed(save_bytes)
    hits = [r for r in parsed['records'] if r['sound'] and r['plate_key'] == want and (k is None or r['key'] == k)]
    if not hits:
        return None
    readable = [r for r in hits if r['parts'] is not None and r['layout'] is not None]
    if len(readable) < len(hits):
        raise LearnError('plate_ambiguous' if readable else 'no_part_list', [_candidate(r, names, cat) for r in hits])
    builds = [_learned(r, names, parsed, cat) for r in hits]
    if len({(x['model_hash'], x['spec_hash'], tuple(x['parts'])) for x in builds}) > 1:
        raise LearnError('plate_ambiguous', [_candidate(r, names, cat) for r in hits])
    out = builds[0]
    out['matches'] = len(builds)
    out['keys'] = [x['key'] for x in builds]
    return out


# ---------------- the command line: python engine\neon_learn.py <save file> <plate> ----------------
def _h(v):
    return '%08X' % v if isinstance(v, int) else '-'


def _record_lines(n, r):
    out = ['[%d] key %s  %s%s' % (n, _h(r['key']), r['name'] or '?', ' (%s)' % r['model_id'] if r.get('model_id') else '')]
    out.append('    model %s  spec %s%s  layout %s (%s)  number %s' % (
        _h(r['model_hash']), _h(r['spec_hash']), ' = %s' % r['spec_name'] if r.get('spec_name') else
        ' (%s %s)' % (r['spec_id'], r['spec_kind']) if r.get('spec_id') else '', ','.join(map(str, r['layout'] or [])),
        r['form'], r['number'] if r['number'] is not None else '-'))
    if r['rows']:
        for row in r['rows']:
            out.append('    on the phone list: %s vehicle table, row %d, item %s, config %s%s' % (
                ("%s's" % row['who']) if row['who'] else 'inventory %d' % row['inv'], row['row'], _h(row['item']),
                _h(row['serial']), ', "Flying ..." (borrowed item)' if row['flying'] else ''))
    else:
        out.append('    not on the phone list: only in the world')
    out.append('    plate "%s"  parts %s' % (r['plate'], len(r['parts']) if r['parts'] is not None else 'unreadable'))
    return out


def main(argv=None):
    """The CLI. Prints only the save file's own name, never its folder (folder names can hold a PS5 user's name), and
    never a traceback for a file that does not read: exit 2."""
    try:
        sys.stdout.reconfigure(errors='replace')
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(prog='neon_learn.py', description='Learn a car by plate: read the vehicle record a '
                                 'decrypted GTA VI save (JSAV) holds for a licence plate. Read only.')
    ap.add_argument('save', help='a decrypted save (memory.dat or SARC000N)')
    ap.add_argument('plate', nargs='?', help='the licence plate (capitals, spaces and NULs do not matter)')
    ap.add_argument('--key', help='the record key as printed here (8 hex digits), when the plate names several cars')
    ap.add_argument('--names', help='a name list (JSON or text) for models vehicles.json does not know')
    ap.add_argument('--list', action='store_true', help='list every vehicle record of the save with its plate')
    ap.add_argument('--json', action='store_true', help='print the result as JSON')
    a = ap.parse_args(argv)
    fname = os.path.basename(a.save)
    k = None
    if a.key is not None:
        try:
            k = key_of(a.key)
        except ValueError:
            print('--key %s is not a record key: give it as this tool prints it, 8 hex digits such as 06667435 (0x is '
                  'optional).' % a.key)
            return 2
    try:
        with open(a.save, 'rb') as f:
            b = f.read()
    except OSError as e:
        print('Cannot read %s: %s' % (fname, e.strerror or 'error'))
        return 2
    try:
        names = load_names(a.names) if a.names else {}
    except Exception as e:                               # never a traceback, never the folder
        print('Cannot read the name list %s: %s' % (os.path.basename(a.names), getattr(e, 'strerror', None)
                                                    or type(e).__name__))
        return 2
    try:
        recs = records(b, names)
    except Exception as e:                               # SaveError, or anything a damaged file raises: exit 2
        print('%s is not a decrypted save this module reads (%s).' % (fname, e if isinstance(e, SaveError)
                                                                      else type(e).__name__))
        return 2
    if a.list or not a.plate:
        if a.json:
            print(json.dumps({'file': fname, 'records': [{k_: r[k_] for k_ in ('index', 'key', 'plate', 'model_id',
                              'name', 'model_hash', 'spec_hash', 'layout', 'form', 'where')} for r in recs]}, indent=1))
        else:
            print('%s: %d vehicle records' % (fname, len(recs)))
            for r in recs:
                print('  %3d  %-8s  %-34s %-12s %s' % (r['index'], r['plate'] if r['plate'] is not None else '(none)',
                                                    (r['name'] or 'unreadable record')[:34], r['form'] or '-', r['where']))
        return 0 if recs or a.list else 1
    hits = find_by_plate(b, a.plate, names)
    if k is not None:
        keyed = [r for r in hits if r['key'] == k]
        if hits and not keyed:
            print('%s: the plate "%s" is on %d record%s, none with the key %08X (keys: %s).' % (
                fname, a.plate, len(hits), '' if len(hits) == 1 else 's', k, ', '.join(_h(r['key']) for r in hits)))
            return 1
        hits = keyed
    learned = []
    for r in hits:
        try:
            learned.append(learn(b, a.plate, names, key=r['key']))
        except LearnError as e:
            learned.append({'error': str(e), 'key': r['key']})
    if a.json:
        print(json.dumps({'file': fname, 'plate': a.plate, 'records': len(recs), 'matches': hits, 'learned': learned},
                         indent=1))
        return 0 if hits else 1
    if not hits:
        print('No vehicle record in %s has the plate "%s" (%d records; --list shows them all).'
              % (fname, a.plate, len(recs)))
        return 1
    print('%s: %d vehicle records; plate "%s": %d record%s%s' % (
        fname, len(recs), a.plate, len(hits), '' if len(hits) == 1 else 's',
        '' if len(hits) == 1 else ' (the plate names several cars: --key picks one)'))
    for n, (r, x) in enumerate(zip(hits, learned), 1):
        print()
        for line in _record_lines(n, r):
            print(line)
        if 'error' in x:
            print('    not learned: %s' % x['error'])
            continue
        nb = x['neon']
        if nb:
            print('    Neon Tide %s: spec %s, parts %s (%d in common, only in the save %d, only in the build %d)' % (
                nb['build'], 'the same' if nb['same_spec'] else 'differs', nb['match'], nb['common'], nb['only_save'],
                nb['only_build']))
        else:
            print('    Neon Tide has no build of this model')
        print('    item %s (%s)%s  config %s (%s)  preset %s  flags %s' % (
            _h(x['item_hash']), x['item_rule'] or 'unknown', '  [row names %s]' % _h(x['item_seen'])
            if x['item_seen'] is not None and x['item_seen'] != x['item_hash'] else '', _h(x['config']),
            x['config_from'] or 'unknown', _h(x['preset']), ', '.join(x['flags'])))
        for need in x['needs']:
            print('    needs: %s' % need)
        for warning in x['warnings']:
            print('    warning: %s' % warning)
        print('    learned build: %s' % json.dumps({k_: x[k_] for k_ in ('model_id', 'model_hash', 'spec_hash', 'parts',
                                                     'item_hash', 'source', 'plate', 'layout')}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
