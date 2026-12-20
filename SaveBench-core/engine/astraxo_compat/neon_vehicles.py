# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the
# additional terms in NOTICE-SaveGarage), https://github.com/NotHGM/save-garage
# Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
# Modified by Astra XO (JazzBuzz), 2026-11 to 2026-12. This is a modified version, not the official Save Garage;
# NotHGM does not make, check or support it. See NOTICE.md.
# TRACKER_PARTS / TRACKER_ROWS, police configurations and plate layout from Save Garage's engine/garage.py.
"""Vehicles for the phone list (0.4.0): what a save has, catalog vehicles added to the list the in-game phone (Scooter
Bros) delivers from, and the undo of that. Our own Python, written from the save format. Every idea taken from Neon Tide
0.5.18 (GPL-3.0-or-later, Desktop\\neon-tide-0.5.18\\neon-save-editor\\src) names its file and function in a comment, for
NOTICE.md. The catalog is engine\\neon\\vehicles.json (tools\\neon_extract.py, from Neon Tide's builds.rs and vehicles.rs).

The save (evidence: the Neon Tide functions named below, and a read-only survey of the 149 distinct decrypted saves on
this PC on 2026-12-01: 1,119 vehicle records; numbers in notes\\vehicles.md):
  - Lucia's inventory (inventory 0, InventoryId 0xC0000002) holds the vehicle table, list 2 ($0x6ebbccb1): exactly the 19
    columns of VEH_COLS, in that order, in every save (148 tables with rows; the 20 other inventories' tables are empty).
    One row per vehicle on the player's list, registered in Items as (row << 4) | 2.
  - Section 0x7e56d644 holds the vehicle records, each {key, 1, CRC-32 of the bytes, bytes} (all 1,119: keys and CRCs
    written unsigned, CRC valid, u32@0 = length, u32@4..12 = 0, 10, 1, u32@16 = spec, u32@20 = joaat(model)). A row names
    its record by SaveKeys = the record key as a signed 32-bit number; SaveKeys 0 = no record yet (granted, not built).
  - A row's parent says where the vehicle is: under vehicle_storage, the containers vehicle_storage_personal (out of a
    garage, in use), vehicle_storage_exclusive and the unnamed pool 0xd74179c5; or a slotid_garage row (garage_0N under a
    property, Properties = that property, ParkingSpots = its slot; or a garage under garage_container_impound(_ambient):
    impounded, Properties 0).
Adding (Neon Tide save.rs Save::with_edits "New vehicles", build_record, parse_pool): one record built from the catalog
build (stock parts, which carry the paint; a full tank; a plate) and one row beside a vehicle that is out of a garage
(personal storage, or the pool as a trial). The phone then lists it; the player orders it and the game builds the car from
the record. That the game lists and delivers this exact row and record is UNPROVEN by us (Neon Tide and SaveRift report it
working on a PS5): the owner's PS5 test decides. What the game is seen doing with rows and records another tool added: it
kept them through its own saves (3 game-written saves here, notes\\vehicles.md section 4).

Police versions and the Tempesta (plan M4, "police looks and conversions"; every one a trial until the owner's PS5 test):
  - '<id>_police' entries beside a model whose vehicles.json police_build holds the parts of a patrol car the game built
    (Neon Tide builds.rs POLICE): the '19 Bravado Buffalo as the game's own police build (Neon Tide save.rs Look::Police(0):
    the police spec in the record, the patrol parts in the markings they were read with, the civilian car's item in the
    row, OriginalPresets 0, nothing under the row) and the Pegassi Tempesta with the police look (Look::PoliceParts, the
    only police form Neon Tide offers it in, POLICE_LOOK_ONLY: the normal spec, item and configuration, the patrol parts).
  - A model with Neon Tide MOD_ROWS (the tempesta, plain or police) gets them (save.rs with_edits, added_rows): its rows
    in the main list under the new row (quantity 1, registered (row << 4) | 1, the row's guid added to ParentGuids), a
    record number at bytes 24-25 (Neon Tide's rule from the key, non-zero, here also unused in the save) and a
    SerialNumbers value of its own (here random, unused in the save and by any build).
  What the game does with any of it is UNPROVEN: the owner's PS5 test decides (Test mode on his own PS5 user only).

The editor reaches the phone list only through a policy (phone_policy, build_policy): off unless the build turns it on,
so nothing here is offered to users before the owner's PS5 tests pass.

Every edit is money._load, then the change, then money._rebuild; everything outside the inserted values stays byte for
byte, the file ends ']\\r\\n}' plus the game's zero bytes (money._rebuild), and the result is checked before it is returned.
Nothing here changes money.py.
"""
import hashlib, json, os, re, struct, sys, zlib

from . import car_armour
from . import car_editor
from . import car_parts
from . import money
from .money import SaveError, joaat

CODE = money.CODE
SEC_INV, SEC_VEH = money.SEC_INV, money.SEC_VEH
K_TABLE, K_ITEMS, K_PARENTS, K_INV_ID = money.K_CAR_LIST, money.K_ITEMS, money.K_PARENTS, '$0x3e226822'
K_VEH_BLOCK, K_RECS = '$0x7e56d644', '$0x74b31be3'
K_REC_KEY, K_REC_ONE, K_REC_CRC, K_REC_DATA = '$0x1b60404d', '$0x68c27e33', '$0x5405a4f4', '$0x08ccb621'
REC_MEMBERS = [K_REC_KEY, K_REC_ONE, K_REC_CRC, K_REC_DATA]
LUCIA = 0xC0000002

# The vehicle table's 19 columns in the game's order (Neon Tide save.rs VEHICLE_COLUMNS; 148 of 148 tables with rows here)
# and how the game writes each: g = int64 guid, u = unsigned 32-bit, s = signed 32-bit, b = JSON bool. A fixed table, not
# Neon Tide's "the column has a negative value" test (parse_pool), which would write SaveKeys unsigned in the 7 saves here
# that have no negative key yet. Survey: ItemIds holds values >= 2^31 in 148/148 saves and SlotIds in 133 (never
# negative); SerialNumbers, SaveKeys and LastRadio hold negatives in 141, Owners 109, Properties 108, OriginalPresets 93,
# ModShops 52, ParkingSpots 22, Nick2 12, Nick1 9 (never a value >= 2^31); the other columns hold small numbers only.
VEH_COLS = (('$0xb4bfeab1', 'guid', 'g'), ('$0xc5730137', 'parent', 'u'), ('$0xbe8e255c', 'item', 'u'),
            ('$0x12ae4287', 'slot', 'u'), ('$0xe3fead7a', 'qty', 'u'), ('$0x63b44f39', 'out', 'b'),
            ('$0x3ac987de', 'modshop', 's'), ('$0xc63eb2eb', 'spot', 's'), ('$0x851442d9', 'serial', 's'),
            ('$0xb3d46c50', 'nick1', 's'), ('$0xa5a2cfed', 'nick2', 's'), ('$0xd65b1f97', 'key', 's'),
            ('$0x28ce0fff', 'bits', 'u'), ('$0xfb1eff6a', 'owner', 's'), ('$0xb4ca9f4d', 'prop', 's'),
            ('$0xa0481ea1', 'repair', 'u'), ('$0xcba9e511', 'preset', 's'), ('$0x953769aa', 'b953', 'b'),
            ('$0x6a775761', 'radio', 's'))
COL_KEYS = [k for k, _, _ in VEH_COLS]

LIMIT = 40                       # Neon Tide save.rs VEHICLE_LIMIT ("Other editors report a hard limit of 40"): PS5_ROWS_PROOF
RULES = ('rows', 'cars')         # what counts toward the 40: every row (safe, default) or rows with a record (Neon Tide)
# The most Items (one character's registry entries) seen loading in the game: the owner's super save, Lucia 5,832
# (money.py's note above K_CAR_LIST; super-save-catalog.md "untested above ~5,800"). Users are refused above it; the
# owner build gets a warning (itemsOver) instead, until a higher count is tested.
ITEMS_TESTED = 5832
SLOT_VEHICLE_0 = joaat('slotid_vehicle_0')       # 576059957, Neon Tide VEHICLE_COLUMNS Slot
DEFAULT_RADIO = 0xe3d4f136       # Neon Tide save.rs parse_pool: written when the street vehicle's radio is 0
OMITTED_PART = 0xbcd8a25f        # Neon Tide save.rs OMITTED_PART: left out of every record it builds (7 builds have it)
ROOF_BAR = 0xb7ec0dd7            # Neon Tide builds.rs ROOF_BAR: the roof light bar (cmn_siren_roofbar1_02)
# Neon Tide save.rs POLICE_ITEM_SEEN: models whose police spec item (vehiclespec_<id>_police_spec_item) the phone is seen
# taking in a row; every other police build's row names the civilian car's item (police_row_item: "a '19 Buffalo listed
# under the guessed name did not show up in the game at all"), and the record's spec decides what is delivered.
POLICE_ITEM_SEEN = ('stanierg2', 'buffalo', 'bison1800')
POLICE_MARKING = 0               # builds.rs police_marked: which markings; 0 = those the patrol car was read with
POLICE_SUFFIX = '_police'        # the id of a model's police version on the phone list: '<model id>_police'
UNIQUE_SEP = '_u_'               # a unique (one-off preset) version: '<model id>_u_<key>' (vehicles.json models[].unique)
SO_SEP = '_so_'                  # 0.8.4 a Save Garage standout: '<model id>_so_<preset as 8 hex>' (neon/standouts.json)
# 2.1.13: the one-off cards that come as a second car beside plain cars of their model (_plain_only): only the Truth & Justice
# Caracara, the one users asked for (the lead, 2026-12-19); every other one-off card keeps the duplicate rule as it was
PLAIN_BESIDE = frozenset({'caracara4x4'})
PLAIN_SUFFIX = '_plain'          # 2.1.13: '<id>_plain', the own_only card of the plain cars of such a model (_plain_entries)
SO_CREDIT = 'DKSus17'   # the label shown on every standout photo (engine/standouts/CREDITS.txt)
PV_SEP = '_pv'                   # 0.6.5 a police / emergency configuration: '<model id>_pv<config>' (neon/police_variants.json)
MARKER_PART = 0x41c9fac3         # Save Garage garage.py OMITTED_PARTS: the marker word no record it builds carries
# 0.6.5 (the owner, 2026-12-06: "police cars not working as well they dont spawn ... use all save garage"): police cars are
# offered only the way Save Garage 1.51.0 offers them (GPL-3.0, NotHGM, engine/garagepolice.py and garage.py POLICE LOOK,
# PS5-tested there: delivered, takes fuel, can be modded): the POLICE LOOK, the patrol car's parts on the model's NORMAL
# spec, item and configuration, for the two models whose patrol car's part list was read from the game (POLICE_LOOKS), and
# the game's police configurations (_police_variants). Never the police BUILD (the record naming <model>_police_spec):
# Save Garage: "takes no fuel and no mods ... its row item is a guess". The owner's own saves agree: of the 7 cars this
# editor wrote with a police spec (0.4.x-0.6.4), the game took 6 off his car list (the Bison 1800, APC and Riot police and
# the Interstate Ambulance at the first load, 5 Dec 13:48 -> 14:00; the Aleutian and Montagne police later); only the
# '19 Buffalo police stayed. Such a car is withheld ('police_spec').
POLICE_LOOKS = ('tempesta', 'buffalo6')
# 2026-12-02 this editor put two things on the police Tempesta that the patrol car's list does not hold (from community
# info): the roof siren mount part and the Law & Order preset in OriginalPresets. Save Garage writes the list as read and
# OriginalPresets 0 ("the game pairs that [preset] with the police spec and no save holds the preset over a base spec").
POLICE_EXTRA_PARTS = frozenset((0x3a17e4da,))      # joaat('tempesta_siren_roof_mount_01'): left out since 0.6.5
# The page's Police sub-groups (0.6.5, the owner's spec: "police with their own category, ... all the police we have"):
# patrol cars, police supercars, slicktops (no roof light bar), police trucks and armoured cars, the police helicopter.
# Fire and EMS stay in Emergency.
POLICE_SUBS = ('patrol', 'super', 'slicktop', 'heavy', 'air')
POLICE_AIR = ('polmav',)        # the Police Maverick (a helicopter, its own normal spec): in Police, sub-group 'air'
_SUB_SUPER = ('Super', 'Sports')
_SUB_HEAVY = ('Industrial', 'Commercial', 'Military', 'Utility', 'Pickup', 'Van', 'Service')
MAIN_COLS = (money.K_GUID, money.K_PARENT, money.K_ITEM, money.K_SLOT, money.K_QTY, money.K_FLAG)   # the main list
FOOTER_NONE = 2                  # Neon Tide with_edits: the footer when the save has no parked record
NICK_FLYING = 85553288           # Neon Tide builds.rs NICK_FLYING: an aircraft's first phone word, "Flying"
# 0.8.5: the second word of an aircraft's app name, "Flying <word>" (NICK_FLYING). Neon Tide's builds.rs NICK_WORDS held 16,
# but 9 of them (Hammer, Cruiser, Whale, Shark, Eagle, Hawk, Angel, Tiger, Snake) are no word of the game's two lists
# (Save Garage 1.55 vehiclenames.py: VEH_NAME_1-56, VEH_LAST_NAME_1-63, joaat-checked): the game kept them as written
# (37 rows of the owner's game-written saves hold Shark's 0x82928465) but has no text for them. The 7 real ones keep
# their places; the other 9 are now game words (Cruiser with the game's own hash).
NICK_WORDS = (1404761145, 3911333855, 3707569851, 3418122854, 1828732825, 2240305667, 240150593, 416972973,
              990643568, 3002413744, 4085887668, 2869633468, 3509323767, 4273005312, 3364380114, 1044730018)
NICK_NAMES = ('Machine', 'Beast', 'Monster', 'Wagon', 'Chopper', 'Cruiser', 'Rider', 'Dream', 'Rocket', 'Racer', 'Raider',
              'Runner', 'Chaser', 'Champion', 'Nightmare', 'Smuggler')
PLATE_LEN, PLATE_PREFIX = 8, 'AXO'          # Neon Tide writes 'NT' + 6 (with_edits); our prefix is an owner question
PLATE_CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
# What the row of a vehicle added here holds besides its own values (Neon Tide save.rs VEHICLE_COLUMNS, which credits them
# to Malygos/SaveRift's generator, "reported tested on a PS5"). No row the game made itself holds them, but the game KEPT
# rows another tool wrote with them through its own saves (survey, 3 game-written saves of 2026-12-01, save09/save10 here):
# the nimbus row holds exactly these values, the buzzard and lazer rows differ only in out = false. That the game lists
# and delivers a car from such a row is still UNPROVEN.
# 0.8.3 (car audit 2026-12-08, Save Garage garage.py RED TAG / PARKED_BITS): the game writes VehicleBitSets 32 for a car it
# gives the player; 48 (32 | 0x10, Neon Tide's and SaveRift's value, written here up to 0.8.2) sets 0x10, the likeliest
# save-side form of the red tag (a mod shop or gas station refusing the car). New rows get 32; OLD_BITS stays ours.
OLD_BITS = 48
ROW_FIXED = {'slot': SLOT_VEHICLE_0, 'qty': 1, 'out': True, 'modshop': 0, 'spot': 0, 'bits': 32, 'owner': 0, 'prop': 0,
             'repair': 0, 'b953': True}
# The record layout this module writes: its section ids in order (Neon Tide save.rs build_record writes 1, 5, 7). One
# switch: build_record, _ours, _verify_add and the forms of vehicles() all read it, so a failed 1,5,7 PS5 test can retry
# with (1, 7), the only tool-written layout the game is seen keeping (the NV aircraft and RHINO 01 records here).
REC_LAYOUT = (1, 5, 7)
REC_LAYOUTS = ((1, 5, 7), (1, 7))
FORMS = {(1, 7): 'parked', (1, 2, 3, 4, 5, 6, 7, 8, 9): 'world'}     # the layouts the game writes (1,119 records here)
PERSONAL, EXCLUSIVE, POOL = joaat('vehicle_storage_personal'), joaat('vehicle_storage_exclusive'), 0xd74179c5
VEH_STORAGE, SLOT_GARAGE = joaat('vehicle_storage'), joaat('slotid_garage')
# Where a new row may go: beside a car in one of these containers, hanging directly under vehicle_storage. The pool is a
# trial (placement 'pool') until engine\tested.json 'placements' lists it: the game keeps exactly one row there, out =
# false (121 of 121 game-written saves that have it), and no PS5 test has put a new row under it yet.
STREET_HOMES = {PERSONAL: 'personal', POOL: 'pool'}
# Our sub-categories, from vehicles.json 'class' (DurtyFree's classes, 194 of 194 buildable models).
CLASS_MAP = {'Super': 'super', 'Sports': 'sports', 'Sports classic': 'sportsclassic', 'Muscle': 'muscle', 'Coupe': 'coupe',
             'Sedan': 'sedan', 'Compact': 'compact', 'SUV': 'suv', 'Off-road': 'offroad', 'Pickup': 'pickup', 'Van': 'van',
             'Motorcycle': 'motorcycle', 'Bicycle': 'bicycle', 'Plane': 'plane', 'Helicopter': 'helicopter',
             'Emergency': 'emergency', 'Police': 'police', 'Military': 'military', 'Industrial': 'work',
             'Utility': 'work', 'Commercial': 'work', 'Service': 'work', 'Boat': 'boat', 'Unique': 'unique'}
CLASS_ORDER = ('unique', 'super', 'sports', 'sportsclassic', 'muscle', 'coupe', 'sedan', 'compact', 'suv', 'offroad', 'pickup', 'van',
               'motorcycle', 'bicycle', 'plane', 'helicopter', 'police', 'emergency', 'military', 'work', 'boat', 'other')
TRIALS = ('aircraft', 'police', 'shared', 'untried')       # badge order: the first flag that applies is the badge
ERRORS = {'layout': 'layout_changed', 'no_street': 'no_street_vehicle'}
# The phone-list switches money.scan and money.patch pass on (phone_policy fills in what a policy leaves out). Fail closed:
# off, rule 'rows', no trials, Items refused above ITEMS_TESTED.
POLICY_OFF = {'phone': False, 'phone_rule': 'rows', 'phone_trials': False, 'items_max': ITEMS_TESTED}
# The owner build: on, trials allowed (the owner tests them on his PS5), no Items refusal (a warning). Rule 'rows' since
# 0.8.5 (2026-12-09, the owner's PS5): the game keeps only the FIRST 40 rows of the vehicle table, a row without a record
# counting like any other. Proof, his sessions 20261209-013455 / -021636: a Rhino added as row 41 (behind 40 rows, 3 of
# them without a record) never showed in Scooter Bros, and the game's next autosave held exactly rows 1-40; after one car
# before it was swapped out the same Rhino was row 40 and spawned, while a Brigade and a police Tempesta at rows 41-42
# did not show. Save Garage counts every row too (garage.py vehicle_limit). Neon Tide's 'cars' rule (rows with a record)
# had let the list grow to 42.
OWNER_POLICY = {'phone': True, 'phone_rule': 'rows', 'phone_trials': True, 'items_max': None}
PS5_ROWS_PROOF = '2026-12-09'    # the date of the PS5 proof above (build_policy and app.money_policy keep 'rows' always)
_CAT = {}


# ---------------- the catalog (engine\neon\vehicles.json) and the owner's switches (engine\tested.json) ----------------
def _base():
    base = getattr(sys, '_MEIPASS', None)             # as money.unlocks(): the frozen build keeps engine\ under _MEIPASS
    return os.path.join(base, 'engine') if base else os.path.dirname(os.path.abspath(__file__))


# Trackers (2026-12-05, from Save Garage 1.50.0, GPL-3.0, NotHGM, engine/garage.py TRACKERS; someasshole's findings, tested
# on a PS5): a tracker is a word in a car record's parts, advanced_tracker or integrated_tracker, and on some cars a main-
# list row under the car (vehiclemod_advanced_tracker / vehiclemod_integrated_tracker). A mod shop refuses a car with one
# ("won't service stolen vehicles with advanced trackers"; integrated: "standard tracker"). Taking out the word and the row
# made a mod shop accept the car. 37 builds here carried one (the V-STR, Banshee, Coquette, police Tempesta ...), so every
# build is read without them: cars are added the way the game writes a car you bought.
# 0.8.3 (car audit, Save Garage garage.py PLATE WORD, PS5 Pro 6 Dec 2026): a plate_text word in a record's parts stands
# for a fixed plate the game shows instead of the plate bytes, and writes back over them. Every record this module writes
# a plate into goes without those words, so the plate written is the one the game shows.
from garageplates import PLATE_TEXT_WORDS     # noqa: E402  (data only, Save Garage 1.55.0, GPL-3.0)


def _no_plate_words(parts):
    return [p for p in parts if p not in PLATE_TEXT_WORDS]


TRACKER_PARTS = frozenset((0xbcd8a25f, 0x3a402c7e))      # advanced_tracker, integrated_tracker
TRACKER_ROWS = frozenset((0x2650b00f, 0x24532939))       # vehiclemod_advanced_tracker, vehiclemod_integrated_tracker


def _no_tracker_parts(parts):
    return [p for p in parts if not (type(p) is int and (p & 0xffffffff) in TRACKER_PARTS)]


def _untracked(m):
    """Model m with every build's parts and its MOD_ROWS without tracker words / tracker rows (a copy; m is not changed)."""
    out = dict(m)
    for k in ('build', 'police_build', 'learned_build'):
        b = m.get(k)
        if isinstance(b, dict):
            b = dict(b)
            if isinstance(b.get('parts'), list):
                b['parts'] = _no_tracker_parts(b['parts'])
            if isinstance(b.get('mod_rows'), list):
                b['mod_rows'] = [r for r in b['mod_rows'] if not (isinstance(r, list) and r and type(r[0]) is int
                                                                  and (r[0] & 0xffffffff) in TRACKER_ROWS)]
            out[k] = b
    if isinstance(m.get('mod_rows'), list):
        out['mod_rows'] = [r for r in m['mod_rows'] if not (isinstance(r, list) and r and type(r[0]) is int
                                                             and (r[0] & 0xffffffff) in TRACKER_ROWS)]
    return out


_LOOKS = {}


def looks_data():
    r"""0.8.9: engine\neon\car_looks.json, loaded once (tools\car_parts_extract.py: Save Garage 1.56.0's garagevariants.py and
    standoutdata.py, GPL-3.0, NotHGM; facts only): {looks {(model hash, preset): {id, name, parts, from}}, stock {model id:
    (parts, plain)}, crash {model id: why}, seen {(model hash, preset) the game's own saves hold}}; all empty when the
    file does not check (the older catalogue stays)."""
    if not _LOOKS:
        hx = lambda t: [int(t[k:k + 8], 16) for k in range(0, len(t), 8)]
        try:
            with open(os.path.join(_base(), 'neon', 'car_looks.json'), encoding='utf-8') as f:
                d = json.load(f)
            looks = {(int(v['model'], 16), int(v['preset'], 16)): {'id': v['id'], 'name': v['name'], 'parts': hx(v['parts']), 'from': v['from']}
                     for v in d['looks']}
            stock = {i: (hx(v['parts']), v['plain'] is True) for i, v in d['stock'].items()}
            bad = TRACKER_PARTS | TRACKER_ROWS | {MARKER_PART}
            if any(h != joaat(v['id']) or not 0 < pr < 2 ** 32 or not v['parts'] or set(v['parts']) & bad
                   for (h, pr), v in looks.items()) or any(not ps or set(ps) & bad for ps, _ in stock.values()):
                raise ValueError('car_looks')
            _LOOKS.update(ok=True, looks=looks, stock=stock, crash=dict(d['crash']), looks_only=set(d['looks_only']), no_wheels=set(d['no_wheels']),
                          seen={(int(m, 16), int(x, 16)) for m, x in d['seen']})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _LOOKS.clear()
            _LOOKS.update(ok=False, looks={}, stock={}, crash={}, looks_only=set(), no_wheels=set(), seen=set())
    return _LOOKS


def _missing_build(m):
    """0.8.9: (build, plain) for a model vehicles.json has no build of: the game's stock part list (looks_data), or None.
    plain False: the model comes only as one of its looks (the Caddy, the Volatus ...), never as a plain car."""
    L = looks_data()
    if m['id'] not in L['stock'] and m['id'] not in L['looks_only']:
        return None, False
    parts, plain = L['stock'].get(m['id'], ([], False))
    return {'src': 'savegarage', 'spec': joaat('%s_base_spec' % m['id']), 'spec_name': '%s_base_spec' % m['id'], 'config': 0,
            'item': joaat('vehiclespec_%s_base_spec_item' % m['id']), 'item_name': 'vehiclespec_%s_base_spec_item' % m['id'],
            'air': m.get('class') in ('Plane', 'Helicopter'), 'sure': False, 'donor': False, 'preset': None,
            'new_build': True, 'note': 'stock parts (Save Garage 1.56.0 data)', 'parts': _no_tracker_parts(parts)}, plain


# 0.8.9: a road car whose part list names no wheel comes without wheels. The Stockade's list names none; a Stockade in the
# owner's saves has this one (rim_uni_10_suv_012).
RIM_ADD = {'stockade': 0xa002985e}
# The game's own saves hold these without a wheel part: a tank, an airboat and a bike whose wheels are part of the body
NO_RIM_MODELS = frozenset(('rhino', 'swamp', 'eboost'))


# Review 3: a wheel is a rim word that is no aero cover (_wheel): a list whose only rim-table word is a cover has no wheel
def _with_rim(mid, parts):
    return list(parts) + ([RIM_ADD[mid]] if mid in RIM_ADD and _wheel(parts) is None else [])


def _no_wheel(e):
    rims = rims_data()['rims']
    return not (not rims or e['build'].get('air') or (e.get('base') or e['id']) in NO_RIM_MODELS or _wheel(e['build']['parts']) is not None)


def _wheel_less(mid, parts):
    """0.8.9 (review 2): a parts list of model mid (a saved look, a tune) that would make a road car without a wheel, by
    _no_wheel's rule: never written, never offered as a look."""
    b = (catalog_data()['by_id'].get(mid) or {}).get('build') or {}
    return _no_wheel({'id': mid, 'build': {'parts': list(parts), 'air': b.get('air')}})


def _merge_same(offer):
    """0.8.9 (the owner: no duplicates): one entry per car. A unique car whose model, preset and parts are the plain car's (the
    Gold Rush Tempesta, the Vapid Dominator Buggy) is that plain entry: it keeps the model's id, with the unique car's name. A
    police configuration with a unique car's parts (the Valiant Tempesta, the Alpha Bison) is that unique car. The entry left
    keeps the other name in 'also' (search_words), and the plain entry its own name in 'plain_name' (an owned car without the
    unique car's preset keeps it: _row_name); -> {id left out: id kept}, which pick_entry still takes.
    2.1.13 (users: "When I add a normal Injection it spawns like the Sludge Wraith Injection with red bars"): 17 plain builds
    (Neon Tide's, preset 0) are a one-off's very part list, taken from the one-off's configuration (their config is the
    one-off's preset: the '73 Injection's 48c566ad is the Sludge Wraith's), so the plain card wrote the one-off's look under
    the model's name, beside the one-off's own card. Such a plain entry is that one-off too: it keeps the model's id, takes
    the one-off's name and its preset (what the one-off's card wrote), a Trial (sure False) as the one-off's card was. A
    unique car left with another one-off's very parts (the Speedy Boomazoom, whose list is the Seashell's) has no look of
    its own: its id leads to the card with that look (alias), and a car of its preset in a save keeps its name (-> names
    {(model hash, preset): name}, _row_name). -> (alias, names)"""
    key = lambda e: (e['hash'], e['build']['spec'], frozenset(_no_plate_words(e['build']['parts'])) - {OMITTED_PART})
    at, alias, merged, names = {}, {}, set(), {}
    for e in offer.values():
        at.setdefault(key(e), []).append(e)
    for same in at.values():
        for u in [e for e in same if e.get('unique_of')]:
            for x in same:
                if x is u or x['id'] in alias or u['id'] in alias or x['id'] in merged:
                    continue
                up = u['build'].get('preset') or 0
                look = not x.get('base') and not x['build'].get('preset') and up and (x['build'].get('config') or 0) & 0xffffffff == up & 0xffffffff
                if not x.get('base') and ((x['build'].get('preset') or 0) == up or look):
                    alias[u['id']] = x['id']
                    merged.add(x['id'])
                    b = dict(x['build'], preset_old=u['build'].get('preset_old'))
                    if look:                              # 2.1.13: the one-off's preset, as its own card wrote it
                        b.update(preset=up, sure=False)
                    offer[x['id']] = dict(x, name=u['name'], name_src=u['name_src'], label=None, also=[_name(x)], plain_name=_name(x), about=u.get('about'),
                                          colour=u.get('colour'), build=b)
                elif x.get('variant') and not x['build'].get('preset'):
                    alias[x['id']] = u['id']
                    offer[u['id']] = dict(u, also=(u.get('also') or []) + [x['name']])
        kept = [offer.get(e['id']) for e in same if e['id'] in merged]
        for u in [e for e in same if e.get('unique_of') and e['id'] not in alias]:
            if kept and kept[0] and (u['build'].get('preset') or 0) != (kept[0]['build'].get('preset') or 0):
                alias[u['id']] = kept[0]['id']
                names[(u['hash'] & 0xffffffff, (u['build'].get('preset') or 0) & 0xffffffff)] = u['name']
                if u['build'].get('preset_old'):
                    names[(u['hash'] & 0xffffffff, u['build']['preset_old'] & 0xffffffff)] = u['name']
    for i in alias:
        del offer[i]
    return alias, names


def catalog_data():
    """The vehicle catalog, loaded once. Fails closed: when vehicles.json is missing or unreadable, ok is False, nothing
    is offered and every add is refused (catalog_missing). Offered: every buildable model but boats (never by phone),
    the tempesta with its Neon Tide MOD_ROWS too, and the police version of each model _police_version gives one for
    (ids '<model>_police'). Withheld (never offered): a model whose MOD_ROWS do not read as (item, slot, flag) rows, and
    a police version this module does not write (none today; the reason is _police_version's)."""
    if not _CAT:
        try:
            with open(os.path.join(_base(), 'neon', 'vehicles.json'), 'rb') as f:
                raw = f.read()
            d = json.loads(raw)
            models = [m for m in d['models'] if isinstance(m, dict) and isinstance(m.get('id'), str)]
            # the MOD_ROWS as vehicles.json has them (with a tracker row): cars this module added before 2026-12-05
            rows_before = {m['hash']: [tuple(r) for r in (m.get('mod_rows') or (m.get('build') or {}).get('mod_rows') or [])]
                           for m in models if m.get('mod_rows') or (m.get('build') or {}).get('mod_rows')}
            models = [_untracked(m) for m in models]       # 2026-12-05: no tracker in any build (TRACKER_PARTS)
            # 2026-12-02: builds learned from the owner's saves (models[].learned_build) for models Neon Tide has no build of;
            # the phone list uses them like any build (vehicles.json's Neon Tide builds stay as extracted)
            models = [dict(m, build=m['learned_build'], buildable=True) if not m.get('build') and isinstance(m.get('learned_build'), dict)
                      else m for m in models]
            # 0.8.9: 14 more models (the Jugular, the Emperor, the Rancher, the Nimbe ...): the game's stock parts from Save
            # Garage 1.56.0. The Taco Van's list names no wheel: withheld ('no_wheels'), as a car without one comes on its
            # brake discs.
            # look_build: a model the list offers only as one of the game's one-off looks
            for k, m in enumerate(models):
                if not m.get('build') and m.get('class') != 'Boat':
                    nb, plain = _missing_build(m)
                    if nb:
                        models[k] = dict(m, build=nb, buildable=True) if plain and nb['parts'] else dict(m, look_build=nb)
            models = [dict(m, build=dict(m['build'], parts=_with_rim(m['id'], m['build']['parts']), sure=False))
                      if m['id'] in RIM_ADD and m.get('build') else m for m in models]
            buildable = [m for m in models if m.get('build') and m.get('class') != 'Boat']
            offer, withheld, mod_rows = {}, {i: 'no_wheels' for i in sorted(looks_data()['no_wheels'])}, {}
            police_specs = {joaat('%s_police_spec' % x['id']) for x in models}
            for m in buildable:
                if m['build'].get('spec') in police_specs:      # 0.6.5: a police build (POLICE_LOOKS says why)
                    withheld[m['id']] = 'police_spec'
                    continue
                rows = m.get('mod_rows') or m['build'].get('mod_rows')
                if rows:                                    # Neon Tide builds.rs MOD_ROWS: (item, slot, flag) each
                    ok = isinstance(rows, list) and all(
                        isinstance(r, list) and len(r) == 3 and all(type(x) is int and 0 <= x < 2 ** 32 for x in r[:2])
                        and isinstance(r[2], bool) for r in rows)
                    if not ok:
                        withheld[m['id']] = 'mod_rows'
                        continue
                    mod_rows[m['hash']] = [tuple(r) for r in rows]
                offer[m['id']] = m
            by_id = {m['id']: m for m in models}
            for m in buildable:
                if m['id'] not in offer:
                    continue
                v = _police_version(m)
                if isinstance(v, dict) and v['id'] not in by_id:
                    offer[v['id']] = v
                elif v:
                    withheld[m['id'] + POLICE_SUFFIX] = v if isinstance(v, str) else 'id_taken'
                for u in _unique_versions(m):
                    if isinstance(u, dict) and u['id'] not in by_id and u['id'] not in offer:
                        offer[u['id']] = u
                    else:
                        withheld[u if isinstance(u, str) else u['id']] = 'unique_build'
            for v in _police_variants(by_id, {(e['hash'], e['name']) for e in offer.values()}):                   # 0.6.5: Save Garage's police and emergency configurations
                if isinstance(v, dict) and v['id'] not in by_id and v['id'] not in offer:
                    offer[v['id']] = v
                else:
                    withheld[v[0] if isinstance(v, tuple) else v['id']] = v[1] if isinstance(v, tuple) else 'id_taken'
            for v in _standouts(by_id, offer):                  # 0.8.4: Save Garage's standout vehicles (DKSus17)
                if isinstance(v, dict) and v['id'] not in by_id and v['id'] not in offer:
                    offer[v['id']] = v
                else:
                    withheld[v[0] if isinstance(v, tuple) else v['id']] = v[1] if isinstance(v, tuple) else 'id_taken'
            # review 2: kept apart, for the cars of them a save already has (a Boxville added by 0.8.8: _held_of)
            held = {i: by_id[i] for i, w in withheld.items() if w == 'no_wheels' and (by_id.get(i) or {}).get('build')}
            for i in [i for i, e in offer.items() if _no_wheel(e)]:      # 0.8.9: no road car without a wheel
                withheld[i] = 'no_wheels'
                held[i] = offer.pop(i)
            # 2.1.13: a one-off the list "offers already" on a card that went out for no_wheels (the Cherry Popper Boxville)
            # is withheld for that reason
            gone = {(e['hash'] & 0xffffffff, (e['build'].get('preset') or 0) & 0xffffffff) for e in held.values()}
            for i, w in list(withheld.items()):
                sm = re.fullmatch(r'(.+)%s([0-9a-f]{8})' % re.escape(SO_SEP), i)
                if w == 'offered_already' and sm and by_id.get(sm.group(1)) and (by_id[sm.group(1)]['hash'] & 0xffffffff, int(sm.group(2), 16)) in gone \
                        and not any((e['hash'] & 0xffffffff, (e['build'].get('preset') or 0) & 0xffffffff) == (by_id[sm.group(1)]['hash'] & 0xffffffff, int(sm.group(2), 16))
                                    for e in offer.values()):
                    withheld[i] = 'no_wheels'
            alias, preset_names = _merge_same(offer)        # 0.8.9: one entry per car (2.1.13: preset_names, the Speedy Boomazoom)
            _oneoff_pics(offer)                             # 2.1.13: a plain card that is a standout shows its photo
            items = {}
            for m in models:
                for name in ('vehiclespec_%s_base_spec_item', 'vehiclespec_%s_base_spec'):
                    items.setdefault(joaat(name % m['id']), m)
                if m.get('build'):
                    items[m['build']['item']] = m
            _CAT.update(ok=bool(offer), alias=alias, held=held, preset_names=preset_names, version=hashlib.sha256(raw).hexdigest()[:8], models=models, offer=offer,
                        withheld=withheld, mod_rows=mod_rows, mod_rows_before=rows_before, by_id=by_id,
                        by_hash={m['hash']: m for m in models}, by_item=items,
                        by_spec={joaat('%s_base_spec' % m['id']): m for m in models},
                        service={s['spec']: (m, s['kind']) for m in models for s in m.get('service') or []},
                        variants={v['hash']: v['suffix'] for v in (d.get('builder') or {}).get('variants') or []},
                        # every build config: a SerialNumbers value of its own never equals one (_add_phone_cars)
                        configs={m['build']['config'] & 0xffffffff for m in buildable if type(m['build'].get('config')) is int},
                        # Neon Tide builds.rs BUILDS is sorted by model hash; an aircraft borrows the first spare in it
                        spares=sorted((m['hash'], m['build']['item']) for m in offer.values()
                                      if m['build'].get('sure') and not m['build'].get('air')))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _CAT.clear()
            _CAT.update(ok=False, alias={}, held={}, preset_names={}, version=None, models=[], offer={}, withheld={}, mod_rows={}, mod_rows_before={}, by_id={}, by_hash={},
                        by_item={}, by_spec={}, service={}, variants={}, configs=set(), spares=[])
    return _CAT


