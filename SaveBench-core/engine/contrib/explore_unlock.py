# SaveBench adaptation: imports rewired from sgx to native Save Garage v1.66.0 modules.
# Community fork — one-shot explore unlock WITH map POI ticks.
# By Whiteshark (github.com/whiteshark-1975), GPL-3.0. Changed for Astra XO on 2026-12-10 (marked "Astra XO" below):
#   - lives in engine/contrib, not engine/sgx (Save Garage's folder is replaced on every update): "from sgx import";
#   - the standouts are written by contrib/standout_discovery directly (Save Garage's savedit.py is not patched);
#   - WAiNK is skipped, with a log line, when its scan gate is closed, and the rest is still done (the whole call
#     used to stop there); wainkForce is refused (not_offered): the gate is never bypassed in this editor;
#   - new options fillActivityTimes and unverifiedWeapons (both default to what the fork did);
#   - the 100% figure is written at the end (the last step only worked it out and dropped it).
# The editor's own card calls this with fillStuntRecords, fillActivityTimes and unverifiedWeapons off.
"""Mark exploration discoveries the way a maxed save looks — stats **and** map pins.

RULE (user requirement)
-----------------------
Unlocking a collectible / stunt / WAiNK / vehicle without the matching
**Discovery (POI) category tick** is treated as not done. Every apply path
here completes the map category when one exists.

NEVER TOUCH (mission / Wyman)
-----------------------------
- Wyman Classic Car Collection vehicle keys (``wyman*vehicle``)
- Wyman shell UniqueCollectibles (``WYMAN_SHELLS_ALL``)
- Story / final mission / heist prep

WHAT THIS COVERS
----------------
- Base vehicles + standout (unique) vehicles — DiscoverableMemory flag 3
- Weapons + kits (``unverified_ok`` unless unverifiedWeapons is off) + owned variants unlock
- Animals flag 3
- WAiNK curiosities / landmarks / sculptures (via SCAN146 + map cats
  ``a452f0bf`` + ``55862f48``) — not Wyman; only when the scan gate is open
- Stunt jumps (challenges) + base jumps (par) + under-bridge + knife
  — stats + Discovery POIs; optional non-zero run records
- Place POIs (shops etc.) via Discovery ``categories: all`` (places only
  unless ``unknown`` opted in)
- Races / race challenges / shooting ranges / drones (full, optional times)
- Fishing log largest-caught / totals (not Cal)

USAGE
-----
    explore_unlock.apply(b, True)
    explore_unlock.apply(b, {"fillStuntRecords": True, "placePois": True, "activities": True, "fishing": True})
"""
from __future__ import annotations

import checklist, collectibles2 as coll, discovery, featurelib as fl, savedit

from . import activities_complete, fishing_log, standout_discovery, stunt_completion, waink_scans

FEATURE = "explore_unlock"

# Dedicated Wyman keys — never mark as part of explore unlock.
# Shell ids unknown upstream; getattr keeps us working until they are named.
WYMAN_SHELLS_ALL = getattr(coll, "WYMAN_SHELLS_ALL", ())
NEVER_WYMAN = frozenset(coll.WYMAN.values()) | frozenset(WYMAN_SHELLS_ALL)


def read(b):
    """Snapshot of explore lines + whether Wyman keys are still untouched."""
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    tabs = coll._tables(s.text(coll.SEC))
    wyman_cars = {c: coll._found(tabs, "U", [k])[0] for c, k in coll.WYMAN.items()}
    shells_found, _, _ = coll._found(tabs, "U", list(WYMAN_SHELLS_ALL)) if WYMAN_SHELLS_ALL else (0, 0, 0)
    return {
        "feature": FEATURE,
        "neverTouch": {
            "wymanCars": wyman_cars,
            "wymanShellsFound": shells_found,
            "ofShells": len(WYMAN_SHELLS_ALL),
            "note": "exploreUnlock never marks Wyman cars; shells skipped when ids known",
        },
        "standouts": standout_discovery.read(b),
        "stunts": stunt_completion.read(b),
        "waink": waink_scans.read(b),
        "activities": activities_complete.read(b),
        "fishing": fishing_log.read(b),
        "lines": {
            k: st.value("totalprogressmade", checklist.BY_KEY[k]["qual"])
            for k in ("animals", "weapons", "vehicles", "waink", "underwater", "stunts")
            if k in checklist.BY_KEY
        },
    }


