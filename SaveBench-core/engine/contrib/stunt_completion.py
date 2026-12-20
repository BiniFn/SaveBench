# SaveBench adaptation: imports rewired from sgx to native Save Garage v1.66.0 modules.
# Community fork addition — stunt completion with CHALLENGE ticks (not just "found").
# By Whiteshark (github.com/whiteshark-1975), GPL-3.0. Changed for Astra XO on 2026-12-10 (marked "Astra XO" below):
#   - lives in engine/contrib, not engine/sgx (Save Garage's folder is replaced on every update): "from sgx import";
#   - fillRecords draws every number in a fixed order, so one run settles it (it took four: a row that drew 0 was
#     drawn again on the next run with another number, because the rows filled before no longer used a draw).
# The editor's own card calls this with fillRecords off: it writes no made-up records.
"""Mark stunt jumps / base jumps / under-the-bridge / knife completed with map POIs.

THE BUG WE HIT
--------------
Jumps can show as **discovered / found** while the **challenge** is still open
(``completionstate`` stays at ``1`` instead of ``3``). Unlocking without the
Discovery category pins is also treated as incomplete.

Defaults: challenges + basePar ON, map Discovery ON, and **fillRecords** ON so
speed / distance / time rows are not left at ``0`` / ``0.000000``.

USAGE
-----
    {"stunts": true}
    {"stunts": {"groups": ["jumps", "base", "bridges"], "fillRecords": true}}
"""
from __future__ import annotations

import random

import completiondata, discovery, featurelib as fl, money, savedit

FEATURE = "stunt_completion"

DISC = dict(savedit.STUNT_DISCOVERY)
DISC_IDS = dict(savedit.STUNT_DISCOVERY_IDS)
ALL_GROUPS = ("jumps", "base", "bridges")

# Per-location record bases (only written when the row already exists and is 0).
JUMP_FLOATS = (
    ("fastestspeed", 46.0, 52.0),
    ("farthestdist", 110.0, 130.0),
    ("mostheightgained", 8.0, 20.0),
)
JUMP_INTS = (
    ("mostflips", 0, 2),
    ("mostrolls", 0, 1),
    ("maxairtime", 2200, 4000),
)
# Base-jump besttime is milliseconds; keep under common 30s pars.
BASE_TIME_MS = (16000, 28000)


def read(b):
    """Stats summary + challenge gaps + zero-record count."""
    s = fl.Save(b)
    summary = savedit.stunts(s.text(money.SEC_STAT))
    gaps = []
    for g in summary.get("groups") or []:
        if g["id"] in ("jumps", "base") and g.get("doneExtra", 0) < g.get("done", 0):
            gaps.append(
                {
                    "id": g["id"],
                    "done": g["done"],
                    "withChallengeOrPar": g["doneExtra"],
                    "missingExtra": g["done"] - g["doneExtra"],
                    "hint": "completionstate is 1 (found) but not 3 (challenge/par)",
                }
            )
    zeros = _count_zero_records(s)
    return {
        "feature": FEATURE,
        "stats": summary,
        "challengeGaps": gaps,
        "zeroRecords": zeros,
        "notes": [
            "POI Discovery cats are required with stats.",
            "fillRecords replaces 0.0 / 0 times with plausible non-zero values.",
        ],
    }


def _count_zero_records(s):
    st = fl.Stats(s.text(fl.STATS))
    n = 0
    for hashes in (completiondata.STUNT_JUMPS, completiondata.BASE_JUMPS):
        for h in hashes:
            for base, *_ in JUMP_FLOATS:
                v = st.value(base, h)
                if isinstance(v, (int, float)) and float(v) == 0.0:
                    n += 1
    return n


def _fill_one(st, h, seed, floats, ints, label):
    # Astra XO: every number is drawn, in this order, whether or not its row is written. The draws used to be skipped
    # for rows already filled, so a second run gave the rows left at 0 other numbers (692, 75, 3, then 0 rows filled).
    filled = 0
    rng = random.Random(h ^ seed)
    for base, lo, hi in floats:
        nv = lo + rng.random() * (hi - lo)
        v = st.value(base, h)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v) == 0.0:
            if st.set(base, h, round(nv, 6), label):
                filled += 1
    for base, lo, hi in ints:
        nv = lo if lo == hi else rng.randint(lo, hi)
        v = st.value(base, h)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and int(v) == 0:
            if not nv:
                continue                      # this stunt's number is 0 (no flip, no roll): it stays 0 on every run
            if st.set(base, h, int(nv), label):
                filled += 1
    # Optional besttime (ms) when the row exists
    nv = rng.randint(*BASE_TIME_MS)
    v = st.value("besttime", h)
    if isinstance(v, (int, float)) and not isinstance(v, bool) and int(v) == 0:
        if st.set("besttime", h, nv, label):
            filled += 1
    return filled