def police_marked(pb, choice=POLICE_MARKING):
    """The parts of a police build in markings `choice` (Neon Tide builds.rs police_marked): the paint job the build was
    read with (the first markings' paint, one entry of the part list) replaced by the chosen one, and the roof light bar
    left off where those markings say so (pb['markings']: Neon Tide builds.rs POLICE_MARKINGS, paint and bare_roof per
    department). A build with no markings listed has only its own (choice 0). None for a choice it does not have."""
    parts, marks = list(pb['parts']), pb.get('markings') or []
    if not marks:
        return parts if choice == 0 else None
    if not 0 <= choice < len(marks):
        return None
    first, chosen = marks[0], marks[choice]
    return [chosen['paint'] if p == first['paint'] else p for p in parts if not (chosen.get('bare_roof') and p == ROOF_BAR)]


def _unique_versions(m):
    """The game's unique (one-off preset) versions of buildable model m (vehicles.json models[].unique, read from
    six.mics.dev by Mic Scripts with the owner's permission, 2026-12-02; every preset id = joaat(its key) and the model's
    hash checked). 0.8.9: OriginalPresets = joaat of the preset's bare name (<model>_unique_..._preset1), the form in every car
    row the game wrote itself (28 of these cars and 30 standouts in the owner's saves, 2026-12-10; the vehiclepreset_ form
    written up to 0.8.8 is only in rows an editor wrote; preset_old keeps it, so those cars are still known), and the
    car's real part list (looks_data: 145 of 152) in place of the plain car plus its paint job. Each: id '<id>_u_<key>', base m's id, the unique car's name, class and group 'Unique' (the page's
    Unique cars chip), m's maker, picture and label, MOD_ROWS and build, but OriginalPresets = the preset id (the game's
    item id of that unique car) and, when it names one, its own paint job: the model's liveries taken out of the part
    list, the unique livery put in (paint jobs are parts; there is no colour field). Trials until the owner's PS5 test.
    A key that is not plain is skipped (its id as the reason, withheld)."""
    out = []
    b = m.get('build') or {}
    for u in m.get('unique') or []:
        key, preset = u.get('key'), u.get('preset')
        if not (isinstance(key, str) and key.replace('_', '').isalnum() and key.islower() and type(preset) is int
                and 0 < preset < 2 ** 32 and isinstance(u.get('name'), str)):
            out.append('%s%s%s' % (m['id'], UNIQUE_SEP, key))
            continue
        livery = u.get('livery') if type(u.get('livery')) is int and 0 < u['livery'] < 2 ** 32 else None
        drop = set(u.get('model_liveries') or []) | ({livery} if livery else set())
        parts = [p for p in b['parts'] if p not in drop] + ([livery] if livery else []) if livery else list(b['parts'])
        old, pname = preset, u.get('preset_name')
        if isinstance(pname, str) and pname.startswith('vehiclepreset_') and joaat(pname) == preset:
            preset = joaat(pname[len('vehiclepreset_'):])
        looks = looks_data()['looks']
        real = looks.get((m['hash'], preset))
        if real is None:                          # the same car by its name (the game's data has it under another preset)
            same = [k for k, x in looks.items() if k[0] == m['hash'] and x['name'].lower() == u['name'].lower()]
            if len(same) == 1:
                preset, real = same[0][1], looks[same[0]]
        if real is None:                          # the three police one-offs: their list is in police_variants.json
            real = next(({'parts': _no_tracker_parts(x['parts'])} for x in _police_data() if x.get('model_id') == m['id']
                         and isinstance(x.get('preset_name'), str) and joaat(x['preset_name']) == preset), None)
        if real is not None:
            parts = list(real['parts'])
        v = {k: m.get(k) for k in ('hash', 'maker', 'maker_src', 'road', 'picture', 'picture_source', 'picture_credit',
                                   'mod_rows', 'police_look_only')}
        v.update({'id': m['id'] + UNIQUE_SEP + key, 'base': m['id'], 'name': u['name'], 'name_src': 'mics', 'label': None,
                  'class': 'Unique', 'group': 'Unique', 'buildable': True, 'police_built': False, 'service': [],
                  'special_versions': [], 'police_build': None, 'unique': None, 'unique_of': m['id'], 'about': u.get('about'),
                  'colour': u.get('colour') if isinstance(u.get('colour'), str) and re.fullmatch(r'#[0-9a-fA-F]{6}', u['colour']) else None,
                  'base_class': m.get('class'),
                  'build': dict(b, preset=preset, preset_old=old, parts=parts, sure=False,
                                note='unique version %s (%s), via six.mics.dev (Mic Scripts)%s' % (
                                    u['name'], u.get('preset_name'), '; its parts: Save Garage 1.56.0 data' if real else ''))})
        out.append(v)
    return out


def _police_version(m):
    """The police version of buildable model m that the phone list offers beside it, as an entry shaped like a
    vehicles.json model, or None when m has no police build (vehicles.json police_build: the parts of a patrol car the game
    built, Neon Tide builds.rs POLICE), or the reason it is withheld. 0.6.5: Save Garage 1.51.0's police look only
    (POLICE_LOOKS; engine/garagepolice.py, garage.py POLICE LOOK): the patrol car's parts as read (police_marked in the
    markings they were read with, less POLICE_EXTRA_PARTS; the tracker words are out already, _untracked) on m's own
    NORMAL spec, item and configuration, OriginalPresets 0, under the row m's MOD_ROWS where it has them (the tempesta's;
    the '19 Buffalo has none, as its plain phone-list add). Another model's police build would name its police spec:
    withheld 'police_spec'. The entry: id '<id>_police', base (m's id), name '<m's name> (police)', class and group
    'Police' (the page's Police chip), m's maker, picture and credit label, m's MOD_ROWS. Up to 0.6.4 this followed Neon
    Tide's Save::looks: Look::PoliceParts for POLICE_LOOK_ONLY (the tempesta), else Look::Police, the police spec with the
    civilian car's item (police_row_item, POLICE_ITEM_SEEN); 0.6.5 keeps only the look."""
    pb, b = m.get('police_build'), m['build']
    if not isinstance(pb, dict) or not pb.get('parts') or b.get('air'):
        return None
    if m['id'] not in POLICE_LOOKS:
        return 'police_spec'
    try:
        look, spec, item = 'police_look', b['spec'], b['item']
        parts = [p for p in police_marked(pb) if p not in POLICE_EXTRA_PARTS]
        if not parts:
            return 'police_markings'
        if not all(type(x) is int and 0 <= x < 2 ** 32 for x in [spec, item] + parts):
            return 'police_build'
        strip = lambda ps: [p for p in ps if p != OMITTED_PART]
        if spec == b['spec'] and strip(parts) == strip(b['parts']):
            return 'police_parts'                   # the same record as the model's own: nothing would tell them apart
    except (KeyError, TypeError, ValueError):
        return 'police_build'
    v = {k: m.get(k) for k in ('hash', 'maker', 'maker_src', 'road', 'picture', 'picture_source', 'picture_credit',
                               'mod_rows', 'police_look_only')}
    v.update({'id': m['id'] + POLICE_SUFFIX, 'base': m['id'], 'name': '%s (police)' % _name(m), 'name_src': m.get('name_src'),
              'label': None, 'class': 'Police', 'group': 'Police', 'buildable': True, 'police_built': False,
              'service': [], 'special_versions': [], 'police_build': None, 'look': look,
              'build': {'src': pb.get('src'), 'spec': spec, 'spec_name': pb.get('spec_name') if look == 'police' else b.get('spec_name'),
                        'config': b['config'], 'item': item, 'air': False, 'sure': False, 'donor': False,
                        # 0.6.5: OriginalPresets 0, as Save Garage and Neon Tide write a look (POLICE_EXTRA_PARTS says why)
                        'preset': None,
                        'note': "police look: the patrol car's parts on the normal car (Save Garage 1.51.0, PS5-tested there)",
                        'look': look, 'parts': parts}})
    # 2026-12-02 (owner's ask; handoff: "use them for the police entries"): the police service build's own credited
    # picture (service[] kind police, the police build's spec) when it has one, else the model's (set above).
    own = [s for s in m.get('service') or [] if s.get('kind') == 'police' and s.get('spec') == pb.get('spec')
           and s.get('picture') and s.get('picture_credit')]
    if own:
        v.update({k: own[0].get(k) for k in ('picture', 'picture_source', 'picture_credit')})
    return v


def _police_data():
    """The rows of engine\\neon\\police_variants.json, [] when it is missing or damaged."""
    try:
        with open(os.path.join(_base(), 'neon', 'police_variants.json'), encoding='utf-8') as f:
            data = json.load(f)['variants']
        return [v for v in data if isinstance(v, dict)] if isinstance(data, list) else []
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _police_variants(by_id, taken=()):
    """0.6.5 Police & emergency (the owner's ask, 2026-12-06): the game's police standouts (its "Law & Order" set: the
    Alpha Bison, Enforcer Coquette and Valiant Tempesta) and its police and emergency configurations (carvariations), 21
    in all, from engine\\neon\\police_variants.json (tools\\sg_police_extract.py: facts from Save Garage 1.51.0, GPL-3.0,
    NotHGM, garagepolicevariants.py VARIANTS and garagedata.py MODELS; research data by someasshole). Our own code.
    Each is offered as a police look, the way Neon Tide's PS5 test found a police car delivered, fuelled and modded and
    Save Garage's PS5 test (5 Dec 2026: the Enforcer Coquette, Valiant Tempesta, '19 Buffalo slicktop) found it working:
    the model's NORMAL spec and item with the configuration's parts (light bar, markings and police parts in the game's
    order; the marker and every tracker word already left out and checked again here), OriginalPresets 0, a serial of
    its own; the model's MOD_ROWS under it where it has them (the tempesta's, less the tracker row). Never the police
    spec. Every one is a trial (badge 'police') until tested.json lists it. id '<model id>_pv<config>', base the model,
    class 'Police' (police) or 'Emergency' (ambulance, fire). Yields entries, or for one that does not check its id
    as (id, reason): 'police_variant' (a fact that does not check) or 'same_as_plain' (the configuration's parts are the
    model's own build here: the car is on the list already, so it is not offered twice; the Pumper's configuration 0);
    nothing when the file is missing or damaged (the rest of the catalog is unchanged)."""
    try:
        with open(os.path.join(_base(), 'neon', 'police_variants.json'), encoding='utf-8') as f:
            data = json.load(f)['variants']
    except (OSError, ValueError, KeyError, TypeError):
        return
    if not isinstance(data, list):
        return
    for v in data:
        try:
            mid, cfg = v['model_id'], v['config']
            vid = '%s%s%d' % (mid, PV_SEP, cfg)
            m = by_id.get(mid)
            parts = v['parts']
            b = (m or {}).get('build') or {}
            ok = (m is not None and isinstance(mid, str) and type(cfg) is int and 0 <= cfg < 256 and m['hash'] == v['model']
                  and m.get('class') != 'Boat' and not b.get('air') and v['kind'] in ('police', 'ambulance', 'fire')
                  and v['spec'] == joaat('%s_base_spec' % mid) and v['item'] == joaat('vehiclespec_%s_base_spec_item' % mid)
                  and (not b or (b.get('spec') == v['spec'] and b.get('item') == v['item']))
                  and isinstance(parts, list) and parts and all(type(p) is int and 0 < p < 2 ** 32 for p in parts)
                  and len(set(parts)) == len(parts)
                  and not set(parts) & (TRACKER_PARTS | TRACKER_ROWS | {OMITTED_PART, MARKER_PART}))
        except (KeyError, TypeError, AttributeError):
            ok, vid = False, None
        if not ok:
            if vid:
                yield vid, 'police_variant'
            continue
        parts = _with_rim(mid, parts)
        if b and [p for p in b.get('parts') or () if p != OMITTED_PART] == list(parts):
            yield vid, 'same_as_plain'                  # _entry_of could not tell them apart either
            continue
        police = v['kind'] == 'police'
        word = ('police slicktop' if v.get('slicktop') else 'police') if police else {'ambulance': 'EMS', 'fire': 'fire'}[v['kind']]
        name = v.get('standout')
        if isinstance(name, str) and (v['model'], name) in taken:
            # 0.8.9: the unique car of that name is on the list too: this one is told apart by the game's configuration
            # number it is made from (there were two "Valiant Tempesta")
            name = '%s (%s, config %d)' % (name, word, cfg)
        name = name if isinstance(name, str) else '%s (%s, config %d)' % (_name(m), word, cfg)
        e = {k: m.get(k) for k in ('hash', 'maker', 'maker_src', 'road', 'picture', 'picture_source', 'picture_credit',
                                   'mod_rows', 'police_look_only')}
        # the police service build's own credited picture when the model has one (as _police_version), else the model's
        own = [s for s in m.get('service') or [] if police and s.get('kind') == 'police' and s.get('picture') and s.get('picture_credit')]
        if own:
            e.update({k: own[0].get(k) for k in ('picture', 'picture_source', 'picture_credit')})
        cls = 'Police' if police else 'Emergency'
        e.update({'id': vid, 'base': mid, 'name': name, 'name_src': 'savegarage' if v.get('standout') else m.get('name_src'),
                  'label': None, 'class': cls, 'group': cls, 'buildable': True, 'police_built': False, 'service': [],
                  'special_versions': [], 'police_build': None, 'unique': None, 'look': 'police_look',
                  'base_class': m.get('class'),
                  'variant': {'key': v['key'], 'config': cfg, 'kind': v['kind'], 'slicktop': bool(v.get('slicktop')),
                              'standout': v.get('standout'), 'roofBar': list(v.get('roof_bar') or []),
                              'ps5': 'savegarage' if v.get('ps5') == 'savegarage' else None},
                  'build': {'src': 'savegarage', 'spec': v['spec'], 'spec_name': '%s_base_spec' % mid,
                            'config': b.get('config') if type(b.get('config')) is int else 0, 'item': v['item'],
                            'air': False, 'sure': False, 'donor': False, 'preset': None, 'fresh_serial': True,
                            'note': 'police look: the game\'s %s on the normal car (Save Garage 1.51.0 data)' % (
                                v.get('standout') or '%s configuration %d' % (mid, cfg)),
                            'look': 'police_look', 'parts': list(parts)}})
        yield e


_SO_PICS = {}


def standout_pics():
    """0.8.4: {stem: sha256} of the standout photos standouts.json names (engine/standouts/<stem>.webp), for the server."""
    if not _SO_PICS:
        try:
            with open(os.path.join(_base(), 'neon', 'standouts.json'), encoding='utf-8') as f:
                for v in json.load(f)['standouts']:
                    pic = v.get('picture') or {}
                    if isinstance(pic.get('stem'), str) and re.fullmatch(r'so_[0-9a-f]{8}_[0-9a-f]{8}', pic['stem']) \
                            and isinstance(pic.get('sha256'), str) and re.fullmatch(r'[0-9a-f]{64}', pic['sha256']):
                        _SO_PICS[pic['stem']] = pic['sha256']
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return dict(_SO_PICS)


def _oneoff_pics(offer):
    """2.1.13 (the owner: the Truth & Justice Caracara "as the standout build, with its picture, Trial label like the other
    standouts"): a plain card that is a one-off (_merge_same, _standouts: plain_name, the one-off's preset) shows that
    standout's own photo, as the standout's own card would (so_pic: engine/standouts, label SO_CREDIT). In place."""
    try:
        with open(os.path.join(_base(), 'neon', 'standouts.json'), encoding='utf-8') as f:
            data = json.load(f)['standouts']
        stems = {(v['model'], v['preset']): (v.get('picture') or {}).get('stem') for v in data}
    except (OSError, ValueError, KeyError, TypeError):
        return
    pics = standout_pics()
    for k, e in list(offer.items()):
        stem = stems.get((e['hash'] & 0xffffffff, (e['build'].get('preset') or 0) & 0xffffffff))
        if e.get('plain_name') and not e.get('so_pic') and stem in pics:
            offer[k] = dict(e, so_pic=stem)


def _standouts(by_id, offer):
    """0.8.4 (the owner, 2026-12-08: "Sure with their pictures as well"): Save Garage's standout vehicles, the game's
    one-off looks of ordinary cars (DKSus17's recipes, pull request #92, all 54 tested on his PS5 as garage cars on 4 Dec
    2026), from engine\\neon\\standouts.json (tools\\sg_standout_extract.py: facts from Save Garage 1.55.0, GPL-3.0,
    NotHGM, standoutdata.py RECIPES, checksums checked). Our own code. Each is offered on the phone list as a unique car:
    the model's normal spec and item with the recipe's parts (no tracker; the plate words go as for every add),
    OriginalPresets = the standout's preset, a serial and record number of its own, the model's MOD_ROWS where it has
    them; never Save Garage's child rows (the phone list writes none for any car). Its photo is DKSus17's capture
    (engine/standouts, label SO_CREDIT), else the model's picture. A trial ('untried') until tested.json lists it.
    Skipped: one the list offers already (the same model and preset, or the same name: our unique cars), yielded as
    (id, 'offered_already'); one whose facts do not check, (id, 'standout'). Nothing when the file is missing."""
    try:
        with open(os.path.join(_base(), 'neon', 'standouts.json'), encoding='utf-8') as f:
            data = json.load(f)['standouts']
    except (OSError, ValueError, KeyError, TypeError):
        return
    if not isinstance(data, list):
        return
    # 0.8.9: every other one-off look of the game's own data (Save Garage 1.56.0 STANDOUTS and CALLED: Copperheads Gauntlet,
    # Magma Cliffhanger, Vice Vinyl Coquette, Dragonfly Volatus ...), after DKSus17's recipes; no photo of their own
    known = {(v.get('model'), v.get('preset')) for v in data if isinstance(v, dict)}
    data = data + [{'model_id': x['id'], 'model': h, 'preset': pr, 'name': x['name'], 'parts': x['parts'], 'spec': joaat('%s_base_spec' % x['id']),
                    'item': joaat('vehiclespec_%s_base_spec_item' % x['id']), 'look': True}
                   for (h, pr), x in sorted(looks_data()['looks'].items(), key=lambda t: (t[1]['name'].lower(), t[0])) if (h, pr) not in known]
    norm = lambda t: re.sub(r'[^a-z0-9]', '', str(t).lower())
    have = {(e['hash'] & 0xffffffff, (e.get('build') or {}).get('preset')) for e in offer.values()}
    names = {norm(e.get('name') or '') for e in offer.values()}
    pics = standout_pics()
    for v in data:
        try:
            mid, preset, parts = v['model_id'], v['preset'], v['parts']
            vid = '%s%s%08x' % (mid, SO_SEP, preset)
            m = by_id.get(mid)
            b = (m or {}).get('build') or (m or {}).get('look_build') or {}
            ok = (m is not None and b and m['hash'] == v['model'] and type(preset) is int and 0 < preset < 2 ** 32
                  and (v.get('look') or not b.get('air')) and isinstance(v.get('name'), str) and v['name'].strip()
                  and v['spec'] == joaat('%s_base_spec' % mid) == b.get('spec')
                  and v['item'] == joaat('vehiclespec_%s_base_spec_item' % mid) == b.get('item')
                  and isinstance(parts, list) and parts and all(type(p) is int and 0 < p < 2 ** 32 for p in parts)
                  and not set(parts) & (TRACKER_PARTS | TRACKER_ROWS | {OMITTED_PART, MARKER_PART}))
        except (KeyError, TypeError, AttributeError):
            ok, vid = False, None
        if not ok:
            if vid:
                yield vid, 'standout'
            continue
        if (m['hash'] & 0xffffffff, preset) in have or norm(v['name']) in names:
            # 0.9.3: the list's plain car IS this one-off (the Firebug Dominator: same model, preset and parts, listed as "Vapid
            # Dominator"; 12 cars): it gets the one-off's name, as _merge_same does it where the one-off is an entry of its own
            # 2.1.13: by its preset alone, the game's mark of the one-off: 3 plain cards wrote a one-off's preset with the
            # part list the game itself writes for it (the Piccia Furia: the Dragon Gate Furia's 236436bf and the 176 parts of
            # its 142 game-written rows in the owner's saves; the recipe here shares 47 % of them), listed as the plain car
            x = offer.get(mid)
            if (x and norm(v['name']) not in names and not x.get('unique_of') and not x.get('plain_name') and (x['build'].get('preset') or 0) == preset):
                offer[mid] = dict(x, name=v['name'].strip(), name_src='savegarage', label=None, also=[_name(x)], plain_name=_name(x))
            # 2.1.13: a unique car of the list with this preset named only as its model (six.mics.dev's "Double T" for the
            # Crushed Velvet Double-T) takes the one-off's name; the model's name still finds it
            y = [e for e in offer.values() if e.get('unique_of') == mid and e['hash'] == m['hash'] and (e['build'].get('preset') or 0) == preset]
            if (len(y) == 1 and norm(v['name']) not in names and norm(y[0]['name'])
                    and norm(y[0]['name']) in norm(_name(m)) + ' ' + norm(m.get('label') or '')):
                offer[y[0]['id']] = dict(y[0], name=v['name'].strip(), also=list(y[0].get('also') or []) + [_name(y[0])])
            yield vid, 'offered_already'
            continue
        e = {k: m.get(k) for k in ('hash', 'maker', 'maker_src', 'road', 'picture', 'picture_source', 'picture_credit',
                                   'mod_rows', 'police_look_only')}
        stem = (v.get('picture') or {}).get('stem')
        e.update({'id': vid, 'base': mid, 'name': v['name'].strip(), 'name_src': 'savegarage', 'label': None,
                  'class': 'Unique', 'group': 'Unique', 'buildable': True, 'police_built': False, 'service': [],
                  'special_versions': [], 'police_build': None, 'unique': None, 'unique_of': mid, 'about': None,
                  'colour': None, 'base_class': m.get('class'),
                  'so_pic': stem if stem in pics else None,
                  'build': dict(b, src='savegarage', preset=preset, parts=list(parts), sure=False, donor=False,
                                note='one-off look %s (Save Garage 1.56.0 data)' % v['name'].strip() if v.get('look')
                                else 'standout %s (Save Garage 1.55.0 data, DKSus17)' % v['name'].strip())})
        yield e


def police_sub(m):
    """The Police sub-group (POLICE_SUBS) of catalog entry m, or None for a car outside the Police chip (Fire and EMS
    are in Emergency, without sub-groups)."""
    if m.get('id') in POLICE_AIR:
        return 'air'
    if m.get('class') != 'Police':
        return None
    v = m.get('variant') or {}
    if v.get('slicktop'):
        return 'slicktop'
    base = m.get('base_class') or (catalog_data()['by_id'].get(m.get('base')) or {}).get('class')
    if base in _SUB_HEAVY:
        return 'heavy'
    if base in _SUB_SUPER:
        return 'super'
    return 'patrol'