def apply(b, choice=None):
    """Full explore unlock with POI ticks. Skips Wyman / story.

    choice:
      true / {}
      placePois          default True  — Discovery place categories
      fillStuntRecords   default True  — non-zero speed/dist/time on stunts
      fillActivityTimes  default True  — non-zero best times on race challenges and drone routes (Astra XO)
      unverifiedWeapons  default True  — also weapons and kits never seen in a real compendium list (Astra XO)
      unknownPois        default False — also unknown Discovery cats (risky)
      activities         default True  — races / ranges / drones full (+ times)
      fishing            default True  — fishing log largest caught (not Cal)
      wainkForce         refused (not_offered): the scan gate is never bypassed here (Astra XO)
    """
    if choice is True:
        choice = {}
    choice = choice or {}
    place = True if "placePois" not in choice else choice["placePois"] is True
    fill = True if "fillStuntRecords" not in choice else choice["fillStuntRecords"] is True
    fill_times = True if "fillActivityTimes" not in choice else choice["fillActivityTimes"] is True
    unverified = True if "unverifiedWeapons" not in choice else choice["unverifiedWeapons"] is True
    unknown = choice.get("unknownPois") is True
    do_act = True if "activities" not in choice else choice["activities"] is True
    do_fish = True if "fishing" not in choice else choice["fishing"] is True
    allowed = {"placePois", "fillStuntRecords", "fillActivityTimes", "unverifiedWeapons", "wainkForce", "unknownPois",
               "activities", "fishing"}
    if set(choice) - allowed:
        raise fl.FeatureError("bad_request")
    if choice.get("wainkForce"):               # Astra XO: the gate is never bypassed (waink_scans.py, RISK)
        raise fl.FeatureError("not_offered", "wainkForce: the scan gate is not bypassed in this editor")
    for v in (place, fill, fill_times, unverified, unknown, do_act, do_fish):
        if type(v) is not bool:
            raise fl.FeatureError("bad_request")

    log = [{"what": "explore_unlock_start", "neverTouch": "wyman cars + shells + story"}]

    # 1) Animals + weapons (DiscoverableMemory). Flag 3 for animals; weapons stay 1.
    b, clog = savedit.apply(
        b,
        {
            "completion": {
                "compendium": {
                    "groups": ["animals", "weapons"],
                    "flag": 3,
                    "unverified_ok": unverified,
                }
            },
            "fixVariants": True,
        },
    )
    log.append({"what": "compendium_animals_weapons_variants", "flagAnimals": 3, "unverifiedWeapons": unverified})
    log += clog

    # 2) Base vehicles + standouts (unique) — both need DiscoverableMemory ticks
    b, clog = savedit.apply(b, {"completion": {"vehicles": {"count": "all", "held": True, "flag": 3}}})
    log.append({"what": "vehicles_base", "flag": 3})
    log += clog
    b, clog = standout_discovery.apply(b, {"flag": 3})          # Astra XO: called directly, with the page counters
    log.append({"what": "vehicles_standouts", "flag": 3})
    log += clog

    # 3) Stunts + POI cats + optional non-zero records
    b, slog = stunt_completion.apply(
        b,
        {
            "groups": "all",
            "challenges": True,
            "basePar": True,
            "fillRecords": fill,
        },
    )
    log.append({"what": "stunts_with_poi", "fillRecords": fill})
    log += slog

    # 4) WAiNK (curiosities/landmarks/sculptures + underwater) + map cats — never Wyman
    # Astra XO: a closed scan gate skips this step, and only this step
    try:
        b, wlog = waink_scans.apply(b, {"mapDiscovery": True, "skipWyman": True})
    except fl.FeatureError as e:
        if str(e) != "mission_scans":
            raise
        log.append({"what": "waink_skipped", "code": "mission_scans",
                    "note": "the scan gate is closed (story below 100% or Wyman's cars not collected): not written"})
    else:
        log.append(
            {
                "what": "waink_with_poi",
                "categories": ["curiosities", "landmarks", "sculptures", "underwater"],
                "mapCats": ["a452f0bf", "55862f48"],
                "skipped": "wyman cars + shells",
            }
        )
        log += wlog

    # 5) Place POIs (shops etc.) — map Discovery only; not stunt/gang/collectible kinds
    if place:
        disc_choice = {"categories": "all"}
        if unknown:
            disc_choice["allow_unknown"] = True
        b, dlog = discovery.apply(b, disc_choice)
        log.append({"what": "place_pois", "unknown": unknown})
        log += dlog

    # 6) Races / race challenges / shooting ranges / drones (+ times)
    if do_act:
        b, alog = activities_complete.apply(b, {"fillTimes": fill_times})
        log.append({"what": "activities_complete_bundle", "fillTimes": fill_times})
        log += alog

    # 7) Fishing log largest caught (not Cal missions)
    if do_fish:
        b, flog = fishing_log.apply(b, True)
        log.append({"what": "fishing_log_bundle"})
        log += flog

    # Sanity: ensure we did not mark Wyman shells/cars in this pass
    tabs = coll._tables(fl.Save(b).text(coll.SEC))
    shells_found, _, _ = coll._found(tabs, "U", list(WYMAN_SHELLS_ALL)) if WYMAN_SHELLS_ALL else (0, 0, 0)
    log.append(
        {
            "what": "wyman_untouched_check",
            "shellsFoundInSave": shells_found,
            "note": "exploreUnlock never marks Wyman keys; existing finds left as-is",
        }
    )

    # Astra XO: the 100% figure is written (it was only worked out here); unchanged bytes when it is in step
    b, clog = checklist.apply(b, {"overall": "recompute"})
    log += clog

    return b, log
