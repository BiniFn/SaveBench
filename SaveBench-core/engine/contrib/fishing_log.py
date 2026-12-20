# SaveBench adaptation: imports rewired from sgx to native Save Garage v1.66.0 modules.
# Community fork — Fishing log: largest caught + totals (not Cal's challenges).
# By Whiteshark (github.com/whiteshark-1975), GPL-3.0. Changed for Astra XO on 2026-12-10:
#   - lives in engine/contrib, not engine/sgx (Save Garage's folder is replaced on every update): "from sgx import".
# The weights this writes are made up (a largest catch needs a number); the editor's card says so.
"""Fill Progress → Animals → Fishing so species are not stuck on empty largest-caught.

THE BUG
-------
Many fish rows exist with ``biggestcaught = 0.0`` / ``totalcaught = 0``. The Fishing
tab then shows no largest catch even when the species slot is present. Cal's side
challenges are **not** touched (no mission / contact flow edits).

Writes (existing rows only — never invents new stat rows):
  - ``biggestcaught.<species>`` — plausible weight (lbs) when zero
  - ``totalcaught.<species>`` — at least 1 when zero
  - recount ``totalcaught.fish`` / ``uniquecaught.fish`` / ``biggestcaught.fish``

USAGE
-----
    {"fishingLog": true}
    {"fishingLog": {"minWeight": 1.5}}
"""
from __future__ import annotations

import random

import featurelib as fl

FEATURE = "fishing_log"
OWNER = "story000"  # 0x5b5eeffe in game-written fishing rows

# Species that appear on the Fishing tab (35). Weights are plausible lbs for a
# "largest caught" display — not Cal challenge targets.
FISH = (
    ("discoverable_name_eel_american", 2.5, 6.0),
    ("discoverable_name_spadefish_atlantic", 4.0, 12.0),
    ("discoverable_name_mackerel_atlanticspanish", 1.5, 5.0),
    ("discoverable_name_tarpon_atlantic", 20.0, 80.0),
    ("discoverable_name_herring_atlanticthread", 0.4, 1.2),
    ("discoverable_name_drum_black", 5.0, 30.0),
    ("discoverable_name_grouper_black", 8.0, 40.0),
    ("discoverable_name_bluegill_generic", 0.5, 2.0),
    ("discoverable_name_grunt_bluestriped", 0.8, 3.0),
    ("discoverable_name_salt_fish", 0.3, 1.5),  # Candy Fish family if present
    ("discoverable_name_catfish_channel", 3.0, 15.0),
    ("discoverable_name_cobia_generic", 15.0, 50.0),
    ("discoverable_name_snook_common", 5.0, 25.0),
    ("discoverable_name_barracuda_great", 10.0, 45.0),
    ("discoverable_name_jack_greateramber", 12.0, 50.0),
    ("discoverable_name_eel_greenmoray", 8.0, 30.0),
    ("discoverable_name_hogfish", 3.0, 12.0),
    ("discoverable_name_chubsucker_lake", 0.8, 3.0),
    ("discoverable_name_bass_largemouth", 2.0, 10.0),
    ("discoverable_name_dolphinfish_common", 10.0, 40.0),  # Mahi
    ("discoverable_name_snapper_northern_red", 4.0, 20.0),
    ("discoverable_name_lionfish_red", 1.0, 4.0),
    ("discoverable_name_sunfish_redbreast", 0.4, 1.5),
    ("discoverable_name_pickerel_redfin", 1.0, 4.0),
    ("discoverable_name_porgy_littlehead", 0.8, 3.0),
    ("discoverable_name_bass_rocksea", 1.5, 6.0),
    ("discoverable_name_eel_spottedmoray", 5.0, 20.0),
    ("discoverable_name_parrotfish_stoplight", 2.0, 8.0),
    ("discoverable_name_bass_striped", 3.0, 15.0),
    ("discoverable_name_sugarfish", 0.5, 2.0),
    ("discoverable_name_grouper_tiger", 10.0, 50.0),
    ("discoverable_name_tuna_yellowfin", 20.0, 80.0),
    ("discoverable_name_snapper_yellowtail", 2.0, 8.0),
    ("discoverable_name_permit_generic", 8.0, 30.0),
    ("discoverable_name_gar_florida", 8.0, 35.0),
)


