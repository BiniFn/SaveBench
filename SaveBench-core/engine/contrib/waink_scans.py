# SaveBench adaptation: imports rewired from sgx to native Save Garage v1.66.0 modules.
# Community fork addition — WAiNK / underwater scan-family ticks.
# By Whiteshark (github.com/whiteshark-1975), GPL-3.0. Changed for Astra XO on 2026-12-10 (marked "Astra XO" below):
#   - lives in engine/contrib, not engine/sgx (Save Garage's folder is replaced on every update): "from sgx import";
#   - force is refused (not_offered): the scan gate is never bypassed in this editor. The sweep can stop Wyman's
#     Classic Car Collection for good on a save that is not through it (Save Garage, collectibles2.py);
#   - the two percentage rows go to 100 only when all 146 keys are found after the edit, as Save Garage writes them.
#   - 2026-12-11: the gate is Save Garage's 'unidentified' one (story AND Wyman's five cars), as this file says: its
#     1.57.0 default ('scantargets') opens on the story alone.
"""Mark the 146-key scan family (WAiNK + underwater + other scans) found.

THE BUG WE HIT
--------------
Checklist / map can show WAiNK and underwater incomplete even when other
explore lines are done. You need **three** places (confirmed on a 100% PS5 save):

  1. UniqueCollectibles SCAN146 → ``stateFlags = 5``
  2. Percent rows ``wainklocations`` + underwater → 100
  3. Map Discovery categories ``0xa452f0bf`` (122) + ``0x55862f48`` (35)

Upstream collectibles alone leave (3) alone. Manual saves needed a separate
map-discovery pass — this module does it by default.

RISK (read before force=True)
-----------------------------
The same 146 keys also include **mission-gated** scans (Wyman shell chain).
Bulk-marking while story < 100% or Wyman cars unfinished can softlock that
chain. Upstream collectibles code therefore refuses the sweep until
``scan_gate`` is open (story ~100% AND all five Wyman keys found).

NEVER TOUCH
-----------
Wyman Classic Car Collection vehicle keys and shell UniqueCollectibles are
**never** marked here (``skipWyman`` is always on). Mission wrecks that live
inside SCAN146 cannot be split yet — prefer an open scan gate; ``force`` is
opt-in and still skips dedicated Wyman keys.

USAGE (savedit completion)
--------------------------
    waink_scans.apply(b, True)                      # safe path; raises mission_scans if the gate is closed
    waink_scans.apply(b, {"mapDiscovery": False})   # skip map cats (not recommended)
    force is not offered in Astra XO (not_offered).
"""
from __future__ import annotations

import time

import checklist, collectibles2 as coll, discovery, featurelib as fl

FEATURE = "waink_scans"
TP = coll.TP
DONE = coll.DONE
# Map Discovery categories completed on a maxed WAiNK save (PS5-confirmed).
# a452f0bf covers curiosities + landmarks + sculptures (+ underwater bits).
# 55862f48 matches curiosities count (35) as a companion category.
MAP_CATS = (
    0xA452F0BF,  # WAiNK curiosities / landmarks / sculptures + underwater (122)
    0x55862F48,  # curiosities companion (35)
)
# Shell UniqueCollectible ids are still unknown upstream (collectibles2 docstring).
# Only the five named Wyman car keys are skippable by hash today.
WYMAN_SHELLS_ALL = getattr(coll, "WYMAN_SHELLS_ALL", ())
NEVER_WYMAN = frozenset(coll.WYMAN.values()) | frozenset(WYMAN_SHELLS_ALL)


def read(b):
    """How many of the 146 scan keys are found + gate status + percent + map cats."""
    s = fl.Save(b)
    tabs = coll._tables(s.text(coll.SEC))
    st = fl.Stats(s.text(fl.STATS))
    gate = coll.scan_gate(tabs, st, "unidentified")   # Astra XO: story AND Wyman (1.57.0's default: the story alone)
    found, _other, missing = coll._found(tabs, "U", coll.SCAN146)
    dr = discovery.read(b)
    by = {int(c["id"], 16) & fl.M32: c for c in dr.get("categories") or []}
    map_state = {
        fl.hexid(h): {
            "state": (by[h].get("state") if h in by else "absent"),
            "found": (by[h].get("found") if h in by else None),
            "of": (by[h].get("locations") if h in by else None),
        }
        for h in MAP_CATS
    }
    return {
        "feature": FEATURE,
        "scanFamily": {"found": found, "of": len(coll.SCAN146), "missing": missing},
        "scanGate": gate,
        "lines": {
            "waink": coll._line(st, "waink"),
            "underwater": coll._line(st, "underwater"),
        },
        "mapDiscovery": map_state,
        "notes": [
            "Need SCAN146 + percent rows + map cats a452f0bf / 55862f48.",
            "If scanGate.open is false, apply needs force=True (Wyman/story risk).",
        ],
    }


