# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
"""2026-12-16 Outfit studio 2 (Trial): ways of wearing that real game-written saves prove, added to the Outfit editor's evidence.

The Outfit editor (engine/sgx/outfiteditor.py: Save Garage by NotHGM, https://github.com/NotHGM/save-garage, GPL-3.0 with the
terms in NOTICE-SaveGarage, changed) refuses a catalogue piece as 'unknown_state' ("The game has not shown how this piece is
worn") when neither this save, nor the game's own outfit definitions (sgx/wearstates.GAME), nor a story look shows the way it
is worn. In a small save that is 763 of Lucia's and 620 of Jason's clothes, while players own all of them. The game-written
saves on this PC (510 downloads from a PS5; records an editor wrote left out) show how most of them are worn:
engine/rims/wear_proof.json (tools/gen_wear_proof.py, public facts only).

join() adds to wearstates.GAME[who], only where it has nothing or only 'mixed', by three rules, the strongest first:
  item   the piece itself was worn so in at least MIN different downloads: ('item', (state, ...)), every such state;
  model  no entry in GAME (not even 'mixed'): all colours of its model seen in the saves (MIN downloads together) were
         worn in exactly one way, and nothing else (the game's definitions, the story and bundled looks) shows its model
         another way: ('model', (state,));
  kind   no entry in GAME: its kind (the type word of its internal name, 'sneakers') has at least MIN models with evidence
         (saves in MIN downloads, the game's definitions, the looks) and EVERY one of them is worn in that way, and what its
         own model shows (if anything) is only that way: ('model', (state,)). KIND[who] holds these pieces (hex): their proof
         is the weakest, the page says Trial on them.
When two sources disagree the piece stays as it was. Never BASE for a kind the game never wears in BASE (equip.no_base: a
pullover hoodie in BASE made a whole outfit vanish on the owner's PS5, 6 Dec 2026), and a piece of such a kind that the
saves show in BASE is left alone (a disagreement). Never a state no game data has shown (known states only), never a piece
of equip.HIDES, garmentdrops.DROPPED, tryonpieces.NO_SHOW / NOT_SHOWN or neon_outfits.not_shown(), never the other body's
piece; only this character's catalogue clothes (only those ever reach the editor's state check without a record of their own).

A save's own records still win: the editor reads GAME only for a piece the save never wore (outfiteditor _Evidence.garment).
equip's kinds (_KINDS, the hoodie rule) are worked out from the game's own data BEFORE anything is added, so they do not move.
A missing or damaged json adds nothing (fail closed). join() is idempotent and thread safe and never raises.
"""
import json
import os
import re
import sys
import threading

import equip, garmentdata, garmentdrops, items, tryonpieces, wearstates
import outfitdata as D

WHO = ('lucia', 'jason')
BODY = {'lucia': 'fr1', 'jason': 'mr1'}
BASE = equip.BASE
MIN = 3                                   # different downloads (item, model) / models of a kind (kind): the plan's bar
HEX8 = re.compile(r'[0-9a-f]{8}')
MODEL = re.compile(r'(garment_s01_([a-z0-9]+)_(fr1|mr1)_\d+)_\d+$')   # outfiteditor._family's rule: the name less its colour
NAME = re.compile(r'garment_s01_[a-z0-9]+_(fr1|mr1)_\d+')               # a model

PROOF = {w: {} for w in WHO}              # after join(): {piece hex: 'item' | 'model' | 'kind'} of what was added
KIND = {w: frozenset() for w in WHO}      # after join(): the pieces (hex) that rest on the kind rule only (the page: Trial)
_ORIG = {w: {} for w in WHO}              # the GAME entries join() replaced (None: there was none), for plan() after join()
_LOCK = threading.Lock()
_DONE = []
_DATA = []


def _path():
    base = getattr(sys, '_MEIPASS', None)            # the frozen build keeps engine\ under _MEIPASS (as rims/tattoos.json)
    return os.path.join(base, 'engine', 'rims', 'wear_proof.json') if base else \
        os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rims', 'wear_proof.json')


