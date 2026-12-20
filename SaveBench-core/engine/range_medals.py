"""Gold medals: shooting range (Trial, 2026-12-05). Gives all 42 shooting-range challenges a gold medal.

Research (2026-12-05, read only): the owner ran Neon Tide 0.6.25's "Set all medals" on his SARC0003 and kept its
decrypted copies from before and after. The only stats it changed are in the stats section (0x0635cbd9): 532 values, 0
before, for 42 challenges (12 challenge owners x 3 or 4 weapon qualifiers, on 2 ranges): the score and best score, the
medal (group 0x456ae73c, base 0x88b7a27f: 4 = gold), the accuracy %, shots, tries, "done" flags, the 2 ranges' totals
and 10 story totals (medals won; the range's completion %, 100.0 = all gold). 282 of the 283 saves on the owner's PC
hold every one of these stats (one early save lacks 65: no row is offered there). The game-written 100% save in the Save
Swap library has the same stats with all 42 medals at 4; engine/range_medals.json holds its values (566 stats: every stat
of the 14 range owners and those 10 story totals; tools/build_range_medals.py).

What apply() writes, in the stats section only, nothing added or moved:
  - a challenge whose medal is below gold gets all of its stats from range_medals.json (a gold run as the game wrote it);
    a challenge already at gold keeps its own;
  - every other stat of the list (the ranges' and the story's totals, each challenge owner's own totals) is raised to
    range_medals.json's value when that is higher (never lowered).
Values are written as the 100% save's text (the game's own float and true/false forms). Checked before it is returned:
every other section keeps its bytes; the stats section parses to the old one with exactly those values changed; read
again, all 42 medals are gold.

Neon Tide's note: the 42 golds unlock the trophy "The Shootist" when the game loads the save, and gold plating then
shows on the Finishes page. A trophy cannot be taken back, so the page warns first. Trial until the owner's PS5 test.
Our own code.

1.2.7 (2026-12-16; Save Garage by NotHGM, https://github.com/NotHGM/save-garage, GPL-3.0: activities2.py SHOOTING RANGE
RECORDS and RANGE CHEATS, GitHub #117, #366, #378): the stats alone left the map and the in-challenge medals at the old
medal (the courses' records in ContentPools ba7a26ca), and the three range cheats locked (Max Ammo, Infinite Ammo, No
Reload: the game unlocks them at 25 medals, and checks only when a medal is won). On a real save (session
20261207-023650 SARC0004) the five range pools read 0 of 4 won before and after this write. So after the stats, his
whole-line write runs on the result (_records: activities2.apply, shootingranges 'full'): the missing pairs of every
course in the pools the game has made, and the cheats whose counter reads 25 or more. A range the game has not made a
pool for yet is skipped (open it once in the game); when his write refuses the save, the stats stand alone and the log
says why ('records': {'skipped': code}). His write is checked again here: only the stats, ContentPools, the two unlock
lists and the challenge section may change, and all 42 medals still read gold.

2.1.9 (2026-12-18, a user on Discord: "I used the Shooting Range All Gold and it didn't work in the save
files and I cant untoggle or toggle it back on"). WHAT THE GAME SHOWS, checked on the 665 distinct saves on the owner's PC:
  * the game writes a course's medal twice: highestmedal in the stats (the Progress page, the trophy) and the course's
    record in its range's pool (the map and the range's own challenges: Save Garage's SHOOTING RANGE RECORDS, PS5-tested
    by NexusRisen and sauronshotdogs, GitHub #117). In all 657 saves where the two agree as a whole, they agree range by
    range too (RANGE_POOLS below).
  * the game makes a range's pool when it opens that range: pool there = the range's 'unlocked' stat, 657 of 657. 480
    of the 665 saves (most of a story, up to 70%) have no range pool at all; a pool the game has not made is never made
    here (Save Garage refuses it too), so the write gives such a range gold in the stats only.
  * so after this write on such a save the stats read 42 of 42 and the card said "Already full in this save" for good,
    while the map and the challenges showed gold only in the ranges already opened (on 20261209-202933 SARC0002, our
    write of 2026-12-09: 42 in the stats, 0 of 12 pools; the game's next save kept exactly that). Once the player opened
    the other ranges in the game, nothing offered to write their records again (Save Garage's Completion offers Apply
    again for it; this card did not). That is the report.
status(b) says what the game shows: 'shown' = the challenges at gold in all three places (the stats, the course
records, the 100% list's gold counter, the lowest of them), 'can' = what 'shown' is after apply (every course of a range
whose pool the game has made), 'closed' = the ranges never opened, by name. money.medal_items shows 'shown' of 42; the card
is open while apply would raise the stats or 'shown' (written again once the game has opened more ranges: Save Garage's
Apply again, NotHGM, GitHub #117: "start any Cops & Robbers course once (you don't need to finish or win it), save, then
use Apply again"), and locked, with the names, when the stats are gold and only ranges never opened are left (patch
writes nothing for a locked row). RANGE_POOLS, which pool is which range (Save Garage: "names not cracked"), is
our own finding from those saves: 7 pools by their medal pattern alone (each matches one range only, e.g. [0, 0, 3, 4] in
SARC0013 of 20261201-182915), Hook by elimination, the last four by which range is unlocked when only one of two
candidates has its pool (Villa and Compound in 20261209-212627 SARC0000, Saloon and Cops & Robbers in 20261205-234720
SARC0006); then checked on all 657 saves (engine/test_medals.py part 6 checks it again on every save of this PC where the
game has opened some ranges and not all: the saves that tell the ranges apart)."""
import json
import os
import sys

