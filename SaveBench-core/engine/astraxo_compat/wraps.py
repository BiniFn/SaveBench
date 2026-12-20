# SaveBench adaptation of Astra XO v2.1.14 (GPL-3.0 + Section 7; see NOTICE-ASTRAXO).
# Rewired sgx/sgx163/sgx164 imports to Save Garage v1.66.0 native modules.
# -*- coding: utf-8 -*-
# Contains material adapted from Save Garage: Copyright (C) 2026 NotHGM (Save Garage, GPL-3.0, with the additional terms in
# NOTICE-SaveGarage), https://github.com/NotHGM/save-garage (its part lists, via engine/neon/car_editor.json and wraps.json).
# Astra XO by JazzBuzz (https://github.com/jazzbuzz/astraxo-gta6-save-editor) - Discord: https://discord.gg/vmpcVMerAN
"""Wraps & stickers (Trial, 2026-12-16): the data of the Car Editor's panel for paint jobs, paint designs, company writing,
stickers, badges, signs and body colours (engine/neon/wraps.json, made by tools/make_wraps.py).

Everything here is a part word of the car record's section 1, as every other part: the save has no free text and no picture
of its own on a car except the 8 plate characters (see the report of 2026-12-16). Putting one on goes the normal way of the Car
Editor (car_editor.plan, the f= option of a tune). This module only names the words, sorts them by kind and tells which ones
belong to a model: its own lists and the words of the game's own configurations of that model (its factory colours)."""
import functools, json, os, re

from . import car_editor

COLOUR = re.compile(r'^paint[123]_colour$')


@functools.lru_cache(maxsize=1)
def load():
    """The file as it is, or None when it is missing or not ours (then the panel says so and nothing else changes)."""
    try:
        with open(os.path.join(car_editor._base(), 'neon', 'wraps.json'), encoding='utf-8') as f:
            d = json.load(f)
        return d if d.get('format') == 'astra-wraps/1' else None
    except (OSError, ValueError, AttributeError):
        return None


def _words(x):
    return [x[k:k + 8] for k in range(0, len(x), 8)]


@functools.lru_cache(maxsize=1)
def _index():
    d = load() or {'places': [], 'w': {}, 'cars': {}}
    places = [p for p, _, _ in d['places']]
    cars = {int(h, 16): {p: frozenset(int(w, 16) for w in _words(x)) for p, x in o.items()} for h, o in d['cars'].items()}
    every = {p: set() for p in places}
    for o in d['cars'].values():
        for p, x in o.items():
            every.setdefault(p, set()).update(_words(x))
    return d, places, cars, every


def factory_colour(model, word):
    """True when `word` is a body colour word (paint1..3_colour) the game's own configurations of this model hold, or its own list."""
    s = car_editor.place_of(word)
    return bool(s and COLOUR.match(s) and (word & 0xffffffff) in _index()[2].get(model & 0xffffffff, {}).get(s, ()))


def known_colour(model, word):
    """True when `word` is a body colour word of the game's common colours: one of its place that the game's configurations of
    any model hold (they are named cmn_paint1_colour_black ..., one list for every model; 39 + 6 + 17 words)."""
    s = car_editor.place_of(word)
    return bool(s and COLOUR.match(s) and '%08x' % (word & 0xffffffff) in _index()[3].get(s, ()))


def _row(w, d):
    x = d['w'].get(w) or ['', '', 'Other', '', 0, 0]
    return [w] + x


def for_car(model, more=False, kind=None, factory=()):
    """/api/wraps {model: 8 hex, more, kind, factory}: {ok, model, places: [[place, group, label, [[word, name, source, kind, swatch,
    drawn, seen], ..]]], finishes}; more: also the words other cars have for each place this model has (never a place it has not).
    Only words car_editor.may lets go on a car of this kind (its class, 'car' when not told) with this factory build: the panel
    never offers what the Car Editor refuses at Done. {ok: False, error: 'catalog_missing'} without the data; None for a model
    that does not check."""
    d, places, cars, every = _index()
    if not isinstance(model, str) or not re.fullmatch(r'[0-9a-f]{8}', model):
        return None
    if not d['places']:
        return {'ok': False, 'error': 'catalog_missing'}
    mh, kind = int(model, 16), kind if isinstance(kind, str) and re.fullmatch(r'[a-z_]{1,24}', kind or '') else 'car'
    fac = [int(w, 16) for w in (factory or ()) if isinstance(w, str) and re.fullmatch(r'[0-9a-f]{8}', w)][:400]
    fine = lambda w: car_editor.may(mh, kind, int(w, 16), (), fac) is None
    own = d['cars'].get(model, {})
    out = []
    for p, g, label in d['places']:
        ws = [w for w in _words(own.get(p, '')) if fine(w)]
        row = [p, g, label, [_row(w, d) for w in ws]]
        if more and ws:
            mine = set(ws)
            row.append([_row(w, d) for w in sorted(every.get(p, ())) if w not in mine and fine(w)])
        out.append(row)
    return {'ok': True, 'model': model, 'kind': kind, 'places': out, 'finishes': d['finishes']}