def load(path=None):
    """The json's facts, checked: {'seen': {who: {hex: {state hex: n}}}, 'models': {who: {model: {state: n}}}, 'model': {hex:
    model}, 'downloads': n}. An entry of another shape is left out; a missing or damaged file gives None."""
    if path is None and _DATA:
        return _DATA[0]
    try:
        with open(path or _path(), encoding='utf-8') as f:
            d = json.load(f)
        num = lambda x: isinstance(x, int) and not isinstance(x, bool) and x > 0
        table = lambda t, key: {k: {s: n for s, n in v.items() if HEX8.fullmatch(s) and num(n)}
                                for k, v in (t or {}).items() if key.fullmatch(k) and isinstance(v, dict)}
        out = {'downloads': d['downloads'] if num(d.get('downloads')) else 0,
               'seen': {w: table(d['seen'].get(w), HEX8) for w in WHO},
               'models': {w: table(d['models'].get(w), NAME) for w in WHO},
               'model': {h: m for h, m in (d.get('model') or {}).items() if HEX8.fullmatch(h) and isinstance(m, str) and NAME.fullmatch(m)}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        out = None
    if path is None:
        _DATA.append(out)
    return out


_NAMES = {}


def model(g, data=None):
    """(model, kind word, body) of piece g (int) from its internal name (the item list, then our hashed names), else from the
    json's 'model' (the catalogue's); (None, None, None) when unknown. kind: equip.garment_kind's word ([a-z]+ only)."""
    if not _NAMES:
        for i, e in items.ITEMS.items():
            if e.get('n'):
                _NAMES[i] = e['n']
        for h, v in garmentdata.FOUND.items():
            _NAMES.setdefault(int(h, 16), v[0])
    m = MODEL.match(_NAMES.get(g, ''))
    name = m.group(1) if m else ((data or {}).get('model') or {}).get('%08x' % g)
    if not name:
        return None, None, None
    k = re.match(r'garment_s01_([a-z]+)_(fr1|mr1)_\d', name)
    return name, (k.group(1) if k else None), name.split('_')[3]


def _game(who, g):
    """The GAME entry of g as the game's data has it (before join())."""
    if g in _ORIG[who]:
        return _ORIG[who][g]
    return wearstates.GAME[who].get(g)


def _never(who):
    """Pieces never freed here (module docstring)."""
    out = set(equip.HIDES.get(who, {})) | {g for v in equip.HIDES.values() for g in v} | set(garmentdrops.DROPPED)
    out |= set(tryonpieces.NO_SHOW_INT) | {int(h, 16) for v in tryonpieces.NOT_SHOWN.values() for h in v}
    try:
        from . import neon_outfits
        out |= set(neon_outfits.not_shown())
    except Exception:                    # noqa: BLE001 - without our list the sgx ones above still hold; fail closed on it
        out |= {0x408405aa, 0x7fe398da}  # neon_outfits.NOT_SHOWN, written out
    return out


def _other_body(who, g, body):
    if body and body != BODY[who]:
        return True
    tw = items.TRY_ON.get('%08x' % g, {}).get('who') or (tryonpieces.BY_ID.get('%08x' % g) or {}).get('who')
    if tw not in (None, who):
        return True
    try:
        import outfiteditor as OE
        return OE._body(g) not in (None, who)
    except Exception:                    # noqa: BLE001
        return True


def plan(data=None):
    """{who: {piece int: (rule, (state int, ...))}}: what join() adds, worked out from the game's own data (as it was before
    join()) and the json's facts. Changes nothing."""
    data = load() if data is None else data
    out = {w: {} for w in WHO}
    if not data:
        return out
    for who in WHO:
        code = items.WHO_CODE[who]
        seen, mods = data['seen'][who], data['models'][who]
        # every state the game's data is known to write for this character: a state outside it is never added
        known = set(equip.STATES) | {s for k in wearstates.GAME[who] for s in (_game(who, k) or (None, ()))[1]}
        known |= {int(s, 16) for o in D.OUTFITS if o['who'] == who for _, s in o['kits']}
        try:
            import outfiteditor as OE
            known |= {s for _, s in OE.PS5_SEEN[who]}
        except Exception:                # noqa: BLE001
            pass
        # evidence per model: the saves (MIN downloads), the game's definitions ('item'/'model'), the looks; and anything
        # at all (any count, 'mixed' too) for the disagreement test
        strong, weak = {}, {}
        for m, sts in mods.items():
            if m.split('_')[3] != BODY[who]:
                continue
            for s, n in sts.items():
                weak.setdefault(m, set()).add(int(s, 16))
                if n >= MIN:
                    strong.setdefault(m, set()).add(int(s, 16))
        for g in set(wearstates.GAME[who]) | set(_ORIG[who]):
            e = _game(who, g)
            mm = model(g, data)[0]
            if not e or not mm or mm.split('_')[3] != BODY[who]:
                continue
            weak.setdefault(mm, set()).update(e[1])
            if e[0] in ('item', 'model'):
                strong.setdefault(mm, set()).update(e[1][:1] if e[0] == 'model' else e[1])
        for o in D.OUTFITS:
            if o['who'] != who:
                continue
            for g, s in o['kits']:
                mm = model(int(g, 16), data)[0]
                if mm and mm.split('_')[3] == BODY[who]:
                    weak.setdefault(mm, set()).add(int(s, 16))
                    strong.setdefault(mm, set()).add(int(s, 16))
        by_kind = {}                     # kind word -> [states of each model with strong evidence]
        for mm, sts in sorted(strong.items()):
            k = re.match(r'garment_s01_([a-z]+)_(fr1|mr1)_', mm)
            if k:
                by_kind.setdefault(k.group(1), []).append(sts)
        never = _never(who)
        for g, e in sorted(items.ITEMS.items()):
            if e.get('l') != 4 or code not in e.get('c', ''):
                continue                 # only this character's catalogue clothes
            cur = _game(who, g)
            if (cur and cur[0] != 'mixed') or g in never:
                continue
            mm, kd, body = model(g, data)
            if _other_body(who, g, body):
                continue
            nb = equip.no_base(who, g)
            ks = equip.kind_states(who, g)  # the ways the game's definitions wear its kind (() when under KIND_MIN)
            own = {int(s, 16): n for s, n in (seen.get('%08x' % g) or {}).items()}
            if nb and own.get(BASE):     # the saves say BASE, the game's data says never BASE for its kind: leave it
                continue
            # The first state is the one the page writes (outfiteditor model_states: game_states[0]). A piece the editor
            # may already take without this file keeps its way: its kind's usual way when the game never wears the kind in
            # BASE (kind_states[0]: a pullover hoodie stays hood down), else BASE when the slot rule can give it
            # (equip.state_for: the bundled looks wear nothing at its slot but BASE). When the proof does not hold that way,
            # the two disagree and the piece stays as it was.
            sl = equip._slot_of_kit(g)
            first = ks[0] if nb and ks else BASE if sl is not None and not nb and \
                {int(x, 16) for x in equip.STATES_SEEN_BY.get(who, {}).get(sl, {})} <= {BASE} else None
            sts = sorted((s for s, n in own.items() if n >= MIN and s in known), key=lambda s: (s != first, -own[s], s))
            if sts:
                if first is None or sts[0] == first:
                    out[who][g] = ('item', tuple(sts))
                continue
            if cur or not mm:            # 'mixed': the game's own data shows its model in several ways, only 'item' goes
                continue
            ms = weak.get(mm, set()) | set(own)  # all its model shows anywhere, the piece's own rare ways too
            fit = lambda s: s in known and not (nb and s == BASE) and (not ks or s in ks) and first in (None, s)
            sv = {int(s, 16): n for s, n in (mods.get(mm) or {}).items()}
            if len(sv) == 1:
                (s, n), = sv.items()
                if n >= MIN and ms == {s} and fit(s):
                    out[who][g] = ('model', (s,))
                    continue
            if not kd or len(by_kind.get(kd, ())) < MIN:
                continue
            common = {s for s in set.intersection(*[set(x) for x in by_kind[kd]]) if fit(s) and ms <= {s}}
            if common:
                out[who][g] = ('kind', (sorted(common, key=lambda s: (s != BASE, s))[0],))
    return out


def join():
    """Adds plan() to wearstates.GAME (module docstring), once. Idempotent and thread safe: a second caller waits for the
    first and changes nothing. Never raises (a failure adds nothing more and is printed)."""
    if _DONE:
        return
    with _LOCK:
        if _DONE:
            return
        try:
            for who in WHO:              # equip's kinds from the game's own data first: what is added below never moves them
                equip.kind_states(who, 0)
            p = plan()
            for who in WHO:
                # Built aside, then swapped in with one assignment each: a request thread may loop over GAME[who] while
                # the warm-up runs this (outfiteditor _Evidence); it keeps the old dict whole instead of one changing size.
                G, new, orig, prf = wearstates.GAME[who], {}, {}, {}
                for g, (rule, sts) in sorted(p[who].items()):
                    cur = G.get(g)
                    if cur and cur[0] != 'mixed':
                        continue
                    orig[g] = cur
                    new[g] = ('item', sts) if rule == 'item' else ('model', sts[:1])
                    prf['%08x' % g] = rule
                _ORIG[who] = {**_ORIG[who], **orig}
                PROOF[who] = {**PROOF[who], **prf}
                KIND[who] = frozenset(h for h, r in PROOF[who].items() if r == 'kind')
                wearstates.GAME[who] = {**G, **new}
        except Exception as e:           # noqa: BLE001 - the editor keeps working with the game's own data
            print('wear_proof: nothing more added (%s: %s)' % (type(e).__name__, str(e)[:160]), file=sys.stderr)
        _DONE.append(True)


def proof(who, h):
    """'item' | 'model' | 'kind' when join() freed piece h (hex) of who, else None."""
    return PROOF.get(who, {}).get(h)