# SaveBench adaptation: ported from Astra XO v2.1.14 neon_medals.py; rewired to native Save Garage v1.66.0 + engine/astraxo_data/range_medals.json.
import json as _sb_json
_SB_DEC = _sb_json.JSONDecoder()
_SB_K_ST_BASE, _SB_K_ST_QUAL, _SB_K_ST_OWNER, _SB_K_ST_VAL = '$0x92f37a48', '$0x4d20ff5b', '$0x46be9d78', '$0x450ce2f0'
_SB_T_BASE, _SB_T_QUAL, _SB_T_OWNER = '$0x50983a95', '$0x592f1d24', '$0xe93457ea'
def _sb_sk(h):
    return '$0x%08x' % h
def _sb_members(s, i):
    if s[i] != '{':
        raise ValueError('layout_changed')
    out, i = [], i + 1
    if s[i] != '}':
        while True:
            k, i = _SB_DEC.raw_decode(s, i)
            if not isinstance(k, str) or s[i] != ':':
                raise ValueError('layout_changed')
            _, e = _SB_DEC.raw_decode(s, i + 1)
            out.append((k, i + 1, e))
            if s[e] == '}':
                break
            if s[e] != ',':
                raise ValueError('layout_changed')
            i = e + 1
    return out
import money

SEC_STAT = money.SEC_STAT
CODE = '$0x7a47cb05'
GROUPS = ('$0x085ee24c', '$0x0d49085d', '$0x40ee3695', '$0x456ae73c', '$0x77096582', '$0x97232209')
MEDAL = ('$0x456ae73c', 0x88b7a27f)
GOLD, ALL = 4, 42
_DONOR = {}
# 2.1.9: the 100% list's gold count (shootingrangegoldmedals of story000; base, qualifier, owner as in _table's keys)
GOLD_COUNTER = (0x3568f5fe, 0, 0x5b5eeffe)
# 2.1.9: which range pool (Save Garage's activities2.RANGE_CONTENT, ContentPools ba7a26ca) is which range (the module text)
RANGE_POOLS = {0x221f58b9: 'griffin3pointrange', 0xe4621753: 'griffinhookrange', 0xd18158f7: 'griffinlooprange',
               0x757835cd: 'griffincompoundrange', 0x7dd2739b: 'griffinmazerange', 0xb4f50292: 'griffinvillarange',
               0x29599ac6: 'rodgersalienrange', 0xeafc3832: 'rodgerscopsandrobbersrange', 0x04568609: 'rodgershuntingrange',
               0x497a0275: 'rodgersmarketrange', 0xb3583c6e: 'rodgerssaloonrange', 0x63acff42: 'rodgersundeadrange'}


class MedalError(money.SaveError):
    pass