def _switches():
    """engine\\tested.json, the owner's hand-written switch file (the draft plan's: release, trials_for_users, phone_rule,
    vehicles, placements ...), as a dict; {} when it is missing, unreadable or not an object. Read on every call."""
    try:
        with open(os.path.join(_base(), 'tested.json'), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _names(v):
    return {k for k in v if isinstance(k, str)} if isinstance(v, (dict, list)) else set()


def tested():
    """Model ids the owner has tested on his PS5: the names under tested.json 'vehicles' (an object or a list). Missing or
    unreadable file: none, so every trial keeps its badge."""
    return _names(_switches().get('vehicles'))


def placements():
    """Placements the owner has tested on his PS5: the names under tested.json 'placements' (an object or a list). 'pool'
    there lifts the pool trial (a save whose car out of a garage is in the unnamed pool)."""
    return _names(_switches().get('placements'))


def phone_policy(p=None):
    """The phone-list switches, fail closed: POLICY_OFF, overridden only by valid values in p (the policy app.py passes to
    money.scan and money.patch): 'phone' True turns the list on, 'phone_rule' always 'rows' (0.8.5), 'phone_trials' True allows
    trial picks and trial placements, 'items_max' a positive int, or None for no Items refusal (the owner build)."""
    out = dict(POLICY_OFF)
    if isinstance(p, dict):
        out['phone'] = p.get('phone') is True
        # 0.8.5: always 'rows' (PS5_ROWS_PROOF: the game drops every row past the 40th); a policy's 'cars' is ignored, so
        # neither the scan's room nor patch_phone can let the list grow past 40 rows again. add_phone_cars (tools, tests)
        # still takes either rule.
        out['phone_trials'] = p.get('phone_trials') is True
        if 'items_max' in p and (p['items_max'] is None or (type(p['items_max']) is int and p['items_max'] > 0)):
            out['items_max'] = p['items_max']
    return out


def build_policy(owner_build):
    """The policy app.py passes to money.scan and money.patch. The owner build (OWNER_BUILD True): OWNER_POLICY. A user
    build: None, so the phone list is off (no scan row, every phone change refused phone_not_enabled), until
    engine\\tested.json records the base PS5 test: release.phonecars true AND at least one vehicle under 'vehicles'. Then
    rule 'rows' (always since 0.8.5: a tested.json phone_rule 'cars' is ignored, PS5_ROWS_PROOF), trials = tested.json
    trials_for_users (True only) and Items refused above ITEMS_TESTED (research_cars gaps 4; neon-tide-port.md: tested on
    the owner's PS5 first)."""
    if owner_build is True:
        return dict(OWNER_POLICY)
    t = _switches()
    release = t.get('release') if isinstance(t.get('release'), dict) else {}
    if release.get('phonecars') is not True or not tested():
        return None
    return {'phone': True, 'phone_rule': 'rows', 'phone_trials': t.get('trials_for_users') is True, 'items_max': ITEMS_TESTED}


def trial_flags(m):
    """Why a model is a trial until the owner tests it in the game, from the data: 'aircraft' (build.air: its row borrows a
    car's item and the phone names it "Flying ..."), 'police' (Neon Tide's police_built list: montagne_police, polmav,
    riot, and the police versions '<id>_police', class Police; the owner's wish badges police too, so montagne_police,
    which Neon Tide tried and marks sure, keeps a badge until tested.json lists it), 'shared' (build.donor: another
    player's shared car, Neon Tide's HTOS builds), and 'untried' (any other build Neon Tide does not mark sure; and,
    after any other flag, a model with MOD_ROWS: its tuning rows, record number and serial of its own were never tried
    in the game). Neon Tide ui.rs catalog shows AIRCRAFT / SHARED / TRIAL for the builds that are not sure (builds.rs
    Build.sure, air, donor). The badge (trial) is the first flag: the same as neon_catalog.Neon._vtrial (POLICE_TRIAL True)
    for every vehicles.json model."""
    b = m.get('build')
    if not b:
        return []                                   # not buildable: never offered, so never a trial
    out = []
    if b.get('air'):
        out.append('aircraft')
    if m.get('police_built') or m.get('class') == 'Police' or m.get('variant'):
        out.append('police')
    if b.get('donor'):
        out.append('shared')
    if (not out and not b.get('sure')) or m.get('mod_rows'):
        out.append('untried')
    return out


def trial(m, done=None):
    """The badge: None for a model the owner tested (tested()) or one with no flag, else its first flag."""
    if m['id'] in (tested() if done is None else done):
        return None
    f = trial_flags(m)
    return f[0] if f else None


def proof(m):
    """0.8.9: 'crash' for a model players report a game crash with (looks_data crash), 'ok' when the owner tested it
    (tested.json) or the game's own saves hold a car of this very version (model and preset: looks_data seen) and it has
    no trial flag (trial(): review 2, a one-off's Save Garage part list no save shows is not proven by its preset), else
    'trial'. A police look has the plain car's preset 0, so a save proves none of them."""
    L = looks_data()
    if (m.get('fam') or m.get('base') or m['id']) in L['crash']:
        return 'crash'
    if m.get('held'):                             # review 3: a Boxville 0.8.8 added (_held_entries): what changes on it is a Trial
        return 'trial'
    if m['id'] in tested() or m.get('own_only'):
        return 'ok'
    if m['build'].get('new_build') or trial(m):  # its part list is data, not a car from a save, or it has a trial flag (a
        return 'trial'                           # shared build, a part list no save shows): a Trial until the owner's test
    return 'ok' if not m.get('look') and (m['hash'], (m['build'].get('preset') or 0) & 0xffffffff) in L['seen'] else 'trial'


def _cls(m):
    if m.get('id') in POLICE_AIR:                # 0.6.5: the police helicopter is in Police
        return 'police'
    return CLASS_MAP.get(m.get('class'), 'other')


def _name(m):
    return m.get('name') or m.get('label') or m['id']


# 0.8.5 (owner: "names make them exactly as in game"): the name the game itself shows for a model. Save Garage's
# game-text names (engine/sgx, GPL-3.0, NotHGM: garagedata.MODELS' "game-text name", then gamenames.VEHICLES, both made
# from the game's own text tables): "Brigade", "Rhino Tank", "'74 Vamos", "Baller ST-D", "P-996 LAZER". vehicles.json's
# names add the maker ("Hauners Brigade") and 87 of its labels are not the game's ("Calder" is the game's "CB69").
# Display only: names in logs, receipts and checks stay _name's.
_GAME = {}


def _game_names():
    if not _GAME:
        _GAME['ok'] = True
        try:
            import garagedata, gamenames
            for t in garagedata.MODELS:
                if isinstance(t[3], str) and t[3].strip():
                    _GAME[t[1] & 0xffffffff] = t[3]
            for h, n in gamenames.VEHICLES.items():
                if isinstance(n, str) and n.strip():
                    _GAME.setdefault(int(h, 16), n)
        except Exception:              # never in a build (engine/sgx ships with it): then our own label stands in
            pass
    return _GAME


def game_name(m):
    """The game's own name of catalog entry m's model (a police, standout or unique version: its model's), else our label."""
    if not isinstance(m, dict):
        return None
    h = m.get('hash')
    # allcars (2026-12-16, the owner: one name everywhere): vehicles.json's name when it is the game's (name_src 'game',
    # tools/vehicle_names.py), so every page shows what the phone list shows
    mm = catalog_data()['by_hash'].get(h) if isinstance(h, int) else None
    if mm and mm.get('name_src') == 'game' and mm.get('name'):
        return mm['name']
    return (_game_names().get(h & 0xffffffff) if isinstance(h, int) else None) or m.get('label') or _name(m)


def air_kind(m):
    """0.8.9 (a user could not find the P-996 LAZER, which is in the class Military): 'plane' or 'helicopter' for every
    aircraft whatever its class (military, police, one-offs), else None."""
    if not (m.get('build') or {}).get('air'):
        return None
    return 'helicopter' if 'Helicopter' in (m.get('class'), m.get('base_class')) else 'plane'


def search_words(m):
    """0.8.9: the words the page's search looks in, small letters: name, the game's name, maker, the model's id, what kind of
    aircraft, and in one piece what a dash, or a space between a letter and a digit, keeps apart ('p-996' also as 'p996',
    'fcr 1000' as 'fcr1000', '300 h' as '300h')."""
    text = [_name(m), game_name(m), m.get('maker'), m.get('base') or m['id']] + list(m.get('also') or ()) + (['aircraft', air_kind(m)] if air_kind(m) else [])
    out = []
    for w in ' '.join(x for x in text if x).lower().replace('(', ' ').replace(')', ' ').replace(',', ' ').split():
        out += [x for x in (w, w.replace('-', '')) if x and x not in out]
    for x in text:
        for a, b in re.findall(r'(?=\b([a-z0-9]+)[- ]+([a-z0-9]+))', (x or '').lower()):
            if a[-1].isdigit() != b[0].isdigit():
                out.append(a + b)
    return ' '.join(dict.fromkeys(out))


def app_name(n1, n2):
    """The car's own name in the Scooter Bros app (the app's Rename: two words, NameOptions1/2), or None when it has none
    and the app shows its model's name. Words the game's lists do not hold (9 of Neon Tide's 16 "Flying" words, written
    before 0.8.5) are left out (Save Garage 1.55 vehiclenames.py, the game's 119 words, joaat-checked)."""
    import vehiclenames
    return vehiclenames.text(n1, n2)


def _garage_index():
    """{build item: index in the Garage copies catalog (money.unlocks() 'cars')}, so the page can cross-disable the two ways."""
    out = {}
    for k, c in enumerate(money.unlocks().get('cars') or []):
        out.setdefault(c.get('item') or joaat('vehiclespec_%s_base_spec_item' % c.get('model', '')), k)
    return out


# ---------------- reading a save ----------------
def _walk(blob):
    """A record's sections, as Neon Tide save.rs parse_vehicles walks them: after the 26-byte header a run of (id, length,
    flag, bytes), closed by FF FF FF FF, a footer word and 0. -> (ids or None, plate text or None, parked, footer).
    parked: the plate section (7, 8 bytes, flag 0, capitals, digits and spaces, then only NULs) is the last section."""
    n, at, ids, found = len(blob), 26, [], None
    while at + 12 <= n:
        sid, ln, fl = struct.unpack_from('<III', blob, at)
        if sid == 0xffffffff:
            if at + 12 != n:
                return None, None, False, None
            footer = struct.unpack_from('<I', blob, at + 4)[0]
            plate = parked = None
            if found:
                raw = blob[found[0]:found[0] + PLATE_LEN]
                text = raw.split(b'\0')[0]
                if all(c in b'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ' for c in text) and not raw[len(text):].strip(b'\0'):
                    plate, parked = text.decode('ascii').rstrip(), found[1]
            return ids, plate, bool(parked), footer
        if at + 12 + ln > n - 12:
            return None, None, False, None
        if sid == 7 and ln == PLATE_LEN and fl == 0:
            found = (at + 12, at + 12 + ln + 12 == n)
        ids.append(sid)
        at += 12 + ln
    return None, None, False, None


def _records(vj):
    """[{key, crc, blob, sound, model, spec, b24, layout, plate, parked, footer}] of the record list, or None when any record
    is not the known 4-member object (Neon Tide parse_vehicles reads the same 4)."""
    out = []
    for r in vj:
        if not isinstance(r, dict) or list(r) != REC_MEMBERS or r[K_REC_ONE] != 1:
            return None
        d = r[K_REC_DATA]
        if not isinstance(d, dict) or d.get('$content') != 'char_array' or not isinstance(d.get('$data'), list):
            return None
        vals, key, crc = d['$data'], r[K_REC_KEY], r[K_REC_CRC]
        if not all(isinstance(x, int) and 0 <= x <= 255 for x in vals) or not isinstance(key, int) or not isinstance(crc, int):
            return None
        blob = bytes(vals)
        sound = len(blob) >= 64 and struct.unpack_from('<I', blob, 0)[0] == len(blob) and zlib.crc32(blob) == crc & 0xffffffff
        ids, plate, parked, footer = _walk(blob) if sound else (None, None, False, None)
        out.append({'key': key & 0xffffffff, 'crc': crc, 'blob': blob, 'sound': sound,
                    'spec': struct.unpack_from('<I', blob, 16)[0] if len(blob) >= 24 else None,
                    'model': struct.unpack_from('<I', blob, 20)[0] if len(blob) >= 24 else None,
                    'b24': struct.unpack_from('<H', blob, 24)[0] if len(blob) >= 26 else None,
                    'layout': tuple(ids) if ids is not None else None, 'plate': plate, 'parked': parked, 'footer': footer})
    return out


def _containers(inv, parent_idx):
    """Per vehicle row: (item, slot, item of its own parent) of the main-list row it hangs under, or None when its parent
    index or that row is missing."""
    parents = money._data(inv.get(K_PARENTS))
    node = {r[money.K_GUID]: r for r in money._rows(inv, money.K_MAIN)}
    out = []
    for p in parent_idx:
        row = node.get(parents[p]) if 0 <= p < len(parents) else None
        if row is None:
            out.append(None)
            continue
        q = row.get(money.K_PARENT, -1)
        up = node.get(parents[q]) if isinstance(q, int) and 0 <= q < len(parents) else None
        out.append((row.get(money.K_ITEM, 0) & 0xffffffff, row.get(money.K_SLOT, 0) & 0xffffffff,
                    up.get(money.K_ITEM, 0) & 0xffffffff if up is not None else None))
    return out


def _state(inv_txt, veh_txt):
    """Everything the phone-list writer needs, read from the inventory and vehicle section texts. st['why'] is None when a
    vehicle can be added, 'layout' when anything differs from the saves examined (nothing is written then) and
    'no_street' when no vehicle is out of a garage in personal storage or the pool (Neon Tide parse_pool puts a new row
    beside the first row with a record and Properties 0; here that row must also hang in vehicle_storage_personal or the
    pool 0xd74179c5 directly under vehicle_storage, so an impounded car, Properties 0 too, is never the one)."""
    st = {'why': 'layout', 'rows': 0, 'cars': 0, 'pending': 0, 'orphans': 0, 'registry': None, 'street': None, 'home': None}
    try:
        invs = money._invs(inv_txt)
        vj = json.loads(veh_txt)
        inv = invs[0]
        if (inv.get(K_INV_ID) or 0) & 0xffffffff != LUCIA or list(vj) != [CODE] or list(vj[CODE]) != [K_VEH_BLOCK] \
                or list(vj[CODE][K_VEH_BLOCK]) != [K_RECS] or not isinstance(vj[CODE][K_VEH_BLOCK][K_RECS], list):
            return st
        if veh_txt[veh_txt.rindex(b']') + 1:].strip() != b'}}}':          # the record list closes the section
            return st
        t = inv.get(K_TABLE)
        if not isinstance(t, dict) or list(t) != COL_KEYS:
            return st
        cols = {name: money._data(t[k]) for k, name, _ in VEH_COLS}
        if any(not isinstance(v, list) for v in cols.values()) or len({len(v) for v in cols.values()}) != 1:
            return st
        for k, name, enc in VEH_COLS:
            ok = (lambda x: isinstance(x, bool)) if enc == 'b' else (lambda x: isinstance(x, int) and not isinstance(x, bool))
            if not all(ok(x) for x in cols[name]):
                return st
        n = len(cols['guid'])
        reg = money._data(inv.get(K_ITEMS))
        main_rows = len(money._data((inv.get(money.K_MAIN) or {}).get(money.K_GUID)))
        # Neon Tide parse_pool / inventory_meta: list-2 entries are exactly rows 0..n-1, list-1 entries the main rows
        if sorted(x >> 4 for x in reg if x & 15 == 2) != list(range(n)) or sum(1 for x in reg if x & 15 == 1) != main_rows:
            return st
        recs = _records(vj[CODE][K_VEH_BLOCK][K_RECS])
        if recs is None:
            return st
        cont = _containers(inv, cols['parent'])
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return st
    by_key = {}
    for r in recs:
        by_key.setdefault(r['key'], r)
    keys = [x & 0xffffffff for x in cols['key']]
    car = [bool(k) and k in by_key for k in keys]
    street = next((r for r in range(n) if car[r] and cols['prop'][r] == 0 and cont[r] is not None
                   and cont[r][0] in STREET_HOMES and cont[r][2] == VEH_STORAGE), None)      # Neon Tide parse_pool, narrowed
    plates = {r['plate'].strip() for r in recs if r['plate']}
    plates |= {_raw_plate(r['blob']) for r in recs} - {None}
    parked = [r for r in recs if r['parked']]
    flying = [r for r in range(n) if cols['nick1'][r] & 0xffffffff == NICK_FLYING]
    st.update(why=None if street is not None else 'no_street', invs=invs, cols=cols, cont=cont, rows=n, registry=len(reg),
              cars=sum(car), pending=sum(1 for k in keys if k == 0), orphans=sum(1 for r in range(n) if keys[r] and not car[r]),
              street=street, home=STREET_HOMES[cont[street][0]] if street is not None else None,
              recs=recs, by_key=by_key, row_keys=keys,
              parent=cols['parent'][street] if street is not None else None,
              radio=(cols['radio'][street] & 0xffffffff or DEFAULT_RADIO) if street is not None else None,
              items={x & 0xffffffff for x in cols['item']},
              keys={r['key'] for r in recs} | {k for k in keys if k},
              models={by_key[keys[r]]['model'] for r in range(n) if car[r]},
              plates=plates, flying=len(flying), flying_words={cols['nick2'][r] & 0xffffffff for r in flying},
              footer=struct.unpack_from('<I', parked[-1]['blob'], len(parked[-1]['blob']) - 8)[0] if parked else FOOTER_NONE)
    return st


def _raw_plate(blob):
    """The text of any plate section (7, 8 bytes, flag 0) in a record, for the uniqueness check, even when the record is
    out in the world (its plate is not the last section) or the walk above refused it."""
    at = 26
    while at + 12 <= len(blob):
        sid, ln, fl = struct.unpack_from('<III', blob, at)
        if sid == 0xffffffff or at + 12 + ln > len(blob):
            return None
        if sid == 7 and ln == PLATE_LEN and fl == 0:
            return blob[at + 12:at + 20].split(b'\0')[0].decode('latin-1').strip() or None
        at += 12 + ln
    return None


def _owned(m, st):
    """One owned test for both ways (phone list and Garage copies): the model is on the player's list when a listed record
    has it (Neon Tide Save::owns_model) or any row names one of its items, pending rows too (Neon Tide with_edits refuses
    an item the table already lists): its base spec items, its build's item, and the items of its service specs (a row
    naming vehiclespec_<id>_police_spec_item is that model too). A police version '<id>_police' is the same model as
    <id>: one owned, both are. The game itself keeps duplicates (the donor save has 3 Emerus); the one-of-each rule is
    Neon Tide's."""
    if m['hash'] in st['models']:
        return True
    bid = m.get('base') or m['id']
    base = catalog_data()['by_id'].get(bid) or m
    mine = {joaat('vehiclespec_%s_base_spec_item' % bid), joaat('vehiclespec_%s_base_spec' % bid)}
    mine |= {s['item'] & 0xffffffff for s in base.get('service') or [] if type(s.get('item')) is int}
    for x in (m, base):
        if (x.get('build') or {}).get('item') is not None:
            mine.add(x['build']['item'])
    return bool(mine & st['items'])


def _own_version(m, st):
    """0.7.7 (the owner, 2026-12-07: "this shows owned but where?! i see the normal one not the police one"): for a version
    of a model (a police look, a unique car, a police configuration: an entry with 'base'), whether the save has that very
    version. 0.8.9: for the plain car too, and by _version_of, so a changed car is still the version it was."""
    if m.get('own_only'):                         # _extra_entry makes one only for a save that has the car
        return True
    if not st.get('row_keys') or st.get('cols') is None or m['id'] not in catalog_data()['offer'] and not m.get('fam'):
        return _owned(m, st)
    if m['id'] in _versions(st).values():
        return True
    # a pending row (granted, not built yet: no record to read the parts from) that names one of the model's items could
    # be this version: counted as this version, so nothing is added twice before the game builds it. A row of another
    # model's record that names one (an aircraft's borrowed item) counts for the plain car, as before
    bid = m.get('base') or m['id']
    base = catalog_data()['by_id'].get(bid) or m
    mine = {joaat('vehiclespec_%s_base_spec_item' % bid), joaat('vehiclespec_%s_base_spec' % bid)}
    mine |= {x['item'] & 0xffffffff for x in base.get('service') or [] if type(x.get('item')) is int}
    mine |= {x['build']['item'] for x in (m, base) if (x.get('build') or {}).get('item') is not None}
    for r, k in enumerate(st['row_keys']):
        if st['cols']['item'][r] & 0xffffffff in mine:
            rec = st['by_key'].get(k) if k else None
            if rec is None or (not m.get('base') and rec['model'] != m['hash'] and rec['model'] not in _kin(m['hash'])):
                return True
    return False


def _kin(h):
    """The model hashes the game keeps as variants of model h (the Elegy's widebody): cars of their own, not this one."""
    cat = catalog_data()
    return {x for x, v in car_parts.load(_base())['extra'].items() if v['base'] == (cat['by_hash'].get(h) or {}).get('id')}


FEW_OWN = 8


def _version_of(rec, preset):
    """0.8.9: the offered entry (the plain car, a unique car, a police look) a car is a version of, or None when its model is
    not offered. Up to 0.8.8 only a car still holding every part of the version counted as one, so a police car with one
    part changed read as the plain car and could be added a second time. Now: the build itself (_entry_of); else the
    row's OriginalPresets (a unique car keeps it, whatever is changed on it; both forms, preset_old); else, for the
    police looks (preset 0 like the plain car), the one whose own parts (those the model's stock list does not have: light
    bar, markings) the car still has for the most part: more than half of them, and all of them when they are only a few
    (the ambulance's configuration 4 has 4, and a plain ambulance can have some of those); else the model's plain entry.
    Review 2: a car of one of the model's service specs (the game's own Aleutians and '19 Buffalos) is read like one of its
    build's spec, and a car whose spec fits no entry is the plain entry (as _model_id); the stock list is looks_data's
    (Save Garage GAME_STOCK) when the model has one, else the plain build; a look whose paint job (livery) the car does
    not carry is not that look (a plain Coquette D10 or a Tempesta on other rims shares many plain words with the police
    look), and with no stock list only a look with its paint job on the car is read from parts (the police Coquette D10:
    the model has no plain entry); and a row with a preset no entry has is no police look
    (their preset is 0: in the owner's 321 saves every car read as one by its parts has 0, but 6 Tempestas with 33a36a69).
    Review 3: a look with no paint job (tempesta_pv22, buffalo6_pv7, gauntlet4_pv14, buffalo_pv3) is read only by the words
    that mark it, those no plain or one-off build of its model has, and by its own wheel (72 of the slicktop Tempesta's 80
    own words are on the Tempesta's one-offs: 9 count, so a plain Tempesta with those 72 is no slicktop, and a slicktop
    on new wheels still is one); and a model with no stock list and no plain car (the Coquette D10) takes as its stock
    what all its police configurations share, so each one's own words are those the other has not (configuration 12,
    with no paint job, is read by those). Over the 369 saves read before (3909 rows), every row reads as before."""
    e = _entry_of(rec, preset)
    if e is not None and (not preset or _preset_is(e, preset)):
        return e
    cat = catalog_data()
    hits = [x for x in cat['offer'].values() if x['hash'] == rec['model'] and rec['spec'] in _specs_of(x)]
    plain = _plain_of(rec['model'])
    if not hits:
        return e or plain
    if preset:
        x = next((x for x in hits if _preset_is(x, preset)), None)
        if x is not None:
            return x
    if e is not None:
        return e
    have = set(_parts_of(rec['blob']) or ())
    mid = (cat['by_hash'].get(rec['model']) or {}).get('id')
    looks = [x for x in hits if x.get('look')] if not preset else []
    stock = set((looks_data()['stock'].get(mid) or [None])[0] or ((plain or {}).get('build') or {}).get('parts') or ())
    shared = not stock and len(looks) > 1
    if shared:
        stock = set.intersection(*(set(x['build']['parts']) for x in looks))
    rd = rims_data()
    livery, rims = rd['liveries'].get(mid, set()), rd['rims']
    best, top, plain_words = None, 0.5, None
    for x in looks:
        parts = set(x['build']['parts'])
        own = parts - stock - PLATE_TEXT_WORDS
        lv = parts & livery
        if lv:
            if not lv <= have:                        # its paint job is not on the car
                continue
        elif not shared:                              # (shared: its own words are what the other configuration has not)
            if not stock:
                continue
            if plain_words is None:                   # every word of the model's builds that are no police look
                plain_words = set().union(*(set(y['build']['parts']) for y in cat['offer'].values() if y['hash'] == rec['model'] and not y.get('look')))
            # review 3: no paint job: only the words that mark the look (no plain or one-off build of the model has them)
            # and its own wheel count
            own = (own - plain_words) | {p for p in own if p in rims and not _is_cover(rims[p])}
        share = len(own & have) / len(own) if own else 0
        if share > top and (len(own) >= FEW_OWN or share == 1):
            best, top = x, share
    return best if best is not None else plain


def _specs_of(x):
    """Review 2: the specs a car of entry x's model is written with: its build's and the model's service specs."""
    m = catalog_data()['by_hash'].get(x['hash']) or x
    return {x['build']['spec']} | {s['spec'] & 0xffffffff for s in m.get('service') or () if type(s.get('spec')) is int}


def _plain_of(h):
    """Review 2: the offered plain entry of model hash h (the model's own id), or None."""
    cat = catalog_data()
    return cat['offer'].get((cat['by_hash'].get(h) or {}).get('id'))


def _held_of(rec, preset):
    """Review 2: the entry a car of a model withheld for no_wheels is (a Boxville or a Cherry Popper Boxville added by 0.8.8,
    before that rule): the one whose preset its row holds, else the model's plain one; None for any other car."""
    if rec is None or _plain_of(rec['model']) is not None:
        return None
    held = [x for x in catalog_data()['held'].values() if x['hash'] == rec['model']]
    mid = (catalog_data()['by_hash'].get(rec['model']) or {}).get('id')
    return next((x for x in held if preset and x['id'] != mid and _preset_is(x, preset)), None) \
        or next((x for x in held if x['id'] == mid), None)


def _held_entries(st):
    """Review 2: own_only catalog entries for the cars of a model withheld for no_wheels the save has, so the Car Studio can
    change their plate (a Trial: proof 'trial'); never offered as a new car (pick_entry does not know them). Review 3: no
    wheel goes on one: a rim added alone, as the last part, gave the owner's 0.6.1 test car no tyres (save_doctor), and no
    data ties a rim to the Boxville. A rim tune on one is refused (no_wheels_replace): Replace swaps it for a new car."""
    out = {}
    for r, k in enumerate(st['row_keys']):
        x = _held_of(st['by_key'].get(k) if k else None, _row_preset(st, r))
        if x is not None:
            out.setdefault(x['id'], dict(x, own_only=True, held=True, fam=x.get('base') or x['id']))
    return list(out.values())


def _preset_is(e, preset):
    b = e['build']
    return preset & 0xffffffff in {(b.get('preset') or 0) & 0xffffffff, (b.get('preset_old') or b.get('preset') or 0) & 0xffffffff}


def _versions(st):
    """{row: the id of the offered entry that car is (_version_of)} for every row with a record. Read once per state."""
    if 'versions' not in st:
        out = {}
        for r, k in enumerate(st['row_keys']):
            rec = st['by_key'].get(k) if k else None
            e = _version_of(rec, _row_preset(st, r)) if rec is not None else None
            if e is not None:
                out[r] = e['id']
        st['versions'] = out
    return st['versions']


def _extra_entry(h, st):
    """0.8.9: the catalogue entry of a body variant the save has and the list cannot add (the Elegy's GTA+ widebody: the game
    keeps it as a model of its own), so the page can change it in the Car Studio; None when the save has none."""
    v = car_parts.load(_base())['extra'][h]
    base = catalog_data()['by_id'].get(v['base'])
    rec = next((st['by_key'][k] for k in st['row_keys'] if k and k in st['by_key'] and st['by_key'][k]['model'] == h), None)
    parts = _parts_of(rec['blob']) if rec is not None else None
    if base is None or not parts:
        return None
    e = {k: base.get(k) for k in ('maker', 'maker_src', 'road', 'picture', 'picture_source', 'picture_credit', 'class', 'group')}
    e.update({'id': v['id'], 'hash': h, 'fam': v['base'], 'name': '%s (%s)' % (_name(base), v['suffix']), 'name_src': base.get('name_src'),
              'label': None, 'buildable': False, 'service': [], 'own_only': True,
              'build': {'spec': rec['spec'], 'item': joaat('vehiclespec_%s_base_spec_item' % v['base']), 'parts': parts, 'sure': False}})
    return e


def _plain_only(m, st):
    """2.1.13 (a user: "Seems like the Truth & Justice Caracara is still not on the vehicle list"): for a plain card that is
    a one-off (plain_name: _merge_same, _standouts), whether the save's cars of it are all the plain car: built cars whose
    row has another preset than the one-off's (23 Caracara 4x4s with preset 0 in the owner's saves). Up to 2.1.12 such a car
    made the card the plain car, owned, so the one-off had no card a save with a plain one could add. Now the card stays the
    one-off: "You own the normal one", and it comes as a second car of the model (a Trial), as a unique car does (_base_only).
    False with a car of the one-off's preset, a row not built yet or one whose preset is not read (counted as this car, so
    nothing comes twice), and for every other card."""
    if not m.get('plain_name') or m.get('base') or m['id'] not in PLAIN_BESIDE or not st.get('row_keys') or st.get('cols') is None:
        return False
    rows = {r for r, i in _versions(st).items() if i == m['id']}
    if not rows:
        return False
    for r in rows:
        pr = _row_preset(st, r)
        if pr is None or (pr and _preset_is(m, pr)):
            return False
    mine = {joaat('vehiclespec_%s_base_spec_item' % m['id']), joaat('vehiclespec_%s_base_spec' % m['id'])}
    mine |= {x['item'] & 0xffffffff for x in m.get('service') or [] if type(x.get('item')) is int}
    mine |= {m['build']['item']} if m['build'].get('item') is not None else set()
    for r, k in enumerate(st['row_keys']):                 # as _own_version: a row not built yet, or another model's
        if r in rows or st['cols']['item'][r] & 0xffffffff not in mine:
            continue
        rec = st['by_key'].get(k) if k else None
        if rec is None or (rec['model'] != m['hash'] and rec['model'] not in _kin(m['hash'])):
            return False
    return True


def _plain_entries(st):
    """2.1.13: own_only catalog entries for the plain cars of a model whose card is a one-off that comes beside them
    (PLAIN_BESIDE, _plain_only: a save with plain Caracara 4x4s, no Truth & Justice Caracara): '<id>_plain', the model's plain
    name and picture, its cars' copies for the Car Studio and Car Editor (My cars, as the Elegy's widebody: _extra_entry);
    never offered as a new car (pick_entry does not know it). The card itself is then not owned and has no copies."""
    out = []
    for i in sorted(PLAIN_BESIDE):
        m = catalog_data()['offer'].get(i)
        if m is not None and _plain_only(m, st):
            out.append(dict(m, id=i + PLAIN_SUFFIX, name=m['plain_name'], name_src=m.get('name_src'), plain_name=None, also=[],
                            so_pic=None, about=None, colour=None, own_only=True, fam=i))
    return out


def plain_of_id(i):
    """2.1.13: the offered entry an id of the page names: the entry itself, or for '<id>_plain' (_plain_entries) its card."""
    off = catalog_data()['offer']
    if not isinstance(i, str):
        return None
    return off.get(i) or (off.get(i[:-len(PLAIN_SUFFIX)]) if i.endswith(PLAIN_SUFFIX) and i[:-len(PLAIN_SUFFIX)] in PLAIN_BESIDE else None)


def _base_only(m, st):
    """0.7.7: a version whose model the save has only as another version (the normal Tempesta, not the police one). The
    page says "You own the normal one", and with trials on it can be added as a second car of that model (Trial: the game
    keeps two cars of one model, the donor save has 3 Emerus, but a second copy from this editor is untested on a PS5)."""
    return bool(m.get('base')) and _owned(m, st) and not _own_version(m, st)


def _mod_rows(model):
    """Neon Tide builds.rs MOD_ROWS of a model hash: [(item, slot, flag)] written under a new vehicle of that model
    (save.rs added_rows), or None. The tempesta's 27."""
    return catalog_data()['mod_rows'].get(model)


# 1.2.7 TRUNKS OF ADDED CARS (Save Garage garage.py TRUNKS OF ADDED CARS 1.57.0, POLICE TRUNKS 1.59.1, TRUNKLESS MODELS
# 1.60.0; his #136 PS5 test: a standout without this row gave a stowed bag back, with it the bag stayed; #283: with no row
# the trunk count climbs and items past the second can't be taken out). The game writes one main-list row under the cars it
# makes: vehicle_trunk_storage_<n> at slotid_trunk, quantity 1, not equipped (2,154 of 2,370 game rows on this PC say
# False), nothing under it until a bag goes in. Up to 1.2.6 the phone list wrote it only for the Tempesta (its MOD_ROWS)
# and the game never adds it later (232 of our rows on this PC, 18 with a trunk, all Tempesta).
TRUNK_SLOT = joaat('slotid_trunk')
TRUNK_ITEM = {n: joaat('vehicle_trunk_storage_%d' % n) for n in (2, 4, 6, 10)}   # the game's own sizes (no 16 on an add)
TRUNK_SIZE_OF = {v: n for n, v in TRUNK_ITEM.items()}
_SG_TRUNK = {}


def trunk_size(model):
    """The trunk size (2, 4, 6 or 10) the game gives a model hash, or 0 for none: Save Garage's MODELS 'trunk' (vendored
    sgx/garage.py: garagedata, then garagetrunks SEEN / GAME / TYPE / ESTIMATE), and the standouts' 6 for the Kamacho and the
    Caracara (STANDOUT_TRUNK_6, #136). 0 for bikes, boats, aircraft, the military and emergency vehicles (TRUNKLESS MODELS:
    a trunk row there does nothing in the game). A police version gets its model's own size (POLICE TRUNKS)."""
    if not _SG_TRUNK:
        import garage as sg
        _SG_TRUNK.update({mh: (m.get('trunk') or 0) for mh, m in sg.MODELS.items()})
        for mh in sg.STANDOUT_TRUNK_6:
            _SG_TRUNK[mh] = _SG_TRUNK.get(mh) or 6
    n = _SG_TRUNK.get(model & 0xffffffff, 0)
    return n if n in TRUNK_ITEM else 0


def _trunk_row(model):
    """(item, slot, flag) of the trunk row a new car of this model gets, or None (trunk_size 0)."""
    n = trunk_size(model)
    return (TRUNK_ITEM[n], TRUNK_SLOT, False) if n else None


def _child_rows(model):
    """The main-list rows _add_phone_cars writes under a new car of this model: Neon Tide's MOD_ROWS where the model has
    them (the Tempesta's 26 hold its trunk already), else its trunk row (1.2.7), else none."""
    mr = _mod_rows(model)
    if mr is not None:
        return list(mr)
    t = _trunk_row(model)
    return [t] if t else []


def _is_trunk_only(model, got):
    """True when got ([(item, slot, qty, flag)] under a car of a model without MOD_ROWS) is exactly the trunk row an add
    of 1.2.7 writes for it."""
    t = _trunk_row(model)
    return t is not None and got == [(t[0] & 0xffffffff, t[1] & 0xffffffff, 1, t[2])]


def items_add(m):
    """The Items one pick of offered entry m adds to Lucia's registry: its vehicle row, and each main-list row under it
    (_child_rows: Neon Tide MOD_ROWS, save.rs added_rows, or since 1.2.7 the trunk row), so 27 for a Tempesta, plain or
    police, 2 for a car with a trunk and 1 for a bike, boat or aircraft. The count _add_phone_cars writes ('items' in its
    log); catalog() gives it per entry as itemsAdd, so a basket can be counted the way the save gets it."""
    return 1 + len(_child_rows(m['hash']))


def _number(key, model):
    """The record number (bytes 24-25) of a vehicle this module writes: the halves of its key xor'ed ((key >> 16) ^ key,
    16 bits), 1 for 0 (Neon Tide save.rs with_edits' rule). 0.8.3 (car audit, Save Garage RED TAG: every record the game
    wrote has a non-zero number, 140 of 140) for every model; up to 0.8.2 only a model with MOD_ROWS got one."""
    return ((key >> 16) ^ key) & 0xffff or 1


def _old_number(key, model):
    """The number 0.8.2 and before wrote (0 for a model without MOD_ROWS): such cars are still ours."""
    return _number(key, model) if _mod_rows(model) is not None else 0


def _tree(st):
    """Inventory 0's rows by the ParentGuids index they hang under, in every list (the main list, the vehicle table ...):
    {'parents', 'under': {index: [(list key, row)]}, 'main': {main-list column: values}}. Read once per state."""
    if 'tree' not in st:
        inv = st['invs'][0]
        under = {}
        for lk in money.LISTS:
            for r, p in enumerate(money._data((inv.get(lk) or {}).get(money.K_PARENT))):
                under.setdefault(p, []).append((lk, r))
        st['tree'] = {'parents': money._data(inv.get(K_PARENTS)), 'under': under,
                      'main': {c: money._data((inv.get(money.K_MAIN) or {}).get(c)) for c in MAIN_COLS}}
    return st['tree']


def _rows_under(st, r):
    """What hangs under vehicle row r: (its ParentGuids index, [(item, slot, qty, flag, guid, main row)] of the main-list
    rows under it in list order). (None, []) when its guid is not in ParentGuids; (index, None) when it is there more
    than once or a row of another list hangs under it."""
    t = _tree(st)
    g = st['cols']['guid'][r]
    at = [i for i, x in enumerate(t['parents']) if x == g]
    if not at:
        return None, []
    rows = t['under'].get(at[0], [])
    if len(at) > 1 or any(lk != money.K_MAIN for lk, _ in rows):
        return at[0], None
    m = t['main']
    return at[0], [(m[money.K_ITEM][x] & 0xffffffff, m[money.K_SLOT][x] & 0xffffffff, m[money.K_QTY][x], m[money.K_FLAG][x],
                    m[money.K_GUID][x], x) for _, x in rows]


def _armed_look(m):
    """2.1.10: the weapon mounts of an Armed version (garage_air.weapon_mounts) that pick m's look holds ({} for a pick that
    is not a look, or holds none): an Armed version, or a turret build of another car (garage_air.EXTRA)."""
    if not (m.get('custom') or {}).get('look'):
        return frozenset()
    try:
        from . import garage_air
    except ImportError:                           # never in a build (engine/garage_air.py ships with it)
        return frozenset()
    return frozenset(m['build']['parts']) & garage_air.weapon_mounts()


def _dup_version(m, st, allow_trials):
    """Whether the save already has pick m, as _add_phone_cars refuses it: that very version (or, Trials off, the model).
    2.1.10 (Trial): an armed look is not the plain car it is built on, so a save with a plain Caracara 4x4 takes the turret
    one as a second car of that model; refused only when a car of that model in the save already holds one of its weapon
    mounts (never the same armed car twice). The owner, 2026-12-19: "just add both of them" (garage_air.EXTRA)."""
    if _owned(m, st) and not allow_trials:
        return True
    if not _own_version(m, st):
        return False
    # 2.1.13: the one-off beside plain cars of its model (Trial, _plain_only); a plain look of it (preset 0) is a plain car
    if allow_trials and (m['build'].get('preset') or 0) and _plain_only(m, st):
        return False
    w = _armed_look(m) if allow_trials else frozenset()
    if not w:
        return True
    return any(r.get('model') == m['hash'] and set(_parts_of(r['blob']) or ()) & w for r in st.get('recs') or [])


def _parts_of(blob):
    """Section 1 of a record as build_record writes it (id 1, length 4 * (n + 1), flag 0, n, then n parts): the parts,
    or None when the record does not start that way."""
    if len(blob) < 42:
        return None
    sid, ln, fl, n = struct.unpack_from('<IIII', blob, 26)
    if sid != 1 or fl != 0 or ln != 4 * (n + 1) or 42 + 4 * n > len(blob):
        return None
    return list(struct.unpack_from('<%dI' % n, blob, 42))


def _entry_of(rec, preset=None):
    """The offered entry (a model, or a police version '<id>_police') whose build wrote this record: the same model, spec
    and section-1 parts (minus OMITTED_PART, as written). The plain and the police Tempesta share model and spec: their
    parts tell them apart. 0.8.4: entries with the very same parts (a standout or unique car that differs from its plain
    model only by its preset: the Midnight Sun Avarus, the Midsummer Erode) are told apart by the row's OriginalPresets
    when preset is given (_row_preset): the one whose build writes that preset (0 for none), else the first as before.
    None when no build matches."""
    hits = [e for e in catalog_data()['offer'].values() if e['hash'] == rec['model'] and e['build']['spec'] == rec['spec']]
    parts = _parts_of(rec['blob']) if hits else None
    parts = _no_tracker_parts(parts) if parts is not None else None      # cars added before 2026-12-05 carry one
    parts = _no_plate_words(parts) if parts is not None else None       # 0.8.3: written without them
    same = [e for e in hits if parts == _no_plate_words([p for p in e['build']['parts'] if p != OMITTED_PART])]
    if len(same) > 1 and preset is not None:
        exact = [e for e in same if _preset_is(e, preset)]
        if exact:
            return exact[0]
    return same[0] if same else None


def _row_preset(st, r):
    """0.8.4: row r's OriginalPresets (unsigned), or None when the column is not read."""
    v = (st.get('cols') or {}).get('preset')
    return v[r] & 0xffffffff if v is not None and 0 <= r < len(v) else None


# Personal home (2026-12-03, the owner's PS5): 18 cars put under the pool (a save with no car in personal storage) did not
# show in Scooter Bros. The game keeps one car in the pool, never out; the phone list is personal storage. Every save has
# a vehicle_storage_personal row under vehicle_storage, even when no car hangs there (then its guid is not in
# ParentGuids yet). So a new phone car goes under personal storage, never under the pool: an empty personal storage
# gets its ParentGuids entry first (placement 'personal_empty', a trial until tested.json 'placements' lists it).
def _personal_home(st):
    """(ParentGuids index or None, guid) of the one vehicle_storage_personal row hanging directly under vehicle_storage;
    None when there is no such single row, or its guid is in ParentGuids more than once."""
    t = _tree(st)
    m, par = t['main'], t['parents']
    guids, items, ups = m[money.K_GUID], m[money.K_ITEM], m[money.K_PARENT]
    storage = {guids[y] for y in range(len(guids)) if items[y] & 0xffffffff == VEH_STORAGE}
    hits = [x for x in range(len(guids)) if items[x] & 0xffffffff == PERSONAL and 0 <= ups[x] < len(par) and par[ups[x]] in storage]
    if len(hits) != 1:
        return None
    g = guids[hits[0]]
    at = [i for i, v in enumerate(par) if v == g]
    if len(at) > 1:
        return None
    return (at[0] if at else None, g)


def _placement(st):
    """Where new phone-list rows go: 'personal' (beside a personal car), 'personal_empty' (a save whose street car is in
    the pool: personal storage, given a ParentGuids entry when it has none), 'pool' (no usable personal storage)."""
    if st.get('home') == 'pool' and _personal_home(st) is not None:
        return 'personal_empty'
    return st.get('home')


def _pool_added(st):
    """Rows an editor put under the pool: in the pool, with a record, and every fixed value _add_phone_cars writes (the
    game's own pool car is never out). These are the cars Scooter Bros does not show."""
    cols, out = st['cols'], []
    for r in range(st['rows']):
        c = st['cont'][r]
        if c is None or c[0] != POOL or c[2] != VEH_STORAGE or st['row_keys'][r] not in st['by_key']:
            continue
        if (cols['slot'][r] & 0xffffffff == SLOT_VEHICLE_0 and cols['out'][r] is True and cols['bits'][r] in (ROW_FIXED['bits'], OLD_BITS)
                and cols['owner'][r] == 0 and cols['prop'][r] == 0 and cols['spot'][r] == 0 and cols['modshop'][r] == 0):
            out.append(r)
    return out


def pool_fix_count(inv_txt, veh_txt):
    """How many added cars sit in the pool and can move to personal storage (0: nothing to do)."""
    st = _state(inv_txt, veh_txt)
    if not st.get('cols') or _personal_home(st) is None:
        return 0
    return len(_pool_added(st))


def move_to_personal(inv_txt, veh_txt):
    """Move the added cars out of the pool into personal storage (their Parent cell only; personal storage gets its
    ParentGuids entry when it has none) -> (inventory text, cars moved). Read back: only those cells and that entry change."""
    st = _state(inv_txt, veh_txt)
    if not st.get('cols'):
        return inv_txt, 0
    ph, rows = _personal_home(st), _pool_added(st)
    if ph is None or not rows:
        return inv_txt, 0
    idx, g = ph
    par_n = len(money._data(st['invs'][0].get(K_PARENTS)))
    to = par_n if idx is None else idx
    txt = inv_txt
    s_, e_ = money._list_bounds(txt, 0, K_TABLE)
    col = VEH_COLS[1][0]
    k = txt.find(b'"%s":' % col.encode(), s_, e_)
    a = txt.find(b'[', k, e_) if k >= 0 else -1
    q = txt.find(b']', a, e_) if a >= 0 else -1
    if q < 0:
        raise SaveError('layout_changed')
    toks = txt[a + 1:q].split(b',')
    if len(toks) != st['rows']:
        raise SaveError('layout_changed')
    for r in rows:
        if toks[r].strip() != b'%d' % st['cols']['parent'][r]:
            raise SaveError('verify_failed')
        toks[r] = b'%d' % to
    txt = txt[:a + 1] + b','.join(toks) + txt[q:]
    if idx is None:
        txt = money._append(txt, 0, K_PARENTS, b'%d' % g)
    st2 = _state(txt, veh_txt)                    # read back
    old, new = st['cols'], st2['cols']
    ok = st2.get('cols') and st2['rows'] == st['rows'] and all(
        new[c][r] == old[c][r] for c in old for r in range(st['rows']) if not (c == 'parent' and r in rows))
    ok = ok and all(new['parent'][r] == to and st2['cont'][r] is not None and st2['cont'][r][0] == PERSONAL for r in rows)
    par2 = money._data(st2['invs'][0].get(K_PARENTS))
    ok = ok and par2[:par_n] == money._data(st['invs'][0].get(K_PARENTS)) and len(par2) == par_n + (idx is None)
    if not ok:
        raise SaveError('verify_failed')
    return txt, len(rows)


def _pool_trial(st):
    """The new rows would go under the unnamed pool, and tested.json 'placements' does not list 'pool' yet."""
    where = _placement(st)
    return where in ('pool', 'personal_empty') and where not in placements()


def _room(st, rule, items_max=None):
    """How many vehicles fit: the 40 under the rule, and no more than items_max - Items when a ceiling is given."""
    if st['why'] is not None:
        return 0
    room = max(0, LIMIT - (st['rows'] if rule == 'rows' else st['cars']))
    if items_max is not None:
        room = min(room, max(0, items_max - st['registry']))
    return room


def _summary(st, rule, items_max=None, allow_trials=True):
    cat = catalog_data()
    used = st['rows'] if rule == 'rows' else st['cars']
    open_ = st['why'] is None
    pool = open_ and _pool_trial(st)
    why = st['why'] or ('catalog' if not cat['ok'] else 'full' if used >= LIMIT else
                        'items' if items_max is not None and st['registry'] >= items_max else
                        'pool_untested' if pool and not allow_trials else None)
    return {'rows': st['rows'], 'cars': st['cars'], 'pending': st['pending'], 'orphans': st['orphans'], 'limit': LIMIT,
            'rule': rule, 'room': _room(st, rule, items_max) if why is None else 0, 'why': why, 'itemsNow': st['registry'],
            'itemsMax': items_max, 'itemsTested': ITEMS_TESTED,
            'itemsOver': open_ and st['registry'] >= ITEMS_TESTED,   # one more vehicle goes above the most seen loading
            'street': st['street'] is not None, 'placement': _placement(st), 'placementTrial': bool(pool)}


def _sections(b):
    ents, secs, gaps, head, tail = money._load(b)
    return ents, secs, gaps, head, tail, money._sec(ents, SEC_INV), money._sec(ents, SEC_VEH)


def phone_state(b, rule='rows', items_max=None, allow_trials=True):
    """Counts and room of the phone list in save b: {rows, cars, pending, orphans, limit, rule, room, why, itemsNow,
    itemsMax, itemsTested, itemsOver, street, placement, placementTrial}. why: None, 'layout', 'no_street', 'full', 'items',
    'pool_untested' (trials not allowed, the pool not tested yet) or 'catalog'. room = min(40 - used, items_max - Items)."""
    _rule(rule)
    _, secs, _, _, _, i_inv, i_veh = _sections(b)
    return _summary(_state(secs[i_inv], secs[i_veh]), rule, items_max, allow_trials)


def phone_items(ents, secs, policy=None):
    """The one summary row for money.scan (the draft plan's 'phonecars' slot row), only when the policy turns the phone
    list on (phone_policy; fail closed: no policy, no row). value = table rows, max = rows + room under the policy's rule
    and Items ceiling; also rows, cars, pending, roomRows, roomCars (each rule, same ceiling), rule, room, why (None,
    'layout', 'no_street', 'full', 'items' or 'pool_untested'), itemsNow, itemsMax, itemsOver, placement, placementTrial.
    No row when the catalog is missing or the save has no inventory or vehicle section. A change is {src:'phone', inv:0,
    idx:0, value, newValue: value + len(pick), pick:[ids]}."""
    pol = phone_policy(policy)
    if not pol['phone'] or not catalog_data()['ok']:
        return []
    try:
        st = _state(secs[money._sec(ents, SEC_INV)], secs[money._sec(ents, SEC_VEH)])
    except SaveError:
        return []
    s = _summary(st, pol['phone_rule'], pol['items_max'], pol['phone_trials'])
    shut = st['why'] is not None or (s['placementTrial'] and not pol['phone_trials'])
    rr, rc = (0, 0) if shut else (_room(st, 'rows', pol['items_max']), _room(st, 'cars', pol['items_max']))
    return [{'src': 'phone', 'inv': 0, 'idx': 0, 'kind': 'phonecars', 'name': 'Vehicles for the phone list',
             'value': st['rows'], 'max': st['rows'] + s['room'], 'rows': st['rows'], 'cars': st['cars'],
             'pending': st['pending'], 'roomRows': rr, 'roomCars': rc, 'rule': pol['phone_rule'], 'room': s['room'],
             'why': s['why'], 'itemsNow': st['registry'], 'itemsMax': pol['items_max'], 'itemsOver': s['itemsOver'],
             'placement': s['placement'], 'placementTrial': s['placementTrial']}]


def _where(inv, st):
    """Per row: where the vehicle is, from the main-list row it hangs under: 'personal', 'exclusive', 'pool', 'garage' (with
    N of garage_0N), 'impound' (a slotid_garage row, garage_0N or the impound's own garage 0x46e1135f, under
    garage_container_impound or garage_container_impound_ambient; N when it is a garage_0N) or 'other'."""
    out = []
    for c in st['cont']:
        item, slot, up = c if c is not None else (None, None, None)
        if item == PERSONAL:
            out.append(('personal', None))
        elif item == EXCLUSIVE:
            out.append(('exclusive', None))
        elif item == POOL:
            out.append(('pool', None))
        elif up in money.IMPOUND and (item in money.GARAGES or slot == SLOT_GARAGE):
            out.append(('impound', money.GARAGES.get(item)))
        elif item in money.GARAGES:
            out.append(('garage', money.GARAGES[item]))
        else:
            out.append(('other', None))
    return out


def _model_name(model, spec):
    """(model or None, name) for a record: Neon Tide save.rs vehicle_name (a police or other service spec says so; a body
    variant such as the Elegy widebody is named after its base spec)."""
    cat = catalog_data()
    m = cat['by_hash'].get(model)
    if m is not None:
        svc = cat['service'].get(spec)
        return m, ('%s (%s)' % (_name(m), svc[1]) if svc and svc[0] is m else _name(m))
    base = cat['by_spec'].get(spec)
    if base is not None:
        return base, '%s (%s)' % (_name(base), cat['variants'].get(model, 'variant'))
    return None, 'Unknown vehicle %08X' % (model or 0)


def _item_name(item):
    """(model or None, name) for a row without a record, by its item: a build's item, vehiclespec_<id>_base_spec_item or
    vehiclespec_<id>_base_spec (Neon Tide Save::pending), or a service build's item ('<name> (police)')."""
    cat = catalog_data()
    m = cat['by_item'].get(item)
    if m is not None:
        return m, _name(m)
    for mm in cat['models']:
        for s in mm.get('service') or []:
            if s.get('item') == item:
                return mm, '%s (%s)' % (_name(mm), s.get('kind'))
    return None, 'Unknown vehicle %08X' % item


def _ours(st, r, any_plate=False):
    """True when row r and its record are unchanged since this module wrote them: the row's fixed cells (ROW_FIXED, every
    one), and a sound record laid out REC_LAYOUT with bytes 24-25 = _number (0, or for a model with MOD_ROWS the number
    from its key) and our plate prefix, joined 1:1 by its key; for a model with MOD_ROWS also exactly those rows under it,
    in order, and nothing else. These guards see changes, not saves: a game save that kept every one of them (as it kept
    the NV nimbus row's fixed cells) would still read as ours. Only such rows are ever removed."""
    cols, key = st['cols'], st['row_keys'][r]
    rec = st['by_key'].get(key) if key else None
    if rec is None or not rec['sound'] or rec['layout'] != REC_LAYOUT or rec['b24'] not in (_number(key, rec['model']), _old_number(key, rec['model'])) \
            or not (any_plate or (rec['plate'] or '').startswith(PLATE_PREFIX)):
        return False
    if sum(1 for x in st['recs'] if x['key'] == key) != 1 or sum(1 for k in st['row_keys'] if k == key) != 1:
        return False
    if not all(_norm(cols[name][r], enc) == _norm(ROW_FIXED[name], enc) for _, name, enc in VEH_COLS if name in ROW_FIXED
               and name != 'bits') or cols['bits'][r] not in (ROW_FIXED['bits'], OLD_BITS):
        return False
    want = _mod_rows(rec['model'])
    if want is None:                            # 1.2.7: nothing under it (an add before 1.2.7), or exactly its trunk row
        _, got = _rows_under(st, r)
        return got == [] or (got is not None and _is_trunk_only(rec['model'], [x[:4] for x in got]))
    _, got = _rows_under(st, r)
    if got is None:
        return False
    got = [x[:4] for x in got]
    before = catalog_data().get('mod_rows_before', {}).get(rec['model'])   # a car added before 2026-12-05 (tracker row)
    return got == [(i, s, 1, f) for i, s, f in want] or bool(before) and got == [(i, s, 1, f) for i, s, f in before]


def _removable(st, r, parents):
    """_ours, and nothing else hangs under it: no row at all (its guid is not in Parents), or for a model with MOD_ROWS
    exactly those rows (_ours) and nothing under any of them. What remove_phone_cars takes back."""
    if not _ours(st, r):
        return False
    if _mod_rows(st['by_key'][st['row_keys'][r]]['model']) is None and st['cols']['guid'][r] not in parents:
        return True                             # an add before 1.2.7: nothing under it
    got = _rows_under(st, r)[1]                 # MOD_ROWS, or (1.2.7) its trunk row: nothing in the trunk, nothing under any
    return bool(got) and not any(x[4] in parents for x in got)


def vehicles(b):
    """What the save has now: {'rows': [one per vehicle-table row, i.e. the player's list the phone delivers from],
    'unlisted': [records no row names: vehicles driven but not owned], 'summary': counts}. Names from vehicles.json: by the
    record's model when the row has a record (the record decides what is delivered: an aircraft row names a borrowed
    car's item), else by the row's item. record: 'parked' (1,7) or 'world' (1..9), the forms the game writes; 'new' for a
    row unchanged since this module wrote it, or another tool's record in REC_LAYOUT when that is not a game form."""
    _, secs, _, _, _, i_inv, i_veh = _sections(b)
    st = _state(secs[i_inv], secs[i_veh])
    if st['why'] == 'layout':
        raise SaveError('layout_changed')
    cat, done = catalog_data(), tested()
    out, where = [], _where(st['invs'][0], st)
    cols = st['cols']
    parents = set(money._data(st['invs'][0].get(K_PARENTS)))
    for r in range(st['rows']):
        key = st['row_keys'][r]
        rec = st['by_key'].get(key) if key else None
        item = cols['item'][r] & 0xffffffff
        ours = _removable(st, r, parents)
        if rec is not None:
            m, name = _model_name(rec['model'], rec['spec'])
            e = _entry_of(rec, _row_preset(st, r)) if ours else None     # ours: named as offered ('Pegassi Tempesta (police)' ...)
            if e is not None:
                m, name = e, _name(e)
            form = 'new' if ours else FORMS.get(rec['layout']) or ('new' if rec['layout'] == REC_LAYOUT else 'other')
        else:
            m, name = _item_name(item)
            form = None
        nick = cols['nick1'][r] & 0xffffffff, cols['nick2'][r] & 0xffffffff
        flying = app_name(*nick)          # 0.8.5: any app name the game can show (was: "Flying <one of NICK_WORDS>" only)
        out.append({'row': r, 'id': m['id'] if m else None, 'name': name, 'cls': _cls(m) if m else 'other',
                    'class': m.get('class') if m else None, 'where': where[r][0], 'garage': where[r][1],
                    'out': cols['out'][r], 'pending': key == 0, 'record': form, 'key': key or None,
                    'plate': (rec['plate'] or _raw_plate(rec['blob'])) if rec else None, 'phoneName': flying,
                    'added': ours, 'item': '%08x' % item, 'model': '%08x' % rec['model'] if rec else None,
                    # a trial badge only on what this module added and the game has not delivered yet
                    'flags': trial_flags(m) if ours and m else [], 'trial': trial(m, done) if ours and m else None})
    named = set(st['row_keys'])
    unlisted = [{'key': x['key'], 'id': (_model_name(x['model'], x['spec'])[0] or {}).get('id'),
                 'name': _model_name(x['model'], x['spec'])[1]} for x in st['recs'] if x['key'] not in named]
    count = lambda w: sum(1 for v in out if v['where'] == w)
    summary = dict(_summary(st, 'rows'), garage=count('garage'), personal=count('personal'), exclusive=count('exclusive'),
                   pool=count('pool'), impound=count('impound'), other=count('other'), unlisted=len(unlisted),
                   added=sum(1 for v in out if v['added']))
    return {'rows': out, 'unlisted': unlisted, 'summary': summary}


def catalog(b=None, rule='rows', items_max=None, allow_trials=True):
    """The page's Phone list catalog (the draft plan's /api/catalog kind 'vehicles'): the buildable models and the police
    versions with name, maker, class, picture, credit label and trial flags (a police version shows its model's picture
    with that picture's label); withheld ones apart; with a save, also owned and the phone counts. app.py maps its
    policy: phone_policy(p) -> rule = phone_rule, items_max, allow_trials = phone_trials. itemsAdd: the Items one pick
    adds (items_add: 28 for a Tempesta, else 1). app.py's /api/catalog answer does not pass itemsAdd on yet, so the
    page still counts 1 Item per car; counting it there is a page change waiting for the owner's OK."""
    cat, done = catalog_data(), tested()
    st = None
    if b is not None:
        ents, secs, _, _, _, i_inv, i_veh = _sections(b)
        st = _state(secs[i_inv], secs[i_veh])
        i_trk = next((i for i, e in enumerate(ents) if e[0] == SEC_TRACK), None)
        trk = secs[i_trk] if i_trk is not None else None
    garage = _garage_index()
    items, classes = [], {}
    readable = bool(st and st['why'] != 'layout' and st.get('models') is not None)
    extra = [_extra_entry(h, st) for h in car_parts.load(_base())['extra']] + _held_entries(st) + _plain_entries(st) if readable else []
    named = [(m, _card_name(m, st if readable else None)) for m in list(cat['offer'].values()) + [x for x in extra if x]]
    for m, nm in sorted(named, key=lambda x: (x[1].lstrip("'0123456789 ").lower(), x[0]['id'])):
        c = _cls(m)
        classes[c] = classes.get(c, 0) + 1
        pic = m.get('picture') if m.get('picture_credit') else None      # no credit, no picture
        so = m.get('so_pic') if nm == _name(m) else None                  # 0.8.4: a standout's own photo (pic kind 's')
        po = readable and _plain_only(m, st)                              # 2.1.13: a one-off beside plain cars of its model
        items.append({'id': m['id'], 'name': nm, 'maker': m.get('maker'), 'cls': c, 'class': m.get('class'),
                      # 0.8.5: the game's own name and the version the name ends with ("police slicktop"), as my_cars
                      'game': game_name(m), 'ver': nm[nm.rfind('(') + 1:-1] if nm.endswith(')') and '(' in nm else None,
                      'group': m.get('group'), 'pic': so or (os.path.splitext(os.path.basename(pic))[0] if pic else None),
                      'credit': SO_CREDIT if so else (m.get('picture_credit') if pic else None), 'pk': 's' if so else None,
                      # 2.1.13: a model's own card with a standout's photo keeps its model's picture for the cars that are not
                      # that one-off (a plain Caracara 4x4 in My cars) and for builds on it (the APC turret cards)
                      'plainPic': [os.path.splitext(os.path.basename(pic))[0], m.get('picture_credit')] if so and pic and not m.get('unique_of') else None,
                      'standout': bool(m.get('id', '').find(SO_SEP) > 0),
                      'trial': trial(m, done), 'flags': trial_flags(m),
                      'fam': m.get('fam') or m.get('base') or m['id'], 'proof': proof(m),      # 0.8.9
                      'air': air_kind(m), 'search': search_words(m),
                      'itemsAdd': items_add(m), 'studio': studio_info(m),
                      # 2.1.13: a plain card that is a one-off, named for it (_merge_same, _standouts), is a one-off for the page
                      # too: never "the normal one" of its model's versions (Add car showed the Truth & Justice Caracara so)
                      'unique': {'type': CLASS_MAP.get(m.get('base_class') or (m.get('class') if not m.get('unique_of') else None), 'other'),
                                 'about': m.get('about'), 'colour': m.get('colour')}
                      if m.get('unique_of') or (m.get('plain_name') and nm == _name(m)) else None,
                      # 0.6.5 Police & emergency: its sub-group, and for a game configuration which one and what a PS5 showed
                      'sub': police_sub(m),
                      'police': dict(m['variant'], base=m.get('base')) if m.get('variant') else None,
                      'owned': bool(st and st['why'] != 'layout' and st.get('models') is not None and _own_version(m, st)) and not po,
                      # 0.7.7: owned only as another version of its model (the normal one); can be added as a second (Trial)
                      'ownedBase': bool(st and st['why'] != 'layout' and st.get('models') is not None and _base_only(m, st)) or po,
                      # 2.1.13: none on a card that is not owned (_plain_only: its plain cars are on _plain_entries' card)
                      'own': own_copies(st, m) if st and st['why'] != 'layout' and st.get('models') is not None and _own_version(m, st) and not po else [],
                      'garage': garage.get(m['build']['item'],
                                           garage.get(joaat('vehiclespec_%s_base_spec_item' % (m.get('base') or m['id']))))})
    out = {'kind': 'vehicles', 'version': cat['version'], 'ok': cat['ok'], 'alias': dict(cat['alias']),
           'classes': [[c, classes[c]] for c in CLASS_ORDER if c in classes], 'items': items,
           'withheld': [{'id': i, 'why': w} for i, w in sorted(cat['withheld'].items())]}
    if st is not None:
        out['phone'] = _summary(st, rule, items_max, allow_trials)
        out['mine'] = my_cars(st, trk)
        out['garages'] = garage_map(st)
    return out


# ---------------- Garage planner (2026-12-04, the owner: "garage planner" drag and drop) ----------------
# A car parked in a garage is one row of the car list (K_TABLE) under a garage_0N row (N spots, slotid_vehicle_0..N-1) of
# a property. Where it stands is four cells of that row: parent (the garage row's ParentGuids index), slot (its spot),
# prop (the property's item, signed) and spot (the slot again, signed); the game writes prop/spot that way for the cars
# it parks (money._repair_cars). Moving a car changes those four cells and nothing else. A trial until tested on a PS5.
def _garage_rows(inv):
    """[(garage row guid, N spots, property item)] for every garage_0N row of a property that is not an impound."""
    parents = money._data(inv.get(K_PARENTS))
    main = money._rows(inv, money.K_MAIN)
    item_of = {r[money.K_GUID]: r[money.K_ITEM] for r in main}
    props, story = money._garage_properties(inv), money._story_parking(inv)
    out = []
    for r in main:
        n = money.GARAGES.get(r[money.K_ITEM])
        g = r[money.K_GUID]
        if g in story:                            # 0.8.9: a safehouse's own parking: the game's cars stand there
            continue
        if not n or not 0 <= r[money.K_PARENT] < len(parents) or item_of.get(parents[r[money.K_PARENT]]) in money.IMPOUND \
                or props.get(g) is None:
            continue
        out.append((g, n, props[g]))
    return out


def garage_map(st):
    """For the page: [{g: garage row guid (text), prop: property id (8 hex), name, spots: N, cars: {spot k: car row guid
    (text)}}], every garage of the player's properties, parked cars by spot."""
    if not st or st.get('why') == 'layout' or not st.get('cols'):
        return []
    inv = st['invs'][0]
    parents = money._data(inv.get(K_PARENTS))
    slot_k = {joaat('slotid_vehicle_%d' % k): k for k in range(9)}
    at = {}
    for r in range(st['rows']):
        p = st['cols']['parent'][r]
        if 0 <= p < len(parents):
            k = slot_k.get(st['cols']['slot'][r] & 0xffffffff)
            if k is not None:
                at.setdefault(parents[p], {})[k] = str(st['cols']['guid'][r])
    held = money._named_spots(inv)                # 1.2.7: spots another car (not parked there) still names
    return [{'g': str(g), 'prop': '%08x' % prop, 'name': PROPERTY_NAMES.get(prop) or 'Garage %04X' % (prop >> 16), 'spots': n,
             'cars': {str(k): c for k, c in sorted(at.get(g, {}).items()) if k < n},
             'held': [k for k in range(n) if (g, joaat('slotid_vehicle_%d' % k) & 0xffffffff) in held and k not in at.get(g, {})],
             'notInGame': prop & 0xffffffff in money.GARAGE_NOT_IN_GAME} for g, n, prop in _garage_rows(inv)]


MOVE_OUT_BITS = 0x400 | 0x800 | 0x1000     # Save Garage garage.py MOVE_OUT_BITS: a car out of its garage or at a shop


def _called_car(st, r):
    """1.2.7 (Save Garage _move_why 'called_car'): an aircraft or military vehicle, or a car whose record is another model
    than its row's item (the ScooterBrothers slot an aircraft borrows): its garage door must stay shut."""
    key = st['row_keys'][r]
    rec = st['by_key'].get(key) if key else None
    if rec is None:
        return False
    from . import vehicle_doctor
    if vehicle_doctor._military(rec['model']):
        return True
    own = catalog_data()['by_item'].get(st['cols']['item'][r] & 0xffffffff)
    return bool(own) and own.get('hash') not in (None, rec['model'])


def move_why(st, r):
    """1.2.7: why the Garage planner can't move vehicle row r (Save Garage MOVING CARS, after a PS5 test there lost a
    Caracara in a swap between two garages, pull request #171): 'car_out' (the transient bits: out of its garage or at a
    shop), 'called_car' (_called_car), 'one_spot' (its garage has no other spot: a car moves only inside its own garage),
    or None."""
    if st['cols']['bits'][r] & MOVE_OUT_BITS:
        return 'car_out'
    if _called_car(st, r):
        return 'called_car'
    parents = money._data(st['invs'][0].get(K_PARENTS))
    p = st['cols']['parent'][r]
    n = {g: n for g, n, _ in _garage_rows(st['invs'][0])}.get(parents[p] if 0 <= p < len(parents) else None)
    if n is not None and n < 2:
        return 'one_spot'
    return None


def move_garage_cars(inv_txt, veh_txt, moves):
    """Park garage cars in other garage spots: moves = [{'g': car row guid, 'to': garage row guid, 'k': spot}] (text guids).
    Every car must stand in a garage of a property now; every target spot must be free after all the moves (so two cars
    can trade places). -> (inventory text, cars moved). Read back: only those four cells per car and a new ParentGuids entry
    for a garage that had no car yet change.
    1.2.7 (Save Garage MOVING CARS, PS5 test on pull request #171: a Thrax/Caracara swap between two garages lost the
    Caracara; since then a car moves only inside its own garage): a spot of another garage is 'other_garage'; a car
    move_why names is refused with that reason; a spot another car still names (money._named_spots) is 'spot_taken'."""
    if not isinstance(moves, list) or not moves or len(moves) > 200:
        raise SaveError('stale_item')
    st = _state(inv_txt, veh_txt)
    if st.get('why') == 'layout' or not st.get('cols'):
        raise SaveError('layout_changed')
    inv, cols = st['invs'][0], st['cols']
    parents = money._data(inv.get(K_PARENTS))
    garages = {g: (n, prop) for g, n, prop in _garage_rows(inv)}
    row_of = {str(cols['guid'][r]): r for r in range(st['rows'])}
    where = _where(inv, st)
    pos = {}                                      # (garage guid, slot) -> car row, as it is now
    for r in range(st['rows']):
        p = cols['parent'][r]
        if 0 <= p < len(parents):
            pos[(parents[p], cols['slot'][r] & 0xffffffff)] = r
    plan = {}
    for m in moves:
        if not isinstance(m, dict) or not isinstance(m.get('g'), str) or not isinstance(m.get('to'), str) \
                or type(m.get('k')) is not int:
            raise SaveError('stale_item')
        r = row_of.get(m['g'])
        try:
            to = int(m['to'])
        except ValueError:
            raise SaveError('stale_item')
        if r is None or r in plan or where[r][0] != 'garage' or to not in garages or not 0 <= m['k'] < garages[to][0]:
            raise SaveError('stale_item')
        if garages[to][1] & 0xffffffff in money.GARAGE_NOT_IN_GAME:
            raise SaveError('stale_item')         # 1.2.5: never into a garage the game does not have (Ocean Beach); out is fine
        p = cols['parent'][r]
        if not 0 <= p < len(parents) or parents[p] not in garages:
            raise SaveError('stale_item')
        if parents[p] != to:                       # 1.2.7: never into another garage (Save Garage other_garage)
            raise _named(SaveError('other_garage'), _car_name(st, r)[1])
        why = move_why(st, r)
        if why:
            raise _named(SaveError(why), _car_name(st, r)[1])
        plan[r] = (to, joaat('slotid_vehicle_%d' % m['k']))
    named = money._named_spots(inv)                # 1.2.7: a spot an edition / street / impounded car still names
    if any((to, sl & 0xffffffff) in named for to, sl in plan.values()):
        raise SaveError('spot_taken')
    after = {k: r for k, r in pos.items() if r not in plan}
    for r, spot in plan.items():
        if spot in after:                          # a target spot still taken (by a car that stays, or another move)
            raise SaveError('spot_taken')
        after[spot] = r
    new_par = []
    def pidx(g):
        if g in parents:
            return parents.index(g)
        if g not in new_par:
            new_par.append(g)
        return len(parents) + new_par.index(g)
    want = {r: {'parent': pidx(to), 'slot': sl, 'prop': money._s32(garages[to][1]), 'spot': money._s32(sl)}
            for r, (to, sl) in plan.items()}
    txt = inv_txt
    keys = {name: key for key, name, _ in VEH_COLS}
    for name in ('parent', 'slot', 'prop', 'spot'):
        s_, e_ = money._list_bounds(txt, 0, K_TABLE)
        k = txt.find(b'"%s":' % keys[name].encode(), s_, e_)
        a = txt.find(b'[', k, e_) if k >= 0 else -1
        q = txt.find(b']', a, e_) if a >= 0 else -1
        if q < 0:
            raise SaveError('layout_changed')
        toks = txt[a + 1:q].split(b',')
        if len(toks) != st['rows']:
            raise SaveError('layout_changed')
        for r, w in want.items():
            toks[r] = b'%d' % w[name]
        txt = txt[:a + 1] + b','.join(toks) + txt[q:]
    if new_par:
        txt = money._append(txt, 0, K_PARENTS, b','.join(b'%d' % g for g in new_par))
    st2 = _state(txt, veh_txt)                     # read back
    new = st2.get('cols')
    par2 = money._data(st2['invs'][0].get(K_PARENTS)) if new else []
    ok = bool(new) and st2['rows'] == st['rows'] and par2 == parents + new_par
    ok = ok and all(new[c][r] == cols[c][r] for c in cols for r in range(st['rows'])
                    if not (r in want and c in ('parent', 'slot', 'prop', 'spot')))
    ok = ok and all(par2[new['parent'][r]] == plan[r][0] and new['slot'][r] & 0xffffffff == plan[r][1]
                    and new['prop'][r] == want[r]['prop'] and new['spot'][r] == want[r]['spot'] for r in want)
    if not ok:
        raise SaveError('verify_failed')
    return txt, len(plan)


# ---------------- adding ----------------
def _rule(rule):
    if rule not in RULES:
        raise ValueError('rule must be one of %r' % (RULES,))


def _norm(v, enc):
    return bool(v) if enc == 'b' else v if enc == 'g' else v & 0xffffffff


def _cell(v, enc):
    """A value as the game writes it in that column (VEH_COLS)."""
    if enc == 'b':
        return b'true' if v else b'false'
    return b'%d' % (money._s32(v) if enc == 's' else v & 0xffffffff if enc == 'u' else v)


def build_record(spec, model, parts, plate, footer, number=0, layout=None):
    """A stock vehicle's record (Neon Tide save.rs build_record, "as the game stores a parked one"): header (length, 0, 10,
    1, spec, model, u16 number), section 1 (the parts of the configuration: the paint and every stock mod are parts, there
    is no colour field), section 5 (a full tank: 1.0f, 0, 0; only when the layout has 5), section 7 (the 8 plate bytes),
    then FF FF FF FF, footer, 0. layout: REC_LAYOUT when None (Neon Tide's 1,5,7: 98 + 4 * parts bytes), or (1, 7) (74 +
    4 * parts). The game itself writes 1,7 for a parked car and 1..9 for one out in the world, and bytes 24-25 non-zero
    in 1,102 of 1,119 records here; the 17 with 0 were all written by tools (RHINO 01, the NV aircraft) and the game
    kept them, laid out 1,7, through its own saves, and built a car in the world from RHINO 01 (1..9 in save03). Whether
    it delivers one from 1,5,7 with 0 is UNPROVEN: the owner's PS5 test decides."""
    layout = REC_LAYOUT if layout is None else tuple(layout)
    if layout not in REC_LAYOUTS:
        raise ValueError('layout')
    if len(plate) != PLATE_LEN:
        raise ValueError('plate')
    b = bytearray(struct.pack('<IIIIIIH', 0, 0, 10, 1, spec, model, number))
    b += struct.pack('<IIII', 1, 4 * (len(parts) + 1), 0, len(parts)) + b''.join(struct.pack('<I', p) for p in parts)
    if 5 in layout:
        b += struct.pack('<IIIfII', 5, 12, 1, 1.0, 0, 0)
    b += struct.pack('<III', 7, PLATE_LEN, 0) + plate
    b += struct.pack('<III', 0xffffffff, footer, 0)
    struct.pack_into('<I', b, 0, len(b))
    return bytes(b)


def _record_text(key, blob):
    """A record as the game writes it: compact, key and CRC unsigned (1,119 of 1,119 records here)."""
    return b'{"%s":%d,"%s":1,"%s":%d,"%s":{"$content":"char_array","$data":[%s]}}' % (
        K_REC_KEY.encode(), key, K_REC_ONE.encode(), K_REC_CRC.encode(), zlib.crc32(blob) & 0xffffffff,
        K_REC_DATA.encode(), b','.join(b'%d' % x for x in blob))


def _append_records(veh_txt, recs):
    """Append record texts at the end of the record list, which closes the section (the same tail check as money._add_cars)."""
    e = veh_txt.rindex(b']')
    if veh_txt[e + 1:].strip() != b'}}}':
        raise SaveError('layout_changed')
    return veh_txt[:e] + (b',' if veh_txt[:e].rstrip()[-1:] != b'[' else b'') + b','.join(recs) + veh_txt[e:]


# ---------------- Car Studio (2026-12-02): a pick may carry its own rim, paint job and plate ----------------
# A pick is '<catalog id>' or '<catalog id>|r=<rim>|l=<paint job>|p=<plate>' (each part optional, at most once):
#   r: a rim model's joaat hash (8 hex), one of engine\rims\rims.json (569 rims from six.mics.dev, Mic Scripts, with
#      permission); it replaces the build's rim part(s). Rims are parts: 1,006 of 1,052 cars in the owner's saves carry one.
#      A build with no rim part refuses it.
#   l: a paint job (livery part, 8 hex) the car's model has (rims.json liveries), or 00000000 for none; it replaces the
#      model's liveries in the part list (paint jobs are parts; there is no colour field).
#   p: a plate (plate_bytes). 0.6.5 took it off new cars (PLATES below); 0.8.5 puts it back as a Trial: the owner wants to
#      type it, and the plate words that showed the game's plate instead are gone since 0.8.3.
# Anything else, or a value that does not check, is not in the catalog (not_in_catalog). Trials until the owner's test.
CUSTOM_SEP = '|'
PLATE_TEXT = re.compile(r'[A-Z0-9][A-Z0-9 ]{0,7}')

# ---------------- PLATES (0.6.5) ----------------
# How the game lays a plate out (facts from Save Garage 1.51.0, engine/garage.py PLATES, GPL-3.0, NotHGM, PS5-tested there
# from 30 Nov 2026; our own code): a plate is the 8 bytes of a record's tag-7 section. The state emblem in the middle of a
# Leonida plate covers positions 4 and 5, which the game's plates leave blank ("EN4  76T", "ZR0  FKS"); a half starts at
# its first position and ends in spaces; the game drops a plate whose last position is blank and keeps the car's
# registered one, so the right half is always 3 characters. "BOB  RU" is the game's placeholder (no plate yet). A plate
# stays only on a car parked in a garage spot whose record the game wrote in the garage form (the plate the only section
# after the parts, layout (1, 7)): a new car gets a plate of the game's own when it is first delivered, and a record
# with more sections (the street form) gets the placeholder back from one save to the next. Before 0.6.5 the Car Studio
# wrote the typed text left-aligned ("NZTEST1 "), which the game shows as "NZT", the emblem, "T1" and a blank end.
PLATE_HALF, PLATE_GAP = 3, 2
PLATE_PLACEHOLDER = b'BOB  RU'
GARAGE_FORM = (1, 7)
_PLATE_IN = re.compile(r'([A-Z0-9]+)(?: +([A-Z0-9]+))?')
_PLATE_FULL = re.compile(r'[A-Z0-9 ]{8}')
AMBIENT = joaat('slotid_garage_container_ambient')    # a safehouse's own parking (story cars the game parks there)


def plate_bytes(text):
    """The 8 bytes of plate `text`, or None when it can be no plate. 0.8.9: every form the game itself writes (read from the
    owner's saves, 2026-12-10: 297 game cars 'N9C  T4M', 57 'J26 4B7 ', 9 'VBFIGHTR', 8 'QNL 1737', 5 ' XC 223 '; up to
    0.8.8 only the first one was taken, so a plate the game had written could not be typed again):
      - exactly 8 characters: as they are, every space kept;
      - shorter, in two pieces: as up to 0.8.8, the first from place 1 and the second ending at place 8, so two pieces of
        up to 3 characters leave the emblem (places 4 and 5) free: 'FX7 50U' is 'FX7  50U' (review 3: of the 417
        different plates in the owner's saves and testdata, 312 have that shape, 'xxx  xxx', and 2 the shape 'xxx xxx ');
      - shorter, in one piece: split so that it ends at place 8: 'MAGIC' is 'MA   GIC' (the last 3 right of the emblem),
        'ABC' is 'A     BC', and 7 are one block, ' PARTYGR'. 4 to 6 are Save Garage's plate_halves; its block of 7 is not
        tested on a PS5, and 1 to 3 are our own (it refuses them): only the last place is sure. 2026-12-14: from
        0.8.9 to 1.0.8 it stood at place 1 with spaces after it, and the owner's 'MAGIC   ' did not show on his PS5: the game
        drops a plate whose last place is blank (Save Garage's garage.py PLATES says so too).
    A plate of the save goes back byte for byte as its 8 places (the page's Keep plate sends them: my_cars plate8).
    None: no capital or digit, another character, more than 8, shorter than 8 with a space at an end or in three pieces
    (type all 8 places then), or the game's own placeholder (BOB  RU)."""
    if not isinstance(text, str):
        return None
    if _PLATE_FULL.fullmatch(text) and text.strip():
        out = text
    else:
        m = _PLATE_IN.fullmatch(text)
        if not m or len(text) > PLATE_LEN:
            return None
        left, right = m.group(1), m.group(2)
        if right is None and len(text) in (1, 7):
            return text.rjust(PLATE_LEN).encode('ascii')
        if right is None:
            at = len(text) - PLATE_HALF if len(text) > PLATE_HALF else 1
            left, right = text[:at], text[at:]
        out = left + right.rjust(PLATE_LEN - len(left))
    return None if ' '.join(out.split()) == ' '.join(PLATE_PLACEHOLDER.decode().split()) else out.encode('ascii')


def plate_blank_end(plate, keep=None):
    """1.2.7 (Save Garage 58c1a325 EXACT POSITIONS, plate_ends_blank; our owner's PS5: 'MAGIC   ' did not show): True when
    the 8 bytes of a typed plate end in a blank place (the game drops such a plate and shows the car's registered one)
    and they are not `keep`, the car's own 8 places as the record holds them (Keep plate sends a game plate such as
    'J26 4B7 ' back byte for byte). plate_bytes itself keeps every form the game writes."""
    return bool(plate) and plate[-1:] == b' ' and plate != keep


def _plate_raw(blob):
    """The 8 bytes of a record's plate section (7, 8 bytes, flag 0), trailing NULs read as spaces, or None."""
    try:
        at = 26
        while at + 12 <= len(blob):
            sid, ln, fl = struct.unpack_from('<III', blob, at)
            if sid == 0xffffffff:
                return None
            if sid == 7 and ln == PLATE_LEN and fl == 0:
                return bytes(blob[at + 12:at + 20]).rstrip(b'\0').ljust(PLATE_LEN)
            at += 12 + ln
    except struct.error:
        return None
    return None


def plate_why(st, r):
    """None when the plate of vehicle row r can be changed, else why not: no_record (no record of its own yet: the game
    gives it a plate when it first comes out), not_parked (not in a garage spot of a property the player owns: on the
    street, personal, impounded or in a safehouse's own parking), shared (its record key is on another row or record),
    layout (the record is not one the editor reads in full), street_record (the record is in the street form: the game
    puts its placeholder back) or no_plate (the record holds the game's placeholder)."""
    key = st['row_keys'][r]
    if not key:
        return 'no_record'
    inv = st['invs'][0]
    parents = money._data(inv.get(K_PARENTS))
    rows = {x[money.K_GUID]: (x[money.K_ITEM], x[money.K_SLOT], parents[x[money.K_PARENT]] if 0 <= x[money.K_PARENT] < len(parents) else None)
            for x in money._rows(inv, money.K_MAIN)}
    g = parents[st['cols']['parent'][r]] if 0 <= st['cols']['parent'][r] < len(parents) else None
    garage = rows.get(g)
    n = money.GARAGES.get(garage[0]) if garage else None
    cont = rows.get(garage[2]) if garage else None
    slot = st['cols']['slot'][r] & 0xffffffff
    if not n or cont is None or cont[1] == AMBIENT or cont[2] in money.IMPOUND or money._garage_properties(inv).get(g) is None \
            or slot not in {joaat('slotid_vehicle_%d' % k) for k in range(n)}:
        return 'not_parked'
    if st['row_keys'].count(key) != 1 or sum(1 for x in st['recs'] if x['key'] == key) != 1:
        return 'shared'
    rec = st['by_key'].get(key)
    if rec is None or not rec['sound'] or not rec['layout'] or _parts_of(rec['blob']) is None or _plate_raw(rec['blob']) is None:
        return 'layout'
    if tuple(rec['layout']) != GARAGE_FORM:
        return 'street_record'
    if _plate_raw(rec['blob']).rstrip(b' ') == PLATE_PLACEHOLDER:
        return 'no_plate'
    return None


def _plate_entry(rec):
    """What plate_parts asks about for an owned car: its model, whether the list offers it or not."""
    h = rec['model']
    x = car_parts.load(_base())['extra'].get(h)
    if x is not None:
        return dict(catalog_data()['by_id'].get(x['base']) or {}, id=x['base'])
    return catalog_data()['by_hash'].get(h) or {'id': None}


def _plate_why_parts(st, r, why):
    """0.8.9: plate_why's answer, or 'no_plate_parts' for a car the game gives no plate (plate_parts): a typed one would be
    replaced by the game. Review 3: where plate_why has no reason, 'plate_unproven' when a typed plate brings a plate
    design and frame no save shows on this model (plate_parts: the police Montagne's): the page says so, a Trial."""
    rec = st['by_key'].get(st['row_keys'][r]) if st['row_keys'][r] else None
    parts = _parts_of(rec['blob']) if rec is not None and why in (None, 'not_parked') + PLATE_TRIAL_WHY else None     # 1.2.6: the reason shown as up to 1.2.5
    if parts is None:
        return why
    _, ok, how = plate_parts(_plate_entry(rec), parts)
    return 'no_plate_parts' if not ok else 'plate_unproven' if why is None and how == 'plate_unproven' else why


# 0.8.5 (owner: "i cant modify plates! i cant type inside"): reasons plate_why gives that a Trial may go past.
# 1.2.6 (Discord, a user: a typed plate on a car parked outside his house went back to BOB  RU): not 'not_parked' any
# more. Save Garage never changes the plate of a car that is not in a garage spot (garage.py PLATE_EDIT, by NotHGM):
# the game puts such a car's own plate back. The page says "Park this car in one of your garages first".
PLATE_TRIAL_WHY = ('street_record', 'no_plate')


def plate_trial(st, r, where=None):
    """True when plate_why refuses vehicle row r's plate only for a reason a Trial may go past: 'not_parked' for a car in
    personal storage or out on the street (never impounded, an edition car or a safehouse's own parking), 'street_record'
    (the record is in the street form) or 'no_plate' (it holds the game's placeholder). Save Garage 1.51+ changes
    street-form and placeholder records the same way (8 plate bytes and the CRC; not PS5-tested there either). The
    owner's own saves show the plates the game gave personal cars in the street form staying from save to save (BL0  J0B
    and 3AT  DRT, 2026-12-07 to 12-09). The record must be its own and read in full, as for every plate change."""
    why = plate_why(st, r)
    if why not in PLATE_TRIAL_WHY:              # 1.2.6: never 'not_parked' (personal, phone list, street)
        return False
    key = st['row_keys'][r]
    if not key or st['row_keys'].count(key) != 1 or sum(1 for x in st['recs'] if x['key'] == key) != 1:
        return False
    rec = st['by_key'].get(key)
    return bool(rec is not None and rec['sound'] and rec['layout'] and _parts_of(rec['blob']) is not None
                and _plate_raw(rec['blob']) is not None and plate_parts(_plate_entry(rec), _parts_of(rec['blob']))[1])


_RIMS = {}


def rims_data():
    """engine\\rims\\rims.json, loaded once: {ok, rims {hash: rim}, liveries {model id: set}, families, source}. A rim's 'name'
    (2026-12-11) is the game's own ("Sakiyama Cup Hero Rims"), None for the 94 without one; 'label' is ours ("Race 008")."""
    if not _RIMS:
        try:
            with open(os.path.join(_base(), 'rims', 'rims.json'), 'rb') as f:
                d = json.loads(f.read())
            cp = car_parts.load(_base())
            rims = {r['hash']: dict(r, name=cp['rim_names'].get(r['hash'])) for r in d['rims'] if type(r.get('hash')) is int and r['hash'] == joaat(r['m'])}
            mods = {}                                   # rims\mods.json: {model: {slot: {hex: part name}}}, each name = its hash
            try:
                with open(os.path.join(_base(), 'rims', 'mods.json'), 'rb') as f:
                    for model, slots in (json.loads(f.read()).get('mods') or {}).items():
                        # each value: the part name, or [part name, label] (tuning.json); the name must hash to the id
                        ok = {s: {int(h, 16): (n if isinstance(n, list) else [n, None]) for h, n in o.items()
                                  if joaat(n[0] if isinstance(n, list) else n) == int(h, 16)} for s, o in slots.items()}
                        ok = {s: o for s, o in ok.items() if len(o) >= 1}
                        if ok:
                            mods[model] = ok
            except (OSError, ValueError, AttributeError, TypeError):
                mods = {}
            # 0.8.9: every mod slot of every car, with the proof of each part (engine\neon\car_parts.json)
            mods = car_parts.merged(cp, mods)
            _RIMS.update(ok=bool(rims), rims=rims, liveries={k: set(v) for k, v in (d.get('liveries') or {}).items()},
                         families=list(d.get('families') or []), source=d.get('source') or {}, by_m={r['m']: r for r in rims.values()},
                         mods=mods)
        except (OSError, ValueError, KeyError, TypeError):
            _RIMS.update(ok=False, rims={}, liveries={}, families=[], source={}, by_m={}, mods={})
    return _RIMS


def _is_cover(rim):
    """An aero cover is a part of its own beside the wheel (the Double, the Double T), never the wheel."""
    return rim['m'].startswith('rim_aerocover')


def _wheel(parts):
    """The rim model of a parts list (its wheel, never an aero cover), or None."""
    rims = rims_data()['rims']
    return next((rims[p]['m'] for p in parts if p in rims and not _is_cover(rims[p])), None)


def _slot_of(mid, word):
    """(slot key, its words) a word belongs to on model mid: 'rims', 'livery', a mod slot of its own lists or of any
    car's; (None, None) for a word that is no mod."""
    rd = rims_data()
    if word in rd['rims']:
        return (None, None) if _is_cover(rd['rims'][word]) else (car_parts.RIMS, {h for h, r in rd['rims'].items() if not _is_cover(r)})
    if word in rd['liveries'].get(mid, ()):
        return car_parts.LIVERY, rd['liveries'][mid]
    cp, slots = car_parts.load(_base()), rd['mods'].get(mid, {})
    s = next((s for s, o in slots.items() if word in o), None) or next((s for s, o in cp['members'].items() if word in o), None)
    return (s, car_parts.members(cp, slots, s)) if s else (None, None)


def _swap_part(parts, words, new):
    """parts with the word(s) of one slot replaced by new (0: taken out): new stands where the old one stood, or at the
    end when the slot was empty. A slot holds one word, never two."""
    at = next((i for i, p in enumerate(parts) if p in words), None)
    out = [p for p in parts if p not in words]
    if new:
        out.insert(len(out) if at is None else at, new)
    return out


_LOOSE_LIV = []


def _loose_liveries():
    """1.2.7: the liveries of Save Garage's shared list (sgx garagemods.LOOSE, by NotHGM): a car's own livery may be one of
    them and no list of ours (1,785 of 8,873 real records); a new paint job replaces it."""
    if not _LOOSE_LIV:
        import garagemods as gm
        _LOOSE_LIV.append(frozenset(gm.words(gm.LOOSE['livery'])))
    return _LOOSE_LIV[0]


def _same_place(parts, place):
    """1.2.0: the words of `parts` in a place of the car (car_editor.place_of): a part of another car there, or one our lists do not
    name, goes too when the Car Studio puts its part on. Up to 1.1.1 both stayed (49 of 10,950 single picks)."""
    return {p for p in parts if place and car_editor.place_of(p) == place}


# BOOST CRASH (2026-12-18; Save Garage 1.64.0 by NotHGM, c85324a and 0173ad7, garage.py BOOST_CRASH_MODELS; rcg5 on its
# Discord: "nitro on my firetruck crashed the game after calling scooterbros", "wheel chair with nitro crashes the app too
# when calling it in"). The game gives the MTL Pumper (firetruk2) and the wheelchair a boost slot but no engine to tune, and
# a boost fitted crashes the game when the vehicle is called or spawned. Nothing here puts a NEW one on them: the Car
# Studio has no boost slot for them and refuses one (_studio_slots, _choices), the Car Editor refuses one (_edited), a
# saved look or a share code comes without it (pick_entry 'x', _tuned_parts 'x', boost_free), a Garage copy drops its
# donor's (money._add_cars) and Car upgrades offers no Nitrous (neon_upgrades). A car that holds one already keeps it (the
# owner's own nitrous Pumper spawned on his PS5); taking it off stays allowed.
BOOST_CRASH_IDS = frozenset(('firetruk2', 'wheelchair'))
BOOST_CRASH_MODELS = frozenset(joaat(m) & 0xffffffff for m in BOOST_CRASH_IDS)
BOOST_WORDS = frozenset((joaat('nitrous_boost_basic') & 0xffffffff, 0x1b6f6504))   # Nitrous Boost, KERS Boost


def boost_free(model, parts, before=()):
    """(parts without the boost words a BOOST_CRASH_MODELS vehicle (model: its hash) did not hold `before`, how many were
    dropped). Any other model: parts as they are."""
    if model & 0xffffffff not in BOOST_CRASH_MODELS:
        return list(parts), 0
    had = {p & 0xffffffff for p in before}
    out = [p for p in parts if p & 0xffffffff not in BOOST_WORDS or p & 0xffffffff in had]
    return out, len(parts) - len(out)


def _choices(parts, mid, o, factory=None):
    """The Car Studio's rim, paint job and mod parts (options r, l, m) applied to a parts list of model mid: (new parts,
    what {'rim': rim model, 'paint': hash, 'mods': {slot: part or shown name}}, {slot: its words} chosen), or None when a
    value does not check for this model. One rule for a new car (pick_entry) and an owned one (_tuned_parts). A rim goes
    only where the list has one (review 3: never onto a list without a wheel, _tune_cars). `factory`: an owned car's factory parts."""
    rd = rims_data()
    parts, what, slots = list(parts), {}, {}
    if 'r' in o:
        rim = rd['rims'].get(_hex8(o['r']))
        if rim is None or _is_cover(rim) or _wheel(parts) is None:
            return None
        words = {h for h, r in rd['rims'].items() if not _is_cover(r)}
        parts = _swap_part(parts, words, rim['hash'])
        what['rim'], slots[car_parts.RIMS] = rim['m'], words
    if 'l' in o:
        lv, allowed = _hex8(o['l']), rd['liveries'].get(mid, set())
        if lv is None or (lv and lv not in allowed):
            return None
        words = allowed | _same_place(parts, 'livery') | (set(parts) & _loose_liveries())   # 1.2.7: crash study 3a
        parts = _swap_part(parts, words, lv)
        what['paint'], slots[car_parts.LIVERY] = lv, words
    if 'm' in o:
        mine, cp, model = rd['mods'].get(mid, {}), car_parts.load(_base()), (catalog_data()['by_id'].get(mid) or {}).get('hash')
        model = model or next((h for h, x in cp['extra'].items() if x['id'] == mid), None)      # the Elegy's widebody: in no list of ours
        for v in o['m'].split(','):
            h = _hex8(v)
            slot = next((s for s, opts in mine.items() if h in opts), None) if h is not None else None
            if slot is None or slot in slots:
                return None
            if mid in BOOST_CRASH_IDS and h in BOOST_WORDS and h not in {p & 0xffffffff for p in parts}:
                return None                       # 2026-12-18 BOOST CRASH: no new nitrous or KERS on these two
            chosen = {_hex8(w) for w in o['m'].split(',')}
            place = car_editor.place_of(h)
            words = set(car_parts.members(cp, mine, slot)) | (_same_place(parts, place) - chosen)
            # a size of the other axle rule another car gave it goes too (one for both axles, or one each), as in car_editor.plan
            # (never the factory's own: nine builds of the game hold both)
            words |= {p for p in parts if factory is not None and place and model and car_editor.place_of(p)
                      and car_editor._clash(car_editor.place_of(p), place) and p not in chosen
                      and p not in {x & 0xffffffff for x in factory} and not car_editor.own(model, p)}
            parts = _swap_part(parts, words, h)
            what.setdefault('mods', {})[slot] = mine[slot][h][0] or mine[slot][h][1]
            slots[slot] = words
    return parts, what, slots


def plate_parts(m, parts):
    """0.8.9 (B-saves 2026-12-10: 30 of 30 game cars without a plate design or frame hold only the game's placeholder, and
    the game replaced every plate typed on one): can a typed plate stay on catalog entry m with these parts? (parts, ok,
    why). A car with a plate design or frame: its parts as they are. Else a design and a frame are added: the pair a
    car of the same model has in the game's own saves (why None), else the pair of its plain build, or the one most
    cars of its class have ('plate_unproven', a Trial). 'no_plate_parts' (ok False) for a model the game gives no plate
    (aircraft, bicycles, boats, tanks ...) or with nothing to copy. 2026-12-11: a design the list has since Save Garage
    1.57.0 (plates.more: the "County Government" of a police car) is the car's design too, so no second one is put beside it;
    what is said of the car (ok, why) is what it was."""
    pl = car_parts.load(_base())['plates']
    both = (pl['design'] | pl['frame']) - pl['more']
    if not both or any(p in both for p in parts):
        return list(parts), True, None
    mid = m.get('base') or m['id']
    base = catalog_data()['by_id'].get(mid) or m
    has = any(p in pl['more'] for p in parts)
    with_ = lambda pair: list(parts) + ([] if has else list(pair))      # noqa: E731
    if mid in pl['pair']:
        return with_(pl['pair'][mid]), True, None
    if mid and mid.endswith('_police') and mid[:-7] in pl['pair']:      # review 2: a police model (the Montagne's): its plain model's
        return with_(pl['pair'][mid[:-7]]), True, 'plate_unproven'      # pair, never seen on it: a Trial
    own = [p for p in (base.get('build') or {}).get('parts') or () if p in both]
    if own:
        return with_(own), True, 'plate_unproven'
    if base.get('class') in pl['no_plate_class'] or mid in pl['no_plate'] or base.get('class') not in pl['class_pair']:
        return list(parts), False, 'no_plate_parts'
    return with_(pl['class_pair'][base['class']]), True, 'plate_unproven'


def _hex8(v):
    return int(v, 16) if isinstance(v, str) and len(v) == 8 and all(c in '0123456789abcdefABCDEF' for c in v) else None


def _proven_look(m, words):
    """2.1.13: whether look `words` (no plate words) of card m is one of the 2.1.10 APC turret builds (garage_air.EXTRA): they
    keep the card's own preset, as the owner's PS5 tests 12A and 12B had them (the lead, 2026-12-19: never change what a
    PS5-proven build writes without a PS5 test)."""
    try:
        from . import garage_air
    except ImportError:                           # never in a build (engine/garage_air.py ships with it)
        return False
    return any(frozenset(_no_plate_words(list(x))) - {OMITTED_PART} == words for x in garage_air.extra_words(m['id']))


def pick_entry(i):
    """The catalog entry of pick `i` with its Car Studio choices applied (a copy: build parts, sure False, 'custom'), the
    plain entry for a plain id, or None for anything that does not check."""
    if not isinstance(i, str):
        return None
    base, *opts = i.split(CUSTOM_SEP)
    cat = catalog_data()
    m = cat['offer'].get(cat['alias'].get(base, base))
    if m is None or not opts:
        return m
    o = {}
    for x in opts:
        k, eq, v = x.partition('=')
        if not eq or k in o or k not in ('r', 'l', 'p', 'm', 'x', 'b', 'f', 'd', 't', 'a', 'o'):      # 2.1.8 a: Any part on any car; 2.1.13 o: a look's preset
            return None
        o[k] = v
    if 'x' in o:                                  # 2026-12-07: a saved look, the whole parts list of a car from a save
        look = look_parts(o['x'])
        if look is None or set(o) - {'x', 'b', 'o'}:      # 1.1.0: Bulletproof goes with a saved look too
            return None
        # 2.1.13 THE PRESET OF A LOOK: a look comes with its model's plain preset (0). A model's card that is a one-off
        # (_merge_same, _standouts: plain_name) wrote its one-off preset on every look of the model (a share code, a Time
        # Machine copy, a saved look, a XenoKing car file, an Armed version or the APC turret build of a PLAIN car), so a
        # plain Caracara came back as the Truth & Justice Caracara, a plain Injection as the Sludge Wraith. The one-off's
        # preset only for its very part list, or when the pick says so: o=<8 hex>, the preset of the source row, which must
        # be the preset of a card of this model (the pick is then that card: the Jackals Caracara's own); o=00000000: plain
        pv = None
        if 'o' in o:
            if not re.fullmatch(r'[0-9a-f]{8}', o['o']):
                return None
            pv = int(o['o'], 16)
            if pv:
                m = next((x for x in cat['offer'].values() if x['hash'] == m['hash'] and not x.get('variant')
                          and x['build']['spec'] == m['build']['spec'] and (x['build'].get('preset') or 0) & 0xffffffff == pv), None)
                if m is None:
                    return None
        # review 2: the rule of every road car holds for a look too: the Stockade gets its known wheel, a list without one is
        # refused (no_wheels, with the car's name)
        parts, custom = _with_rim(m.get('base') or m['id'], look), {'look': True}
        parts, dropped = boost_free(m['hash'], parts)        # 2026-12-18 BOOST CRASH: a look's boost never comes along
        if dropped:
            custom['boostLeft'] = True
        if 'b' in o:
            # 0 too: the shared build may have armour; a one-off shared under its model's id keeps its own factory armour
            parts, custom['armour'] = _armoured(m, parts, o['b'], own=True, factory=_closest_build(m, parts)), o['b']
            if parts is None:
                return None
        e = dict(m, build=dict(m['build'], parts=parts, sure=False), custom=custom, pick=i)
        own = lambda ps: frozenset(_no_plate_words(list(ps))) - {OMITTED_PART}
        if m.get('plain_name') and not (bool(pv) if pv is not None else own(parts) == own(m['build']['parts']) or _proven_look(m, own(parts))):
            e['build'] = dict(e['build'], preset=0, preset_old=None)      # 2.1.13: a plain car of the model
        if air_foreign(m['hash'], look):              # 1.1.0: an aircraft with another vehicle's or colour's parts never comes
            return dict(e, refused='aircraft_parts')
        if places_twice(parts, look):                 # 1.2.7: ONE WORD PER PLACE (the look's own words as they are; armour on top)
            return dict(e, refused='place_twice')
        return dict(e, refused='no_wheels') if _no_wheel(e) else e
    b = m['build']
    got = _choices(b['parts'], m.get('base') or m['id'], o)
    if got is None:
        return None
    parts, custom, _ = got
    if 'p' in o:          # 0.8.5 Trial (owner: "i cant type inside"): the typed plate goes into the new car's record
        plate = plate_bytes(o['p'])   # (plate words dropped since 0.8.3), and since 0.8.9 a plate design and frame with it
        if plate is None:             # when the car has none (plate_parts: without them the game puts its own plate on)
            return None
        parts, ok, why = plate_parts(m, parts)
        if not ok:
            return dict(m, build=dict(b, sure=False), custom={'plate': None}, pick=i, refused=why)
        custom['plate'] = plate.decode('ascii')
        if why:
            custom['plateTrial'] = why
    if 'b' in o:                                  # 1.1.0: Bulletproof (car_armour)
        parts, custom['armour'] = _armoured(m, parts, o['b']), o['b']
        if parts is None:
            return None
    if set(o) & {'f', 'd', 't', 'a'}:             # 1.2.0: the Car Editor's parts and paint finish (car_editor)
        ed = _edited(parts, m['hash'], body_kind(m), o, b['parts'], m.get('base') or m['id'])
        if ed is None:
            return None
        parts, custom['editor'] = ed[0], ed[1]
    if places_twice(parts, b['parts']):              # 1.2.7: ONE WORD PER PLACE
        return dict(m, build=dict(b, parts=parts, sure=False), custom=custom, pick=i, refused='place_twice')
    return dict(m, build=dict(b, parts=parts, sure=False), custom=custom, pick=i)


def body_kind(m):
    """The class of catalog entry m by its body: a one-off or a police car has its model's; a military jet is a plane."""
    if air_kind(m):                               # 1.2.0: the Police Maverick is a helicopter, not a police car
        return air_kind(m)
    return CLASS_MAP.get(m.get('base_class'), 'other') if m.get('base_class') else _cls(m)


def car_kind(e, model):
    """body_kind of a car of `model` whose entry e may be None (a model no list offers)"""
    if is_air(model):
        return 'helicopter' if e and air_kind(e) == 'helicopter' else 'plane'
    e = e or catalog_data()['by_hash'].get(model)
    return body_kind(e) if e and e.get('id') else 'other'


# 1.2.7: words no game-written save holds, which this editor never adds to a car (a car that holds one keeps it). Save
# Garage 1.61.0 by NotHGM (a947c137, REAR TINT NONE): light_tint_rear_none ef849027 is in 0 of 585 car records; a car with
# no rear tint has no rear tint word, so Save Garage's "None" takes the word out. Its 1.61.0 lists still offered it for
# the PMP 700 (engine/neon/car_editor.json since 1.2.7 does not: tools/car_editor_data.py DROP)
NOT_IN_GAME_WORDS = frozenset({0xef849027})


# ONE WORD PER PLACE (1.2.7, 2026-12-16; the save-format study of the 629 saves on this PC): the game keeps one word per
# place of a car. Bulletproof level 2 wrote two tyre and two body grades, and after driving the second ones were gone on
# 3 of 3 cars of the owner's PS5 test; of 2,486 different records only 9 hold two words of one place, 5 of them that
# level 2. So nothing this editor writes may hold two words of one place that the car (or the build it starts from) did
# not hold already: places_twice is checked on every add (_add_phone_cars, pick_entry) and every tune (_tune_cars). A whole
# car copied as it is (a share code, a saved look: the 'x' pick) keeps what that car held; only what we add is checked.
# A place: car_armour.KIND for the armour words (they are in no part list), else car_editor.place_of.
def word_place(w):
    w &= 0xffffffff
    k = car_armour.KIND.get(w)
    return 'armour_' + k if k else car_editor.place_of(w)


def places_twice(parts, before=()):
    """The places (sorted) where `parts` holds two or more different words, other than exactly the words `before` holds
    there (a car keeps what the game itself gave it)."""
    def by(ws):
        out = {}
        for w in ws:
            p = word_place(w)
            if p is not None:
                out.setdefault(p, set()).add(w & 0xffffffff)
        return out
    now, was = by(parts), by(before)
    return sorted(p for p, ws in now.items() if len(ws) > 1 and ws != was.get(p))


_POLICE_KIT = []


def _police_kit():
    """1.2.7 (crash study 3b): Save Garage's police markers and roof light bars (sgx garagepolice POLICE_MARKERS and
    ROOF_BARS, by NotHGM): the words that make a car a police look there."""
    if not _POLICE_KIT:                           # (one list with car_editor.police_kit, whose may() and plan() keep the kit too)
        _POLICE_KIT.append(frozenset(car_editor.police_kit()))
    return _POLICE_KIT[0]


def _police_kept(before, after, model):
    """True when a Car Editor edit leaves a police car's kit as it was: every kit word it held stays, and its places take
    no word that is not the model's own (own-only). A car with none of them: True."""
    kit = [w & 0xffffffff for w in before if w & 0xffffffff in _police_kit()]
    if not kit:
        return True
    after_s, before_s = {w & 0xffffffff for w in after}, {w & 0xffffffff for w in before}
    places = {car_editor.place_of(w) for w in kit} - {None}
    return set(kit) <= after_s and all(w in before_s or car_editor.own(model, w) for w in after_s - before_s
                                       if car_editor.place_of(w) in places)


def _edited(parts, model, kind, o, factory, mid):
    """1.2.0 The Car Editor's options f (parts on), d (parts off) and t (paint finish) of a pick or a tune on a parts list:
    car_editor.plan's answer, or None when one does not check. A place of `m` or `l` can not be one of f or d too.
    2.1.8 (Trial): option a, the words of f the user put on through Any part on any car after its warning (car_editor.may
    anyway: only the untested refusals go, never what is known to break); every word of a must be one of f."""
    put, off, anyway = (car_editor.parse(o[k]) if k in o else [] for k in ('f', 'd', 'a'))
    if put is None or off is None or anyway is None or not set(anyway) <= set(put):
        return None
    taken = {car_editor.place_of(_hex8(w) or 0) for k in ('m', 'l') if k in o for w in o[k].split(',')} - {None}
    if taken & {car_editor.place_of(w) for w in put + off}:
        return None
    try:
        got = car_editor.plan(parts, model, kind, put, off, o.get('t'), factory, anyway)
    except ValueError:
        return None
    if is_air(model) and air_foreign(model, got[0]) and set(air_foreign(model, got[0])) - set(air_foreign(model, parts)):
        return None
    if {w & 0xffffffff for w in got[0]} & NOT_IN_GAME_WORDS - {w & 0xffffffff for w in parts}:
        return None                               # 1.2.7: NOT_IN_GAME_WORDS (the PMP 700's rear tint "none")
    if not _police_kept(parts, got[0], model):
        return None                               # 1.2.7: a police car keeps its police kit (crash study 3b)
    if boost_free(model, got[0], parts)[1]:
        return None                               # 2026-12-18 BOOST CRASH: no new nitrous or KERS on the Pumper or the wheelchair
    return got


# ---------------- bulletproof and aircraft (1.1.0, 2026-12-14) ----------------
# classes with no glass and no body round the driver, and three vehicles that are no car (car_armour)
NO_ARMOUR_CLASS = ('boat', 'bicycle', 'motorcycle', 'plane', 'helicopter')
NO_ARMOUR = ('apc', 'rhino', 'mobilityscooter')


def armour_can(m):
    """True when catalog entry m can be made bulletproof: a road car with wheels (every armoured build of the game is one)."""
    if not m or (m.get('build') or {}).get('air') or (m.get('base') or m.get('id')) in NO_ARMOUR:
        return False
    kind = CLASS_MAP.get(m.get('base_class'), 'other') if m.get('unique_of') else _cls(m)
    return kind not in NO_ARMOUR_CLASS and _wheel(m['build']['parts']) is not None


def _armoured(m, parts, v, own=False, factory=None):
    """`parts` of a car of entry m with the Bulletproof choice v ('1' or '2'; '0', back to the factory's, only for an owned
    car or a shared build), or None when it does not check. factory: its own build's parts (_factory_of), else entry m's."""
    if v not in (('0', '1', '2') if own else ('1', '2')) or not armour_can(m):
        return None
    return car_armour.put(parts, int(v), m['build']['parts'] if factory is None else factory)


def _factory_of(rec, preset):
    """(entry, its factory part list) of an owned car for Bulletproof. The row's preset says which build it is; a car whose row
    has none (preset 0: a Gauntlet one-off read as the plain Gauntlet, whose own window armour Off would take) is the build of
    its model that differs least from what it wears. The Elegy's widebody (a model of its own no list can add) is an Elegy."""
    cat = catalog_data()
    e = _version_of(rec, preset)
    if e is None:
        x = car_parts.load(_base())['extra'].get(rec['model'])
        e = cat['offer'].get(x['base']) if x is not None else None
        return e, (e or {'build': {'parts': ()}})['build']['parts']
    if preset and _preset_is(e, preset):
        return e, e['build']['parts']
    return e, _closest_build(e, _parts_of(rec['blob']) or ())


_STANCE = re.compile(r'^(suspension|wheel_)')


def _closest_build(e, parts):
    """The part list of the build of entry e's model that differs least from `parts` (armour aside); e's own on a tie.
    2026-12-16 (Stance, Trial): the height and wheel setting words (suspension*, wheel_*) are left out of the comparison too:
    ten of them put on by the Car Editor made another build the closest, so a later d= of one hit that build's own word
    ('factory') and the whole tune was refused (not_in_catalog), and every other place showed that build as the factory."""
    # (2026-12-16 Wraps & stickers: the body colour and paint type words count not, so a colour a user puts on can not turn
    # another build into "the factory's" and then be refused to come off again)
    paint = lambda p: (car_editor.place_of(p) or '').startswith(('paint1_', 'paint2_', 'paint3_', 'manufacturer_paint'))
    bare = lambda ps: {p & 0xffffffff for p in ps if not paint(p & 0xffffffff)} - car_armour.WORDS - {p & 0xffffffff for p in ps if _STANCE.match(car_editor.place_of(p & 0xffffffff) or '')}
    have = bare(parts)
    builds = [e['build']['parts']] + [m['build']['parts'] for m in catalog_data()['offer'].values() if m['hash'] == e['hash']] \
        + [x['parts'] for (h, _), x in looks_data()['looks'].items() if h == e['hash']]
    return min(builds, key=lambda ps: len(have ^ bare(ps)))


# 2026-12-14 (stormfinder09 on Discord: a P-996 LAZER added stock came; after its colour was changed the app said "we
# couldn't deliver your vehicle", and his other cars got stuck until he reloaded). An aircraft is called under a borrowed
# road car's name and only its record says what comes. In the 385 saves on the owner's PC every aircraft on the phone list
# holds its own build's parts and nothing else (52 rows of 4 models). So a whole parts list for an aircraft may hold only
# words the game's own builds of that model have; another colour's paint words are none of them. The two words the game
# itself put on an aircraft it delivered or parked there are known by model.
AIR_GAME_WORDS = {'polmav': (0x63cbd1d8,), 'mallard': (0x05c29383,)}
_AIR_WORDS = {}
_CAR_WORDS = set()


def air_other(model, parts):
    """The words of air_foreign(model, parts) that are known parts of another vehicle. For an aircraft that is or was out (the
    game wrote its record: all nine sections), where a word no list knows can be one the game itself put there, as the two of
    AIR_GAME_WORDS are."""
    bad = air_foreign(model, parts)
    if bad and not _CAR_WORDS:
        cat, rd = catalog_data(), rims_data()
        for m in cat['offer'].values():
            _CAR_WORDS.update(p & 0xffffffff for p in m['build']['parts'])
        for x in looks_data()['looks'].values():
            _CAR_WORDS.update(p & 0xffffffff for p in x['parts'])
        for ps, _ in looks_data()['stock'].values():
            _CAR_WORDS.update(p & 0xffffffff for p in ps)
        _CAR_WORDS.update(rd['rims'])
        for i in rd['liveries']:
            _CAR_WORDS.update(rd['liveries'][i])
        for slots in rd['mods'].values():
            for opts in slots.values():
                _CAR_WORDS.update(opts)
    return [w for w in bad if w & 0xffffffff in _CAR_WORDS]


def is_air(model):
    """True for the model hash of an aircraft of the catalog (one called under a borrowed name)."""
    return any(m['hash'] == model and m['build'].get('air') for m in catalog_data()['offer'].values())


def air_foreign(model, parts):
    """The words of `parts` that are no part of any build the lists have of aircraft `model` (hash): [] for a sound one, and
    for a model that is no aircraft."""
    if not is_air(model):
        return []
    if model not in _AIR_WORDS:
        cat, rd, cp = catalog_data(), rims_data(), car_parts.load(_base())
        own = set(TRACKER_PARTS) | {0x499debec, 0x6cfddd3e}      # Save Garage 1.54.0: the aircraft's and the military tracker
        ids = {m.get('base') or m['id'] for m in cat['offer'].values() if m['hash'] == model}
        for m in cat['offer'].values():
            if m['hash'] == model:
                own.update(p & 0xffffffff for p in m['build']['parts'])
        for (h, _), x in looks_data()['looks'].items():
            if h == model:
                own.update(p & 0xffffffff for p in x['parts'])
        for i in ids:
            own.update((looks_data()['stock'].get(i) or ((), None))[0])
            own.update(rd['liveries'].get(i, ()))
            own.update(AIR_GAME_WORDS.get(i, ()))
            mine = rd['mods'].get(i, {})
            for s in mine:
                own.update(mine[s])
                own.update(car_parts.members(cp, mine, s))
        try:                                      # 2.1.5: the game's own armed configuration of that model (Armed, Trial)
            from . import garage_air
            own.update(garage_air.armed_words(model))
        except ImportError:                       # never in a build (engine/garage_air.py ships with it): no Armed version then
            pass
        _AIR_WORDS[model] = frozenset(own)
    return [p for p in parts if (p & 0xffffffff) not in _AIR_WORDS[model]]


_CARS = {}


def _box(v):
    """[left, top, right, bottom] in % of the picture, a real box."""
    return (isinstance(v, list) and len(v) == 4 and all(isinstance(x, (int, float)) and 0 <= x <= 100 for x in v)
            and v[0] < v[2] and v[1] < v[3])


def cars_data():
    r"""engine\rims\cars.json, loaded once: {cars {model id: sha256}, w {model id: [x %, y %] of the front wheel}, b {model id: [l, t, r, b] % outline}, source}.
    The pictures (rims\cars\<id>.webp) are six.mics.dev's (Mic Scripts), one per model, all from one angle."""
    if not _CARS:
        try:
            with open(os.path.join(_base(), 'rims', 'cars.json'), 'rb') as f:
                d = json.loads(f.read())
            cars = {k: v for k, v in (d.get('cars') or {}).items() if isinstance(v, str) and re.fullmatch(r'[0-9a-f]{64}', v)}
            _CARS.update(cars=cars, w={k: v for k, v in (d.get('w') or {}).items() if k in cars},
                          b={k: v for k, v in (d.get('b') or {}).items() if k in cars},
                          w2={k: v for k, v in (d.get('w2') or {}).items() if k in cars},
                          d={k: v for k, v in (d.get('d') or {}).items() if k in cars and isinstance(v, (int, float))},
                          # the body-paint layer (<id>_body.webp, its sha256) and the measured front / rear rim boxes (%)
                          body={k: v for k, v in (d.get('body') or {}).items() if k in cars and isinstance(v, str) and re.fullmatch(r'[0-9a-f]{64}', v)},
                          rf={k: v for k, v in (d.get('rf') or {}).items() if k in cars and _box(v)},
                          rr={k: v for k, v in (d.get('rr') or {}).items() if k in cars and _box(v)}, source=d.get('source') or {})
        except (OSError, ValueError, AttributeError, TypeError):
            _CARS.update(cars={}, w={}, b={}, w2={}, d={}, body={}, rf={}, rr={}, source={})
    return _CARS


_MODPICS = {}


def modpics_data():
    r"""engine\rims\modpics.json, loaded once: {pics {part name: sha256}, source}. Each picture (rims\mods\<part>.webp) is
    the car with that one tuning part fitted, taken from six.mics.dev's own 3D viewer (Mic Scripts) with the owner's account."""
    if not _MODPICS:
        try:
            with open(os.path.join(_base(), 'rims', 'modpics.json'), 'rb') as f:
                d = json.loads(f.read())
            _MODPICS.update(pics={k: v for k, v in (d.get('pics') or {}).items()
                                  if isinstance(k, str) and re.fullmatch(r'[a-z0-9_]{1,48}', k) and isinstance(v, str) and re.fullmatch(r'[0-9a-f]{64}', v)},
                            source=d.get('source') or {},
                            # where the part sits on its picture ([l, t, r, b] percent; tools\studio\mod_spots.py)
                            spots={k: [float(x) for x in v] for k, v in (d.get('spots') or {}).items()
                                   if isinstance(k, str) and isinstance(v, list) and len(v) == 4
                                   and all(isinstance(x, (int, float)) and 0 <= x <= 100 for x in v) and v[2] > v[0] and v[3] > v[1]})
        except (OSError, ValueError, AttributeError, TypeError):
            _MODPICS.update(pics={}, source={}, spots={})
    return _MODPICS


def studio_info(m):
    """What the Car Studio offers for catalog entry m: its rim now (model name) or None (no rim part: no rim choice), and
    its paint jobs (hex), in rims.json's order; 'car': the model's studio picture and where its front wheel is, or None."""
    rd = rims_data()
    cd = cars_data()
    pic = mid = m.get('base') or m['id']
    cp = car_parts.load(_base())
    have, proof = set(m['build']['parts']), cp['proof'].get(mid, {})
    paints = sorted(rd['liveries'].get(mid, ()))
    _, plate_ok, plate_no = plate_parts(m, m['build']['parts'])
    mods = {}
    for s, x in _studio_slots(mid).items():
        mods[s] = dict(x, now=next((o[0] for o in x['opts'] if int(o[0], 16) in have), None))
    return {'rim': _wheel(m['build']['parts']), 'paints': ['%08x' % p for p in paints],
            'paintNow': next(('%08x' % p for p in m['build']['parts'] if p in set(paints)), None),
            'rimsOk': ['%08x' % p for p in sorted(proof.get(car_parts.RIMS, ()))],
            'paintsOk': ['%08x' % p for p in paints if p in proof.get(car_parts.LIVERY, ())],
            'paintNames': {'%08x' % p: cp['paint_names'][p] for p in paints if p in cp['paint_names']},
            'plate': {'ok': plate_ok, 'why': plate_no},
            'armour': dict(car_armour.read(m['build']['parts']), can=armour_can(m)),      # 1.1.0 Bulletproof
            'mods': mods, 'car': {'pic': pic, 'w': cd['w'].get(pic) or [48, 78], 'b': cd['b'].get(pic) or [10, 20, 90, 80],
                                  'w2': cd['w2'].get(pic) or [90, 60], 'd': cd['d'].get(pic) or 12,
                                  'body': pic in cd['body'], 'rf': cd['rf'].get(pic), 'rr': cd['rr'].get(pic),
                                  # the files' own fingerprints, for the picture addresses (a new picture is never a cached old one)
                                  'pv': cd['cars'][pic][:12], 'bv': (cd['body'].get(pic) or '')[:12]} if pic in cd['cars'] else None}


_SLOTS = {}


def _studio_slots(mid):
    """0.8.9: model mid's mod slots for the page, sorted by group then label: {slot: {label, group, now None, opts [[hex,
    part name or None, shown name]], ok [the options with proof], pics, spots}}. Built once per model: its versions share
    the lists (studio_info puts its own 'now' in)."""
    if mid not in _SLOTS:
        cp = car_parts.load(_base())
        mp, sp = modpics_data()['pics'], modpics_data().get('spots') or {}
        proof, out = cp['proof'].get(mid, {}), {}
        info = lambda s: cp['slots'].get(s) or {'label': s, 'group': 'body'}
        slots = rims_data()['mods'].get(mid, {})
        for s in sorted(slots, key=lambda s: (car_parts.GROUPS.index(info(s)['group']), info(s)['label'], s)):
            opts = slots[s]
            if mid in BOOST_CRASH_IDS and set(opts) & BOOST_WORDS:
                continue                          # 2026-12-18 BOOST CRASH: no boost slot for the Pumper and the wheelchair
            out[s] = {'label': info(s)['label'], 'group': info(s)['group'], 'now': None,
                      'opts': [['%08x' % h, n[0], n[1]] for h, n in sorted(opts.items(), key=lambda x: (car_parts.natural(x[1][1]), x[0]))],
                      'ok': ['%08x' % h for h in sorted(opts) if h in proof.get(s, ())],
                      'pics': sorted(n[0] for n in opts.values() if n[0] in mp),
                      'spots': {n[0]: sp[n[0]] for n in opts.values() if n[0] in mp and n[0] in sp}}
        _SLOTS[mid] = out
    return _SLOTS[mid]


SHARED = ('paints', 'rimsOk', 'paintsOk', 'paintNames')


def pack_studio(items):
    """0.8.9: the catalog's `items` (changed in place) without what they repeat: every version of a car carried its model's
    whole list of parts (7 of 9 MB). -> {slots [[slot, label, group]], opts [each list of options once], sets [{SHARED ...,
    mods [[slot index, opts index, ok, pics (both as places in opts), spots]]}]}; an item's studio keeps its own fields, 'set' (its
    place in sets) and 'now' {slot: part fitted}. The page builds the full studio again when the catalog comes in
    (app.js unpackCatalog), the same as studio_info made it."""
    out, at = {'slots': [], 'opts': [], 'sets': []}, {}

    def ref(table, v):
        k = (table, json.dumps(v))
        if k not in at:
            at[k] = len(out[table])
            out[table].append(v)
        return at[k]

    for it in items:
        s = it.get('studio')
        if not s:
            continue
        mods = []
        for name, x in s['mods'].items():
            hexes, names = [o[0] for o in x['opts']], [o[1] for o in x['opts']]
            mods.append([ref('slots', [name, x['label'], x['group']]), ref('opts', x['opts']),
                         [hexes.index(h) for h in x['ok']], [names.index(p) for p in x['pics']], x['spots']])
        st = {k: v for k, v in s.items() if k not in SHARED and k != 'mods'}
        st['set'] = ref('sets', dict({k: s[k] for k in SHARED}, mods=mods))
        st['now'] = {n: x['now'] for n, x in s['mods'].items() if x['now']}
        it['studio'] = st
    return out


def stock_build(name, item=None):
    """0.8.9: item: the car's item, for an unlocks.json car whose model name is not known there ('car_29975587' is the '88
    Comet): its build is found by it.
    2026-12-05 (the owner: "I spawned a car from the phone, it came without wheels"): a 0.3.x stock car (unlocks.json,
    no record of its own) was parked with link 0, and the game built the Jubilee for it with no rim (140 parts, no rim;
    its own Jubilees: 15 of 17 with one). For such a car money._add_cars now writes this catalog build as its record (a
    parked one, laid out 1,7, no tracker): (spec, model hash, parts), or None (no catalog build, an aircraft, or a build
    with no rim part: those stay as before). Trial."""
    m = (catalog_data().get('by_hash') or {}).get(money.joaat(name)) or (catalog_data().get('by_item') or {}).get(item)
    b = (m or {}).get('build') or {}
    rims = set(rims_data().get('rims') or ())
    parts = _no_plate_words(_no_tracker_parts([p for p in b.get('parts') or () if p != OMITTED_PART]))   # 0.8.3
    if not parts or b.get('air') or not b.get('spec') or not any(p in rims for p in parts):
        return None
    return b['spec'], m['hash'], parts


def _plate(plates):
    """PLATE_PREFIX + random capitals and digits, 8 in all, unique in the save (Neon Tide with_edits keeps plates unique;
    its own are 'NT' + 6 base-36 characters)."""
    while True:
        p = PLATE_PREFIX + ''.join(money._RNG.choice(PLATE_CHARS) for _ in range(PLATE_LEN - len(PLATE_PREFIX)))
        if p not in plates:
            plates.add(p)
            return p.encode('ascii')


def _spare_item(items, basket):
    """The item an aircraft's row borrows (Neon Tide with_edits): the first sure, non-air build, in Neon Tide's BUILDS order
    (by model hash), whose item no row names and whose model is not in the basket. That car then reads as owned."""
    return next((item for model, item in catalog_data()['spares'] if item not in items and model not in basket), None)


def _dup(m):
    """phone_duplicate naming the car (0.6.2, the owner: "how can I know which car"): the page shows the detail."""
    return _named(SaveError('phone_duplicate'), _name(m))


def _named(e, name, key=None):
    """0.8.9: refusal e naming the car it is about: one car refuses the whole Prepare, so the page says which one.
    1.2.7 (plan I4): and e.car = {'key': its record key (8 hex; None for a new car), 'name', 'reason': the refusal's code},
    so the page can say "The <car> cannot take this change: <reason>" and offer to leave that car out. Nothing is written."""
    e.detail = 'Car: %s' % name
    e.car = {'key': '%08x' % (key & 0xffffffff) if isinstance(key, int) else key, 'name': name, 'reason': str(e)}
    return e


def _leaving_keys(st, leaving):
    """The record keys of the cars whose row guids (text) are in `leaving`: the same Prepare takes them out, so their plates
    are free for the cars that come in or stay (0.8.9: a Swap can keep the old car's plate)."""
    out = {str(g) for g in leaving or ()}
    return {st['row_keys'][r] for r in range(st['rows']) if str(st['cols']['guid'][r]) in out and st['row_keys'][r]} if out else set()


def _add_phone_cars(inv_txt, veh_txt, ids, used=None, rule='rows', allow_trials=True, skip_owned=False, items_max=None,
                    cap=None, leaving=()):
    """Add the catalog vehicles `ids` (model ids, in pick order) to the phone list. Section texts in, section texts out:
    (inventory text, vehicle text, log). Refuses the whole basket (SaveError) when any pick is refused: not_in_catalog,
    phone_duplicate (owned, or picked twice), trial_not_allowed, pool_untested (allow_trials False and the new rows would
    go under the untested pool), phone_full, items_limit (Items above items_max), no_flying_name (no unused "Flying" word
    left for an aircraft), no_spare_item, no_street_vehicle, layout_changed, catalog_missing. `used`: guids already taken
    (shared with the other writers of one money.patch pass). The editor calls patch_phone, which takes these from the
    policy (trials off and Items <= ITEMS_TESTED unless the policy says otherwise). cap (0.8.5e, money.patch only): on a
    list already past LIMIT rows, the rows it had before cars were swapped out; the list may then hold up to that many
    again, because each new car goes into the row of the car it replaces (place_swapped), never past the LIMIT-th row."""
    _rule(rule)
    cat = catalog_data()
    if not cat['ok']:
        raise SaveError('catalog_missing')
    st = _state(inv_txt, veh_txt)
    if st['why']:
        raise SaveError(ERRORS[st['why']])
    done = tested()
    picks, basket, versions, skipped, same = [], set(), set(), [], set()
    for i in ids:
        m = pick_entry(i)                         # a plain id, or one with Car Studio choices
        if m is None:
            raise SaveError('not_in_catalog')
        if m.get('refused'):                      # 0.8.9: a plate on a car the game gives none (plate_parts), a look without a wheel
            raise _named(SaveError(m['refused']), _name(m))
        # 0.8.9: the same version twice is refused, two versions of one model are not: the game's own saves hold several
        # cars of one model side by side (3 Emerus in one save, 7 widebody Elegys, plain and one-off cars of a model
        # together), each with a row, a record and a serial of its own, as every car added here has
        if m['id'] in versions or (m['hash'] in basket and not allow_trials):
            raise _dup(m)
        if m['hash'] in basket:                   # review 2: a Trial, the log says which (sameModel)
            same.update(x['id'] for x in picks + [m] if x['hash'] == m['hash'])
        versions.add(m['id'])
        basket.add(m['hash'])
        if _dup_version(m, st, allow_trials):     # 0.7.7: a second car of a model only as a Trial (2.1.10: armed looks)
            if skip_owned:
                skipped.append(i)
                continue
            raise _dup(m)
        if not allow_trials and trial(m, done):
            raise _named(SaveError('trial_not_allowed'), _name(m))
        picks.append(m)
    k, n = len(picks), st['rows']
    under = sum(len(_child_rows(m['hash'])) for m in picks)     # MOD_ROWS or the trunk: main-list rows, each one Item too
    new_items = k + under
    pool = _pool_trial(st)
    log = {'what': 'phonecars', 'added': [m['id'] for m in picks], 'skipped': skipped, 'rows': [n, n + k],
           'cars': [st['cars'], st['cars'] + k], 'records': k, 'rule': rule, 'sameModel': [m['id'] for m in picks if m['id'] in same],
           'items': [st['registry'], st['registry'] + new_items], 'mainRows': under,
           'itemsOver': st['registry'] + new_items > ITEMS_TESTED, 'placement': _placement(st), 'placementTrial': pool,
           'vehicles': []}
    if k and pool and not allow_trials:
        raise SaveError('pool_untested')
    if (n if rule == 'rows' else st['cars']) + k > max(LIMIT, cap if type(cap) is int else 0):
        raise SaveError('phone_full')
    if items_max is not None and st['registry'] + new_items > items_max:
        raise SaveError('items_limit')
    if not k:
        return inv_txt, veh_txt, log
    if used is None:
        used = money._used_guids(st['invs'])
    keys, plates, items, words = set(st['keys']) | {0}, set(st['plates']), set(st['items']), set(st['flying_words'])
    numbers = {x['b24'] for x in st['recs']} - {0, None}              # record numbers the save already uses
    serials = {x & 0xffffffff for x in st['cols']['serial']} | cat['configs'] | {0}
    inv0 = st['invs'][0]
    parents = money._data(inv0.get(K_PARENTS))
    main_n = len(money._data((inv0.get(money.K_MAIN) or {}).get(money.K_GUID)))
    if under and (not parents or not main_n):
        raise SaveError('layout_changed')               # never in a save: ParentGuids and the main list are never empty
    gone = _leaving_keys(st, leaving)
    kept = {_plate_raw(r['blob']) for r in st['recs'] if r['key'] in gone} - {None}   # 1.2.7: a Swap may keep such a plate
    stay = {_squash(x) for r in st['recs'] if r['key'] not in gone for x in (r['plate'], _raw_plate(r['blob'])) if x}
    cols, recs, added = {c: [] for c in COL_KEYS}, [], []
    mains, reg, new_par = {c: [] for c in MAIN_COLS}, [], []
    parent = st['parent']
    if _placement(st) == 'personal_empty':          # never under the pool: personal storage (see _personal_home)
        idx, g = _personal_home(st)
        if idx is None:
            new_par.append(g)
            idx = len(parents)
        parent = idx
    par_first = list(new_par)
    for j, m in enumerate(picks):
        b = m['build']
        if b.get('air'):                            # Neon Tide with_edits: a borrowed item and "Flying <word>"
            item = _spare_item(items, basket)
            if item is None:
                raise _named(SaveError('no_spare_item'), _name(m))
            # the first word no Flying row of the save uses yet (Neon Tide save.rs phone_names counts rows instead, which
            # repeats names once a save holds other Flying rows or more than 16): 16 aircraft at most
            word = next((w for w in NICK_WORDS if w not in words), None)
            if word is None:
                raise _named(SaveError('no_flying_name'), _name(m))
            words.add(word)
            nick = (NICK_FLYING, word)
        else:
            item, nick = b['item'], (0, 0)
        items.add(item)
        mod_rows = _child_rows(m['hash'])          # MOD_ROWS, or (1.2.7) the model's trunk row
        while True:                                 # random and unused in records and rows (the plan; Neon Tide derives
            key = money._fresh(keys, 1, 2 ** 32 - 1)   # it); with MOD_ROWS also a record number no record has yet
            number = _number(key, m['hash'])
            if number not in numbers:
                break
        if number:
            numbers.add(number)
        own = (m.get('custom') or {}).get('plate')
        if own:                                     # Car Studio: the owner's plate, never one the save already uses
            if _squash(own) in stay:                # (the plate of a car the same Prepare takes out is free)
                raise _named(SaveError('plate_taken'), '%s (%s)' % (_name(m), own.strip()))
            if plate_blank_end(own.ljust(PLATE_LEN).encode('ascii')) and own.ljust(PLATE_LEN).encode('ascii') not in kept:
                raise _named(SaveError('plate_blank_end'), '%s (%s)' % (_name(m), own.strip()))   # 1.2.7: the game drops it
            stay.add(_squash(own))
            plates.add(own.strip())
            plate = own.ljust(PLATE_LEN).encode('ascii')
        else:
            plate = _plate(plates)
        written = _no_plate_words([p for p in b['parts'] if p != OMITTED_PART])     # 0.8.3: the plate shows
        base = (catalog_data()['offer'].get(m.get('id')) or {}).get('build') or {}
        look = (m.get('custom') or {}).get('look') and look_parts((m.get('pick') or '').partition('|x=')[2].split('|')[0])
        if places_twice(written, look or (base.get('parts') if base.get('parts') is not None else written)):
            raise _named(SaveError('place_twice'), _name(m))     # 1.2.7: ONE WORD PER PLACE
        blob = build_record(b['spec'], m['hash'], written, plate, st['footer'], number)
        recs.append(_record_text(key, blob))
        # SerialNumbers: the build's configuration (Neon Tide VEHICLE_COLUMNS Config), or for a model with MOD_ROWS one of
        # its own (save.rs with_edits: joaat("neontide:<id>:<key>")): here random, unused by any row and any build
        # 0.6.5: a police / emergency configuration too (Save Garage: "the car gets a serial of its own")
        # 0.8.3 (car audit, Save Garage RED TAG): no game-written row uses a configuration as its serial: always fresh
        serial = money._fresh(serials, 1, 2 ** 32 - 1)
        serials.add(serial)
        row = dict(ROW_FIXED, guid=money._fresh(used, 1, 2 ** 63 - 1), parent=parent, item=item, serial=serial,
                   nick1=nick[0], nick2=nick[1], key=key, preset=b.get('preset') or 0, radio=st['radio'])
        for k_, name, enc in VEH_COLS:
            cols[k_].append(_cell(row[name], enc))
        reg.append(((n + j) << 4) | 2)
        kids, pidx = [], None
        if mod_rows:                                # save.rs added_rows / add_main_row: one main-list row each, under the
            new_par.append(row['guid'])             # new row (its guid added to ParentGuids once), quantity 1, registered
            pidx = len(parents) + len(new_par) - 1  # (row << 4) | 1 right after the vehicle's own entry
            for it, sl, fl in mod_rows:
                g, r1 = money._fresh(used, 1, 2 ** 63 - 1), main_n + len(mains[money.K_GUID])
                for c, v in zip(MAIN_COLS, (g, pidx, it & 0xffffffff, sl & 0xffffffff, 1, fl)):
                    mains[c].append(money._text(v))
                reg.append((r1 << 4) | 1)
                kids.append({'guid': g, 'row': r1, 'item': it & 0xffffffff, 'slot': sl & 0xffffffff, 'flag': fl})
        added.append({'id': m['id'], 'pick': m.get('pick'), 'want': written,
                      # the plate as it reads back (_walk drops the padding spaces of a short Car Studio plate)
                      'model': m['hash'], 'spec': b['spec'], 'key': key, 'plate': plate.decode('ascii').rstrip(),
                      'item': item, 'air': bool(b.get('air')), 'row': n + j, 'values': row, 'len': len(blob),
                      'text': recs[-1], 'phoneName': 'Flying %s' % NICK_NAMES[NICK_WORDS.index(nick[1])] if nick[0] else None,
                      'flags': trial_flags(m) + ([_placement(st)] if pool else []), 'number': number, 'serial': serial,
                      'parts': len(written), 'plateWords': len(b['parts']) - b['parts'].count(OMITTED_PART) - len(written), 'look': m.get('look'),
                      'parentIndex': pidx, 'kids': kids})
    new_inv = money._append_rows(inv_txt, 0, K_TABLE, cols)
    if mains[money.K_GUID]:
        new_inv = money._append_rows(new_inv, 0, money.K_MAIN, mains)
    new_inv = money._append(new_inv, 0, K_ITEMS, b','.join(b'%d' % x for x in reg))
    if new_par:
        new_inv = money._append(new_inv, 0, K_PARENTS, b','.join(b'%d' % g for g in new_par))
    new_veh = _append_records(veh_txt, recs)
    _verify_add(inv_txt, new_inv, veh_txt, new_veh, st, added, reg, par_first, gone)
    log['vehicles'] = [dict({x: a[x] for x in ('id', 'key', 'plate', 'item', 'air', 'row', 'len', 'phoneName', 'flags',
                                               'number', 'serial', 'parts', 'look', 'parentIndex')},
                            mainRows=[x['row'] for x in a['kids']]) for a in added]
    return new_inv, new_veh, log


def patch_phone(inv_txt, veh_txt, ids, used=None, policy=None, cap=None):
    """money.patch's one call into this module: refuses phone_not_enabled unless the policy turns the phone list on, then
    _add_phone_cars with the policy's rule, trials (default off) and Items ceiling (default ITEMS_TESTED). cap (0.8.5e):
    see _add_phone_cars. policy['leaving'] (0.8.9, money.patch only): the row guids (text) of the cars the same Prepare takes
    out after this: their plates are free."""
    pol = phone_policy(policy)
    if not pol['phone']:
        raise SaveError('phone_not_enabled')
    return _add_phone_cars(inv_txt, veh_txt, list(ids), used, pol['phone_rule'], pol['phone_trials'], False, pol['items_max'],
                           cap, (policy or {}).get('leaving') or ())


def _squash(plate):
    """A plate as people compare two of them: capitals and digits, one space where there are any ('FX7  50U' = 'FX7 50U')."""
    return ' '.join((plate or '').split())


def _verify_add(old_inv, new_inv, old_veh, new_veh, st, added, reg_tail, par_first=(), leaving=frozenset()):
    """The edit must be the old save plus exactly these rows, registry entries, ParentGuids entries and records
    (money._verify_unlocks: every old value in place, columns of one length, each new row registered once, valid parents,
    old records an unchanged prefix, new CRCs right), and read back as written: values, signs, record bytes, a 1:1 key
    join, plates unique; for a model with MOD_ROWS also its rows under it in order, its record number and its serial,
    each used once in the save."""
    k, n = len(added), st['rows']
    money._verify_unlocks(old_inv, new_inv, old_veh, new_veh, cars=k)
    want = json.loads(old_inv)                    # the whole section: the old one plus exactly the new values
    inv = want[CODE]['$0xd3f59a5e']['$0x789bdd41'][0]
    for key, name, enc in VEH_COLS:
        _vals(inv, K_TABLE, key).extend(json.loads(_cell(a['values'][name], enc)) for a in added)
    _vals(inv, None, K_PARENTS).extend(par_first)  # personal storage's own entry, when it had none ('personal_empty')
    for a in added:
        for x in a['kids']:
            for c, v in zip(MAIN_COLS, (x['guid'], a['parentIndex'], x['item'], x['slot'], 1, x['flag'])):
                _vals(inv, money.K_MAIN, c).append(v)
        if a['kids']:
            _vals(inv, None, K_PARENTS).append(a['values']['guid'])
    _vals(inv, None, K_ITEMS).extend(reg_tail)
    wv = json.loads(old_veh)
    wv[CODE][K_VEH_BLOCK][K_RECS].extend(json.loads(a['text']) for a in added)
    if json.loads(new_inv) != want or json.loads(new_veh) != wv:
        raise SaveError('verify_failed')
    new = _state(new_inv, new_veh)
    if new['why'] is not None or new['rows'] != n + k or new['cars'] != st['cars'] + k or new['street'] != st['street']:
        raise SaveError('verify_failed')
    reg = money._data(money._invs(new_inv)[0][K_ITEMS])
    if reg[len(reg) - len(reg_tail):] != list(reg_tail) or len(reg) != st['registry'] + len(reg_tail) \
            or len(reg_tail) != k + sum(len(a['kids']) for a in added):
        raise SaveError('verify_failed')
    recs = new['recs'][len(st['recs']):]
    if len(recs) != k:
        raise SaveError('verify_failed')
    serials = [x & 0xffffffff for x in new['cols']['serial']]
    for j, (a, rec) in enumerate(zip(added, recs)):
        r = n + j
        if any(_norm(new['cols'][name][r], enc) != _norm(a['values'][name], enc) for _, name, enc in VEH_COLS):
            raise SaveError('verify_failed')
        if not rec['sound'] or rec['key'] != a['key'] or rec['model'] != a['model'] or rec['spec'] != a['spec'] \
                or rec['layout'] != REC_LAYOUT or rec['b24'] != a['number'] or rec['plate'] != a['plate'] \
                or not rec['parked'] or rec['footer'] != st['footer'] or len(rec['blob']) != a['len']:
            raise SaveError('verify_failed')
        if sum(1 for x in new['recs'] if x['key'] == a['key']) != 1 or new['row_keys'].count(a['key']) != 1:
            raise SaveError('verify_failed')
        if sum(1 for x in new['recs'] if x['key'] not in leaving and _squash(a['plate']) in (_squash(x['plate']), _squash(_raw_plate(x['blob'])))) != 1:
            raise SaveError('verify_failed')
        if a['kids'] and (not a['number'] or sum(1 for x in new['recs'] if x['b24'] == a['number']) != 1
                          or serials.count(a['serial'] & 0xffffffff) != 1 or a['serial'] in catalog_data()['configs']):
            raise SaveError('verify_failed')
        if a.get('pick'):                         # Car Studio: the customised build exactly (its own plate allowed)
            if not _ours(new, r, any_plate=True) or _parts_of(rec['blob']) != a['want']:
                raise SaveError('verify_failed')
        elif not _ours(new, r) or (_entry_of(rec, _row_preset(new, r)) or {}).get('id') != a['id']:
            raise SaveError('verify_failed')


def add_phone_cars(b, ids, rule='rows', allow_trials=True, skip_owned=False, items_max=None):
    """Save bytes in, (new save bytes, log) out: the catalog vehicles `ids` added to the phone list (see _add_phone_cars).
    money._load, the change, money._rebuild; only the inventory and vehicle sections change. The engine's direct way, for
    tools and tests: the editor goes through money.patch -> patch_phone, which applies the build's policy."""
    ents, secs, gaps, head, tail, i_inv, i_veh = _sections(b)
    secs[i_inv], secs[i_veh], log = _add_phone_cars(secs[i_inv], secs[i_veh], list(ids), None, rule, allow_trials,
                                                    skip_owned, items_max)
    return money._rebuild(head, ents, secs, gaps, tail), log


def _vals(inv, lst, key):
    """The Python list holding column `key` of list `lst` (None: the inventory itself), plain or {"$data": [...]}."""
    col = (inv if lst is None else inv[lst])[key]
    return col['$data'] if isinstance(col, dict) else col


def check_garage_picks(inv_txt, veh_txt, models, phone_picks=()):
    """One owned test for both ways (the draft plan's _models_owned), for money.patch before money._add_cars: refuse
    (phone_duplicate) a Garage copies pick (an unlocks.json 'cars' model name) whose model the save already has by _owned
    (a phone aircraft under a borrowed item, a police build under its own item ...) or that the phone basket also picks.
    Garage picks this catalog does not know are left to money._add_cars as today."""
    cat = catalog_data()
    if not cat['ok'] or not models:
        return
    st = _state(inv_txt, veh_txt)
    have = st.get('models') is not None
    garage = {c.get('model'): c for c in money.unlocks().get('cars') or []}
    # a police version is its model: a Garage copy of the tempesta and a phone 'tempesta_police' are one model twice
    picked = {(pick_entry(x) or {}).get('base') or (x.split(CUSTOM_SEP)[0] if isinstance(x, str) else x)
              for x in phone_picks if isinstance(x, str)}
    for name in models:
        c = garage.get(name) or {}
        m = cat['offer'].get(name) or cat['by_item'].get(c.get('item') or joaat('vehiclespec_%s_base_spec_item' % name))
        if m is not None and ((m.get('base') or m['id']) in picked or (have and _owned(m, st))):
            raise _dup(m)


def drop_duplicates(inv_txt, veh_txt, phone, garage, allow_trials=False):
    """0.6.2 (the owner, 2026-12-05: "how can I know which car is added, I have no idea! It should automatically remove it,
    like fix and continue"): the picks that _add_phone_cars / check_garage_picks would refuse as phone_duplicate leave
    the basket instead, and the rest goes on. A phone pick is dropped when its model is already in the save (_owned) or an
    earlier phone pick has its model; a Garage copy (an unlocks.json 'cars' model name) when its model is already in the
    save, a phone pick has it, or an earlier Garage copy is the same car. Anything else (an unknown pick, a save of an
    unknown shape) is kept and left to the writers, which still refuse it. Returns (phone indexes kept, garage indexes
    kept, skipped [{'id', 'name', 'why': 'owned' | 'twice', 'list': 'phone' | 'garage'}]), indexes in the given order."""
    keep_p, keep_g, skipped = list(range(len(phone))), list(range(len(garage))), []
    cat = catalog_data()
    if not cat['ok'] or not (phone or garage):
        return keep_p, keep_g, skipped
    st = _state(inv_txt, veh_txt)
    if st['why']:
        return keep_p, keep_g, skipped
    keep_p, seen, models, picked = [], set(), set(), set()
    for j, x in enumerate(phone):
        m = pick_entry(x)
        if m is None:
            keep_p.append(j)
            continue
        why = 'twice' if m['id'] in seen or (m['hash'] in models and not allow_trials) else \
            'owned' if _dup_version(m, st, allow_trials) else None     # 0.8.9: as _add_phone_cars
        if why:
            skipped.append({'id': x.split(CUSTOM_SEP)[0], 'name': _name(m), 'why': why, 'list': 'phone'})
            continue
        seen.add(m['id'])
        models.add(m['hash'])
        picked.add(m.get('base') or m['id'])
        keep_p.append(j)
    have = st.get('models') is not None
    units = {c.get('model'): c for c in money.unlocks().get('cars') or []}
    keep_g, done = [], set()
    for j, name in enumerate(garage):
        c = units.get(name) or {}
        m = cat['offer'].get(name) or cat['by_item'].get(c.get('item') or joaat('vehiclespec_%s_base_spec_item' % name)) \
            if isinstance(name, str) else None
        key = (m.get('base') or m['id']) if m is not None else name
        why = 'twice' if key in done or (m is not None and key in picked) else \
            'owned' if m is not None and have and _owned(m, st) else None
        if why:
            skipped.append({'id': name, 'name': _name(m) if m is not None else c.get('name') or name, 'why': why, 'list': 'garage'})
            continue
        done.add(key)
        keep_g.append(j)
    return keep_p, keep_g, skipped


def owned_ids(b):
    """The catalog ids the save already has on the player's list (_owned): never offered, never added twice."""
    _, secs, _, _, _, i_inv, i_veh = _sections(b)
    st = _state(secs[i_inv], secs[i_veh])
    if st['why'] == 'layout':
        raise SaveError('layout_changed')
    return sorted(i for i, m in catalog_data()['offer'].items() if _owned(m, st))


def owned_versions(b):
    """0.7.7: the catalog ids the save has as that very version (_own_version): what the page marks Owned."""
    _, secs, _, _, _, i_inv, i_veh = _sections(b)
    st = _state(secs[i_inv], secs[i_veh])
    if st['why'] == 'layout':
        raise SaveError('layout_changed')
    return sorted(i for i, m in catalog_data()['offer'].items() if _own_version(m, st))


# ---------------- undo ----------------
def _array(txt, s, e, key):
    """(start, end) of the inside of column `key`'s flat array between s and e (plain or $data), as money._append_rows finds it."""
    k = txt.find(b'"%s":' % key.encode(), s, e)
    q = txt.find(b']', k, e) if k >= 0 else -1
    if q < 0:
        raise SaveError('layout_changed')
    return txt.rindex(b'[', k, q) + 1, q


def _remove_phone_cars(inv_txt, veh_txt, keys):
    """Take vehicles added here off the list again: their rows and their records, and for a model with MOD_ROWS the rows
    under it and its ParentGuids entry. Their registry entries go, later list-1 and list-2 entries are renumbered, and
    ParentGuids indices after a removed entry are shifted down in every list. Only rows unchanged since this module wrote
    them (_ours) with nothing else hanging under them (_removable) are removed; any other key is refused
    (vehicle_not_found / vehicle_changed) and nothing is written. Before anything else changed the save, this gives back
    the bytes from before the add; after another edit that only appended (rows, ParentGuids entries), that edit stays."""
    st = _state(inv_txt, veh_txt)
    if st['why'] == 'layout':
        raise SaveError('layout_changed')
    keys = [k & 0xffffffff for k in keys]
    if not keys or len(set(keys)) != len(keys):
        raise SaveError('vehicle_not_found')
    rows, kids, pars = [], [], []
    parents = set(money._data(st['invs'][0].get(K_PARENTS)))
    for key in keys:
        r = [i for i, k in enumerate(st['row_keys']) if k == key]
        if len(r) != 1 or key not in st['by_key']:
            raise SaveError('vehicle_not_found')
        if not _removable(st, r[0], parents):      # changed since we wrote it, or something else hangs under it
            raise SaveError('vehicle_changed')
        rows.append(r[0])
        if _mod_rows(st['by_key'][key]['model']) is not None or st['cols']['guid'][r[0]] in parents:   # 1.2.7: its trunk
            p, under = _rows_under(st, r[0])
            pars.append(p)
            kids += [x[5] for x in under]
    # personal storage's ParentGuids entry that an add gave it ('personal_empty'): it goes too when nothing else hangs
    # under it any more and every entry after it goes as well (an entry the game wrote is never one of the last ones)
    extra = ()
    ph = _personal_home(st)
    if ph is not None and ph[0] is not None:
        idx, n_par = ph[0], len(money._data(st['invs'][0].get(K_PARENTS)))
        under = _tree(st)['under'].get(idx, [])
        if under and all(lk == K_TABLE and r in rows for lk, r in under) and all(i in pars for i in range(idx + 1, n_par)):
            pars.append(idx)
            extra = (ph[1],)
    return _drop_vehicles(inv_txt, veh_txt, st, rows, kids, pars, keys, 'phonecars_removed', extra)


def _drop_vehicles(inv_txt, veh_txt, st, rows, kids, pars, keys, what, extra_guids=()):
    """Take vehicle-table rows `rows`, main-list rows `kids` (what hangs under them), ParentGuids entries `pars` and the
    records with keys `keys` out of the sections, then _verify_remove. The registry loses their entries and later list-1 /
    list-2 entries are renumbered; every list's ParentGuids index after a removed entry shifts down. A ParentGuids entry
    taken away must be the guid of a row taken away, and no row that stays may hang under one (else nothing is written)."""
    drop = {K_TABLE: set(rows), money.K_MAIN: set(kids)}
    gone_par = sorted(pars)
    fix = lambda v: v - sum(1 for g in gone_par if g < v)            # a ParentGuids index after the removed entries
    inv0 = st['invs'][0]
    txt = inv_txt
    for lk in money.LISTS:                          # the rows, and the parent index column of every list
        lst = inv0.get(lk)
        n_lk = len(money._data((lst or {}).get(money.K_GUID))) if isinstance(lst, dict) else 0
        gone = drop.get(lk, set())
        if not n_lk or (not gone and not gone_par):
            continue
        cols = [c for c, v in lst.items() if isinstance(v, (dict, list))] if gone else [money.K_PARENT]
        for c in cols:
            s, e = money._list_bounds(txt, 0, lk)
            a, q = _array(txt, s, e, c)
            toks = txt[a:q].split(b',')
            if len(toks) != n_lk:
                raise SaveError('layout_changed')
            if c == money.K_PARENT and gone_par:
                if any(int(t) in gone_par for r, t in enumerate(toks) if r not in gone):
                    raise SaveError('vehicle_changed')          # a row we keep hangs under a vehicle we take away
                toks = [t if fix(int(t)) == int(t) else b'%d' % fix(int(t)) for t in toks]
            txt = txt[:a] + b','.join(t for r, t in enumerate(toks) if r not in gone) + txt[q:]
    q = money._array_end(txt, 0, K_ITEMS)
    a = txt.rindex(b'[', 0, q) + 1
    by_list = {1: drop[money.K_MAIN], 2: drop[K_TABLE]}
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
        q = money._array_end(txt, 0, K_PARENTS)
        a = txt.rindex(b'[', 0, q) + 1
        toks = txt[a:q].split(b',')
        main_guid = money._data((inv0.get(money.K_MAIN) or {}).get(money.K_GUID))
        guids = {st['cols']['guid'][r] for r in rows} | {main_guid[x] for x in kids} | set(extra_guids)
        if any(int(toks[p]) not in guids for p in gone_par):
            raise SaveError('layout_changed')
        txt = txt[:a] + b','.join(t for i, t in enumerate(toks) if i not in gone_par) + txt[q:]
    new_inv = txt
    s = veh_txt.decode('latin-1')
    a, z = money._at(s, CODE, K_VEH_BLOCK, K_RECS)
    els = money._elements(s, a)
    if s[a + 1:z - 1] != ','.join(s[x:y] for x, y in els):
        raise SaveError('layout_changed')
    kept = [s[x:y] for (x, y), rec in zip(els, st['recs']) if rec['key'] not in keys]
    if len(kept) != len(els) - len(keys):
        raise SaveError('vehicle_not_found')
    new_veh = (s[:a + 1] + ','.join(kept) + s[z - 1:]).encode('latin-1')
    _verify_remove(inv_txt, new_inv, veh_txt, new_veh, st, drop, gone_par, keys)
    n, recs = st['rows'], [st['by_key'][k] for k in keys]
    return new_inv, new_veh, {'what': what, 'keys': keys, 'rows': [n, n - len(rows)],
                              'mainRows': sorted(kids), 'parents': gone_par,
                              'removed': [(_entry_of(r, _row_preset(st, st['row_keys'].index(k))) or catalog_data()['by_hash'].get(r['model'], {})).get('id')
                                          for k, r in zip(keys, recs)]}


def _verify_remove(old_inv, new_inv, old_veh, new_veh, st, drop, gone_par, keys):
    """The result must read as the old sections with exactly those rows (vehicle table and main list), registry entries,
    ParentGuids entries and records left out, the later registry entries renumbered and the later ParentGuids indices of
    every list shifted down."""
    want = json.loads(old_inv)
    inv = want[CODE]['$0xd3f59a5e']['$0x789bdd41'][0]
    fix = lambda v: v - sum(1 for g in gone_par if g < v)
    for lk in money.LISTS:
        lst = inv.get(lk)
        if not isinstance(lst, dict):
            continue
        gone = drop.get(lk, set())
        for c, col in lst.items():
            vals = col.get('$data') if isinstance(col, dict) else col if isinstance(col, list) else None
            if vals is not None:
                vals[:] = [fix(v) if c == money.K_PARENT else v for r, v in enumerate(vals) if r not in gone]
    by_list = {1: drop[money.K_MAIN], 2: drop[K_TABLE]}
    reg = _vals(inv, None, K_ITEMS)
    reg[:] = [(((v >> 4) - sum(1 for x in by_list[v & 15] if x < v >> 4)) << 4 | (v & 15)) if (v & 15) in by_list else v
              for v in reg if not ((v & 15) in by_list and v >> 4 in by_list[v & 15])]
    par = _vals(inv, None, K_PARENTS)
    par[:] = [g for i, g in enumerate(par) if i not in gone_par]
    if json.loads(new_inv) != want:
        raise SaveError('verify_failed')
    old_r = json.loads(old_veh)[CODE][K_VEH_BLOCK][K_RECS]
    new_r = json.loads(new_veh)[CODE][K_VEH_BLOCK][K_RECS]
    if new_r != [r for r in old_r if r[K_REC_KEY] & 0xffffffff not in keys]:
        raise SaveError('verify_failed')
    after = _state(new_inv, new_veh)
    if after['why'] == 'layout' or after['rows'] != st['rows'] - len(drop[K_TABLE]):
        raise SaveError('verify_failed')


def remove_phone_cars(b, keys):
    """Save bytes in, (new save bytes, log) out: the vehicles with these record keys (the 'key' of each vehicle in
    add_phone_cars' log, or of vehicles(b) rows marked 'added') taken off the list again, while they are unchanged since
    this module wrote them (_ours)."""
    ents, secs, gaps, head, tail, i_inv, i_veh = _sections(b)
    secs[i_inv], secs[i_veh], log = _remove_phone_cars(secs[i_inv], secs[i_veh], list(keys))
    return money._rebuild(head, ents, secs, gaps, tail), log


def added_keys(b):
    """The record keys of every vehicle unchanged since this module added it (what remove_phone_cars can take back)."""
    return [v['key'] for v in vehicles(b)['rows'] if v['added']]


# ---------------- Replace and Your cars (2026-12-03, owner: "if garage is full or scooter app is full ... replace car
# with the car we choose from save"; "make it good ... check if it works") ----------------
# A replace takes one car on the player's list out completely and, in the same edit, the picked car goes in: on the phone
# list (Scooter Bros) for a phone pick, or into the freed garage spot for a Garage copy. "Out completely": its row, its
# record, its ParentGuids entry and every main-list row under it, at any depth; nothing else of the save changes, and
# later rows and indices are renumbered (_drop_vehicles). Evidence, read-only over the 175 distinct decrypted saves on
# this PC (2026-12-03, 1,529 vehicle rows): no row guid and no record key is written anywhere else in the save than the
# vehicle table, ParentGuids and the record list; every row's record is its own (no key shared); what hangs under a row
# is main-list rows only, at most 2 levels deep. Any car that is not cleanly that is refused (vehicle_changed). A trial
# until the owner's PS5 test; only a policy with replace on (the owner build) reaches it (fail closed).
def _swap_gather(st, r):
    """([main-list rows], [ParentGuids indices], [record keys]) of everything that is vehicle row r, or None when it is
    not cleanly one car (its guid or a row under it in ParentGuids twice, a row of another list under it, a shared record)."""
    t = _tree(st)
    main_guid = t['main'][money.K_GUID]
    kids, pars, seen = [], [], set()
    frontier = [st['cols']['guid'][r]]
    while frontier:
        nxt = []
        for g in frontier:
            at = [i for i, x in enumerate(t['parents']) if x == g]
            if len(at) > 1:
                return None
            if not at:
                continue
            pars.append(at[0])
            for lk, row in t['under'].get(at[0], []):
                if lk != money.K_MAIN or row in seen:
                    return None
                seen.add(row)
                kids.append(row)
                nxt.append(main_guid[row])
        frontier = nxt
    key = st['row_keys'][r]
    keys = []
    if key:
        if st['row_keys'].count(key) != 1 or sum(1 for x in st['recs'] if x['key'] == key) > 1:
            return None
        if key in st['by_key']:
            keys.append(key)
    return kids, pars, keys


def _street_rows(st):
    """The rows a new phone-list vehicle can be put beside (_state's street rule): out of a garage, in personal storage or
    the pool, with a record."""
    cols, cont = st['cols'], st['cont']
    return [r for r in range(st['rows']) if st['row_keys'][r] and st['row_keys'][r] in st['by_key'] and cols['prop'][r] == 0
            and cont[r] is not None and cont[r][0] in STREET_HOMES and cont[r][2] == VEH_STORAGE]


def guid_of(text):
    """A car's row guid as the page sends it (decimal text, signed 64-bit), or None."""
    if not isinstance(text, str) or not re.fullmatch(r'-?[0-9]{1,20}', text):
        return None
    g = int(text)
    return g if -(1 << 63) <= g < (1 << 63) else None


def swap_out(inv_txt, veh_txt, guids, policy=None):
    """money.patch's call for a replace: the cars with these row guids (decimal text) taken out completely, before the
    picked cars go in. Refused unless the policy has replace on (replace_not_enabled); vehicle_not_found for a guid that
    is not exactly one row; vehicle_changed for a car that is not cleanly one car (_swap_gather). Verified (_verify_remove)."""
    if not (isinstance(policy, dict) and policy.get('replace') is True):
        raise SaveError('replace_not_enabled')
    st = _state(inv_txt, veh_txt)
    if st['why'] == 'layout':
        raise SaveError('layout_changed')
    gs = [guid_of(x) for x in guids] if isinstance(guids, list) else [None]
    if not gs or None in gs or len(set(gs)) != len(gs):
        raise SaveError('vehicle_not_found')
    rows, kids, pars, keys = [], [], [], []
    for g in gs:
        r = [i for i, x in enumerate(st['cols']['guid']) if x == g]
        if len(r) != 1:
            raise SaveError('vehicle_not_found')
        got = _swap_gather(st, r[0])
        if got is None:
            raise _named(SaveError('vehicle_changed'), _car_name(st, r[0])[1])
        rows.append(r[0])
        kids += got[0]
        pars += got[1]
        keys += got[2]
    if len(set(kids)) != len(kids) or len(set(pars)) != len(pars):
        raise SaveError('vehicle_changed')
    where = _where(st['invs'][0], st)
    names = [_car_name(st, r)[1] for r in rows]
    new_inv, new_veh, log = _drop_vehicles(inv_txt, veh_txt, st, rows, kids, pars, keys, 'cars_replaced')
    log.update(guids=[str(g) for g in gs], names=names, where=[list(where[r]) for r in rows])
    return new_inv, new_veh, log


# ---------------- 0.8.5e: a swapped-in car takes the old car's place (the owner, 2026-12-09: "im switching cars also
# nothing is working!") ----------------
# The game keeps the first LIMIT rows of the vehicle table only (PS5_ROWS_PROOF). A car comes in at the end of the table:
# on a list already past LIMIT rows (editors that counted only rows with a record made them, this one too before 0.8.5)
# a car swapped in there is never seen in the game. Then each new car goes into the row of the car it replaces: the same
# number on the list. A Trial until the owner's PS5 test; while every new car stands within the first LIMIT rows nothing
# changes (the car at the end, as the PS5 showed working).
def swap_order(orig, final, pairs):
    """The row guids in the order a swap wants: orig the table's row guids before the edit, final after it (rows taken
    out gone, new rows at the end), pairs [(new guid, old guid)]: each new car where its old car was, every other row in
    its order, other new rows at the end."""
    new_of = {old: new for new, old in pairs}
    have = set(final)
    out = []
    for g in orig:
        if g in have:
            out.append(g)
        elif g in new_of and new_of[g] in have:
            out.append(new_of[g])
    taken = set(out)
    return out + [g for g in final if g not in taken]


def place_rows(inv_txt, veh_txt, order, moving):
    """The vehicle table's rows put in the order `order` (row guids, each row once), where only the rows `moving` (guids)
    change places: every other row keeps its order. Each column of the table is reordered the same way. The registry's
    list-2 entries are renumbered, and each moving row's entry, with the run of list-1 entries right after it that are
    main rows under it (as _add_phone_cars writes them), goes just before the entry of the row that follows it in the
    new order, so list-2 entries stay in row order: so in each of the 329 decrypted saves on the owner's PC
    (2026-12-09), and refused (layout_changed) on a save without it. ParentGuids, the main list and the records do not
    change. Verified: the result reads as the old inventory with exactly that order. -> inventory text."""
    st = _state(inv_txt, veh_txt)
    if st['why'] == 'layout' or not st.get('cols'):
        raise SaveError('layout_changed')
    guids, n = list(st['cols']['guid']), st['rows']
    at = {g: r for r, g in enumerate(guids)}
    moving = set(moving)
    if len(at) != n or len(order) != n or set(order) != set(guids) or not moving <= set(guids):
        raise SaveError('verify_failed')
    if [g for g in order if g not in moving] != [g for g in guids if g not in moving]:
        raise SaveError('verify_failed')          # only the moving rows change places
    perm = [at[g] for g in order]                 # new row i is old row perm[i]
    if perm == list(range(n)):
        return inv_txt
    new_row = {old: new for new, old in enumerate(perm)}
    txt = inv_txt
    q = money._array_end(txt, 0, K_ITEMS)
    a = txt.rindex(b'[', 0, q) + 1
    toks = txt[a:q].split(b',')
    reg = [int(t) for t in toks]
    if reg != list(money._data(st['invs'][0].get(K_ITEMS))) or [v >> 4 for v in reg if v & 15 == 2] != list(range(n)):
        raise SaveError('layout_changed')
    spans = {}
    for g in moving:
        r = at[g]
        i = reg.index((r << 4) | 2)
        _, under = _rows_under(st, r)
        kids = {x[5] for x in under or ()}
        j = i + 1
        while j < len(reg) and reg[j] & 15 == 1 and reg[j] >> 4 in kids:
            j += 1
        spans[g] = (i, j)
    skip = {i for i0, j0 in spans.values() for i in range(i0, j0)}
    rest = [(v, t) for i, (v, t) in enumerate(zip(reg, toks)) if i not in skip]
    for g in sorted(moving, key=lambda x: -new_row[at[x]]):   # the last first: the row after it is in place already
        nr = new_row[at[g]]
        i0, j0 = spans[g]
        k = len(rest)
        if nr + 1 < n:
            nxt = (perm[nr + 1] << 4) | 2
            k = next(i for i, (v, _) in enumerate(rest) if v == nxt)
        rest[k:k] = list(zip(reg[i0:j0], toks[i0:j0]))
    new_reg = [(new_row[v >> 4] << 4) | 2 if v & 15 == 2 else v for v, _ in rest]
    out = [t if v & 15 != 2 or new_row[v >> 4] == v >> 4 else b'%d' % w for (v, t), w in zip(rest, new_reg)]
    txt = txt[:a] + b','.join(out) + txt[q:]
    for c in COL_KEYS:
        s, e = money._list_bounds(txt, 0, K_TABLE)
        a, q = _array(txt, s, e, c)
        cells = txt[a:q].split(b',')
        if len(cells) != n:
            raise SaveError('layout_changed')
        txt = txt[:a] + b','.join(cells[o] for o in perm) + txt[q:]
    want = json.loads(inv_txt)
    inv = want[CODE]['$0xd3f59a5e']['$0x789bdd41'][0]
    for c in COL_KEYS:
        vals = _vals(inv, K_TABLE, c)
        vals[:] = [vals[o] for o in perm]
    _vals(inv, None, K_ITEMS)[:] = new_reg
    if json.loads(txt) != want or sorted(new_reg) != sorted(((new_row[v >> 4] << 4) | 2) if v & 15 == 2 else v for v in reg):
        raise SaveError('verify_failed')
    after = _state(txt, veh_txt)
    if after['why'] != st['why'] or after['rows'] != n or after['cars'] != st['cars'] or after['cols']['guid'] != list(order) \
            or [v >> 4 for v in money._data(after['invs'][0].get(K_ITEMS)) if v & 15 == 2] != list(range(n)):
        raise SaveError('verify_failed')
    return txt


def place_swapped(inv_txt, veh_txt, orig, pairs):
    """money.patch's call after a phone-list swap: pairs [(the new car's record key, the row guid of the car it
    replaces)], orig the table's row guids before the edit. While every new car stands within the first LIMIT rows
    nothing changes. Else each new car goes into the row its old car had (place_rows). 2.1.8 (a user's Replace refused
    phone_full: the car he replaced stood past the 40th row): a new car whose old car's place is still past the LIMIT-th
    row takes a free place within the first LIMIT rows when this Prepare left one, i.e. a place there that no car the game
    shows today needs (a car of the first LIMIT taken out with nothing in its place); that place would otherwise go to a car
    from past the LIMIT-th row, which then stays where it was, past it (the game did not show it before either). No car the
    game shows today ever leaves the first LIMIT rows and no other new car is moved. With no such place it is refused
    (phone_full: the game would never show it). -> (inventory text, log or None)."""
    st = _state(inv_txt, veh_txt)
    if st['why'] == 'layout' or not st.get('cols'):
        raise SaveError('layout_changed')
    guids = list(st['cols']['guid'])
    by_key = {k: guids[r] for r, k in enumerate(st['row_keys']) if k}
    news = [(by_key.get(k & 0xffffffff), guid_of(old) if isinstance(old, str) else old) for k, old in pairs]
    if not news or any(g is None or old is None for g, old in news):
        raise SaveError('verify_failed')
    if all(guids.index(g) < LIMIT for g, _ in news):
        return inv_txt, None
    order, took = swap_order(list(orig), guids, news), []
    if any(order.index(g) >= LIMIT for g, _ in news):
        # 2.1.8: the cars past the LIMIT-th row before (hidden) that are still here, and the new cars of the ones that went.
        # From the first of them on, the new cars come first (each keeps its order), then those cars (theirs too): the places
        # within the first LIMIT that cars of the first LIMIT left go to the new cars before the cars from past the LIMIT-th
        # row. Every car before them (all the game showed, and the new cars of those) and every other new row (at the end)
        # stays where swap_order put it.
        hidden = set(list(orig)[LIMIT:])
        late = [g for g in order if g in {n for n, old in news if old in hidden}]
        olds = [g for g in order if g in hidden]
        if late:
            at = min(order.index(g) for g in late + olds)
            was = {g: order.index(g) for g in late}
            order = order[:at] + late + olds + [g for g in order[at:] if g not in hidden and g not in late]
            took = [order.index(g) for g in late if order.index(g) != was[g]]
    shown_now = set(list(orig)[:LIMIT]) & set(guids)
    if any(order.index(g) >= LIMIT for g, _ in news) or any(order.index(g) >= LIMIT for g in shown_now):
        raise SaveError('phone_full')
    moving = [g for g, _ in news if order.index(g) != guids.index(g)]
    txt = place_rows(inv_txt, veh_txt, order, moving)
    log = {'what': 'swap_places', 'rows': [[guids.index(g), order.index(g)] for g, _ in news]}
    if took:
        log['free'] = took                        # 2.1.8: the places within the first LIMIT new cars took (row numbers)
    return txt, log


def phone_room(inv_txt, veh_txt, policy=None):
    """How many vehicles the phone list takes now under the policy's rule and Items ceiling (0 when it cannot take any)."""
    pol = phone_policy(policy)
    return _room(_state(inv_txt, veh_txt), pol['phone_rule'], pol['items_max'])


def _car_name(st, r):
    """(catalog model or None, name) of vehicle row r, as vehicles() names it."""
    key = st['row_keys'][r]
    rec = st['by_key'].get(key) if key else None
    if rec is not None:
        pr = _row_preset(st, r)
        e = _version_of(rec, pr) or _held_of(rec, pr)   # 0.8.9: a changed police car is still the police car
        if e is not None and not e.get('base') and rec['spec'] in catalog_data()['service']:
            return e, _model_name(rec['model'], rec['spec'])[1]     # review 2: a service spec says so, as before ('(police)')
        if e is not None:
            return e, _row_name(e, pr)
        return _model_name(rec['model'], rec['spec'])
    return _item_name(st['cols']['item'][r] & 0xffffffff)


def _row_name(e, preset):
    """Review 2: the name of a car read as entry e. A plain entry with a one-off's name (_merge_same: the Gold Rush Tempesta,
    the Vapid Dominator Buggy) gives that name only to a car whose row holds the one-off's preset; any other (preset 0,
    another preset, a preset not read) keeps the model's plain name."""
    if e.get('plain_name') and not (preset and _preset_is(e, preset)):
        # 2.1.13: a car of a unique car merged into this card (the Speedy Boomazoom) keeps that one's name
        return catalog_data()['preset_names'].get((e['hash'] & 0xffffffff, (preset or 0) & 0xffffffff)) or e['plain_name']
    return _name(e)


def _card_name(m, st):
    """Review 3 (one car, one name): the name of catalog entry m's card. A merged plain entry (plain_name) is named for its
    one-off only when a car of the save has the one-off's name in My cars (_car_name, as my_cars names them); when the save
    has its cars only under the plain name (a built car without the one-off's preset, a row the game has not built yet),
    the card has the plain name. With no car of it in the save, the entry's own name. Only the name changes: what is
    owned and what can be added stay as they were."""
    if not m.get('plain_name') or not st or not st.get('row_keys') or st.get('cols') is None:
        return _name(m)
    if _plain_only(m, st) or not _own_version(m, st):     # 2.1.13: not owned then ("You own the normal one", or a car of
        return _name(m)                                   # another model: the Elegy's widebody): the one-off's name, what it adds
    names = {n for e, n in (_car_name(st, r) for r in range(st['rows'])) if e is not None and e.get('id') == m['id']}
    return m['plain_name'] if names and _name(m) not in names else _name(m)


def save_cars(b):
    """The cars in save b with their pictures, for Save Swap's look at a save before it goes in: [{name, where, garage,
    plate, pending, id, pic, cls}] (pic: the picture stem, None without a credited picture)."""
    _, secs, _, _, _, i_inv, i_veh = _sections(b)
    st = _state(secs[i_inv], secs[i_veh])
    offer = catalog_data()['offer']
    out = []
    for c in my_cars(st):
        m = offer.get(c['id']) or plain_of_id(c['id']) or {}
        pic = m.get('picture') if m.get('picture_credit') else None
        out.append({'name': c['name'], 'where': c['where'], 'garage': c['garage'], 'plate': c['plate'], 'pending': c['pending'],
                    'id': c['id'], 'pic': os.path.splitext(os.path.basename(pic))[0] if pic else None,
                    'cls': _cls(m) if m else 'other', **_look_of(st, c)})
    return out


# ---------------- Saved car looks (2026-12-07, Trial; the owner: "can we take its colour, its skin, exactly the same, and
# spawn it on any other save? add it to our list, with the same photo; a duplicate: replace it with the other") ----------
# A car's whole look is section 1 of its record: about 170 parts (paint, colours, paint job, rims, every tuning part).
# Checked on the owner's saves: a record has only section 1 (parts) and section 7 (plate), so the parts ARE the look.
# A look = the model (catalog id) + that parts list (tracker parts left out). It goes into another save as a new phone car
# (pick '<id>|x=<parts>') or onto a car of the same model the save already has (tune '<key>|x=<parts>', same writer and
# checks as the Car Studio). The plate stays the target car's own (a new car gets the game's plate on delivery).
LOOK_MAX = 400


def look_hex(parts):
    return ''.join('%08x' % (p & 0xffffffff) for p in parts)


def look_parts(text):
    """The parts list of a look's text (8 hex per part), or None when it does not check."""
    if not isinstance(text, str) or not text or len(text) % 8 or len(text) > 8 * LOOK_MAX or not re.fullmatch(r'[0-9a-f]+', text):
        return None
    parts = [int(text[i:i + 8], 16) for i in range(0, len(text), 8)]
    # 2026-12-11 (review of the share codes, F4): Save Garage's marker word too, so every '|x=' pick has the same rule
    # here (before, sharecodes.read alone refused it)
    if parts != _no_tracker_parts(parts) or OMITTED_PART in parts or MARKER_PART in parts:
        return None
    return parts


def look_id(model_id, parts_hex):
    """A saved look's id: the same model and the same parts give the same id (app.car_look_save / car_look_import)."""
    return hashlib.sha1((model_id + parts_hex).encode()).hexdigest()[:12]


def _look_key(st, c):
    """The record key (8 hex) of car c when its look can be saved: a record with the section-1 parts, a catalog model
    whose build has the same spec. None otherwise."""
    try:
        g = next(r for r in range(st['rows']) if str(st['cols']['guid'][r]) == c['g'])
    except StopIteration:
        return None
    key = st['row_keys'][g]
    rec = st['by_key'].get(key) if key else None
    return '%08x' % key if rec is not None and car_look_rec(rec) is not None else None


def _look_of(st, c):
    """{'look': _look_key, 'lookId': the id that look gets when saved (2026-12-08: the page shows Saved by it, whatever
    the plate or the save it came from)}; both None when the look cannot be saved."""
    k = _look_key(st, c)
    lk = car_look_rec(st['by_key'][int(k, 16)]) if k else None
    return {'look': k, 'lookId': look_id(lk['id'], look_hex(lk['parts']))} if lk else {'look': None, 'lookId': None}


def car_look_rec(rec):
    """{id, parts} of a record (its catalog model, its parts without tracker parts), or None."""
    parts = _parts_of(rec['blob'])
    mid = _model_id(rec['model'])
    m = catalog_data()['offer'].get(mid) if mid else None
    if not parts or not m or m['hash'] != rec['model'] or m['build']['spec'] != rec['spec'] or len(parts) > LOOK_MAX:
        return None
    parts = [p for p in _no_tracker_parts(parts) if p not in (OMITTED_PART, MARKER_PART)]   # 2026-12-11: the marker too (F4)
    if _wheel_less(mid, _with_rim(mid, parts)):      # review 2: never a look that makes a car without a wheel
        return None
    return {'id': mid, 'parts': parts}


XK_MAX = 64 * 1024


def car_look_file(text):
    """2026-12-08 (owner: a XenoKing .xkcar car file, "add it so i can swap it with any car"): {id, name, parts (hex), n}
    of the car in a .xkcar file (JSON, format xenoking-gta6-car: car.entry holds the car's record bytes), or None when the
    file is not one or its car is not in our catalog. Only the parts list is used, as for a saved look."""
    try:
        if not isinstance(text, str) or len(text) > XK_MAX:
            return None
        d = json.loads(text)
        if not isinstance(d, dict) or d.get('format') != 'xenoking-gta6-car' or not isinstance(d.get('car'), dict):
            return None
        e = d['car'].get('entry')
        e = json.loads(e) if isinstance(e, str) else e
        arr = next((v.get('$data') for v in e.values() if isinstance(v, dict) and v.get('$content') == 'char_array'), None)
        if not isinstance(arr, list) or not 24 <= len(arr) <= 16384 or not all(isinstance(x, int) and 0 <= x < 256 for x in arr):
            return None
        blob = bytes(arr)
        rec = {'blob': blob, 'spec': struct.unpack_from('<I', blob, 16)[0], 'model': struct.unpack_from('<I', blob, 20)[0]}
    except (ValueError, TypeError, AttributeError, struct.error):
        return None
    lk = car_look_rec(rec)
    if lk is None:
        return None
    m = catalog_data()['offer'][lk['id']]
    return {'id': lk['id'], 'name': _name(m), 'parts': look_hex(lk['parts']), 'n': len(lk['parts']),
            'label': str(d.get('name') or '').strip()[:40]}


def car_look(b, key_hex):
    """{id, name, parts (hex), n} of the car with record key key_hex in save b (read only), or None."""
    k = _hex8(key_hex)
    if k is None:
        return None
    _, secs, _, _, _, i_inv, i_veh = _sections(b)
    st = _state(secs[i_inv], secs[i_veh])
    rec = st['by_key'].get(k)
    if rec is None or k not in set(st['row_keys']):
        return None
    lk = car_look_rec(rec)
    if lk is None:
        return None
    m = catalog_data()['offer'][lk['id']]
    return {'id': lk['id'], 'name': _name(m), 'parts': look_hex(lk['parts']), 'n': len(lk['parts']),
            'plate': (rec['plate'] or _raw_plate(rec['blob']) or '').strip()}


# Garage names (2026-12-04): a property row's item is the joaat of its game name (property_stockyard_garage ...), checked
# against the owner's saves. Names the game's text shows are written out; a property whose name is not known yet is shown
# by number on the page. The edition garages' names are the ones players know them by.
PROPERTY_NAMES = {joaat(k): v for k, v in (
    ('property_stockyard_garage', 'Stockyard Garage'), ('property_starlet_garage', 'Starlet Garage'),
    ('property_salton_garage', 'Salton Garage'), ('property_washington_beach_garage', 'Washington Beach Garage'),
    ('property_ocean_beach_garage', 'Ocean Beach Garage'), ('property_jason_safehouse', "Jason's Safehouse"),
    ('property_motel_portgellhorn', 'Port Gellhorn Motel'), ('property_apartment_bayside', 'Bayside Apartment'),
    ('property_bil_penthouse', 'Billionaire Penthouse'))}
PROPERTY_NAMES.update({0xa5e222d4: 'Crosstown Garage (GTA+)', 0x3a65e599: 'Paradise Garage (Ultimate Edition)'})
# properties seen in saves whose game name is not known yet: a fixed number each, so one garage has the same name everywhere
PROPERTY_NAMES.update({h: 'Garage #%d' % (k + 1) for k, h in enumerate((
    0x72254fb4, 0x82398b06, 0x4035403b, 0x846ae545, 0x7223969a, 0x25797657, 0x4b6dc92f, 0xba1ca319, 0x03a8c82a, 0x3bb3ec12,
    0x6a1e2fa5, 0x242f09fb, 0x5c9c70e7, 0x54b80379, 0x5f5294a6))})
# 2026-12-04: the names the game shows, proven from the saves (engine/neon_properties.py says how); they replace the
# numbers and the internal names above. 6b73f22b was wrongly called Shore Court before: it is Port Gellhorn Station.
PROPERTY_NAMES.update({
    0x3ce76600: 'Mitchell Auto Center', 0x846ae545: 'Persistence Road Garage', 0xd11302f8: '7th Avenue Garage',
    0x4b6dc92f: "Store n' Bolt", 0x7223969a: 'Wyatt Motors', 0x4035403b: 'Vela Rota Drive Garage',
    0x1d2920c4: 'Bonita Court Garage', 0x25797657: 'Atlantic Court Garage', 0x6b73f22b: 'Port Gellhorn Station Garage',
    0x72254fb4: 'Thompson Court Garage', 0xbb1c2bf6: 'NE 15th Street Garage', 0x82398b06: 'Shore Court Garage',
    0x03a8c82a: 'Del Rio Boulevard Garage', 0x6a1e2fa5: 'Southside Storage', 0x242f09fb: 'Domestic Timbers (likely)',
    0x01c675fb: 'Pegassi Towers (Billionaire Penthouse)'})


SEC_TRACK = 0x39f9d084
TRACK_LISTS = (('p', '$0x0e889caa'), ('w', '$0xe2508dec'))   # Save Garage garage.py K_TRACK_PERSONAL, K_TRACK_WORLD


def drive_lists(trk_txt):
    """0.8.3: the serials ScriptVehicleTracking (39f9d084) names in its personal-vehicle list ('p': the car a character
    drives) and its world-position list ('w'), from the section text; {} when it can't be read. A Swap may never take
    every car of one of them out (money._untrack_gone: vehicle_active), so the page keeps one."""
    try:
        wrap = json.loads(trk_txt)['$0x24d043f2']['$0x39f9d084']['$0x45a134ec']
        out = {}
        for tag, k in TRACK_LISTS:
            arr = wrap.get(k)
            if isinstance(arr, list):
                out[tag] = [x['$0xfc9de891'] & 0xffffffff for x in arr if isinstance(x, dict)
                            and isinstance(x.get('$0xfc9de891'), int) and not isinstance(x.get('$0xfc9de891'), bool)]
        return out
    except (KeyError, ValueError, TypeError, AttributeError):
        return {}


def my_cars(st, trk=None):
    """Every car on the player's list, for the page's Your cars view: [{g: row guid (text), id: the catalog entry for its
    picture (its own build, else its model), name, where ('garage' with n, 'personal', 'exclusive', 'pool', 'impound',
    'other'), garage, plate, pending (granted, not built yet), k: record key (8 hex) when the Car Studio can change it,
    swap: whether a replace can take it out, last: the only car a new phone-list vehicle can be put beside, spot: its
    garage spot is one a Garage copy can use (money._garage_spots), drive: the tracking lists naming it ('p', 'w') with
    driveN: how many cars each of those lists names (0.8.3: a Swap keeps at least one of each)}]."""
    lists = drive_lists(trk) if trk is not None else {}
    if not st or st.get('why') == 'layout' or not st.get('cols'):
        return []
    where, rows = _where(st['invs'][0], st), set(st['row_keys'])
    street = _street_rows(st)
    inv = st['invs'][0]
    parents, props = money._data(inv.get(K_PARENTS)), money._garage_properties(inv)
    up = lambda r: parents[st['cols']['parent'][r]] if 0 <= st['cols']['parent'][r] < len(parents) else None
    free = set(money._garage_spots(inv))
    main_item = {x[money.K_GUID]: x[money.K_ITEM] for x in money._rows(inv, money.K_MAIN)}
    taken = {}
    for r in range(st['rows']):
        taken[(up(r), st['cols']['slot'][r] & 0xffffffff)] = taken.get((up(r), st['cols']['slot'][r] & 0xffffffff), 0) + 1

    def spot(r):
        # taking this car out frees a spot money._garage_spots then offers: one of its garage's N spots, itself alone in it
        g, sl = up(r), st['cols']['slot'][r] & 0xffffffff
        n = money.GARAGES.get(main_item.get(g))
        if where[r][0] != 'garage' or props.get(g) is None or not n or taken[(g, sl)] != 1:
            return False
        return any(sl == joaat('slotid_vehicle_%d' % k) and (g, k) not in free for k in range(n))
    out = []
    for r in range(st['rows']):
        key = st['row_keys'][r]
        rec = st['by_key'].get(key) if key else None
        m, name = _car_name(st, r)
        e = _version_of(rec, _row_preset(st, r)) if rec is not None else None
        e = e or _held_of(rec, _row_preset(st, r))          # review 2: a Boxville added by 0.8.8 (_held_entries)
        mid = (e or {}).get('id') or (_model_id(rec['model']) if rec is not None else None) or (m or {}).get('id')
        if e is not None and e['id'] in PLAIN_BESIDE and _plain_only(e, st):
            mid = e['id'] + PLAIN_SUFFIX               # 2.1.13: a plain Caracara 4x4 beside a card that is the one-off (_plain_entries)
        gm = e or m
        pw, raw8 = _plate_why_parts(st, r, plate_why(st, r)), _plate_raw(rec['blob']) if rec is not None else None
        out.append({'g': str(st['cols']['guid'][r]), 'id': mid, 'name': name, 'where': where[r][0], 'garage': where[r][1],
                    # 0.8.5: the name the game shows (game_name), the car's own app name when it has one (app_name), the
                    # version its name ends with ("police slicktop"), its row in the vehicle table and whether the game
                    # drops it (cut: the game keeps the first LIMIT rows only, PS5_ROWS_PROOF)
                    'game': game_name(gm) if gm else None,
                    'app': app_name(st['cols']['nick1'][r], st['cols']['nick2'][r]),
                    'ver': name[name.rfind('(') + 1:-1] if name.endswith(')') and '(' in name else None,
                    'row': r, 'cut': r >= LIMIT,
                    'plate': (rec['plate'] or _raw_plate(rec['blob'])) if rec else None, 'pending': key == 0,
                    # review 3: the plate's 8 places as the record holds them (spaces first or last too), so the page's
                    # Keep plate sends them all and the plate comes back byte for byte
                    'plate8': raw8.decode('ascii', 'replace') if raw8 else None,
                    'k': '%08x' % key if rec is not None and _tunable(rec, rows) else None,
                    'swap': _swap_gather(st, r) is not None, 'last': street == [r],
                    # 2026-12-08: out on the street (a new phone car is put beside one): on a full list the page keeps one
                    'street': r in street,
                    'drive': [t for t, l in sorted(lists.items()) if st['cols']['serial'][r] & 0xffffffff in l],
                    'driveN': {t: len(l) for t, l in lists.items() if st['cols']['serial'][r] & 0xffffffff in l},
                    # 0.6.5: None when its plate can be changed, else why not (plate_why); 0.8.5: plateTrial, the why is
                    # one a Trial may go past (plate_trial); review 3: 'plate_unproven' is one (_plate_why_parts)
                    'plateWhy': pw, 'plateTrial': pw == 'plate_unproven' or plate_trial(st, r, where),
                    # spot: parked in a garage of one of the player's properties, so a Garage copy can take its spot
                    'spot': spot(r),
                    # 1.2.7: why the Garage planner can't move it (move_why), None when it can (inside its own garage)
                    'moveWhy': move_why(st, r) if where[r][0] == 'garage' else None,
                    # the property (garage) it is parked in: its id and, when known, its name
                    'prop': '%08x' % props[up(r)] if where[r][0] == 'garage' and props.get(up(r)) is not None else None,
                    'propName': (PROPERTY_NAMES.get(props.get(up(r))) or 'Garage %04X' % (props.get(up(r)) >> 16))
                                if where[r][0] == 'garage' and props.get(up(r)) is not None else None})
    return out


# ---------------- Car Studio for cars already owned (2026-12-03, owner: "Yes build cars i already own") ----------------
# A tune is '<record key, 8 hex>|r=<rim>|l=<paint job>|m=<part,part>|p=<plate>' (each option optional, at least one,
# each at most once; the same values as a pick, pick_entry). It changes one car on the player's list in place: its
# record's section 1 (the parts: the rim part(s), the model's paint jobs, one part per tuning slot) and the 8 bytes of
# its plate section, and since 0.8.9 the row of each changed part under the car (_row_plan: up to 0.8.8 those rows were
# taken for something else, because they name the part's shop item, not its word). Nothing else changes: no other row,
# no other record, no other byte of the record (the length word and the record's CRC follow the new parts).
# A trial until the owner's PS5 test.
def _tunable(rec, rows):
    """A record the tune writer can change: on the player's list (a row names its key), sound (length and CRC), walked
    (its sections end as the game writes them), with a plate section and the section-1 parts build_record writes."""
    return bool(rec['sound'] and rec['key'] in rows and rec['layout'] and 7 in rec['layout'] and _parts_of(rec['blob']) is not None)


def _model_id(model):
    """The catalog id of a model hash (its plain build, not a police or unique version), or None."""
    x = car_parts.load(_base())['extra'].get(model)
    if x is not None:
        return x['id']
    hits = [e for e in catalog_data()['offer'].values() if e['hash'] == model]
    plain = [e for e in hits if not e.get('base')]
    e = (plain or hits or [None])[0]
    if e is None:            # review 2: a model withheld for no_wheels a save has (added by 0.8.8): its plate and wheel can change
        h = catalog_data()['by_hash'].get(model)
        return h['id'] if h and catalog_data()['withheld'].get(h['id']) == 'no_wheels' else None
    return e.get('base') or e['id']


def own_copies(st, m):
    """The cars on the player's list that are model m, as the Car Studio shows them: [{k: record key (8 hex), plate, rim
    (model name or None), paint (8 hex or None), mods {slot: 8 hex}, w: all its part words}], in list order; only tunable ones."""
    if not st or st.get('why') == 'layout' or not st.get('recs'):
        return []
    rows, rd = set(st['row_keys']), rims_data()
    mid = m.get('base') or m['id']
    lv, slots = rd['liveries'].get(mid, set()), rd['mods'].get(mid, {})
    out = []
    for rec in st['recs']:
        if rec['model'] != m['hash'] or not _tunable(rec, rows):
            continue
        parts = _parts_of(rec['blob'])
        rs = [x for x in range(st['rows']) if st['row_keys'][x] == rec['key']]
        pw = _plate_why_parts(st, rs[0], plate_why(st, rs[0])) if len(rs) == 1 else 'shared'
        out.append({'k': '%08x' % rec['key'], 'plate': rec['plate'] or _raw_plate(rec['blob']),
                    # 0.6.5: None = its plate can change; 0.8.5: or can as a Trial; 0.8.9: 'no_plate_parts' comes first;
                    # review 3: 'plate_unproven' (_plate_why_parts) can change as a Trial too
                    'plateWhy': pw, 'plateTrial': pw == 'plate_unproven' or (len(rs) == 1 and plate_trial(st, rs[0])),
                    'rim': _wheel(parts),
                    'paint': next(('%08x' % p for p in parts if p in lv), None)      # 1.2.7: or a livery of Save Garage's
                    or next(('%08x' % p for p in parts if p in _loose_liveries()), None),   # shared list (crash study 3a)
                    'mods': {s: '%08x' % next(p for p in parts if p in opts) for s, opts in sorted(slots.items()) if any(p in opts for p in parts)},
                    'armour': car_armour.read(parts),      # 1.1.0 Bulletproof: what the car has now
                    # 1.2.0 Car Editor: where the car differs from its factory build, {place: the factory's part or ''}
                    'spray': len(rs) == 1 and _sprayed(st, rs[0], _model_id(rec['model'])),      # 1.2.0: no paint finish for it
                    'fd': car_editor.differs(parts, _factory_of(rec, _row_preset(st, rs[0]))[1]) if len(rs) == 1 else {},
                    # 2026-12-13 Car Studio 3D: every part word on it, 8 hex digits each in one text (ui/car3d.js draws the car with them)
                    'w': ''.join('%08x' % (p & 0xFFFFFFFF) for p in parts)})
    return out


def tune_entry(t):
    """(record key, {r, l, m, p, x, b} raw values) of tune string t, or None when its form does not check."""
    if not isinstance(t, str):
        return None
    key, *opts = t.split(CUSTOM_SEP)
    k = _hex8(key)
    if k is None or not opts:
        return None
    o = {}
    for x in opts:
        a, eq, v = x.partition('=')
        if not eq or a in o or a not in ('r', 'l', 'p', 'm', 'x', 'b', 'f', 'd', 't', 'a'):      # 2.1.8 a: Any part on any car
            return None
        o[a] = v
    if 'x' in o and set(o) - {'x', 'b'}:
        return None
    return k, o


def _tuned_parts(parts, mid, o, factory=None):
    """parts with the tune's rim, paint job and mod parts applied (_choices: pick_entry's rules), and what changed ('slots':
    the slots chosen, with their words); None when a value does not check for this model."""
    if 'x' in o:                                  # 2026-12-07: a saved look replaces the whole parts list
        look = look_parts(o['x'])                 # (review 2: the Stockade's with its known wheel; _tune_cars checks one)
        if look is None:
            return None
        if mid in BOOST_CRASH_IDS:                # 2026-12-18 BOOST CRASH: a boost the car did not hold stays off
            look = boost_free(joaat(mid), look, parts)[0]
        return _with_rim(mid, look), {'look': True}
    got = _choices(parts, mid, o, factory)
    if got is None:
        return None
    parts, what, slots = got
    if 'paint' in what:
        what['paint'] = '%08x' % what['paint']
    return parts, dict(what, slots=slots)


def _retuned(blob, parts, plate=None):
    """The record blob with section 1 holding `parts` and, when given, the plate section holding `plate` (8 bytes); the
    length word follows. Every other byte as it was."""
    n = struct.unpack_from('<I', blob, 38)[0]
    rest = blob[42 + 4 * n:]
    b = bytearray(blob[:26]) + struct.pack('<IIII', 1, 4 * (len(parts) + 1), 0, len(parts)) + b''.join(struct.pack('<I', p) for p in parts) + rest
    if plate is not None:
        at = 26
        while True:
            sid, ln, fl = struct.unpack_from('<III', b, at)
            if sid == 0xffffffff:
                raise SaveError('verify_failed')
            if sid == 7 and ln == PLATE_LEN and fl == 0:
                b[at + 12:at + 20] = plate
                break
            at += 12 + ln
    struct.pack_into('<I', b, 0, len(b))
    return bytes(b)


# ---------------- the row of a bought part (0.8.9, C-review 2) ----------------
# The game keeps a bought part twice: its word in the record and one main-list row under the car (car_parts.py). Up to
# 0.8.8 a tune changed the word only, so a car kept the row of the part it no longer had (in game-made cars word and row
# agree in 98 to 100 % of the cases), and a later visit to a shop could read either one.
def _part_names(mid):
    rd = rims_data()
    out = {h: r['m'] for h, r in rd['rims'].items()}
    for o in rd['mods'].get(mid, {}).values():
        out.update({h: n[0] for h, n in o.items() if n[0]})
    return out


def _sprayed(st, r, mid):
    """True when a Pay 'n' Spray respray row hangs under car row r: its paint finish can not change (_row_plan, paint_pns)."""
    extra = next((x for x in car_parts.load(_base())['extra'].values() if x['id'] == mid), None)
    spray = car_parts.slot_hash(extra['base'] if extra else mid, 'paynspray_paint') if mid else None
    return spray is not None and any(x[1] == spray for x in _rows_under(st, r)[1] or ())


def _row_plan(st, r, mid, old, new, chosen, other=frozenset(), finish=None):
    """What a tune does to the rows under car row r: ({main row: new item}, [main rows taken out]). For every slot whose word
    changed from parts list old to new (and every slot chosen on the page, so a stale row is put right too):
      - no row of the slot: nothing (a part without a row is normal in the game's own cars; no row is made up);
      - one row, the way the game writes it (quantity 1, flag false, the slot's own id, nothing under it): it gets the new
        part's item; taken out when the slot is empty now or the new part has no shop item;
      - anything else (two rows, another shape, another list's row under the car): car_rows_changed, nothing is written.
    1.2.0 (Save Garage's rule for a part of another car): the old row goes and none comes, the word alone is the part (`other`); the
    same for a place our lists do not have (car_editor's). `finish`: the paint type row names the new finish, or goes when
    no shop sells it; a Pay 'n' Spray respray under the car (a row of its own, its words unknown) is refused (paint_pns)."""
    cp, name = car_parts.load(_base()), _part_names(mid)
    extra = next((x for x in cp['extra'].values() if x['id'] == mid), None)
    slots = dict(chosen)
    for w in set(old) ^ set(new):
        s, words = _slot_of(mid, w)
        if s is not None:
            slots[s] = set(slots.get(s, ())) | set(words)
        elif car_editor.place_of(w):              # 1.2.0: a place by its name: ours when our lists have it, else ('ce', name)
            pl = car_editor.place_of(w)
            s = {'rims': car_parts.RIMS, 'livery': car_parts.LIVERY}.get(pl) or next((k for k, v in cp['slots'].items() if v['suffix'] == pl), ('ce', pl))
            slots[s] = set(slots.get(s, ())) | {x for x in (*old, *new) if car_editor.place_of(x) == pl}
    if finish is not None:
        slots = {s: ws for s, ws in slots.items() if not (isinstance(s, tuple) and re.match(r'(manufacturer_)?paint\d?_', s[1]) and s[1] != 'paint_window_mounts')}
    if not slots and finish is None:
        return {}, []
    _, under = _rows_under(st, r)
    if under == []:
        return {}, []
    if under is None:
        raise SaveError('car_rows_changed')
    parents = set(_tree(st)['parents'])
    put, out = {}, []
    if finish is not None:
        sh, spray = (car_parts.slot_hash(extra['base'] if extra else mid, x) for x in ('manufacturer_paint_type', 'paynspray_paint'))
        if any(x[1] == spray for x in under):
            raise SaveError('paint_pns')
        hit = [x for x in under if x[1] == sh]
        if len(hit) > 1 or any(x[2] != 1 or x[3] is not False or x[4] in parents for x in hit):
            raise SaveError('car_rows_changed')
        if hit and not car_editor.garagepaint.FINISHES[int(finish, 16)]['shop']:
            out.append(hit[0][5])
        elif hit and hit[0][0] != int(finish, 16):
            put[hit[0][5]] = int(finish, 16)
    for s, words in slots.items():
        suffix = s[1] if isinstance(s, tuple) else {car_parts.RIMS: 'rims', car_parts.LIVERY: 'livery'}.get(s) or (cp['slots'].get(s) or {}).get('suffix')
        sh = car_parts.slot_hash(extra['base'] if extra else mid, suffix)
        items = {car_parts.item_of(cp, w, name.get(w)) for w in words} - {None}
        # the row in this car's own slot; without one, a row naming a part of the slot (then its slot id is checked below). A car
        # of the owner's carries a whole second set of rows in another model's slots (an editor's leftover): not ours to touch
        hit = [x for x in under if x[1] == sh] or [x for x in under if x[0] in items]
        if sh is not None and hit and all(x[1] != sh for x in hit):
            continue      # 1.2.7 (plan C6): only rows in another model's slots (an editor's leftover set, as under a real
            #               Emerus): not ours to touch, the word alone is the part. Was car_rows_changed, so a part could
            #               not be taken off again
        if not hit:
            continue
        item, slot, qty, flag, guid, row = hit[0]
        if len(hit) != 1 or qty != 1 or flag is not False or guid in parents or (sh is not None and slot != sh) or row in put or row in out:
            raise SaveError('car_rows_changed')
        word = [p for p in new if p in words]
        if len(word) > 1:
            raise SaveError('car_rows_changed')
        want = car_parts.item_of(cp, word[0], name.get(word[0])) if word and word[0] not in other and not isinstance(s, tuple) else None
        if want is None:
            out.append(row)
        elif want != item:
            put[row] = want
    return put, out


def _write_rows(inv_txt, put, used):
    """The inventory text with the main-list rows `put` ({row: new item}) naming their new item under a new guid, as the game
    does it (the old row goes, a new one comes: Save Garage 1.56.0, 91 of 91 changes in game-written saves). The new guid
    is worked out from the old one and the item, so the same tune always writes the same bytes; never one in use."""
    if not put:
        return inv_txt
    txt = inv_txt
    for c in (money.K_ITEM, money.K_GUID):
        s, e = money._list_bounds(txt, 0, money.K_MAIN)
        a, q = _array(txt, s, e, c)
        toks = txt[a:q].split(b',')
        for row, item in put.items():
            if row >= len(toks):
                raise SaveError('layout_changed')
            if c == money.K_ITEM:
                toks[row] = b'%d' % item
                continue
            old, n = int(toks[row]), 0
            while True:
                g = int.from_bytes(hashlib.sha256(b'%d %d %d' % (old, item, n)).digest()[:8], 'big') & (2 ** 63 - 1)
                if g and g not in used:
                    break
                n += 1
            used.add(g)
            toks[row] = b'%d' % g
        txt = txt[:a] + b','.join(toks) + txt[q:]
    return txt


def _tune_rows(inv_txt, veh_txt, plans):
    """The rows of the tuned cars put right: plans [(car row guid, {main row: new item}, [main rows out])], the row numbers as
    they are in inv_txt. -> (inventory text, items changed, rows taken out). Checked: nothing but those rows differs."""
    put = {r: i for _, p, _ in plans for r, i in p.items()}
    out = [r for _, _, o in plans for r in o]
    if not put and not out:
        return inv_txt, 0, 0
    inv0 = money._invs(inv_txt)[0]
    if put and money._data(inv0[money.K_MAIN][money.K_ITEM])[next(iter(put))] < 0:
        raise SaveError('layout_changed')             # never in a save: the main list keeps its items unsigned
    txt = _write_rows(inv_txt, put, money._used_guids(money._invs(inv_txt)))
    want = json.loads(inv_txt)
    inv = want[CODE]['$0xd3f59a5e']['$0x789bdd41'][0]
    new_guid = money._data(money._invs(txt)[0][money.K_MAIN][money.K_GUID])
    for r, i in put.items():
        _vals(inv, money.K_MAIN, money.K_ITEM)[r] = i
        _vals(inv, money.K_MAIN, money.K_GUID)[r] = new_guid[r]
    if json.loads(txt) != want or len(set(new_guid)) != len(new_guid) and len(set(money._data(inv0[money.K_MAIN][money.K_GUID]))) == len(new_guid):
        raise SaveError('verify_failed')
    if out:
        st = _state(txt, veh_txt)
        gone, pars, extra = set(out), [], []
        for g, _, o in plans:                         # a car with no row left under it loses its ParentGuids entry too
            r = st['cols']['guid'].index(g)          # (no entry without a row: 9,284 of 9,284 in the owner's saves)
            at, under = _rows_under(st, r)
            if o and under and {x[5] for x in under} <= gone:
                pars.append(at)
                extra.append(g)
        txt, _, _ = _drop_vehicles(txt, veh_txt, st, [], out, pars, [], 'part_rows', extra)
    return txt, len(put), len(out)


def _tune_cars(inv_txt, veh_txt, tunes, leaving=()):
    """(new inventory text, new vehicle text, log): each tune applied to its car's record (see above), and since 0.8.9 to the
    row of each changed part under the car (_row_plan). Refused, nothing written: a tune that does not check
    (not_in_catalog), a key that is not a tunable car on the list or twice (not_in_catalog), a plate in use
    (plate_taken), a record not written the game's compact way (layout_changed), part rows that are not as the game
    writes them (car_rows_changed), and any difference the check after finds (verify_failed). 0.6.5: a plate in the
    game's layout (plate_bytes) and only on a car plate_why allows (plate_not_editable). 0.8.9: a plate on a car without a
    plate design or frame brings one (plate_parts), or no_plate_parts; plates are compared when all tunes are done, so
    two cars can trade theirs, and the plate of a car in `leaving` (row guids the same Prepare takes out) is free. Review
    2/3: a look that leaves a road car without a wheel (no_wheels), a rim on a car without one of a model withheld for
    no_wheels (no_wheels_replace)."""
    st = _state(inv_txt, veh_txt)
    if st['why'] == 'layout':
        raise SaveError('layout_changed')
    rows = set(st['row_keys'])
    new, done, seen, plans, names, paints = veh_txt, [], set(), [], {}, {}      # paints: {record key: the new finish}
    for t in tunes:
        te = tune_entry(t)
        if te is None:
            raise SaveError('not_in_catalog')
        k, o = te
        rec = st['by_key'].get(k)
        if k in seen or rec is None or not _tunable(rec, rows):
            raise SaveError('not_in_catalog')
        seen.add(k)
        rs = [x for x in range(st['rows']) if st['row_keys'][x] == k]
        car = names[k] = '%s%s' % (_car_name(st, rs[0])[1], ' (%s)' % rec['plate'] if rec['plate'] else '')
        mid = _model_id(rec['model'])
        before = _parts_of(rec['blob'])
        # review 3: a car of a model withheld for no_wheels (a Boxville 0.8.8 added) gets no wheel by a rim tune: a rim added
        # alone gave the owner's 0.6.1 test car no tyres. The page says to Replace it
        if 'r' in o and mid and _wheel(before) is None and catalog_data()['withheld'].get(mid) == 'no_wheels':
            raise _named(SaveError('no_wheels_replace'), car, k)
        got = _tuned_parts(before, mid, o, _factory_of(rec, _row_preset(st, rs[0]))[1] if 'm' in o else None) if mid else None
        if got is None:
            raise _named(SaveError('not_in_catalog'), car, k)
        parts, what = got
        if what.get('look') and _wheel_less(mid, parts):        # review 2: no car without a wheel by a look
            raise _named(SaveError('no_wheels'), car, k)
        if what.get('look') and air_foreign(rec['model'], parts):      # 1.1.0: see air_foreign
            raise _named(SaveError('aircraft_parts'), car, k)
        if 'b' in o:                              # 1.1.0: Bulletproof (car_armour); 0 goes back to the factory's armour
            e, factory = _factory_of(rec, _row_preset(st, rs[0]))
            parts = _armoured(e, parts, o['b'], own=True, factory=factory)
            if parts is None:
                raise _named(SaveError('not_in_catalog'), car, k)
            what['armour'] = int(o['b'])
        chosen, other = what.pop('slots', {}), set()
        if set(o) & {'f', 'd', 't', 'a'}:         # 1.2.0: the Car Editor (car_editor)
            e, factory = _factory_of(rec, _row_preset(st, rs[0]))
            ed = _edited(parts, rec['model'], car_kind(e, rec['model']), o, factory, mid)
            if ed is None:
                raise _named(SaveError('not_in_catalog'), car, k)
            parts, more, other = ed
            # 2026-12-16 Wraps & stickers: a car with a Pay 'n' Spray respray row keeps its colour as it keeps its finish (paint_pns)
            colour = lambda ps: {p & 0xffffffff for p in ps if (car_editor.place_of(p & 0xffffffff) or '').startswith(('paint1_colour', 'paint2_colour', 'paint3_colour', 'manufacturer_paint'))}
            if colour(parts) != colour(before) and len(rs) == 1 and mid and _sprayed(st, rs[0], mid):
                raise _named(SaveError('paint_pns'), car)
            what['editor'] = more
            if 't' in o:
                paints[k] = o['t']
        plate = None
        if 'p' in o:
            plate = plate_bytes(o['p'])           # 0.6.5: the game's layout (PLATES)
            if plate is None:
                raise _named(SaveError('not_in_catalog'), car, k)
            if plate_blank_end(plate, _plate_raw(rec['blob'])):   # 1.2.7: the game would drop it (Keep plate is fine)
                raise _named(SaveError('plate_blank_end'), car, k)
            parts, can, why = plate_parts(_plate_entry(rec), parts)
            if not can:
                raise _named(SaveError('no_plate_parts'), car, k)
            # 0.8.5: or a plate only a Trial may change (plate_trial; _tune_cars runs only where trials are allowed)
            if len(rs) != 1 or (plate_why(st, rs[0]) is not None and not plate_trial(st, rs[0])):
                raise _named(SaveError('plate_not_editable'), car, k)
            what['plate'] = plate.decode('ascii').rstrip()
            if why:
                what['plateTrial'] = why
            if _no_plate_words(parts) != parts:       # 0.8.3: else the game shows the word's plate, not this one
                what['plateWordDropped'] = len(parts) - len(_no_plate_words(parts))
                parts = _no_plate_words(parts)
        if places_twice(parts, before):           # 1.2.7: ONE WORD PER PLACE
            raise _named(SaveError('place_twice'), car, k)
        blob = _retuned(rec['blob'], parts, plate)
        old = _record_text(k, rec['blob'])
        if new.count(old) != 1:
            raise _named(SaveError('layout_changed'), car, k)
        new = new.replace(old, _record_text(k, blob))
        done.append((k, blob, parts, what))
        if len(rs) == 1:
            try:
                put, out = _row_plan(st, rs[0], mid, before, parts, chosen, other, o.get('t'))
            except SaveError as e:
                raise _named(e, car, k)
            if put or out:
                plans.append((st['cols']['guid'][rs[0]], put, out))
                what['partRows'] = len(put) + len(out)
    typed = {k: _squash(w['plate']) for k, _, _, w in done if 'plate' in w}
    if typed:
        gone = _leaving_keys(st, leaving)
        others = {_squash(x) for r in st['recs'] if r['key'] not in typed and r['key'] not in gone
                  for x in (r['plate'], _raw_plate(r['blob'])) if x}
        for k, p in typed.items():
            if p in others or list(typed.values()).count(p) > 1:
                raise _named(SaveError('plate_taken'), names[k], k)
    _verify_tune(inv_txt, veh_txt, new, st, done)
    new_inv, put, out = _tune_rows(inv_txt, new, plans)
    if plans:
        _verify_part_rows(inv_txt, new_inv, new, st, done, paints)
    return new_inv, new, {'what': 'tunecars', 'tuned': len(done), 'partRows': [put, out],
                          'cars': [dict(w, key='%08x' % k, id=_model_id(st['by_key'][k]['model'])) for k, _, _, w in done]}


def _verify_part_rows(old_inv, new_inv, veh_txt, st, done, tunes=None):
    """Read the save back: the same cars in the same rows; under every car the rows it had, except the part rows of the tuned
    ones, and each of those names the part its record holds now."""
    after = _state(new_inv, veh_txt)
    if after['why'] != st['why'] or after['rows'] != st['rows'] or after['cols']['guid'] != st['cols']['guid'] \
            or any(after['cols'][c] != st['cols'][c] for c in st['cols'] if c != 'parent') \
            or len(money._invs(new_inv)) != len(money._invs(old_inv)):
        raise SaveError('verify_failed')
    keys = {k for k, _, _, _ in done}
    for r, k in enumerate(st['row_keys']):
        a, b = _rows_under(st, r)[1], _rows_under(after, r)[1]
        if k not in keys:
            if (a is None) != (b is None) or a is not None and [x[:5] for x in a] != [x[:5] for x in b]:
                raise SaveError('verify_failed')
            continue
        mid = _model_id(st['by_key'][k]['model'])
        parts = next(p for kk, _, p, _ in done if kk == k)
        if a is None or b is None:
            if a is not None or b is not None:
                raise SaveError('verify_failed')
            continue
        cp, name = car_parts.load(_base()), _part_names(mid)
        ok = {car_parts.item_of(cp, p, name.get(p)) for p in parts} | ({int(tunes[k], 16)} if tunes and k in tunes else set())
        stay = {x[:5] for x in a}
        if any(x[:5] not in stay and x[0] not in ok for x in b) or len(b) > len(a):
            raise SaveError('verify_failed')


def _verify_tune(inv_txt, old_veh, new_veh, st, done):
    """Read the vehicle section back: the same records in the same order, the tuned ones exactly as built (sound, the same
    layout, the new parts and plate), every other one byte for byte; the inventory still reads the same."""
    after = _state(inv_txt, new_veh)
    if after['why'] != st['why'] or [r['key'] for r in after['recs']] != [r['key'] for r in st['recs']]:
        raise SaveError('verify_failed')
    want = {k: (blob, parts, w) for k, blob, parts, w in done}
    for a, b in zip(st['recs'], after['recs']):
        if a['key'] not in want:
            if a['blob'] != b['blob'] or a['crc'] != b['crc']:
                raise SaveError('verify_failed')
            continue
        blob, parts, w = want[a['key']]
        if not w.get('look') and car_editor.doubled(parts) - car_editor.doubled(_parts_of(a['blob'])):
            raise SaveError('verify_failed')      # 1.2.0: no tune leaves two parts in a place that had one
        if b['blob'] != blob or not b['sound'] or b['layout'] != a['layout'] or _parts_of(b['blob']) != parts \
                or b['model'] != a['model'] or b['spec'] != a['spec'] or b['parked'] != a['parked'] or b['footer'] != a['footer']:
            raise SaveError('verify_failed')
        if (b['plate'] or _raw_plate(b['blob'])) != (w.get('plate') or a['plate'] or _raw_plate(a['blob'])):
            raise SaveError('verify_failed')
    if len(new_veh) - len(old_veh) != sum(len(_record_text(k, blob)) - len(_record_text(k, st['by_key'][k]['blob'])) for k, blob, _, _ in done):
        raise SaveError('verify_failed')


def patch_tune(inv_txt, veh_txt, tunes, policy=None, leaving=()):
    """money.patch's call for tunes: the phone list's own switch (phone_not_enabled) and trials (tunes are trials until the
    owner's PS5 test: trial_not_allowed while trials are closed). -> (inventory text, vehicle text, log)."""
    pol = phone_policy(policy)
    if not pol['phone']:
        raise SaveError('phone_not_enabled')
    if not pol['phone_trials']:
        raise SaveError('trial_not_allowed')
    return _tune_cars(inv_txt, veh_txt, list(tunes), leaving)


def tune_cars(b, tunes):
    """Save bytes in, (new save bytes, log) out: the tunes applied (see _tune_cars). For tools and tests."""
    ents, secs, gaps, head, tail, i_inv, i_veh = _sections(b)
    secs[i_inv], secs[i_veh], log = _tune_cars(secs[i_inv], secs[i_veh], list(tunes))
    return money._rebuild(head, ents, secs, gaps, tail), log
