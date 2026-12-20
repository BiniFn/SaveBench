# SaveBench adaptation: imports rewired from sgx to native Save Garage v1.66.0 modules.
# Community fork addition — standout / unique vehicle DiscoverableMemory ticks.
# By Whiteshark (github.com/whiteshark-1975), GPL-3.0. Changed for Astra XO on 2026-12-10 (marked "Astra XO" below):
#   - lives in engine/contrib, not engine/sgx (Save Garage's folder is replaced on every update): "from sgx import";
#   - the list is contrib/standout_table.py, not a JSON file under docs/ (docs is not part of a build);
#   - the 25 Standout page counters follow once every standout is listed, and the challenge trackers that read
#     studied.vehicles follow it, as Save Garage's vehicles_compendium does for the base models;
#   - a save without all 25 page counters is refused (layout_changed) when the call would complete the list: the
#     list is never completed without its counters;
#   - the one standout the list has no name for (0x6ee4bce0) is added with the others.
"""Mark standout (unique-variant) vehicles discovered in DiscoverableMemory.

WHY THIS MODULE EXISTS
----------------------
Garage "unique / standout" cars store a preset hash on the vehicle row. That garage
preset is already ``joaat("vehiclepreset_" + …)``.

DiscoverableMemory (compendium / "driven this unique") uses the **same** hash form:

    discovery_hash = joaat("vehiclepreset_" + preset_id)

Hashing the bare ``preset_id`` alone produces a *different* 32-bit value. Editors that
wrote only the short form showed almost no standout ticks in-game. Confirmed while
unlocking PS5 story saves: only the ``vehiclepreset_`` form appeared on the map /
discovery UI (e.g. Dinka Crushed Velvet Double-T → ``0x61b99994``).

Base models stay on ``joaat(model_name)`` — see ``vehicles_compendium.py``. This module
only appends **standout** hashes (type 3) with flag 3 (driven).

DATA
----
``contrib/standout_table.py`` — the community table (280 presets) and the one key it has no name for.

THE STANDOUT PAGE COUNTERS (Astra XO, 2026-12-10; read only, 430 distinct saves on the owner's PC)
-------------------------------------------------------------------------------------------------
The compendium has 25 STANDOUT pages, each with a counter studied.<page>/story000 (PAGES). In 429 of 429 saves that
have the 25 rows (played saves from 3% to 100%, and edited ones):

    sum of the 25 page counters == listed standouts (the table's 280 and 0x6ee4bce0)
    studied.vehicles            == studied.<2b12592f> (base models) + that sum

and no page counter is above the value it holds in a complete save. Three independent complete saves hold the same 25
values (sum 281). Which page a standout is on is not known, so a page can only be written when its end state is
known: once EVERY standout is listed, each page holds its full value. So:

  * the whole list (the default): the missing keys are appended, studied.vehicles goes up by their number, and every
    page counter is raised to its full value (never lowered);
  * a pick of some ids: the keys and studied.vehicles only; the log says the pages were left (pages_not_updated);
  * a save that lacks one of the 25 rows (1 of 572 distinct saves on the owner's PC, a save played to 68%: it lacks
    8 of them), when the call would complete the list: refused (layout_changed), nothing is written. Every standout
    listed with the pages left as they are would break both sums above, a state no save of the game has.

A save an earlier version of this module completed (every standout listed, pages still low) is repaired by the same
call: nothing is appended, the pages are raised, studied.vehicles stays (it was counted then).

USAGE
-----
    standout_discovery.apply(b, {"flag": 3})                       # all listed standouts
    standout_discovery.apply(b, {"ids": ["0x61b99994"], "flag": 3})
"""
from __future__ import annotations

import activities2, challenges, checklist, compendium, featurelib as fl

from . import standout_table