def read(b):
    """How many fishing species have empty largest-caught / zero totals."""
    st = fl.Stats(fl.Save(b).text(fl.STATS))
    empty_size, empty_total, present = [], [], 0
    for name, _lo, _hi in FISH:
        if st.where.get((fl.joaat("biggestcaught"), fl.joaat(name), fl.joaat(OWNER))):
            present += 1
        sz = st.value("biggestcaught", name, OWNER)
        tot = st.value("totalcaught", name, OWNER)
        if isinstance(sz, (int, float)) and float(sz) == 0.0:
            empty_size.append(name)
        if isinstance(tot, (int, float)) and int(tot) == 0:
            empty_total.append(name)
    return {
        "feature": FEATURE,
        "speciesInTable": present,
        "of": len(FISH),
        "emptyLargestCaught": len(empty_size),
        "emptyTotalCaught": len(empty_total),
        "aggregate": {
            "biggestcaught.fish": st.value("biggestcaught", "fish", OWNER),
            "totalcaught.fish": st.value("totalcaught", "fish", OWNER),
            "uniquecaught.fish": st.value("uniquecaught", "fish", OWNER),
        },
        "notes": [
            "Fills Progress > Animals > Fishing largest/total; does not edit Cal missions.",
        ],
    }


def apply(b, choice=None):
    """Fill zero biggestcaught / totalcaught on fishing species rows.

    choice:
      true / {}
      minWeight: float — unused clamp hint (weights come from per-species ranges)
    """
    if choice is True:
        choice = {}
    choice = choice or {}
    if set(choice) - {"minWeight"}:
        raise fl.FeatureError("bad_request")

    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    filled_size = filled_total = 0
    best = float(st.value("biggestcaught", "fish", OWNER) or 0)
    best_id = st.value("biggestcaughtid", "fish", OWNER)
    unique = 0

    for name, lo, hi in FISH:
        rng = random.Random(fl.joaat(name) ^ 0xF15C)
        sz = st.value("biggestcaught", name, OWNER)
        tot = st.value("totalcaught", name, OWNER)
        # Only edit rows the save already has
        if st.where.get((fl.joaat("biggestcaught"), fl.joaat(name), fl.joaat(OWNER))) is None:
            continue
        weight = float(sz) if isinstance(sz, (int, float)) else 0.0
        if weight == 0.0:
            weight = round(lo + rng.random() * (hi - lo), 6)
            if st.set("biggestcaught", name, weight, "Fishing: largest caught", OWNER):
                filled_size += 1
        if not isinstance(tot, (int, float)) or int(tot) < 1:
            if st.where.get((fl.joaat("totalcaught"), fl.joaat(name), fl.joaat(OWNER))):
                if st.set("totalcaught", name, max(1, int(tot or 0) or 1), "Fishing: total caught", OWNER):
                    filled_total += 1
            tot = 1
        if int(tot or 0) >= 1:
            unique += 1
        if weight > best:
            best = weight
            best_id = fl.joaat(name)

    if st.where.get((fl.joaat("biggestcaught"), fl.joaat("fish"), fl.joaat(OWNER))):
        if float(st.value("biggestcaught", "fish", OWNER) or 0) < best:
            st.set("biggestcaught", "fish", best, "Fishing: largest overall", OWNER)
        if best_id is not None and st.where.get(
            (fl.joaat("biggestcaughtid"), fl.joaat("fish"), fl.joaat(OWNER))
        ):
            st.set("biggestcaughtid", "fish", int(best_id) & fl.M32, "Fishing: largest species id", OWNER)
    if st.where.get((fl.joaat("uniquecaught"), fl.joaat("fish"), fl.joaat(OWNER))):
        cur_u = int(st.value("uniquecaught", "fish", OWNER) or 0)
        if unique > cur_u:
            st.set("uniquecaught", "fish", unique, "Fishing: unique species", OWNER)
    if st.where.get((fl.joaat("totalcaught"), fl.joaat("fish"), fl.joaat(OWNER))):
        # recount species totals we can see
        total = 0
        for name, _lo, _hi in FISH:
            t = st.value("totalcaught", name, OWNER)
            if isinstance(t, (int, float)):
                total += int(t)
        cur_t = int(st.value("totalcaught", "fish", OWNER) or 0)
        if total > cur_t:
            st.set("totalcaught", "fish", total, "Fishing: total caught recount", OWNER)

    if not filled_size and not filled_total and not st.changes:
        return b, [{"what": "fishing_log", "filledLargest": 0, "filledTotal": 0}]

    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    return s.build(), [
        {
            "what": "fishing_log",
            "filledLargest": filled_size,
            "filledTotal": filled_total,
            "uniqueSpecies": unique,
            "note": "Cal challenges / story contacts not edited",
        }
    ] + slog