def donor():
    """{(group, base, qual, owner): token} from engine/range_medals.json; {} when the file is missing or broken."""
    if not _DONOR:
        base = getattr(sys, '_MEIPASS', None)
        path = os.path.join(base, 'engine', 'astraxo_data', 'range_medals.json') if base else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'astraxo_data', 'range_medals.json')
        rows = {}
        try:
            with open(path, encoding='utf-8') as f:
                for g, bh, q, o, tok in json.load(f)['rows']:
                    if g not in GROUPS or not isinstance(tok, str) or _num(tok) is None:
                        raise ValueError(g)
                    rows[(g, int(bh, 16), int(q, 16), int(o, 16))] = tok
            medals = [k for k in rows if (k[0], k[1]) == MEDAL]
            if len(medals) != ALL or any(_num(rows[k]) != GOLD for k in medals):
                raise ValueError('medals')
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            rows = {}
        _DONOR.update(rows)
        _DONOR.setdefault(None, None)            # loaded once, even when empty
    return {k: v for k, v in _DONOR.items() if k is not None}


def _num(tok):
    """A value token as a number (true 1, false 0), or None when it is not a plain JSON number or true/false."""
    if tok in ('true', 'false'):
        return 1 if tok == 'true' else 0
    try:
        v = json.loads(tok)
    except ValueError:
        return None
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _span(txt, group):
    """(start, end) of the inside of group `group`'s value list in the stats section text (bytes)."""
    key = b'"%s":' % group.encode()
    g = txt.find(key)
    if g < 0 or txt.find(key, g + 1) >= 0:
        raise MedalError('layout')
    s = txt.decode('latin-1')
    try:
        m = {k: (p, q) for k, p, q in _sb_members(s, g + len(key))}
        a, b = m[_SB_K_ST_VAL]
        if s[a] == '{':
            a, b = {k: (p, q) for k, p, q in _sb_members(s, a)}['$data']
    except (money.SaveError, KeyError):
        raise MedalError('layout')
    if s[a:a + 1] != '[' or s[b - 1:b] != ']':
        raise MedalError('layout')
    return a + 1, b - 1


def _table(txt):
    """{(group, base, qual, owner): (row, token)} for GROUPS of the stats section text `txt` (bytes); every token checked
    against the parsed value."""
    try:
        root = json.loads(txt)[CODE][_sb_sk(SEC_STAT)]
        tb, tq, to = ([h & 0xffffffff for h in money._data(root.get(k))] for k in (_SB_T_BASE, _SB_T_QUAL, _SB_T_OWNER))
        out = {}
        for g in GROUPS:
            gr = root[g]
            vals = gr[_SB_K_ST_VAL]
            vals = vals['$data'] if isinstance(vals, dict) else vals
            cols = [money._data(gr[k]) for k in (_SB_K_ST_BASE, _SB_K_ST_QUAL, _SB_K_ST_OWNER)] + [vals]
            if len({len(c) for c in cols}) != 1:
                raise MedalError('layout')
            a, z = _span(txt, g)
            toks = txt[a:z].decode('latin-1').split(',') if z > a else []
            if len(toks) != len(vals):
                raise MedalError('layout')
            for r, (b, q, o, v, tok) in enumerate(zip(*cols, toks)):
                k = (g, tb[b], tq[q], to[o])
                n = _num(tok)
                if k in out or n is None or n != (int(v) if isinstance(v, bool) else v):
                    raise MedalError('layout')
                out[k] = (r, tok)
        return out
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise MedalError('layout')


def _challenges(keys):
    """The 42 challenges (owner, qual) that have a medal stat in `keys`."""
    return sorted({(k[3], k[2]) for k in keys if (k[0], k[1]) == MEDAL})


def _plan(txt, don, t=None):
    """(gold now, {group: {row: (old token, new token)}}) for the stats section text; raises MedalError('missing') when
    the save lacks a stat of the list. t: _table(txt), when read already."""
    t = _table(txt) if t is None else t
    if any(k not in t for k in don):
        raise MedalError('missing')
    chall = _challenges(don)
    gold = {c for c in chall if _num(t[(MEDAL[0], MEDAL[1], c[1], c[0])][1]) >= GOLD}
    edits = {}
    for k, tok in don.items():
        row, cur = t[k]
        if (k[3], k[2]) in gold:                       # a challenge already at gold keeps its own run
            continue
        if (k[3], k[2]) in set(chall) - gold:          # a challenge below gold: the gold run's stats, all of them
            new = tok
        else:                                          # anything else: raised, never lowered
            new = tok if _num(tok) > _num(cur) else cur
        if new != cur:
            edits.setdefault(k[0], {})[row] = (cur, new)
    return len(gold), edits