FEATURE = "standout_discovery"
SEC = compendium.SEC
T_VEHICLES = compendium.T_VEHICLES
FLAG_DRIVEN = 3
HASH_RULE = 'joaat("vehiclepreset_" + preset_id)'
# Astra XO: studied.<page>/story000 of the 25 STANDOUT pages, with the value each holds once every standout is listed.
PAGES = {
    0x2523514E: 10, 0x25D3A6C9: 7, 0x33AE71E3: 5, 0x3ADE1D7B: 6, 0x42DC8BC3: 5, 0x47DEDAD1: 17, 0x5D815186: 8,
    0x60B399C2: 17, 0x631BA30A: 11, 0x7030D80D: 6, 0x704B9A5F: 12, 0x7AC90154: 17, 0x7AE7B4C0: 5, 0x7DB67B08: 20,
    0x81FCC1E8: 15, 0x85690151: 10, 0x8ACE237E: 5, 0x8BD2AA53: 13, 0x90190435: 30, 0xBDBBA483: 16, 0xCB9699FA: 6,
    0xD4D55DDB: 6, 0xEA384FD4: 19, 0xF2B32A8F: 8, 0xF5EDCABF: 7,
}
_TABLE = []


def _load_table():
    """Return list of {'hash': int, 'display': str, ...} (the community table and the unnamed key), and its meta."""
    if not _TABLE:                                    # Astra XO: from contrib/standout_table.py, worked out once
        for preset_id, model, display in standout_table.ROWS:
            name = "vehiclepreset_" + preset_id
            _TABLE.append({"hash": fl.joaat(name) & fl.M32, "display": display or preset_id, "joaat_input": name,
                           "preset_id": preset_id, "model": model})
        for h in standout_table.EXTRA:
            _TABLE.append({"hash": h & fl.M32, "display": "Standout %s (name not known)" % fl.hexid(h), "joaat_input": "",
                           "preset_id": "", "model": ""})
        if len({x["hash"] for x in _TABLE}) != len(_TABLE) or len(_TABLE) != sum(PAGES.values()):
            del _TABLE[:]
            raise fl.FeatureError("layout_changed", "standout table")
    return list(_TABLE), {"purpose": "DiscoverableMemory standout / unique vehicle hashes", "rule": HASH_RULE,
                          "flag_recommended": FLAG_DRIVEN, "discoverable_type": T_VEHICLES, "count": len(_TABLE)}


def _pages(st):
    """Astra XO: {page: (value now, full value)} of the pages below their full value, or None when the save lacks one
    of the 25 rows (then no page is written, and apply does not complete the list)."""
    low = {}
    for q, full in PAGES.items():
        v = st.value("studied", q)
        if v is None or isinstance(v, bool):
            return None
        if v < full:
            low[q] = (v, full)
    return low


def state(s, st):
    """Astra XO: (listed standouts, all standouts, pages below full or None) from an open fl.Save and fl.Stats."""
    table, _meta = _load_table()
    listed = {h for h, _ in compendium._lists(s.text(SEC)).get(T_VEHICLES, [])}
    low = _pages(st)
    return sum(1 for x in table if x["hash"] in listed), len(table), None if low is None else len(low)


def read(b):
    """Report which community standout hashes are already in DiscoverableMemory type 3."""
    table, meta = _load_table()
    s = fl.Save(b)
    listed = {h for h, _ in compendium._lists(s.text(SEC)).get(T_VEHICLES, [])}
    present = [x for x in table if x["hash"] in listed]
    missing = [x for x in table if x["hash"] not in listed]
    low = _pages(fl.Stats(s.text(fl.STATS)))
    return {
        "feature": FEATURE,
        "meta": meta,
        "of": len(table),
        "present": len(present),
        "missing": len(missing),
        "missingIds": [fl.hexid(x["hash"]) for x in missing],
        # Astra XO: the 25 Standout page counters (None: the save lacks one of the rows)
        "pages": {"of": len(PAGES), "low": None if low is None else len(low), "full": sum(PAGES.values())},
        # Reminder for UI / logs — do not use bare preset_id joaat for these.
        "hashRule": HASH_RULE,
        "risk": "medium",
        "notes": [
            "Standout discovery hashes must use the vehiclepreset_ joaat form.",
            "This does not add garage cars — only DiscoverableMemory ticks.",
            "The Standout page counters are raised once every standout is listed.",
        ],
    }


