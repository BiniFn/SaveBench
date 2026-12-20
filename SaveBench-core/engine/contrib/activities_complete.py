# SaveBench adaptation: imports rewired from sgx to native Save Garage v1.66.0 modules.
# Community fork — races / race challenges / shooting ranges / drones with times.
# By Whiteshark (github.com/whiteshark-1975), GPL-3.0. Changed for Astra XO on 2026-12-10:
#   - lives in engine/contrib, not engine/sgx (Save Garage's folder is replaced on every update): "from sgx import".
# The editor's own card calls this with fillTimes off: it writes no made-up times.
"""Complete activity lines the way the menu and map expect — not counters alone.

THE BUGS
--------
1. Race challenges can show checklist gold while ``highestmedal`` / ``besttime`` stay 0
   (counter-only). Map may still read incomplete.
2. Shooting ranges can be gold in stats while **ContentPools** for some ranges
   (compound / villa / …) were never created — UI shows locked / only 2 ranges.
3. ``timescompleted`` must be ≥ 1 (completed), not only ``highestmedal = 4`` (gold).
4. Race / drone **times** should not stay empty when the row exists.

This module runs upstream ``activities2.apply`` at ``level: full`` (stats + unlocks +
ContentPools pairs for pools the game already made) then fills zero ``besttime`` rows.

Never invents whole new ContentPools objects (game must have opened that range once);
reports which range pools are still missing so you know to visit them or re-apply after.

USAGE
-----
    {"activitiesComplete": true}
    {"activitiesComplete": {"lines": ["races", "racechallenges", "shootingranges", "drones"]}}
"""
from __future__ import annotations

import random

import activities2 as act, featurelib as fl

FEATURE = "activities_complete"
DEFAULT_LINES = ("races", "racechallenges", "shootingranges", "drones")
# Plausible best times (ms) for race challenges that use besttime.
CHALLENGE_TIME_MS = {
    "gellhornracewayambienttimetrial": (45000, 90000),
    "gellhornracewaydragstrip": (8000, 16000),
    "mountkalagadownhillmtb": (60000, 120000),
    "hamletbackyardbmx": (30000, 70000),
    "mudclubairtime": (2000, 8000),
    "mudclubhillclimb": (25000, 60000),
    "mudclubswamprun": (40000, 90000),
    "mudclubdragstrip": (8000, 16000),
}


def read(b):
    """Activity line summary + missing shooting-range ContentPools + empty times."""
    r = act.read(b)
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    missing_pools = []
    try:
        have = act._pool_states(s.text(act.POOLS))
        for pid in act.RANGE_CONTENT:
            if pid not in have:
                missing_pools.append(fl.hexid(pid))
    except Exception:
        missing_pools = ["(ContentPools unreadable)"]

    empty_times = []
    for c, lab in act.RACE_CHALLENGES:
        v = st.value("besttime", c)
        m = st.value("highestmedal", c) or 0
        if isinstance(v, (int, float)) and int(v) == 0 and m >= 4:
            empty_times.append(lab or (fl.hexid(c) if isinstance(c, int) else str(c)))

    lines = {}
    for line in r.get("lines") or []:
        key = line.get("key")
        if key in DEFAULT_LINES or key in ("races", "racechallenges", "shootingranges", "drones"):
            lines[key] = {
                "counter": line.get("counter"),
                "of": line.get("of"),
                "percent": line.get("percent"),
            }

    return {
        "feature": FEATURE,
        "lines": lines,
        "missingRangePools": missing_pools,
        "raceChallengesGoldWithoutTime": empty_times,
        "notes": [
            "full write = gold + unlocked + timescompleted>=1 + ContentPools for existing pools.",
            "Missing range pools (compound/villa etc.) stay locked until visited once in-game.",
            "Does not edit Cal / story contacts.",
        ],
    }


def _fill_times(b):
    """Fill zero besttime on race challenges + drone routes (existing rows only)."""
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    n = 0
    for c, lab in act.RACE_CHALLENGES:
        v = st.value("besttime", c)
        if not isinstance(v, (int, float)):
            continue
        if int(v) != 0:
            continue
        # Prefer named ranges; hashed challenges get a generic band
        key = c if isinstance(c, str) else None
        lo, hi = CHALLENGE_TIME_MS.get(key, (20000, 80000))
        seed = fl.joaat(key) if key else (c & fl.M32)
        nv = random.Random(seed ^ 0x71CE00).randint(lo, hi)
        label = "Race challenge time: %s" % (lab or key or fl.hexid(c))
        if st.set("besttime", c, nv, label):
            n += 1

    # Drone route besttime when present and zero
    for v in getattr(act, "DRONE_VENUES", ()) or ():
        for r in getattr(act, "DRONE_ROUTES", ()) or ():
            cur = st.value("besttime", r, v)
            if isinstance(cur, (int, float)) and int(cur) == 0:
                nv = random.Random(fl.joaat("%s_%s" % (v, r)) ^ 0xD20E).randint(40000, 180000)
                if st.set("besttime", r, nv, "Drone time trial %s %s" % (v, r), v):
                    n += 1
        # venue-level besttime
        cur = st.value("besttime", 0, v)
        if isinstance(cur, (int, float)) and int(cur) == 0:
            nv = random.Random(fl.joaat(v) ^ 0xD20E).randint(40000, 180000)
            if st.set("besttime", 0, nv, "Drone venue time %s" % v, v):
                n += 1

    if not n and not getattr(st, "changes", None):
        return b, [{"what": "activity_times", "filled": 0}]
    # changes may be list
    if n == 0 and not st.changes:
        return b, [{"what": "activity_times", "filled": 0}]
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    return s.build(), [{"what": "activity_times", "filled": n}] + slog


def apply(b, choice=None):
    """Full activity completion + times.

    choice:
      true / {}
      lines: subset of races|racechallenges|shootingranges|drones (default all four)
      fillTimes: default True
    """
    if choice is True:
        choice = {}
    choice = choice or {}
    lines = choice.get("lines", list(DEFAULT_LINES))
    if lines == "all":
        lines = list(DEFAULT_LINES)
    if not isinstance(lines, (list, tuple)) or not lines:
        raise fl.FeatureError("bad_request")
    bad = [x for x in lines if x not in DEFAULT_LINES]
    if bad:
        raise fl.FeatureError("unknown_line", ",".join(bad))
    fill = True if "fillTimes" not in choice else choice["fillTimes"] is True
    if set(choice) - {"lines", "fillTimes"}:
        raise fl.FeatureError("bad_request")
    if type(fill) is not bool:
        raise fl.FeatureError("bad_request")

    log = []
    b, alog = act.apply(
        b,
        {
            "lines": list(lines),
            "level": "full",
            "unverified_ok": True,
            "extras": ["unlocks"],
        },
    )
    log.append(
        {
            "what": "activities_complete",
            "lines": list(lines),
            "note": "gold + unlocked + timescompleted + ContentPools for existing pools",
        }
    )
    log += alog

    # Report still-missing range pools after write
    try:
        have = act._pool_states(fl.Save(b).text(act.POOLS))
        missing = [fl.hexid(p) for p in act.RANGE_CONTENT if p not in have]
    except Exception:
        missing = []
    if missing and "shootingranges" in lines:
        log.append(
            {
                "what": "range_pools_missing",
                "pools": missing,
                "hint": "Visit those ranges once in-game so ContentPools exist, then re-run",
            }
        )

    if fill:
        b, tlog = _fill_times(b)
        log += tlog

    return b, log