def read(b):
    """{'state': 'locked' (a medal below gold) | 'open' (all 42 gold) | 'missing' (a stat of the list missing) | 'layout'
    | 'nodata' (no range_medals.json), 'gold': medals at gold now, 'all': 42}. The stats only: status() says what the
    game shows (2.1.9)."""
    return _read(b)[0]


def _read(b):
    """(read(b), the 100% list's gold count (GOLD_COUNTER) or None), from one reading of the stats section."""
    don = donor()
    if not don:
        return {'state': 'nodata', 'gold': 0, 'all': ALL}, None
    try:
        ents, secs, *_ = money._load(b)
        txt = secs[money._sec(ents, SEC_STAT)]
        t = _table(txt)
        gold, edits = _plan(txt, don, t)
    except MedalError as e:
        return {'state': str(e), 'gold': 0, 'all': ALL}, None
    except money.SaveError:
        return {'state': 'layout', 'gold': 0, 'all': ALL}, None
    counter = next((_num(tok) for k, (_, tok) in t.items() if k[1:] == GOLD_COUNTER), None)
    return {'state': 'open' if gold == ALL else 'locked', 'gold': gold, 'all': ALL}, counter


def status(b):
    """2.1.9: read(b) and what the game shows of it (the module text, WHAT THE GAME SHOWS), for the card:
      'stats'   gold as the stats count it: the courses at highestmedal 4, at most the 100% list's gold count (the
                Progress page and the trophy The Shootist);
      'shown'   challenges at gold in all three places the game shows a medal: highestmedal in the stats, the course's
                record in its range's pool (all four of finished, bronze, silver, gold), the 100% list's gold count;
      'map'     courses whose record holds gold;
      'can'     what 'shown' is after apply(): every course of a range whose pool the game has made (apply writes 42 in
                the stats and the gold count, and the records into every pool there is);
      'closed'  the ranges the game has not made a pool for (never opened in the game), in the order of Save Garage's
                RANGES, as {'id': RANGE_POOLS' name, 'name': the game's name, 'venue': the game's name of its place}.
    'map' and 'closed' are None when ContentPools cannot be read (his write then skips the records too): 'shown' is the
    stats' count then and 'can' 42, as before 2.1.9. The states other than 'locked' and 'open' come back as read() has them."""
    r, counter = _read(b)
    if r['state'] not in ('locked', 'open'):
        return r
    import activities2 as a2, featurelib as fl, money as sgm      # sgm.SaveError: his errors' base (FeatureError too)
    stats = min(r['gold'], ALL if counter is None else int(counter))
    out = dict(r, stats=stats, shown=stats, map=None, can=ALL, closed=None)
    try:
        s = fl.Save(b)
        t = s.text(a2.POOLS)
        have = a2._pool_states(t)
        made, gold, closed = 0, 0, set()
        for pool, rng in RANGE_POOLS.items():
            contents = a2.RANGE_CONTENT[pool]
            try:
                pairs = set(a2._pool_pairs(t, have[pool])[0])
            except (KeyError, sgm.SaveError):          # no pool yet (or one without its list: his write skips it too)
                closed.add(rng)
                continue
            made += len(contents)
            gold += sum(1 for c in contents if all((c, u) in pairs for u in a2.RANGE_PLACES))
    except (sgm.SaveError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return out
    venue = dict(a2.VENUES)
    shut = [{'id': '%s%srange' % (v, n), 'name': a2.RANGE_LABELS.get(n, n), 'venue': venue.get(v, v)}
            for v, n, _ in a2.RANGES if '%s%srange' % (v, n) in closed]
    return dict(out, shown=min(stats, gold), map=gold, can=made, closed=shut)


def apply(b, records=True):
    """Gold medals: b -> (new bytes, log). Raises MedalError('nodata' | 'missing' | 'layout' | 'verify_failed'),
    writing nothing. records=False: the stats alone, as before 1.2.7 (the tests compare the two)."""
    don = donor()
    if not don:
        raise MedalError('nodata')
    try:
        ents, secs, gaps, head, tail = money._load(b)
        i = money._sec(ents, SEC_STAT)
    except money.SaveError:
        raise MedalError('layout')
    txt = secs[i]
    gold, edits = _plan(txt, don)
    if not edits:                                      # all gold: only what his whole-line write still adds (1.2.7)
        out, more = _records(b) if records else (b, {})
        return out, dict({'gold': gold, 'to': gold, 'stats': 0}, **(more if out != b else {}))
    new = txt
    for g, rows in edits.items():
        a, z = _span(new, g)
        toks = new[a:z].decode('latin-1').split(',')
        for r, (old, nv) in rows.items():
            if toks[r] != old:
                raise MedalError('verify_failed')
            toks[r] = nv
        new = new[:a] + ','.join(toks).encode('latin-1') + new[z:]
    try:                                               # exactly those values changed, nothing else
        want, got = json.loads(txt), json.loads(new)
        root = want[CODE][_sb_sk(SEC_STAT)]
        for g, rows in edits.items():
            vals = root[g][_SB_K_ST_VAL]
            vals = vals['$data'] if isinstance(vals, dict) else vals
            for r, (old, nv) in rows.items():
                vals[r] = json.loads(nv)
    except (ValueError, KeyError, TypeError):
        raise MedalError('verify_failed')
    if want != got:
        raise MedalError('verify_failed')
    out_secs = list(secs)
    out_secs[i] = new
    out = money._rebuild(head, [list(e) for e in ents], out_secs, gaps, tail)
    try:                                               # every other section keeps its bytes; all 42 gold now
        e2, s2, *_ = money._load(out)
    except money.SaveError:
        raise MedalError('verify_failed')
    if [e[0] for e in e2] != [e[0] for e in ents] or any(s2[n] != secs[n] for n in range(len(secs)) if n != i) or s2[i] != new:
        raise MedalError('verify_failed')
    if read(out) != {'state': 'open', 'gold': ALL, 'all': ALL}:
        raise MedalError('verify_failed')
    out, more = _records(out) if records else (out, {})
    return out, dict({'gold': gold, 'to': ALL, 'stats': sum(len(r) for r in edits.values())}, **more)


def _records(b):
    """(bytes, {'records': ..., 'cheats': [...]}) after Save Garage's whole shooting-ranges write on the gold save b (see
    the module text): the courses' records and the range cheats. b itself, with 'records': {'skipped': code}, when his
    write refuses the save; MedalError('verify_failed') when its result changes more than it may."""
    import activities2, challenges, featurelib as fl
    try:
        out, log = activities2.apply(b, {'lines': ['shootingranges'], 'level': {'shootingranges': 'full'}})
    except money.SaveError as e:
        return b, {'records': {'skipped': str(e)}, 'cheats': []}
    except fl.FeatureError as e:
        return b, {'records': {'skipped': str(e) or 'refused'}, 'cheats': []}
    if out == b:
        return b, {'records': {'pairs': 0, 'pools': 0, 'skipped': 0}, 'cheats': []}
    may = {SEC_STAT & 0xffffffff, activities2.POOLS & 0xffffffff, challenges.SEC & 0xffffffff} \
        | {h & 0xffffffff for h in (0x6df5d2cf, 0x7f587594)}          # the two unlock lists (activities2 THE UNLOCK LISTS)
    try:
        e0, s0, *_ = money._load(b)
        e1, s1, *_ = money._load(out)
    except money.SaveError:
        raise MedalError('verify_failed')
    if [e[0] for e in e0] != [e[0] for e in e1] or any(s0[n] != s1[n] for n in range(len(s0)) if e0[n][0] & 0xffffffff not in may):
        raise MedalError('verify_failed')
    # his writer leaves the file longer than ours would (padding after the data); the Money tab's writes are money's, and
    # this one stays one of them: the same sections, written back by money._rebuild, so the result round-trips
    _, _, gaps, head, tail = money._load(b)
    out = money._rebuild(head, [list(e) for e in e1], list(s1), gaps, tail)
    try:
        e2, s2, *_ = money._load(out)
    except money.SaveError:
        raise MedalError('verify_failed')
    if [e[0] for e in e2] != [e[0] for e in e1] or list(s2) != list(s1):
        raise MedalError('verify_failed')
    if read(out) != {'state': 'open', 'gold': ALL, 'all': ALL}:
        raise MedalError('verify_failed')
    rec = next((x for x in log if x.get('what') == 'race_records'), {})
    added = rec.get('added') if isinstance(rec.get('added'), dict) else {}
    return out, {'records': {'pairs': sum(added.values()), 'pools': len(added), 'skipped': len(rec.get('skipped') or ())},
                 'cheats': [x.get('cheat') for x in log if x.get('what') == 'cheat' and x.get('source') == 'shootingranges']}