def apply(b, choice=None):
    """Append missing standout hashes to DiscoverableMemory type 3.

    choice:
      flag: 1 | 3 (default 3 = driven)
      ids: optional list of hex hashes to limit the set; default = all in the community table
    """
    choice = choice or {}
    flag = choice.get("flag", FLAG_DRIVEN)
    if isinstance(flag, bool) or flag not in (1, 3):
        raise fl.FeatureError("bad_request")
    if set(choice) - {"flag", "ids"}:
        raise fl.FeatureError("bad_request")

    table, _meta = _load_table()
    by_hex = {fl.hexid(x["hash"]): x for x in table}
    want = choice.get("ids")
    if want is None:
        selected = table
    else:
        if not isinstance(want, (list, tuple)):
            raise fl.FeatureError("bad_request")
        selected = []
        for x in want:
            key = str(x).lower().removeprefix("0x")
            row = by_hex.get(key)
            if row is None:
                raise fl.FeatureError("unknown_standout", key)
            selected.append(row)

    s = fl.Save(b)
    t = s.text(SEC)
    listed = {h for h, _ in compendium._lists(t).get(T_VEHICLES, [])}
    add = list(dict.fromkeys(x["hash"] for x in selected if x["hash"] not in listed))
    st = fl.Stats(s.text(fl.STATS))
    # Astra XO: the pages are only known for the complete list (THE STANDOUT PAGE COUNTERS)
    complete = all(x["hash"] in listed or x["hash"] in add for x in table)
    low = _pages(st) if complete else None
    if complete and add and low is None:              # Astra XO: never the complete list without its page counters
        raise fl.FeatureError("layout_changed", "the save lacks a Standout page counter")
    if not add and not low:
        return b, []

    log, moved = [], {}
    if add:
        # Re-use the same append helper base/weapon discovery uses.
        t = compendium._append(t, T_VEHICLES, add, flag)
        s.set_text(SEC, t)
        # Bump studied.vehicles for the new ticks (standouts are not base-model counted).
        cur = st.value("studied", "vehicles")
        if cur is not None:
            st.set("studied", "vehicles", cur + len(add), "Standout vehicles discovered")
            moved[(fl.joaat("studied"), fl.joaat("vehicles"), fl.joaat("story000"))] = (cur, cur + len(add))
        log.append(
            {
                "what": "standout_discovery",
                "added": len(add),
                "flag": flag,
                "ids": [fl.hexid(h) for h in add],
                "hashRule": HASH_RULE,
                "note": "DiscoverableMemory only; garage inventory unchanged",
            }
        )
    if low:                                           # Astra XO: every standout is listed now, so each page is full
        for q, (old, full) in low.items():
            if not st.set("studied", q, full, "Standout vehicles page"):
                raise fl.FeatureError("layout_changed")
            moved[(fl.joaat("studied"), q, fl.joaat("story000"))] = (old, full)
        log.append({"what": "standout_pages", "raised": len(low), "of": len(PAGES),
                    "from": sum(v for v, _ in low.values()), "to": sum(f for _, f in low.values())})
    elif add and not complete:
        log.append({"what": "pages_not_updated", "note": "which Standout page a vehicle is on is not known; "
                                                           "the page counters are written with the whole list"})
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError("layout_changed")
    # Astra XO: incomplete challenge trackers that read a moved counter follow it (activities2.mirror_trackers)
    ct = s.text(challenges.SEC)
    ct2, tlog = activities2.mirror_trackers(ct, moved)
    if ct2 != ct:
        s.set_text(challenges.SEC, ct2)
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    return s.build(), log + tlog + slog