def _fill_records(b):
    """Replace zero run records with seeded plausible values (existing rows only)."""
    s = fl.Save(b)
    st = fl.Stats(s.text(fl.STATS))
    filled = 0
    for h in completiondata.STUNT_JUMPS:
        filled += _fill_one(st, h, 0xC0FFEE, JUMP_FLOATS, JUMP_INTS, "Stunt jump record")
    # Base jumps: speed/dist exist on maxed saves; keep under milder ranges
    base_floats = (("fastestspeed", 22.0, 35.0), ("farthestdist", 40.0, 100.0), ("mostheightgained", 5.0, 40.0))
    for h in completiondata.BASE_JUMPS:
        filled += _fill_one(st, h, 0xBEEF, base_floats, (), "Base jump record")
    if not filled:
        return b, [{"what": "stunt_records", "filled": 0}]
    if checklist_refresh(st) is None:
        raise fl.FeatureError("layout_changed")
    txt, slog = st.apply()
    s.set_text(fl.STATS, txt)
    return s.build(), [{"what": "stunt_records", "filled": filled}] + slog


def checklist_refresh(st):
    import checklist

    return checklist.refresh_overall(st)


def apply(b, choice=None):
    """Complete stunt groups in stats + map Discovery (+ optional non-zero records).

    choice:
      true / {}           — all groups, challenges + basePar + fillRecords on
      groups              — 'all' | ['jumps','base','bridges']
      challenges          — default True
      basePar             — default True
      fillRecords         — default True (no 0.0 / 0.000000 run stats)
    """
    if choice is True:
        choice = {}
    choice = choice or {}

    groups = choice.get("groups", "all")
    if groups == "all":
        ids = list(ALL_GROUPS)
    elif isinstance(groups, (list, tuple)) and groups:
        ids = list(groups)
        bad = [g for g in ids if g not in ALL_GROUPS]
        if bad:
            raise fl.FeatureError("unknown_stunt_group", ",".join(bad))
    else:
        raise fl.FeatureError("bad_request")

    challenges = choice["challenges"] if "challenges" in choice else True
    base_par = choice["basePar"] if "basePar" in choice else True
    fill = choice["fillRecords"] if "fillRecords" in choice else True
    if type(challenges) is not bool or type(base_par) is not bool or type(fill) is not bool:
        raise fl.FeatureError("bad_request")
    if set(choice) - {"groups", "challenges", "basePar", "fillRecords"}:
        raise fl.FeatureError("bad_request")

    opts = {}
    if challenges:
        opts["challenges"] = True
    if base_par:
        opts["basePar"] = True

    log = []

    edits = savedit.stunt_edits(fl.Save(b).text(money.SEC_STAT), ids, opts or None)
    if edits:
        b, slog = savedit.apply(b, {"stats": edits})
        log.append(
            {
                "what": "stunt_stats",
                "groups": ids,
                "challenges": challenges,
                "basePar": base_par,
                "rows": len(edits),
                "note": "includes challenge/par ticks when options are true (state 3)",
            }
        )
        log += slog

    # Map Discovery — required (jumps, base, bridges, knife)
    cat_hashes = []
    for g in ids:
        for name in DISC_IDS.get(g, ()):
            cat_hashes.append(DISC[name])
    cats = list(dict.fromkeys(cat_hashes))
    if cats:
        b, dlog = discovery.apply(b, {"categories": cats, "allow_stunt": True})
        log.append(
            {
                "what": "stunt_discovery",
                "categories": [fl.hexid(h) for h in cats],
                "note": "map POI ticks for stunt categories (required)",
            }
        )
        log += dlog

    if fill:
        b, rlog = _fill_records(b)
        log += rlog

    return b, log