def apply(b, choice=None):
    """Mark SCAN146 found, set WAiNK/underwater % to 100, complete map Discovery cats.

    choice:
      true / {}            — require open scan_gate; mapDiscovery on
      force: True          — bypass gate (still never marks Wyman keys)
      mapDiscovery: False  — skip map categories (leaves a dead angle)
      skipWyman: True      — default; refuse to mark WYMAN / shells
    """
    if choice is True:
        choice = {}
    choice = choice or {}
    if choice.get("force"):                # Astra XO: the gate is never bypassed (see RISK above)
        raise fl.FeatureError("not_offered", "force: the scan gate is not bypassed in this editor")
    force = False
    map_disc = True if "mapDiscovery" not in choice else choice["mapDiscovery"] is True
    skip_wyman = True if "skipWyman" not in choice else choice["skipWyman"] is True
    if set(choice) - {"force", "mapDiscovery", "skipWyman"}:
        raise fl.FeatureError("bad_request")
    if type(map_disc) is not bool or type(skip_wyman) is not bool:
        raise fl.FeatureError("bad_request")

    s = fl.Save(b)
    t = s.text(coll.SEC)
    tabs = coll._tables(t)
    st = fl.Stats(s.text(fl.STATS))
    gate = coll.scan_gate(tabs, st, "unidentified")   # Astra XO: story AND Wyman (1.57.0's default: the story alone)
    if not gate["open"] and not force:
        raise fl.FeatureError(
            "mission_scans",
            "scan gate closed (need story 100% + Wyman cars found, or pass force=true)",
        )

    now = coll._save_time(s) or int(time.time())
    # SCAN146 does not contain Wyman car/shell keys; belt-and-suspenders filter anyway.
    # Astra XO 2026-12-14: while the 1010 mission is open its five murals stay to photograph (murals1010.py)
    import murals1010
    held = frozenset(murals1010.MURALS) if murals1010.state(b) == "opened" else frozenset()
    scan_keys = [k for k in coll.SCAN146 if not (skip_wyman and k in NEVER_WYMAN) and k not in held]
    keys = [(fl.hexid(k), k) for k in scan_keys]
    edits, log = {}, []
    marked = coll._mark(
        tabs, "U", keys, {coll.K_TIME: now, coll.K_FLAGS: DONE}, edits, log, "scantargets"
    )
    if edits:
        t = coll._write(t, tabs, edits)
        s.set_text(coll.SEC, t)

    # Percent rows — checklist WAiNK + underwater
    # Astra XO: only with all 146 found (an entry the game holds in another state is kept, and then the lines stay)
    all_found = coll._all_found(tabs, edits, "U", [k for k in coll.SCAN146 if k not in held])   # the murals are no part of the two lines
    if all_found:
        for line in ("waink", "underwater"):
            if not st.set(TP, checklist.BY_KEY[line]["qual"], 100.0, "WAiNK / underwater completion"):
                raise fl.FeatureError("layout_changed")
    if checklist.refresh_overall(st) is None:
        raise fl.FeatureError("layout_changed")
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    b = s.build()

    out_log = [
        {
            "what": "waink_scans",
            "marked": marked,
            "of": len(coll.SCAN146),
            "force": force,
            "skipWyman": skip_wyman,
            "wymanKeysSkipped": len(NEVER_WYMAN),
            "gateWasOpen": gate["open"],
            "allFound": all_found,
            "waitingFor": gate.get("waitingFor"),
            "note": "SCAN146 + percents + map POIs for curiosities/landmarks/sculptures",
            "risk": "high" if force and not gate["open"] else "medium",
        }
    ]
    out_log += slog

    # Map Discovery — required companion to SCAN146 (confirmed complete on maxed save)
    if map_disc:
        # These two cats are typed 'unknown' in discovery.CATEGORIES — need allow_unknown.
        b, dlog = discovery.apply(
            b, {"categories": list(MAP_CATS), "allow_unknown": True}
        )
        out_log.append(
            {
                "what": "waink_map_discovery",
                "categories": [fl.hexid(h) for h in MAP_CATS],
                "note": "map pins for WAiNK/underwater + curiosities companion cat",
            }
        )
        out_log += dlog

    return b, out_log
